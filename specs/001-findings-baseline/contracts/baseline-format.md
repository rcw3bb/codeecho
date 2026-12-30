# Contract: Baseline File (format version 1)

UTF-8 JSON, keys sorted, two-space indent.

```json
{
  "counts": {
    "../src/a.py": { "1": 2, "3": 1 },
    "../src/b.py": { "1": 2 }
  },
  "format_version": 1,
  "settings": {
    "code_blocks_only": false,
    "min_tokens": 10,
    "threshold": 0.8,
    "types": [1, 2, 3]
  },
  "tool": "codeecho"
}
```

- `counts` keys are file paths relative to the folder holding this file, with `/` separators; a full
  path is used only when no relative path exists. It is `{}` when there are no findings.
- Each inner object maps a clone type (`"1"`, `"2"`, `"3"`) to the number of clone groups of that type
  with a member in the file.

## Accepted by `--baseline`

A file is rejected when any of these is true:

- not UTF-8 or not JSON, or a key appears twice in one object;
- the top level is not an object with exactly `tool`, `format_version`, `settings`, `counts`;
- `tool` is not `codeecho`, or `format_version` is not `1`;
- `settings` does not have exactly the four fields with the types and ranges in
  [data-model.md](../data-model.md);
- a file key is empty, a clone type key is not `"1"`, `"2"`, or `"3"`, or a count is not a
  non-negative integer (booleans are not integers).
