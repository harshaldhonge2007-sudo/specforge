from __future__ import annotations

import pytest


def _parse_help_sections(output: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    current_lines: list[str] = []
    for line in output.splitlines():
        if (
            line
            and not line[0].isspace()
            and line.endswith(":")
            and not line.startswith("Usage:")
        ):
            if current_heading is not None:
                sections.append((current_heading, current_lines))
            current_heading = line[:-1]
            current_lines = []
        elif current_heading is not None:
            current_lines.append(line)
    if current_heading is not None:
        sections.append((current_heading, current_lines))
    return [(heading, "\n".join(lines)) for heading, lines in sections]


def test_r1_option_help_group_default_none() -> None:  # R1
    import click

    opt_default = click.Option(["-f", "--foo"])
    opt_explicit = click.Option(["-b", "--bar"], help_group=None)

    assert opt_default.help_group is None
    assert opt_explicit.help_group is None


def test_r1_option_help_group_stores_string() -> None:  # R1
    import click

    opt = click.Option(["--token"], help_group="Authentication")
    assert opt.help_group == "Authentication"


def test_r1_option_decorator_forwards_help_group() -> None:  # R1
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--user", help_group="Authentication", help="User name.")
    @click.option("--verbose", is_flag=True, help="Verbose mode.")
    def cli(user: str | None, verbose: bool) -> None:
        click.echo(f"user={user},verbose={verbose}")

    assert isinstance(cli.params[0], click.Option)
    assert cli.params[0].help_group == "Authentication"
    assert isinstance(cli.params[1], click.Option)
    assert cli.params[1].help_group is None

    runner = CliRunner()
    result = runner.invoke(cli, ["--user", "alice", "--verbose"])
    assert result.exit_code == 0
    assert result.output.strip() == "user=alice,verbose=True"


@pytest.mark.parametrize("bad_group", ["", " ", "   ", "\t", "\n", " \t\r\n "])
def test_r1_option_rejects_empty_or_whitespace_help_group(bad_group: str) -> None:  # R1
    import click

    with pytest.raises(ValueError) as exc_info:
        click.Option(["--foo"], help_group=bad_group)

    assert str(exc_info.value) == "'help_group' must be a non-empty string or None."


@pytest.mark.parametrize("bad_group", ["", "   ", "\t\n"])
def test_r1_decorator_rejects_empty_or_whitespace_help_group(bad_group: str) -> None:  # R1
    import click

    with pytest.raises(ValueError) as exc_info:

        @click.command()
        @click.option("--foo", help_group=bad_group)
        def cli(foo: str | None) -> None:
            pass

    assert str(exc_info.value) == "'help_group' must be a non-empty string or None."


def test_r2_write_grouped_dl_writes_non_empty_and_skips_empty_sections() -> None:  # R2
    import click

    formatter = click.HelpFormatter()
    formatter.write_grouped_dl(
        [
            ("Empty Leading", []),
            ("First Group", [("--alpha", "Alpha help"), ("--beta", "Beta help")]),
            ("Empty Middle", ()),
            ("Second Group", [("--gamma", "Gamma help")]),
            ("Empty Trailing", []),
        ]
    )

    expected = click.HelpFormatter()
    with expected.section("First Group"):
        expected.write_dl([("--alpha", "Alpha help"), ("--beta", "Beta help")])
    with expected.section("Second Group"):
        expected.write_dl([("--gamma", "Gamma help")])

    output = formatter.getvalue()
    assert output == expected.getvalue()
    assert "Empty Leading" not in output
    assert "Empty Middle" not in output
    assert "Empty Trailing" not in output


def test_r2_write_grouped_dl_all_empty_and_custom_formatting_args() -> None:  # R2
    import click

    empty_formatter = click.HelpFormatter()
    empty_formatter.write_grouped_dl([("Nothing", []), ("Still Nothing", ())])
    assert empty_formatter.getvalue() == ""

    no_sections_formatter = click.HelpFormatter()
    no_sections_formatter.write_grouped_dl([])
    assert no_sections_formatter.getvalue() == ""

    rows = [("--long-option-exceeding-col-max", "Detailed description")]
    actual = click.HelpFormatter(width=80)
    actual.write_grouped_dl([("Custom Layout", rows)], col_max=10, col_spacing=5)

    expected = click.HelpFormatter(width=80)
    with expected.section("Custom Layout"):
        expected.write_dl(rows, col_max=10, col_spacing=5)

    default_fmt = click.HelpFormatter(width=80)
    with default_fmt.section("Custom Layout"):
        default_fmt.write_dl(rows)

    assert actual.getvalue() == expected.getvalue()
    assert actual.getvalue() != default_fmt.getvalue()


def test_r3_command_partitions_options_and_preserves_exact_group_title() -> None:  # R3
    import click
    from click.testing import CliRunner

    @click.command()
    @click.argument("src")
    @click.option("--debug", is_flag=True, help="Enable debug mode.")
    @click.option(
        "--cert",
        help_group="TLS & Auth (v2)",
        help="Path to certificate.",
    )
    def cli(src: str, debug: bool, cert: str | None) -> None:
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == ["Options", "TLS & Auth (v2)"]

    options_body = sections[0][1]
    tls_body = sections[1][1]
    assert "--debug" in options_body
    assert "--help" in options_body
    assert "--cert" not in options_body
    assert "SRC" not in options_body

    assert "--cert" in tls_body
    assert "--debug" not in tls_body


def test_r3_custom_parameter_without_help_group_uses_options_section() -> None:  # R3
    import click

    class CustomParam(click.Parameter):
        def _parse_decls(
            self, decls: list[str] | tuple[str, ...], expose_value: bool
        ) -> tuple[str | None, list[str], list[str]]:
            return "custom", list(decls), []

        def add_to_parser(self, parser, ctx) -> None:
            pass

        def get_help_record(self, ctx: click.Context) -> tuple[str, str] | None:
            return ("--custom-param", "Custom parameter help.")

    custom = CustomParam(["--custom-param"])
    assert not hasattr(custom, "help_group")

    cmd = click.Command(
        "demo",
        params=[
            click.Option(["--grouped"], help_group="Grouped", help="Grouped help."),
            custom,
        ],
    )
    with click.Context(cmd) as ctx:
        help_text = cmd.get_help(ctx)

    sections = _parse_help_sections(help_text)
    assert [heading for heading, _ in sections] == ["Options", "Grouped"]
    assert "--custom-param" in sections[0][1]
    assert "--grouped" in sections[1][1]


def test_r4_options_section_rendered_first_when_grouped_declared_earlier() -> None:  # R4
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--host", help_group="Network", help="Server host.")
    @click.option("--token", help_group="Authentication", help="Auth token.")
    @click.option("--verbose", is_flag=True, help="Verbose output.")
    def cli(host: str | None, token: str | None, verbose: bool) -> None:
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == [
        "Options",
        "Network",
        "Authentication",
    ]
    options_body = sections[0][1]
    assert options_body.index("--verbose") < options_body.index("--help")


def test_r4_merges_non_contiguous_groups_in_first_seen_and_declaration_order() -> None:  # R4
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--user", help_group="Auth", help="Username.")
    @click.option("--host", help_group="Network", help="Hostname.")
    @click.option("--quiet", is_flag=True, help="Quiet output.")
    @click.option("--password", help_group="Auth", help="Password.")
    @click.option("--format", "fmt", help_group="Output", help="Output format.")
    @click.option("--port", type=int, help_group="Network", help="Port number.")
    @click.option("--color", is_flag=True, help="Colorize output.")
    def cli(
        user: str | None,
        host: str | None,
        quiet: bool,
        password: str | None,
        fmt: str | None,
        port: int | None,
        color: bool,
    ) -> None:
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == [
        "Options",
        "Auth",
        "Network",
        "Output",
    ]

    options_body = sections[0][1]
    auth_body = sections[1][1]
    network_body = sections[2][1]
    output_body = sections[3][1]

    assert options_body.index("--quiet") < options_body.index("--color") < options_body.index("--help")
    assert auth_body.index("--user") < auth_body.index("--password")
    assert network_body.index("--host") < network_body.index("--port")
    assert "--format" in output_body


def test_r5_hidden_options_excluded_from_ungrouped_and_named_groups() -> None:  # R5
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--visible-opt", help="Visible option.")
    @click.option("--secret-opt", hidden=True, help="Secret option.")
    @click.option("--log-level", help_group="Logging", help="Log level.")
    @click.option("--log-raw", help_group="Logging", hidden=True, help="Raw log.")
    @click.option("--log-file", help_group="Logging", help="Log file.")
    def cli(
        visible_opt: str | None,
        secret_opt: str | None,
        log_level: str | None,
        log_raw: str | None,
        log_file: str | None,
    ) -> None:
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0

    assert "--secret-opt" not in result.output
    assert "--log-raw" not in result.output

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == ["Options", "Logging"]
    assert "--visible-opt" in sections[0][1]
    logging_body = sections[1][1]
    assert logging_body.index("--log-level") < logging_body.index("--log-file")


def test_r5_all_hidden_named_group_heading_omitted() -> None:  # R5
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--internal-a", help_group="Internal", hidden=True, help="Hidden A.")
    @click.option("--internal-b", help_group="Internal", hidden=True, help="Hidden B.")
    @click.option("--public", help_group="Public", help="Public option.")
    def cli(internal_a: str | None, internal_b: str | None, public: str | None) -> None:
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0

    assert "Internal" not in result.output
    assert "--internal-a" not in result.output
    assert "--internal-b" not in result.output

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == ["Options", "Public"]
    assert "--help" in sections[0][1]
    assert "--public" in sections[1][1]


def test_r6_omits_options_heading_when_add_help_option_false_and_all_grouped() -> None:  # R6
    import click

    @click.command(add_help_option=False)
    @click.option("--input-path", help_group="Input", help="Input path.")
    @click.option("--output-path", help_group="Output", help="Output path.")
    def cli(input_path: str | None, output_path: str | None) -> None:
        pass

    with click.Context(cli) as ctx:
        help_text = cli.get_help(ctx)

    assert "Options:" not in help_text
    sections = _parse_help_sections(help_text)
    assert [heading for heading, _ in sections] == ["Input", "Output"]
    assert "--input-path" in sections[0][1]
    assert "--output-path" in sections[1][1]


def test_r6_omits_options_heading_when_only_ungrouped_options_are_hidden() -> None:  # R5, R6
    import click

    cmd = click.Command(
        "tool",
        add_help_option=False,
        params=[
            click.Option(["--hidden-ungrouped"], hidden=True, help="Hidden."),
            click.Option(["--filter"], help_group="Filtering", help="Filter expr."),
        ],
    )

    with click.Context(cmd) as ctx:
        help_text = cmd.get_help(ctx)

    assert "Options:" not in help_text
    assert "--hidden-ungrouped" not in help_text
    sections = _parse_help_sections(help_text)
    assert [heading for heading, _ in sections] == ["Filtering"]
    assert "--filter" in sections[0][1]


def test_r7_group_renders_options_then_named_groups_then_commands() -> None:  # R7
    import click
    from click.testing import CliRunner

    @click.group()
    @click.option("--verbose", is_flag=True, help="Enable verbose output.")
    @click.option("--config", help_group="Configuration", help="Config file.")
    @click.option("--api-key", help_group="Authentication", help="API key.")
    def grp(verbose: bool, config: str | None, api_key: str | None) -> None:
        pass

    @grp.command()
    def deploy() -> None:
        """Deploy the service."""

    @grp.command()
    def status() -> None:
        """Check service status."""

    runner = CliRunner()
    result = runner.invoke(grp, ["--help"])
    assert result.exit_code == 0

    sections = _parse_help_sections(result.output)
    assert [heading for heading, _ in sections] == [
        "Options",
        "Configuration",
        "Authentication",
        "Commands",
    ]
    assert "--verbose" in sections[0][1]
    assert "--help" in sections[0][1]
    assert "--config" in sections[1][1]
    assert "--api-key" in sections[2][1]
    assert "deploy" in sections[3][1]
    assert "status" in sections[3][1]


def test_r7_group_omits_empty_options_and_renders_groups_before_commands() -> None:  # R6, R7
    import click

    @click.group(add_help_option=False)
    @click.option("--env", help_group="Environment", help="Target environment.")
    def grp(env: str | None) -> None:
        pass

    @grp.command()
    def run() -> None:
        """Run workload."""

    with click.Context(grp) as ctx:
        help_text = grp.get_help(ctx)

    assert "Options:" not in help_text
    sections = _parse_help_sections(help_text)
    assert [heading for heading, _ in sections] == ["Environment", "Commands"]
    assert "--env" in sections[0][1]
    assert "run" in sections[1][1]


def test_r8_option_to_info_dict_includes_help_group() -> None:  # R8
    import click

    opt_none = click.Option(["-v", "--verbose"], is_flag=True)
    info_none = opt_none.to_info_dict()
    assert "help_group" not in info_none

    opt_grouped = click.Option(["--api-key"], help_group="Credentials")
    info_grouped = opt_grouped.to_info_dict()
    assert info_grouped["help_group"] == "Credentials"

    cmd = click.Command("cli", params=[opt_none, opt_grouped])
    with click.Context(cmd) as ctx:
        ctx_info = ctx.to_info_dict()

    param_infos = {p["name"]: p for p in ctx_info["command"]["params"]}
    assert "help_group" not in param_infos["verbose"]
    assert param_infos["api_key"]["help_group"] == "Credentials"
