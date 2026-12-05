from __future__ import annotations

import inspect

import pytest


def test_r1_signature_and_module_export():  # R1
    import click
    import click.termui

    assert click.prompt is click.termui.prompt
    sig = inspect.signature(click.prompt)
    assert "max_attempts" in sig.parameters
    param = sig.parameters["max_attempts"]
    assert param.default is None


def test_r1_default_none_allows_unbounded_retries():  # R1
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    many_invalid_then_valid = "a\nb\nc\nd\ne\nf\n42\n"

    with runner.isolation(input=many_invalid_then_valid):
        assert click.prompt("Value", type=int) == 42

    with runner.isolation(input=many_invalid_then_valid):
        assert click.prompt("Value", type=int, max_attempts=None) == 42


@pytest.mark.parametrize("bad_value", [0, -1, -10, True, False, 1.5, "3", [], {}])
def test_r2_invalid_max_attempts_raises_value_error_immediately(bad_value, monkeypatch):  # R2
    import click
    import click.termui

    def fail_if_called(prompt: str) -> str:
        raise AssertionError("Input should not be read when max_attempts is invalid")

    monkeypatch.setattr(click.termui, "visible_prompt_func", fail_if_called)
    monkeypatch.setattr(click.termui, "hidden_prompt_func", fail_if_called)

    with pytest.raises(ValueError) as exc_info:
        click.prompt("Enter value", max_attempts=bad_value)

    assert str(exc_info.value) == "'max_attempts' must be a positive integer or None."


def test_r3_single_attempt_failure_raises_usage_error():  # R3
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    with runner.isolation(input="not_an_int\n99\n"):
        with pytest.raises(click.UsageError) as exc_info:
            click.prompt("Number", type=int, max_attempts=1)

    assert exc_info.value.message == "Maximum number of attempts (1) exceeded."


def test_r3_exact_n_attempts_prompts_at_most_n_times(monkeypatch):  # R3
    import click
    import click.termui

    prompts_seen: list[str] = []
    answers = iter(["bad1", "bad2", "bad3", "42"])

    def fake_prompt(text: str) -> str:
        prompts_seen.append(text)
        return next(answers)

    monkeypatch.setattr(click.termui, "visible_prompt_func", fake_prompt)

    with pytest.raises(click.UsageError) as exc_info:
        click.prompt("Age", type=int, max_attempts=3)

    assert exc_info.value.message == "Maximum number of attempts (3) exceeded."
    assert len(prompts_seen) == 3


def test_r4_value_proc_failure_echoes_error_before_raising():  # R4
    import click
    from click.testing import CliRunner

    def parse_code(raw: str) -> str:
        if not raw.startswith("OK-"):
            raise click.UsageError("Code must start with 'OK-'.")
        return raw

    @click.command()
    def cli() -> None:
        click.prompt("Code", value_proc=parse_code, max_attempts=2)

    runner = CliRunner()
    result = runner.invoke(cli, input="bad1\nbad2\nOK-123\n")

    assert result.exit_code == 2
    assert result.output.count("Error: Code must start with 'OK-'.") == 2
    second_conv_err = result.output.rfind("Error: Code must start with 'OK-'.")
    max_attempts_err = result.output.find("Error: Maximum number of attempts (2) exceeded.")
    assert 0 <= second_conv_err < max_attempts_err


def test_r4_err_flag_routes_conversion_errors_to_stderr():  # R4
    import click
    from click.testing import CliRunner

    def parse_even(raw: str) -> int:
        try:
            num = int(raw)
        except ValueError as exc:
            raise click.UsageError("Not an integer.") from exc
        if num % 2 != 0:
            raise click.UsageError("Must be even.")
        return num

    @click.command()
    @click.option("--to-err", is_flag=True)
    def cli(to_err: bool) -> None:
        val = click.prompt("Even", value_proc=parse_even, err=to_err, max_attempts=3)
        click.echo(f"RESULT={val}")

    runner = CliRunner()

    res_stdout = runner.invoke(cli, [], input="3\n4\n")
    assert res_stdout.exit_code == 0
    assert "Error: Must be even." in res_stdout.stdout
    assert "Error: Must be even." not in res_stdout.stderr
    assert "RESULT=4" in res_stdout.stdout

    res_stderr = runner.invoke(cli, ["--to-err"], input="3\n4\n")
    assert res_stderr.exit_code == 0
    assert "Error: Must be even." in res_stderr.stderr
    assert "Error: Must be even." not in res_stderr.stdout
    assert "RESULT=4" in res_stderr.stdout


def test_r4_hide_input_masks_entered_value_on_failed_attempts():  # R4
    import click
    from click.testing import CliRunner

    def validate_token(raw: str) -> str:
        if len(raw) < 12:
            raise click.UsageError("Token too short.")
        return raw

    @click.command()
    def cli() -> None:
        click.prompt(
            "Secret",
            hide_input=True,
            value_proc=validate_token,
            max_attempts=2,
        )

    runner = CliRunner()
    result = runner.invoke(cli, input="secret1\nsecret2\nvalid_long_secret\n")

    assert result.exit_code == 2
    assert "secret1" not in result.output
    assert "secret2" not in result.output
    assert result.output.count("Error: Token too short.") == 2
    assert "Error: Maximum number of attempts (2) exceeded." in result.output


