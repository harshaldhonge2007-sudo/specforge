"""Isolated Stage Prompt Templates for SpecForge (Stages 04, 05, 06, G5, G6)."""
from __future__ import annotations

import json
from typing import Any


def contract_prompt(slot: dict[str, Any], blacklist: dict[str, Any], seam_excerpt: str) -> tuple[str, str]:
    sys_p = (
        "You are Stage 04 (Contract Architect) of SpecForge. "
        "Emit ONLY valid JSON specifying a crisp, unambiguous Feature Contract for pallets/click 8.5.0. "
        "Every public identifier, parameter name, return value, edge case, and exact error message template "
        "must be pinned so independent solution, test, and instruction generators cannot drift."
    )
    usr_p = (
        f"## Sampled Slot\n{json.dumps(slot, indent=2)}\n\n"
        f"## Upstream Blacklist (off-limits)\n{json.dumps(blacklist['banned_features'], indent=2)}\n\n"
        f"## Target Seam Context\n{seam_excerpt}\n\n"
        "Emit JSON with keys: task_id, slug, title, subsystem, change_type, target_files, "
        "public_names (list[str]), requirements (dict R1..R8), edge_cases (list[str]), error_messages (list[str])."
    )
    return sys_p, usr_p


def solution_prompt(contract: dict[str, Any], file_snippets: dict[str, str]) -> tuple[str, str]:
    sys_p = (
        "You are Stage 05a (Isolated Reference Solution Generator) of SpecForge. "
        "You see ONLY the Feature Contract and target base files from pallets/click@8.5.0. "
        "You have ZERO visibility into tests or instruction.md. "
        "Produce a clean, idiomatic unified git diff (`diff --git a/... b/...`) against `src/click/` ONLY. "
        "Never touch `tests/`, never perform network calls, and emit zero deprecation/runtime warnings."
    )
    files_blob = "\n\n".join(f"### {k}\n```python\n{v}\n```" for k, v in file_snippets.items())
    usr_p = f"## Feature Contract\n```json\n{json.dumps(contract, indent=2)}\n```\n\n## Base Source Excerpts\n{files_blob}"
    return sys_p, usr_p


def tests_prompt(contract: dict[str, Any]) -> tuple[str, str]:
    sys_p = (
        "You are Stage 05b (Isolated F2P Test Suite Generator) of SpecForge. "
        "You see ONLY the Feature Contract (ZERO visibility into solution.patch). "
        "Write `test_feature.py` using pytest. Rules:\n"
        "1. Import `click` INSIDE each test function body so pytest collection succeeds at the unpatched baseline.\n"
        "2. Tag every test function definition line with `# R1`, `# R2`, ... covering EVERY requirement in `contract.requirements`.\n"
        "3. Test ONLY public names and error strings declared in the contract — zero hidden identifiers.\n"
        "4. Emit zero warnings (`filterwarnings = ['error']` is active in Click)."
    )
    usr_p = f"## Feature Contract\n```json\n{json.dumps(contract, indent=2)}\n```"
    return sys_p, usr_p


def instruction_prompt(contract: dict[str, Any]) -> tuple[str, str]:
    sys_p = (
        "You are Stage 06 (Leak-Safe Instruction Writer) of SpecForge. "
        "You see ONLY the Feature Contract JSON (ZERO visibility into solution.patch or test_feature.py). "
        "Write `instruction.md` for an autonomous coding agent working on `pallets/click` 8.5.0. "
        "Include EVERY public class/function/parameter/method name, exact behavioural requirement, edge case, "
        "and exact error message format from the contract, without leaking reference implementation structure."
    )
    usr_p = f"## Feature Contract\n```json\n{json.dumps(contract, indent=2)}\n```"
    return sys_p, usr_p


def blind_solver_prompt(instruction_md: str) -> str:
    return (
        "You are an independent Blind Solver evaluating a coding benchmark task on `pallets/click` (tag 8.5.0).\n"
        "You are ONLY permitted to read the task specification below and the clean Click 8.5.0 source files.\n"
        "Do NOT inspect any parent directories, staging folders, contracts, or hidden test files.\n"
        "Implement the requested feature cleanly in `src/click/` and return a unified git diff.\n\n"
        "--- BEGIN instruction.md ---\n"
        f"{instruction_md}\n"
        "--- END instruction.md ---\n"
    )
