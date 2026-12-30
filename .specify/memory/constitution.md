<!--
Sync Impact Report (temporary; remove before committing)

- Version change: unfilled template → 1.0.0 (initial adoption) → 1.1.0
- Modified principles: VI. Logging now requires `logenrich` (maintainer request)
- Added principles:
  I. Don't Repeat Yourself (DRY)
  II. SOLID
  III. Composition Over Inheritance
  IV. Dependency Injection
  V. Defensive Programming
  VI. Logging
- Added sections: Technology and Quality Constraints; Development Workflow and Quality Gates;
  Governance
- Removed sections: none
- Follow-up TODOs: none deferred. Known gaps in existing code, to fix when that code is touched:
  - codeecho/__main__.py creates `_console` and `_config` at module level (Principle IV)
  - codeecho/__main__.py `_process_files` prints a caught exception without logging it (VI)
  - Modules under codeecho/ get loggers with `logging.getLogger` instead of `setup_logger` (VI)
  - codeecho/__main__.py `_parse_types` silently drops invalid tokens, e.g. "1,9" (V)
-->

# codeecho Constitution

## Core Principles

### I. Don't Repeat Yourself (DRY)

- Each business rule, constant, and data format MUST be defined in exactly one place.
- Logic needed by two or more callers MUST be extracted into a shared function or module.
- Business logic MUST NOT be copied between modules, including between reporters.

**Rationale**: codeecho exists to find duplicated code, so its own code MUST NOT contain it.

### II. SOLID

- Each module and class MUST have a single responsibility.
- New behavior MUST be added by extending through a defined seam where one exists, rather than by
  adding unrelated branches to existing code.
- A substitute implementation MUST honor the contract of the type it replaces.
- Interfaces MUST expose only what their callers use.
- Core logic MUST depend on abstractions, not on concrete implementations.

**Rationale**: Small, decoupled units can be changed and tested without breaking their neighbors.

### III. Composition Over Inheritance

- Behavior MUST be built by combining small, focused units.
- Inheritance MUST NOT be used to reuse code.
- Inheritance is permitted only where a library or the language requires it (for example,
  exceptions), or to implement an abstract contract or `Protocol`. Any other use MUST be justified
  in the implementation plan.

**Rationale**: Composition keeps dependencies visible and avoids fragile class hierarchies.

### IV. Dependency Injection

- Collaborators such as configuration, the session database, the console, and the file-system
  locations MUST be passed in through parameters or constructors.
- Concrete collaborators MUST be constructed at the composition root (the CLI entry point and
  package bootstrap), not inside core logic.
- Core logic MUST NOT reach for mutable global state. Module loggers and immutable constants are
  exempt.
- A dependency injection framework MUST NOT be added without a justification in the
  implementation plan.

**Rationale**: Injected collaborators can be replaced in tests without patching internals.

### V. Defensive Programming

- All external input (CLI parameters, files, configuration, environment variables) MUST be
  validated where it enters the program.
- Invalid input MUST be rejected with a message naming the offending value and a non-zero exit
  code. It MUST NOT be silently ignored or altered.
- Exception handlers MUST catch the narrowest type that applies. A broad handler is permitted only
  to isolate one item of a batch (for example, one file in a scan) and MUST log the failure.
- A bare `except:` MUST NOT be used.
- Each validation rule MUST have a test for the rejected case.

**Rationale**: A scanner reads unpredictable files and is run unattended; a wrong result that looks
successful is worse than a clear failure.

### VI. Logging

- Logging MUST use `logenrich`. Each module MUST obtain its logger with
  `setup_logger("codeecho.<module>")`, not `logging.getLogger`.
- Logging MUST be configured once, at package bootstrap, from `codeecho/logging.ini`. Other
  modules MUST NOT pass `conf_dir` or `log_ini`, add handlers, or introduce another logging
  library.
- Failures that are skipped or recovered from MUST be logged at `WARNING` or higher, with enough
  context (file path, value) to diagnose them.
- Diagnostic detail MUST use `DEBUG`.
- User-facing output (progress, summaries) goes to the console and MUST NOT replace a log entry
  for a failure. `print()` MUST NOT be used.
- Logs MUST NOT contain secrets or the source text of scanned files.

**Rationale**: Unattended runs can only be diagnosed from what they recorded.

## Technology and Quality Constraints

- The project targets Python >=3.14 and is managed with Poetry 2.2+. Tools MUST be run through
  `poetry run`.
- Dependencies MUST be added with `poetry add`.
- Code MUST be formatted with black, score 10.00/10 in pylint, and keep lines to 120 characters.
- Imports within the `codeecho` package MUST be relative.
- Docstrings MUST follow the `:since:` and `:author:` conventions in `AGENTS.md`.

## Development Workflow and Quality Gates

- README.md and CHANGELOG.md MUST be read before an architectural change.
- New or changed behavior MUST have tests under `tests/`, mirroring the package structure.
- Before commit, `poetry run black codeecho`, `poetry run pylint codeecho`, and
  `poetry run pytest --cov=codeecho tests` MUST all succeed.
- User-visible changes MUST be recorded in CHANGELOG.md and reflected in README.md.
- A version bump MUST update `pyproject.toml`, `codeecho/__init__.py`, and README.md together.
- Changes to `[build-system]` in `pyproject.toml`, `.pylintrc`, or `.gitattributes` require the
  maintainer's approval.

## Governance

- This constitution takes precedence over other project practices. `AGENTS.md` provides runtime
  development guidance and MUST NOT contradict it.
- **Amendments**: An amendment MUST state its reason, be approved by the maintainer, and update
  the version and amendment date below.
- **Versioning**: MAJOR for removing or redefining a principle, MINOR for adding a principle or
  materially expanding guidance, PATCH for clarifications and wording.
- **Compliance**: Every implementation plan and code review MUST check the change against these
  principles. A deviation MUST be justified in writing in the plan or review.
- **Existing code**: These principles apply to new and changed code. Existing deviations are fixed
  when that code is touched, not through unrelated changes.

**Version**: 1.1.0 | **Ratified**: 2026-12-30 | **Last Amended**: 2026-12-30
