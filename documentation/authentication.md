# Authentication

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-03
- Version: v1.7

## Change Log
- 2026-12-03 | v1.7 | Clarified when the CLI checks, renews, and saves the configured session.
- 2026-07-18 | v1.6 | Merged the post-conflict authentication metadata and change-log entries into the standard single-block format.
- 2026-07-16 | v1.5 | Documented configured browser installation and missing-browser recovery.
- 2026-07-12 | v1.4 | Aligned the guide with the supported manual headful authentication flow and saved-session reuse.
- 2026-05-20 | v1.3 | Added current CLI version/help behavior and clarified lazy auth-path loading.
- 2026-05-10 | v1.2 | Clarified that authentication is currently manual headful-only.
- 2026-04-25 | v1.1 | Updated commands and references for installed docmcp-auth package entry point.
- 2026-04-24 | v1.0 | Reformatted the authentication guide and documented the current headful session flow.

## Purpose
Describe how `doc-mcp` authenticates to a documentation site, validates stored sessions, and saves browser state for later crawls.

## Scope
- In scope:
  - CLI commands for listing and authenticating sites.
  - Session validation and persistence behavior.
- Out of scope:
  - Site-specific login page design.
  - Scripted login flows or credential injection.

## Design / Behavior
### Commands
- List configured sites:
```bash
docmcp-auth --list
```

- Authenticate a site:
```bash
docmcp-auth --site "My Docs"
```

- Force re-authentication:
```bash
docmcp-auth --site "My Docs" --force
```

- Show the current version:
```bash
docmcp-auth --version
```

### Session Flow
1. The CLI loads the site definition from `config/sites.yaml`.
2. If `auth_required` is false, authentication is skipped.
3. If a session file exists, the code checks whether the cookie expiry still looks valid.
4. The saved session is opened in a headless browser using the site's configured Playwright engine and context settings. The browser visits `crawl.start_url` when configured and falls back to `url`.
5. The check treats a login-like landing URL or failed navigation as an invalid session.
6. If the session is valid, authentication is skipped.
7. If the session is missing or expired, Playwright opens a visible browser window and the user logs in manually.
8. Press Enter in the terminal when login is complete. Playwright then writes browser storage state to the configured `session_file`.

### What Gets Saved
- The saved session is the Playwright storage state JSON file.
- It contains cookies and browser storage needed for later crawling.

### Practical Notes
- Authentication is per site.
- The only supported login flow is manual and headful. Complete any CAPTCHA, MFA, magic-link, or anti-bot steps in the visible browser window.
- On authenticated sites, `docmcp-crawl` validates the saved session before launching the crawl browser. `--headless` controls the crawl browser. Any required login still opens a visible browser window.
- Authentication and saved-session validation use the same `playwright` site settings. `headless`, storage state, and TLS handling remain runtime-controlled.
- If the configured browser is not installed, authentication stops with an install command such as `python -m playwright install firefox`.
- `docmcp-auth --force` bypasses saved-session validation and starts manual login.
- `--help`, `--list`, and `--version` complete without loading the browser authentication path until it is needed.

## Edge Cases
- If a cookie has expired, the saved session is treated as invalid before the browser check runs.
- If a site does not require auth, the flow exits without creating a session file.
- If the check lands on a login-like URL, complete manual login to overwrite the existing session file.

## References
- [auth_cli.py](../auth_cli.py)
- [src/docmcp/auth_cli.py](../src/docmcp/auth_cli.py)
- [src/docmcp/auth/session.py](../src/docmcp/auth/session.py)
- [Example site configuration](../config/sites.yaml.example)
