"""
CLI entry point for codeecho.

Invoked via::

    poetry run python -m codeecho [OPTIONS] PATH

:author: Ron Webb
:since: 1.0.0
"""

import json
import os
import sys
import uuid
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path

import click
from braincraft import IgnoreFile
from logenrich import setup_logger
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
)
from rich.table import Table

from . import __version__, CONF_DIR, DEFAULT_IGNORE_PATH
from . import baseline as baseline_module
from . import basis as basis_module
from . import extractor, fingerprint, parser as ts_parser, scanner, validation
from .config import Config
from .db import SessionDB, get_db_path
from .detector import detect
from .findings import count_by_type, load_findings
from .models import Baseline, BaselineOutcome, ReportGroup, ScanResult, ScanSettings
from .reporter import html_reporter, json_reporter, report_paths
from .streams import PipeSafeCommand, release_output

_logger = setup_logger("codeecho.__main__")

_FORMAT_CHOICES = click.Choice(["json", "html", "both"])


@dataclass(frozen=True)
class CliOptions:  # pylint: disable=too-many-instance-attributes
    """The command-line values of one run.

    :author: Ron Webb
    :since: 2.0.0
    """

    paths: tuple[Path, ...]
    types: str
    threshold: float
    output: str
    output_dir: str | None
    db_dir: str | None
    fmt: str
    min_tokens: int
    exclude: tuple[str, ...]
    target_list: bool
    basis_path: Path | None
    code_blocks_only: bool
    write_baseline: str | None
    baseline: str | None


@dataclass(frozen=True)
class RunPlan:  # pylint: disable=too-many-instance-attributes
    """The validated inputs of one run.

    :author: Ron Webb
    :since: 2.0.0
    """

    options: CliOptions
    settings: ScanSettings
    targets: list[Path]
    basis_targets: list[Path]
    output_dir: Path
    db_path: Path
    write_baseline: Path | None
    baseline_path: Path | None
    baseline: Baseline | None


@dataclass(frozen=True)
class ScanOutcome:
    """What scanning the targets produced.

    :author: Ron Webb
    :since: 2.0.0
    """

    session_id: str
    files_scanned: int
    fragments_extracted: int
    type_counts: tuple[int, int, int]
    findings: list[ReportGroup]
    basis_files: frozenset[str] | None


def _load_ignore_file(ignore_path: Path, base_dir: Path) -> IgnoreFile | None:
    """Load an :class:`IgnoreFile` from *ignore_path*, logging failures.

    Returns ``None`` on a missing or non-UTF-8 file instead of raising.

    :since: 1.2.0
    """
    try:
        return IgnoreFile(ignore_path, base_dir=base_dir)
    except FileNotFoundError:
        _logger.warning("Ignore file not found at %s", ignore_path)
        return None
    except UnicodeDecodeError as exc:
        _logger.warning("Ignore file at %s is not valid UTF-8: %s", ignore_path, exc)
        return None


def _build_ignore(config: Config, base_dir: Path) -> IgnoreFile | None:
    """Build a path-ignore matcher anchored at *base_dir*.

    The ignore filename is resolved from ``config.ini``'s ``[override]
    ignore-file`` setting under :data:`CONF_DIR`; when that file is missing,
    the bundled default ``.ignore`` is tried instead.

    :since: 1.2.0
    """
    custom_path = Path(CONF_DIR) / config.get_ignore_file()
    ignore = _load_ignore_file(custom_path, base_dir)
    if ignore is not None:
        return ignore
    if custom_path == Path(DEFAULT_IGNORE_PATH):
        return None
    return _load_ignore_file(Path(DEFAULT_IGNORE_PATH), base_dir)


def _resolve_target_paths(
    paths: tuple[Path, ...], target_list: bool
) -> tuple[Path, ...]:
    """Validate *paths* and expand ``--target-list`` into concrete target paths.

    :since: 1.2.0
    """
    if not paths:
        raise click.UsageError("At least one PATH is required.")

    if not target_list:
        return paths

    if len(paths) != 1 or not paths[0].is_file():
        raise click.UsageError(
            f"--target-list requires PATH to be a single existing file, not: {', '.join(map(str, paths))}"
        )
    expanded = validation.read_list_file(paths[0], "--target-list")
    validation.check_entries_exist(expanded, "--target-list")
    return tuple(expanded)


