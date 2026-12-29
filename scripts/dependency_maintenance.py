"""Fail-closed security-only dependency maintenance.

The plan is data, not executable code. Test and publish independently reconstruct
the same exact-pin replacements from the trusted base commit.
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import date
import tomllib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

REPO = "veep2012/doc_mcp"
BRANCH_PREFIX = "valya/dependency-maintenance-"
MANIFESTS = ("requirements.lock", "requirements.txt", "requirements-mcp.txt")
VERSION_FILES = (
    "pyproject.toml",
    ".env-harness",
    "schemas/index_schema_contract.json",
    "documentation/index_schema_contract.md",
    "documentation/harness_testing.md",
    "documentation/installation.md",
)
FILES = MANIFESTS + VERSION_FILES
ADVISORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
BOT = "valya-dependency-maintainer[bot]"
PIN = re.compile(r"([A-Za-z0-9][A-Za-z0-9_.-]*)==([0-9]+(?:\.[0-9]+)*)")
SHA = re.compile(r"[0-9a-f]{40}")
NUMBER = re.compile(r"[1-9][0-9]*")


def canonical(name: str) -> str:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
        raise ValueError("Unsupported dependency name")
    return re.sub(r"[-_.]+", "-", name).lower()


def version(value: str) -> tuple[int, ...]:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
        raise ValueError("Unsupported version; manual remediation required")
    parts = [int(part) for part in value.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def parse_pins(content: bytes) -> dict[str, str]:
    pins = {}
    for raw in content.decode("utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = PIN.fullmatch(raw)
        if match is None:
            raise ValueError("Manifest contains more than exact numeric pins")
        name, value = match.groups()
        key = canonical(name)
        if key in pins:
            raise ValueError(f"Duplicate pin for {key}")
        pins[key] = value
    return pins


def get_manifests(root: Path) -> dict[str, bytes]:
    return {name: (root / name).read_bytes() for name in MANIFESTS}


def validate_manifests(manifests: dict[str, bytes]) -> dict[str, str]:
    if set(manifests) != set(MANIFESTS):
        raise ValueError("Unexpected manifest set")
    lock = parse_pins(manifests[MANIFESTS[0]])
    if not lock:
        raise ValueError("Empty lock")
    for filename in MANIFESTS[1:]:
        for name, pinned in parse_pins(manifests[filename]).items():
            if lock.get(name) != pinned:
                raise ValueError(f"Direct pin {name} disagrees with lock")
    return lock


def audit_packages(lock: dict[str, str], audit: Any) -> dict[str, list[dict]]:
    if not isinstance(audit, dict) or not isinstance(audit.get("dependencies"), list):
        raise ValueError("Incomplete audit output")
    if audit.get("fixes"):
        raise ValueError("Audit must not perform fixes")
    packages = {}
    for package in audit["dependencies"]:
        if not isinstance(package, dict):
            raise ValueError("Malformed audit dependency")
        name = canonical(package.get("name"))
        if name in packages or name not in lock or package.get("version") != lock[name]:
            raise ValueError(f"Unexpected or mismatched audit dependency: {name}")
        vulns = package.get("vulns")
        if "skip_reason" in package or not isinstance(vulns, list):
            raise ValueError(f"Audit could not verify {name}")
        ids = set()
        for vulnerability in vulns:
            if not isinstance(vulnerability, dict):
                raise ValueError("Malformed advisory")
            advisory = vulnerability.get("id")
            fixes = vulnerability.get("fix_versions")
            if (
                not isinstance(advisory, str)
                or not ADVISORY.fullmatch(advisory)
                or advisory in ids
                or not isinstance(fixes, list)
                or any(not isinstance(fix, str) for fix in fixes)
            ):
                raise ValueError(f"Malformed or duplicate advisory for {name}")
            ids.add(advisory)
        packages[name] = vulns
    if set(packages) != set(lock):
        raise ValueError("Audit did not cover every locked dependency")
    return packages


def plan_updates(lock: dict[str, str], audit: Any) -> tuple[dict[str, str], dict[str, list[str]]]:
    updates, unresolved = {}, {}
    for name, vulns in audit_packages(lock, audit).items():
        minimums = []
        for vulnerability in vulns:
            choices = []
            for fix in vulnerability["fix_versions"]:
                try:
                    if version(fix) > version(lock[name]):
                        choices.append(fix)
                except ValueError:
                    # Unsupported versions require manual judgement, not a speculative update.
                    continue
            if choices:
                minimums.append(min(choices, key=version))
        if vulns and len(minimums) == len(vulns):
            updates[name] = max(minimums, key=version)
        elif vulns:
            # Keep this package unchanged, including every advisory on it.
            unresolved[name] = sorted(v["id"] for v in vulns)
    return updates, unresolved


def patch_version(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError("Package/contract version must be a plain semantic version")
    major, minor, patch = map(int, value.split("."))
    return f"{major}.{minor}.{patch + 1}"


def package_version(files: dict[str, bytes]) -> str:
    value = tomllib.loads(files["pyproject.toml"].decode())["project"]["version"]
    patch_version(value)
    return value


def validate_context(context: Any) -> dict:
    if not isinstance(context, dict) or set(context) != {"base", "source", "branch", "pr_number"}:
        raise ValueError("Unexpected branch context")
    if any(
        not isinstance(context[k], str) or not SHA.fullmatch(context[k]) for k in ("base", "source")
    ):
        raise ValueError("Invalid source or base")
    branch, number = context["branch"], context["pr_number"]
    if branch is None and number is None:
        if context["source"] != context["base"]:
            raise ValueError("New PR must start at main")
    elif (
        not isinstance(branch, str)
        or not re.fullmatch(re.escape(BRANCH_PREFIX) + r"[1-9][0-9]*-[1-9][0-9]*", branch)
        or type(number) is not int
        or number < 1
        or context["source"] == context["base"]
    ):
        raise ValueError("Invalid existing maintenance PR")
    return context


def create_plan(context, main_files, source_files, audit, audit_exit_code, plan_date):
    validate_context(context)
    lock = validate_manifests({p: source_files[p] for p in MANIFESTS})
    updates, unresolved = plan_updates(lock, audit)
    if bool(updates or unresolved) != bool(audit_exit_code):
        raise ValueError("Audit exit status and dependency results disagree")
    old, current = package_version(main_files), package_version(source_files)
    expected = patch_version(old)
    if context["branch"] is None and current != old:
        raise ValueError("Unexpected version on new candidate")
    if context["branch"] is not None and current != expected:
        raise ValueError("Open PR version no longer matches the next patch of main")
    release = {"from": current, "to": expected, "date": plan_date} if updates else None
    return {**context, "updates": updates, "unresolved": unresolved, "release": release}


def validate_plan(plan: Any, main_files: dict, source_files: dict, base: str) -> dict[str, str]:
    fields = {"base", "source", "branch", "pr_number"}
    if not isinstance(plan, dict) or set(plan) != fields | {"updates", "unresolved", "release"}:
        raise ValueError("Unexpected plan structure")
    context = validate_context({key: plan[key] for key in fields})
    if context["base"] != base:
        raise ValueError("Plan does not match the trusted base")
    lock = validate_manifests({p: source_files[p] for p in MANIFESTS})
    updates = plan["updates"]
    unresolved = plan["unresolved"]
    if not isinstance(updates, dict) or not isinstance(unresolved, dict):
        raise ValueError("Invalid update or unresolved mapping")
    for name, target in updates.items():
        if name not in lock or canonical(name) != name or version(target) <= version(lock[name]):
            raise ValueError(f"Invalid pin update: {name}")
    main_lock = validate_manifests({p: main_files[p] for p in MANIFESTS})
    for name, ids in unresolved.items():
        if (
            name not in lock
            or name in updates
            or lock[name] != main_lock.get(name)
            or not isinstance(ids, list)
            or not ids
            or any(not isinstance(i, str) or not ADVISORY.fullmatch(i) for i in ids)
            or ids != sorted(set(ids))
        ):
            raise ValueError("Invalid unresolved advisory mapping")
    old, current = package_version(main_files), package_version(source_files)
    expected = patch_version(old)
    if current != (old if context["branch"] is None else expected):
        raise ValueError("Source version is inconsistent with main and PR state")
    release = plan["release"]
    if not updates:
        if release is not None:
            raise ValueError("Empty plan cannot change release version")
    else:
        if (
            not isinstance(release, dict)
            or set(release) != {"from", "to", "date"}
            or release["from"] != current
            or release["to"] != expected
            or not isinstance(release["date"], str)
            or date.fromisoformat(release["date"]).isoformat() != release["date"]
        ):
            raise ValueError("Invalid patch version plan")
    return updates


def verify_candidate_audit(lock: dict[str, str], audit: Any, plan: dict, audit_exit_code: int):
    residual = {
        name: sorted(v["id"] for v in vulns)
        for name, vulns in audit_packages(lock, audit).items()
        if vulns
    }
    if bool(residual) != bool(audit_exit_code):
        raise ValueError("Candidate audit exit status and results disagree")
    for name, ids in residual.items():
        if name in plan["updates"] or not set(ids) <= set(plan["unresolved"].get(name, [])):
            raise ValueError(f"Candidate has new or unremediated fixable advisory: {name}")
    return residual


def replace_pins(content: bytes, updates: dict[str, str]) -> bytes:
    chunks = []
    for raw in content.splitlines(keepends=True):
        # Retain byte-for-byte comments, whitespace and CRLF/LF line endings.
        line = raw.rstrip(b"\r\n")
        match = PIN.fullmatch(line.decode("utf-8"))
        if match:
            name, _ = match.groups()
            if canonical(name) in updates:
                line = f"{name}=={updates[canonical(name)]}".encode()
                raw = line + raw[len(raw.rstrip(b"\r\n")) :]
        chunks.append(raw)
    return b"".join(chunks)


def replace_exact(content: bytes, old: str, new: str, count: int = 1) -> bytes:
    if content.count(old.encode()) != count:
        raise ValueError(f"Expected {count} exact version references: {old}")
    return content.replace(old.encode(), new.encode())


def bump_document(content: bytes, day: str, note: str) -> bytes:
    text = content.decode()
    version_match = re.search(r"(?m)^- Version: v([0-9]+)\.([0-9]+)$", text)
    date_match = re.search(r"(?m)^- Last Updated: ([0-9-]+)$", text)
    if not version_match or not date_match or "## Change Log\n" not in text:
        raise ValueError("Unexpected document control or change log")
    if date.fromisoformat(day) < date.fromisoformat(date_match.group(1)):
        raise ValueError("Document update date would move backward")
    old_version = version_match.group(0)
    if date_match.group(1) == day:
        pattern = re.compile(rf"(?m)^- {re.escape(day)} \| v[0-9]+\.[0-9]+ \| .+$")
        matches = pattern.findall(text)
        if len(matches) != 1:
            raise ValueError("Expected one existing same-day change log entry")
        text = text.replace(matches[0], matches[0] + " " + note)
    else:
        new_version = f"v{version_match.group(1)}.{int(version_match.group(2)) + 1}"
        text = text.replace(old_version, f"- Version: {new_version}", 1)
        text = text.replace(date_match.group(0), f"- Last Updated: {day}", 1)
        text = text.replace(
            "## Change Log\n", f"## Change Log\n- {day} | {new_version} | {note}\n", 1
        )
    return text.encode()


def bump_release(files: dict[str, bytes], release: dict) -> dict[str, bytes]:
    old, new, day = release["from"], release["to"], release["date"]
    if old == new:
        return {}
    out = {}
    out["pyproject.toml"] = replace_exact(
        files["pyproject.toml"], f'version = "{old}"', f'version = "{new}"'
    )
    old_wheel, new_wheel = (
        f"doc_mcp_no_crawler-{old}-py3-none-any.whl",
        f"doc_mcp_no_crawler-{new}-py3-none-any.whl",
    )
    out[".env-harness"] = replace_exact(
        files[".env-harness"],
        f"HARNESS_CURRENT_WHEEL=dist/{old_wheel}",
        f"HARNESS_CURRENT_WHEEL=dist/{new_wheel}",
    )
    schema = files["schemas/index_schema_contract.json"]
    schema_data = json.loads(schema)
    contract = schema_data["contract_version"]
    if schema_data["doc_mcp_releases"]["compatible"] != old:
        raise ValueError("Index contract producer version does not match package")
    new_contract = patch_version(contract)
    schema = replace_exact(
        schema, f'"contract_version": "{contract}"', f'"contract_version": "{new_contract}"'
    )
    schema = replace_exact(schema, f'"compatible": "{old}"', f'"compatible": "{new}"')
    schema = replace_exact(schema, f"produced by doc_mcp {old};", f"produced by doc_mcp {new};")
    out["schemas/index_schema_contract.json"] = schema
    index_doc = files["documentation/index_schema_contract.md"]
    index_doc = replace_exact(index_doc, f"field identifies `{old}`", f"field identifies `{new}`")
    index_doc = replace_exact(
        index_doc,
        f"current contract version is `{contract}`",
        f"current contract version is `{new_contract}`",
    )
    out["documentation/index_schema_contract.md"] = bump_document(
        index_doc,
        day,
        f"Aligned the producer compatibility declaration with security patch {new}; schema verification is required.",
    )
    harness_doc = files["documentation/harness_testing.md"]
    harness_doc = replace_exact(
        harness_doc, f"and {old} current configuration", f"and {new} current configuration"
    )
    harness_doc = replace_exact(harness_doc, old_wheel, new_wheel)
    out["documentation/harness_testing.md"] = bump_document(
        harness_doc, day, f"Updated current wheel references to {new}."
    )
    installation = replace_exact(files["documentation/installation.md"], old_wheel, new_wheel)
    out["documentation/installation.md"] = bump_document(
        installation, day, f"Updated the MCP-only wheel example to {new}."
    )
    return out


def candidate(
    main_files: dict[str, bytes], source_files: dict[str, bytes], plan: Any, base: str
) -> dict[str, bytes]:
    updates = validate_plan(plan, main_files, source_files, base)
    changed = dict(source_files)
    for name in MANIFESTS:
        changed[name] = replace_pins(source_files[name], updates)
    if updates:
        changed.update(bump_release(source_files, plan["release"]))
    validate_manifests({p: changed[p] for p in MANIFESTS})
    return {name: content for name, content in changed.items() if content != main_files[name]}


def git_output(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def git_files(sha: str) -> dict[str, bytes]:
    if not SHA.fullmatch(sha):
        raise ValueError("Invalid revision")
    result = {}
    for path in FILES:
        entry = git_output("ls-tree", sha, "--", path).decode()
        if not entry.startswith("100644 blob "):
            raise ValueError(f"Unexpected file mode or missing file: {path}")
        result[path] = git_output("show", f"{sha}:{path}")
    return result


def validate_existing_diff(
    ancestor_files: dict[str, bytes], source_files: dict[str, bytes]
) -> None:
    old_lock = validate_manifests({p: ancestor_files[p] for p in MANIFESTS})
    source_lock = validate_manifests({p: source_files[p] for p in MANIFESTS})
    if set(old_lock) != set(source_lock):
        raise ValueError("Open PR changes dependency membership")
    updates = {name: value for name, value in source_lock.items() if value != old_lock[name]}
    if not updates or any(
        version(target) <= version(old_lock[name]) for name, target in updates.items()
    ):
        raise ValueError("Open PR has no valid increasing dependency updates")
    old, new = package_version(ancestor_files), package_version(source_files)
    if new != patch_version(old):
        raise ValueError("Open PR patch version is not reproducible")
    date_match = re.search(
        rb"(?m)^- Last Updated: ([0-9-]+)$", source_files["documentation/index_schema_contract.md"]
    )
    if not date_match:
        raise ValueError("Open PR version documentation is invalid")
    expected = dict(ancestor_files)
    for path in MANIFESTS:
        expected[path] = replace_pins(ancestor_files[path], updates)
    expected.update(
        bump_release(ancestor_files, {"from": old, "to": new, "date": date_match.group(1).decode()})
    )
    if expected != source_files:
        raise ValueError(
            "Open PR contains non-reproducible changes; manual reconciliation required"
        )


def resolve_files(context: dict) -> tuple[dict[str, bytes], dict[str, bytes]]:
    validate_context(context)
    main_files = git_files(context["base"])
    if context["source"] == context["base"]:
        return main_files, dict(main_files)
    ancestor = git_output("merge-base", context["base"], context["source"]).decode().strip()
    ancestor_files = git_files(ancestor)
    source_files = git_files(context["source"])
    paths = set(
        git_output("diff", "--no-renames", "--name-only", "-z", ancestor, context["source"])
        .decode()
        .split("\0")
    ) - {""}
    if not paths <= set(FILES):
        raise ValueError("Open PR contains changes outside the maintenance allowlist")
    validate_existing_diff(ancestor_files, source_files)
    combined = dict(main_files)
    for path in paths:
        if main_files[path] not in (ancestor_files[path], source_files[path]):
            raise ValueError(
                f"Main and maintenance PR both changed {path}; manual reconciliation required"
            )
        combined[path] = source_files[path]
    return main_files, combined


def discover_context(base: str) -> dict:
    if api(f"/repos/{REPO}/git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("Main advanced; rerun")
    matches = []
    for page in api(f"/repos/{REPO}/pulls?state=open&per_page=100", paginate=True):
        for pr in page:
            head = pr["head"]
            if (
                head.get("repo")
                and head["repo"]["full_name"] == REPO
                and head["ref"].startswith(BRANCH_PREFIX)
            ):
                if pr["user"]["login"] != BOT or pr["base"]["ref"] != "main":
                    raise ValueError("Unexpected open maintenance PR identity or target")
                matches.append(pr)
    if len(matches) > 1:
        raise ValueError("Multiple open maintenance PRs; manual reconciliation required")
    if not matches:
        return {"base": base, "source": base, "branch": None, "pr_number": None}
    pr = matches[0]
    return validate_context(
        {
            "base": base,
            "source": pr["head"]["sha"],
            "branch": pr["head"]["ref"],
            "pr_number": pr["number"],
        }
    )


def git_head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def api(path: str, body: dict | None = None, paginate: bool = False, method: str = "POST") -> Any:
    command = ["gh", "api", path]
    if paginate:
        command += ["--paginate", "--slurp"]
    if body is not None:
        command += ["--method", method, "--input", "-"]
    output = subprocess.run(
        command,
        input=json.dumps(body) if body is not None else None,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    return json.loads(output)


def plan_context(plan: dict) -> dict:
    return validate_context({key: plan[key] for key in ("base", "source", "branch", "pr_number")})


def publish(plan: Any, base: str, run: str, attempt: str) -> str:
    if not NUMBER.fullmatch(run) or not NUMBER.fullmatch(attempt):
        raise ValueError("Invalid run identifier")
    context = plan_context(plan)
    if discover_context(base) != context:
        raise ValueError("Maintenance PR state changed; rerun")
    main_files, source_files = resolve_files(context)
    changes = candidate(main_files, source_files, plan, base)
    if not plan["updates"] or not changes:
        raise ValueError("Cannot publish an empty plan")
    prefix = f"/repos/{REPO}"
    parent = api(f"{prefix}/git/commits/{base}")
    tree = api(
        f"{prefix}/git/trees",
        {
            "base_tree": parent["tree"]["sha"],
            "tree": [
                {"path": path, "mode": "100644", "type": "blob", "content": data.decode("utf-8")}
                for path, data in changes.items()
            ],
        },
    )
    source = context["source"]
    parents = [source]
    if source != base and git_output("merge-base", base, source).decode().strip() != base:
        parents.append(base)
    commit = api(
        f"{prefix}/git/commits",
        {
            "message": "valya-dependency-maintainer: Security dependency updates",
            "tree": tree["sha"],
            "parents": parents,
        },
    )
    if discover_context(base) != context:
        raise ValueError("Main or maintenance PR changed during preparation; rerun")
    final_files = {**main_files, **changes}
    old_lock = parse_pins(main_files["requirements.lock"])
    final_lock = parse_pins(final_files["requirements.lock"])
    changed_pins = [
        f"- `{name}`: `{old_lock[name]}` → `{value}`"
        for name, value in sorted(final_lock.items())
        if old_lock.get(name) != value
    ]
    residual = [f"- `{name}`: {', '.join(ids)}" for name, ids in sorted(plan["unresolved"].items())]
    target_version = package_version(final_files)
    body = "\n".join(
        [
            "Automated security-only proposal from the protected dependency workflow.",
            f"Package patch version: `{package_version(main_files)}` → `{target_version}`.",
            "",
            "### Accumulated pin updates",
            *changed_pins,
            "",
            "### Known unresolved baseline advisories (not suppressed)",
            *(residual or ["None."]),
            "",
            "Candidate passed pip check, exact-lock differential audit and make test before publication.",
            "The candidate audit rejects all new advisories and any advisory remaining on updated packages.",
            "If residual advisories remain, ordinary make audit stays red. Review audit evidence and PR CI.",
            f"Workflow: https://github.com/{REPO}/actions/runs/{run}",
            "No automatic merge or release. Existing PR is updated in place without another version bump.",
        ]
    )
    branch = context["branch"] or f"{BRANCH_PREFIX}{run}-{attempt}"
    title = f"Security dependency updates: v{target_version} (Valya)"
    if context["branch"] is None:
        api(f"{prefix}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit["sha"]})
        pr = api(f"{prefix}/pulls", {"title": title, "head": branch, "base": "main", "body": body})
    else:
        # No force, no branch replacement, and no new PR while the prior one remains open.
        if api(f"{prefix}/git/ref/heads/{branch}")["object"]["sha"] != source:
            raise ValueError("Maintenance branch changed; rerun")
        api(
            f"{prefix}/git/refs/heads/{branch}",
            {"sha": commit["sha"], "force": False},
            method="PATCH",
        )
        pr = api(
            f"{prefix}/pulls/{context['pr_number']}", {"title": title, "body": body}, method="PATCH"
        )
    return pr["html_url"]


def write_files(root: Path, files: dict[str, bytes]) -> None:
    if not set(files) <= set(FILES):
        raise ValueError("Unexpected write path")
    for filename, data in files.items():
        (root / filename).write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--context", type=Path, required=True)
    build = sub.add_parser("plan")
    build.add_argument("--context", type=Path, required=True)
    build.add_argument("--audit", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--audit-exit-code", type=int, choices=(0, 1), required=True)
    build.add_argument("--github-output", type=Path, required=True)
    for command in ("apply", "verify", "publish"):
        action = sub.add_parser(command)
        action.add_argument("--plan", type=Path, required=True)
        if command == "publish":
            action.add_argument("--run", required=True)
            action.add_argument("--attempt", required=True)
        if command == "verify":
            action.add_argument("--audit", type=Path, required=True)
            action.add_argument("--audit-exit-code", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    root = Path.cwd()
    base = git_head()
    if args.command == "prepare":
        context = discover_context(base)
        _, source_files = resolve_files(context)
        write_files(root, source_files)
        args.context.write_text(json.dumps(context) + "\n")
        print(
            f"Planning against {'existing PR ' + str(context['pr_number']) if context['branch'] else 'main'}"
        )
        return
    if args.command == "plan":
        context = json.loads(args.context.read_text())
        if context["base"] != base:
            raise ValueError("Preparation base changed")
        main_files, source_files = resolve_files(context)
        if get_manifests(root) != {p: source_files[p] for p in MANIFESTS}:
            raise ValueError("Prepared manifests differ from trusted source")
        plan = create_plan(
            context,
            main_files,
            source_files,
            json.loads(args.audit.read_text()),
            args.audit_exit_code,
            date.today().isoformat(),
        )
        candidate(main_files, source_files, plan, base)
        args.output.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
        with args.github_output.open("a") as output:
            output.write(f"has_changes={'true' if plan['updates'] else 'false'}\n")
            output.write(f"plan_sha={hashlib.sha256(args.output.read_bytes()).hexdigest()}\n")
        print(
            f"Security plan: {len(plan['updates'])} fixable packages; {len(plan['unresolved'])} unresolved packages."
        )
        for name, ids in sorted(plan["unresolved"].items()):
            print(f"Unresolved {name}: {', '.join(ids)}")
        if plan["unresolved"] and not plan["updates"]:
            raise ValueError("No supported security updates; investigate unresolved packages")
        return
    plan = json.loads(args.plan.read_text())
    main_files, source_files = resolve_files(plan_context(plan))
    changes = candidate(main_files, source_files, plan, base)
    if not plan["updates"] or not changes:
        raise ValueError("Empty candidate")
    if args.command == "apply":
        write_files(root, changes)
    elif args.command == "verify":
        expected = {**main_files, **changes}
        if any((root / path).read_bytes() != data for path, data in expected.items()):
            raise ValueError("Candidate files differ from validated plan")
        lock = validate_manifests({p: expected[p] for p in MANIFESTS})
        residual = verify_candidate_audit(
            lock, json.loads(args.audit.read_text()), plan, args.audit_exit_code
        )
        print("Candidate differential audit PASS. Residual vulnerabilities are NOT suppressed:")
        print(json.dumps(residual, indent=2, sort_keys=True))
    else:
        print(publish(plan, base, args.run, args.attempt))


if __name__ == "__main__":
    main()
