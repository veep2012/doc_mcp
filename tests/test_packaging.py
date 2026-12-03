import base64
import hashlib
from importlib.metadata import distributions
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
import zipfile

from scripts.build_mcp_wheel import build_mcp_wheel


def _write_minimal_source_wheel(path: Path) -> None:
    files = {
        "docmcp/__init__.py": b"VALUE = 'installed'\n",
        "docmcp/main.py": b"def main(): pass\n",
        "doc_mcp-1.2.3.dist-info/METADATA": (
            b"Metadata-Version: 2.1\n"
            b"Name: doc-mcp\n"
            b"Version: 1.2.3\n"
            b"Requires-Python: >=3.11\n"
            b"Requires-Dist: crawler==1.0\n"
        ),
        "doc_mcp-1.2.3.dist-info/WHEEL": (
            b"Wheel-Version: 1.0\n"
            b"Generator: test\n"
            b"Root-Is-Purelib: true\n"
            b"Tag: py3-none-any\n"
        ),
        "doc_mcp-1.2.3.dist-info/entry_points.txt": (
            b"[console_scripts]\n"
            b"docmcp-server = docmcp.main:main\n"
            b"docmcp-crawl = docmcp.crawl_cli:main\n"
        ),
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def test_pyproject_exposes_vectorizer_console_scripts():
    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    scripts = data["project"]["scripts"]

    assert scripts["docmcp-vectorize"] == "docmcp.vectorize_cli:main"
    assert "docmcp_vectorizer" not in scripts


def test_build_mcp_wheel_rewrites_and_installs_minimal_wheel(tmp_path: Path):
    """TS-TF-022: Rewrite, validate, and install a minimal MCP-only wheel."""
    source = tmp_path / "doc_mcp-1.2.3-py3-none-any.whl"
    requirements = tmp_path / "requirements-mcp.txt"
    output_dir = tmp_path / "dist"
    install_dir = tmp_path / "install"
    _write_minimal_source_wheel(source)
    requirements.write_text("# pinned\nmcp==9.9.9\nfastembed==8.8.8\n", encoding="utf-8")

    output = build_mcp_wheel(source, output_dir, requirements)

    assert output.name == "doc_mcp_no_crawler-1.2.3-py3-none-any.whl"
    with zipfile.ZipFile(output) as archive:
        members = {
            name: archive.read(name) for name in archive.namelist() if not name.endswith("/")
        }
    assert "doc_mcp_no_crawler-1.2.3.dist-info/METADATA" in members
    assert all("doc_mcp-1.2.3.dist-info" not in name for name in members)
    assert members["docmcp/_version.py"] == b"VERSION = '1.2.3'\n"

    metadata = members["doc_mcp_no_crawler-1.2.3.dist-info/METADATA"].decode()
    assert "Name: doc-mcp-no-crawler\n" in metadata
    assert "Requires-Dist: mcp==9.9.9\n" in metadata
    assert "Requires-Dist: fastembed==8.8.8\n" in metadata
    assert "Requires-Dist: crawler==1.0\n" not in metadata
    assert (
        members["doc_mcp_no_crawler-1.2.3.dist-info/entry_points.txt"].decode()
        == "[console_scripts]\ndocmcp-server = docmcp.main:main\n"
    )

    record_name = "doc_mcp_no_crawler-1.2.3.dist-info/RECORD"
    record_rows = [line.split(",") for line in members[record_name].decode().splitlines()]
    record = {row[0]: row[1:] for row in record_rows}
    assert record[record_name] == ["", ""]
    for name, data in members.items():
        if name == record_name:
            continue
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        assert record[name] == [f"sha256={digest}", str(len(data))]

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--target",
            str(install_dir),
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    result = subprocess.run(
        [sys.executable, "-c", "import docmcp; print(docmcp.VALUE)"],
        check=True,
        capture_output=True,
        text=True,
        env={"PATH": str(Path(sys.executable).parent), "PYTHONPATH": str(install_dir)},
    )
    assert result.stdout.strip() == "installed"


def test_build_mcp_wheel_rewrites_real_repository_wheel(tmp_path: Path):
    """TS-TF-022: Rewrite and install a wheel produced by the repository build backend."""
    source_dir = tmp_path / "source-dist"
    output_dir = tmp_path / "mcp-dist"
    repository = Path(__file__).resolve().parents[1]
    requirements = repository / "requirements-mcp.txt"
    version = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]

    subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(source_dir),
        ],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    )
    source_wheels = sorted(source_dir.glob("doc_mcp-*.whl"))
    assert len(source_wheels) == 1

    output = build_mcp_wheel(source_wheels[0], output_dir, requirements)

    assert output.name.startswith("doc_mcp_no_crawler-")
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        metadata_name = f"doc_mcp_no_crawler-{version}.dist-info/METADATA"
        assert metadata_name in names
        assert f"doc_mcp_no_crawler-{version}.dist-info/RECORD" in names
        metadata = archive.read(metadata_name).decode()
    assert "Name: doc-mcp-no-crawler\n" in metadata
    expected_dependencies = [
        f"Requires-Dist: {pin}"
        for line in requirements.read_text(encoding="utf-8").splitlines()
        if (pin := line.partition("#")[0].strip())
    ]
    assert [
        line for line in metadata.splitlines() if line.startswith("Requires-Dist: ")
    ] == expected_dependencies

    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "unrelated-project"\nversion = "9.0.0"\n',
        encoding="utf-8",
    )
    targets = {
        "doc-mcp": (source_wheels[0], "doc-mcp-no-crawler"),
        "doc-mcp-no-crawler": (output, "doc-mcp"),
    }
    for name, (wheel, other_name) in targets.items():
        install_dir = tmp_path / name
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-deps",
                "--target",
                str(install_dir),
                str(wheel),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        installed = {dist.name: dist.version for dist in distributions(path=[install_dir])}
        assert installed == {name: version}

        metadata_name = other_name.replace("-", "_") + "-0.99.0.dist-info"
        outside_dir = tmp_path / f"{name}-outside"
        for directory in (install_dir, outside_dir):
            older_metadata = directory / metadata_name
            older_metadata.mkdir(parents=True)
            (older_metadata / "METADATA").write_text(
                f"Metadata-Version: 2.1\nName: {other_name}\nVersion: 0.99.0\n",
                encoding="utf-8",
            )

        scripts_path = os.pathsep.join(str(install_dir / subdir) for subdir in ("bin", "Scripts"))
        server_script = shutil.which("docmcp-server", path=scripts_path)
        assert server_script is not None, "pip did not install the docmcp-server console script"
        python_path = os.pathsep.join(str(path) for path in (install_dir, outside_dir))
        result = subprocess.run(
            [server_script, "--version"],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": python_path},
        )
        assert result.stdout.strip() == f"docmcp-server {version}", name
