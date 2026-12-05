# Add `max_attempts` Support to `click.prompt`

## Overview

`click.prompt` (defined as `click.termui.prompt` in `src/click/termui.py` and re-exported as `click.prompt`) currently retries indefinitely when user input is empty (without a default), fails type/value conversion, or fails confirmation matching. In automated, non-interactive, or security-sensitive CLI workflows, callers need a bounded retry limit so prompts fail predictably rather than looping until `EOF`.

Add an optional `max_attempts: int | None = None` parameter to `click.prompt` to bound the total number of prompt attempts before raising `click.UsageError`.

## Requirements

### 1. Public Signature & Typing Overloads

- Update `prompt` in `src/click/termui.py` (exposed publicly as both `click.termui.prompt` and `click.prompt`) and all of its `@t.overload` signatures to accept keyword/optional parameter `max_attempts: int | None = None`.
- Default `max_attempts` to `None`, preserving existing unbounded retry behavior when omitted or explicitly passed as `None`.
- Document `max_attempts` in the `prompt` docstring.

### 2. Argument Validation

- Validate `max_attempts` immediately upon entering `prompt()`, before displaying any prompt or reading any input.
- If `max_attempts is not None` and any of the following hold:
  - `isinstance(max_attempts, bool)` (since `bool` is a subclass of `int` in Python),
  - `not isinstance(max_attempts, int)`, or
  - `max_attempts < 1`,

  immediately raise:

      ValueError("'max_attempts' must be a positive integer or None.")

### 3. Attempt-Counting Rules (`max_attempts = N`, where `N >= 1`)

When `max_attempts` is a positive integer `N`, `prompt()` allows up to `N` total attempts. Track failed attempts across the main prompt loop according to these exact rules:

1. **Failed value conversion**: When `value_proc` raises `UsageError`, echo `Error: <message>` as Click currently does (preserving `hide_input` value masking and passing `err=err`) and count this as **1 failed attempt**.
2. **Confirmation mismatch**: When `confirmation_prompt` is truthy and the confirmed value does not match the initial value (`value != value2`), echo `Error: The two entered values do not match.` (passing `err=err`) and count this as **1 failed attempt**.
   - Pressing Enter (empty input `""`) at the confirmation prompt itself must continue to re-prompt for confirmation without incrementing the failed-attempt count (unless both the original value and confirmation value are empty, matching existing Click behavior). Only a completed confirmation mismatch counts as a failed attempt.
3. **Empty input at the main prompt without a default**: When `default is None` and `max_attempts is not None`, entering an empty string `""` at the main prompt counts as **1 failed attempt** instead of looping indefinitely. (When `max_attempts is None`, preserve existing unbounded re-prompting on empty input.)

### 4. Exhaustion & Error Handling

- As soon as the failed-attempt count reaches `max_attempts` (i.e., after the `N`-th failed attempt), immediately raise:

      click.UsageError(f"Maximum number of attempts ({max_attempts}) exceeded.")

  Do **not** display the prompt an `(N + 1)`-th time.
- For failed value conversions and confirmation mismatches on the final (`N`-th) attempt, echo the per-attempt `Error: ...` message **before** raising `UsageError(f"Maximum number of attempts ({max_attempts}) exceeded.")`.
- Because `click.UsageError` is raised on exhaustion, invoking a Click command via `CliRunner` when `max_attempts` is exceeded will naturally follow standard Click `UsageError` handling: exiting with code `2` and outputting `Error: Maximum number of attempts (<N>) exceeded.`.

### 5. Success, Unbounded Retries, and Aborts

- If valid input (and a matching confirmation when `confirmation_prompt` is enabled) is provided on any attempt `k <= max_attempts` (including on the final attempt `k == max_attempts`), return the converted value normally.
- When `max_attempts=None`, retain unbounded retries for empty inputs, conversion errors, and confirmation mismatches.
- If `EOFError` or `KeyboardInterrupt` occurs before `max_attempts` is exhausted (either at the main prompt or confirmation prompt), continue to raise `click.Abort` as before.