def _read_basis_targets(basis_path: Path | None) -> list[Path]:
    """Read the basis path(s) listed in *basis_path*, if given.

    Absolute entries are resolved (normalising case/symlinks); relative entries
    (e.g. a bare filename) are left as-is so they can be matched by filename/suffix
    against the scanned files instead of being resolved against the current
    working directory.

    :since: 1.2.0
    """
    if basis_path is None:
        return []
    entries = validation.read_list_file(basis_path, "--basis")
    validation.check_entries_exist([p for p in entries if p.is_absolute()], "--basis")
    return [p.resolve() if p.is_absolute() else p for p in entries]


def _discover_files(
    console: Console, config: Config, resolved: list[Path], exclude: tuple[str, ...]
) -> list[tuple[Path, str]]:
    """Print scan targets and return the discovered ``(file, language)`` pairs.

    :since: 1.2.0
    """
    for target_path in resolved:
        console.print(f"[dim]Scanning:[/dim] [bold]{target_path}[/bold]")
    try:
        base_dir = Path(os.path.commonpath(resolved))
        if not base_dir.is_dir():
            base_dir = base_dir.parent
    except ValueError:
        base_dir = Path.cwd()
    ignore_file = _build_ignore(config, base_dir)
    return scanner.scan(
        tuple(resolved), exclude_patterns=exclude, ignore_file=ignore_file
    )


@click.command(
    name="codeecho",
    cls=PipeSafeCommand,
    context_settings={"help_option_names": ["-h", "--help"]},
)
@click.version_option(
    version=__version__, prog_name="codeecho", message="%(prog)s v%(version)s"
)
@click.argument(
    "paths",
    nargs=-1,
    type=click.Path(exists=True, file_okay=True, dir_okay=True, path_type=Path),
)
@click.option(
    "--types",
    default="all",
    show_default=True,
    metavar="TYPES",
    help="Clone types to detect: comma-separated (e.g. '1,2') or 'all'.",
)
@click.option(
    "--threshold",
    default=0.8,
    show_default=True,
    type=click.FloatRange(0.0, 1.0),
    help="Jaccard similarity threshold for Type-3 (near-duplicate) detection.",
)
@click.option(
    "--output",
    default="codeecho-output",
    show_default=True,
    metavar="NAME",
    help="Base name (without extension) for output file(s).",
)
@click.option(
    "--output-dir",
    default=None,
    show_default=False,
    metavar="DIR",
    help="Directory where output file(s) will be written.  [default: <cwd>/reports]",
)
@click.option(
    "--db-dir",
    "db_dir",
    default=None,
    show_default=False,
    metavar="DIR",
    help="Directory for the SQLite scratch database.  [default: ~/.codeecho]",
)
@click.option(
    "--format",
    "fmt",
    default="both",
    show_default=True,
    type=_FORMAT_CHOICES,
    help="Output format.",
)
@click.option(
    "--min-tokens",
    default=10,
    show_default=True,
    type=click.IntRange(1),
    help="Minimum line count for a fragment to be considered.",
)
@click.option(
    "--exclude",
    multiple=True,
    metavar="PATTERN",
    help="Glob pattern(s) to exclude from scanning (repeatable).",
)
@click.option(
    "--target-list",
    "target_list",
    is_flag=True,
    default=False,
    help=(
        "Treat PATH as a single existing file listing target paths (files "
        "and/or directories), one per line, instead of individual PATH "
        "arguments. Blank lines and lines starting with '#' are skipped."
    ),
)
@click.option(
    "--basis",
    "basis_path",
    default=None,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    metavar="FILE",
    help=(
        "File listing basis target paths, one per line, same format as "
        "--target-list. Absolute file/directory entries are added to the scan "
        "automatically and matched exactly; relative entries (e.g. a bare "
        "filename) are matched by filename/suffix against any file discovered "
        "in the scan. The report is filtered to only clone groups that touch "
        "at least one basis file; groups duplicated purely among basis files "
        "are flagged as such."
    ),
)
@click.option(
    "--code-blocks-only",
    "code_blocks_only",
    is_flag=True,
    default=False,
    help=(
        "Only process code blocks (functions and classes); whole-file "
        "fragments are not extracted or checked for duplicates."
    ),
)
@click.option(
    "--write-baseline",
    "write_baseline",
    default=None,
    metavar="FILE",
    help="Record the finding counts per file and clone type in this JSON file.",
)
@click.option(
    "--baseline",
    "baseline",
    default=None,
    metavar="FILE",
    help=(
        "Report only findings above the counts in this file, written by --write-baseline. "
        "Cannot be combined with --write-baseline."
    ),
)
def main(**kwargs) -> None:
    """Scan one or more PATH(s) for duplicate and near-duplicate code.

    Each PATH may be a file or a directory.  Generates JSON and/or HTML reports,
    then removes the intermediate session data from the embedded database.

    Exits with status 0 when nothing is found, 1 when there are findings, and
    2 on invalid input or failure.

    :since: 1.0.0
    """
    console = Console()
    try:
        console.print(
            Panel(
                f"[bold cyan]codeecho[/bold cyan] [dim]v{__version__}[/dim]  —  Code Duplicate Scanner",
                border_style="dim",
            )
        )
        has_findings = _run(console, Config(), CliOptions(**kwargs))
        if sys.stdout is not None:
            sys.stdout.flush()  # A result that cannot be delivered is a failed run.
    except click.ClickException:
        raise
    # SystemExit is Rich's reaction to a broken pipe on Linux and macOS; it would exit 1.
    except (
        Exception,
        KeyboardInterrupt,
        SystemExit,
    ) as exc:  # pylint: disable=broad-exception-caught
        # Status 1 means "findings", so no failure may reach Python's or Click's default of 1.
        _logger.exception("codeecho failed.")
        with suppress(OSError):
            console.print(
                f"[red]codeecho failed: {escape(str(exc) or type(exc).__name__)}[/red]"
            )
        raise click.exceptions.Exit(2) from exc
    finally:
        release_output()
    if has_findings:
        raise click.exceptions.Exit(1)


