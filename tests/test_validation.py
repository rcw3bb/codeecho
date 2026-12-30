"""
Tests for codeecho.validation.

:author: Ron Webb
:since: 2.0.0
"""

import os
import stat
from pathlib import Path
from unittest.mock import patch

import click
import pytest

from codeecho import validation

_WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="Windows file name rules")


def _rejects(check, *args) -> str:
    """Assert that *check* rejects *args* and return the message shown to the user.

    :since: 2.0.0
    """
    with pytest.raises(click.UsageError) as caught:
        check(*args)
    return caught.value.format_message()


@pytest.mark.parametrize("value", ["", "4", "a", "1,9", "1,", "1,,2"])
def test_parse_types_rejects_anything_but_known_types(value):
    message = _rejects(validation.parse_types, value)
    assert "--types" in message and repr(value) in message


@pytest.mark.parametrize(
    "value, expected", [("all", {1, 2, 3}), ("ALL", {1, 2, 3}), (" 3, 1 ", {1, 3})]
)
def test_parse_types_accepts_all_and_lists(value, expected):
    assert validation.parse_types(value) == expected


def test_threshold_rejects_nan():
    assert "--threshold" in _rejects(validation.check_threshold, float("nan"))


@pytest.mark.parametrize(
    "value",
    [
        "",
        "  ",
        ".",
        "..",
        "a/b",
        "a\\b",
        "a\x01b",
        pytest.param("con", marks=_WINDOWS_ONLY),
        pytest.param("a:b", marks=_WINDOWS_ONLY),
    ],
)
def test_output_name_rejects(value):
    assert "--output" in _rejects(validation.check_output_name, value)


@pytest.mark.parametrize("patterns", [("",), ("*.py", "  ")])
def test_exclude_rejects_blank_patterns(patterns):
    assert "--exclude" in _rejects(validation.check_exclude, patterns)


def test_folder_accepts_one_that_can_be_created(tmp_path):
    wanted = tmp_path / "new" / "nested"
    assert validation.check_folder(str(wanted), "--output-dir") == wanted.resolve()
    assert not wanted.exists()
    assert not list(tmp_path.iterdir())


def test_folder_rejects_blank_files_and_paths_under_files(tmp_path):
    file = tmp_path / "file.txt"
    file.write_text("x", encoding="utf-8")
    for value in (" ", str(file), str(file / "sub")):
        assert "--db-dir" in _rejects(validation.check_folder, value, "--db-dir")


def test_folder_rejects_one_that_cannot_be_written(tmp_path):
    with patch(
        "codeecho.validation.tempfile.TemporaryFile", side_effect=PermissionError
    ):
        assert "cannot be written" in _rejects(
            validation.check_folder, str(tmp_path), "--output-dir"
        )


@_WINDOWS_ONLY
def test_folder_rejects_a_name_that_cannot_be_created(tmp_path):
    assert "--output-dir" in _rejects(
        validation.check_folder, str(tmp_path / "a<b"), "--output-dir"
    )


def test_report_destination_rejects_a_folder(tmp_path):
    (tmp_path / "out.json").mkdir()
    assert "--output" in _rejects(
        validation.check_report_destinations, [tmp_path / "out.json"]
    )


def test_write_destination_accepts_a_new_json_file(tmp_path):
    wanted = tmp_path / "ci" / "baseline.json"
    assert validation.check_write_destination(str(wanted), [], []) == wanted.resolve()


def test_write_destination_rejects_blank_folders_and_source_files(tmp_path):
    for value in ("", str(tmp_path), str(tmp_path / "app.PY")):
        assert "--write-baseline" in _rejects(
            validation.check_write_destination, value, [], []
        )


@_WINDOWS_ONLY
def test_write_destination_rejects_a_reserved_name(tmp_path):
    message = _rejects(
        validation.check_write_destination, str(tmp_path / "con.json"), [], []
    )
    assert "--write-baseline" in message and "not a valid file name" in message


@pytest.mark.parametrize("folder", ["wanted", "wanted/nested"])
def test_write_destination_rejects_a_folder_the_run_will_create(tmp_path, folder):
    args = (str(tmp_path / "wanted"), [], [], [tmp_path / folder])
    message = _rejects(validation.check_write_destination, *args)
    assert "--write-baseline" in message and "wanted" in message


def test_write_destination_accepts_a_file_inside_a_run_folder(tmp_path):
    wanted = tmp_path / "reports" / "baseline.json"
    assert (
        validation.check_write_destination(str(wanted), [], [], [tmp_path / "reports"])
        == wanted.resolve()
    )


@pytest.mark.parametrize("position", ["report", "input"])
def test_write_destination_rejects_report_and_input_files(tmp_path, position):
    taken = tmp_path / "taken.json"
    reports, inputs = ([taken], []) if position == "report" else ([], [taken])
    assert "--write-baseline" in _rejects(
        validation.check_write_destination, str(taken), reports, inputs
    )


def test_write_destination_rejects_a_read_only_file(tmp_path):
    target = tmp_path / "baseline.json"
    target.write_text("{}", encoding="utf-8")
    target.chmod(stat.S_IREAD)
    try:
        with patch("codeecho.validation.os.access", return_value=False):
            assert "cannot be written" in _rejects(
                validation.check_write_destination, str(target), [], []
            )
    finally:
        target.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_list_file_accepts_a_byte_order_mark_and_skips_comments(tmp_path):
    list_file = tmp_path / "targets.txt"
    list_file.write_text("\ufeffsrc\n\n# note\nlib\n", encoding="utf-8")
    assert validation.read_list_file(list_file, "--target-list") == [
        Path("src"),
        Path("lib"),
    ]


@pytest.mark.parametrize("content", [b"\xff\xfe\x00", b"# only a comment\n", None])
def test_list_file_rejects_unusable_content(tmp_path, content):
    list_file = tmp_path / "targets.txt"
    if content is not None:
        list_file.write_bytes(content)
    assert "--basis" in _rejects(validation.read_list_file, list_file, "--basis")


def test_entries_must_exist(tmp_path):
    message = _rejects(
        validation.check_entries_exist, [tmp_path, tmp_path / "gone"], "--target-list"
    )
    assert "--target-list" in message and "gone" in message
