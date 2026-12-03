# Crawling And Indexing

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-03
- Version: v2.7

## Change Log
- 2026-12-03 | v2.7 | Documented file and directory seed matching, including parent landing pages, versioned directories without a trailing slash, redirect scope checks, and query handling for landing URLs. Clarified targeted selection, PDF failure codes, and whole-index vector rebuilds.
- 2026-10-04 | v2.6 | Clarified that targeted URL inputs are normalized and deduplicated before crawling starts.
- 2026-07-19 | v2.4 | Documented PDF detection by URL or response content type, authenticated fetching, PDF redirect policies, and failure handling in crawl and targeted reindex flows.
- 2026-07-16 | v2.3 | Documented configured browser installation and missing-browser recovery.
- 2026-07-05 | v2.2 | Added targeted batch-size guardrails for `docmcp-crawl --pages` and `--pages-file`, including large-batch warnings and a hard refusal above the supported limit.
- 2026-07-04 | v2.1 | Documented targeted selected-page reindexing through `docmcp-crawl --pages` and `--pages-file`, including validation and summary behavior.
- 2026-06-21 | v2.0 | Removed duplicated crawl guidance and aligned the section structure with the current crawl, index, and vectorize flow.
- 2026-05-26 | v1.9 | Documented the optional `--vectorize` crawl flag, the separate post-crawl vectorizer sidecar, and clarified that chained vectorization inherits `--debug` output while keeping the crawl/vectorize command surface in sync with the current CLI behavior.
- 2026-05-24 | v1.8 | Documented crawl timing constraints for `delay_seconds` and `start_delay_seconds`, and clarified redirect skip semantics.
- 2026-05-21 | v1.6 | Tightened query-link wording so start URLs are preserved exactly and discovered query links are described consistently.
- 2026-05-20 | v1.4 | Clarified debug output routing, queue preview formatting, redirected URL indexing, and crawler trace expectations.
- 2026-04-25 | v1.1 | Updated commands and references for installed docmcp-crawl package entry point and moved index store.
- 2026-04-24 | v1.0 | Reformatted the crawl guide and documented the current Playwright and SQLite flow.

## Purpose
Describe how the crawler walks a site, extracts Markdown content, and stores the resulting pages in SQLite for MCP search and fetch operations.

## Scope
- In scope:
  - Crawl execution and filtering rules.
  - Markdown extraction and indexing behavior.
- Out of scope:
  - Authentication setup details.
  - MCP client configuration.

## Design / Behavior
### Commands
- List configured sites:
```bash
docmcp-crawl --list
```

- Crawl a site:
```bash
docmcp-crawl --site "My Docs"
```

- Crawl a site and refresh the vector sidecar after a successful crawl:
```bash
docmcp-crawl --site "My Docs" --vectorize
```

- Force re-authentication before crawling:
```bash
docmcp-crawl --site "My Docs" --force-auth
```

- Run the browser headless:
```bash
docmcp-crawl --site "My Docs" --headless
```

- Run the crawler with detailed diagnostics:
```bash
docmcp-crawl --site "My Docs" --debug
```

- Reindex only selected pages:
```bash
docmcp-crawl --site "My Docs" --pages "https://docs.example.com/docs/guide" "https://docs.example.com/docs/api"
```

- Reindex selected pages listed in a file:
```bash
docmcp-crawl --site "My Docs" --pages-file pages.txt
```

- `--pages` and `--pages-file` can be combined; values are merged in input order, normalized, and deduplicated before crawling starts.
- If `--pages-file` cannot be read, the command fails with a file-read error before crawling starts.
- If `--pages-file` is empty or contains only comments and blank lines, the crawl falls back to the normal full-site crawl.

- Show the current crawler version:
```bash
docmcp-crawl --version
```

