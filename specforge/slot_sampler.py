"""Stage 03: Orthogonal Feature Slot Sampler.

Selects N=5 pairwise-disjoint (subsystem × change_type) slots from mined AST seams,
verifying every candidate clears the upstream Click 8.5.0 / 8.5.1 blacklist.
"""
from __future__ import annotations

from typing import Any

CANDIDATE_TAXONOMY: list[dict[str, Any]] = [
    {
        "task_id": "task_1",
        "number": "01",
        "slug": "duration_param_type",
        "subsystem": "Parameter Types (click.types)",
        "subsystem_key": "types",
        "change_type": "new_param_type",
        "slot_label": "Parameter type × Duration parser",
        "title": "Duration ParamType (click.DURATION)",
        "target_files": ["src/click/types.py", "src/click/__init__.py"],
        "seam_anchor": "ParamType.convert / UUIDParameterType",
        "seed_brief": (
            "Add a human-friendly Duration parameter type (`click.types.DurationParamType` "
            "and `click.DURATION`) converting strings such as '1h30m' or '2d 4h' into "
            "`datetime.timedelta`, rejecting duplicate/unknown/bare units via `ParamType.fail`."
        ),
    },
    {
        "task_id": "task_2",
        "number": "02",
        "slug": "option_dependencies",
        "subsystem": "Core Validation (click.core)",
        "subsystem_key": "core",
        "change_type": "declarative_validation",
        "slot_label": "Validation rule × Option dependencies",
        "title": "Option requires= / conflicts_with=",
        "target_files": ["src/click/core.py"],
        "seam_anchor": "Option.__init__ / Option.handle_parse_result",
        "seed_brief": (
            "Add declarative `requires` and `conflicts_with` parameters on `click.Option` "
            "(accepting a parameter name `str` or sequence of names) validated after parsing "
            "explicit CLI/envvar values (ignoring pure defaults) and raising `click.UsageError`."
        ),
    },
    {
        "task_id": "task_3",
        "number": "03",
        "slug": "prompt_max_attempts",
        "subsystem": "Interactive Prompts (click.termui)",
        "subsystem_key": "termui",
        "change_type": "bounded_retry_flow",
        "slot_label": "Prompt behaviour × Bounded retries",
        "title": "prompt(max_attempts=N)",
        "target_files": ["src/click/termui.py"],
        "seam_anchor": "prompt() interactive retry loop",
        "seed_brief": (
            "Add an optional `max_attempts: int | None = None` keyword argument to `click.prompt` "
            "capping total invalid value/confirmation attempts before raising `click.UsageError` "
            "with a deterministic maximum-attempts message, and rejecting `max_attempts < 1` with `ValueError`."
        ),
    },
    {
        "task_id": "task_4",
        "number": "04",
        "slug": "option_help_groups",
        "subsystem": "Help Formatting (click.formatting)",
        "subsystem_key": "formatting",
        "change_type": "help_section_grouping",
        "slot_label": "Help formatting × Option grouping",
        "title": "Named Help Option Sections (help_group=)",
        "target_files": ["src/click/core.py", "src/click/formatting.py"],
        "seam_anchor": "Option.__init__ + Command.format_options + HelpFormatter.write_section",
        "seed_brief": (
            "Add `help_group: str | None = None` on `click.Option` so `Command.format_options` "
            "renders ungrouped options under the standard `Options` heading first, followed by "
            "each named group heading in first-seen registration order, skipping empty/hidden-only groups."
        ),
    },
    {
        "task_id": "task_5",
        "number": "05",
        "slug": "testing_result_json",
        "subsystem": "Testing Utilities (click.testing)",
        "subsystem_key": "testing",
        "change_type": "testing_helper_api",
        "slot_label": "Testing utility × Output parser",
        "title": "CliRunner Result.json() Helper",
        "target_files": ["src/click/testing.py"],
        "seam_anchor": "Result.stdout / Result",
        "seed_brief": (
            "Add a `Result.json(**kwargs)` method on `click.testing.Result` that parses captured "
            "`stdout` (avoiding stderr contamination when streams are separated) via `json.loads`, "
            "forwarding keyword arguments to `json.loads` and raising `ValueError` with clear diagnostics on empty or invalid output."
        ),
    },
]

