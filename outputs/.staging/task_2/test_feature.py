from __future__ import annotations

import pytest


def test_r1_option_init_defaults_and_decorator_forwarding():  # R1
    import click

    opt_default = click.Option(["--foo"])
    assert opt_default.requires == ()
    assert opt_default.conflicts_with == ()
    assert isinstance(opt_default.requires, tuple)
    assert isinstance(opt_default.conflicts_with, tuple)

    opt_none = click.Option(["--bar"], requires=None, conflicts_with=None)
    assert opt_none.requires == ()
    assert opt_none.conflicts_with == ()

    @click.command()
    @click.option("--cert", requires=["key"], conflicts_with=["insecure"])
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    def cli(cert, key, insecure):
        pass

    cert_param = next(p for p in cli.params if p.name == "cert")
    assert isinstance(cert_param, click.Option)
    assert cert_param.requires == ("key",)
    assert cert_param.conflicts_with == ("insecure",)


@pytest.mark.parametrize(
    ("raw_requires", "expected_requires", "raw_conflicts", "expected_conflicts"),
    [
        ("token", ("token",), "basic", ("basic",)),
        (["b", "a", "c"], ("b", "a", "c"), ["z", "x"], ("z", "x")),
        (("first", "second"), ("first", "second"), ("one",), ("one",)),
        ([], (), (), ()),
    ],
)
def test_r2_normalization_str_and_sequences(raw_requires, expected_requires, raw_conflicts, expected_conflicts):  # R1, R2
    import click

    opt = click.Option(
        ["--opt"],
        requires=raw_requires,
        conflicts_with=raw_conflicts,
    )
    assert opt.requires == expected_requires
    assert isinstance(opt.requires, tuple)
    assert opt.conflicts_with == expected_conflicts
    assert isinstance(opt.conflicts_with, tuple)


@pytest.mark.parametrize(
    ("decls", "kwargs", "expected_name"),
    [
        (["--token"], {"requires": "token"}, "token"),
        (["--token"], {"conflicts_with": "token"}, "token"),
        (["--auth-token"], {"requires": ["other", "auth_token"]}, "auth_token"),
        (["--auth-token"], {"conflicts_with": ("auth_token", "other")}, "auth_token"),
    ],
)
def test_r3_self_reference_in_init_raises_value_error(decls, kwargs, expected_name):  # R3
    import click

    expected_msg = (
        f"Option {expected_name!r} cannot reference itself in requires or conflicts_with."
    )
    with pytest.raises(ValueError) as exc_info:
        click.Option(decls, **kwargs)
    assert str(exc_info.value) == expected_msg


def test_r3_self_reference_via_option_decorator_raises_value_error():  # R1, R3
    import click

    with pytest.raises(ValueError) as exc_info:

        @click.command()
        @click.option("--foo", requires="foo")
        def cli(foo):
            pass

    assert (
        str(exc_info.value)
        == "Option 'foo' cannot reference itself in requires or conflicts_with."
    )


def test_r4_active_sources_cli_env_and_prompt():  # R4, R6, R7
    import click
    from click.testing import CliRunner

    runner = CliRunner()

    @click.command()
    @click.option("--user", requires="password")
    @click.option("--password", prompt=True)
    def login_ok(user, password):
        click.echo(f"{user}:{password}")

    res_ok = runner.invoke(login_ok, ["--user", "alice"], input="s3cr3t\n")
    assert res_ok.exit_code == 0
    assert "alice:s3cr3t" in res_ok.output

    @click.command()
    @click.option("--user")
    @click.option("--password", prompt=True, requires="user")
    def login_missing_user(user, password):
        click.echo(f"{user}:{password}")

    res_missing = runner.invoke(login_missing_user, [], input="s3cr3t\n")
    assert res_missing.exit_code == 2
    assert "Option '--password' requires '--user' to also be provided." in res_missing.output

    @click.command()
    @click.option("--token", conflicts_with="password")
    @click.option("--password", prompt=True)
    def login_conflict(token, password):
        click.echo("ok")

    res_conflict = runner.invoke(login_conflict, ["--token", "abc"], input="s3cr3t\n")
    assert res_conflict.exit_code == 2
    assert "Option '--token' cannot be used together with '--password'." in res_conflict.output


