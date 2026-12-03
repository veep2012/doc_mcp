# Manual Test Scenarios

## Document Control
- Status: Review
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-26
- Last Updated: 2026-12-03
- Version: v1.9

## Change Log
- 2026-12-03 | v1.9 | Aligned manual crawl and reindex checks with file-seed scope and redirect behavior, and repaired source links. Disambiguated the browser settings scenario ID and corrected authentication and PDF expectations.
- 2026-10-04 | v1.8 | Clarified that vectorization may be chained to a successful crawl with `--vectorize` or run separately.
- 2026-07-19 | v1.6 | Expanded PDF crawl and targeted-reindex checks to cover content-type detection, failures, redirects, and continued processing.
- 2026-07-16 | v1.5 | Added configured-browser installation and missing-browser recovery expectations.
- 2026-07-05 | v1.4 | Updated the manual setup and wheel-install verification steps to use `python -m playwright install --with-deps chromium`.
- 2026-07-04 | v1.3 | Added manual verification steps for targeted selected-page reindexing through the crawl CLI.
- 2026-05-24 | v1.2 | Documented the standalone vectorizer CLI, the vectorizer `--debug` option, and the chained crawl-and-vectorize command path with inherited debug mode.
- 2026-05-23 | v1.0 | Added explicit vectorizer verification steps and documented that crawl and vector refresh remain separate commands.
- 2026-05-20 | v0.9 | Aligned the manual checklist with the current CLI wrappers, version commands, and crawler debug behavior.
- 2026-05-03 | v0.8 | Linked the automated pytest scenario document and clarified that this manual checklist remains the source coverage baseline.
- 2026-04-26 | v0.3 | Added manual verification scenarios with separate development and installed-wheel runtime flows.

## Purpose
Provide a repeatable manual test checklist for validating that `doc-mcp` can be installed, configured, authenticated, crawled, queried, and connected to an MCP client.

## Scope
- In scope:
  - Local environment setup.
  - Site configuration discovery.
  - Manual authentication.
  - Crawl and SQLite index creation.
  - MCP server startup and client configuration smoke checks.
  - Basic failure-mode verification.
- Out of scope:
  - Automated unit or integration tests.
  - Site-specific login troubleshooting beyond observable pass/fail signals.
  - Semantic vector search verification.

## Design / Behavior
The checklist separates source-tree development checks from installed-wheel runtime checks, then validates shared authentication, crawling, server startup, MCP client configuration, search, fetch, and failure-mode behavior.

The manual scenarios remain the source coverage checklist for the repository. Automated coverage derived from this checklist is tracked separately in [testing_framework_test_scenarios.md](testing_framework_test_scenarios.md).

## Audience
- Repository maintainers
- QA reviewers
- Developers validating a local or packaged installation

## Preconditions
- Python 3.11 or newer is installed.
- The repository is checked out locally.
- A test documentation site is available.
- The tester can log in to the test site manually if authentication is required.
- The tester can edit local files under `.env`, `config/`, `storage/`, and `index/`.
- If you want a virtual environment directory other than `.venv`, set `DOC_MCP_VENV` and use that directory consistently when creating and activating the environment.

## Test Data
- Site name: `My Docs`
- Development runtime workspace: repository root
- Installed-wheel runtime workspace: separate runtime directory outside the repository
- Config file: `config/sites.yaml`
- Session file: `storage/my-docs.json`
- Index file: `index/my-docs.db`
- Search term: choose a term that appears on a known crawled page

Replace these values with the actual site name and paths used in `config/sites.yaml`.

## Development Environment Tests
Run this block first when validating the repository checkout directly.

### Development Command Set
- Auth command: `python auth_cli.py` or `docmcp-auth` once installed
- Crawl command: `python crawl_cli.py` or `docmcp-crawl` once installed
- Vectorize command: `python vectorize_cli.py` or `docmcp-vectorize` once installed
- Vectorize command with debug diagnostics: `python vectorize_cli.py --debug` or `docmcp-vectorize --debug` once installed
- Crawl + vectorize chain: `python crawl_cli.py --vectorize` or `docmcp-crawl --vectorize` once installed
- Crawl + vectorize chain with inherited debug diagnostics: `python crawl_cli.py --debug --vectorize` or `docmcp-crawl --debug --vectorize` once installed
- Server command: `python -m src.main` or `docmcp-server` once installed; stop it with `Ctrl+C` after startup is verified.

