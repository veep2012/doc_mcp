# Dependency Maintenance Test Scenarios

## Document Control
- Status: Review
- Owner: Repository maintainers
- Reviewers: Repository maintainers
- Created: 2026-12-29
- Last Updated: 2026-12-29
- Version: v1.0

## Change Log
- 2026-12-29 | v1.0 | Defined automated vulnerability remediation, unsafe-input rejection, partial repair, patch versioning, and in-place continuation of an open PR.

## Purpose
Verify that scheduled dependency maintenance proposes only narrowly scoped, tested security updates and never updates main or hides unresolved advisories.

## Scope
- In scope: audit interpretation, synchronized pin changes, plan validation, and publication guardrails.
- Out of scope: routine feature upgrades, changing the project version, merging PRs, and automatically resolving incompatible dependency graphs.

## Design / Behavior
### TS-DM-001: Healthy or repairable audit
- Preconditions: The audit contains exactly one result per locked dependency.
- Action: Interpret clean results or multiple advisories with available fixed versions.
- Expected result: No changes for a healthy lock; choose a conservative published fixed version for each affected dependency and preserve unrelated pins, comments, and line endings.

### TS-DM-002: Incomplete audit or partial repair
- Preconditions: Some packages have no supported newer fix, while others can be fixed; alternately, audit coverage is missing, duplicated, skipped, mismatched, or malformed.
- Action: Generate the proposed update plan and verify a fresh exact-lock candidate audit.
- Expected result: Repair only fully fixable packages and explicitly retain all advisory IDs on unchanged, unfixable packages. Reject new advisory IDs and any residual advisory on an updated package. Fail closed on an invalid/incomplete audit, unsafe candidate, or no available repair.

### TS-DM-003: Strict plan and synchronized manifests
- Preconditions: All three manifests contain only exact numeric pins, blank lines, and comments, with direct pins matching the lock.
- Action: Apply a plan bound to the checked-out main commit, including a dependency shared across manifests and a transitive dependency.
- Expected result: Only existing dependency versions increase; direct pins remain synchronized and unrelated bytes are unchanged. Bump the package patch version once and synchronize harness, contract, and documentation references. Reject stale, malformed, downgraded, unknown, or injected plan contents and inconsistent manifests.

### TS-DM-004: Publication boundary
- Preconditions: A validated candidate has passed dependency installation, audit, and the complete test entry point; the publisher is mocked.
- Action: Publish using the scoped GitHub App identity.
- Expected result: Stale main, unexpected PR identity/head, or overlapping base changes block publication. A new repair creates one App branch/PR targeting main. Further repairs fast-forward that same branch, preserving its patch version and previous repairs; non-overlapping main changes are incorporated and the entire candidate revalidated. Only allowed manifest and version-reference files change. Never update main, force-push, merge a PR, or release. No candidate code is executed in the publication job.

### Automated Test Mapping
| Scenario | Automated verification |
| --- | --- |
| TS-DM-001 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_audit_clean_and_partial_repairs` |
| TS-DM-002 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_audit_fails_closed`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_candidate_audit` |
| TS-DM-003 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_plan_and_manifest_validation`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_open_pr_keeps_release_version` |
| TS-DM-004 | `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_publish_guards`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_publish_new_and_existing`, `tests/test_dependency_maintenance.py::DependencyMaintenanceTests::test_resolve_files_conflict` |

## Edge Cases
- A newer version may be incompatible with other pins or unavailable for this platform. The validation job must fail rather than widen remediation automatically.
- An existing open maintenance PR accumulates later fixes at the same version. Its branch is never force-pushed and its PR is never closed or merged by the worker.
- The live App write path is verified separately through the protected main workflow after owner approval.

## References
- [Operations](../operations.md)
- [Dependency workflow](../../.github/workflows/dependency-maintenance.yml)
- [Maintenance implementation](../../scripts/dependency_maintenance.py)
