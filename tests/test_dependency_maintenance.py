"""TS-DM-001–004: documentation/test_scenarios/dependency_maintenance.md."""

import json
import unittest
from unittest.mock import patch

from scripts import dependency_maintenance as dm

BASE = "a" * 40
SOURCE = "b" * 40
BRANCH = dm.BRANCH_PREFIX + "1-1"
NEW = {"base": BASE, "source": BASE, "branch": None, "pr_number": None}
EXISTING = {"base": BASE, "source": SOURCE, "branch": BRANCH, "pr_number": 90}
LOCK = {"foo": "1.2.0", "bar": "2.0", "baz-pkg": "3.0"}
CONTROL = b"## Document Control\n- Last Updated: 2026-12-03\n- Version: v1.5\n\n## Change Log\n- 2026-12-03 | v1.5 | Previous.\n\n"
WHEEL = b"doc_mcp_no_crawler-1.1.5-py3-none-any.whl"
FILES = {
    "requirements.lock": b"foo==1.2.0\nbar==2.0\nBaz-Pkg==3.0\n",
    "requirements.txt": b"# Direct pins\r\nfoo==1.2.0\r\n\r\nBaz_Pkg==3.0\r\n",
    "requirements-mcp.txt": b"foo==1.2.0\n",
    "pyproject.toml": b'[project]\nname = "doc-mcp"\nversion = "1.1.5"\n',
    ".env-harness": b"HARNESS_CURRENT_WHEEL=dist/" + WHEEL + b"\n",
    "schemas/index_schema_contract.json": b'{"contract_version": "1.0.4", "doc_mcp_releases": {"compatible": "1.1.5", "rule": "This contract describes the index formats produced by doc_mcp 1.1.5; compatibility with other releases must be verified and declared explicitly."}}',
    "documentation/index_schema_contract.md": CONTROL
    + b"current contract version is `1.0.4`. field identifies `1.1.5`.\n",
    "documentation/harness_testing.md": CONTROL + b"and 1.1.5 current configuration\n" + WHEEL,
    "documentation/installation.md": CONTROL + WHEEL,
}


def audit(lock=None, vulns=None):
    lock = LOCK if lock is None else lock
    vulns = vulns or {}
    return {
        "dependencies": [
            {"name": name, "version": pin, "vulns": vulns.get(name, [])}
            for name, pin in lock.items()
        ],
        "fixes": [],
    }


def vuln(advisory, *fixes):
    return {"id": advisory, "fix_versions": list(fixes)}


def first_plan():
    return dm.create_plan(
        NEW,
        FILES,
        FILES,
        audit(vulns={"foo": [vuln("A", "1.3.0")], "bar": [vuln("B")]}),
        1,
        "2026-12-29",
    )