def _run(console: Console, config: Config, options: CliOptions) -> bool:
    """Validate, scan, report, and return whether there are findings.

    :since: 2.0.0
    """
    plan = _validate(options)
    scan = _scan(console, config, plan)
    findings: list[ReportGroup] = [] if scan is None else scan.findings

    outcome = None
    if plan.baseline is not None:
        findings, outcome = baseline_module.compare(
            findings, plan.baseline, plan.baseline_path, plan.settings
        )
        _announce_baseline(console, outcome)

    if scan is not None:
        _publish(console, plan, replace(scan, findings=findings), outcome)
    _write_baseline(console, plan, findings)
    return bool(findings)


def _announce_baseline(console: Console, outcome: BaselineOutcome) -> None:
    """Show that a baseline was applied, and warn about settings that differ from it.

    :since: 2.0.0
    """
    console.print(
        f"[bold]Baseline applied:[/bold] {escape(outcome.path)}", soft_wrap=True
    )
    console.print(f"Hidden by baseline: {outcome.hidden_count} clone groups")
    for difference in outcome.setting_differences:
        _logger.warning("Setting %s", difference.describe())
        console.print(
            f"[yellow]Warning: {escape(difference.describe())}[/yellow]", soft_wrap=True
        )


def _write_baseline(
    console: Console, plan: RunPlan, findings: list[ReportGroup]
) -> None:
    """Record *findings* in the ``--write-baseline`` file, when one was asked for.

    :since: 2.0.0
    """
    if (path := plan.write_baseline) is None:
        return
    baseline_module.save_baseline(
        baseline_module.build_baseline(findings, path.parent, plan.settings), path
    )
    console.print(f"Baseline written: {escape(str(path))}", soft_wrap=True)


def _validate(options: CliOptions) -> RunPlan:
    """Check every input before anything is scanned or created.

    :since: 2.0.0
    """
    if options.write_baseline is not None and options.baseline is not None:
        raise click.UsageError(
            "--write-baseline and --baseline cannot be used together."
        )

    detect_types = validation.parse_types(options.types)
    validation.check_threshold(options.threshold)
    validation.check_exclude(options.exclude)
    validation.check_output_name(options.output)

    paths = _resolve_target_paths(options.paths, options.target_list)
    basis_targets = _read_basis_targets(options.basis_path)
    targets = [p.resolve() for p in paths]
    for target in basis_targets:
        if target.is_absolute() and target not in targets:
            targets.append(target)

    output_dir = validation.check_folder(
        (
            str(Path.cwd() / "reports")
            if options.output_dir is None
            else options.output_dir
        ),
        "--output-dir",
    )
    db_dir = (
        None
        if options.db_dir is None
        else validation.check_folder(options.db_dir, "--db-dir")
    )
    db_path = Path(get_db_path(None if db_dir is None else str(db_dir)))
    report_files = report_paths(output_dir, options.output, options.fmt).values()
    validation.check_report_destinations(report_files)

    write_baseline = None
    if options.write_baseline is not None:
        inputs = [
            *([options.paths[0]] if options.target_list else []),
            *filter(None, [options.basis_path]),
        ]
        write_baseline = validation.check_write_destination(
            options.write_baseline, report_files, inputs, [output_dir, db_path.parent]
        )
    baseline_path, baseline = _load_baseline(options, report_files)

    return RunPlan(
        options=options,
        settings=ScanSettings(
            types=tuple(sorted(detect_types)),
            threshold=options.threshold,
            min_tokens=options.min_tokens,
            code_blocks_only=options.code_blocks_only,
        ),
        targets=targets,
        basis_targets=basis_targets,
        output_dir=output_dir,
        db_path=db_path,
        write_baseline=write_baseline,
        baseline_path=baseline_path,
        baseline=baseline,
    )