### MT-001A: Create Development Source-Tree Environment
- Steps:
  1. If `make` is available, run `make local-venv`.
  2. If `make` is not available, create the environment directly:
     - macOS/Linux:
       - `python3 -m venv .venv`
       - `source .venv/bin/activate`
       - `python -m pip install --upgrade pip`
       - `python -m pip install -r requirements-dev.txt`
       - `python -m playwright install --with-deps chromium`
     - Windows PowerShell:
       - `python -m venv .venv`
       - `.venv\Scripts\Activate.ps1`
       - `python -m pip install --upgrade pip`
       - `python -m pip install -r requirements-dev.txt`
       - `python -m playwright install --with-deps chromium`
  3. If `make local-venv` was used, activate the virtual environment:
     - macOS/Linux: `source .venv/bin/activate`
     - Windows PowerShell: `.venv\Scripts\Activate.ps1`
  4. Run `python auth_cli.py --help`.
  5. Run `python crawl_cli.py --help`.
  6. Run `python vectorize_cli.py --help`.
  7. Run `python auth_cli.py --version`, `python crawl_cli.py --version`, and `python vectorize_cli.py --version`.
  8. Run `python -c "import src.docmcp.main"` to verify the server module imports.
- Expected result:
  - The virtual environment is created.
  - Chromium is installed by Playwright. Install Firefox or WebKit with `python -m playwright install --with-deps firefox` or `webkit` before testing a site that selects that engine.
  - Source-tree wrapper commands run without installing the package itself.
  - `docmcp-auth`, `docmcp-crawl`, and `docmcp-server` are not required for this test block, but they should behave the same if installed.
- Pass/Fail:
  - Pass if setup succeeds and the wrapper commands print help or start correctly.
  - Fail if dependency installation, Playwright installation, or source-tree imports fail.

### MT-002A: Create Development Runtime Configuration
- Steps:
  1. Copy `.env.example` to `.env` if `.env` does not exist.
  2. Copy `config/sites.yaml.example` to `config/sites.yaml` if `config/sites.yaml` does not exist.
  3. Edit `config/sites.yaml` for the test site.
  4. Confirm `session_file` points under `storage/`.
  5. Confirm `index_file` points under `index/`.
  6. Leave `DOC_MCP_HOME` unset when running from the repository root; the loader uses the current directory by default.
  7. Leave `CONFIG_FILE` unset to use the default `config/sites.yaml`.
- Expected result:
  - The site entry has a stable `name`, `url`, `crawl.start_url`, `session_file`, and `index_file`.
  - If the site needs a headful setup pause, `crawl.start_delay_seconds` is present in the crawl config.
  - Relative runtime paths resolve from the repository root.
- Pass/Fail:
  - Pass if the config can be read by the development CLI in the next scenario.
  - Fail if paths point outside the intended runtime workspace or required fields are missing.

### MT-002C: Verify Non-Default Browser Settings
- Steps:
  1. Configure a test site with `playwright.browser: firefox` or `webkit` and a visible context option such as `viewport`.
  2. Install that engine with `python -m playwright install --with-deps <engine>`.
  3. Run `python auth_cli.py --site "My Docs" --force`, complete login, then run `python crawl_cli.py --site "My Docs" --headless`.
- Expected result:
  - Authentication, session validation, and crawling use the selected engine and preserve the configured context behavior; `--headless` remains controlled by the command.

### MT-003A: List Configured Sites In Development
- Steps:
  1. Run `python auth_cli.py --list`.
  2. Run `python crawl_cli.py --list`.
- Expected result:
  - Both commands print the configured site name.
  - The site name exactly matches the value that will be passed to `--site`.
- Pass/Fail:
  - Pass if both commands list `My Docs`.
  - Fail if either command cannot find `config/sites.yaml` or prints no configured sites.

## Runtime Environment Tests
Run this block after the development environment passes, using a separate runtime directory and installed wheel.

