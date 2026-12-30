"""
Tests for codeecho.baseline.

:author: Ron Webb
:since: 2.0.0
"""

import json
import os
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from codeecho.baseline import (
    BaselineError,
    build_baseline,
    compare,
    file_key,
    load_baseline,
    save_baseline,
)
from codeecho.models import CloneGroup, Fragment, ReportGroup, ScanSettings

SETTINGS = ScanSettings(
    types=(1, 2, 3), threshold=0.8, min_tokens=10, code_blocks_only=False
)


def _finding(group_id: str, clone_type: int, *file_paths: Path) -> ReportGroup:
    members = [
        Fragment(
            fragment_id=f"{group_id}-{index}",
            session_id="s",
            file_path=str(file_path),
            language="Python",
            fragment_type="function",
            start_line=1,
            end_line=12,
        )
        for index, file_path in enumerate(file_paths)
    ]
    return ReportGroup(
        CloneGroup(group_id=group_id, session_id="s", clone_type=clone_type), members
    )


def test_file_key_is_relative_to_the_baseline_folder(tmp_path):
    assert file_key(tmp_path / "src" / "a.py", tmp_path) == "src/a.py"
    assert file_key(tmp_path / "src" / "a.py", tmp_path / "ci") == "../src/a.py"


@pytest.mark.skipif(
    os.name != "nt",
    reason="only Windows has drives without a relative path between them",
)
def test_file_key_is_the_full_path_on_another_drive():
    assert file_key(Path("Z:/code/a.py"), Path("C:/repo")) == "Z:/code/a.py"


def test_saved_baseline_is_sorted_and_repeatable(tmp_path):
    findings = [
        _finding("g1", 3, tmp_path / "b.py", tmp_path / "a.py"),
        _finding("g2", 1, tmp_path / "a.py"),
    ]
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    save_baseline(build_baseline(findings, tmp_path, SETTINGS), first)
    save_baseline(build_baseline(list(reversed(findings)), tmp_path, SETTINGS), second)
    assert first.read_bytes() == second.read_bytes()
    data = json.loads(first.read_text(encoding="utf-8"))
    assert list(data) == ["counts", "format_version", "settings", "tool"]
    assert data["tool"] == "codeecho"
    assert data["format_version"] == 1
    assert data["settings"] == {
        "code_blocks_only": False,
        "min_tokens": 10,
        "threshold": 0.8,
        "types": [1, 2, 3],
    }
    assert list(data["counts"]) == ["a.py", "b.py"]
    assert data["counts"]["a.py"] == {"1": 1, "3": 1}