def _load_baseline(
    options: CliOptions, report_files: Iterable[Path]
) -> tuple[Path | None, Baseline | None]:
    """Return the resolved ``--baseline`` path and its content, when one was given.

    :since: 2.0.0
    """
    if options.baseline is None:
        return None, None
    validation.reject_blank(options.baseline, "--baseline")
    path = Path(options.baseline).resolve()
    validation.check_not_report_output(path, report_files, "--baseline")
    try:
        return path, baseline_module.load_baseline(path)
    except baseline_module.BaselineError as exc:
        raise click.BadParameter(
            f"{options.baseline!r}: {exc}", param_hint="'--baseline'"
        ) from exc


def _scan(console: Console, config: Config, plan: RunPlan) -> ScanOutcome | None:
    """Scan the targets of *plan*; return ``None`` when they hold no supported files.

    :since: 2.0.0
    """
    options = plan.options
    plan.output_dir.mkdir(parents=True, exist_ok=True)
    session_id = str(uuid.uuid4())
    session_config = {
        "types": options.types,
        "threshold": options.threshold,
        "min_tokens": options.min_tokens,
        "exclude": list(options.exclude),
        "basis": [str(p) for p in plan.basis_targets],
        "code_blocks_only": options.code_blocks_only,
    }

    with SessionDB(db_path=plan.db_path) as session_db:
        session_db.create_session(
            session_id, json.dumps([str(p) for p in plan.targets]), session_config
        )

        files = _discover_files(console, config, plan.targets, options.exclude)

        if not files:
            console.print("[yellow]No supported source files found.[/yellow]")
            session_db.delete_session(session_id)
            return None

        basis_files = _match_basis_files(console, files, plan.basis_targets)

        total_fragments = _process_files(
            console,
            files,
            session_db,
            session_id,
            options.min_tokens,
            options.code_blocks_only,
        )

        type_counts = _detect_clones(
            console, session_db, session_id, set(plan.settings.types), options.threshold
        )
        findings = load_findings(session_db, session_id, basis_files)

        session_db.delete_session(session_id)

    return ScanOutcome(
        session_id, len(files), total_fragments, type_counts, findings, basis_files
    )


def _match_basis_files(
    console: Console, files: list[tuple[Path, str]], basis_targets: list[Path]
) -> frozenset[str] | None:
    """Return the scanned files covered by ``--basis``, or ``None`` when it was not given.

    :since: 2.0.0
    """
    if not basis_targets:
        return None
    basis_files = basis_module.resolve_basis_files(files, basis_targets)
    if not basis_files:
        console.print(
            "[yellow]Warning: none of the --basis paths matched any scanned files.[/yellow]"
        )
    return basis_files


def _publish(
    console: Console, plan: RunPlan, scan: ScanOutcome, outcome: BaselineOutcome | None
) -> None:
    """Write the reports for *scan* and print the summary.

    With a baseline, the group counts describe only the findings above it.

    :since: 2.0.0
    """
    if outcome is None:
        type_counts = scan.type_counts
    else:
        type_counts = tuple(count_by_type(scan.findings).values())
    basis_counts = count_by_type(scan.findings if scan.basis_files is not None else [])
    result = ScanResult(
        session_id=scan.session_id,
        version=__version__,
        scan_path=[str(p) for p in plan.targets],
        files_scanned=scan.files_scanned,
        fragments_extracted=scan.fragments_extracted,
        type1_groups=type_counts[0],
        type2_groups=type_counts[1],
        type3_groups=type_counts[2],
        basis_paths=[str(p) for p in plan.basis_targets],
        basis_type1_groups=basis_counts[1],
        basis_type2_groups=basis_counts[2],
        basis_type3_groups=basis_counts[3],
        baseline=outcome,
    )

    options = plan.options
    written = _write_reports(
        result,
        scan.findings,
        plan.output_dir,
        options.output,
        options.fmt,
        scan.basis_files,
    )
    _print_summary(console, result, written)


