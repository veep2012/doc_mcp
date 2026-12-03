# MCP Server

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-03
- Version: v3.2

## Change Log
- 2026-12-03 | v3.2 | Documented embedded version reporting for full and MCP-only wheels. Corrected search ordering, result limits, tool responses, and index access guidance.
- 2026-10-04 | v3.1 | Linked the canonical machine-readable keyword and vector index schema contract.
- 2026-08-15 | v3.0 | Consolidated packaged-version harness instructions in the dedicated harness testing guide and kept this reference as a cross-link.
- 2026-08-02 | v2.3 | Added the packaged-wheel MCP version comparison harness, its safe configuration, fixtures, diagnostics, and CI usage.
- 2026-06-21 | v2.2 | Defined the vector sidecar compatibility contract with strict schema-version checks, deterministic keyword fallback reasons, rebuild-based migration guidance, crawl-fingerprint stale detection based on source content hashes and crawl timestamps, and release-facing search contract wording.
- 2026-06-14 | v1.9 | Documented vector-search fallback to keyword for missing, stale, incompatible, unreadable, and empty sidecars.
- 2026-06-13 | v1.8 | Clarified hybrid degradation logging and same-page keyword preservation semantics.
- 2026-06-06 | v1.7 | Documented the experimental `0.99.3` hybrid `search_docs` behavior, including mode selection, source labels, and keyword fallback when the vector sidecar is missing or unreadable.
- 2026-05-24 | v1.6 | Corrected the historical search_docs contract entry, kept the current `0.99.2` response contract documentation, and bumped the document control record.
- 2026-05-21 | v1.5 | Documented the server log-level environment variable, added current server version/help guidance, and clarified startup diagnostics.
- 2026-05-17 | v1.4 | Clarified that `search_docs` is keyword-only today, that the vector search counters remain zero until a vector backend is added, that `score` is an ordinal value derived from result order rather than a semantic relevance score, and that lookup failures return structured JSON.
- 2026-05-09 | v1.3 | Documented the experimental `0.99.1` JSON response contract for `search_docs`.
- 2026-04-25 | v1.2 | Added VS Code GitHub Copilot MCP setup instructions with the stable wheel-installed docmcp-server entry point and workspace runtime env values.
- 2026-04-24 | v1.0 | Reformatted the MCP server reference and clarified stdio startup, tools, and client wiring.

## Purpose
Describe the stdio MCP server entry point, the tools it exposes, and the client setup required to launch it.

## Scope
- In scope:
  - The server entry point and script command.
  - The tools exposed to MCP clients.
- Out of scope:
  - Internal storage implementation details.
  - Site-specific crawling or authentication workflows.

## Design / Behavior
### Start The Server
```bash
docmcp-server
```

Show the current server version:

```bash
docmcp-server --version
```

Source-tree compatibility wrapper:

```bash
python -m src.main
```

### Available Tools
- `get_sites`
- `get_version`
- `list_pages(site_name)`
- `search_docs(site_name, query, limit=10)`
- `fetch_page(site_name, url)`

### Tool Behavior
- `get_sites` lists each configured site and counts pages in its SQLite index.
- `get_version` returns the MCP server name and package version for runtime checks. Both `get_version` and `docmcp-server --version` use the version embedded when the full or MCP-only wheel was built. Source checkouts read the version from `pyproject.toml`.
- Tool calls that accept a site name match it case-insensitively.
- `list_pages` returns a Markdown list with the index path, page titles, URLs, and last crawled timestamps. An unknown site or empty index returns a plain-text message.
- `search_docs` uses the site-level `search_engine` setting to choose keyword-only, vector-only, or hybrid search while preserving the current JSON response contract.
- `fetch_page` looks up the exact stored URL and returns the page title and Markdown content. An unknown site or missing URL returns a plain-text message.

### Access To Indexed Content

The stdio server serves configured indexes to its connected client using the server process's file permissions. The `auth_required` site setting controls browser authentication during ingestion. The MCP tools perform no per-caller authorization and use no saved browser session. Limit the server's configuration and filesystem access to the indexes you intend to share with the client.

### Search Contract
`search_docs(site_name, query, limit=10)` returns a JSON string with this shape:

```json
{
  "mode": "keyword",
  "vector_hits": 0,
  "keyword_hits": 1,
  "results": [
    {
      "text": "Result snippet or chunk text",
      "page_url": "https://docs.example.com/page",
      "title": "Page title",
      "score": 0.87,
      "source": "keyword"
    }
  ]
}
```

