from decimal import Decimal
import json
import sys

import pytest


def test_r1_result_json_method_exists_and_is_callable():  # R1
    import click
    from click.testing import CliRunner, Result

    assert hasattr(Result, "json")
    assert callable(getattr(Result, "json"))

    @click.command()
    def cmd():
        click.echo('{"ok": true}')

    result = CliRunner().invoke(cmd)
    assert callable(result.json)
    assert result.json() == {"ok": True}


def test_r2_parses_strictly_from_stdout_ignoring_stderr_noise():  # R2
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo("warning: starting up", err=True)
        click.echo('{"status": "ready", "count": 3}')
        click.echo("warning: shutting down", err=True)

    result = CliRunner().invoke(cmd)
    assert "warning: starting up" in result.stderr
    assert result.json() == {"status": "ready", "count": 3}


def test_r2_stderr_json_is_not_used_when_stdout_is_empty():  # R2, R5
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo('{"from": "stderr"}', err=True)

    result = CliRunner().invoke(cmd)
    assert '{"from": "stderr"}' in result.stderr
    with pytest.raises(ValueError) as exc_info:
        result.json()
    assert str(exc_info.value) == "Cannot decode JSON from empty stdout."


@pytest.mark.parametrize(
    ("json_text", "expected"),
    [
        ('{"key": "value", "nested": {"n": 1}}', {"key": "value", "nested": {"n": 1}}),
        ("[1, 2, 3]", [1, 2, 3]),
        ('"hello world"', "hello world"),
        ('""', ""),
        ("42", 42),
        ("0", 0),
        ("-17", -17),
        ("3.25", 3.25),
        ("true", True),
        ("false", False),
        ("null", None),
        ("{}", {}),
        ("[]", []),
    ],
)
def test_r3_top_level_json_types_and_falsy_values(json_text, expected):  # R3
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo(json_text)

    result = CliRunner().invoke(cmd)
    decoded = result.json()
    assert decoded == expected
    if isinstance(expected, bool) or expected is None:
        assert decoded is expected
    elif isinstance(expected, (int, float)):
        assert type(decoded) is type(expected)


def test_r4_forwards_parse_float_and_parse_int_kwargs():  # R4
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo('{"price": 19.99, "qty": 5}')

    result = CliRunner().invoke(cmd)
    data = result.json(parse_float=Decimal, parse_int=str)
    assert data == {"price": Decimal("19.99"), "qty": "5"}
    assert isinstance(data["price"], Decimal)
    assert isinstance(data["qty"], str)


def test_r4_forwards_object_hook_kwarg():  # R4
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo('{"a": 1, "b": {"c": 2}}')

    def upper_keys(obj):
        return {k.upper(): v for k, v in obj.items()}

    result = CliRunner().invoke(cmd)
    assert result.json(object_hook=upper_keys) == {"A": 1, "B": {"C": 2}}


def test_r5_empty_stdout_raises_value_error():  # R5
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        pass

    result = CliRunner().invoke(cmd)
    assert result.stdout == ""
    with pytest.raises(ValueError) as exc_info:
        result.json()
    assert not isinstance(exc_info.value, json.JSONDecodeError)
    assert str(exc_info.value) == "Cannot decode JSON from empty stdout."


@pytest.mark.parametrize("whitespace", [" ", "  \n\t ", "\n", "\r\n\t"])
def test_r5_whitespace_only_stdout_raises_value_error(whitespace):  # R5
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo(whitespace, nl=False)

    result = CliRunner().invoke(cmd)
    with pytest.raises(ValueError) as exc_info:
        result.json()
    assert not isinstance(exc_info.value, json.JSONDecodeError)
    assert str(exc_info.value) == "Cannot decode JSON from empty stdout."


@pytest.mark.parametrize(
    "invalid_payload",
    [
        "{bad json",
        "[1, 2,",
        "not-json",
        '{"a": 1} trailing',
    ],
)
def test_r6_malformed_json_propagates_json_decode_error(invalid_payload):  # R6
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo(invalid_payload)

    result = CliRunner().invoke(cmd)
    with pytest.raises(json.JSONDecodeError) as exc_info:
        result.json()
    assert exc_info.value.doc == result.stdout
    assert isinstance(exc_info.value.pos, int)


def test_r7_nonzero_exit_via_sys_exit_still_parses_stdout_json():  # R7
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo('{"error": "bad_request", "code": 400}')
        sys.exit(1)

    result = CliRunner().invoke(cmd)
    assert result.exit_code == 1
    assert result.json() == {"error": "bad_request", "code": 400}


def test_r7_nonzero_exit_via_ctx_exit_with_stderr_still_parses_stdout_json():  # R2, R7
    import click
    from click.testing import CliRunner

    @click.command()
    @click.pass_context
    def cmd(ctx):
        click.echo("fatal failure", err=True)
        click.echo('{"ok": false, "reason": "denied"}')
        ctx.exit(2)

    result = CliRunner().invoke(cmd)
    assert result.exit_code == 2
    assert "fatal failure" in result.stderr
    assert result.json() == {"ok": False, "reason": "denied"}


def test_r8_decodes_utf8_non_ascii_characters():  # R8
    import click
    from click.testing import CliRunner

    payload = {"greeting": "こんにちは", "cafe": "café", "symbol": "€"}

    @click.command()
    def cmd():
        click.echo(json.dumps(payload, ensure_ascii=False))

    result = CliRunner().invoke(cmd)
    assert result.json() == payload


def test_r8_decodes_custom_runner_charset_latin1():  # R8
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        raw = '{"city": "Zürich", "currency": "£"}'.encode("latin-1")
        sys.stdout.buffer.write(raw)

    runner = CliRunner(charset="latin-1")
    result = runner.invoke(cmd)
    assert result.json() == {"city": "Zürich", "currency": "£"}


def test_r1_r3_repeated_calls_return_independent_decoded_objects():  # R1, R3
    import click
    from click.testing import CliRunner

    @click.command()
    def cmd():
        click.echo('{"items": [1, 2]}')

    result = CliRunner().invoke(cmd)
    first = result.json()
    first["items"].append(3)
    second = result.json()
    assert second == {"items": [1, 2]}