### Runtime Command Set
- Auth command: `docmcp-auth`
- Crawl command: `docmcp-crawl`
- Vectorize command: `docmcp-vectorize`
- Vectorize command with debug diagnostics: `docmcp-vectorize --debug`
- Crawl + vectorize chain: `docmcp-crawl --vectorize`
- Crawl + vectorize chain with inherited debug diagnostics: `docmcp-crawl --debug --vectorize`
- Server command: `docmcp-server`; stop it with `Ctrl+C` after startup is verified.

### MT-001B: Create Separate Installed-Wheel Environment
- Steps:
  1. From the repository environment, build the wheel with `make wheel`.
  2. Create a separate runtime directory outside the repository.
  3. Create and activate a new virtual environment in that runtime directory:
     - macOS/Linux:
       - `python3 -m venv .venv`
       - `source .venv/bin/activate`
     - Windows PowerShell:
       - `python -m venv .venv`
       - `.venv\Scripts\Activate.ps1`
  4. Install the built wheel:
     - macOS/Linux: `python -m pip install /path/to/doc_mcp-*.whl`
     - Windows PowerShell: `python -m pip install /path/to/doc_mcp-*.whl`
  5. Install Chromium:
     - macOS/Linux: `python -m playwright install --with-deps chromium`
     - Windows PowerShell: `python -m playwright install --with-deps chromium`
  6. Run `docmcp-auth --help`.
  7. Run `docmcp-crawl --help`.
  8. Run `docmcp-vectorize --help`.
  9. Run `command -v docmcp-server` to verify the server console script is installed.
  10. Run `docmcp-auth --version`, `docmcp-crawl --version`, and `docmcp-vectorize --version`.
- Expected result:
  - The wheel installs into an environment that does not depend on the repository source tree.
  - The `docmcp-auth`, `docmcp-crawl`, and `docmcp-server` console commands are available.
  - The `docmcp-vectorize` console command is available and accepts `--debug`.
  - Help and version output print without importing the browser-heavy paths.
- Pass/Fail:
  - Pass if the wheel installs and all console commands are available.
  - Fail if the wheel build, wheel install, Playwright install, or console script import fails.

### MT-002B: Create Runtime Configuration
- Steps:
  1. In the separate runtime directory, create `config/`, `storage/`, and `index/`.
  2. Copy or create `config/sites.yaml` in that runtime directory.
  3. Copy or create `.env` in that runtime directory if the site config needs environment variables.
  4. Edit `config/sites.yaml` for the test site.
  5. Confirm `session_file` points under `storage/`.
  6. Confirm `index_file` points under `index/`.
  7. If running commands from the runtime directory, leave `DOC_MCP_HOME` unset; the loader uses the current directory by default.
  8. Leave `CONFIG_FILE` unset to use the default `config/sites.yaml`.
  9. If running commands from another directory, set both explicitly:
     - `export DOC_MCP_HOME="/path/to/runtime-workspace"`
     - `export CONFIG_FILE="config/sites.yaml"`
- Expected result:
  - The runtime directory contains only the files needed to run the installed wheel.
  - Relative config, session, and index paths resolve from `DOC_MCP_HOME`.
- Pass/Fail:
  - Pass if the config can be read by the installed wheel CLI in the next scenario.
  - Fail if paths still depend on the repository checkout or required files are missing.

### MT-003B: List Configured Sites In Runtime
- Steps:
  1. Run `docmcp-auth --list`.
  2. Run `docmcp-crawl --list`.
- Expected result:
  - Both commands print the configured site name.
  - The site name exactly matches the value that will be passed to `--site`.
- Pass/Fail:
  - Pass if both commands list `My Docs`.
  - Fail if either command cannot find `config/sites.yaml` or prints no configured sites.

## Shared Functional Tests
Run these scenarios after either `MT-003A` or `MT-003B`, using the command set for the environment under test.

### MT-004: Missing Config Fails Clearly
- Steps:
  1. Temporarily set `CONFIG_FILE` to a non-existent path.
  2. Run the selected auth command with `--list`.
  3. Restore the valid `CONFIG_FILE` value.
- Expected result:
  - The command fails with a clear configuration error.
  - The error identifies that the config file is missing or cannot be loaded.
- Pass/Fail:
  - Pass if the failure is readable and actionable.
  - Fail if the command crashes with an unrelated traceback or silently uses the wrong config.

## Authentication
### MT-005: Authenticate Site Manually
- Steps:
  1. Run the selected auth command with `--site "My Docs" --force`.
  2. Complete login in the Playwright browser window.
  3. Press Enter in the terminal after login completes.
  4. Confirm `storage/my-docs.json` exists.
