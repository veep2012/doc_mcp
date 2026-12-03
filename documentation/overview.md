# Overview

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-03
- Version: v1.6

## Change Log
- 2026-12-03 | v1.6 | Clarified which sites need a session and distinguished HTML and PDF processing.
- 2026-10-04 | v1.5 | Corrected the architecture flow to show that vectorization is optional and can run separately or be chained after a successful crawl.
- 2026-05-21 | v1.3 | Clarified the full MCP tool surface and the runtime env resolution behavior.
- 2026-05-20 | v1.2 | Noted the current CLI version/help behavior and the source-tree versus installed command model.
- 2026-04-25 | v1.1 | Updated architecture references for the docmcp package entry points and moved implementation modules.
- 2026-04-24 | v1.0 | Reformatted the architecture overview to the documentation standard and clarified the runtime flow.

## Purpose
Describe the end-to-end runtime shape of `doc-mcp`: authenticate to a documentation site, crawl and index the pages, then serve search and fetch tools over MCP.

## Scope
- In scope:
  - The main runtime stages and their data flow.
  - The core implementation files that participate in the pipeline.
- Out of scope:
  - Per-site configuration values.
  - CLI usage details that belong in the setup and operations docs.

## Design / Behavior
### Architecture
```mermaid
flowchart TD
  A["docmcp-auth"] --> B["storage/<site>.json"]
  B --> C["docmcp-crawl"]
  P["Public site"] --> C
  C --> D["index/<site>.db"]
  C --> V["docmcp-vectorize (optional)"]
  V --> D2["index/<site>.vec.db"]
  D --> E["docmcp-server"]
  D2 --> E
  E --> F["src/docmcp/tools.py"]
  F --> G["AI client over MCP stdio"]
```

### Main Components
- `docmcp-auth` starts the browser and saves the authenticated session state.
- `docmcp-crawl` opens the site in Playwright, walks the documentation tree, converts HTML to Markdown, and stores results in SQLite.
- `docmcp-vectorize` reads the crawl index after a crawl and writes the optional local vector sidecar.
- `docmcp-server` starts the MCP server in stdio mode through `src/docmcp/main.py`.
- `src/docmcp/tools.py` exposes the MCP tools used by clients.
- `src/docmcp/config/loader.py` loads `config/sites.yaml` and resolves `${ENV_VAR}` placeholders from the runtime `.env` plus process env.
- `src/docmcp/index_store.py` manages the SQLite schema, FTS5 index, and page upserts.
- The CLI entry points support `--help` and `--version` without forcing the browser-heavy auth or crawl imports unless they are needed.

### Data Flow
1. The user configures a site in `config/sites.yaml`.
2. For a site that requires authentication, `docmcp-auth` saves a browser session or validates the existing one. The crawler can also perform this step before starting.
3. The crawler opens the site and reuses a saved session when available.
4. The crawler stores normalized page URLs with converted HTML or extracted PDF text in SQLite.
5. The vectorizer can optionally build a local vector sidecar from the crawl index.
6. The MCP server reads from SQLite and, when available, the vector sidecar to return site lists, page lists, search results, or page content to AI clients.

### Storage Layout
- Sessions: `storage/<site>.json`
- Indexes: `index/<site>.db`
- Vector sidecars: `index/<site>.vec.db`
- Configuration: `config/sites.yaml`
- Local secrets and overrides: `.env`

## Edge Cases
- If an HTML page lands on a login-like URL during a crawl, the crawler stops and asks for re-authentication.
- If `markdownify` is missing, the crawler falls back to plain text extraction.

## References
- [authentication.md](authentication.md)
- [crawling.md](crawling.md)
- [mcp-server.md](mcp-server.md)
- [src/docmcp/main.py](../src/docmcp/main.py)
- [src/docmcp/tools.py](../src/docmcp/tools.py)
- [src/docmcp/config/loader.py](../src/docmcp/config/loader.py)
- [src/docmcp/index_store.py](../src/docmcp/index_store.py)
