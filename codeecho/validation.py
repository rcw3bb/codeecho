"""
Validation of command-line input.

Every rejection raises a :class:`click.BadParameter` or :class:`click.UsageError` naming the
option and the offending value.

:author: Ron Webb
:since: 2.0.0
"""

import math
import ntpath
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

import click

from .models import CLONE_TYPES
from .scanner import EXTENSION_TO_LANGUAGE


def _rejected(option: str, message: str) -> click.BadParameter:
    """Build the error for an unacceptable value of *option*.

    :since: 2.0.0
    """
    return click.BadParameter(message, param_hint=f"'{option}'")


def _same_file(first: Path, second: Path) -> bool:
    """Return True when both paths name the same file.

    :since: 2.0.0
    """
    return os.path.normcase(first.resolve()) == os.path.normcase(second.resolve())


def _is_reserved(name: str) -> bool:
    """Return True when the platform cannot create a file or folder called *name*.

    :since: 2.0.0
    """
    # A colon is checked separately: ``isreserved`` reads "a:b" as drive "a:" plus "b".
    return os.name == "nt" and (":" in name or ntpath.isreserved(name))


def reject_blank(value: str, option: str) -> None:
    """Reject an empty value, which would otherwise mean the current folder.

    :since: 2.0.0
    """
    if not value.strip():
        raise _rejected(option, f"{value!r} is blank.")


def parse_types(value: str) -> set[int]:
    """Parse a ``--types`` value into a set of clone types.

    :since: 2.0.0
    """
    if value.strip().lower() == "all":
        return set(CLONE_TYPES)
    known = {str(clone_type): clone_type for clone_type in CLONE_TYPES}
    tokens = [token.strip() for token in value.split(",")]
    if not all(token in known for token in tokens):
        raise _rejected(
            "--types", f"Invalid types value: {value!r}. Use 'all' or e.g. '1,2,3'."
        )
    return {known[token] for token in tokens}


def check_threshold(value: float) -> None:
    """Reject NaN, which passes a numeric range check.

    :since: 2.0.0
    """
    if math.isnan(value):
        raise _rejected("--threshold", f"{value!r} is not in the range 0.0 to 1.0.")


def check_output_name(value: str) -> None:
    """Require ``--output`` to be a plain file name.

    :since: 2.0.0
    """
    reject_blank(value, "--output")
    if (
        value in {".", ".."}
        or any(
            character in "/\\" or ord(character) < 32 or ord(character) == 127
            for character in value
        )
        or _is_reserved(value)
    ):
        raise _rejected("--output", f"{value!r} is not a valid file name.")


def check_exclude(patterns: Iterable[str]) -> None:
    """Reject blank ``--exclude`` patterns.

    :since: 2.0.0
    """
    for pattern in patterns:
        reject_blank(pattern, "--exclude")


def check_folder(value: str, option: str) -> Path:
    """Require a folder that exists, or can be created, and can be written to.

    Nothing is created; writability is probed with a temporary file that is removed at once.

    :since: 2.0.0
    """
    reject_blank(value, option)
    folder = Path(value).resolve()
    nearest = next((path for path in (folder, *folder.parents) if path.exists()), None)
    if nearest is None:
        raise _rejected(option, f"{value!r} cannot be created.")
    if not nearest.is_dir():
        raise _rejected(option, f"{value!r} is a file or is under a file.")
    if nearest != folder and _is_reserved(str(folder.relative_to(nearest))):
        raise _rejected(option, f"{value!r} is not a valid folder name.")
    try:
        with tempfile.TemporaryFile(dir=nearest):
            pass
    except OSError as exc:
        raise _rejected(option, f"{value!r} cannot be written.") from exc
    return folder


def check_not_report_output(
    path: Path, report_files: Iterable[Path], option: str
) -> None:
    """Reject *path* when a report of this run would be written over it.

    :since: 2.0.0
    """
    if any(_same_file(path, report_file) for report_file in report_files):
        raise _rejected(option, f"{str(path)!r} is also a report output file.")


def check_report_destinations(report_files: Iterable[Path]) -> None:
    """Reject report destinations that are folders.

    :since: 2.0.0
    """
    for report_file in report_files:
        if report_file.is_dir():
            raise _rejected(
                "--output", f"the report destination {str(report_file)!r} is a folder."
            )


def check_write_destination(
    value: str,
    report_files: Iterable[Path],
    input_files: Iterable[Path],
    run_folders: Iterable[Path] = (),
) -> Path:
    """Require ``--write-baseline`` to name a writable file that nothing else depends on.

    *run_folders* are the folders the run writes to. They may not exist yet, so a path that is
    or contains one of them would only fail after scanning.

    :since: 2.0.0
    """
    option = "--write-baseline"
    reject_blank(value, option)
    path = Path(value).resolve()
    if path.is_dir():
        raise _rejected(option, f"{value!r} is a folder.")
    if path.suffix.lower() in EXTENSION_TO_LANGUAGE:
        raise _rejected(
            option, f"{value!r} is a source file type and would be overwritten."
        )
    if _is_reserved(path.name):
        raise _rejected(option, f"{value!r} is not a valid file name.")
    check_not_report_output(path, report_files, option)
    if any(_same_file(path, input_file) for input_file in input_files):
        raise _rejected(option, f"{value!r} is the --target-list or --basis file.")
    if any(folder.is_relative_to(path) for folder in run_folders):
        raise _rejected(
            option, f"{value!r} is, or contains, the output or database folder."
        )
    check_folder(str(path.parent), option)
    if path.exists() and not os.access(path, os.W_OK):
        raise _rejected(option, f"{value!r} cannot be written.")
    return path


def read_list_file(list_file: Path, option: str) -> list[Path]:
    """Read one path per line from *list_file*, skipping blank and ``#`` lines.

    :since: 2.0.0
    """
    try:
        text = list_file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise _rejected(
            option, f"{str(list_file)!r} is not readable UTF-8 text."
        ) from exc
    entries = [
        Path(entry)
        for line in text.splitlines()
        if (entry := line.strip()) and not entry.startswith("#")
    ]
    if not entries:
        raise click.UsageError(
            f"{option} file contains no target paths: {str(list_file)!r}."
        )
    return entries


def check_entries_exist(entries: Iterable[Path], option: str) -> None:
    """Require every path listed in an *option* file to exist.

    :since: 2.0.0
    """
    for entry in entries:
        if not entry.exists():
            raise _rejected(option, f"the listed path {str(entry)!r} does not exist.")