def test_r5_confirmation_mismatch_counts_toward_max_attempts():  # R5
    import click
    from click.testing import CliRunner

    @click.command()
    def cli() -> None:
        click.prompt("Passphrase", confirmation_prompt=True, max_attempts=2)

    runner = CliRunner()
    result = runner.invoke(cli, input="alpha\nbeta\ngamma\ndelta\nsame\nsame\n")

    assert result.exit_code == 2
    assert result.output.count("Error: The two entered values do not match.") == 2
    last_mismatch = result.output.rfind("Error: The two entered values do not match.")
    exceeded_pos = result.output.find("Error: Maximum number of attempts (2) exceeded.")
    assert 0 <= last_mismatch < exceeded_pos


def test_r5_confirmation_mismatch_respects_err_and_mixed_failures():  # R5, R4
    import click
    from click.testing import CliRunner

    @click.command()
    def cli() -> None:
        click.prompt(
            "Pin",
            type=int,
            confirmation_prompt="Repeat Pin",
            err=True,
            max_attempts=2,
        )

    runner = CliRunner()
    result = runner.invoke(cli, input="not_a_pin\n1234\n9999\n1234\n1234\n")

    assert result.exit_code == 2
    assert "'not_a_pin' is not a valid integer." in result.stderr
    assert "Error: The two entered values do not match." in result.stderr
    assert "Error: The two entered values do not match." not in result.stdout
    assert "Error: Maximum number of attempts (2) exceeded." in result.stderr


def test_r6_empty_input_without_default_counts_as_failed_attempt():  # R6
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    with runner.isolation(input="\n\n\nshould_not_be_reached\n"):
        with pytest.raises(click.UsageError) as exc_info:
            click.prompt("Username", default=None, max_attempts=3)

    assert exc_info.value.message == "Maximum number of attempts (3) exceeded."


def test_r6_empty_input_recovery_and_non_none_default():  # R6, R7
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    with runner.isolation(input="\n\nalice\n"):
        assert click.prompt("Username", default=None, max_attempts=3) == "alice"

    with runner.isolation(input="\n"):
        assert click.prompt("Username", default="guest", max_attempts=1) == "guest"


@pytest.mark.parametrize("attempt_idx", [1, 2, 3])
def test_r7_valid_input_on_kth_attempt_returns_converted_value(attempt_idx):  # R7
    import click
    from click.testing import CliRunner

    lines = ["invalid"] * (attempt_idx - 1) + ["256"]
    runner = CliRunner()
    with runner.isolation(input="\n".join(lines) + "\n"):
        result = click.prompt("Port", type=int, max_attempts=3)

    assert result == 256
    assert isinstance(result, int)


def test_r7_valid_confirmation_on_final_attempt_succeeds():  # R7, R5
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    # Attempt 1: bad int; Attempt 2: confirmation mismatch; Attempt 3: matching ints.
    user_input = "nope\n10\n20\n77\n77\n"
    with runner.isolation(input=user_input):
        value = click.prompt(
            "Code",
            type=int,
            confirmation_prompt=True,
            max_attempts=3,
        )

    assert value == 77
    assert isinstance(value, int)


def test_r8_eof_before_max_attempts_raises_abort():  # R8
    import click
    from click.testing import CliRunner

    runner = CliRunner()
    with runner.isolation(input=""):
        with pytest.raises(click.Abort):
            click.prompt("Name", max_attempts=3)

    with runner.isolation(input="not_an_int\n"):
        with pytest.raises(click.Abort):
            click.prompt("Count", type=int, max_attempts=3)


def test_r8_keyboard_interrupt_before_max_attempts_raises_abort(monkeypatch):  # R8
    import click
    import click.termui

    calls = 0

    def interrupting_prompt(text: str) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "invalid_int"
        raise KeyboardInterrupt()

    monkeypatch.setattr(click.termui, "visible_prompt_func", interrupting_prompt)

    with pytest.raises(click.Abort):
        click.prompt("Count", type=int, max_attempts=3)

    assert calls == 2


def test_r8_clirunner_command_exits_code_2_with_error_message():  # R8, R3
    import click
    from click.testing import CliRunner

    @click.command()
    def cli() -> None:
        val = click.prompt("Retries", type=int, max_attempts=2)
        click.echo(f"Got {val}")

    runner = CliRunner()
    result = runner.invoke(cli, input="first_bad\nsecond_bad\n")

    assert result.exit_code == 2
    assert "Error: Maximum number of attempts (2) exceeded." in result.stderr
    assert "Error: Maximum number of attempts (2) exceeded." in result.output
    assert "Got " not in result.output
