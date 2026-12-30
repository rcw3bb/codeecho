---

description: "Task list for findings baseline, exit status, input validation, and file filtering"
---

# Tasks: Findings Baseline, Exit Status, Input Validation, and File Filtering

**Input**: Design documents from `specs/001-findings-baseline/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. The constitution requires tests for new or changed behavior and for every rejected
input. Write each story's tests first and see them fail.

**Organization**: Tasks are grouped by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: User story in spec.md

Every new or touched module gets its logger from `setup_logger("codeecho.<module>")`, uses relative
imports, and gives new docstrings `:since: 2.0.0` (module and public class docstrings also
`:author: Ron Webb`).

---

## Phase 1: Setup

- [X] T001 Set version 2.0.0: run `poetry version major` for `pyproject.toml`, then update `__version__` in `codeecho/__init__.py` and the version badge in `README.md`

---

## Phase 2: Foundational (blocks US1, US2, US3)

**Purpose**: One list of reportable groups, used everywhere. No behavior changes in this phase.

- [X] T002 Add the `ReportGroup` dataclass to `codeecho/models.py` with the fields in data-model.md (`ReportGroup.group`, `ReportGroup.members`, `ReportGroup.basis_internal`)
- [X] T003 Write tests in `tests/test_findings.py` for `select_findings`: without `--basis` every group is returned; with it only basis-touching groups, with the internal flag set correctly
- [X] T004 Create `codeecho/findings.py` with `select_findings(groups_with_members, basis_files)`, reusing `filter_groups_for_basis` from `codeecho/basis.py`
- [X] T005 [P] Change `codeecho/reporter/json_reporter.py` to `write(result, findings, output_path, basis_files=None)`, removing its own database read and basis filtering; update `tests/reporter/test_json_reporter.py`; switch to `setup_logger`
- [X] T006 [P] Change `codeecho/reporter/html_reporter.py` to the same signature; update `tests/reporter/test_html_reporter.py`; switch to `setup_logger`
- [X] T007 In `codeecho/__main__.py`, build the findings once after detection, derive the basis counts from them, and pass them to both reporters through `_write_reports`
- [X] T008 In `codeecho/__main__.py`, remove the module-level `_console` and `_config`: construct them in `main` and pass them to helpers; switch to `setup_logger`; update the `_build_ignore` tests and report-writer fakes in `tests/test_main.py`

**Checkpoint**: All tests pass and report content is unchanged.

---

## Phase 3: User Story 1 - Fail a run when duplication is found (Priority: P1) 🎯 MVP

**Goal**: Exit 0, 1, or 2 as defined in contracts/cli.md, with no false self-clones.

**Independent Test**: Scan a folder with a duplicate (exit 1) and one with a single-function file
(no findings, exit 0).

### Tests

- [X] T009 [P] [US1] Add tests to `tests/test_detector.py` for FR-027: a function and its containing file fragment form no Type-1 or Type-2 group; two identical one-function files give exactly one group with the two functions and no extra group of another type; two identical functions on the same line are still grouped
- [X] T010 [P] [US1] Add tests to `tests/test_main.py`: exit 1 with findings and both reports written; exit 0 without findings; exit 0 when `--basis` touches no group; exit 2 on an unexpected error and on `KeyboardInterrupt`; an unreadable or unparseable file is shown, logged at WARNING, and does not change the status

### Implementation

- [X] T011 [US1] In `codeecho/detector.py`, apply `_remove_nested_members` to Type-1 and Type-2 hash groups and drop groups with fewer than two members. Mark every member of a surviving hash group as assigned, including removed containers; mark none for a dropped group (research.md section 1). In these two passes, treat equal line ranges as nested only when the fragment types differ; leave `_is_nested` itself unchanged. Switch to `setup_logger`
- [X] T012 [US1] In `codeecho/__main__.py`, exit 1 after reports and summary when the findings list is not empty (FR-001, FR-004)
- [X] T013 [US1] In `codeecho/__main__.py`, add the top-level error boundary: let Click exceptions pass, log any other error or `KeyboardInterrupt` and exit 2; raise the exit-1 signal outside the handler (research.md section 5). In `codeecho/__init__.py`, if configuration or logging setup raises any `Exception`, write the reason to stderr and exit 2 (plan.md "Load-time failures"); test it in `tests/test_main.py` by running codeecho in a subprocess, once from a folder where `codeecho.log` cannot be opened and once with a mistyped value in `logging.ini`
- [X] T014 [US1] In `_process_files` in `codeecho/__main__.py`, log each per-file failure at WARNING with the path, and also show files that `parser.parse` returns no tree for (FR-024)

**Checkpoint**: US1 works on its own.

---

## Phase 4: User Story 2 - Record current duplication as a baseline (Priority: P2)

**Goal**: `--write-baseline FILE` writes the file defined in contracts/baseline-format.md.

**Independent Test**: Run quickstart.md scenario 3 and inspect the file.

The rule that rejects both options together (US2 scenario 4) is delivered by T025, when `--baseline`
exists.

### Tests

- [X] T015 [P] [US2] Add tests to `tests/test_findings.py` for per-file, per-type counting: a group counts once per distinct file, even with several members in it
- [X] T016 [P] [US2] Write tests in `tests/test_baseline.py` for building and saving: keys relative to the baseline folder with `/`, full path when no relative path exists, sorted and identical output for identical input, replacement of an existing file, no partial file when writing fails
- [X] T017 [P] [US2] Add tests to `tests/test_main.py`: exit 1 with findings and reports written; exit 0 with empty counts; an empty baseline when no supported files exist; counts narrowed by `--types` and `--basis`

### Implementation

- [X] T018 [US2] Add `ScanSettings` and `Baseline` to `codeecho/models.py` per data-model.md (`ScanSettings.types`, `ScanSettings.threshold`, `ScanSettings.min_tokens`, `ScanSettings.code_blocks_only`, `Baseline.format_version`, `Baseline.settings`, `Baseline.counts`)
- [X] T019 [US2] Add `count_by_file_and_type` to `codeecho/findings.py`
- [X] T020 [US2] Create `codeecho/baseline.py` with file-key, build, and atomic save functions (research.md sections 3, 4, 8)
- [X] T021 [US2] Add `--write-baseline` to `codeecho/__main__.py`, save after the reports (also on the no-supported-files path), and print `Baseline written: <path>`

**Checkpoint**: A baseline can be recorded.

---

## Phase 5: User Story 3 - Report and fail only on findings above the baseline (Priority: P3)

**Goal**: `--baseline FILE` reports and fails only on findings above the recorded counts, and says so.

**Independent Test**: quickstart.md scenarios 4, 5, 6, and 10. Needs US2.

### Tests

- [X] T022 [P] [US3] Add tests to `tests/test_baseline.py`: one rejection per rule in contracts/baseline-format.md, and the comparison rule in data-model.md (unchanged, raised, lowered, unknown file, stale entry, hidden count, each setting difference)
- [X] T023 [P] [US3] Add tests to `tests/reporter/test_json_reporter.py` and `tests/reporter/test_html_reporter.py` for contracts/report-additions.md: applied, not applied, setting differences, and nothing left to report
- [X] T024 [P] [US3] Add tests to `tests/test_main.py`: unchanged code exits 0, also from a copied folder; new duplication exits 1 with all groups of that file and type; reduced duplication exits 0 and leaves the file unchanged; setting differences warn and continue; both baseline options together exit 2; an invalid baseline exits 2 and writes nothing; a `--baseline` path that is a report output file exits 2 and leaves it unchanged; with `--basis` and `--types`, comparison and hidden count use the narrowed findings

### Implementation

- [X] T025 [US3] Add `--baseline` to `codeecho/__main__.py`. Reject it together with `--write-baseline` (FR-012), and reject a `--baseline` path that is a report output file (FR-021) with a new check in `codeecho/validation.py`. Move output folder creation after all validation, so a rejected run creates nothing
- [X] T026 [US3] Add `BaselineOutcome` to `codeecho/models.py` and a `baseline` field on `ScanResult`, per data-model.md (`BaselineOutcome.path`, `BaselineOutcome.hidden_count`, `BaselineOutcome.setting_differences`)
- [X] T027 [US3] Add the strict loader to `codeecho/baseline.py`, enforcing contracts/baseline-format.md, including duplicate keys; rejections name `--baseline` and the value
- [X] T028 [US3] Add the comparison to `codeecho/baseline.py`, following the comparison rule in data-model.md
- [X] T029 [US3] In `codeecho/__main__.py`, load the baseline before anything is created or scanned, narrow the findings after detection, set the counts per data-model.md "ScanResult counts", log each setting difference at WARNING, and print the console lines in contracts/cli.md (also on the no-supported-files path)
- [X] T030 [P] [US3] Add the `baseline` object to `codeecho/reporter/json_reporter.py`
- [X] T031 [P] [US3] Add the banner, setting-difference block, and "Baseline: not applied" footer to `codeecho/reporter/html_reporter.py`

**Checkpoint**: The requested baseline workflow is complete.

---

## Phase 6: User Story 4 - Reject invalid command-line input (Priority: P4)

**Goal**: Every rule in the contracts/cli.md validation table exits 2, names the option and value, and
writes nothing.

**Independent Test**: One run per invalid value. The `--write-baseline` rules need US2, and
`codeecho/validation.py` starts in US3 (T025).

### Tests

- [X] T032 [P] [US4] Write tests in `tests/test_validation.py` with a rejected case for every rule in the contracts/cli.md table not already covered, plus accepted cases for `--types all`, a byte-order mark in list files, and a not-yet-existing output folder
- [X] T033 [P] [US4] Add tests to `tests/test_main.py`: rejected runs leave no output folder, database, report, or baseline; `--types 1,9` is rejected

### Implementation

- [X] T034 [US4] Add to `codeecho/validation.py` validators for `--types` (moving `_parse_types` out of `__main__.py`), `--output`, and `--exclude` (research.md section 6)
- [X] T035 [US4] Add to `codeecho/validation.py` the path validators: blank values, writable folders for `--output-dir` and `--db-dir`, report destinations, and the `--write-baseline` destination (FR-021: not a folder, report output, supported source file, `--target-list` file, or `--basis` file)
- [X] T036 [US4] Add to `codeecho/validation.py` list-file reading for `--target-list` and `--basis`: `utf-8-sig`, at least one entry, and required entries exist
- [X] T037 [US4] Wire the validators into the options in `codeecho/__main__.py`, keeping all of them before anything is created

**Checkpoint**: No invalid input reaches the scan.

---

## Phase 7: User Story 5 - Consider only supported file types (Priority: P5)

**Goal**: The type check happens before `--exclude` and ignore rules.

**Independent Test**: quickstart.md scenario 9. Independent of every other story and of Phase 2.

- [X] T038 [P] [US5] Add tests to `tests/test_scanner.py`: unsupported files are never passed to the ignore matcher or exclude matching; `.PY` is scanned; a folder named like an unsupported file is searched; a directly named unsupported file is skipped; the selected set is unchanged
- [X] T039 [US5] In `codeecho/scanner.py`, check the extension first for both walked and directly named files (FR-025, FR-026); switch to `setup_logger`

**Checkpoint**: Same results, no work on unsupported files.

---

## Phase 8: Polish

- [X] T040 [P] Update `README.md`: new options, exit status, baseline file and its limits, stricter input, self-clone change, and the architecture diagram
- [X] T041 [P] Add the 2.0.0 entry to `CHANGELOG.md` with Added, Changed (exit status and stricter input, both marked as breaking), and Fixed (self-clones, load-time exit status) sections
- [X] T042 [P] Add `findings.py`, `baseline.py`, `validation.py`, and their tests to the Tree in `AGENTS.md`, keeping it under 100 lines
- [X] T043 Run `poetry run black codeecho`, `poetry run pylint codeecho` (10.00/10), and `poetry run pytest --cov=codeecho tests`
- [X] T044 Run every scenario in `specs/001-findings-baseline/quickstart.md`, then its cleanup

---

## Dependencies & Execution Order

```mermaid
flowchart LR
    S[Setup T001] --> F[Foundational T002-T008]
    F --> US1[US1 T009-T014]
    US1 --> US2[US2 T015-T021]
    US2 --> US3[US3 T022-T031]
    US3 --> US4[US4 T032-T037]
    S --> US5[US5 T038-T039]
    US3 --> P[Polish T040-T044]
    US4 --> P
    US5 --> P
