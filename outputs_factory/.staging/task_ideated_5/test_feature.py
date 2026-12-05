import pytest


def test_completion_item_description_attribute():  # R1
    import click
    from click.shell_completion import CompletionItem

    item_none = CompletionItem("foo")
    assert item_none.value == "foo"
    assert item_none.description is None

    item_desc = CompletionItem("bar", description="A bar item")
    assert item_desc.value == "bar"
    assert item_desc.description == "A bar item"


def test_param_type_shell_complete_and_choice():  # R2
    import click
    from click.shell_completion import CompletionItem
    from click.types import Choice

    choice = Choice(["apple", "banana"])
    ctx = click.Context(click.Command("test"))
    param = click.Option(["--fruit"], type=choice)

    completions = choice.shell_complete(ctx, param, "ap")
    assert len(completions) == 1
    assert isinstance(completions[0], CompletionItem)
    assert completions[0].value == "apple"


def test_bash_format_completion():  # R3
    import click
    from click.shell_completion import BashComplete, CompletionItem

    comp = BashComplete(click.Command("test"), {}, "test", "_TEST_COMPLETE")
    item = CompletionItem("val", description="desc")
    formatted = comp.format_completion(item)
    assert isinstance(formatted, str)
    assert "val" in formatted


def test_zsh_format_completion():  # R4
    import click
    from click.shell_completion import CompletionItem, ZshComplete

    comp = ZshComplete(click.Command("test"), {}, "test", "_TEST_COMPLETE")
    item = CompletionItem("val", description="desc")
    formatted = comp.format_completion(item)
    assert isinstance(formatted, str)
    assert "val" in formatted
    assert "desc" in formatted


def test_fish_format_completion():  # R5
    import click
    from click.shell_completion import FishComplete, CompletionItem

    comp = FishComplete(click.Command("test"), {}, "test", "_TEST_COMPLETE")
    item = CompletionItem("val", description="desc")
    formatted = comp.format_completion(item)
    assert isinstance(formatted, str)
    assert "val" in formatted
    assert "desc" in formatted


def test_powershell_format_completion():  # R6
    import click
    from click.shell_completion import CompletionItem, PowerShellComplete

    comp = PowerShellComplete(click.Command("test"), {}, "test", "_TEST_COMPLETE")
    item = CompletionItem("val", description="desc")
    formatted = comp.format_completion(item)
    assert isinstance(formatted, str)
    assert "val" in formatted


def test_backwards_compatibility_plain_strings():  # R7
    import click
    from click.shell_completion import BashComplete, ZshComplete, FishComplete, PowerShellComplete

    @click.command()
    @click.option("--foo", shell_complete=lambda ctx, param, incomplete: ["choice1", click.shell_completion.CompletionItem("choice2", description="desc")])
    def cli(foo):
        pass

    ctx = click.Context(cli)
    param = cli.params[0]
    
    completions = param.shell_complete(ctx, "ch")
    assert len(completions) == 2
    assert completions[0] == "choice1"
    assert isinstance(completions[1], click.shell_completion.CompletionItem)


def test_public_signatures_preserved():  # R8
    import click
    from click.shell_completion import ShellComplete, get_completions

    cmd = click.Command("test")
    shell_complete = ShellComplete(cmd, {}, "test", "_TEST_COMPLETE")
    assert shell_complete is not None
    assert callable(get_completions)
