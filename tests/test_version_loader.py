import pytest

import docmcp


def test_read_version_from_pyproject_raises_when_file_is_missing(monkeypatch, tmp_path):
    fake_module_file = tmp_path / "src" / "docmcp" / "__init__.py"
    monkeypatch.setattr(docmcp, "__file__", str(fake_module_file))

    with pytest.raises(FileNotFoundError):
        docmcp._read_version_from_pyproject()


def test_read_version_from_pyproject_raises_on_invalid_toml(monkeypatch, tmp_path):
    fake_module_file = tmp_path / "src" / "docmcp" / "__init__.py"
    (tmp_path / "pyproject.toml").write_text("[project\nversion = '0.1.0'\n", encoding="utf-8")
    monkeypatch.setattr(docmcp, "__file__", str(fake_module_file))

    with pytest.raises(RuntimeError, match="Invalid TOML"):
        docmcp._read_version_from_pyproject()


def test_load_version_falls_back_to_package_metadata(monkeypatch, tmp_path):
    """TS-TF-022: Resolve the version of a standalone full installation."""
    install_dir = tmp_path / "install"
    monkeypatch.setattr(docmcp, "__file__", str(install_dir / "docmcp" / "__init__.py"))
    metadata_dir = install_dir / "doc_mcp-0.99.2.dist-info"
    metadata_dir.mkdir(parents=True)
    (metadata_dir / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: doc-mcp\nVersion: 0.99.2\n", encoding="utf-8"
    )

    assert docmcp._load_version() == "0.99.2"
