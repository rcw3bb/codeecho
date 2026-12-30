# codeecho

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/rcw3bb/codeecho/blob/main/LICENSE) [![Version](https://img.shields.io/badge/Version-2.0.0-green.svg)](https://github.com/rcw3bb/codeecho/blob/main/CHANGELOG.md) [![Python](https://img.shields.io/badge/Python-3.14%2B-blue)](https://www.python.org/) [![PyPI](https://img.shields.io/badge/PyPI-codeecho-orange)](https://pypi.org/project/codeecho/)

> A developer tool that scans your codebase to detect and highlight **echoes** of duplicated or near-duplicated code, so you can refactor toward cleaner, more maintainable designs.

## Prerequisites

- Python `>=3.14`

## Installation

```powershell
pip install codeecho
```

## Usage

```powershell
codeecho <path> [options]
```

### Clone detection levels

| Type | Detection strategy | Example |
|------|--------------------|---------|
| **Type-1** | Exact copy-paste — identical token sequences | Two functions with the same code copied verbatim |
| **Type-2** | Structural clone — same structure, renamed identifiers / literals | Same logic with different variable names |
| **Type-3** | Near-duplicate — high Jaccard similarity on token sets | Nearly identical functions with a few extra lines |

### Supported languages

| Language | Extensions | Grammar |
|----------|-----------|--------|
| Python | `.py` | [tree-sitter-python](https://github.com/tree-sitter/tree-sitter-python) |
| JavaScript | `.js`, `.mjs`, `.cjs` | [tree-sitter-javascript](https://github.com/tree-sitter/tree-sitter-javascript) |
| TypeScript | `.ts`, `.tsx` | [tree-sitter-typescript](https://github.com/tree-sitter/tree-sitter-typescript) |
| Java | `.java` | [tree-sitter-java](https://github.com/tree-sitter/tree-sitter-java) |
| Go | `.go` | [tree-sitter-go](https://github.com/tree-sitter/tree-sitter-go) |
| Gosu | `.gs`, `.gsx` | [tree-sitter-gosu](https://github.com/rcw3bb/tree-sitter-gosu) |

### Arguments

| Argument | Description |
|----------|-------------|
| `path` | Root directory to scan. |

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--types <types>` | `all` | Clone types to detect: comma-separated (`1`, `2`, `3`) or `all`. |
| `--threshold <float>` | `0.8` | Jaccard similarity threshold for Type-3 detection (`0.0`–`1.0`). |
| `--output <name>` | `codeecho-output` | Base name (without extension) for output file(s). |
| `--output-dir <dir>` | `<cwd>/reports` | Directory where output file(s) will be written. |
| `--db-dir <dir>` | `~/.codeecho` | Directory for the SQLite scratch database (`codeecho.db`). Session records are removed after the report is written. |
| `--format <fmt>` | `both` | Output format: `json`, `html`, or `both`. |
| `--min-tokens <n>` | `10` | Minimum line count for a code fragment to be included. |
| `--exclude <pattern>` | _(none)_ | Glob pattern(s) to exclude from scanning (repeatable). |
| `--target-list` | `false` | Treat `PATH` as a single existing file listing target paths (files and/or directories), one per line, instead of individual `PATH` arguments. Blank lines and lines starting with `#` are skipped. |
| `--basis <file>` | _(none)_ | File listing basis target paths, one per line — same format as `--target-list`. Absolute file/directory entries are merged into the scan automatically and matched exactly; relative entries (e.g. a bare filename like `Foo.gs`) are matched by filename/suffix against any file discovered in the scan. The report is filtered to only clone groups touching at least one basis file, and groups duplicated purely among basis files are flagged (`basis_internal` in JSON, a "Basis-to-Basis" badge in HTML). |
| `--code-blocks-only` | `false` | Only process code blocks (functions and classes). Whole-file fragments are not extracted, so files are not compared against each other as a whole. |
| `--write-baseline <file>` | _(none)_ | Record the number of clone groups per file and clone type in a JSON baseline, replacing an existing file. Reports are written as usual. Cannot be combined with `--baseline`. |
| `--baseline <file>` | _(none)_ | Report only the findings above the counts in a baseline written by `--write-baseline`. The file is never changed. |
| `--version` | | Print the version and exit. |
| `-h, --help` | | Show help and exit. |

Invalid values are rejected before anything is scanned or written. That includes unknown `--types`
entries, blank values, an `--output` name with folder parts, list-file entries that do not exist, and
a `--write-baseline` path that is a source file, a report file, one of the list files, or the output
or database folder. `--write-baseline` takes a file, such as `codeecho-baseline.json`.

### Exit status

| Status | Meaning |
|--------|---------|
| `0` | No findings, or nothing above the baseline. |
| `1` | Findings, or findings above the baseline. The reports are written first. |
| `2` | Invalid input, or the run failed or was interrupted, including when its output pipe is closed early. |

A file that cannot be processed is shown and logged, and the scan carries on. It does not change the
exit status, so check the output if you need to know that every file was examined.

A fragment is never reported as a duplicate of the fragment that contains it: a file holding a single
function is not a clone of that function.

### Baselines

A baseline lets a pipeline fail on new duplication while accepting what already exists.

```powershell
codeecho src --write-baseline codeecho-baseline.json
codeecho src --baseline codeecho-baseline.json
```

A file's count for a clone type is the number of clone groups of that type with a member in the file.
When a count rises above the baseline, every group of that type in that file is reported, because
counts cannot tell which one is new. The console and both reports state that a baseline was applied,
how many groups it hid, and any detection setting (`--types`, `--threshold`, `--min-tokens`,
`--code-blocks-only`) that differs from the one the baseline was written with.

File paths are stored relative to the folder holding the baseline, so keep the file with the code.
Because only counts are compared:

- A renamed or moved file counts as new.
- Removing one duplicate and adding another of the same type in the same file goes unnoticed.
- Another copy of a block inside a file already in its group does not raise that file's count.
- Differences in scanned paths, `--exclude`, or `--basis` between runs are not detected.

### Examples

Scan the current directory and write both JSON and HTML reports:

```powershell
codeecho .
```

Detect only Type-1 and Type-2 clones in a `src/` tree:

```powershell
codeecho src --types "1,2"
```

Scan with a custom output name and directory:

```powershell
codeecho . --output my-scan --output-dir audit/reports
```

Lower the Type-3 threshold to catch more near-duplicates:

```powershell
codeecho . --threshold 0.6
```

Exclude test and vendor directories:

```powershell
codeecho . --exclude "*/tests/*" --exclude "*/vendor/*"
```

Scan targets listed in a file, one path per line:

```powershell
codeecho targets.txt --target-list
```

Find where code from a reference/basis set of files is duplicated elsewhere in the codebase:

```powershell
codeecho src --basis basis.txt
```

## Configuration

| Environment variable | Description |
|----------------------|-------------|
| `CODEECHO_CONFIG_DIR` | Directory where `logging.ini`, `.ignore`, and `config.ini` are seeded on first run. When unset, the bundled copies inside the package are used directly. |

### `.ignore` file

On first run, a `.ignore` file is seeded into `CODEECHO_CONFIG_DIR` (or the package directory when unset). It follows gitignore syntax and is applied during file scanning to exclude paths in addition to any `--exclude` patterns passed on the command line. Edit this file to permanently suppress paths you never want scanned.

### Overriding the ignore filename

`config.ini` (also seeded into `CODEECHO_CONFIG_DIR` on first run) contains an `[override]` section with an `ignore-file` key, which names the file used in place of `.ignore`, resolved relative to `CODEECHO_CONFIG_DIR`:

```ini
[override]
ignore-file = .ignore
```

Point `ignore-file` at a different filename to use an alternate ignore file (also placed inside `CODEECHO_CONFIG_DIR`). If the configured file is missing, codeecho logs a warning and falls back to the bundled `.ignore`.

## Development

### Prerequisites

- Poetry `2.2+`

### Setup

```powershell
poetry install
```

### Run

```powershell
poetry run codeecho <path> [options]
```

### Architecture

```mermaid
flowchart TD
    CLI["__main__.py\n(Click CLI)"] --> Validation["validation.py\nInput checks"]
    Validation --> ScannerM["scanner.py\nFile discovery"]
    ScannerM --> Parser["parser.py\nTree-sitter parsing"]
    Parser --> Extractor["extractor.py\nFragment extraction\n(functions · classes · files)"]
    Extractor --> Normalizer["normalizer.py\nRegex tokeniser\nType-2 normalisation"]
    Normalizer --> Fingerprint["fingerprint.py\nSHA-256 hashing"]
    Fingerprint --> DB["db.py\nSQLite session store"]
    DB --> Detector["detector.py\nType-1 / 2 hash grouping\nType-3 Jaccard similarity"]
    Detector --> DB
    DB --> Findings["findings.py\nSelect groups to report"]
    Findings --> Baseline["baseline.py\nWrite or compare counts"]
    Baseline --> JSON["reporter/json_reporter.py\nJSON report"]
    Baseline --> HTML["reporter/html_reporter.py\nHTML report"]
    DB -->|delete session| Cleanup["Session cleanup"]
```

### Format and Lint

```powershell
poetry run black codeecho
poetry run pylint codeecho
```

### Run Tests with Coverage

```powershell
poetry run pytest --cov=codeecho tests --cov-report html
```

## [Changelog](https://github.com/rcw3bb/codeecho/blob/main/CHANGELOG.md)

## License

This project is licensed under the [MIT License](https://github.com/rcw3bb/codeecho/blob/main/LICENSE).

## Author

Ron Webb
