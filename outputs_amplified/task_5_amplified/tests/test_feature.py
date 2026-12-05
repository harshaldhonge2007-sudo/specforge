import pytest
import click  # Rk


def test_result_json_valid():  # R1, R5, R10
    import click.testing

    runner = click.testing.CliRunner()
    result = runner.invoke(click.Command("test", callback=lambda: click.echo('{"a": 1}')))
    assert isinstance(result, click.testing.Result)
    assert result.json() == {"a": 1}


def test_result_ndjson():  # R2, R9
    import click.testing

    runner = click.testing.CliRunner()
    result = runner.invoke(
        click.Command("test", callback=lambda: click.echo('{"a": 1}\n{"b": 2}\n"non-ascii-üf8"'))
    )
    items = list(result.ndjson())
    assert items == [{"a": 1}, {"b": 2}, "non-ascii-üf8"]


def test_cli_runner_invoke_json():  # R3, R10
    import click.testing

    @click.command()
    def cli():
        click.echo('{"success": true}')

    runner = click.testing.CliRunner()
    res = runner.invoke_json(cli, expected_exit_code=0)
    assert res.json() == {"success": True}


def test_result_json_and_ndjson_stderr_isolation():  # R4
    import click.testing

    @click.command()
    def cli():
        click.echo("error message", err=True)
        click.echo('{"clean": true}')

    runner = click.testing.CliRunner()
    result = runner.invoke(cli)
    assert result.json() == {"clean": True}
    assert list(result.ndjson()) == [{"clean": True}]


def test_result_json_top_level_types_and_kwargs():  # R5
    import click.testing

    runner = click.testing.CliRunner()
    
    res_null = runner.invoke(click.Command("c", callback=lambda: click.echo("null")))
    assert res_null.json() is None

    res_false = runner.invoke(click.Command("c", callback=lambda: click.echo("false")))
    assert res_false.json() is False

    res_num = runner.invoke(click.Command("c", callback=lambda: click.echo("0")))
    assert res_num.json() == 0

    res_str = runner.invoke(click.Command("c", callback=lambda: click.echo('"hello"')))
    assert res_str.json() == "hello"


def test_result_json_empty_raises_value_error():  # R1, R6
    import click.testing

    runner = click.testing.CliRunner()
    for empty_val in ["", "  \n\t "]:
        res = runner.invoke(click.Command("c", callback=lambda: click.echo(empty_val, nl=False)))
        with pytest.raises(ValueError, match="Cannot decode JSON from empty stdout."):
            res.json()


def test_result_json_malformed_raises_decode_error():  # R7
    import click.testing
    import json

    runner = click.testing.CliRunner()
    res = runner.invoke(click.Command("c", callback=lambda: click.echo("{malformed")))
    with pytest.raises(json.JSONDecodeError):
        res.json()


def test_result_json_nonzero_exit_code():  # R8
    import click.testing

    @click.command()
    def cli():
        click.echo('{"error": "bad"}')
        raise click.exceptions.Exit(1)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert result.json() == {"error": "bad"}


def test_result_json_charset_decoding():  # R9
    import click.testing

    runner = click.testing.CliRunner(charset="utf-8")
    result = runner.invoke(click.Command("c", callback=lambda: click.echo('{"msg": "café"}')))
    assert result.json() == {"msg": "café"}


def test_invoke_json_mismatch_raises_error():  # R3
    import click.testing

    @click.command()
    def cli():
        click.echo("fail")

    runner = click.testing.CliRunner()
    with pytest.raises((AssertionError, RuntimeError)):
        runner.invoke_json(cli, expected_exit_code=1)


def test_result_json_strict_mutant_killer():  # R1
    import click.testing

    runner = click.testing.CliRunner()
    result = runner.invoke(click.Command("c", callback=lambda: click.echo('{"key": 1}')))
    # parse_float/parse_int can be passed via kwargs to ensure kwargs reach json.loads
    assert result.json(parse_float=float) == {"key": 1}


def test_result_json_loads_kwargs_killer():  # R5
    import click.testing

    runner = click.testing.CliRunner()
    result = runner.invoke(click.Command("c", callback=lambda: click.echo('{"val": 1.1}')))
    # If kwargs are dropped, parse_float won't be respected
    parsed = result.json(parse_float=str)
    assert parsed["val"] == "1.1"


def test_result_ndjson_line_strip_and_kwargs_killer():  # R2, R5
    import click.testing

    runner = click.testing.CliRunner()
    result = runner.invoke(click.Command("c", callback=lambda: click.echo("   \n{\"a\": 1.2}\n   ")))
    items = list(result.ndjson(parse_float=str))
    assert items == [{"a": "1.2"}]


def test_cli_runner_default_expected_exit_code_zero():  # R3, R10
    import click.testing

    @click.command()
    def cli():
        click.echo('{"ok": true}')

    runner = click.testing.CliRunner()
    # Calling invoke_json without expected_exit_code must default to 0 and pass successfully
    res = runner.invoke_json(cli)
    assert res.json() == {"ok": True}
