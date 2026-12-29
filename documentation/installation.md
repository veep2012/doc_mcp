# Quick Start And Installation

## Document Control
- Status: Approved
- Owner: Documentation Maintainers
- Reviewers: Repository maintainers
- Created: 2026-04-24
- Last Updated: 2026-12-29
- Version: v1.10

## Change Log
- 2026-12-29 | v1.10 | Updated the MCP-only wheel example to 1.1.6.
- 2026-12-03 | v1.9 | Added MCP-only wheel installation and clarified virtual environment selection, installed commands, and the development lockfile's Python requirement.
- 2026-07-05 | v1.8 | Replaced the Playwright Chromium setup command with the dependency-installing `--with-deps chromium` form in the local and installed setup flows.
- 2026-05-20 | v1.7 | Aligned source-tree and installed command guidance with the current CLI wrappers and version/help behavior.
- 2026-04-27 | v1.6 | Clarified optional Make setup, Playwright installation, and optional editable install for source-tree development.
- 2026-04-25 | v1.1 | Updated setup and verification commands for the package entry points and explicit virtual environment activation.
- 2026-04-24 | v1.0 | Reformatted the setup guide to the documentation standard and kept the install paths and verification commands.

## Purpose
Provide the shortest path to a working local environment for `doc-mcp`, including Python setup, Playwright dependencies, and the available console commands.

## Scope
- In scope:
  - Local environment prerequisites.
  - Virtual environment setup and dependency installation.
  - Basic verification commands.
- Out of scope:
  - Site-specific authentication and crawl settings.
  - MCP tool behavior after the environment is ready.

## Design / Behavior
### Prerequisites
- Python 3.11 or newer. The development setup uses a locked Soup Sieve release that requires Python 3.11.5 or newer.
- GNU Make, optional but recommended for the fastest setup path
- A Playwright browser installation for each engine configured by a site (Chromium by default)

### Fastest Setup With Make
```bash
make local-venv
```

This creates `.venv`, installs project dependencies, installs dev dependencies, and downloads Chromium for Playwright. The `make` target does not activate the virtual environment in your current shell.

For a configured Firefox or WebKit site, also install that engine: `python -m playwright install --with-deps firefox` or `python -m playwright install --with-deps webkit`.

To use a different virtual environment directory, follow the manual setup below with `DOC_MCP_VENV` set to that path.

Activate the virtual environment before running project commands:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

The source-tree compatibility wrappers work without installing the package itself. To use the `docmcp-auth`, `docmcp-crawl`, `docmcp-vectorize`, and `docmcp-server` console commands, install the project in editable mode.

```bash
pip install -e .
```

### Manual Setup Without Make
```bash
VENV_DIR="${DOC_MCP_VENV:-.venv}"
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m playwright install --with-deps chromium
```

On Windows:

```powershell
$VenvDir = $env:DOC_MCP_VENV
if (-not $VenvDir) { $VenvDir = ".venv" }
python -m venv $VenvDir
& "$VenvDir\Scripts\Activate.ps1"
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m playwright install --with-deps chromium
```

Editable install remains optional for source-tree development. Use it only when you need the package console commands:

```bash
python -m pip install -e .
```

### Verify The Environment
Source-tree compatibility wrappers:

```bash
python auth_cli.py --help
python crawl_cli.py --help
python -m src.main
```

These wrappers are useful during repository development. They resolve the current package from the checkout, and `--help` / `--version` complete without loading the heavier auth or browser paths.

Installed package commands:

```bash
docmcp-auth --help
docmcp-crawl --help
docmcp-server
```

The installed commands are preferred once the package is installed into a virtual environment or wheel runtime.

On Windows, do not rely on a standalone `playwright` file being visible in
the activated environment. Verify Playwright through Python:

```powershell
python -m pip show playwright
python -m playwright --version
```

### Build And Install The Full Wheel
If you want to package `doc-mcp` in one environment and install it in another, build a wheel and copy it across:

1. Build the wheel from the repository root:

```bash
python -m pip install build
python -m build --wheel
```

2. Copy the generated `.whl` file from `dist/` to the target environment.

3. Install the wheel on the target machine:

```bash
python -m pip install /path/to/doc_mcp-*.whl
```

4. Install Chromium for Playwright in that same environment:

```bash
python -m playwright install --with-deps chromium
```

5. Run the installed console commands:

```bash
docmcp-auth --help
docmcp-crawl --help
docmcp-server
```

### Install The MCP-Only Wheel

After creating `.venv` in the source checkout, run `make wheel` to build the full and MCP-only wheels. Copy the `doc_mcp_no_crawler` wheel to the target environment. Keep the original filename and substitute the version you built in these commands.

```bash
python -m pip install /path/to/doc_mcp_no_crawler-1.1.6-py3-none-any.whl
docmcp-server --version
```

The MCP-only wheel exposes `docmcp-server` and uses the pinned dependencies in `requirements-mcp.txt`. It serves prebuilt SQLite indexes and vector sidecars without a Playwright browser installation. Use the full wheel to authenticate, crawl, or build vector sidecars. See [server startup and configuration](mcp-server.md) for the target runtime.

## Edge Cases
- If `make` is not available, use the manual setup commands.
- If the virtual environment is not active, the CLI commands will use whatever Python is on `PATH`.
- If Chromium is missing, Playwright-based auth and crawl commands will fail before the first site run. Reinstall with `python -m playwright install --with-deps chromium`.
- If `python -m playwright --version` fails with `No module named playwright`, reinstall dependencies with `python -m pip install -r requirements-dev.txt`.

## References
- [README.md](../README.md)
- [pyproject.toml](../pyproject.toml)
- [Makefile](../Makefile)
- [requirements.txt](../requirements.txt)
- [requirements-dev.txt](../requirements-dev.txt)
- [requirements-mcp.txt](../requirements-mcp.txt)
- [auth_cli.py](../auth_cli.py)
- [crawl_cli.py](../crawl_cli.py)
- [src/docmcp/main.py](../src/docmcp/main.py)
- [src/docmcp/auth_cli.py](../src/docmcp/auth_cli.py)
- [src/docmcp/crawl_cli.py](../src/docmcp/crawl_cli.py)
