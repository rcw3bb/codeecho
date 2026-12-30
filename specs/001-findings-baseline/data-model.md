# Data Model: Findings Baseline

All are dataclasses in `codeecho/models.py`. The database schema does not change.

## ReportGroup

One clone group selected for reporting.

| Field | Meaning |
|-------|---------|
| `group` | Existing `CloneGroup` |
| `members` | Its `Fragment` list |
| `basis_internal` | True or False with `--basis`; `None` without it |

A group counts once toward each distinct file among its members, under its clone type.

## ScanSettings

| Field | Rule |
|-------|------|
| `types` | Sorted, non-empty subset of 1, 2, 3 |
| `threshold` | 0.0 to 1.0 |
| `min_tokens` | Integer, at least 1 |
| `code_blocks_only` | Boolean |

## Baseline

| Field | Rule |
|-------|------|
| `format_version` | 1 |
| `settings` | `ScanSettings` |
| `counts` | file key → clone type → non-negative integer |

File keys are defined in [research.md](./research.md) (section 3). The on-disk form is in
[contracts/baseline-format.md](./contracts/baseline-format.md).

## BaselineOutcome

Stored on `ScanResult.baseline`; `None` when `--baseline` is not used.

| Field | Meaning |
|-------|---------|
| `path` | Resolved baseline file |
| `hidden_count` | Groups removed by the comparison, after any `--basis` filtering |
| `setting_differences` | List of (setting name, baseline value, current value) |

## Comparison rule

1. Count the reportable groups per (file, clone type).
2. A pair is over when its count is greater than the baseline value (0 when absent).
3. Report every group that has a member in a file that is over for that group's type.
4. `hidden_count` = reportable groups minus reported groups.

The run exits 1 exactly when the reported list is not empty.

## ScanResult counts

- Without a baseline: unchanged (`type*_groups` are all detected groups; `basis_type*_groups` are the
  basis-touching ones).
- With a baseline: both sets describe the reported groups only (FR-009).