Mode and fallback behavior:
- `mode` is `"hybrid"` when the site is configured for hybrid search and both vector and keyword search contribute at least one result after deduplication, before the final limit is applied.
- `mode` is `"vector"` when vector search returns the only usable results for the response.
- `mode` falls back to `"keyword"` when vector search returns no usable results, including when the sidecar is missing, unreadable, stale, incompatible, or empty.
- `vector_hits` reflects the number of vector rows read before merge-time deduplication.
- `keyword_hits` reflects the number of SQLite FTS5 matches returned for the query before merge-time deduplication.
- Hybrid search considers vector rows first during deduplication. It then sorts the merged results by descending score, with ties resolved by vector source first, then page URL, title, and text.
- `search_engine: keyword` skips vector lookup entirely.
- `search_engine: vector` still falls back to keyword results when vector search cannot answer, and includes an `error` object when the vector sidecar is missing, unreadable, stale, incompatible, or the embedding backend is unavailable.
- `search_engine: hybrid` also includes the same `error` object when vector lookup degrades, while preserving keyword results when available.
- `vector_index_schema_mismatch` is returned when the sidecar header or stored schema version does not match the current runtime contract; rebuild the sidecar with `docmcp-vectorize` to migrate it.
- `vector_index_incompatible` covers configuration problems such as a missing usable `index_file` and query-time metadata mismatches such as an embedding-model change or missing embedding dimensions.
- Vector queries require the sidecar header version and the stored metadata schema version to match the current runtime contract, and also require the metadata to match the current `index_file` and `vectorizer.embedding_model`; rebuild the sidecar after changing any of those inputs.
- External index consumers can use the [machine-readable index schema contract](index_schema_contract.md) to check generated keyword and vector files independently of MCP search behavior.
- `vector_index_stale` is driven by durable crawl fingerprints: the stored source content hash and crawl timestamp must match the current crawl index. Filesystem mtime does not participate in the stale decision.
- Cross-source duplicates are removed deterministically using stable chunk/page-text identity, and the retained row keeps its original `source` label.
- In hybrid mode, vector lookup failures are logged and the tool still falls back to keyword results when they are available.
- Hybrid merge does not suppress distinct keyword snippets from the same page just because one vector chunk from that page was retained.
- `limit` defaults to `10` and is capped at `100`. A value of zero or less returns an empty response in `vector` mode for a vector-configured site, or in `keyword` mode for other sites.
- `score` remains experimental and should be treated as an ordering hint, not as an absolute relevance measure.

A search with no usable results can return an empty result list. For example, a keyword search with no matches returns:

```json
{
  "mode": "keyword",
  "vector_hits": 0,
  "keyword_hits": 0,
  "results": []
}
```

If the site name is unknown, the tool returns structured JSON with an `error` object instead of plain text:

```json
{
  "mode": "keyword",
  "vector_hits": 0,
  "keyword_hits": 0,
  "results": [],
  "error": {
    "type": "site_not_found",
    "message": "Site 'Missing Docs' not found."
  }
}
```

Successful search calls and empty-index search calls still return the base JSON search contract.

When vector fallback is explicit, the full search response includes an `error` object. Its `type` is one of `vector_index_missing`, `vector_index_unreadable`, `vector_index_stale`, `vector_index_schema_mismatch`, `vector_index_incompatible`, or `vector_backend_unavailable`. For example:

```json
{
  "error": {
    "type": "vector_index_missing",
    "message": "Vector search is enabled for 'Example Docs' but the sidecar is missing: /path/to/index/example.vec.db"
  }
}
```

### Client Setup
- The server is designed for MCP clients that connect over stdio, such as VS Code / Copilot or Claude Desktop.
- The client command should point to the installed `docmcp-server` console script inside the active environment.
- `CONFIG_FILE` should point to the workspace `config/sites.yaml`.
- `DOC_MCP_HOME` should point to the workspace root used for runtime files.
- `MCP_LOG_LEVEL` controls startup logging. Default: `INFO`
- The server reconfigures stdout and stderr to UTF-8 at startup and emits startup diagnostics to `stderr`.

Example values:
- Command: `docmcp-server`
- Env: `CONFIG_FILE=/path/to/doc_mcp/config/sites.yaml`
- Env: `DOC_MCP_HOME=/path/to/doc_mcp`
- Env: `MCP_LOG_LEVEL=INFO`

### VS Code With GitHub Copilot
Use this setup when GitHub Copilot Chat runs in Agent mode and should call the local documentation MCP tools.

1. Install and sign in to the GitHub Copilot extension in VS Code.
2. Copy the built wheel into the VS Code destination directory, create a local virtual environment, and install the wheel:

```bash
mkdir -p dist
cp /path/to/doc_mcp-*.whl dist/
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install dist/doc_mcp-*.whl
```

On Windows PowerShell, create and activate the environment with `python -m venv .venv` and `.venv\Scripts\Activate.ps1`.

