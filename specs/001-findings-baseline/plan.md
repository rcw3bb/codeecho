# Implementation Plan: Findings Baseline, Exit Status, Input Validation, and File Filtering

**Branch**: `001-findings-baseline` (work is on `next-version`) | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Add `--write-baseline` and `--baseline` to record finding counts per file and clone type and to report
only findings above them; exit 0, 1, or 2 so pipelines can gate on duplication; reject all invalid CLI
input before scanning; filter files by type first; and stop reporting a fragment as a clone of the
fragment that contains it.

Approach: detection stays as it is apart from the nested-fragment fix. A new selection step produces
one list of reportable clone groups (after `--basis`, then after the baseline). Reports, console
summary, baseline writing, and exit status all use that list. Decisions are in
[research.md](./research.md).

## Technical Context

**Language/Version**: Python >=3.14

**Primary Dependencies**: click, rich, jinja2, braincraft, tree-sitter grammars, logenrich. No new
dependencies.

**Storage**: Existing SQLite scratch database (schema unchanged); new JSON baseline file.

**Testing**: pytest with pytest-cov (128 tests pass before this change)

**Target Platform**: Windows, Linux, macOS command line

**Project Type**: CLI tool

**Performance Goals**: No target. Baseline handling is linear in the number of findings.

**Constraints**: Existing options and report content keep their meaning; pylint 10.00/10; black;
120-character lines.

**Scale/Scope**: One new option pair, three new modules, changes to the entry point, scanner, detector,
and both reporters.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Before research | After design | How the design meets it |
|-----------|-----------------|--------------|-------------------------|
| I. DRY | Pass | Pass | Finding selection moves to one module; both reporters stop filtering on their own. |
| II. SOLID | Pass | Pass | Validation, selection, and baseline each get a module; reporters only render. |
| III. Composition | Pass | Pass | Plain functions and dataclasses; no inheritance. |
| IV. Dependency injection | Pass | Pass | `main` builds the console and config and passes them down; module globals removed. |
| V. Defensive programming | Pass | Justified deviation | Two top-level broad handlers (load time and run time); see Complexity Tracking. |
| VI. Logging | Pass | Pass | New and touched modules use `setup_logger`; per-file failures are logged. |

README.md and CHANGELOG.md were read before design, as the workflow gates require.

## Project Structure

### Documentation (this feature)

```text
specs/001-findings-baseline/
├── intent.md
├── spec.md
├── plan.md              # This file
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   ├── baseline-format.md
│   └── report-additions.md
├── checklists/requirements.md
└── tasks.md             # Created by /speckit-tasks, not by this step
```

### Source Code (repository root)

```text
codeecho/
├── __init__.py          # changed: version; configuration or logging setup failures exit 2
├── __main__.py          # changed: options, composition root, exit status, error boundary
├── validation.py        # new: CLI value and cross-option validation
├── streams.py           # new: exit status when output cannot be written
├── findings.py          # new: reportable groups (basis filter), per-file counts
├── baseline.py          # new: build, load, save, compare
├── models.py            # changed: new dataclasses
├── scanner.py           # changed: type filter first
├── detector.py          # changed: nested-pair removal for Type-1 and Type-2
└── reporter/
    ├── json_reporter.py # changed: render given groups and baseline information
    └── html_reporter.py # changed: same, plus banner

tests/
├── test_validation.py   # new
├── test_streams.py      # new
├── test_findings.py     # new
├── test_baseline.py     # new
├── test_main.py         # changed
├── test_scanner.py      # changed
├── test_detector.py     # changed
└── reporter/            # changed
```

**Structure Decision**: Keep the existing flat package and mirrored `tests/` layout.

## Implementation Notes

- **Order of work**: selection module and reporter signature → nested-pair fix and exit status →
  baseline write → baseline compare and report indication → validation. The scanner filter is
  independent. [tasks.md](./tasks.md) holds the detailed dependencies.
- **Version**: 2.0.0 (requester's decision): the exit status change is incompatible under SemVer. Bump
  with `poetry version major` before writing `:since:` fields; sync `codeecho/__init__.py` and
  README.md; add the CHANGELOG entry.
- **Docs**: README.md (options, exit status, baseline), CHANGELOG.md (including the exit status and
  detection changes), and the AGENTS.md Tree for new files.
- **Behavior changes to announce**: findings now exit 1; some previously reported Type-1 and Type-2
  groups disappear; some previously tolerated input is now rejected.
- **Load-time failures**: setting up configuration and logging happens at package import, before the
  error boundary in `main`, and exits 1 today (confirmed with an unopenable `codeecho.log` in the
  current folder). `codeecho/__init__.py` catches `Exception` around that setup, writes the reason to
  stderr, and exits 2. It uses `sys.stderr` because logging is not available at that point.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Principle V: a broad exception handler that does not isolate a batch item, around the whole run | FR-003: an unexpected failure must not exit 1, which means "findings". Python and Click both use 1 by default. | Catching only known types (`OSError`, `sqlite3.Error`) lets any other defect exit 1 and look like findings. The handler logs the full traceback and exits 2. |
| Principle V: a second broad handler, around configuration and logging setup in `codeecho/__init__.py` | FR-003: this runs at import, before the handler above exists. | `logging.ini` is user-editable and its values are evaluated, so it can raise almost any type; a mistyped `sys.stderr` raises `AttributeError`. |
| Principle III: `PipeSafeCommand` in `codeecho/streams.py` inherits from `click.Command` | Click answers `--help`, `--version` and usage errors outside the command callback, and subclassing with `cls=` is its extension point. | A handler inside the callback never sees those paths, which exit 1 or 120 on a closed pipe. |
