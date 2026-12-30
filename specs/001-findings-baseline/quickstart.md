# Quickstart: Validate the Feature

Run from the repository root in PowerShell. Expected behavior is defined in
[contracts/cli.md](./contracts/cli.md) and [contracts/report-additions.md](./contracts/report-additions.md).

## Setup

```powershell
poetry install
$demo = Join-Path $env:TEMP 'codeecho-demo'
New-Item -ItemType Directory -Force "$demo\src" | Out-Null
$body = (0..11 | ForEach-Object { "    x$_ = $_" }) -join "`n"
"def foo():`n$body`n    return x0" | Set-Content "$demo\src\a.py"
function ce { poetry run python -m codeecho "$demo\src" --output-dir "$demo\reports" --db-dir "$demo\db" @args; "exit=$LASTEXITCODE" }
```

## Scenarios

| # | Do | Expect |
|---|----|--------|
| 1 | `ce` | No findings, `exit=0` (no self-clone) |
| 2 | `Copy-Item "$demo\src\a.py" "$demo\src\b.py"; ce` | Findings, `exit=1` |
| 3 | `ce --write-baseline "$demo\baseline.json"` | Baseline written with `../`-free keys `src/a.py`, `src/b.py`; `exit=1` |
| 4 | `ce --baseline "$demo\baseline.json"` | Nothing reported, hidden count shown, `exit=0` |
| 5 | Add a second duplicated function to `a.py` and `b.py`, then repeat 4 | All Type-1 groups of those files reported, `exit=1` |
| 6 | `ce --baseline "$demo\baseline.json" --threshold 0.6` | Setting difference shown in console and reports |
| 7 | `ce --baseline x.json --write-baseline y.json` | Rejected, `exit=2`, nothing written |
| 8 | `ce --types '1,9'` (quoted, or PowerShell splits it) | Rejected, `exit=2` |
| 9 | Add `"$demo\src\notes.txt"`, then `ce` | Same file count and findings as before |
| 10 | Repeat 3, copy `$demo` elsewhere, and repeat 4 there | Nothing reported, `exit=0` (portable paths) |

For scenario 5, define the second function with a different body (for example `def bar():` with
`y{n} = {n} * 2` lines) so it forms its own clone group.

## Quality gates

```powershell
poetry run black codeecho
poetry run pylint codeecho
poetry run pytest --cov=codeecho tests
```

## Cleanup

```powershell
Remove-Item -Recurse -Force $demo
```