def test_r5_unknown_target_in_requires_raises_type_error():  # R5
    import click

    @click.command()
    @click.option("--cert", requires="missing_key")
    def cli(cert):
        pass

    expected = "Unknown parameter 'missing_key' referenced by option 'cert'."
    with pytest.raises(TypeError) as exc_active:
        cli.make_context("cli", ["--cert", "server.pem"])
    assert str(exc_active.value) == expected

    with pytest.raises(TypeError) as exc_inactive:
        cli.make_context("cli", [])
    assert str(exc_inactive.value) == expected


def test_r5_unknown_target_in_conflicts_with_raises_type_error():  # R5
    import click

    @click.command()
    @click.option("--json", "json_out", is_flag=True, conflicts_with="yaml_out")
    def cli(json_out):
        pass

    expected = "Unknown parameter 'yaml_out' referenced by option 'json_out'."
    with pytest.raises(TypeError) as exc_info:
        cli.make_context("cli", ["--json"])
    assert str(exc_info.value) == expected


def test_r6_requires_validation_and_error_message():  # R6
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--cert", requires="key")
    @click.option("--key")
    def cli(cert, key):
        click.echo(f"cert={cert} key={key}")

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", ["--cert", "c.pem"])
    assert exc_info.value.format_message() == "Option '--cert' requires '--key' to also be provided."
    assert exc_info.value.ctx is not None

    runner = CliRunner()
    res_fail = runner.invoke(cli, ["--cert", "c.pem"])
    assert res_fail.exit_code == 2
    assert "Option '--cert' requires '--key' to also be provided." in res_fail.output

    res_both = runner.invoke(cli, ["--cert", "c.pem", "--key", "k.pem"])
    assert res_both.exit_code == 0
    assert "cert=c.pem key=k.pem" in res_both.output

    res_key_only = runner.invoke(cli, ["--key", "k.pem"])
    assert res_key_only.exit_code == 0
    assert "cert=None key=k.pem" in res_key_only.output

    res_neither = runner.invoke(cli, [])
    assert res_neither.exit_code == 0


def test_r6_conflicts_with_validation_mutual_and_asymmetric():  # R6
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--json", is_flag=True)
    @click.option("--yaml", is_flag=True, conflicts_with="json")
    def cli(json, yaml):
        click.echo(f"json={json} yaml={yaml}")

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", ["--json", "--yaml"])
    assert (
        exc_info.value.format_message()
        == "Option '--yaml' cannot be used together with '--json'."
    )
    assert exc_info.value.ctx is not None

    runner = CliRunner()
    res_both = runner.invoke(cli, ["--json", "--yaml"])
    assert res_both.exit_code == 2
    assert "Option '--yaml' cannot be used together with '--json'." in res_both.output

    assert runner.invoke(cli, ["--json"]).exit_code == 0
    assert runner.invoke(cli, ["--yaml"]).exit_code == 0
    assert runner.invoke(cli, []).exit_code == 0


def test_r6_conflicts_with_checked_before_requires():  # R6
    import click

    @click.command()
    @click.option("--mode", conflicts_with="legacy", requires="config")
    @click.option("--legacy", is_flag=True)
    @click.option("--config")
    def cli(mode, legacy, config):
        pass

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", ["--mode", "v2", "--legacy"])
    assert (
        exc_info.value.format_message()
        == "Option '--mode' cannot be used together with '--legacy'."
    )