def _detect_clones(
    console: Console,
    session_db: SessionDB,
    session_id: str,
    detect_types: set[int],
    threshold: float,
) -> tuple[int, int, int]:
    """Run clone detection and return (type1_count, type2_count, type3_count).

    :since: 1.0.0
    """
    console.print("[dim]Detecting clones…[/dim]")
    return detect(session_db, session_id, detect_types, threshold)


def _write_reports(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    result: ScanResult,
    findings: list[ReportGroup],
    output_dir: Path,
    output: str,
    fmt: str,
    basis_files: frozenset[str] | None = None,
) -> list[Path]:
    """Write the requested report formats and return a list of written paths.

    :since: 1.0.0
    """
    written: list[Path] = []
    paths = report_paths(output_dir, output, fmt)
    if "json" in paths:
        written.append(
            json_reporter.write(result, findings, paths["json"], basis_files)
        )
    if "html" in paths:
        written.append(
            html_reporter.write(result, findings, paths["html"], basis_files)
        )
    return written


def _print_summary(console: Console, result: ScanResult, written: list[Path]) -> None:
    """Print the scan summary table and list of saved report paths.

    :since: 1.0.0
    """
    has_basis = bool(result.basis_paths)

    def _value(count: int, basis_count: int) -> str:
        return f"{count} ({basis_count})" if has_basis else str(count)

    table = Table(title="Scan Summary", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="dim", min_width=26)
    table.add_column("Value", justify="right", style="bold")
    table.add_row("Files scanned", str(result.files_scanned))
    table.add_row("Fragments extracted", str(result.fragments_extracted))
    table.add_row(
        "[red]Type-1[/red] clone groups (exact)",
        _value(result.type1_groups, result.basis_type1_groups),
    )
    table.add_row(
        "[yellow]Type-2[/yellow] clone groups (structural)",
        _value(result.type2_groups, result.basis_type2_groups),
    )
    table.add_row(
        "[green]Type-3[/green] clone groups (near-duplicate)",
        _value(result.type3_groups, result.basis_type3_groups),
    )
    console.print(table)
    if has_basis:
        console.print("[dim]Value in parentheses = basis-touching groups.[/dim]")
    console.print("\n[bold]Reports saved:[/bold]")
    for dest in written:
        console.print(f"  [cyan]•[/cyan] {dest}")


def _process_files(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    console: Console,
    files: list[tuple[Path, str]],
    session_db: SessionDB,
    session_id: str,
    min_tokens: int,
    code_blocks_only: bool = False,
) -> int:
    """Parse, extract, and hash every file; bulk-insert fragments into *session_db*.

    When *code_blocks_only* is ``True``, whole-file fragments are not extracted.

    Returns:
        Total number of fragments extracted.

    :since: 1.0.0
    """
    total = 0
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Processing files…", total=len(files))
        for file_path, language in files:
            try:
                source_bytes = file_path.read_bytes()
                tree = ts_parser.parse(source_bytes, language)
                if tree is None:
                    _report_file_failure(console, file_path, "could not be parsed")
                else:
                    frags = extractor.extract_fragments(
                        tree,
                        source_bytes,
                        file_path,
                        language,
                        session_id,
                        min_tokens,
                        code_blocks_only,
                    )
                    fingerprint.hash_all(frags)
                    session_db.insert_many_fragments(frags)
                    total += len(frags)
            except Exception as exc:  # pylint: disable=broad-exception-caught
                _report_file_failure(console, file_path, str(exc))
            finally:
                progress.advance(task)
    return total


def _report_file_failure(console: Console, file_path: Path, reason: str) -> None:
    """Log and show that *file_path* could not be processed.

    :since: 2.0.0
    """
    _logger.warning("Error processing %s: %s", file_path, reason)
    console.print(
        f"[red]Error processing {escape(file_path.name)}: {escape(reason)}[/red]"
    )


if __name__ == "__main__":
    main()  # pylint: disable=no-value-for-parameter
