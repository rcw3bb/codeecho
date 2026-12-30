# Contract: Command Line

## New options

| Option | Value | Behavior |
|--------|-------|----------|
| `--write-baseline FILE` | Destination path | Writes the baseline, replacing an existing file. Reports are written as usual. |
| `--baseline FILE` | Existing baseline | Reports only findings above it. Never modifies it. |

The two cannot be combined.

## Exit status

| Status | Meaning |
|--------|---------|
| 0 | No findings, or nothing above the baseline; also `--help` and `--version` |
| 1 | Findings, or findings above the baseline |
| 2 | Invalid input, unexpected failure (including failure to set up configuration or logging, or output that cannot be written, such as a closed pipe), or interruption |

A file that cannot be processed is shown and logged and does not change the status.

## Validation

Every rejection exits 2, names the option and value, and happens before anything is scanned or written.

| Input | Rejected when |
|-------|---------------|
| `PATH` | none given, or does not exist |
| `--types` | not `all` and not a comma list of only `1`, `2`, `3` (empty items rejected) |
| `--threshold` | outside 0.0 to 1.0 |
| `--min-tokens` | below 1 |
| `--format` | not `json`, `html`, `both` |
| `--output` | blank, `.`, `..`, has a path separator or control character, or is reserved on the platform |
| `--exclude` | a pattern is blank |
| `--output-dir`, `--db-dir` | blank, is a file or under a file, or cannot be written |
| `--target-list` | `PATH` is not one existing file; not UTF-8 text; no entries; an entry does not exist |
| `--basis` | missing, a folder, not UTF-8 text, no entries, or a full-path entry does not exist |
| `--baseline` | blank, missing, unreadable, not a valid baseline, or the same file as a report output |
| `--write-baseline` | blank, a folder, cannot be written, has a supported source extension, is reserved on the platform, is or contains the output or database folder (even before it exists), or is the same file as a report output, the `--target-list` file, or the `--basis` file |
| report destination | `<output-dir>/<output>.json` or `.html` is a folder |

## Console

With `--baseline`, before the summary table:

```text
Baseline applied: <path>
Hidden by baseline: <n> clone groups
```

For each differing setting:

```text
Warning: <setting> differs from the baseline (baseline: <value>, this run: <value>)
```

With `--write-baseline`: `Baseline written: <path>`.

When no supported files are found, no reports are written (as today); a baseline is still written, and
`--baseline` runs still print the two baseline lines with 0 hidden.