def test_r6_multiple_targets_preserve_declaration_order():  # R2, R6
    import click

    @click.command()
    @click.option("--deploy", is_flag=True, requires=["env", "region"])
    @click.option("--env")
    @click.option("--region")
    def cli(deploy, env, region):
        pass

    with pytest.raises(click.UsageError) as exc_first:
        cli.make_context("cli", ["--deploy"])
    assert exc_first.value.format_message() == "Option '--deploy' requires '--env' to also be provided."

    with pytest.raises(click.UsageError) as exc_second:
        cli.make_context("cli", ["--deploy", "--env", "prod"])
    assert exc_second.value.format_message() == "Option '--deploy' requires '--region' to also be provided."

    ctx = cli.make_context("cli", ["--deploy", "--env", "prod", "--region", "us-east-1"])
    assert ctx.params["region"] == "us-east-1"


def test_r6_option_first_opt_display_and_argument_target_fallback():  # R6
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("-c", "--cert", requires="tls_key", conflicts_with="plain_http")
    @click.option("-k", "--tls-key")
    @click.option("-p", "--plain-http", is_flag=True)
    def cli_short(cert, tls_key, plain_http):
        pass

    with pytest.raises(click.UsageError) as exc_req:
        cli_short.make_context("cli", ["--cert", "a.pem"])
    assert exc_req.value.format_message() == "Option '-c' requires '-k' to also be provided."

    with pytest.raises(click.UsageError) as exc_conf:
        cli_short.make_context("cli", ["--cert", "a.pem", "--plain-http"])
    assert exc_conf.value.format_message() == "Option '-c' cannot be used together with '-p'."

    @click.command()
    @click.option("--checksum", is_flag=True, requires="src")
    @click.argument("src", required=False)
    def cli_arg(checksum, src):
        click.echo(f"src={src}")

    runner = CliRunner()
    res_missing = runner.invoke(cli_arg, ["--checksum"])
    assert res_missing.exit_code == 2
    assert "Option '--checksum' requires 'src' to also be provided." in res_missing.output

    res_ok = runner.invoke(cli_arg, ["--checksum", "archive.tar"])
    assert res_ok.exit_code == 0
    assert "src=archive.tar" in res_ok.output


def test_r7_parameter_defaults_do_not_count_as_active():  # R4, R7
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--cert", default="default.pem", requires="key", conflicts_with="insecure")
    @click.option("--key", default="default.key")
    @click.option("--insecure", is_flag=True, default=False)
    @click.option("--strict", is_flag=True, requires="key")
    def cli(cert, key, insecure, strict):
        click.echo("ok")

    runner = CliRunner()

    assert runner.invoke(cli, []).exit_code == 0
    assert runner.invoke(cli, ["--insecure"]).exit_code == 0

    res_strict = runner.invoke(cli, ["--strict"])
    assert res_strict.exit_code == 2
    assert "Option '--strict' requires '--key' to also be provided." in res_strict.output

    res_cert_cli = runner.invoke(cli, ["--cert", "custom.pem"])
    assert res_cert_cli.exit_code == 2
    assert "Option '--cert' requires '--key' to also be provided." in res_cert_cli.output


def test_r7_default_map_values_do_not_count_as_active():  # R4, R7
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--cert", requires="key", conflicts_with="insecure")
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    def cli(cert, key, insecure):
        click.echo("ok")

    runner = CliRunner()

    res_inactive_source = runner.invoke(
        cli,
        [],
        default_map={"cert": "mapped.pem", "insecure": True},
    )
    assert res_inactive_source.exit_code == 0

    res_unsatisfied_req = runner.invoke(
        cli,
        ["--cert", "cli.pem"],
        default_map={"key": "mapped.key"},
    )
    assert res_unsatisfied_req.exit_code == 2
    assert "Option '--cert' requires '--key' to also be provided." in res_unsatisfied_req.output

    res_non_conflicting_map = runner.invoke(
        cli,
        ["--cert", "cli.pem", "--key", "cli.key"],
        default_map={"insecure": True},
    )
    assert res_non_conflicting_map.exit_code == 0


