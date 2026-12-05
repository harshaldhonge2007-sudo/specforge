"""Materializes Stage 04 Feature Contracts into cassettes/task_1..task_5/04_contract.json."""
from __future__ import annotations

import json
from pathlib import Path

from specforge import llm as L
from specforge import prompts as PR
from specforge import seam_miner as SM
from specforge import slot_sampler as SS

ROOT = Path(__file__).resolve().parent.parent

CONTRACTS: dict[str, dict] = {
    "task_1": {
        "task_id": "task_1",
        "slug": "duration_param_type",
        "title": "Duration ParamType (click.DURATION)",
        "subsystem": "Parameter Types (click.types)",
        "subsystem_key": "types",
        "change_type": "new_param_type",
        "target_files": ["src/click/types.py", "src/click/__init__.py"],
        "public_names": [
            "click.DURATION",
            "click.types.DURATION",
            "click.types.DurationParamType",
        ],
        "requirements": {
            "R1": "click.types.DurationParamType subclasses click.ParamType with name = 'duration'; module-level singleton DURATION = DurationParamType() is exported on both click.types and click.",
            "R2": "DurationParamType.convert parses strings composed of one or more <unsigned_int><unit> parts into datetime.timedelta, supporting lower-case units w (weeks), d (days), h (hours), m (minutes), and s (seconds).",
            "R3": "Parts may be separated by arbitrary whitespace (e.g. '2d 4h'), leading/trailing whitespace is ignored, and units may appear in any order (e.g. '30m 1h').",
            "R4": "If value is already an instance of datetime.timedelta, convert returns it unchanged.",
            "R5": "Empty/whitespace strings, bare numbers without units ('90'), unknown or upper-case units ('5x', '1H'), negative signs ('-1h'), decimals ('1.5h'), or trailing garbage fail via self.fail with exact message \"{value!r} is not a valid duration.\".",
            "R6": "Each unit may appear at most once per value; duplicate units such as '1h2h' or '1m30s5m' fail with \"{value!r} is not a valid duration.\".",
            "R7": "DurationParamType.get_metavar(param, ctx) returns 'DURATION' so @click.option('--wait', type=click.DURATION) displays '--wait DURATION' in --help, and CLI errors exit with code 2.",
            "R8": "DurationParamType.to_info_dict() returns {'param_type': 'Duration', 'name': 'duration'} and repr(click.DURATION) == 'DURATION'.",
        },
        "edge_cases": [
            "'0s' -> timedelta(0)",
            "'1w2d' -> timedelta(days=9)",
            "'1H' -> BadParameter",
            "'1.5h' -> BadParameter",
            "'-1h' -> BadParameter",
            "'1h2h' -> BadParameter",
        ],
        "error_messages": [
            "{value!r} is not a valid duration.",
        ],
    },
    "task_2": {
        "task_id": "task_2",
        "slug": "option_dependencies",
        "title": "Option requires= / conflicts_with=",
        "subsystem": "Core Validation (click.core)",
        "subsystem_key": "core",
        "change_type": "declarative_validation",
        "target_files": ["src/click/core.py"],
        "public_names": [
            "requires",
            "conflicts_with",
            "click.Option",
            "click.option",
        ],
        "requirements": {
            "R1": "click.Option.__init__ accepts optional keyword arguments requires: str | cabc.Sequence[str] | None = None and conflicts_with: str | cabc.Sequence[str] | None = None (forwarded from @click.option), stored as tuple[str, ...] attributes self.requires and self.conflicts_with (empty tuple () when None).",
            "R2": "Passing a single str (e.g. requires='token') normalizes to a 1-tuple ('token',); passing a sequence of strs normalizes to tuple(...) preserving order.",
            "R3": "Self-reference (self.name present in self.requires or self.conflicts_with) raises ValueError(f\"Option {self.name!r} cannot reference itself in requires or conflicts_with.\") during Option.__init__.",
            "R4": "An option P is considered active in ctx iff P.name is not None, ctx.get_parameter_source(P.name) is in (ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT, ParameterSource.PROMPT) (i.e. source is not None and source < ParameterSource.DEFAULT_MAP).",
            "R5": "In Command.parse_args(ctx, args), after parameter handle_parse_result processing and when not ctx.resilient_parsing, referencing a target name that does not match any param.name in self.get_params(ctx) raises TypeError(f\"Unknown parameter {target!r} referenced by option {param.name!r}.\").",
            "R6": "When an Option P is active (and not ctx.resilient_parsing): first, for each target in P.conflicts_with, if target is also active, raise UsageError(f\"Option '{opt}' cannot be used together with '{other}'.\", ctx=ctx); second, for each target in P.requires, if target is NOT active, raise UsageError(f\"Option '{opt}' requires '{req}' to also be provided.\", ctx=ctx), where opt is P.opts[0] and other/req is target_param.opts[0] if isinstance(target_param, Option) and target_param.opts else target.",
            "R7": "Values coming solely from parameter defaults (ParameterSource.DEFAULT) or ctx.default_map (ParameterSource.DEFAULT_MAP) are NOT active: they neither trigger P's requires/conflicts_with checks nor satisfy another option's requires check, whereas CLI flags and envvars DO count as active.",
            "R8": "When ctx.resilient_parsing is True or when --help exits eagerly, requires/conflicts_with checks do not block help or completion; Option.to_info_dict() includes 'requires': list(self.requires) and 'conflicts_with': list(self.conflicts_with).",
        },
        "edge_cases": [
            "requires='b' as bare string vs requires=['b', 'c'] as list",
            "Option with default='foo' not passed on CLI does not satisfy requires",
            "Option populated via envvar='MY_VAR' satisfies requires and triggers conflicts_with",
            "--help works even if options have unsatisfied relationships or unknown checks skipped on eager exit",
            "Self-referential Option(['--a'], requires='a') raises ValueError at construction",
        ],
        "error_messages": [
            "Option {self.name!r} cannot reference itself in requires or conflicts_with.",
            "Unknown parameter {target!r} referenced by option {param.name!r}.",
            "Option '{opt}' cannot be used together with '{other}'.",
            "Option '{opt}' requires '{req}' to also be provided.",
        ],
    },
    "task_3": {
        "task_id": "task_3",
        "slug": "prompt_max_attempts",
        "title": "prompt(max_attempts=N)",
        "subsystem": "Interactive Prompts (click.termui)",
        "subsystem_key": "termui",
        "change_type": "bounded_retry_flow",
        "target_files": ["src/click/termui.py"],
        "public_names": [
            "max_attempts",
            "click.prompt",
            "click.termui.prompt",
        ],
        "requirements": {
            "R1": "click.prompt (and its typing overloads in src/click/termui.py) accepts max_attempts: int | None = None, defaulting to None (unbounded retries as before).",
            "R2": "If max_attempts is not None and (isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1), click.prompt immediately raises ValueError(\"'max_attempts' must be a positive integer or None.\") before reading input.",
            "R3": "When max_attempts=N (N >= 1), prompt() allows up to N total attempts; if the N-th attempt fails, it raises click.UsageError(f\"Maximum number of attempts ({max_attempts}) exceeded.\") instead of prompting an (N+1)-th time.",
            "R4": "Failed value conversion (value_proc raising UsageError) echoes 'Error: {message}' (respecting hide_input masking and err=err) and increments the failed-attempt count; on reaching max_attempts, raises UsageError after echoing that error line.",
            "R5": "When confirmation_prompt is enabled, a confirmation mismatch (value != value2) echoes 'Error: The two entered values do not match.' (with err=err) and increments the failed-attempt count; on reaching max_attempts, raises UsageError after echoing that mismatch error.",
            "R6": "When default is None and max_attempts is not None, entering an empty string '' at the main prompt counts as 1 failed attempt (raising UsageError once failed attempts reach max_attempts rather than looping forever).",
            "R7": "If valid input (and matching confirmation when confirmation_prompt is enabled) is supplied on any attempt k <= max_attempts (including k == max_attempts), prompt() returns the converted value.",
            "R8": "EOFError or KeyboardInterrupt prior to reaching max_attempts still raises click.Abort; inside a Click command run via CliRunner, exceeding max_attempts exits with code 2 and prints 'Error: Maximum number of attempts (N) exceeded.'.",
        },
        "edge_cases": [
            "max_attempts=0, max_attempts=-2, max_attempts=True, max_attempts=False all raise ValueError",
            "max_attempts=1 fails immediately on the first invalid input after printing Error: ...",
            "Succeeding on the exact N-th attempt returns the converted value",
            "Mix of 1 conversion error + 1 confirmation mismatch under max_attempts=2 raises UsageError",
        ],
        "error_messages": [
            "'max_attempts' must be a positive integer or None.",
            "Maximum number of attempts ({max_attempts}) exceeded.",
        ],
    },
    "task_4": {
        "task_id": "task_4",
        "slug": "option_help_groups",
        "title": "Named Help Option Sections (help_group=)",
        "subsystem": "Help Formatting (click.formatting)",
        "subsystem_key": "formatting",
        "change_type": "help_section_grouping",
        "target_files": ["src/click/formatting.py", "src/click/core.py"],
        "public_names": [
            "help_group",
            "write_grouped_dl",
            "click.Option",
            "click.option",
            "click.HelpFormatter",
        ],
        "requirements": {
            "R1": "click.Option.__init__ accepts help_group: str | None = None (forwarded from @click.option), stored as self.help_group; if help_group is a string that is empty or whitespace-only (not help_group.strip()), Option.__init__ raises ValueError(\"'help_group' must be a non-empty string or None.\").",
            "R2": "HelpFormatter.write_grouped_dl(self, sections: cabc.Sequence[tuple[str, cabc.Sequence[tuple[str, str]]]], col_max: int = 30, col_spacing: int = 2) -> None writes each non-empty (heading, rows) pair using with self.section(heading): self.write_dl(rows, col_max=col_max, col_spacing=col_spacing), skipping any section whose rows sequence is empty.",
            "R3": "Command.format_options(self, ctx, formatter) partitions visible non-Argument parameter help records by getattr(param, 'help_group', None): options with help_group is None go into 'Options', and options with a string help_group go into a section titled with that exact help_group string.",
            "R4": "Section rendering order in Command.format_options: 'Options' is rendered first (if non-empty), followed by named help_group sections in the order each group name is first encountered across self.get_params(ctx); within each section, options appear in declaration order.",
            "R5": "Hidden options (hidden=True, where get_help_record(ctx) is None) are excluded; if every option in a named help_group is hidden, that group's heading does not appear in --help.",
            "R6": "If 'Options' has zero visible records (e.g. add_help_option=False and all visible options specify a help_group), the 'Options' heading is omitted and only the non-empty named group sections are written.",
            "R7": "Works seamlessly on click.Group: ungrouped options render under 'Options', named option groups render next, and subcommands render under 'Commands' afterward.",
            "R8": "Option.to_info_dict() includes 'help_group': self.help_group.",
        },
        "edge_cases": [
            "help_group='' or help_group='   ' raises ValueError",
            "Multiple non-contiguous options sharing help_group='Network' merge into one 'Network:' section at first-seen position",
            "Group with all hidden=True options omits section header",
            "add_help_option=False with only grouped options omits 'Options:' header",
        ],
        "error_messages": [
            "'help_group' must be a non-empty string or None.",
        ],
    },
    "task_5": {
        "task_id": "task_5",
        "slug": "testing_result_json",
        "title": "CliRunner Result.json() Helper",
        "subsystem": "Testing Utilities (click.testing)",
        "subsystem_key": "testing",
        "change_type": "testing_helper_api",
        "target_files": ["src/click/testing.py"],
        "public_names": [
            "json",
            "click.testing.Result",
            "click.testing.Result.json",
        ],
        "requirements": {
            "R1": "click.testing.Result defines a method json(self, **kwargs: t.Any) -> t.Any.",
            "R2": "Result.json(**kwargs) parses JSON strictly from self.stdout (never self.stderr or mixed self.output), so stderr log output written with click.echo(..., err=True) does not interfere with stdout JSON decoding.",
            "R3": "Supports all standard top-level JSON types (object/dict, array/list, string, int, float, bool, null/None) and returns the decoded Python value.",
            "R4": "Forwards any keyword arguments **kwargs (such as parse_float, parse_int, object_hook) directly to json.loads(self.stdout, **kwargs).",
            "R5": "When self.stdout is empty or contains only whitespace (not self.stdout.strip()), Result.json() raises ValueError(\"Cannot decode JSON from empty stdout.\").",
            "R6": "When self.stdout is non-empty and not valid JSON, json.loads raises json.JSONDecodeError (a ValueError subclass), propagated unmodified.",
            "R7": "Result.json() decodes self.stdout even when self.exit_code != 0 (supporting CLI commands that emit JSON error bodies on non-zero exit).",
            "R8": "Decodes non-ASCII UTF-8 characters via self.stdout using self.runner.charset.",
        },
        "edge_cases": [
            "stdout='' or stdout='  \\n\\t ' raises ValueError('Cannot decode JSON from empty stdout.')",
            "stdout='null' returns None (must NOT be confused with empty stdout)",
            "stdout='false' returns False and stdout='0' returns 0",
            "stderr='warning: something\\n' alongside stdout='{\"ok\": true}\\n' returns {'ok': True}",
            "exit_code=1 with stdout='{\"error\": \"bad\"}' returns {'error': 'bad'}",
        ],
        "error_messages": [
            "Cannot decode JSON from empty stdout.",
        ],
    },
}


def main() -> None:
    repo = ROOT / "click"
    baseline = SM.verify_baseline(repo, "8.5.0")
    mined = SM.mine_seams_and_blacklist(repo, baseline["commit"])
    slots = {s["task_id"]: s for s in SS.sample_slots(mined, 5)}
    client = L.CassetteClient(ROOT / "cassettes", replay=False, model="gemini-4-carbon", root=ROOT)

    for tid, contract in CONTRACTS.items():
        slot = slots[tid]
        seam_info = next((s for s in mined["seams"] if s["subsystem"] == slot["subsystem_key"]), {})
        c_sys, c_usr = PR.contract_prompt(
            slot, mined["upstream_blacklist"], json.dumps(seam_info, indent=2)
        )
        client.record_entry(
            task_id=tid,
            stage="04_contract",
            model="gemini-4-carbon",
            system_prompt=c_sys,
            user_prompt=c_usr,
            response_text=json.dumps(contract, indent=2),
            parsed=contract,
        )
        print(f"Recorded {tid}/04_contract.json")


if __name__ == "__main__":
    main()
