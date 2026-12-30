"""
Finding-count baselines: building, saving, loading, and comparing.

The file format is defined by ``format_version`` 1: finding counts per file and clone type,
plus the detection settings that produced them.  File keys are relative to the folder holding
the baseline, so a baseline kept with the code works on another machine.

:author: Ron Webb
:since: 2.0.0
"""

import json
import os
import tempfile
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from logenrich import setup_logger

from .findings import count_by_file_and_type
from .models import (
    BASELINE_FORMAT_VERSION,
    CLONE_TYPES,
    Baseline,
    BaselineOutcome,
    ReportGroup,
    ScanSettings,
    SettingDifference,
)

_logger = setup_logger("codeecho.baseline")

_TOOL = "codeecho"


class BaselineError(ValueError):
    """Raised when a file is not a usable codeecho baseline.

    :author: Ron Webb
    :since: 2.0.0
    """


def file_key(file_path: Path, base_dir: Path) -> str:
    """Return *file_path* relative to *base_dir*, or in full when no relative path exists.

    :since: 2.0.0
    """
    try:
        return file_path.relative_to(base_dir, walk_up=True).as_posix()
    except ValueError:
        return file_path.as_posix()


def build_baseline(
    findings: list[ReportGroup], base_dir: Path, settings: ScanSettings
) -> Baseline:
    """Count *findings* into a baseline whose file keys are relative to *base_dir*.

    :since: 2.0.0
    """
    counts = {
        file_key(Path(file_path), base_dir): by_type
        for file_path, by_type in count_by_file_and_type(findings).items()
    }
    return Baseline(settings=settings, counts=counts)


def save_baseline(baseline: Baseline, path: Path) -> None:
    """Write *baseline* to *path*, replacing any existing file in one step.

    :since: 2.0.0
    """
    payload = {
        "tool": _TOOL,
        "format_version": baseline.format_version,
        "settings": asdict(baseline.settings),
        "counts": {
            key: {str(clone_type): count for clone_type, count in by_type.items()}
            for key, by_type in baseline.counts.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(
                json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
            )
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    _logger.debug("Baseline written to %s", path)


def load_baseline(path: Path) -> Baseline:
    """Read the baseline at *path*, rejecting anything that is not exactly format version 1.

    :raises BaselineError: If the file cannot be read or is not a valid baseline.
    :since: 2.0.0
    """
    try:
        data = json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except OSError as exc:
        raise BaselineError(f"the file cannot be read ({exc.strerror})") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaselineError(f"the file is not UTF-8 JSON ({exc})") from exc

    _require_keys(
        data, {"tool", "format_version", "settings", "counts"}, "the baseline"
    )
    if data["tool"] != _TOOL:
        raise BaselineError(f"'tool' must be {_TOOL!r}, not {data['tool']!r}")
    if (
        not _is_int(data["format_version"])
        or data["format_version"] != BASELINE_FORMAT_VERSION
    ):
        raise BaselineError(
            f"format version {data['format_version']!r} is not supported"
        )
    return Baseline(
        settings=_parse_settings(data["settings"]), counts=_parse_counts(data["counts"])
    )


def compare(
    findings: list[ReportGroup],
    baseline: Baseline,
    baseline_path: Path,
    settings: ScanSettings,
) -> tuple[list[ReportGroup], BaselineOutcome]:
    """Return the findings above *baseline*, with a description of what was hidden.

    A file is over for a clone type when it has more groups of that type than the baseline
    records; every group of that type with a member in such a file is returned.

    :since: 2.0.0
    """
    over = {
        (file_path, clone_type)
        for file_path, by_type in count_by_file_and_type(findings).items()
        for clone_type, count in by_type.items()
        if count
        > baseline.counts.get(file_key(Path(file_path), baseline_path.parent), {}).get(
            clone_type, 0
        )
    }
    reported = [
        f
        for f in findings
        if any((m.file_path, f.group.clone_type) in over for m in f.members)
    ]
    differences = [
        SettingDifference(
            item.name,
            getattr(baseline.settings, item.name),
            getattr(settings, item.name),
        )
        for item in fields(ScanSettings)
        if getattr(baseline.settings, item.name) != getattr(settings, item.name)
    ]
    return reported, BaselineOutcome(
        str(baseline_path), len(findings) - len(reported), differences
    )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, rejecting repeated keys that ``json`` would otherwise drop.

    :since: 2.0.0
    """
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise BaselineError(f"the key {key!r} appears twice")
        result[key] = value
    return result


def _require_keys(value: Any, keys: set[str], name: str) -> None:
    """Require *value* to be an object with exactly *keys*.

    :since: 2.0.0
    """
    if not isinstance(value, dict) or set(value) != keys:
        raise BaselineError(
            f"{name} must be an object with exactly {', '.join(sorted(keys))}"
        )


def _is_int(value: Any) -> bool:
    """Return True for a JSON integer; booleans do not count.

    :since: 2.0.0
    """
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_settings(value: Any) -> ScanSettings:
    """Validate the ``settings`` object of a baseline.

    :since: 2.0.0
    """
    _require_keys(value, {item.name for item in fields(ScanSettings)}, "'settings'")
    types, threshold = value["types"], value["threshold"]
    min_tokens, code_blocks_only = value["min_tokens"], value["code_blocks_only"]
    if not (
        isinstance(types, list)
        and types
        and all(_is_int(t) and t in CLONE_TYPES for t in types)
        and types == sorted(set(types))
    ):
        raise BaselineError(f"'types' is not valid: {types!r}")
    if not (
        isinstance(threshold, (int, float))
        and not isinstance(threshold, bool)
        and 0.0 <= threshold <= 1.0
    ):
        raise BaselineError(f"'threshold' is not valid: {threshold!r}")
    if not (_is_int(min_tokens) and min_tokens >= 1):
        raise BaselineError(f"'min_tokens' is not valid: {min_tokens!r}")
    if not isinstance(code_blocks_only, bool):
        raise BaselineError(f"'code_blocks_only' is not valid: {code_blocks_only!r}")
    return ScanSettings(tuple(types), threshold, min_tokens, code_blocks_only)


def _parse_counts(value: Any) -> dict[str, dict[int, int]]:
    """Validate the ``counts`` object of a baseline.

    :since: 2.0.0
    """
    if not isinstance(value, dict):
        raise BaselineError("'counts' must be an object")
    counts: dict[str, dict[int, int]] = {}
    for key, by_type in value.items():
        if not key or not isinstance(by_type, dict):
            raise BaselineError(f"the counts entry {key!r} is not valid")
        for clone_type, count in by_type.items():
            if (
                clone_type not in {str(t) for t in CLONE_TYPES}
                or not _is_int(count)
                or count < 0
            ):
                raise BaselineError(
                    f"the count {clone_type!r}: {count!r} for {key!r} is not valid"
                )
        counts[key] = {int(clone_type): count for clone_type, count in by_type.items()}
    return counts