def test_r7_envvar_values_count_as_active():  # R4, R7
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--cert", envvar="TEST_CERT", requires="key", conflicts_with="insecure")
    @click.option("--key", envvar="TEST_KEY")
    @click.option("--insecure", is_flag=True, envvar="TEST_INSECURE")
    def cli(cert, key, insecure):
        click.echo(f"{cert}:{key}:{insecure}")

    runner = CliRunner()

    res_satisfied = runner.invoke(
        cli,
        ["--cert", "cli.pem"],
        env={"TEST_KEY": "env.key"},
    )
    assert res_satisfied.exit_code == 0
    assert "cli.pem:env.key:False" in res_satisfied.output

    res_env_triggers_req = runner.invoke(
        cli,
        [],
        env={"TEST_CERT": "env.pem"},
    )
    assert res_env_triggers_req.exit_code == 2
    assert "Option '--cert' requires '--key' to also be provided." in res_env_triggers_req.output

    res_env_triggers_conflict = runner.invoke(
        cli,
        ["--cert", "cli.pem", "--key", "cli.key"],
        env={"TEST_INSECURE": "1"},
    )
    assert res_env_triggers_conflict.exit_code == 2
    assert (
        "Option '--cert' cannot be used together with '--insecure'."
        in res_env_triggers_conflict.output
    )


def test_r8_eager_help_bypasses_dependency_and_target_checks():  # R5, R6, R8
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--cert", requires="key", conflicts_with="insecure")
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    def cli(cert, key, insecure):
        pass

    runner = CliRunner()

    res_req_help = runner.invoke(cli, ["--cert", "c.pem", "--help"])
    assert res_req_help.exit_code == 0
    assert "Usage:" in res_req_help.output

    res_conf_help = runner.invoke(cli, ["--cert", "c.pem", "--insecure", "--help"])
    assert res_conf_help.exit_code == 0
    assert "Usage:" in res_conf_help.output

    @click.command()
    @click.option("--broken", requires="nonexistent")
    def cli_broken(broken):
        pass

    res_broken_help = runner.invoke(cli_broken, ["--help"])
    assert res_broken_help.exit_code == 0
    assert "Usage:" in res_broken_help.output


def test_r8_resilient_parsing_bypasses_dependency_and_target_checks():  # R5, R6, R8
    import click

    @click.command()
    @click.option("--cert", requires="key", conflicts_with="insecure")
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    def cli(cert, key, insecure):
        pass

    ctx_req = cli.make_context("cli", ["--cert", "c.pem"], resilient_parsing=True)
    assert ctx_req.params["cert"] == "c.pem"

    ctx_conf = cli.make_context(
        "cli", ["--cert", "c.pem", "--insecure"], resilient_parsing=True
    )
    assert ctx_conf.params["insecure"] is True

    @click.command()
    @click.option("--broken", requires="does_not_exist")
    def cli_broken(broken):
        pass

    ctx_broken = cli_broken.make_context(
        "cli_broken", ["--broken", "val"], resilient_parsing=True
    )
    assert ctx_broken.params["broken"] == "val"


def test_r8_to_info_dict_includes_requires_and_conflicts_with():  # R1, R8
    import click

    opt_empty = click.Option(["--plain"])
    info_empty = opt_empty.to_info_dict()
    assert "requires" not in info_empty
    assert "conflicts_with" not in info_empty

    opt_configured = click.Option(
        ["--cert"],
        requires=("key", "ca_bundle"),
        conflicts_with="insecure",
    )
    info_configured = opt_configured.to_info_dict()
    assert info_configured["requires"] == ["key", "ca_bundle"]
    assert info_configured["conflicts_with"] == ["insecure"]
    assert isinstance(info_configured["requires"], list)
    assert isinstance(info_configured["conflicts_with"], list)

    @click.command()
    @click.option("--cert", requires="key", conflicts_with=["insecure"])
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    def cli(cert, key, insecure):
        pass

    with click.Context(cli) as ctx:
        cmd_info = ctx.to_info_dict()
    cert_info = next(p for p in cmd_info["command"]["params"] if p["name"] == "cert")
    assert cert_info["requires"] == ["key"]
    assert cert_info["conflicts_with"] == ["insecure"]
