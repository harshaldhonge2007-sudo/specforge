# Implement Option Dependencies (`requires` and `conflicts_with`)

## Overview

Add declarative parameter dependency and mutual-exclusion validation to `pallets/click` (8.5.0) via two new optional keyword arguments on `click.Option` and `@click.option`: `requires` and `conflicts_with`.

## Requirements

### 1. Public API and Normalization (`click.Option` and `@click.option`)

- Update `click.Option.__init__` to accept two optional keyword arguments (defaulting to `None`):
  - `requires: str | cabc.Sequence[str] | None = None`
  - `conflicts_with: str | cabc.Sequence[str] | None = None`
- Ensure `@click.option` (`click.option`) accepts/forwards `requires` and `conflicts_with` to `click.Option` (including type annotations if `@click.option` defines explicit parameter signatures).
- Store normalized `tuple[str, ...]` attributes `self.requires` and `self.conflicts_with` on every `click.Option` instance according to these exact normalization rules:
  - `None` -> `()` (empty tuple)
  - `str` (e.g., `s = "token"`) -> `(s,)` (single-element tuple `("token",)`, **not** iterated character-by-character)
  - Any other `cabc.Sequence[str]` -> `tuple(...)` preserving element order

### 2. Self-Reference Validation in `Option.__init__`

- During `click.Option.__init__`, after `self.name`, `self.requires`, and `self.conflicts_with` have been initialized, check whether `self.name` appears in `self.requires` or `self.conflicts_with`.
- If `self.name` references itself in either collection, immediately raise `ValueError` with the exact message:

    ValueError(f"Option {self.name!r} cannot reference itself in requires or conflicts_with.")

  (For example: `Option 'foo' cannot reference itself in requires or conflicts_with.`)

### 3. Active Parameter Definition (`ParameterSource`)

- Target names in `requires` and `conflicts_with` refer to the destination parameter's `param.name` (e.g., `"api_key"` for `--api-key`), which may be another `click.Option` or another `click.Parameter` (such as `click.Argument`) registered on the command.
- A parameter `P` is considered **active** in `ctx` if and only if `P.name is not None` and `ctx.get_parameter_source(P.name)` is one of:
  - `ParameterSource.COMMANDLINE`
  - `ParameterSource.ENVIRONMENT`
  - `ParameterSource.PROMPT`
- Parameters whose source is `ParameterSource.DEFAULT`, `ParameterSource.DEFAULT_MAP`, or `None` are **NOT** active:
  - Values coming solely from `default=...` (`ParameterSource.DEFAULT`) or `ctx.default_map` (`ParameterSource.DEFAULT_MAP`) must **not** trigger `P`'s own `requires` or `conflicts_with` checks.
  - Values coming solely from `ParameterSource.DEFAULT` or `ParameterSource.DEFAULT_MAP` must **not** satisfy another option's `requires` check and must **not** trigger another option's `conflicts_with` check.
  - Values supplied via CLI flags/arguments (`ParameterSource.COMMANDLINE`), environment variables (`ParameterSource.ENVIRONMENT`), or interactive prompts (`ParameterSource.PROMPT`) **do** count as active.

### 4. Validation and Evaluation Order in `Command.parse_args`

Perform dependency and conflict validation in `Command.parse_args(ctx, args)` **after** the loop that runs `param.handle_parse_result(ctx, opts, args)` for all parameters:

1. **Skip during resilient parsing and eager exits**:
   - Do **not** run unknown-target, `conflicts_with`, or `requires` checks when `ctx.resilient_parsing` is `True` (so shell completion and resilient parsing are never blocked).
   - Because eager options such as `--help` invoke their callback and exit inside `handle_parse_result`, placing these checks after the `handle_parse_result` loop ensures `--help` exits eagerly without being blocked by `requires` or `conflicts_with`.

2. **Unknown target parameter check**:
   - Inspect `self.get_params(ctx)` to collect the command's known parameters by `param.name`.
   - If any `click.Option` `param` in `self.get_params(ctx)` references a `target` name (in `param.conflicts_with` or `param.requires`) that does not match any `p.name` in `self.get_params(ctx)`, raise `TypeError` with the exact message:

       TypeError(f"Unknown parameter {target!r} referenced by option {param.name!r}.")

     (For example: `Unknown parameter 'missing' referenced by option 'foo'.`)

3. **Conflict and requirement checks on active options**:
   - Iterate through `self.get_params(ctx)`. For each `click.Option` `P` that is **active** in `ctx`:
     1. **Check `P.conflicts_with` first** (in tuple order): for each `target` in `P.conflicts_with`, find the corresponding `target_param` in `self.get_params(ctx)`. If `target_param` is **active** in `ctx`, raise `click.UsageError` (passing `ctx=ctx`) with the exact message:

          click.UsageError(f"Option '{opt}' cannot be used together with '{other}'.", ctx=ctx)

     2. **Check `P.requires` second** (in tuple order): for each `target` in `P.requires`, find the corresponding `target_param` in `self.get_params(ctx)`. If `target_param` is **not active** in `ctx`, raise `click.UsageError` (passing `ctx=ctx`) with the exact message:

          click.UsageError(f"Option '{opt}' requires '{req}' to also be provided.", ctx=ctx)

   - **Option/parameter display formatting in error messages**:
     - `opt` is `P.opts[0]` (the first option string on `P`, e.g., `'--foo'`).
     - `other` / `req` is `target_param.opts[0]` if `isinstance(target_param, Option) and target_param.opts`, otherwise `target` (the parameter name, such as when `target_param` is a `click.Argument` or an `Option` with empty `opts`).

### 5. Metadata Serialization (`Option.to_info_dict()`)

- Update `Option.to_info_dict()` to conditionally include `"requires": list(self.requires)` when `self.requires` is non-empty and `"conflicts_with": list(self.conflicts_with)` when `self.conflicts_with` is non-empty (omit both keys when empty so default `to_info_dict()` output is unchanged).

## Testing Constraints

- **Do not modify existing tests.** Keep all existing test files unchanged; add new unit tests in a dedicated new test file if adding test coverage.