### Crawl Behavior
- The current crawler uses Playwright directly instead of Crawl4AI.
- Crawls use the site's `playwright` browser, launch options, and context options; Chromium remains the default when the block is absent. `--headless`, saved storage state, and `crawl.ignore_https_errors` remain runtime-controlled.
- The selected browser must be installed through Playwright before crawling. If it is missing, the CLI reports the browser and prints the matching install command.
- If `auth_required` is true for the site, the crawl command authenticates before crawling and reuses any still-valid saved session.
- It uses `crawl.start_url` for initial navigation and keeps any query string.
- If `crawl.start_delay_seconds` is positive and the crawl is running headful, it loads the start page first and waits for manual setup. The browser location at the end of the wait becomes the initial page. Discovered links still use the configured seed for scope checks.
- It uses breadth-first traversal up to `crawl.max_depth`.
- The crawl command switches to targeted reindex mode when `--pages` or `--pages-file` supplies at least one URL. A pages file is read as UTF-8, with blank lines and lines starting with `#` ignored.
- `--pages` and `--pages-file` values are merged in order, then normalized and deduplicated before the batch-size limits are checked.
- An empty selected-pages list means the command keeps the normal crawl path.
- The CLI warns when a targeted batch reaches 100 pages or more because large selected-page runs can behave like a near-full crawl and are more expensive for SQLite-backed runs.
- The CLI refuses targeted batches above 500 pages and asks you to split the file or use the normal crawl path instead.
- It normalizes URLs by stripping fragments.
- It skips discovered links that contain a query string when `crawl.ignore_query_links` is `true`.
- It crawls and indexes discovered query links as distinct URLs when `crawl.ignore_query_links` is `false`.
- Link discovery and targeted reindex compare the URL host and port with the configured seed. A seed without a trailing slash uses its containing directory when it has a recognized file extension (`.asp`, `.aspx`, `.cfm`, `.htm`, `.html`, `.jsp`, `.md`, `.pdf`, `.php`, `.rst`, `.shtml`, `.txt`, or `.xhtml`). Extension matching is case-insensitive. With `/manual/welcome.html?lang=en`, the parent landing page `/manual/` and descendants such as `/manual/guide.html` match. A page under `/manual-old/` is skipped. Other seeds, including `/manual/v1.2` and `/manual/v1.2/`, use the literal path prefix with trailing slashes stripped.
- It indexes linked PDFs as documentation documents.
- It skips static assets such as images, fonts, CSS, JavaScript, and archives.
- It optionally skips discovered query links and anchor-only links independently.
- It applies `allow_patterns` and `deny_patterns`.
- Targeted reindex mode validates each selected URL against the same host/path, allow-list, deny-list, and static-asset rules before navigation; PDF URLs are supported through both `--pages` and `--pages-file`.
- For selected URLs without a `.pdf` suffix, targeted reindex checks the browser landing URL against the host, path, and allow/deny rules before indexing. A landing URL that fails those checks is skipped as `out_of_scope`. Direct `.pdf` targets apply the scope check to the requested URL and use `crawl.redirect_policy` to determine how to index the final response.
- Targeted reindex results include a stable `reason_code` for skipped and failed pages. Current codes include `out_of_scope`, `asset_url`, `navigation_error`, `parse_error`, `pdf_error`, `db_error`, `login_redirect`, and `redirect_policy_skip`.
- Targeted reindex prints a machine-readable reason breakdown line at the end of the run so tests and automation can assert failure classes without parsing free-form error text.
- Targeted reindex writes each page independently through SQLite, so a later page failure does not roll back pages that were already indexed successfully.
- It waits `delay_seconds` between pages; the value must be a finite number greater than or equal to 0.
- It can wait `start_delay_seconds` after the start page loads only in headful mode; the value must be a finite number greater than or equal to 0.
- It stops if it detects a redirect to a login page.
- The crawler compares normalized requested and landing URLs when applying `crawl.redirect_policy`. With `crawl.ignore_query_links: true`, the full crawl strips landing query strings from HTML pages except when processing a seed with a query string. Targeted reindex preserves HTML landing query strings.
- In a full crawl, `crawl.redirect_policy` determines whether a redirect landing page is indexed and which URL is stored. Link discovery from the landing page still uses the configured seed's scope.
- `crawl.redirect_policy: final` indexes the final normalized landing URL and preserves the current default behavior.
- `crawl.redirect_policy: requested` stores the original requested URL in the index while still crawling the landing page content.
- `crawl.redirect_policy: skip` skips indexing redirected pages but still loads the page, extracts its content, and discovers its links before continuing normal handling for pages that do not redirect.
- In targeted reindex mode, one page failure is reported without aborting the rest of the selected URLs unless the session expires and the browser is redirected back to login.

