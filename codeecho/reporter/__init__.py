"""
Reporter sub-package for codeecho: JSON and HTML output of the selected findings.

:author: Ron Webb
:since: 1.0.0
"""

from pathlib import Path


def report_paths(output_dir: Path, output: str, fmt: str) -> dict[str, Path]:
    """Return the report file to write for each format selected by ``--format``.

    :since: 2.0.0
    """
    formats = ("json", "html") if fmt == "both" else (fmt,)
    return {name: output_dir / f"{output}.{name}" for name in formats}
