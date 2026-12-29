# Documentation Index

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-29
- Version: v1.10

## Change Log
- 2026-12-29 | v1.10 | Added dependency maintenance verification scenarios.
- 2026-10-04 | v1.9 | Added the index schema contract reference and its verification scenarios.
- 2026-08-15 | v1.8 | Added the dedicated harness testing guide.
- 2026-06-21 | v1.7 | Grouped the documentation index into getting started, runtime behavior, reference, and support sections and removed the obsolete semantic search planning page from the documentation index.
- 2026-05-24 | v1.5 | Added the sqlite vector query reference to the documentation index and moved the manual test scenarios link under `test_scenarios/`.
- 2026-05-09 | v1.3 | Added the story template to the documentation index.
- 2026-04-26 | v1.2 | Added the manual test scenarios document and documentation actualization state to the index.
- 2026-04-25 | v1.1 | Added the semantic search documentation to the index.
- 2026-04-24 | v1.0 | Reformatted the documentation index to the standard control/log layout and kept the navigation list current.

## Purpose
Provide a single entry point for all files in `documentation/` and make it easy to find the right page by topic.

## Scope
- In scope:
  - Navigation and file grouping for the documentation folder.
  - The maintenance rules that keep the index current.
- Out of scope:
  - The detailed content of each individual document.

## Design / Behavior
### Getting Started
- `index.md` - Documentation landing page and quick links.
- `installation.md` - Setup and first-run instructions.
- `overview.md` - High-level architecture and data flow for the documentation MCP server.
- `authentication.md` - Authentication session flow and Playwright login process.

### Runtime Behavior
- `crawling.md` - Crawler behavior, indexing flow, and crawl tuning.
- `mcp-server.md` - MCP server entry points and client connection details.
- `operations.md` - Operational workflow, maintenance, and runtime notes.

### Configuration And Reference
- `configuration.md` - Environment, site, and runtime configuration reference.
- `index_schema_contract.md` - Versioned, machine-readable keyword and vector index contract and maintenance rules.
- `sqlite_vector_queries.md` - sqlite3 shell commands and SQL examples for inspecting the local vector index.

### Testing And Support
- `harness_testing.md` - Detailed setup, execution, fixture, CI, artifact, and troubleshooting guide for packaged-version harness comparisons.
- `test_scenarios/manual-test-scenarios.md` - Manual QA checklist for setup, authentication, crawling, indexing, and MCP client smoke tests.
- `test_scenarios/testing_framework_test_scenarios.md` - Automated pytest and smoke scenario catalog for the repository test framework.
- `test_scenarios/dependency_maintenance.md` - Automated security remediation and publication boundary scenarios.
- `test_scenarios/index_schema_contract.md` - Contract verification scenarios and automated test mappings.
- `test_scenarios/testing_framework_guide.md` - External-QA instructions for running, diagnosing, and extending the pytest and smoke framework.
- `troubleshooting.md` - Common failure modes and recovery steps.

### Standards And Templates
- `_documentation_actualization_state.md` - Periodic documentation-refresh cadence state.
- `_documentation_standards.md` - Required structure and writing rules.
- `_documentation_template.md` - Base template for new documents.
- `_story_template.md` - Canonical structure for parent stories, sub-stories, and technical implementation stories.
- `_naming_convention.md` - Filename rules.
- `_documentation-index.md` - This index file.

### Maintenance Rules
- Add every new `documentation/*.md` file to this index in the same change.
- Keep entries lowercase to match naming convention.
- Keep helper/control files prefixed with `_`.
- Use `-` bullets for all index entries.

## Edge Cases
- If a new file is created without an index entry, the documentation set becomes inconsistent.
- If a file is renamed, update the index link in the same change.

## References
- [documentation/_documentation_standards.md](./_documentation_standards.md)
- [documentation/_documentation_template.md](./_documentation_template.md)
- [documentation/_naming_convention.md](./_naming_convention.md)
- [documentation/index.md](./index.md)
