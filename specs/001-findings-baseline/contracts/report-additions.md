# Contract: Report Additions

Existing fields keep their names and meaning. With a baseline, `clone_groups` and the group counts
cover only the reported findings.

## JSON

A top-level `baseline` object is always present.

Without `--baseline`:

```json
"baseline": { "applied": false }
```

With `--baseline`:

```json
"baseline": {
  "applied": true,
  "file": "C:\\repo\\codeecho-baseline.json",
  "hidden_groups": 3,
  "setting_differences": [
    { "setting": "threshold", "baseline": 0.8, "current": 0.6 }
  ]
}
```

`setting_differences` is `[]` when the settings match.

## HTML

- With `--baseline`: a banner above the statistics states "Baseline applied", the file, and the number
  of hidden clone groups. A second, warning-colored block lists each differing setting with both
  values. Both appear even when nothing is left to report.
- Without `--baseline`: no banner; the footer reads "Baseline: not applied".

All values are escaped by the template.