def test_save_replaces_an_existing_file(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text("old", encoding="utf-8")
    save_baseline(build_baseline([], tmp_path, SETTINGS), path)
    assert json.loads(path.read_text(encoding="utf-8"))["counts"] == {}


def test_failed_save_keeps_the_old_file_and_leaves_no_partial_file(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text("old", encoding="utf-8")
    with (
        patch("codeecho.baseline.os.replace", side_effect=OSError("disk full")),
        pytest.raises(OSError),
    ):
        save_baseline(build_baseline([], tmp_path, SETTINGS), path)
    assert path.read_text(encoding="utf-8") == "old"
    assert list(tmp_path.iterdir()) == [path]


# ── load_baseline ────────────────────────────────────────────────────────────


def _valid_data() -> dict:
    return {
        "tool": "codeecho",
        "format_version": 1,
        "settings": {
            "code_blocks_only": False,
            "min_tokens": 10,
            "threshold": 0.8,
            "types": [1, 2, 3],
        },
        "counts": {"a.py": {"1": 1}},
    }


def test_load_reads_back_what_was_saved(tmp_path):
    path = tmp_path / "baseline.json"
    baseline = build_baseline(
        [_finding("g1", 2, tmp_path / "a.py")], tmp_path, SETTINGS
    )
    save_baseline(baseline, path)
    assert load_baseline(path) == baseline


@pytest.mark.parametrize(
    "keys, value",
    [
        (("tool",), "other"),
        (("format_version",), 2),
        (("format_version",), True),
        (("extra",), 1),
        (("settings",), []),
        (("settings", "extra"), 1),
        (("settings", "types"), []),
        (("settings", "types"), [4]),
        (("settings", "types"), [2, 1]),
        (("settings", "types"), [True]),
        (("settings", "threshold"), 1.5),
        (("settings", "threshold"), "0.8"),
        (("settings", "min_tokens"), 0),
        (("settings", "min_tokens"), True),
        (("settings", "code_blocks_only"), 0),
        (("counts",), []),
        (("counts", ""), {}),
        (("counts", "a.py"), 1),
        (("counts", "a.py", "4"), 1),
        (("counts", "a.py", "1"), -1),
        (("counts", "a.py", "1"), 1.5),
        (("counts", "a.py", "1"), True),
    ],
)
def test_load_rejects_a_wrong_value(tmp_path, keys, value):
    data = _valid_data()
    target = data
    for key in keys[:-1]:
        target = target[key]
    target[keys[-1]] = value
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(BaselineError):
        load_baseline(path)


@pytest.mark.parametrize(
    "content",
    [
        b"\xff\xfe\x00",
        b"not json",
        b"[]",
        b"{}",
        b'{"tool": "codeecho", "tool": "codeecho"}',
        None,
    ],
)
def test_load_rejects_an_unusable_file(tmp_path, content):
    path = tmp_path / "baseline.json"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(BaselineError):
        load_baseline(path)


# ── compare ──────────────────────────────────────────────────────────────────


def _compare(tmp_path, recorded, current, settings=SETTINGS):
    """Compare the *current* findings with a baseline written from the *recorded* ones.

    :since: 2.0.0
    """
    baseline = build_baseline(recorded, tmp_path, SETTINGS)
    reported, outcome = compare(current, baseline, tmp_path / "baseline.json", settings)
    return [f.group.group_id for f in reported], outcome


def test_compare_reports_nothing_for_unchanged_or_reduced_findings(tmp_path):
    findings = [
        _finding("g1", 1, tmp_path / "a.py", tmp_path / "b.py"),
        _finding("g2", 1, tmp_path / "a.py"),
    ]
    reported, outcome = _compare(tmp_path, findings, findings)
    assert (reported, outcome.hidden_count, outcome.setting_differences) == ([], 2, [])
    reported, outcome = _compare(tmp_path, findings, findings[:1])
    assert (reported, outcome.hidden_count) == ([], 1)


def test_compare_reports_every_group_of_the_type_in_an_over_file(tmp_path):
    old = [_finding("g1", 1, tmp_path / "a.py"), _finding("g2", 1, tmp_path / "a.py")]
    other_type = _finding("g4", 2, tmp_path / "a.py")
    elsewhere = _finding("g5", 1, tmp_path / "c.py")
    new = _finding("g3", 1, tmp_path / "a.py", tmp_path / "new.py")
    reported, outcome = _compare(
        tmp_path, old + [other_type, elsewhere], old + [new, other_type, elsewhere]
    )
    assert reported == ["g1", "g2", "g3"]
    assert outcome.hidden_count == 2


def test_compare_ignores_entries_for_files_no_longer_present(tmp_path):
    recorded = [_finding("g1", 1, tmp_path / "gone.py")]
    reported, _ = _compare(tmp_path, recorded, [_finding("g2", 1, tmp_path / "a.py")])
    assert reported == ["g2"]


@pytest.mark.parametrize(
    "setting, value",
    [
        ("types", (1,)),
        ("threshold", 0.6),
        ("min_tokens", 5),
        ("code_blocks_only", True),
    ],
)
def test_compare_lists_each_differing_setting(tmp_path, setting, value):
    _, outcome = _compare(tmp_path, [], [], replace(SETTINGS, **{setting: value}))
    (difference,) = outcome.setting_differences
    assert (difference.setting, difference.baseline, difference.current) == (
        setting,
        getattr(SETTINGS, setting),
        value,
    )