EXTENDED_TAXONOMY: list[dict[str, Any]] = [
    {
        "task_id": "task_live_1",
        "number": "06",
        "slug": "utils_echo_json",
        "subsystem": "Utilities (click.utils)",
        "subsystem_key": "utils",
        "change_type": "structured_output_helper",
        "slot_label": "Output utility × JSON emitter",
        "title": "click.echo_json Structured Output Helper",
        "target_files": ["src/click/utils.py", "src/click/__init__.py"],
        "seam_anchor": "echo() in src/click/utils.py",
        "seed_brief": (
            "Add `echo_json(data, *, indent=None, sort_keys=False, default=None, nl=True, err=False, "
            "file=None, color=None)` in `click.utils` and re-export `click.echo_json`, serializing JSON cleanly "
            "via `json.dumps` and writing through `click.echo` with deterministic `TypeError` on invalid input."
        ),
    },
    {
        "task_id": "task_funnel_1",
        "number": "07",
        "slug": "byte_size_param_type",
        "subsystem": "Parameter Types (click.types)",
        "subsystem_key": "types",
        "change_type": "unit_conversion_param_type",
        "slot_label": "Parameter type × Byte size parser",
        "title": "ByteSize ParamType (click.BYTE_SIZE)",
        "target_files": ["src/click/types.py", "src/click/__init__.py"],
        "seam_anchor": "ParamType.convert / INT in src/click/types.py",
        "seed_brief": (
            "Add `ByteSizeParamType` and `click.BYTE_SIZE` converting byte-size strings ('10KB', '1.5 MiB', '2G', '512B') "
            "into non-negative integer bytes, rejecting negative/fractional/unknown units via `ParamType.fail`."
        ),
    },
    {
        "task_id": "task_funnel_2",
        "number": "08",
        "slug": "group_command_aliases",
        "subsystem": "Command Dispatch (click.core)",
        "subsystem_key": "core",
        "change_type": "command_alias_resolution",
        "slot_label": "Command dispatch × Alias registry",
        "title": "Command aliases= on Group Commands",
        "target_files": ["src/click/core.py"],
        "seam_anchor": "Group.add_command / Group.get_command / Group.format_commands",
        "seed_brief": (
            "Add `aliases: cabc.Sequence[str] | None = None` support on `click.Command` / `Group.add_command` "
            "so `Group.get_command` resolves primary aliases cleanly, detects conflicting alias registrations with `ValueError`, "
            "and annotates aliases in group help output."
        ),
    },
    {
        "task_id": "task_funnel_3",
        "number": "09",
        "slug": "usage_error_suggestions",
        "subsystem": "Exceptions (click.exceptions)",
        "subsystem_key": "exceptions",
        "change_type": "error_diagnostic_enrichment",
        "slot_label": "Exception formatting × Did-you-mean suggestions",
        "title": "UsageError suggestions= Formatting",
        "target_files": ["src/click/exceptions.py"],
        "seam_anchor": "UsageError.__init__ / UsageError.format_message",
        "seed_brief": (
            "Add optional `suggestions: cabc.Sequence[str] | None = None` and `suggest(value, candidates, cutoff=0.6)` "
            "helpers on `click.UsageError` so `format_message()` renders clean deterministic 'Did you mean ...?' hints."
        ),
    },
    {
        "task_id": "task_funnel_4",
        "number": "10",
        "slug": "deprecated_option_decorator",
        "subsystem": "Decorators (click.decorators)",
        "subsystem_key": "decorators",
        "change_type": "deprecation_decorator",
        "slot_label": "Decorator API × Deprecated option wrapper",
        "title": "@click.deprecated_option Wrapper",
        "target_files": ["src/click/decorators.py", "src/click/__init__.py"],
        "seam_anchor": "option() in src/click/decorators.py",
        "seed_brief": (
            "Add `@click.deprecated_option(*param_decls, replacement=None, message=None, **attrs)` wrapping `click.option` "
            "to emit a clean deprecation notice on stderr when explicitly provided on the CLI (skipping when unset/default)."
        ),
    },
    {
        "task_id": "task_funnel_5",
        "number": "11",
        "slug": "help_formatter_kv_table",
        "subsystem": "Help Formatting (click.formatting)",
        "subsystem_key": "formatting",
        "change_type": "tabular_help_layout",
        "slot_label": "Help formatter × Key-value table writer",
        "title": "HelpFormatter.write_key_value_table()",
        "target_files": ["src/click/formatting.py"],
        "seam_anchor": "HelpFormatter.write_dl in src/click/formatting.py",
        "seed_brief": (
            "Add `HelpFormatter.write_key_value_table(rows, *, col_max=30, col_spacing=2, sep='')` rendering aligned multi-line "
            "key/value rows bounded by `self.width`, validating empty or non-2-tuple rows cleanly."
        ),
    },
    {
        "task_id": "task_funnel_6",
        "number": "12",
        "slug": "termui_confirm_choice",
        "subsystem": "Interactive Prompts (click.termui)",
        "subsystem_key": "termui",
        "change_type": "bounded_choice_prompt",
        "slot_label": "Interactive UI × Enumerated prompt",
        "title": "click.confirm_choice() Interactive Selector",
        "target_files": ["src/click/termui.py", "src/click/__init__.py"],
        "seam_anchor": "prompt() / confirm() in src/click/termui.py",
        "seed_brief": (
            "Add `confirm_choice(text, choices, default=None, case_sensitive=False, show_choices=True, err=False)` "
            "returning the canonical matched choice string, handling defaults on EOF cleanly and raising `UsageError` or `ValueError` on invalid choices."
        ),
    },
    {
        "task_id": "task_funnel_7",
        "number": "13",
        "slug": "testing_invoke_json",
        "subsystem": "Testing Utilities (click.testing)",
        "subsystem_key": "testing",
        "change_type": "json_invocation_helper",
        "slot_label": "Testing runner × JSON assertion helper",
        "title": "CliRunner.invoke_json() Helper",
        "target_files": ["src/click/testing.py"],
        "seam_anchor": "CliRunner.invoke in src/click/testing.py",
        "seed_brief": (
            "Add `CliRunner.invoke_json(cli, args=None, *, expected_exit_code=0, json_kwargs=None, **invoke_kwargs)` "
            "asserting expected exit code and parsing captured stdout as JSON via `json.loads` with clear `AssertionError`/`ValueError` diagnostics."
        ),
    },
    {
        "task_id": "task_funnel_8",
        "number": "14",
        "slug": "option_resolve_envvar_names",
        "subsystem": "Environment Resolution (click.core)",
        "subsystem_key": "core",
        "change_type": "envvar_introspection",
        "slot_label": "Env resolution × Option envvar list",
        "title": "Option.resolve_envvar_names(ctx)",
        "target_files": ["src/click/core.py"],
        "seam_anchor": "Parameter.resolve_envvar_value in src/click/core.py",
        "seed_brief": (
            "Add `Parameter.resolve_envvar_names(ctx)` returning the ordered tuple of candidate environment variable names "
            "(explicit `envvar` entries followed by synthesized `auto_envvar_prefix` name when enabled), deduplicated cleanly."
        ),
    },
    {
        "task_id": "task_funnel_9",
        "number": "15",
        "slug": "completion_item_sort_dedup",
        "subsystem": "Shell Completion (click.shell_completion)",
        "subsystem_key": "shell_completion",
        "change_type": "completion_normalization",
        "slot_label": "Shell completion × Deterministic sorting",
        "title": "CompletionItem Ordering & Deduplication",
        "target_files": ["src/click/shell_completion.py"],
        "seam_anchor": "CompletionItem / ShellComplete.get_completions",
        "seed_brief": (
            "Add `sort_and_deduplicate_completions(items, *, priority_types=('plain', 'file', 'dir'))` in `click.shell_completion` "
            "so duplicate `(value, type)` items preserve first help text while sorting deterministically by type priority then value."
        ),
    },
    {
        "task_id": "task_funnel_10",
        "number": "16",
        "slug": "parser_split_arg_string_strict",
        "subsystem": "Argument Splitting (click.parser)",
        "subsystem_key": "parser",
        "change_type": "strict_quoting_mode",
        "slot_label": "CLI parser × Strict shell quoting",
        "title": "split_arg_string(strict=True) Validation",
        "target_files": ["src/click/parser.py"],
        "seam_anchor": "_split_arg_string in src/click/parser.py",
        "seed_brief": (
            "Add optional `strict: bool = False` keyword parameter to `click.parser._split_arg_string` (and `split_arg_string` if exposed) "
            "raising `click.BadArgumentUsage` on unclosed quotes/trailing escapes when `strict=True` while preserving `strict=False` fallback."
        ),
    },
]


