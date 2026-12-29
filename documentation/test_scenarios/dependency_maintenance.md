# Dependency Maintenance Test Scenarios

## Document Control
- Status: Review
- Owner: Repository maintainers
- Reviewers: Repository maintainers
- Created: 2026-12-29
- Last Updated: 2026-12-29
- Version: v1.0

## Change Log
- 2026-12-29 | v1.0 | Defined automated vulnerability remediation, unsafe-input rejection, and publication boundary scenarios.

## Purpose
Verify that scheduled dependency maintenance proposes only narrowly scoped, tested security updates and never updates main.

## Scope
- In scope: audit interpretation, synchronized pin changes, plan validation, and publication guardrails.
- Out of scope: routine feature upgrades, changing the project version, merging PRs, and automatically resolving incompatible dependency graphs.

## Design / Behavior
### TS-DM-001: Healthy or repairable audit
- Preconditions: The audit contains exactly one result per locked dependency.
- Action: Interpret clean results or multiple advisories with available fixed versions.
- Expected result: No changes for a healthy lock; choose a conservative published fixed version for each affected dependency and preserve unrelated pins, comments, and line endings.

### TS-DM-002: Incomplete or unsupported audit
- Preconditions: A package is skipped, missing, duplicated, mismatched, or has an advisory without a supported newer fixed version.
- Action: Generate the proposed update plan.
- Expected result: Fail closed; do not publish a partial or speculative repair.

### TS-DM-003: Strict plan and synchronized manifests
- Preconditions: All three manifests contain only exact numeric pins, blank lines, and comments, with direct pins matching the lock.
- Action: Apply a plan bound to the checked-out main commit, including a dependency shared across manifests and a transitive dependency.
- Expected result: Only existing versions increase; direct pins remain synchronized and unrelated bytes are unchanged. Reject stale, malformed, downgraded, unknown, or injected plan contents and inconsistent manifests.

### TS-DM-004: Publication boundary
- Preconditions: A validated candidate has passed dependency installation, audit, and the complete test entry point; the publisher is mocked.
- Action: Publish using the scoped GitHub App identity.
- Expected result: Stale main or an existing open maintenance PR blocks publication. A successful publication creates a commit with only changed manifests, a distinct maintenance branch, and a PR targeting main; it never updates main, merges, or releases. No candidate code is executed in the publication job.

### Automated Test Mapping
| Scenario | Automated verification |
| --- | --- |
| TS-DM-001 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_audit_clean_and_repairs` |
| TS-DM-002 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_audit_fails_closed` |
| TS-DM-003 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_plan_and_manifest_validation` |
| TS-DM-004 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_publish_guards`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_publish_only_allowed_files`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_main_advances_before_publication` |

## Edge Cases
- A newer version may be incompatible with other pins or unavailable for this platform. The validation job must fail rather than widen remediation automatically.
- An existing open maintenance PR is left for the owner to review; the automation does not force-push or close it.
- The live App write path is verified separately through the protected main workflow after owner approval.

## References
- [Operations](../operations.md)
- [Dependency workflow](../../.github/workflows/dependency-maintenance.yml)
- [Maintenance implementation](../../scripts/dependency_maintenance.py)