3. Create the runtime directories and put the site configuration in the destination workspace:

```bash
mkdir -p config storage index
cp /path/to/sites.yaml config/sites.yaml
```

Use relative runtime paths in `config/sites.yaml`; they resolve from `DOC_MCP_HOME` when the MCP client starts the server. For example:

```yaml
sites:
  - name: "My Docs"
    url: "https://docs.example.com"
    auth_required: true
    session_file: "storage/my_docs.json"
    crawl:
      start_url: "https://docs.example.com/docs"
      max_depth: 5
      delay_seconds: 1.0
      start_delay_seconds: 10.0
      block_images: true
      ignore_anchor_links: true
      ignore_https_errors: false
      allow_patterns: []
      deny_patterns: []
    index_file: "index/my_docs.db"
```

For an authenticated site, use `docmcp-auth --site "My Docs"` to create or validate the saved session before crawling. A headless crawl can still prompt for login in a visible browser if the saved session needs renewal.

If a site needs a manual setup window in the browser before crawling starts, add `crawl.start_delay_seconds` to that site and run the crawl headful.

The VS Code MCP server receives `CONFIG_FILE` and `DOC_MCP_HOME` from `.vscode/mcp.json` in step 5.

4. Run fast local checks:

```bash
docmcp-auth --help
docmcp-crawl --help
docmcp-server
```

When `docmcp-server` starts successfully, stop it with `Ctrl+C` in the same terminal.

5. Create `.vscode/mcp.json` in the destination workspace root. If you use a
different virtual environment directory, update the `command` path to match:

```json
{
  "servers": {
    "docs-mcp": {
      "type": "stdio",
      "command": "${workspaceFolder}/${env:DOC_MCP_VENV}/bin/docmcp-server",
      "env": {
        "CONFIG_FILE": "${workspaceFolder}/config/sites.yaml",
        "DOC_MCP_HOME": "${workspaceFolder}",
        "MCP_SERVER_NAME": "docs-mcp"
      }
    }
  }
}
```

On Windows, use `${workspaceFolder}\\${env:DOC_MCP_VENV}\\Scripts\\docmcp-server.exe` as the command.

6. In VS Code, open the Command Palette with `Cmd+Shift+P` on macOS or `Ctrl+Shift+P` on Windows/Linux, then run `MCP: List Servers`.
7. Select `docs-mcp`, restart it after every `.vscode/mcp.json` change, and trust the server when prompted.
8. Open GitHub Copilot Chat with `Ctrl+Cmd+I` on macOS or `Ctrl+Alt+I` on Windows/Linux, switch to Agent mode, and ask it to list available MCP tools or call `get_sites`. If the shortcut is not mapped, open Copilot Chat from the VS Code activity bar or Command Palette.

After the MCP connection works, authenticate and crawl the target site:

```bash
export CONFIG_FILE="$PWD/config/sites.yaml"
export DOC_MCP_HOME="$PWD"
docmcp-auth --site "My Docs"
docmcp-crawl --site "My Docs"
```

Run these commands from the destination workspace root.

On Windows PowerShell, use `$env:CONFIG_FILE="$PWD\config\sites.yaml"` and `$env:DOC_MCP_HOME="$PWD"`.

Then ask Copilot Agent mode a documentation query that can use `search_docs` or `fetch_page`.

If the server does not appear, run `MCP: Open Workspace Folder MCP Configuration` and confirm that `.vscode/mcp.json` is valid JSON.

If the server reports a missing configuration file, check the expected path and runtime root in the startup error. Reopen `MCP: List Servers`, stop and restart `docs-mcp`, then run `MCP: Show Installed Servers` or `MCP: List Servers` -> `docs-mcp` -> `Show Output` to confirm VS Code is using the workspace `.vscode/mcp.json` shown above.

### Server Name
- The server name defaults to `docs-mcp`.
- It can be overridden with `MCP_SERVER_NAME`.

### Packaged Version Comparison

See the [Harness Testing Guide](harness_testing.md) for setup, execution,
configuration, fixture requirements, artifacts, CI usage, and troubleshooting.

## Edge Cases
- If the client launches an old wheel, `docmcp-server` may still reference `src.main`; rebuild and reinstall the wheel.
- If `CONFIG_FILE` is not passed to the VS Code MCP process, the server may look for `config/sites.yaml` relative to the process working directory.
- If `MCP_SERVER_NAME` changes between crawl and query workflows, the client-visible name also changes.

## References
- [Index schema contract](index_schema_contract.md)
- [src/docmcp/main.py](../src/docmcp/main.py)
- [src/docmcp/tools.py](../src/docmcp/tools.py)
- [src/docmcp/config/loader.py](../src/docmcp/config/loader.py)
- [pyproject.toml](../pyproject.toml)
