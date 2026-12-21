# Changelog

## 2.0.0 - 2026-12-21

### Changed

- **Breaking:** the minimum supported Python version is now 3.15 (previously 3.14).
- Updated the `black` (26.12.0), `braincraft` (1.3.2), `click` (8.5.1), `pylint` (4.2.1), `pytest` (9.2.0) and
  `tree-sitter-gosu` (0.3.0) dependencies. `tree-sitter` stays at 0.26.x because `tree-sitter-gosu` requires `<0.27`.
- CI workflows now run on Python 3.15.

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