- Expected result:
  - A visible browser opens.
  - The tester can complete the site login flow.
  - The session file is written under `storage/`.
- Pass/Fail:
  - Pass if the session file exists and no authentication error remains.
  - Fail if the browser cannot open, login cannot complete, or the session file is not saved.

### MT-006: Reuse Existing Session
- Steps:
  1. Run the selected auth command with `--site "My Docs"` without `--force`.
  2. Observe whether the command reuses the saved session.
- Expected result:
  - The command validates the existing session when it is still valid.
  - A new browser login is not required for a valid session.
- Pass/Fail:
  - Pass if the existing session is accepted.
  - Fail if a valid session repeatedly forces login.

## Crawling And Indexing
### MT-007: Crawl Site
- Steps:
  1. Run the selected crawl command with `--site "My Docs"`.
  2. Watch the page-level crawl output.
  3. Confirm the command reaches the done message.
  4. Confirm `index/my-docs.db` exists.
- Expected result:
  - The crawler loads the saved session.
  - Pages are visited breadth-first from `crawl.start_url`.
  - HTML content is converted to Markdown and indexed.
  - The SQLite index file is created or updated.
- Pass/Fail:
  - Pass if at least one expected documentation page is indexed.
  - Fail if the crawl stops at login, produces no pages, or writes to the wrong index file.

### MT-008: Crawl With Headless Browser
- Steps:
  1. Run the selected crawl command with `--site "My Docs" --headless`.
  2. Confirm the run completes without opening a visible browser.
- Expected result:
  - The crawler runs with the site's configured browser in headless mode; Chromium is used when no browser is configured.
  - Existing crawl and indexing behavior remains the same.
  - `crawl.start_delay_seconds` is ignored in headless mode.
- Pass/Fail:
  - Pass if the run completes and updates existing indexed rows.
  - Fail if headless mode changes authentication state or prevents page extraction unexpectedly.

### MT-009: Reindex Selected Pages
- Steps:
  1. Pick one or more known documentation URLs within the configured seed's [crawl scope](../crawling.md#crawl-behavior). For a file seed, include a sibling in the same directory.
  2. Run the selected crawl command with `--site "My Docs" --pages "<url-one>" "<url-two>"`.
  3. Optionally create a text file with one URL per line and run the same test with `--pages-file`.
  4. Watch the per-page output and final summary counts.
- Expected result:
  - Only the selected URLs are fetched.
  - The run skips link discovery and does not expand into non-selected pages.
  - Existing rows for the selected URLs are refreshed in place.
  - The final summary reports `indexed`, `skipped`, and `failed` counts.
- Pass/Fail:
  - Pass if the selected pages refresh without changing unrelated indexed rows.
  - Fail if the command crawls beyond the requested URLs or produces duplicate rows for the same URL.

### MT-010: Targeted Reindex Rejects Invalid Selected URLs
- Steps:
  1. Run the selected crawl command with `--site "My Docs" --pages "https://other.example.test/offsite"` and at least one valid in-scope page URL.
  2. Run the same command with a static asset URL such as a `.png` or `.css` file that is under the site host.
  3. Watch the per-page output and final summary counts.
- Expected result:
  - External URLs are skipped with a host/path validation reason.
  - Static assets are skipped without being indexed.
  - Valid selected pages still complete even when one selected URL is skipped or fails.
- Pass/Fail:
  - Pass if invalid targets are reported clearly and valid pages still refresh.
  - Fail if the run aborts on the first bad selected URL or indexes non-page assets.

### MT-010a: Crawl And Reindex PDFs
- Steps:
  1. Crawl a documentation page that links to a text-bearing `.pdf` URL.
  2. Search for text that appears only in the PDF.
  3. Repeat with a PDF download endpoint whose URL has no `.pdf` suffix but returns `Content-Type: application/pdf`.
  4. Re-run the PDF URL with `--pages` and then from a `--pages-file`.
  5. Repeat a selected PDF with `crawl.redirect_policy: final`, `requested`, and `skip` using a test endpoint that redirects to another PDF URL.
  6. Include a malformed, image-only, or unavailable PDF alongside a valid page or selected URL.
  7. Configure `playwright.launch.proxy` with a test PDF hostname that resolves only through that proxy, authenticate with `docmcp-auth`, and run `docmcp-crawl --site "My Docs" --debug`.
  8. Configure a test endpoint that returns an HTML error page with a PDF URL or `Content-Type: application/pdf`, and repeat it through a redirect.