```

- US1, US2, and US3 run in that order: each builds on the previous one's changes to `__main__.py`.
- US4 follows US3: both change `__main__.py`, and US4 extends the `validation.py` started in T025.
- US5 touches only the scanner and can run at any time after T001.

## Parallel Examples

| Story | Can run together |
|-------|------------------|
| Foundational | T005, T006 (after T004) |
| US1 | T009, T010 |
| US2 | T015, T016, T017 |
| US3 | T022, T023, T024; then T030, T031 (after T026) |
| US4 | T032, T033 |
| US5 | The whole story, alongside any other |

## Implementation Strategy

1. **MVP**: Setup, Foundational, US1. Exit statuses work and can be validated alone.
2. **First release worth gating a pipeline on**: add US2 and US3. With US1 alone, any existing
   duplication fails the build.
3. **Then**: US4 and US5, followed by Polish.

## Phase 9: Convergence

- [X] T045 CRITICAL: Define the set of clone types once (for example in `codeecho/models.py`) and use it in `codeecho/validation.py`, `codeecho/baseline.py`, and `codeecho/findings.py` per Constitution I (contradicts)
- [X] T046 CRITICAL: Add `:since: 2.0.0` to the docstrings added without it: `_compare` in `tests/test_baseline.py`, `_self_and_copy` in `tests/test_detector.py`, `_config_returning`, `_write_source`, `_invoke`, `_write_baseline_counts`, `_baselined_tree`, and `_assert_rejected_without_writing` in `tests/test_main.py`, `test_scan_never_examines_unsupported_files` in `tests/test_scanner.py`, and `_rejects` in `tests/test_validation.py` per Constitution "Technology and Quality Constraints" (partial)
- [X] T047 CRITICAL: Add rejected-case tests for `--basis` naming a folder (`tests/test_main.py`) and for a reserved `--write-baseline` file name such as `con.json` on Windows (`tests/test_validation.py`), and list the reserved-name rule in `specs/001-findings-baseline/contracts/cli.md` per Constitution V (partial)
- [X] T048 Make a run whose output pipe is closed early exit 2 instead of 120, with a subprocess test in `tests/test_main.py`, per contracts/cli.md "Exit status" (partial)

## Phase 10: Convergence

- [X] T049 CRITICAL: Define the baseline format version once (for example in `codeecho/models.py`) and use it for both the `Baseline` default and the loader in `codeecho/baseline.py` per Constitution I (contradicts)
- [X] T050 CRITICAL: Log at WARNING in `_release_output` in `codeecho/__main__.py` when an output stream is discarded, with a test in `tests/test_main.py`, per Constitution VI (partial)
- [X] T051 Make `main` and `_release_output` in `codeecho/__main__.py` skip a missing (`None`) stdout or stderr, so a run without standard streams keeps its real exit status (today a clean scan exits 1), with a test in `tests/test_main.py`, per FR-001 and US1/AC2 (contradicts)

## Phase 11: Convergence

- [X] T052 Make Click's own exit paths in `codeecho/__main__.py` follow the contract when output pipes are closed: `--help` and `--version` must not exit 1 (they do on Linux), and input rejected by Click with stdout and stderr closed must exit 2 (today 120). The status under the 120 is an uncaught exception's 1, so releasing the streams at exit is not enough on its own. Add subprocess tests in `tests/test_main.py`, per contracts/cli.md "Exit status" (partial)

## Phase 12: Convergence

- [X] T053 Reject, before anything is scanned or created, a `--write-baseline` path that is or contains the `--output-dir` folder (default `reports`) or the `--db-dir` folder, even when that folder does not exist yet, naming the option and value, with tests in `tests/test_validation.py` and `tests/test_main.py`, per FR-021 and US4/AC1 (partial)




