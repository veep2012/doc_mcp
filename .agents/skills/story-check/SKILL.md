---
name: story-check
description: Compare a GitHub issue or story with the current repository implementation, report scope discrepancies, and correct confirmed discrepancies locally when invoked with the explicit fix argument.
---

# Story Check

## Purpose

Verify that the current repository implementation matches the scope declared in a GitHub issue or story.

## Inputs and Mode

- Provide a GitHub issue URL or an unambiguous issue reference.
- `$story-check <issue-url>` runs a read-only review.
- `$story-check fix <issue-url>` authorizes local changes to resolve confirmed discrepancies in the implementation. Treat `fix` as a mode only when the user passes it explicitly as an argument. GitHub resources remain read-only in both modes.

## When To Use

Use this skill when:
- The user provides a GitHub issue URL or asks to check implementation against an issue.
- The user asks whether delivered work matches a story, acceptance criteria, or declared scope.
- The user asks for out-of-scope or missing implementation findings.

## Required Workflow

### 1. Resolve the declared scope

- Resolve the issue reference to its GitHub owner, repository, and issue number.
- Read the issue through the GitHub MCP tools first, as required by repository instructions.
- Use the issue title, body, acceptance criteria, and explicitly linked requirements as the declared scope.
- Use comments, labels, and linked pull requests as supporting context. Base requirements on the story and its explicitly linked requirements.
- If the issue cannot be read, report the exact access or retrieval error and stop before making scope claims.

### 2. Inspect the current implementation

- Check the working-tree status and relevant diff so uncommitted work is included in the review.
- Inspect the implementation files, tests, migrations, configuration, and documentation relevant to each requirement.
- Follow code paths far enough to verify behavior, not just the presence of a filename or symbol.
- Use tests and test scenarios as evidence, but do not treat a passing test alone as proof that the full story is implemented.
- Record precise evidence using repository-relative file paths and line numbers where available.

### 3. Compare scope to implementation

Classify every meaningful requirement as one of:
- **Implemented** — current behavior and supporting evidence satisfy the requirement.
- **Partially implemented** — some required behavior exists, but a stated condition, edge case, or acceptance criterion is missing.
- **Missing** — no sufficient implementation evidence was found.
- **Out of scope** — implementation adds behavior or files not supported by the declared issue scope.
- **Ambiguous** — the story is not specific enough to determine compliance; state the exact ambiguity.

Distinguish functional scope from incidental implementation details. Do not report normal refactoring, required tests, or documentation synchronization as out of scope unless they introduce user-visible behavior not justified by the story.

### 4. Apply fixes in `fix` mode

Skip this step in review mode or when there are no confirmed discrepancies.

- Implement missing requirements and complete partial ones with the smallest changes that satisfy the verified story. Update tests and documentation where the fix requires them.
- Correct confirmed out-of-scope behavior when it is attributable to the story work and can be changed safely. Preserve unrelated behavior and existing user changes. If ownership or intent is unclear, or the correction requires destructive action, report the finding and the decision or authorization needed.
- Leave ambiguous requirements pending and state the specific clarification needed. Keep the verified story as the scope for the fix.
- Follow the applicable skills required by `AGENTS.md`. Run focused checks for the changed behavior. Use `make test-unit` for broader unit coverage and `make test-smoke` when the change needs end-to-end verification. Use `make test` when both suites apply.
- Recheck the affected requirements against the resulting implementation. Report which discrepancies were fixed, which remain, and any verification limits.

### 5. Report results

Always print a concise comparison summary. If discrepancies exist, list each one with:
- Classification
- Requirement or story excerpt paraphrase
- Implementation evidence or missing evidence
- Impact or risk
- A focused follow-up recommendation for unresolved findings, or the correction and verification for fixed findings

If no discrepancies are found, state that the implementation is scope-aligned and identify the evidence reviewed. Do not claim certainty when the issue or implementation could not be fully inspected.

## Output Format

Use this structure:

```text
Scope: <issue URL and title>
Implementation examined: <branch/working-tree context and key areas>
Mode: Review | Fix
Overall status: Scope-aligned | Discrepancies found | Blocked | Ambiguous

Requirement comparison:
- <requirement>: Implemented | Partially implemented | Missing | Out of scope | Ambiguous

Discrepancies:
1. [<classification>] <short finding>
   Evidence: <issue requirement and repository evidence, or missing evidence>
   Impact: <why it matters>
   Resolution: <correction and verification, or focused follow-up>

Verification limits:
- <only material limitations; write “None” when applicable>
```

In fix mode, list the files changed and the checks run. Base the overall status on the final state. Review mode leaves repository files untouched. Commits and pushes require separate explicit authorization.
