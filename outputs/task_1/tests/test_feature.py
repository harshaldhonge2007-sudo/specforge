"""Feature tests for the Duration parameter type. Each test is tagged with the
contract requirement it verifies (see contract.json)."""
from datetime import timedelta

import pytest


def _types():
    import click
    from click import types

    return click, types


def test_r1_instance_and_exports():  # R1
    click, types = _types()
    assert isinstance(types.DURATION, types.DurationParamType)
    assert isinstance(types.DURATION, click.ParamType)
    assert types.DURATION.name == "duration"
    assert click.DURATION is types.DURATION


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1h30m", timedelta(hours=1, minutes=30)),
        ("1w2d", timedelta(days=9)),
        ("0s", timedelta(0)),
        ("45s", timedelta(seconds=45)),
        ("3d4h5m6s", timedelta(days=3, hours=4, minutes=5, seconds=6)),
    ],
)
def test_r2_units(text, expected):  # R2
    click, _ = _types()
    assert click.DURATION.convert(text, None, None) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2d 4h", timedelta(days=2, hours=4)),
        ("  1h  ", timedelta(hours=1)),
        ("30m 1h", timedelta(hours=1, minutes=30)),
        ("1s1m", timedelta(minutes=1, seconds=1)),
    ],
)
def test_r3_whitespace_and_order(text, expected):  # R3
    click, _ = _types()
    assert click.DURATION.convert(text, None, None) == expected


def test_r4_timedelta_passthrough():  # R4
    click, _ = _types()
    value = timedelta(minutes=5)
    assert click.DURATION.convert(value, None, None) is value


@pytest.mark.parametrize(
    "text", ["90", "", "   ", "5x", "1H", "1.5h", "-1h", "abc", "h", "1h abc"]
)
def test_r5_invalid_inputs(text):  # R5
    import click

    with pytest.raises(click.BadParameter) as info:
        click.DURATION.convert(text, None, None)
    assert info.value.message == f"{text!r} is not a valid duration."


@pytest.mark.parametrize("text", ["1h2h", "1m30s5m", "1d1d"])
def test_r6_repeated_unit(text):  # R6
    import click

    with pytest.raises(click.BadParameter) as info:
        click.DURATION.convert(text, None, None)
    assert info.value.message == f"{text!r} is not a valid duration."


def test_r7_option_end_to_end():  # R7
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--wait", type=click.DURATION)
    def cli(wait):
        click.echo(repr(wait))

    runner = CliRunner()
    ok = runner.invoke(cli, ["--wait", "1h30m"])
    assert ok.exit_code == 0
    assert ok.output.strip() == repr(timedelta(hours=1, minutes=30))

    bad = runner.invoke(cli, ["--wait", "soon"])
    assert bad.exit_code == 2
    assert "'soon' is not a valid duration." in bad.output

    assert "--wait DURATION" in runner.invoke(cli, ["--help"]).output


def test_r8_info_dict_and_repr():  # R8
    click, _ = _types()
    info = click.DURATION.to_info_dict()
    assert info["param_type"] == "Duration"
    assert info["name"] == "duration"
    assert repr(click.DURATION) == "DURATION"
