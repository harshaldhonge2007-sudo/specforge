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


def sample_slots(mined: dict[str, Any], n: int = 5) -> list[dict[str, Any]]:
    """Select `n` orthogonal slots clearing the upstream blacklist and subsystem uniqueness."""
    banned = [b.lower() for b in mined["upstream_blacklist"]["banned_features"]]
    chosen: list[dict[str, Any]] = []
    seen_subsystems: set[str] = set()
    seen_change_types: set[str] = set()

    for slot in CANDIDATE_TAXONOMY:
        text = f"{slot['title']} {slot['seed_brief']}".lower()
        if any(b in text for b in banned):
            continue
        if slot["subsystem_key"] in seen_subsystems or slot["change_type"] in seen_change_types:
            continue
        seen_subsystems.add(slot["subsystem_key"])
        seen_change_types.add(slot["change_type"])
        chosen.append(slot)
        if len(chosen) == n:
            break

    if len(chosen) < n:
        raise RuntimeError(f"Could only sample {len(chosen)}/{n} orthogonal slots.")
    return chosen


def collision_check(slots: list[dict[str, Any]], mined: dict[str, Any]) -> dict[str, Any]:
    """Re-run slot collision check against the recorded origin/main freshness snapshot."""
    um = mined.get("upstream_main", {})
    verdicts = um.get("per_task_verdict", {})
    bad = [s["task_id"] for s in slots if verdicts.get(s["task_id"]) not in (None, "NO_HITS_ON_MAIN")]
    return {"upstream_main_recorded": um.get("recorded", False), "collisions": bad, "pass": not bad}
