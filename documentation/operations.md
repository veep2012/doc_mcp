# Operations

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-03
- Version: v1.4

## Change Log
- 2026-12-03 | v1.4 | Documented append-or-refresh crawl behavior and the files needed to preserve search state.
- 2026-05-24 | v1.3 | Documented the optional crawl-and-vectorize chain, the standalone vectorizer debug behavior, and the inherited `--debug` path for chained crawl/vectorize runs.
- 2026-04-25 | v1.1 | Updated implementation references for package entry points.
- 2026-04-24 | v1.0 | Reformatted the operations guide and kept the normal workflow, recovery, and logging steps.

## Purpose
Describe the day-to-day operational workflow for refreshing a site, rebuilding indexes, and preserving runtime artifacts.

## Scope
- In scope:
  - The normal auth, crawl, and server startup sequence.
  - Recovery steps when a site or index needs a refresh.
- Out of scope:
  - Internal implementation details for crawling or indexing.
  - Per-site configuration values.

## Design / Behavior
### Normal Workflow
1. Configure a site in `config/sites.yaml`.
2. For a private site, create or verify its session with `docmcp-auth`. The crawl command also performs that check before crawling.
3. Crawl the site with `docmcp-crawl`.
4. Optionally chain the vector rebuild with `docmcp-crawl --vectorize` or run `docmcp-vectorize` afterward if you want the local vector sidecar refreshed.
5. Add `--debug` to the vectorizer command when you want chunk-level vector diagnostics. If you chain vectorization through `docmcp-crawl --debug --vectorize`, the vectorizer inherits the same debug mode.
6. Start `docmcp-server`.
7. Connect an MCP client and use `search_docs`, `list_pages`, or `fetch_page`.

### File Layout
- `storage/` holds session state and can be deleted if you want to re-authenticate.
- `index/` holds SQLite indexes and can be deleted if you want a full re-crawl.
- `config/sites.yaml` is the live site configuration file.
- `.env` holds local overrides and secrets.

### Rebuilding An Index
- For a clean rebuild, stop any process using the index and remove the site's configured keyword database. A normal recrawl updates rows by URL and retains pages the crawler no longer reaches.
- Re-authenticate if the session expired.
- Re-run the crawler.
- If you use semantic search, rebuild the vector sidecar with `docmcp-vectorize` or `docmcp-crawl --vectorize` after the crawl completes.

### Backups
- Back up the keyword SQLite index and its vector sidecar if you need to preserve both search modes. Keep the matching configuration so the restored server resolves the same indexes.
- Treat a saved Playwright session as a credential when backing up or moving it. The MCP server serves prebuilt indexes without using the browser session.

### Logging
- The server and CLIs use standard Python logging and print statements.
- Increase the server log level with:
```bash
MCP_LOG_LEVEL=DEBUG docmcp-server
```

## Edge Cases
- If a session file is missing, the next crawl run may need a fresh authentication step.
- If an index is deleted, search results disappear until the crawler repopulates it.
- If logging output is hard to read on Windows, use a UTF-8 capable terminal.

## References
- [Example site configuration](../config/sites.yaml.example)
- [auth_cli.py](../auth_cli.py)
- [crawl_cli.py](../crawl_cli.py)
- [src/docmcp/main.py](../src/docmcp/main.py)
