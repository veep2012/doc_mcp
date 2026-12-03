"""Embed the distribution version in the built docmcp package."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithVersion(build_py):
    def run(self) -> None:
        super().run()
        if self.editable_mode:
            return

        version_file = Path(self.build_lib) / "docmcp" / "_version.py"
        version_file.write_text(
            f"VERSION = {self.distribution.get_version()!r}\n", encoding="utf-8"
        )


setup(cmdclass={"build_py": BuildWithVersion})