class DependencyMaintenanceTests(unittest.TestCase):
    def test_audit_clean_and_partial_repairs(self):
        self.assertEqual(dm.plan_updates(LOCK, audit()), ({}, {}))
        vulnerabilities = {
            "foo": [vuln("A", "1.2.1", "1.4.0"), vuln("B", "1.3.0", "2.0.0")],
            "bar": [vuln("C")],
            "baz-pkg": [vuln("D", "3.1rc1")],
        }
        self.assertEqual(
            dm.plan_updates(LOCK, audit(vulns=vulnerabilities)),
            ({"foo": "1.3.0"}, {"bar": ["C"], "baz-pkg": ["D"]}),
        )
        # An unfixable advisory blocks only its own package, including other advisories on it.
        self.assertEqual(
            dm.plan_updates(LOCK, audit(vulns={"foo": [vuln("A", "1.3"), vuln("B")]})),
            ({}, {"foo": ["A", "B"]}),
        )

    def test_audit_fails_closed(self):
        missing = audit()
        missing["dependencies"].pop()
        skipped = audit()
        skipped["dependencies"][0]["skip_reason"] = "Network unavailable"
        duplicate = audit()
        duplicate["dependencies"].append(duplicate["dependencies"][0])
        wrong_version = audit()
        wrong_version["dependencies"][0]["version"] = "9.9"
        for bad in (
            missing,
            skipped,
            duplicate,
            wrong_version,
            audit(vulns={"foo": [{"fix_versions": []}]}),
        ):
            with self.subTest(audit=bad), self.assertRaises(ValueError):
                dm.plan_updates(LOCK, bad)

    def test_candidate_audit(self):
        plan = first_plan()
        new_lock = {**LOCK, "foo": "1.3.0"}
        self.assertEqual(
            dm.verify_candidate_audit(new_lock, audit(new_lock, {"bar": [vuln("B")]}), plan, 1),
            {"bar": ["B"]},
        )
        self.assertEqual(dm.verify_candidate_audit(new_lock, audit(new_lock), plan, 0), {})
        for bad in (
            {"bar": [vuln("NEW")]},  # New advisory on untouched package
            {"foo": [vuln("A")]},  # Claimed repair did not fix the old advisory
            {"baz-pkg": [vuln("C")]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                dm.verify_candidate_audit(new_lock, audit(new_lock, bad), plan, 1)
        with self.assertRaises(ValueError):
            dm.verify_candidate_audit(new_lock, audit(new_lock), plan, 1)

    def test_plan_and_manifest_validation(self):
        plan = first_plan()
        result = dm.candidate(FILES, FILES, plan, BASE)
        self.assertEqual(result["requirements.lock"], b"foo==1.3.0\nbar==2.0\nBaz-Pkg==3.0\n")
        self.assertEqual(
            result["requirements.txt"], b"# Direct pins\r\nfoo==1.3.0\r\n\r\nBaz_Pkg==3.0\r\n"
        )
        self.assertEqual(result["requirements-mcp.txt"], b"foo==1.3.0\n")
        self.assertEqual(dm.package_version(result), "1.1.6")
        self.assertIn(b"1.1.6", result[".env-harness"])
        self.assertEqual(
            json.loads(result["schemas/index_schema_contract.json"])["doc_mcp_releases"][
                "compatible"
            ],
            "1.1.6",
        )
        self.assertEqual(
            json.loads(result["schemas/index_schema_contract.json"])["contract_version"], "1.0.5"
        )
        for path in dm.VERSION_FILES[3:]:
            self.assertEqual(result[path].count(b"- 2026-12-29 |"), 1)
        for bad in (
            {**plan, "base": "c" * 40},
            {**plan, "updates": {"foo": "1.2"}},
            {**plan, "updates": {"unknown-package": "9.9"}},
            {**plan, "updates": {"foo": "1.3\n--index-url https://example.com"}},
            {**plan, "updates": {"foo": 3}},
            {**plan, "release": {**plan["release"], "to": "1.2.0"}},
            {**plan, "unresolved": {"foo": ["A"]}},
            {**plan, "path": ".github/workflows/ci.yml"},
        ):
            with self.subTest(plan=bad), self.assertRaises(ValueError):
                dm.candidate(FILES, FILES, bad, BASE)
        bad_files = {**FILES, "requirements.txt": b"foo==9.9\n"}
        with self.assertRaises(ValueError):
            dm.candidate(bad_files, bad_files, plan, BASE)
        empty = dm.create_plan(
            NEW, FILES, FILES, audit(vulns={"bar": [vuln("B")]}), 1, "2026-12-29"
        )
        self.assertEqual(dm.candidate(FILES, FILES, empty, BASE), {})

    def test_open_pr_keeps_release_version(self):
        first = dm.candidate(FILES, FILES, first_plan(), BASE)
        source = {**FILES, **first}
        new_lock = {**LOCK, "foo": "1.3.0"}
        second = dm.create_plan(
            EXISTING,
            FILES,
            source,
            audit(new_lock, {"bar": [vuln("B", "2.1")]}),
            1,
            "2026-12-30",
        )
        result = dm.candidate(FILES, source, second, BASE)
        self.assertEqual(result["requirements.lock"], b"foo==1.3.0\nbar==2.1\nBaz-Pkg==3.0\n")
        self.assertEqual(dm.package_version(result), "1.1.6")
        self.assertEqual(
            result["schemas/index_schema_contract.json"],
            first["schemas/index_schema_contract.json"],
        )
        self.assertEqual(
            result["documentation/index_schema_contract.md"],
            first["documentation/index_schema_contract.md"],
        )
        # If a previous repair gains an unfixable advisory, do not extend an unsafe candidate.
        bad = dm.create_plan(
            EXISTING,
            FILES,
            source,
            audit(new_lock, {"foo": [vuln("NEW")], "bar": [vuln("B", "2.1")]}),
            1,
            "2026-12-30",
        )
        with self.assertRaises(ValueError):
            dm.candidate(FILES, source, bad, BASE)

    @patch.object(dm, "resolve_files")
    @patch.object(dm, "discover_context")
    @patch.object(dm, "api")
    def test_publish_guards(self, api, discover, resolve):
        discover.return_value = EXISTING
        with self.assertRaisesRegex(ValueError, "state changed"):
            dm.publish(first_plan(), BASE, "123", "1")
        api.assert_not_called()
        resolve.return_value = (FILES, FILES)
        discover.side_effect = [NEW, EXISTING]
        api.side_effect = [{"tree": {"sha": "c" * 40}}, {"sha": "d" * 40}, {"sha": "e" * 40}]
        with self.assertRaisesRegex(ValueError, "changed during preparation"):
            dm.publish(first_plan(), BASE, "123", "1")
        self.assertEqual(api.call_count, 3)

    @patch.object(dm, "git_output")
    @patch.object(dm, "resolve_files")
    @patch.object(dm, "discover_context")
    @patch.object(dm, "api")
    def test_publish_new_and_existing(self, api, discover, resolve, git_output):
        plan = first_plan()
        initial = dm.candidate(FILES, FILES, plan, BASE)
        resolve.return_value = (FILES, FILES)
        discover.return_value = NEW
        api.side_effect = [
            {"tree": {"sha": "c" * 40}},
            {"sha": "d" * 40},
            {"sha": "e" * 40},
            {},
            {"html_url": "https://github.com/veep2012/doc_mcp/pull/90"},
        ]
        self.assertTrue(dm.publish(plan, BASE, "123", "1").endswith("/90"))
        calls = api.call_args_list
        self.assertEqual({entry["path"] for entry in calls[1].args[1]["tree"]}, set(initial))
        self.assertEqual(calls[2].args[1]["parents"], [BASE])
        self.assertEqual(calls[3].args[1]["ref"], "refs/heads/valya/dependency-maintenance-123-1")
        self.assertEqual(calls[4].args[1]["base"], "main")
        self.assertIn("Known unresolved", calls[4].args[1]["body"])
        source = {**FILES, **initial}
        new_lock = {**LOCK, "foo": "1.3.0"}
        plan = dm.create_plan(
            EXISTING, FILES, source, audit(new_lock, {"bar": [vuln("B", "2.1")]}), 1, "2026-12-30"
        )
        api.reset_mock()
        discover.return_value = EXISTING
        resolve.return_value = (FILES, source)
        git_output.return_value = (BASE + "\n").encode()
        api.side_effect = [
            {"tree": {"sha": "c" * 40}},
            {"sha": "d" * 40},
            {"sha": "e" * 40},
            {"object": {"sha": SOURCE}},
            {},
            {"html_url": "https://github.com/veep2012/doc_mcp/pull/90"},
        ]
        self.assertTrue(dm.publish(plan, BASE, "124", "1").endswith("/90"))
        calls = api.call_args_list
        self.assertEqual(calls[2].args[1]["parents"], [SOURCE])
        self.assertEqual(calls[4].args[0], f"/repos/{dm.REPO}/git/refs/heads/{BRANCH}")
        self.assertEqual(calls[4].kwargs["method"], "PATCH")
        self.assertFalse(calls[4].args[1]["force"])
        self.assertEqual(calls[5].args[0], f"/repos/{dm.REPO}/pulls/90")
        self.assertIn("v1.1.6", calls[5].args[1]["title"])
        self.assertIn("foo", calls[5].args[1]["body"])

    @patch.object(dm, "git_files")
    @patch.object(dm, "git_output")
    def test_resolve_files_conflict(self, git_output, git_files):
        new = {**FILES, **dm.candidate(FILES, FILES, first_plan(), BASE)}
        paths = ("\0".join(p for p in dm.FILES if new[p] != FILES[p]) + "\0").encode()
        git_output.side_effect = [b"c" * 40 + b"\n", paths]
        git_files.side_effect = [FILES, FILES, new]
        base, merged = dm.resolve_files(EXISTING)
        self.assertEqual(base, FILES)
        self.assertEqual(merged["requirements.lock"], new["requirements.lock"])
        conflicting = {**FILES, "requirements.lock": b"foo==1.8.0\nbar==2.0\nBaz-Pkg==3.0\n"}
        git_output.side_effect = [b"c" * 40 + b"\n", b"requirements.lock\0"]
        git_files.side_effect = [conflicting, FILES, new]
        with self.assertRaisesRegex(ValueError, "both changed"):
            dm.resolve_files(EXISTING)
        git_output.side_effect = [b"c" * 40 + b"\n", b"scripts/dependency_maintenance.py\0"]
        git_files.side_effect = [FILES, FILES, new]
        with self.assertRaisesRegex(ValueError, "outside the maintenance allowlist"):
            dm.resolve_files(EXISTING)


if __name__ == "__main__":
    unittest.main()
