"""Unit tests for Stage 03b Feature Ideator deterministic filters & funnel report."""
from __future__ import annotations

from specforge import ideator as ID
from specforge import seam_miner as SM
from specforge import validate as V

PINNED = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"


def test_ideator_deterministic_filters_and_funnel():
    mined = SM.mine_seams_and_blacklist(V.CLICK, PINNED)
    raw = [
        # 1. Invalid target file -> rejected at schema_valid
        {
            "title": "Bad File Feature",
            "slug": "bad_file_feature",
            "subsystem_key": "core",
            "change_type": "declarative_validation",
            "public_names": ["FakeThing"],
            "target_files": ["src/click/nonexistent_module.py"],
            "expected_difficulty": "Hard",
            "seed_brief": "Touches nonexistent file.",
        },
        # 2. Upstream blacklist hit -> rejected at upstream_clean
        {
            "title": "Custom Version Option",
            "slug": "custom_version_opt",
            "subsystem_key": "decorators",
            "change_type": "declarative_validation",
            "public_names": ["custom_version_option"],
            "target_files": ["src/click/decorators.py"],
            "expected_difficulty": "Medium",
            "seed_brief": "Add custom_version_option decorator.",
        },
        # 3. Baseline symbol collision -> rejected at upstream_clean
        {
            "title": "Another Duration Type",
            "slug": "duration_type_dup",
            "subsystem_key": "types",
            "change_type": "new_param_type",
            "public_names": ["DurationParamType"],
            "target_files": ["src/click/types.py"],
            "expected_difficulty": "Medium",
            "seed_brief": "Parse durations.",
        },
        # 4. Valid Hard candidate A
        {
            "title": "Config File Parameter Source",
            "slug": "config_file_param_source",
            "subsystem_key": "core",
            "change_type": "precedence_state_semantics",
            "public_names": ["ParameterSource.CONFIG_FILE", "config_map"],
            "target_files": ["src/click/core.py", "src/click/decorators.py"],
            "interaction_points": ["Context.default_map", "ParameterSource"],
            "expected_difficulty": "Hard",
            "seed_brief": "Add CONFIG_FILE ParameterSource with precedence between ENVIRONMENT and DEFAULT_MAP.",
        },
        # 5. Duplicate of #4 -> rejected at deduped
        {
            "title": "Config File Parameter Source Variant",
            "slug": "config_file_param_source_v2",
            "subsystem_key": "utils",
            "change_type": "cross_module_integration",
            "public_names": ["ParameterSource.CONFIG_FILE", "config_map"],
            "target_files": ["src/click/core.py"],
            "expected_difficulty": "Medium",
            "seed_brief": "Duplicate config file parameter source.",
        },
        # 6. Valid Medium candidate B (disjoint subsystem + change_type)
        {
            "title": "Subcommand Typo Suggestions",
            "slug": "group_typo_suggestions",
            "subsystem_key": "exceptions",
            "change_type": "error_diagnostics",
            "public_names": ["suggest_commands", "suggestion_cutoff"],
            "target_files": ["src/click/core.py", "src/click/exceptions.py"],
            "interaction_points": ["Group.resolve_command", "NoSuchOption"],
            "expected_difficulty": "Medium",
            "seed_brief": "Add did-you-mean subcommand suggestions on unknown command.",
        },
        # 7. Same subsystem_key as #4 -> rejected at orthogonal_selected
        {
            "title": "Command Result Collector",
            "slug": "chain_result_collector",
            "subsystem_key": "core",
            "change_type": "command_dispatch",
            "public_names": ["collect_chain_results"],
            "target_files": ["src/click/core.py"],
            "expected_difficulty": "Medium",
            "seed_brief": "Collect chained subcommand results with structured error policy.",
        },
    ]

    selected, funnel = ID.filter_and_select_candidates(raw, mined, V.CLICK, PINNED, n=5)
    assert funnel["counts"]["proposed"] == 7
    assert funnel["counts"]["schema_valid"] == 6
    assert funnel["counts"]["upstream_clean"] == 4
    assert funnel["counts"]["deduped"] == 3
    assert funnel["counts"]["orthogonal_selected"] == 2
    assert [s["slug"] for s in selected] == ["config_file_param_source", "group_typo_suggestions"]
    # Every rejected candidate has a documented rejection_stage and rejection_reason
    rejected = [c for c in funnel["candidates"] if c["status"] == "rejected"]
    assert len(rejected) == 5
    for r in rejected:
        assert r["rejection_stage"]
        assert r["rejection_reason"]
