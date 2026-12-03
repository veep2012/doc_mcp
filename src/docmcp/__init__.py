"""docmcp package metadata and shared helpers."""

from importlib.metadata import distributions
from pathlib import Path


def _read_version_from_pyproject() -> str:
    """Read the project version from the source-tree pyproject.toml."""
    try:
        import tomllib
    except ModuleNotFoundError:
        raise RuntimeError("tomllib is required to read pyproject.toml")

    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        pyproject_text = pyproject.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise RuntimeError(f"Unable to read version from {pyproject}") from exc

    try:
        project_data = tomllib.loads(pyproject_text)
    except tomllib.TOMLDecodeError as exc:
        raise RuntimeError(f"Invalid TOML in {pyproject}") from exc

    try:
        return project_data["project"]["version"]
    except KeyError as exc:
        raise RuntimeError(f"Missing project.version in {pyproject}") from exc
    except TypeError as exc:
        raise RuntimeError(f"Invalid project.version structure in {pyproject}") from exc


def _load_version() -> str:
    """Resolve the package version for source checkouts and installed wheels."""
    try:
        from ._version import VERSION
    except ModuleNotFoundError:
        pass
    else:
        return VERSION

    try:
        return _read_version_from_pyproject()
    except (FileNotFoundError, RuntimeError):
        pass

    install_dir = str(Path(__file__).resolve().parents[1])
    for name in ("doc-mcp", "doc-mcp-no-crawler"):
        installed = next(distributions(name=name, path=[install_dir]), None)
        if installed is not None:
            return installed.version

    return "0.0.0"


__version__ = _load_version()