def sample_slots(mined: dict[str, Any], n: int = 5, *, seed: int = 0) -> list[dict[str, Any]]:
    """Select `n` orthogonal slots clearing the upstream blacklist and subsystem uniqueness.

    `seed=0` returns the deterministic canonical Track 1 slots (`task_1..task_5`).
    `seed=1` returns fresh single-slot live demo slot (`task_live_1`).
    `seed=2` returns 10 fresh factory-funnel slots (`task_funnel_1..task_funnel_10`).
    """
    banned = [b.lower() for b in mined["upstream_blacklist"]["banned_features"]]
    if seed == 0:
        pool = CANDIDATE_TAXONOMY
        enforce_unique_subsystem = True
    elif seed == 1:
        pool = EXTENDED_TAXONOMY[:1]
        enforce_unique_subsystem = False
    elif seed == 2:
        pool = EXTENDED_TAXONOMY[1:]
        enforce_unique_subsystem = False
    else:
        pool = EXTENDED_TAXONOMY[(seed % len(EXTENDED_TAXONOMY)) :] + EXTENDED_TAXONOMY[: (seed % len(EXTENDED_TAXONOMY))]
        enforce_unique_subsystem = False

    chosen: list[dict[str, Any]] = []
    seen_subsystems: set[str] = set()
    seen_change_types: set[str] = set()

    for slot in pool:
        text = f"{slot['title']} {slot['seed_brief']}".lower()
        if any(b in text for b in banned):
            continue
        if enforce_unique_subsystem and slot["subsystem_key"] in seen_subsystems:
            continue
        if slot["change_type"] in seen_change_types:
            continue
        seen_subsystems.add(slot["subsystem_key"])
        seen_change_types.add(slot["change_type"])
        chosen.append(slot)
        if len(chosen) == n:
            break

    if len(chosen) < n:
        raise RuntimeError(f"Could only sample {len(chosen)}/{n} orthogonal slots (seed={seed}).")
    return chosen


def collision_check(slots: list[dict[str, Any]], mined: dict[str, Any]) -> dict[str, Any]:
    """Re-run slot collision check against the recorded origin/main freshness snapshot."""
    um = mined.get("upstream_main", {})
    verdicts = um.get("per_task_verdict", {})
    bad = [s["task_id"] for s in slots if verdicts.get(s["task_id"]) not in (None, "NO_HITS_ON_MAIN")]
    return {"upstream_main_recorded": um.get("recorded", False), "collisions": bad, "pass": not bad}
