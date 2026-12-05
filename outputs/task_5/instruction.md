# Add `Result.json()` Helper to `click.testing.Result`

## Overview

CLI tools built with Click frequently emit machine-readable JSON payloads to standard output (for example, via `--format json` flags or structured error payloads) alongside diagnostic messages or logs written to standard error (`click.echo(..., err=True)`). Add a `Result.json()` convenience method to `click.testing.Result` so test suites can directly parse JSON output emitted by `CliRunner.invoke()` without boilerplate parsing calls or accidental corruption from mixed stderr output.

## Specification

### 1. Method Signature & Location

Add the `json` method to `click.testing.Result`:

    def json(self, **kwargs: t.Any) -> t.Any:

Ensure `Result` remains properly exported in `click.testing` with full static type annotations compatible with the `pallets/click` 8.5.0 codebase.

### 2. Stream Isolation (`self.stdout` Only)

- `Result.json(**kwargs)` must read and decode exclusively from standard output (never combined output or standard error).
- Diagnostic output or logs written to standard error (e.g., `click.echo("warning", err=True)`) must never interfere with or corrupt JSON decoding from standard output.
- Because the standard output stream decodes output bytes using the configured runner charset, `Result.json()` must honour the configured charset (including non-ASCII UTF-8 characters and custom runner charsets) via the standard output source.

### 3. Supported JSON Values & Keyword Forwarding

- Support all standard top-level JSON types and return the decoded Python value:
  - Objects (`dict`)
  - Arrays (`list`)
  - Strings (`str`)
  - Integers (`int`)
  - Floating-point numbers (`float`)
  - Booleans (`bool`: `True` / `False`)
  - Null (`None` for `"null"`)
- Forward all keyword arguments `**kwargs` (such as `parse_float`, `parse_int`, `object_hook`, `object_pairs_hook`, `cls`, etc.) directly to the underlying deserialization mechanism processing standard output.

### 4. Exit Code Independence

- `Result.json()` must decode standard output regardless of the exit code status (for example, when the exit code is non-zero and a command emits a structured JSON error body to standard output before exiting with a non-zero status).

### 5. Error Handling

- **Empty or whitespace-only stdout:** When standard output is empty (`""`) or contains only whitespace, `Result.json()` must raise `ValueError` with the exact message:

      ValueError("Cannot decode JSON from empty stdout.")

- **Malformed non-empty stdout:** When standard output contains non-whitespace characters that are not valid JSON, the underlying deserialization mechanism must raise `json.JSONDecodeError` (a `ValueError` subclass) unchanged without wrapping or altering the exception.

## Acceptance Criteria

1. `click.testing.Result.json(self, **kwargs: t.Any) -> t.Any` is defined with complete type annotations and docstring.
2. Valid top-level JSON values (`dict`, `list`, `str`, `int`, `float`, `bool`, `None` for `"null"`) written to `stdout` are returned accurately.
3. Writing text to `stderr` (e.g., `click.echo(..., err=True)`) alongside valid JSON on `stdout` does not affect `result.json()`.
4. Arbitrary `**kwargs` are passed straight through to the underlying JSON parsing function alongside standard output.
5. Empty (`""`) or whitespace-only (`"   \n\t  "`) standard output raises `ValueError("Cannot decode JSON from empty stdout.")` verbatim.
6. Non-empty invalid JSON on standard output raises `json.JSONDecodeError` unmodified.
7. `result.json()` succeeds when the exit code is non-zero as long as standard output contains valid JSON, and properly decodes text according to the runner charset.