### Content Extraction
- The crawler attempts to extract the most complete rendered HTML it can find.
- It prefers full page HTML from `page.content()`.
- It then checks `main`, `article`, `[role="main"]`, `#content`, `.content`, and `body`.
- The largest candidate is converted to Markdown with `markdownify` when available.
- If `markdownify` is missing, the crawler falls back to plain text extraction.
- PDFs identified by a `.pdf` URL path or an `application/pdf` response content type are fetched through the authenticated browser request client and extracted with `pypdf`. This also supports download endpoints whose URLs do not end in `.pdf`.
- PDF navigation uses the browser's CDP response interception when available so intermediate 3xx responses are released and the terminal PDF response can be captured before Chrome's PDF viewer handles it; the request-client path remains the fallback.
- The captured body must begin with the PDF `%PDF-` signature before parsing. A server error page returned under a PDF URL or content type is rejected as `response is not a PDF document` rather than being reported as a parser failure.
- Extracted PDF text is stored in the same searchable Markdown field as HTML content. The PDF metadata title is used when present; otherwise its source URL is used.
- Image-only, empty, malformed, or unreadable PDFs are reported as PDF extraction errors and do not stop unrelated pages from being crawled.
- PDF requests use the browser context's authenticated request client, so protected PDF links reuse the active saved session. Failed HTTP requests and successful responses that are not PDFs are rejected and are not indexed.
- PDF redirects use the configured `crawl.redirect_policy`: `final` stores the normalized landing URL, `requested` stores the original requested URL, and `skip` leaves the redirected PDF out of the index.

### Indexing
- The SQLite index stores page URL, page title, Markdown content, and last crawled timestamp.
- The database also includes SQLite FTS5 tables for full-text keyword search.
- Repeated crawls update existing rows by URL, so re-running the crawler refreshes pages in place.
- Targeted reindex uses the same page capture and `upsert_page` path as the full crawler, so selected URLs refresh existing rows in place without touching non-selected pages.
- Crawling does not write vector data during page fetches. The local vector sidecar can be built later by `docmcp-vectorize` from the completed SQLite crawl index, or chained immediately afterward with `docmcp-crawl --vectorize`.
- Vector refresh always rebuilds the sidecar from the full keyword index.
- If you run `docmcp-crawl --debug --vectorize`, the chained vectorizer inherits the same debug mode and emits chunk-level diagnostics instead of page-only progress.
- Standalone vectorizer runs keep page-level progress unless you add `--debug`.

### Runtime Outputs
- Session file: `storage/<site>.json`
- SQLite index: `index/<site>.db`
- Optional vector sidecar after a separate vectorizer run: `index/<site>.vec.db`
- Normal runs keep the existing progress output focused on page indexing progress.
- Targeted reindex runs print one result per selected page and finish with `indexed=`, `skipped=`, and `failed=` summary counts.
- `--debug` adds crawler-only trace lines for navigation, extracted content sizes, discovered links, skip reasons, queued URLs, and the next breadth-first queue preview before the crawler descends to the next level.
- Debug traces are written to `stderr`, which keeps them separate from the normal crawl progress stream.
- Queue previews summarize the next depth, show up to five URLs, and explicitly mark an empty next queue.

### Useful Behavior To Know
- A site can be crawled again after content changes without creating duplicate rows.
- You can refresh a small set of known pages without re-running link discovery by passing `--pages` or `--pages-file`.
- A crawl can succeed without any vector sidecar present; run the vectorizer explicitly when you want to refresh semantic-search data, or pass `--vectorize` to chain the refresh after a successful crawl.
- If a session expires during a crawl, the crawler stops and tells you to re-authenticate.
- Anchor-heavy documentation sites remain indexed as canonical pages instead of fragment-only records.
- Query-driven documentation can opt into separate records for distinct query URLs by setting `crawl.ignore_query_links: false`.
- If you need time to click around in the browser before crawling starts, use `crawl.start_delay_seconds` in headful mode instead of increasing `delay_seconds`.

## Edge Cases
- PDFs are documentation content rather than static assets; other static resources remain filtered out before indexing so they do not pollute search results.
- Targeted reindex skips requested URLs outside the configured host/path, excluded by the allow/deny rules, or pointing to static assets. See [Crawl Behavior](#crawl-behavior) for the landing URL checks.
- If HTML navigation lands on a login-like URL, the crawler stops the run. Pages already written to the index remain available.
- If a site uses fragment-heavy URLs, canonicalization strips the fragment before storage.
- If a site needs to discover query-based pages, set `crawl.ignore_query_links` to `false`. The configured start URL keeps its query string in either case.
- `crawl.start_delay_seconds` is ignored in headless mode.
- If redirect behavior is surprising, check the debug trace for both the requested URL, the normalized landing URL, and the redirect policy line that was applied.
- For a PDF download endpoint, use `--debug` to inspect response classification and extraction errors. Targeted reindex reports extraction failures for direct `.pdf` selections as `pdf_error`. If browser navigation discovers the PDF by response content type, the extraction failure is reported as `parse_error`. Other selected pages still run.

## References
- [crawl_cli.py](../crawl_cli.py)
- [src/docmcp/crawl_cli.py](../src/docmcp/crawl_cli.py)
- [src/docmcp/index_store.py](../src/docmcp/index_store.py)
- [requirements.txt](../requirements.txt)
