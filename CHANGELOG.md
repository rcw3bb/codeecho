# Changelog

## 2.0.0 - 2026-12-30

### Added

- `--write-baseline FILE`: records the number of clone groups per file and clone type in a JSON
  baseline.
- `--baseline FILE`: reports only the findings above a baseline. The console and both reports state
  that a baseline was applied, how many clone groups it hid, and any detection setting that differs.
- JSON reports have a `baseline` object; HTML reports show a baseline banner or
  "Baseline: not applied".

### Changed

- **Breaking:** the exit status is now `1` when there are findings (or findings above the baseline)
  and `2` on invalid input or failure. It was `0` whenever a scan completed.
- **Breaking:** input that was tolerated before is now rejected, including unknown `--types` entries,
  blank values, a `--threshold` of `nan`, and `--target-list` or `--basis` entries that do not exist.
- Unsupported file types are set aside before `--exclude` and ignore rules are checked.
- Per-file processing errors are now logged, and files that cannot be parsed are shown.

### Fixed

- A function or class is no longer reported as a Type-1 or Type-2 clone of the file or class that
  contains it, so some codebases report fewer groups than before.
- A failure to set up configuration or logging exits `2` instead of `1`.
- Closing the output pipe early exits `2`.

## 1.3.0 - 2026-10-31

### Added

- `--code-blocks-only` flag: only code blocks (functions and classes) are extracted and compared for
  duplicates; whole-file fragments are skipped.

## 1.2.3 - 2026-10-01

### Changed

- `--min-tokens` (default `10`, unchanged) now measures a fragment's **line count** instead of its
  raw token count: a fragment must span at least this many lines to be considered. Annotations,
  braces, and semicolons could previously inflate a trivial one-line getter/override's token count
  enough to slip past `--min-tokens` and surface as a noisy Type-1 clone group; line count is a
  more reliable measure of fragment size.

## 1.2.2 - 2026-09-23

### Changed

- Updated the `braincraft` dependency from 1.2.0 to 1.3.1.

## 1.2.1 - 2026-09-19

### Changed

- Packaging metadata updated for publishing to PyPI: added `keywords`, `classifiers`,
  and `[project.urls]` (Homepage, Repository, Documentation, Bug Tracker, Changelog).
- License declared via the SPDX `license = "MIT"` string with `license-files = ["LICENSE"]`
  instead of the deprecated `{file = "LICENSE"}` table, and the redundant MIT classifier
  was dropped.
- The `codeecho` console entry point moved from `[tool.poetry.scripts]` to `[project.scripts]`.

## 1.2.0 - 2026-09-18

### Added

- `config.ini` (seeded into `CODEECHO_CONFIG_DIR`) with an `[override]` section that lets you rename
  the `.ignore` file via the `ignore-file` key. Falls back to the bundled `.ignore` when the
  configured file is missing.
- `--target-list` flag: treat `PATH` as a single file listing scan targets, one per line (blank
  lines and `#`-prefixed comments are skipped), instead of passing `PATH` arguments directly.
- `--basis` flag: file listing basis target paths, one per line — same format as
  `--target-list`. Absolute file/directory entries are merged into the scan automatically
  and matched exactly; relative entries (e.g. a bare filename) are matched by filename/suffix
  against any file discovered in the scan. The report is filtered to only clone groups
  touching at least one basis file, and groups duplicated purely among basis files are
  flagged (`basis_internal` in JSON, a "Basis-to-Basis" badge in HTML, `is_basis` per member).

## 1.1.0 - 2026-08-15

### Added

- Gosu (`.gs`, `.gsx`) is now parsed with a dedicated [tree-sitter-gosu](https://github.com/rcw3bb/tree-sitter-gosu)
  grammar instead of the Java fallback, enabling accurate fragment extraction using Gosu-native node types
  (`compilation_unit`, `function_declaration`, `constructor_declaration`, `class_declaration`).

## 1.0.1 - 2026-07-10

### Fixed

- Type-3 clone detection no longer flags fragments as clones when one is nested inside the other
  within the same file (e.g. a `function` inside its enclosing `class`).
- Type-3 clone groups now drop outer/container fragments (e.g. a whole-`file` fragment) when a
  more specific nested fragment from the same file is already a member of that group, preventing
  false positives caused by union-find transitivity.

## 1.0.0 - 2026-07-10

### Added

- Initial release of codeecho.
