# Instruction for Autonomous Coding Agent

**Subsystem:** Testing Utilities & Core Output (`click.testing`, `click.utils`)  
**Task ID:** `task_5_amplified`  
**Slug:** `testing_result_json`  

---

## Overview

Implement `Result.json()`, `Result.ndjson()`, and `CliRunner.invoke_json()` within Click's testing and utility modules (`src/click/testing.py` and `src/click/utils.py`). These helpers enable robust, structured testing of Click CLI applications by providing built-in decoding of standard JSON and newline-delimited JSON (NDJSON) from command standard output (`self.stdout`), supporting custom charsets, strict stdout/stderr isolation, exit-code validation, and clear error diagnostics.

---

## Public Names to Export / Implement

- `click.testing.Result.json`
- `click.testing.Result.ndjson`
- `click.testing.CliRunner.invoke_json`
- Top-level or helper references where appropriate (`json`, `ndjson`, `invoke_json`).

---

## Detailed Requirements & Behavior

### 1. `click.testing.Result.json`
* **Signature:** `Result.json(self, *, strict: bool = True, **kwargs: t.Any) -> t.Any`
* **Behavior:** Decodes JSON strictly from `self.stdout` utilizing the runner's charset/encoding settings.
* **Empty / Whitespace Check:** If `self.stdout` is empty or consists solely of whitespace characters (i.e., `not self.stdout.strip()`), it must raise a `ValueError` with the exact message:  
  `"Cannot decode JSON from empty stdout."`
* **Valid Non-empty Values:** Supports all standard top-level JSON types (`object`, `array`, `string`, `number`, `boolean`, `null`). For example, decoding `"null"` returns `None`, decoding `"false"` returns `False`, and decoding `"0"` returns `0`.
* **Malformed JSON:** If `self.stdout` is non-empty but contains invalid JSON, propagate `json.JSONDecodeError` unmodified.
* **Exit Code Independence:** Decodes `self.stdout` even when `self.exit_code != 0`, supporting CLI commands that emit structured error payloads upon failure.
* **Keyword Arguments:** Forwards any additional `**kwargs` directly to the underlying JSON loader.
* **Stderr Isolation:** Strictly isolates `self.stdout` from `self.stderr` so that logs or messages written to `click.echo(..., err=True)` do not interfere with decoding.

### 2. `click.testing.Result.ndjson`
* **Signature:** `Result.ndjson(self, **kwargs: t.Any) -> t.Generator[t.Any, None, None]` (or list / stream-buffered equivalent)
* **Behavior:** Parses `self.stdout` line-by-line as newline-delimited JSON streams, leveraging `click.utils` stream-buffering patterns.
* **Multi-Line Handling:** Processes multiple valid JSON lines sequentially, correctly yielding/returning parsed objects for each non-empty line.
* **Isolation & Charset:** Inherits stderr isolation and respects `self.runner.charset` for decoding non-ASCII UTF-8 characters. Forwards `**kwargs` to the JSON parser per line.

### 3. `click.testing.CliRunner.invoke_json`
* **Signature:** `CliRunner.invoke_json(self, cli: t.Union[BaseCommand, t.Callable[..., t.Any]], args: t.Optional[t.Union[str, t.Iterable[str]]] = None, *, expected_exit_code: int = 0, **invoke_kwargs: t.Any) -> Result`
* **Behavior:** 
  1. Invokes the given CLI command with the provided arguments and invocation keyword arguments (`invoke_kwargs`).
  2. Asserts that `self.exit_code == expected_exit_code`. If there is a mismatch, raise an `AssertionError` (or `RuntimeError`) containing diagnostic details such as the actual exit code, stdout, and stderr.
  3. Preserves stderr isolation.
  4. Returns the resulting `Result` instance, allowing for chained assertions on exit codes and parsed payloads.

---

## Edge Cases & Error Messages

1. **Empty / Whitespace Output:**  
   `stdout=""` or `stdout="  \n\t "` must raise:  
   `ValueError("Cannot decode JSON from empty stdout.")`
2. **Literal Null:**  
   `stdout="null"` returns `None` (must *not* be confused with empty stdout).
3. **Primitives:**  
   `stdout="false"` returns `False`; `stdout="0"` returns `0`.
4. **Stderr Presence:**  
   `stderr="warning: something\n"` alongside `stdout="{\"ok\": true}\n"` correctly decodes and returns `{"ok": True}` without raising errors.
5. **Non-Zero Exit Code with Payload:**  
   `exit_code=1` with `stdout="{\"error\": \"bad\"}"` returns `{"error": "bad"}`.
6. **Exit Code Mismatch in `invoke_json`:**  
   Raises an assertion error containing the exit code and output/error details when the actual exit code does not match `expected_exit_code`.
7. **NDJSON Stream:**  
   Multiple valid JSON lines in `stdout` are parsed and returned/yielded sequentially.
