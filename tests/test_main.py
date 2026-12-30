"""
Tests for codeecho.__main__ CLI entry point.

:author: Ron Webb
:since: 1.0.0
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from click.testing import CliRunner

import codeecho
from codeecho import parser as ts_parser
from codeecho.__main__ import _build_ignore, _load_ignore_file, main

# ---------------------------------------------------------------------------
# --db-dir option
# ---------------------------------------------------------------------------


def test_db_dir_default_creates_db_in_default_location(tmp_path):
    """Without --db-dir the DB is created inside ~/.codeecho (patched to tmp_path)."""
    default_dir = tmp_path / "default_db"
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    with (
        patch("codeecho.__main__.scanner.scan", return_value=[]),
        patch("codeecho.db._DEFAULT_DIR", default_dir),
    ):
        result = runner.invoke(main, [str(scan_dir)])
    assert result.exit_code == 0
    assert (default_dir / "codeecho.db").exists()


def test_db_dir_custom_creates_db_in_given_directory(tmp_path):
    """Passing --db-dir puts codeecho.db inside the specified directory."""
    db_dir = tmp_path / "dbstore"
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]):
        result = runner.invoke(main, [str(scan_dir), "--db-dir", str(db_dir)])
    assert result.exit_code == 0
    assert (db_dir / "codeecho.db").exists()


def test_db_dir_creates_missing_directory(tmp_path):
    """--db-dir creates the target directory automatically if it does not exist."""
    db_dir = tmp_path / "nested" / "db"
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]):
        runner.invoke(main, [str(scan_dir), "--db-dir", str(db_dir)])
    assert db_dir.is_dir()
    assert (db_dir / "codeecho.db").exists()


def test_db_dir_is_distinct_from_output_dir(tmp_path):
    """--db-dir and --output-dir are independent; each path is respected."""
    db_dir = tmp_path / "db"
    out_dir = tmp_path / "out"
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]):
        result = runner.invoke(
            main,
            [str(scan_dir), "--db-dir", str(db_dir), "--output-dir", str(out_dir)],
        )
    assert result.exit_code == 0
    assert (db_dir / "codeecho.db").exists()
    # No files scanned → no report written, but the directory may be created
    assert not (out_dir / "codeecho-output.json").exists()


# ---------------------------------------------------------------------------
# multi-path argument
# ---------------------------------------------------------------------------


def test_no_path_provided_exits_with_error():
    """Invoking without any PATH argument exits with a usage error."""
    runner = CliRunner()
    result = runner.invoke(main, [])
    assert result.exit_code != 0


def test_single_file_path_is_accepted(tmp_path):
    """A single file path (not a directory) is accepted as a valid scan target."""
    f = tmp_path / "main.py"
    f.write_text("pass", encoding="utf-8")
    db_dir = tmp_path / "db"
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]):
        result = runner.invoke(main, [str(f), "--db-dir", str(db_dir)])
    assert result.exit_code == 0


def test_multiple_paths_are_accepted(tmp_path):
    """Two directory paths can both be specified as scan targets."""
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    db_dir = tmp_path / "db"
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]):
        result = runner.invoke(main, [str(dir_a), str(dir_b), "--db-dir", str(db_dir)])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# --target-list option
# ---------------------------------------------------------------------------


def test_target_list_reads_paths_from_file(tmp_path):
    """--target-list reads one path per line, skipping blanks and comments."""
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    list_file = tmp_path / "targets.txt"
    list_file.write_text(f"{dir_a}\n\n# comment\n{dir_b}\n", encoding="utf-8")
    db_dir = tmp_path / "db"
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]) as mock_scan:
        result = runner.invoke(
            main, [str(list_file), "--target-list", "--db-dir", str(db_dir)]
        )
    assert result.exit_code == 0
    scanned_paths = mock_scan.call_args[0][0]
    assert dir_a.resolve() in scanned_paths
    assert dir_b.resolve() in scanned_paths


def test_target_list_rejects_multiple_paths(tmp_path):
    """--target-list requires exactly one PATH argument."""
    f1 = tmp_path / "list1.txt"
    f2 = tmp_path / "list2.txt"
    f1.write_text("x\n", encoding="utf-8")
    f2.write_text("y\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(main, [str(f1), str(f2), "--target-list"])
    assert result.exit_code != 0
    assert "single existing file" in result.output


def test_target_list_rejects_directory_path(tmp_path):
    """--target-list requires PATH to be a file, not a directory."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    result = runner.invoke(main, [str(scan_dir), "--target-list"])
    assert result.exit_code != 0
    assert "single existing file" in result.output


