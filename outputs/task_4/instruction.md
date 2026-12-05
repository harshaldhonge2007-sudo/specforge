# Named Help Option Sections (`help_group=`)

Add support for grouping options under named sections in `--help` output on `pallets/click` 8.5.0 via a `help_group` parameter on `click.Option` and a grouped definition-list helper on `click.HelpFormatter`.

## Overview

Currently, `Command.format_options` collects all visible option help records into a single `"Options"` section. Complex CLI commands often have logical categories of options (for example, `"Authentication"`, `"Output"`, or `"Network"`) that are clearer when rendered under distinct headings in `--help`.

Implement first-class option help grouping across `click.core`, `click.decorators`, and `click.formatting` according to the specifications below.

## Specification

### 1. `click.Option` and `@click.option` (`help_group` parameter)

- Update `click.Option.__init__` to accept keyword argument `help_group: str | None = None` and store it on the instance as `self.help_group`.
- Ensure `@click.option` supports passing `help_group=...` through to `Option` (with appropriate type annotations if `@click.option` explicitly annotates forwarded option attributes, or via forwarded `**attrs`).
- Validate `help_group` in `Option.__init__`: if `help_group` is an empty or whitespace-only string (`isinstance(help_group, str) and not help_group.strip()`), raise:

      ValueError("'help_group' must be a non-empty string or None.")

  Non-empty strings must be preserved as given on `self.help_group` and used verbatim as the section heading.
- Update `Option.to_info_dict()` so the returned dictionary includes `"help_group": self.help_group` when `self.help_group is not None` (omit `"help_group"` when `None` so existing `to_info_dict()` snapshots remain unchanged).

### 2. `HelpFormatter.write_grouped_dl` (`click.formatting`)

Add `write_grouped_dl` to `click.HelpFormatter`:

    def write_grouped_dl(
        self,
        sections: cabc.Sequence[tuple[str, cabc.Sequence[tuple[str, str]]]],
        col_max: int = 30,
        col_spacing: int = 2,
    ) -> None:

- `sections` is a sequence of `(heading, rows)` pairs, where `heading` is the section title string and `rows` is a sequence of `(term, definition)` 2-tuples suitable for `HelpFormatter.write_dl`.
- Iterate over `sections` in order. For each `(heading, rows)` pair whose `rows` sequence is non-empty, render the section with:

      with self.section(heading):
          self.write_dl(rows, col_max=col_max, col_spacing=col_spacing)

- Skip any `(heading, rows)` entry whose `rows` sequence is empty without opening a section or writing a heading.

### 3. `Command.format_options` (`click.core`)

Update `Command.format_options(self, ctx: Context, formatter: HelpFormatter) -> None` to group visible non-`Argument` parameter help records and write them via `formatter.write_grouped_dl`:

- Iterate over `self.get_params(ctx)` and obtain each parameter's help record via `param.get_help_record(ctx)`.
- Parameters for which `get_help_record(ctx)` returns `None` (such as `click.Argument` instances and options with `hidden=True`) are excluded.
- Partition visible help records by `getattr(param, "help_group", None)` (using `getattr` so custom `Parameter` subclasses that do not define `help_group` default cleanly to `None`):
  - `None` maps to the default `"Options"` section.
  - A string `help_group` maps to a named section using that exact `help_group` string as its heading.
- **Section ordering**:
  1. `"Options"` is always rendered **first** (if it contains at least one visible help record).
  2. Named `help_group` sections follow in first-seen group registration order across `self.get_params(ctx)`.
  3. Within `"Options"` and within each named `help_group` section, option help records preserve their parameter declaration order.
- **Empty section suppression**:
  - Hidden options (`hidden=True`) are excluded; if a named `help_group` has zero visible options (for example, all options in that group have `hidden=True`), that group's heading must be omitted from `--help`.
  - If `"Options"` has zero visible options (for example, `add_help_option=False` and every visible option specifies a `help_group`, or all ungrouped options have `hidden=True`), the `"Options"` heading must be omitted and only the non-empty named sections rendered.
  - If a command has no visible options at all, nothing is written.

### 4. `click.Group` Compatibility

- Ensure `click.Group` works seamlessly with grouped options: when rendering `--help` for a `Group`, ungrouped visible options appear first under `"Options"` (if any), followed by each non-empty named `help_group` section in first-seen order, followed by subcommands under `"Commands"` (when subcommands are present).