- Expected result:
  - The PDF source URL and extracted text are present in the SQLite index and search results.
  - URL-based and content-type-based PDFs are both fetched through the authenticated browser session and indexed.
  - Both targeted reindex forms refresh the existing PDF record.
  - `final` stores the redirected landing URL, `requested` stores the original URL, and `skip` omits the redirected PDF from the index.
  - A PDF failure is reported without stopping later crawl pages or selected reindex URLs; targeted reindex reports `reason_code=pdf_error` for a direct `.pdf` extraction failure and `reason_code=parse_error` for an extraction failure after browser navigation detects a PDF by content type.
  - Intermediate 3xx responses do not fail the download; the terminal PDF response is captured and parsed, while an HTML body with PDF-looking metadata is rejected with `response is not a PDF document`.
  - The proxy-only PDF is downloaded and indexed without an `ENOTFOUND` error; debug output contains no session cookies or proxy credentials.
  - Images, JavaScript, and archive links remain excluded.

### MT-011: Session Expiry During A Crawl Stops The Run
- Steps:
  1. Start with a valid saved session on a controlled test site. Run the selected crawl command with `--site "My Docs"`.
  2. Let the CLI validate the session and index the seed. Expire the test session before the crawler visits a subsequent HTML page that redirects unauthenticated visitors to login.
  3. After the test, authenticate again if the test session is needed.
- Expected result:
  - The crawler detects login-like redirects.
  - The crawl stops instead of indexing login pages as documentation content.
  - The output tells the tester to re-authenticate.
- Pass/Fail:
  - Pass if login content is not indexed and the recovery instruction is clear.
  - Fail if the crawler stores login pages or continues with unauthenticated content.

### MT-012: Build Local Vector Sidecar After Crawl
- Steps:
  1. Run the selected vectorize command with `--site "My Docs"`.
  2. Confirm the command prints the crawl index path and vector index path.
  3. Confirm the command reaches the done message.
  4. Confirm the configured vector index file exists.
- Expected result:
  - The vectorizer reads the current SQLite crawl index.
  - The vectorizer chunks crawled Markdown content and writes a local sqlite-vec sidecar.
  - Re-running the command after the same crawl completes without duplicate or stale chunk rows.
  - `--debug` adds chunk-level vectorizer diagnostics; normal runs keep page-level progress only.
- Pass/Fail:
  - Pass if the vector sidecar file exists and the command reports the chunk count.
  - Fail if the vectorizer tries to recrawl, writes through MCP, or crashes on a valid crawl index.

### MT-013: Rebuild Local Vector Sidecar After Recrawl
- Steps:
  1. Change or recrawl at least one known page for `My Docs`.
  2. Either run `docmcp-crawl --site "My Docs" --vectorize` or run the selected crawl command followed by `docmcp-vectorize --site "My Docs"`.
  3. Inspect the vector index file timestamp or contents.
- Expected result:
  - The keyword SQLite index refreshes first.
  - The vector sidecar rebuild then reflects the refreshed crawl data.
  - The operator may run `docmcp-crawl --vectorize` to chain a full sidecar rebuild after a successful crawl, or run `docmcp-vectorize` as a separate step.
  - There is no page-only vector refresh path yet; the sidecar still rebuilds as a full pass.
  - If the crawl is run with `--debug --vectorize`, the chained vectorizer inherits the debug mode and emits chunk-level diagnostics.
  - Pass if the sidecar updates after recrawl and keyword search remains usable throughout.
  - Fail if stale vector records remain after the rebuild or if vectorization runs without being requested by `--vectorize` or a separate vectorizer command.

  ## MCP Server
  ### MT-014: Start MCP Server From Shell
  - Steps:
    1. From the repository root, leave `DOC_MCP_HOME` and `CONFIG_FILE` unset unless you need to override the defaults.
    2. If running from another directory or a wheel runtime directory, run `export DOC_MCP_HOME="/path/to/runtime-workspace"` and `export CONFIG_FILE="config/sites.yaml"`.
    3. Development source tree: run `python -m src.main`.
  4. Installed wheel: run `docmcp-server`.
  5. Stop the server with `Ctrl+C` after startup completes or after confirming it is waiting on stdio.
