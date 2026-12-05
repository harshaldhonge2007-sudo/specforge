# Add a `Duration` parameter type to Click

Click can convert option and argument values to `int`, `float`, `UUID`, `DateTime`
and more, but has no built-in way to accept human-friendly time spans such as
`1h30m`. Add one.

## Public API

- New class `click.types.DurationParamType` (a `click.ParamType` subclass) whose
  `name` is `"duration"`.
- New module-level instance `click.types.DURATION`, also exported as `click.DURATION`.
- `repr(click.DURATION)` is `"DURATION"`.
- Its help metavar is `DURATION`, so `@click.option("--wait", type=click.DURATION)`
  renders as `--wait DURATION`.
- `click.DURATION.to_info_dict()` has `"param_type": "Duration"` and `"name": "duration"`.

## Behaviour

1. A value is a sequence of one or more *parts*, each an unsigned integer immediately
   followed by a lower-case unit: `w` weeks, `d` days, `h` hours, `m` minutes,
   `s` seconds. The result is a `datetime.timedelta`.
   - `"1h30m"` → `timedelta(hours=1, minutes=30)`
   - `"1w2d"` → `timedelta(days=9)`
   - `"0s"` → `timedelta(0)`
2. Parts may be separated by whitespace (`"2d 4h"`), the whole string may have
   leading/trailing whitespace, and parts may appear in any order.
3. If the value is already a `timedelta`, return it unchanged.
4. Each unit may appear at most once. `"1h2h"` is invalid.
5. Anything else is invalid and must fail through `ParamType.fail`, i.e. raise
   `click.BadParameter`, with exactly the message `'<value>' is not a valid duration.`
   (`<value>` is the repr of the original value). Invalid inputs include: a bare number
   (`"90"`), an empty or blank string, unknown units (`"5x"`), upper-case units (`"1H"`),
   decimals (`"1.5h"`), negative values (`"-1h"`) and arbitrary text.
   On the command line this yields the usual usage error with exit code 2.

Do not modify existing tests. Existing behaviour must be unchanged.
