# Research: Findings Baseline

No item in the Technical Context was left as NEEDS CLARIFICATION.

## 1. Nested self-clones

- **Observed**: a file holding one function yields 1 Type-1 group: the `function` fragment (lines
  1-14) and the `file` fragment (lines 1-15) of the same file. Reproduced on 2026-12-30.
- **Decision**: apply the existing nested-member removal, used by Type-3, to Type-1 and Type-2 groups;
  drop groups left with fewer than two members (requester chose to fix). Fragments of a dropped group
  stay available to later passes. Containers removed from a group that survives stay consumed;
  otherwise two identical one-function files would also appear as a new Type-2 group. In the Type-1
  and Type-2 passes, equal line ranges count as nested only when the fragment types differ, so
  identical functions on one line are still reported.
- **Rationale**: otherwise exit status 1 fails builds with no duplication, and baselines record noise.
- **Alternatives**: leave as is (rejected by the requester); skip file fragments entirely (would lose
  whole-file duplicate detection).

## 2. Where baseline filtering happens

- **Decision**: after detection, outside the database. `findings.py` builds the reportable groups once
  (applying `--basis`), `baseline.py` narrows them, and reporters receive the result.
- **Rationale**: one rule for reports, summary, baseline counts, and exit status (FR-010). It also
  removes the basis filtering that both reporters duplicate today.
- **Alternatives**: filter inside each reporter (duplicates logic); delete groups from the database
  (mixes selection with storage).

## 3. File keys in a baseline

- **Decision**: resolve both the scanned file and the baseline file's folder, then store
  `Path.relative_to(folder, walk_up=True)` with `/` separators. On `ValueError` (another drive), store
  the absolute path.
- **Rationale**: portable across machines and operating systems (FR-007). Resolving both sides matters
  here because junctions would otherwise give two spellings of one folder.
- **Alternatives**: relative to the working directory or the scan root; both change with how the
  command is run.

## 4. Repeatable results

- **Decision**: no timestamp in the baseline; keys sorted. Counts do not depend on group identifiers
  or group order.
- **Rationale**: discovery is already sorted and grouping is by hash or connected component, so
  unchanged code gives unchanged counts (SC-001) and clean version-control diffs.

## 5. Exit status

- **Decision**: 0 none (or nothing above baseline), 1 findings, 2 invalid input or failure. Usage
  errors already exit 2 in Click. A top-level handler maps unexpected errors and `KeyboardInterrupt`
  to 2; Click would otherwise exit 1 for an interrupt.
- **Alternatives**: separate codes per failure kind (not requested).
- **Load time**: configuration and logging are set up at package import, outside `main`, so
  `codeecho/__init__.py` maps those failures to 2 itself.
- **Closed output**: on Linux and macOS, Rich answers a broken pipe with `SystemExit(1)`, and Click
  does the same for `EPIPE`; on Windows the failed final flush gives 120. The boundary therefore also
  catches `SystemExit`, covers the banner, and discards an unwritable stream before exiting. Click
  handles `--help`, `--version` and usage errors outside the callback, so `streams.PipeSafeCommand`
  applies the same rule there.
- **Note**: `click.exceptions.Exit` is a `RuntimeError`, so the exit-1 signal must be raised outside
  the broad handler.

## 6. Validation approach

- **Decision**: option callbacks and plain validator functions in `validation.py`; cross-option checks
  (mutual exclusion, output collisions) run first thing in `main`. Nothing is created until all pass.
- **Blank paths**: Click turns `""` into the current folder, so blank values are rejected before
  conversion.
- **File names**: reject path separators, control characters, `.` and `..` everywhere; on Windows also
  use `ntpath.isreserved`. Other platforms keep accepting characters that are legal there.
- **Writable folders**: create and delete a temporary file in the folder, or in its nearest existing
  parent. `os.access` is unreliable for folders on Windows.
- **List files**: read as `utf-8-sig`, so a byte-order mark does not turn the first entry into a
  missing path now that entries must exist.

## 7. Type filtering

- **Decision**: in `scanner.py`, check the extension before `--exclude` and ignore rules, for both
  directory walks and directly named files. Folders are unaffected.
- **Rationale**: the checks are independent, so the selected set is unchanged (FR-026).

## 8. Baseline writing

- **Decision**: write to a temporary file in the same folder, then `os.replace`.
- **Rationale**: an interrupted run cannot leave a half-written baseline.
