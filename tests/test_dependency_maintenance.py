"""TS-DM-001–004: documentation/test_scenarios/dependency_maintenance.md."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import dependency_maintenance as dm

BASE = "a" * 40
MANIFESTS = {
    "requirements.lock": b"foo==1.2.0\nbar==2.0\nBaz-Pkg==3.0\n",
    "requirements.txt": b"# Direct pins\r\nfoo==1.2.0\r\n\r\nBaz_Pkg==3.0\r\n",
    "requirements-mcp.txt": b"foo==1.2.0\n",
}
LOCK = {"foo": "1.2.0", "bar": "2.0", "baz-pkg": "3.0"}
PLAN = {"base": BASE, "updates": {"foo": "1.3.0", "bar": "2.1"}}


def audit(vulns=None):
    vulns = vulns or {}
    return {
        "dependencies": [
            {"name": name, "version": pin, "vulns": vulns.get(name, [])}
            for name, pin in LOCK.items()
        ],
        "fixes": [],
    }


class DependencyMaintenanceTests(unittest.TestCase):
    def test_audit_clean_and_repairs(self):
        self.assertEqual(dm.plan_updates(LOCK, audit()), {})
        vulnerabilities = {
            "foo": [
                {"id": "A", "fix_versions": ["1.2.1", "1.4.0"]},
                {"id": "B", "fix_versions": ["1.3.0", "2.0.0"]},
            ],
            "bar": [{"id": "C", "fix_versions": ["2.1"]}],
        }
        self.assertEqual(dm.plan_updates(LOCK, audit(vulnerabilities)), PLAN["updates"])

    def test_audit_fails_closed(self):
        no_fix = audit(
            {
                "foo": [{"fix_versions": ["1.3.0"]}],
                "bar": [{"fix_versions": []}],
            }
        )
        missing = audit()
        missing["dependencies"].pop()
        skipped = audit()
        skipped["dependencies"][0]["skip_reason"] = "Network unavailable"
        duplicate = audit()
        duplicate["dependencies"].append(duplicate["dependencies"][0])
        wrong_version = audit()
        wrong_version["dependencies"][0]["version"] = "9.9"
        for bad in (
            no_fix,
            missing,
            skipped,
            duplicate,
            wrong_version,
            audit({"foo": [{"fix_versions": ["1.0"]}]}),
            audit({"foo": [{"fix_versions": ["1.3rc1"]}]}),
            {"dependencies": [], "fixes": []},
        ):
            with self.subTest(audit=bad), self.assertRaises(ValueError):
                dm.plan_updates(LOCK, bad)

    def test_plan_and_manifest_validation(self):
        self.assertEqual(dm.validate_manifests(MANIFESTS), LOCK)
        result = dm.candidate(MANIFESTS, PLAN, BASE)
        self.assertEqual(result["requirements.lock"], b"foo==1.3.0\nbar==2.1\nBaz-Pkg==3.0\n")
        self.assertEqual(
            result["requirements.txt"], b"# Direct pins\r\nfoo==1.3.0\r\n\r\nBaz_Pkg==3.0\r\n"
        )
        self.assertEqual(result["requirements-mcp.txt"], b"foo==1.3.0\n")
        self.assertEqual(dm.candidate(MANIFESTS, {"base": BASE, "updates": {}}, BASE), {})
        self.assertEqual(
            set(dm.candidate(MANIFESTS, {"base": BASE, "updates": {"bar": "2.1"}}, BASE)),
            {"requirements.lock"},
        )
        for bad in (
            {"base": "b" * 40, "updates": {"foo": "1.3"}},
            {"base": BASE, "updates": {"foo": "1.2"}},
            {"base": BASE, "updates": {"foo": "0.1"}},
            {"base": BASE, "updates": {"unknown-package": "9.9"}},
            {"base": BASE, "updates": {"foo": "1.3\n--index-url https://example.com"}},
            {"base": BASE, "updates": {"foo": 3}},
            {"base": BASE, "updates": {"foo": "1.3"}, "path": ".github/workflows/ci.yml"},
        ):
            with self.subTest(plan=bad), self.assertRaises(ValueError):
                dm.candidate(MANIFESTS, bad, BASE)
        for content in (b"foo==9.9\n", b"foo>=1.2\n", b"foo==1.2.0\nfoo==1.2.0\n"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                dm.candidate({**MANIFESTS, "requirements.txt": content}, PLAN, BASE)

    def fixture(self, directory):
        root = Path(directory)
        for name, content in MANIFESTS.items():
            (root / name).write_bytes(content)
        return root

    @patch.object(dm, "api")
    def test_publish_guards(self, api):
        with tempfile.TemporaryDirectory() as directory:
            root = self.fixture(directory)
            api.return_value = {"object": {"sha": "b" * 40}}
            with self.assertRaisesRegex(ValueError, "Main advanced"):
                dm.publish(root, PLAN, BASE, "123", "1")
            self.assertEqual(api.call_count, 1)
            api.reset_mock()
            api.side_effect = [
                {"object": {"sha": BASE}},
                [[{"head": {"repo": {"full_name": dm.REPO}, "ref": dm.BRANCH_PREFIX + "1-1"}}]],
            ]
            with self.assertRaisesRegex(ValueError, "already exists"):
                dm.publish(root, PLAN, BASE, "123", "1")
            self.assertEqual(api.call_count, 2)
            api.reset_mock()
            with self.assertRaises(ValueError):
                dm.publish(root, PLAN, BASE, "main", "1")
            api.assert_not_called()

    @patch.object(dm, "api")
    def test_publish_only_allowed_files(self, api):
        api.side_effect = [
            {"object": {"sha": BASE}},
            [[]],
            {"tree": {"sha": "b" * 40}},
            {"sha": "c" * 40},
            {"sha": "d" * 40},
            {"object": {"sha": BASE}},
            {},
            {"html_url": "https://github.com/veep2012/doc_mcp/pull/90"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            result = dm.publish(self.fixture(directory), copy.deepcopy(PLAN), BASE, "123", "1")
        self.assertTrue(result.endswith("/90"))
        calls = api.call_args_list
        self.assertEqual([entry["path"] for entry in calls[3].args[1]["tree"]], list(dm.MANIFESTS))
        self.assertEqual(calls[4].args[1]["parents"], [BASE])
        self.assertEqual(calls[6].args[1]["ref"], "refs/heads/valya/dependency-maintenance-123-1")
        self.assertEqual(calls[7].args[1]["head"], "valya/dependency-maintenance-123-1")
        self.assertEqual(calls[7].args[1]["base"], "main")
        self.assertNotIn("merge", [call.args[0].split("/")[-1] for call in calls])
        self.assertEqual(api.call_count, 8)

    @patch.object(dm, "api")
    def test_main_advances_before_publication(self, api):
        api.side_effect = [
            {"object": {"sha": BASE}},
            [[]],
            {"tree": {"sha": "b" * 40}},
            {"sha": "c" * 40},
            {"sha": "d" * 40},
            {"object": {"sha": "e" * 40}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Main advanced during preparation"):
                dm.publish(self.fixture(directory), PLAN, BASE, "123", "1")
        self.assertEqual(api.call_count, 6)
        self.assertNotIn(
            "/repos/veep2012/doc_mcp/git/refs", [c.args[0] for c in api.call_args_list]
        )


if __name__ == "__main__":
    unittest.main()