- Expected result:
  - The server starts without configuration errors.
  - Startup output identifies the configured server name or runtime configuration.
  - The process waits for MCP stdio traffic.
- Pass/Fail:
  - Pass if startup succeeds and no missing-config error appears.
  - Fail if startup cannot find `config/sites.yaml`, fails to load sites, or exits unexpectedly.

### MT-015: Verify VS Code MCP Configuration
- Steps:
  1. Create or update `.vscode/mcp.json` with the documented `docs-mcp` server config.
  2. Development source tree: ensure `command` points to the active environment's `python` executable and `args` includes `-m` and `src.main`.
  3. Installed wheel: ensure `command` points to the installed `docmcp-server` executable.
  4. Ensure `.vscode/mcp.json` sets `CONFIG_FILE`, `DOC_MCP_HOME`, and `MCP_SERVER_NAME` in `servers.docs-mcp.env`.
  5. In VS Code, run `MCP: List Servers`.
  6. Start or restart `docs-mcp`.
- Expected result:
  - VS Code starts the MCP server from the local virtual environment.
  - The MCP process reads the workspace config rather than a `site-packages` path.
  - The server appears available in VS Code.
- Pass/Fail:
  - Pass if `docs-mcp` starts and stays running.
  - Fail if VS Code reports missing `config/sites.yaml` or uses the wrong working directory.

## Search And Fetch Smoke Test
### MT-016: Search Indexed Content Through MCP Client
- Steps:
  1. Start the MCP server in the client.
  2. Use the MCP search tool for `My Docs`.
  3. Query for the selected search term.
  4. Open one returned page through the MCP page-fetch tool.
- Expected result:
  - Search returns one or more relevant indexed pages.
  - The page-fetch tool returns Markdown content for a selected URL.
  - The returned URL matches a page visited during crawling.
- Pass/Fail:
  - Pass if search and fetch both return expected documentation content.
  - Fail if the site is missing, search is empty for known content, or fetch cannot find a returned URL.

### MT-017: Unknown Site Fails Clearly
- Steps:
  1. Use the MCP client to search a site name that is not in `config/sites.yaml`.
- Expected result:
  - The tool reports that the site is unknown or not configured.
  - No unrelated site data is returned.
- Pass/Fail:
  - Pass if the error is clear and scoped to the missing site.
  - Fail if the server crashes or returns results from a different site.

## Cleanup
- Remove test-only files if they were created outside normal runtime paths.
- Keep valid `storage/` and `index/` artifacts if they are useful for future local verification.
- Restore any temporary environment variable changes.
- Restore any moved session files.

## Edge Cases
- If the selected site requires MFA, pause the manual run until login completes and record the login path used.
- If a full crawl starts from a redirected URL, verify the stored URL against `crawl.redirect_policy` and verify newly discovered links against the configured seed's scope.
- If a command is run outside the repository or runtime workspace, set `DOC_MCP_HOME` and `CONFIG_FILE` explicitly before treating failures as product defects.
- If `docmcp-vectorize` reports that sqlite-vec cannot be loaded, verify the active environment has the packaged dependency installed before treating it as an application defect.

## Risks and Mitigations
- Risk: Site-specific authentication behavior may make tests inconsistent.
  - Mitigation: Record the exact test site, account type, and login path in the test notes.
- Risk: Search terms may disappear after site content changes.
  - Mitigation: Choose a stable term from a durable documentation page.
- Risk: A stale session can make authentication reuse appear broken.
  - Mitigation: Run the forced-auth scenario before testing session reuse.

## References
- [installation.md](../installation.md)
- [configuration.md](../configuration.md)
- [authentication.md](../authentication.md)
- [crawling.md](../crawling.md)
- [mcp-server.md](../mcp-server.md)
- [troubleshooting.md](../troubleshooting.md)
- [src/docmcp/auth_cli.py](../../src/docmcp/auth_cli.py)
- [src/docmcp/crawl_cli.py](../../src/docmcp/crawl_cli.py)
- [src/docmcp/main.py](../../src/docmcp/main.py)