def test_target_list_empty_file_exits_with_error(tmp_path):
    """--target-list on a file with no real entries exits with a usage error."""
    list_file = tmp_path / "targets.txt"
    list_file.write_text("# just a comment\n\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(main, [str(list_file), "--target-list"])
    assert result.exit_code != 0
    assert "no target paths" in result.output


# ---------------------------------------------------------------------------
# --basis option
# ---------------------------------------------------------------------------


def test_basis_targets_merged_into_scan(tmp_path):
    """--basis paths not already in PATH are added to the scan automatically."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    basis_dir = tmp_path / "reference"
    basis_dir.mkdir()
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text(f"{basis_dir}\n", encoding="utf-8")
    db_dir = tmp_path / "db"
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]) as mock_scan:
        result = runner.invoke(
            main, [str(scan_dir), "--basis", str(basis_list), "--db-dir", str(db_dir)]
        )
    assert result.exit_code == 0
    scanned_paths = mock_scan.call_args[0][0]
    assert scan_dir.resolve() in scanned_paths
    assert basis_dir.resolve() in scanned_paths


def test_basis_empty_file_exits_with_error(tmp_path):
    """--basis file with no real entries exits with a usage error."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("# just a comment\n\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(main, [str(scan_dir), "--basis", str(basis_list)])
    assert result.exit_code != 0
    assert "no target paths" in result.output


def test_basis_rejects_missing_file(tmp_path):
    """--basis requires the given path to exist."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    runner = CliRunner()
    result = runner.invoke(
        main, [str(scan_dir), "--basis", str(tmp_path / "missing.txt")]
    )
    assert result.exit_code != 0


def test_basis_relative_entry_not_merged_into_scan(tmp_path):
    """A relative --basis entry (e.g. a bare filename) is not treated as a scan root."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("SomeFile.gs\n", encoding="utf-8")
    db_dir = tmp_path / "db"
    runner = CliRunner()
    with patch("codeecho.__main__.scanner.scan", return_value=[]) as mock_scan:
        result = runner.invoke(
            main, [str(scan_dir), "--basis", str(basis_list), "--db-dir", str(db_dir)]
        )
    assert result.exit_code == 0
    scanned_paths = mock_scan.call_args[0][0]
    assert scanned_paths == (scan_dir.resolve(),)


def test_basis_relative_entry_matches_file_anywhere_in_scan(tmp_path):
    """A relative --basis entry matches a same-named file discovered anywhere in the scan."""
    scan_dir = tmp_path / "src"
    nested_dir = scan_dir / "nested"
    nested_dir.mkdir(parents=True)
    target_file = nested_dir / "IInfuser.gs"
    target_file.write_text("class IInfuser {}\n", encoding="utf-8")
    other_file = scan_dir / "Other.gs"
    other_file.write_text("class Other {}\n", encoding="utf-8")
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("IInfuser.gs\n", encoding="utf-8")
    db_dir = tmp_path / "db"

    captured = {}

    def fake_write_reports(
        result, findings, output_dir, output, fmt, basis_files=None
    ):  # pylint: disable=too-many-arguments,unused-argument
        captured["basis_files"] = basis_files
        return []

    runner = CliRunner()
    with patch("codeecho.__main__._write_reports", side_effect=fake_write_reports):
        result = runner.invoke(
            main, [str(scan_dir), "--basis", str(basis_list), "--db-dir", str(db_dir)]
        )
    assert result.exit_code == 0
    assert captured["basis_files"] == frozenset({str(target_file.resolve())})


def test_basis_warns_when_no_overlap_with_scanned_files(tmp_path):
    """A warning is printed when no scanned file falls under any --basis path."""
    scan_dir = tmp_path / "src"
    scan_dir.mkdir()
    (scan_dir / "a.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    basis_dir = tmp_path / "unrelated"
    basis_dir.mkdir()
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text(f"{basis_dir}\n", encoding="utf-8")
    db_dir = tmp_path / "db"
    runner = CliRunner()
    result = runner.invoke(
        main, [str(scan_dir), "--basis", str(basis_list), "--db-dir", str(db_dir)]
    )
    assert result.exit_code == 0
    assert "none of the --basis paths matched" in result.output


def test_basis_files_passed_to_report_writers(tmp_path):
    """Resolved basis files are threaded through to the report writers."""
    scan_dir = tmp_path / "scan"
    scan_dir.mkdir()
    basis_dir = tmp_path / "basis"
    basis_dir.mkdir()
    basis_file = basis_dir / "a.py"
    basis_file.write_text("def foo():\n    pass\n", encoding="utf-8")
    other_file = scan_dir / "b.py"
    other_file.write_text("def bar():\n    pass\n", encoding="utf-8")
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text(f"{basis_dir}\n", encoding="utf-8")
    db_dir = tmp_path / "db"

    discovered = [(basis_file.resolve(), "Python"), (other_file.resolve(), "Python")]
    captured = {}

    def fake_write_reports(
        result, findings, output_dir, output, fmt, basis_files=None
    ):  # pylint: disable=too-many-arguments,unused-argument
        captured["basis_files"] = basis_files
        return []

    runner = CliRunner()
    with (
        patch("codeecho.__main__.scanner.scan", return_value=discovered),
        patch("codeecho.__main__._write_reports", side_effect=fake_write_reports),
    ):
        result = runner.invoke(
            main,
            [str(scan_dir), "--basis", str(basis_list), "--db-dir", str(db_dir)],
        )
    assert result.exit_code == 0
    assert captured["basis_files"] == frozenset({str(basis_file.resolve())})


# ---------------------------------------------------------------------------
# --code-blocks-only option
# ---------------------------------------------------------------------------


def _run_and_capture_fragment_types(tmp_path, extra_args):
    """Invoke the CLI on a small Python file and return the extracted fragment types."""
    src = tmp_path / "a.py"
    body = "".join(f"    x{i} = {i}\n" for i in range(12))
    src.write_text(f"def foo():\n{body}    return x0\n", encoding="utf-8")
    captured: list[str] = []

    def fake_detect(session_db, session_id, *_args):
        captured.extend(f.fragment_type for f in session_db.get_fragments(session_id))
        return 0, 0, 0

    with patch("codeecho.__main__.detect", side_effect=fake_detect):
        result = CliRunner().invoke(
            main,
            [str(src), "--db-dir", str(tmp_path / "db"), "--format", "json"]
            + extra_args,
        )
    assert result.exit_code == 0, result.output
    return set(captured)


def test_code_blocks_only_skips_file_fragments(tmp_path):
    """--code-blocks-only extracts functions/classes but no whole-file fragments."""
    types = _run_and_capture_fragment_types(tmp_path, ["--code-blocks-only"])
    assert types == {"function"}


def test_default_includes_file_fragments(tmp_path):
    """Without --code-blocks-only, whole-file fragments are still extracted."""
    types = _run_and_capture_fragment_types(tmp_path, [])
    assert types == {"function", "file"}


# ---------------------------------------------------------------------------
# _load_ignore_file / _build_ignore (config.ini override support)
# ---------------------------------------------------------------------------


def _config_returning(ignore_file: str):
    """Build a Config stand-in whose ignore filename is *ignore_file*.

    :since: 2.0.0
    """
    return SimpleNamespace(get_ignore_file=lambda: ignore_file)


def test_load_ignore_file_missing_returns_none(tmp_path):
    """A missing ignore file path is reported as None instead of raising."""
    assert _load_ignore_file(tmp_path / "missing.ignore", tmp_path) is None


def test_load_ignore_file_existing_returns_ignore_file(tmp_path):
    """An existing ignore file path loads successfully."""
    ignore_path = tmp_path / ".ignore"
    ignore_path.write_text("*.log\n", encoding="utf-8")
    result = _load_ignore_file(ignore_path, tmp_path)
    assert result is not None
    assert result.is_ignored(tmp_path / "debug.log")


def test_build_ignore_uses_custom_filename_from_config(tmp_path):
    """_build_ignore prefers the filename returned by the config override."""
    custom_ignore = tmp_path / "custom.ignore"
    custom_ignore.write_text("*.tmp\n", encoding="utf-8")
    with patch("codeecho.__main__.CONF_DIR", str(tmp_path)):
        result = _build_ignore(_config_returning("custom.ignore"), tmp_path)
    assert result is not None
    assert result.is_ignored(tmp_path / "scratch.tmp")


def test_build_ignore_falls_back_to_default_when_custom_missing(tmp_path):
    """_build_ignore falls back to the default ignore file if the custom one is missing."""
    default_ignore = tmp_path / ".ignore"
    default_ignore.write_text("*.log\n", encoding="utf-8")
    with (
        patch("codeecho.__main__.CONF_DIR", str(tmp_path)),
        patch("codeecho.__main__.DEFAULT_IGNORE_PATH", str(default_ignore)),
    ):
        result = _build_ignore(_config_returning("missing.ignore"), tmp_path)
    assert result is not None
    assert result.is_ignored(tmp_path / "debug.log")


def test_build_ignore_returns_none_when_nothing_usable(tmp_path):
    """_build_ignore returns None when neither the custom nor default ignore file exists."""
    with (
        patch("codeecho.__main__.CONF_DIR", str(tmp_path)),
        patch("codeecho.__main__.DEFAULT_IGNORE_PATH", str(tmp_path / ".ignore")),
    ):
        result = _build_ignore(_config_returning("missing.ignore"), tmp_path)
    assert result is None


# ---------------------------------------------------------------------------
# exit status
# ---------------------------------------------------------------------------


def _write_source(path: Path, name: str = "foo", lines: int = 12) -> None:
    """Write a one-function Python file long enough to be considered.

    :since: 2.0.0
    """
    body = "".join(f"    x{i} = {i}\n" for i in range(lines))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"def {name}():\n{body}    return x0\n", encoding="utf-8")


def _duplicated_tree(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    _write_source(src / "a.py")
    _write_source(src / "b.py")
    return src


def _invoke(tmp_path: Path, *args):
    """Run the CLI with its reports and database kept inside *tmp_path*.

    :since: 2.0.0
    """
    fixed = ["--output-dir", str(tmp_path / "out"), "--db-dir", str(tmp_path / "db")]
    return CliRunner().invoke(main, [*(str(a) for a in args), *fixed])


def test_exit_1_with_findings_after_writing_reports(tmp_path):
    result = _invoke(tmp_path, _duplicated_tree(tmp_path))
    assert result.exit_code == 1, result.output
    assert (tmp_path / "out" / "codeecho-output.json").is_file()
    assert (tmp_path / "out" / "codeecho-output.html").is_file()


def test_exit_0_for_a_file_holding_a_single_function(tmp_path):
    _write_source(tmp_path / "src" / "a.py")
    result = _invoke(tmp_path, tmp_path / "src")
    assert result.exit_code == 0, result.output


def test_exit_0_when_basis_touches_no_group(tmp_path):
    src = _duplicated_tree(tmp_path)
    (src / "c.py").write_text("VALUE = 1\n", encoding="utf-8")
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("c.py\n", encoding="utf-8")
    result = _invoke(tmp_path, src, "--basis", basis_list)
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize("failure", [RuntimeError("boom"), KeyboardInterrupt()])
def test_exit_2_on_unexpected_error_or_interrupt(tmp_path, failure):
    with patch("codeecho.__main__.detect", side_effect=failure):
        result = _invoke(tmp_path, _duplicated_tree(tmp_path))
    assert result.exit_code == 2, result.output


def test_unprocessable_files_are_shown_and_logged_without_changing_status(
    tmp_path, caplog
):
    src = tmp_path / "src"
    _write_source(src / "a.py")
    (src / "broken.py").write_text("BROKEN\n", encoding="utf-8")
    (src / "unparsed.py").write_text("UNPARSED\n", encoding="utf-8")
    original = ts_parser.parse

    def fake_parse(source_bytes, language):
        if b"BROKEN" in source_bytes:
            raise ValueError("bad file")
        return None if b"UNPARSED" in source_bytes else original(source_bytes, language)

    with patch("codeecho.__main__.ts_parser.parse", side_effect=fake_parse):
        result = _invoke(tmp_path, src)
    assert result.exit_code == 0, result.output
    assert "Error processing broken.py" in result.output
    assert "Error processing unparsed.py" in result.output
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert any("broken.py" in message for message in warnings)
    assert any("unparsed.py" in message for message in warnings)


_OUT, _ERR, _BOTH = ("stdout",), ("stderr",), ("stdout", "stderr")


@pytest.mark.parametrize(
    "args, closed, expected",
    [
        (["src"], _OUT, 2),
        (["src"], _ERR, 1),
        (["src"], _BOTH, 2),
        (["--version"], _OUT, 2),
        (["--version"], _ERR, 0),
        (["--version"], _BOTH, 2),
        (["--help"], _OUT, 2),
        (["--help"], _ERR, 0),
        (["--help"], _BOTH, 2),
        *[
            (bad, closed, 2)
            for bad in (
                ["src", "--types", "9"],
                ["src", "--threshold", "5"],
                ["src", "--nope"],
                ["missing"],
            )
            for closed in (_OUT, _ERR, _BOTH)
        ],
    ],
)
def test_exit_status_when_an_output_pipe_is_closed_early(
    tmp_path, args, closed, expected
):
    _duplicated_tree(tmp_path)
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1])}
    streams = {
        name: subprocess.PIPE if name in closed else subprocess.DEVNULL
        for name in _BOTH
    }
    command = [sys.executable, "-m", "codeecho", *args, "--db-dir", "db"]
    with subprocess.Popen(command, cwd=tmp_path, env=env, **streams) as process:
        for name in closed:
            getattr(process, name).close()
    assert process.returncode == expected


