"""Fail-closed security-only dependency maintenance.

The plan is data, not executable code. Test and publish independently reconstruct
the same exact-pin replacements from the trusted base commit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

REPO = "veep2012/doc_mcp"
BRANCH_PREFIX = "valya/dependency-maintenance-"
MANIFESTS = ("requirements.lock", "requirements.txt", "requirements-mcp.txt")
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


def plan_updates(lock: dict[str, str], audit: Any) -> dict[str, str]:
    if not isinstance(audit, dict) or not isinstance(audit.get("dependencies"), list):
        raise ValueError("Incomplete audit output")
    if audit.get("fixes"):
        raise ValueError("Audit must not perform fixes")
    seen = set()
    updates = {}
    for package in audit["dependencies"]:
        if not isinstance(package, dict):
            raise ValueError("Malformed audit dependency")
        name = canonical(package.get("name"))
        if name in seen or name not in lock or package.get("version") != lock[name]:
            raise ValueError(f"Unexpected or mismatched audit dependency: {name}")
        if "skip_reason" in package or not isinstance(package.get("vulns"), list):
            raise ValueError(f"Audit could not verify {name}")
        seen.add(name)
        minimums = []
        for vulnerability in package["vulns"]:
            fixes = vulnerability.get("fix_versions")
            if not isinstance(fixes, list) or not fixes:
                raise ValueError(f"No known fixed version for {name}")
            # Reject non-numeric or non-increasing proposals, rather than guessing.
            choices = [fix for fix in fixes if version(fix) > version(lock[name])]
            if not choices:
                raise ValueError(f"No supported newer fixed version for {name}")
            minimums.append(min(choices, key=version))
        if minimums:
            updates[name] = max(minimums, key=version)
    if seen != set(lock):
        raise ValueError("Audit did not cover every locked dependency")
    return updates


def validate_plan(plan: Any, base: str, lock: dict[str, str]) -> dict[str, str]:
    if not isinstance(plan, dict) or set(plan) != {"base", "updates"}:
        raise ValueError("Unexpected plan structure")
    if not isinstance(base, str) or not SHA.fullmatch(base) or plan["base"] != base:
        raise ValueError("Plan does not match the trusted base")
    updates = plan["updates"]
    if not isinstance(updates, dict):
        raise ValueError("Invalid update mapping")
    for name, target in updates.items():
        if name not in lock or canonical(name) != name or version(target) <= version(lock[name]):
            raise ValueError(f"Invalid pin update: {name}")
    return updates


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


def candidate(manifests: dict[str, bytes], plan: Any, base: str) -> dict[str, bytes]:
    updates = validate_plan(plan, base, validate_manifests(manifests))
    changed = {name: replace_pins(content, updates) for name, content in manifests.items()}
    validate_manifests(changed)
    return {name: content for name, content in changed.items() if content != manifests[name]}


def git_head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def api(path: str, body: dict | None = None, paginate: bool = False) -> Any:
    command = ["gh", "api", path]
    if paginate:
        command += ["--paginate", "--slurp"]
    if body is not None:
        command += ["--method", "POST", "--input", "-"]
    output = subprocess.run(
        command,
        input=json.dumps(body) if body is not None else None,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    return json.loads(output)


def publish(root: Path, plan: Any, base: str, run: str, attempt: str) -> str:
    if not NUMBER.fullmatch(run) or not NUMBER.fullmatch(attempt):
        raise ValueError("Invalid run identifier")
    changes = candidate(get_manifests(root), plan, base)
    if not changes:
        raise ValueError("Cannot publish an empty plan")
    prefix = f"/repos/{REPO}"
    if api(f"{prefix}/git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("Main advanced; rerun against the new base")
    pages = api(f"{prefix}/pulls?state=open&per_page=100", paginate=True)
    for page in pages:
        for pr in page:
            head = pr["head"]
            if head.get("repo") and head["repo"]["full_name"] == REPO:
                if head["ref"].startswith(BRANCH_PREFIX):
                    raise ValueError("An open maintenance PR already exists; review it first")
    parent = api(f"{prefix}/git/commits/{base}")
    tree = api(
        f"{prefix}/git/trees",
        {
            "base_tree": parent["tree"]["sha"],
            "tree": [
                {
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "content": data.decode("utf-8"),
                }
                for path, data in changes.items()
            ],
        },
    )
    commit = api(
        f"{prefix}/git/commits",
        {
            "message": "valya-dependency-maintainer: Security dependency updates",
            "tree": tree["sha"],
            "parents": [base],
        },
    )
    branch = f"{BRANCH_PREFIX}{run}-{attempt}"
    # Check main again before creating a ref. GitHub's PR CI will revalidate the PR.
    if api(f"{prefix}/git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("Main advanced during preparation; rerun")
    api(f"{prefix}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit["sha"]})
    descriptions = [f"- `{name}`: `{target}`" for name, target in sorted(plan["updates"].items())]
    pr = api(
        f"{prefix}/pulls",
        {
            "title": "Security dependency updates (Valya)",
            "head": branch,
            "base": "main",
            "body": "\n".join(
                [
                    "Automated security-only proposal from the protected dependency workflow.",
                    "",
                    *descriptions,
                    "",
                    "Candidate passed pip check, make audit and make test before publication.",
                    f"Workflow: https://github.com/{REPO}/actions/runs/{run}",
                    "Review PR CI before owner merge. No automatic merge or release.",
                ]
            ),
        },
    )
    return pr["html_url"]


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("plan")
    build.add_argument("--audit", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--audit-exit-code", type=int, choices=(0, 1), required=True)
    build.add_argument("--github-output", type=Path, required=True)
    for command in ("apply", "publish"):
        action = sub.add_parser(command)
        action.add_argument("--plan", type=Path, required=True)
        if command == "publish":
            action.add_argument("--run", required=True)
            action.add_argument("--attempt", required=True)
    args = parser.parse_args()
    root = Path.cwd()
    base = git_head()
    manifests = get_manifests(root)
    if args.command == "plan":
        updates = plan_updates(validate_manifests(manifests), json.loads(args.audit.read_text()))
        if bool(updates) != bool(args.audit_exit_code):
            raise ValueError("Audit exit status and dependency results disagree")
        plan = {"base": base, "updates": updates}
        candidate(manifests, plan, base)
        args.output.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
        with args.github_output.open("a") as output:
            output.write(f"has_changes={'true' if updates else 'false'}\n")
            output.write(f"plan_sha={hashlib.sha256(args.output.read_bytes()).hexdigest()}\n")
        print(f"Security plan: {len(updates)} affected dependencies.")
    else:
        plan = json.loads(args.plan.read_text())
        if args.command == "apply":
            changes = candidate(manifests, plan, base)
            if not changes:
                raise ValueError("Empty candidate")
            for filename, data in changes.items():
                (root / filename).write_bytes(data)
        else:
            print(publish(root, plan, base, args.run, args.attempt))


if __name__ == "__main__":
    main()