def test_exit_2_when_a_library_tries_to_exit_during_the_run(tmp_path):
    """Rich raises ``SystemExit(1)`` on a broken pipe on Linux and macOS.

    :since: 2.0.0
    """
    with patch("codeecho.__main__._run", side_effect=SystemExit(1)):
        result = _invoke(tmp_path, _duplicated_tree(tmp_path))
    assert result.exit_code == 2, result.output


@pytest.mark.parametrize(
    "duplicated, expected", [(False, 0), (True, 1)], ids=["clean", "findings"]
)
def test_exit_status_is_kept_without_standard_streams(tmp_path, duplicated, expected):
    """A run under ``pythonw.exe`` or a silent scheduler has neither stdout nor stderr.

    :since: 2.0.0
    """
    if duplicated:
        _duplicated_tree(tmp_path)
    else:
        _write_source(tmp_path / "src" / "a.py")
    code = "import sys; sys.stdout = sys.stderr = None; from codeecho.__main__ import main; main(sys.argv[1:])"
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1])}
    completed = subprocess.run(
        [sys.executable, "-c", code, "src", "--db-dir", "db"],
        cwd=tmp_path,
        env=env,
        check=False,
    )
    assert completed.returncode == expected


@pytest.mark.parametrize("broken", ["log_file", "logging_ini"])
def test_exit_2_when_configuration_or_logging_setup_fails(tmp_path, broken):
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1])}
    env.pop("CODEECHO_CONFIG_DIR", None)
    if broken == "log_file":
        (tmp_path / "codeecho.log").mkdir()
    else:
        config_dir = tmp_path / "conf"
        config_dir.mkdir()
        ini = (Path(codeecho.__file__).parent / "logging.ini").read_text(
            encoding="utf-8"
        )
        (config_dir / "logging.ini").write_text(
            ini.replace("(sys.stderr,)", "(sys.stderrr,)"), encoding="utf-8"
        )
        env["CODEECHO_CONFIG_DIR"] = str(config_dir)
    completed = subprocess.run(
        [sys.executable, "-m", "codeecho", "--version"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 2, completed.stderr
    assert "cannot set up configuration or logging" in completed.stderr


# ---------------------------------------------------------------------------
# --write-baseline
# ---------------------------------------------------------------------------


def _write_baseline_counts(tmp_path: Path, *args) -> tuple[int, dict]:
    """Run with --write-baseline and return the exit status and the recorded counts.

    :since: 2.0.0
    """
    baseline = tmp_path / "baseline.json"
    result = _invoke(tmp_path, *args, "--write-baseline", baseline)
    assert "Baseline written:" in result.output, result.output
    return result.exit_code, json.loads(baseline.read_text(encoding="utf-8"))["counts"]


def test_write_baseline_records_counts_and_still_writes_reports(tmp_path):
    exit_code, counts = _write_baseline_counts(tmp_path, _duplicated_tree(tmp_path))
    assert exit_code == 1
    assert counts == {"src/a.py": {"1": 1}, "src/b.py": {"1": 1}}
    assert (tmp_path / "out" / "codeecho-output.json").is_file()


def test_write_baseline_without_findings_has_no_counts(tmp_path):
    _write_source(tmp_path / "src" / "a.py")
    assert _write_baseline_counts(tmp_path, tmp_path / "src") == (0, {})


def test_write_baseline_without_supported_files(tmp_path):
    (tmp_path / "src").mkdir()
    assert _write_baseline_counts(tmp_path, tmp_path / "src") == (0, {})


def test_write_baseline_counts_are_narrowed_by_types_and_basis(tmp_path):
    src = _duplicated_tree(tmp_path)
    _write_source(src / "c.py", name="bar", lines=30)
    _write_source(src / "d.py", name="bar", lines=30)
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("a.py\n", encoding="utf-8")
    _, counts = _write_baseline_counts(
        tmp_path, src, "--types", "2", "--basis", basis_list
    )
    assert counts == {"src/a.py": {"2": 1}, "src/b.py": {"2": 1}}


# ---------------------------------------------------------------------------
# --baseline
# ---------------------------------------------------------------------------


def _baselined_tree(tmp_path: Path) -> tuple[Path, Path]:
    """A duplicated tree and the baseline written from it.

    :since: 2.0.0
    """
    src = _duplicated_tree(tmp_path)
    baseline = tmp_path / "baseline.json"
    _invoke(tmp_path, src, "--write-baseline", baseline)
    return src, baseline


def _report(tmp_path: Path) -> dict:
    return json.loads(
        (tmp_path / "out" / "codeecho-output.json").read_text(encoding="utf-8")
    )


def test_baseline_passes_unchanged_code_and_says_it_was_applied(tmp_path):
    src, baseline = _baselined_tree(tmp_path)
    result = _invoke(tmp_path, src, "--baseline", baseline)
    assert result.exit_code == 0, result.output
    assert "Baseline applied:" in result.output
    assert "Hidden by baseline: 1 clone groups" in result.output
    report = _report(tmp_path)
    assert report["clone_groups"] == []
    assert report["summary"]["type1_groups"] == 0
    assert report["baseline"]["hidden_groups"] == 1


def test_baseline_works_from_a_copy_in_another_folder(tmp_path):
    _baselined_tree(tmp_path / "original")
    shutil.copytree(tmp_path / "original", tmp_path / "copy")
    result = _invoke(
        tmp_path,
        tmp_path / "copy" / "src",
        "--baseline",
        tmp_path / "copy" / "baseline.json",
    )
    assert result.exit_code == 0, result.output


def test_baseline_fails_new_duplication_and_reports_the_whole_file_and_type(tmp_path):
    src, baseline = _baselined_tree(tmp_path)
    for name in ("a.py", "b.py"):
        body = "".join(f"    y{i} = {i} * 2\n" for i in range(20))
        with (src / name).open("a", encoding="utf-8") as handle:
            handle.write(f"\n\ndef bar():\n{body}    return y0\n")
    result = _invoke(tmp_path, src, "--baseline", baseline)
    assert result.exit_code == 1, result.output
    report = _report(tmp_path)
    # The two whole files are now one group and each function another, all over the baseline of 1.
    assert report["summary"]["type1_groups"] == 3
    assert report["baseline"]["hidden_groups"] == 0


def test_baseline_passes_reduced_duplication_and_is_not_changed(tmp_path):
    src, baseline = _baselined_tree(tmp_path)
    before = baseline.read_bytes()
    (src / "b.py").unlink()
    result = _invoke(tmp_path, src, "--baseline", baseline)
    assert result.exit_code == 0, result.output
    assert baseline.read_bytes() == before


def test_baseline_warns_about_differing_settings_and_continues(tmp_path, caplog):
    src, baseline = _baselined_tree(tmp_path)
    result = _invoke(tmp_path, src, "--baseline", baseline, "--threshold", "0.6")
    assert result.exit_code == 0, result.output
    assert "threshold differs from the baseline" in result.output
    assert any(
        "threshold differs" in r.getMessage()
        for r in caplog.records
        if r.levelname == "WARNING"
    )
    assert _report(tmp_path)["baseline"]["setting_differences"] == [
        {"setting": "threshold", "baseline": 0.8, "current": 0.6}
    ]


def test_baseline_narrows_with_basis_and_types(tmp_path):
    src = _duplicated_tree(tmp_path)
    _write_source(src / "c.py", name="bar", lines=30)
    _write_source(src / "d.py", name="bar", lines=30)
    basis_list = tmp_path / "basis.txt"
    basis_list.write_text("a.py\n", encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    narrowed = ("--basis", basis_list, "--types", "1")
    _invoke(tmp_path, src, *narrowed, "--write-baseline", baseline)
    result = _invoke(tmp_path, src, *narrowed, "--baseline", baseline)
    assert result.exit_code == 0, result.output
    assert _report(tmp_path)["baseline"]["hidden_groups"] == 1


def test_baseline_without_supported_files_still_says_it_was_applied(tmp_path):
    _, baseline = _baselined_tree(tmp_path)
    (tmp_path / "empty").mkdir()
    result = _invoke(tmp_path, tmp_path / "empty", "--baseline", baseline)
    assert result.exit_code == 0, result.output
    assert "Hidden by baseline: 0 clone groups" in result.output


def test_baseline_and_write_baseline_cannot_be_combined(tmp_path):
    src, baseline = _baselined_tree(tmp_path / "setup")
    result = _invoke(
        tmp_path, src, "--baseline", baseline, "--write-baseline", tmp_path / "new.json"
    )
    assert result.exit_code == 2
    assert "cannot be used together" in result.output
    assert not (tmp_path / "out").exists()
    assert not (tmp_path / "new.json").exists()


@pytest.mark.parametrize("content", [None, "not json", "{}"])
def test_invalid_baseline_is_rejected_and_nothing_is_written(tmp_path, content):
    baseline = tmp_path / "baseline.json"
    if content is not None:
        baseline.write_text(content, encoding="utf-8")
    result = _invoke(tmp_path, _duplicated_tree(tmp_path), "--baseline", baseline)
    assert result.exit_code == 2
    assert "--baseline" in result.output
    assert not (tmp_path / "out").exists()
    assert not (tmp_path / "db").exists()


def test_baseline_that_is_a_report_output_is_rejected_and_kept(tmp_path):
    src, baseline = _baselined_tree(tmp_path)
    report_named = tmp_path / "out" / "codeecho-output.json"
    shutil.copyfile(baseline, report_named)
    result = _invoke(tmp_path, src, "--baseline", report_named)
    assert result.exit_code == 2
    assert "report output" in result.output
    assert report_named.read_bytes() == baseline.read_bytes()


# ---------------------------------------------------------------------------
# input validation
# ---------------------------------------------------------------------------


def _assert_rejected_without_writing(
    tmp_path: Path, monkeypatch, args: list[str], named: str
) -> None:
    """Run from *tmp_path* and require exit 2, a message naming *named*, and no output.

    :since: 2.0.0
    """
    monkeypatch.chdir(tmp_path)
    before = sorted(tmp_path.rglob("*"))
    result = CliRunner().invoke(main, args)
    assert result.exit_code == 2, result.output
    assert named in result.output
    assert sorted(tmp_path.rglob("*")) == before


@pytest.mark.parametrize(
    "bad, named",
    [
        (["--types", "1,9"], "--types"),
        (["--threshold", "1.5"], "--threshold"),
        (["--threshold", "nan"], "--threshold"),
        (["--min-tokens", "0"], "--min-tokens"),
        (["--format", "xml"], "--format"),
        (["--output", ""], "--output"),
        (["--output", "a/b"], "--output"),
        (["--exclude", " "], "--exclude"),
        (["--output-dir", ""], "--output-dir"),
        (["--db-dir", ""], "--db-dir"),
        (["--basis", "missing.txt"], "--basis"),
        (["--basis", "src"], "--basis"),
        (["--baseline", ""], "--baseline"),
        (["--write-baseline", ""], "--write-baseline"),
        (["--write-baseline", "app.py"], "--write-baseline"),
        (["--write-baseline", "reports/codeecho-output.json"], "--write-baseline"),
        # Folders that do not exist yet, but that the run would create.
        (["--write-baseline", "reports"], "--write-baseline"),
        (["--output-dir", "out/sub", "--write-baseline", "out"], "--write-baseline"),
        (["--write-baseline", "db"], "--write-baseline"),
    ],
)
def test_invalid_option_is_rejected_and_nothing_is_written(
    tmp_path, monkeypatch, bad, named
):
    src = _duplicated_tree(tmp_path)
    _assert_rejected_without_writing(
        tmp_path, monkeypatch, [str(src), "--db-dir", "db", *bad], named
    )


def test_write_baseline_cannot_be_the_default_database_folder(tmp_path, monkeypatch):
    src = _duplicated_tree(tmp_path)
    monkeypatch.setattr("codeecho.db._DEFAULT_DIR", tmp_path / "home")
    args = [str(src), "--write-baseline", "home"]
    _assert_rejected_without_writing(tmp_path, monkeypatch, args, "--write-baseline")


@pytest.mark.parametrize("path", ["", "missing"])
def test_invalid_path_is_rejected(tmp_path, monkeypatch, path):
    _assert_rejected_without_writing(
        tmp_path, monkeypatch, [path, "--db-dir", "db"], "PATH"
    )


@pytest.mark.parametrize(
    "extra, named",
    [
        (["--target-list"], "does not exist"),
        (["--target-list", "--write-baseline", "list.txt"], "does not exist"),
    ],
)
def test_target_list_with_a_missing_entry_is_rejected(
    tmp_path, monkeypatch, extra, named
):
    (tmp_path / "list.txt").write_text("gone\n", encoding="utf-8")
    _assert_rejected_without_writing(
        tmp_path, monkeypatch, ["list.txt", "--db-dir", "db", *extra], named
    )


@pytest.mark.parametrize("option", ["--target-list", "--basis"])
def test_write_baseline_cannot_overwrite_a_list_file(tmp_path, monkeypatch, option):
    src = _duplicated_tree(tmp_path)
    (tmp_path / "list.txt").write_text(f"{src}\n", encoding="utf-8")
    inputs = (
        ["list.txt", "--target-list"]
        if option == "--target-list"
        else [str(src), "--basis", "list.txt"]
    )
    args = [*inputs, "--db-dir", "db", "--write-baseline", "list.txt"]
    _assert_rejected_without_writing(tmp_path, monkeypatch, args, "--write-baseline")


def test_basis_with_a_missing_full_path_entry_is_rejected(tmp_path, monkeypatch):
    src = _duplicated_tree(tmp_path)
    (tmp_path / "list.txt").write_text(f"{tmp_path / 'gone'}\n", encoding="utf-8")
    args = [str(src), "--db-dir", "db", "--basis", "list.txt"]
    _assert_rejected_without_writing(tmp_path, monkeypatch, args, "--basis")
