"""G2: Complexity Amplifier Stage.

When Gate G7 classifies a task as `Easy` (pass@1 > 0.90), proposes an additional
interacting requirement (cross-module integration, precedence rules, Context/default_map/
envvar/help/to_info_dict/shell-completion interaction, or backwards-compat constraints),
regenerates the contract, solution, tests, and behavioral instruction.md, and re-runs
the full gauntlet (`G0-G6 + G2b + G2c`) plus independent second-implementation check
and Gate G7 difficulty calibration. Max 2 escalation rounds.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import difficulty as DIFF
from . import gauntlet as G
from . import llm as L
from . import packager as P
from . import prompts as PR
from . import validate as V


def amplifier_contract_prompt(
    base_contract: dict[str, Any],
    base_patch: str,
    round_num: int,
    extra_guidance: str = "",
) -> tuple[str, str]:
    sys_p = (
        "You are SpecForge's Complexity Amplifier (G2). Your job is to escalate an Easy Click 8.5.0 "
        "task into a realistic Medium-to-Hard engineering task WITHOUT adding ambiguity or bloat. "
        "Add 1-2 tightly interacting requirements that force reading existing Click code across >=2 "
        "files or subsystems (e.g., ParameterSource precedence, Context/default_map/envvar interaction, "
        "help formatting, to_info_dict() serialization, shell completion, or structured error diagnostics). "
        "Keep ALL public names, edge cases, and exact error strings pinned in strict JSON."
    )
    usr_p = (
        f"## Escalation Round: {round_num}\n"
        f"{extra_guidance}\n\n"
        f"## Current Easy Contract\n```json\n{json.dumps(base_contract, indent=2)}\n```\n\n"
        f"## Current Patch Size ({len(base_patch.splitlines())} lines)\n"
        "Emit ONLY valid JSON with keys: task_id, slug, title, subsystem, subsystem_key, change_type, "
        "target_files (list of >=2 `src/click/*.py` files), public_names (list[str]), "
        "requirements (dict R1..R10), edge_cases (list[str]), error_messages (list[str]), "
        "amplification_summary (1-sentence summary of the interacting requirement added)."
    )
    return sys_p, usr_p


def amplify_task(
    source_task_dir: Path,
    out_task_dir: Path,
    client: L.CassetteClient,
    *,
    base_commit: str,
    repo_dir: Path = V.CLICK,
    max_rounds: int = 2,
    extra_guidance: str = "",
) -> dict[str, Any]:
    """Run up to `max_rounds` complexity amplification rounds on `source_task_dir`."""
    sys.path.insert(0, str(V.ROOT / "scripts"))
    import run_live_slot as RLS

    base_contract = json.loads((source_task_dir / "reports" / "contract.json").read_text())
    base_patch = (source_task_dir / "solution" / "solution.patch").read_text()
    tid = f"{source_task_dir.name}_amplified"

    rounds_log: list[dict[str, Any]] = []
    best_result: dict[str, Any] | None = None

    for rnd in range(1, max_rounds + 1):
        stage_dir = out_task_dir.parent / ".staging_amp" / f"{tid}_r{rnd}"
        if stage_dir.exists():
            shutil.rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
        rlog: dict[str, Any] = {"round": rnd, "packaged": False, "gauntlet_pass": False}

        # 1. Amplified Contract
        c_sys, c_usr = amplifier_contract_prompt(base_contract, base_patch, rnd, extra_guidance=extra_guidance)
        c_rec = client.complete(
            task_id=tid,
            stage=f"amp_r{rnd}_04_contract",
            system_prompt=c_sys,
            user_prompt=c_usr,
            json_mode=True,
            temperature=0.2,
        )
        contract = c_rec.get("parsed") or L._parse_json_response(c_rec["response_text"])
        contract["task_id"] = tid
        contract.setdefault("slug", base_contract["slug"] + "_amp")
        contract["target_files"] = [
            f for f in contract.get("target_files", base_contract["target_files"])
            if isinstance(f, str) and f.startswith("src/click/") and f.endswith(".py")
        ]
        (stage_dir / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        rlog["amplification_summary"] = contract.get("amplification_summary", "")
        rlog["target_files"] = contract["target_files"]

        # Read base snippets
        tmp_b = Path(tempfile.mkdtemp(prefix="sf_amp_base_"))
        try:
            bt = V.checkout(base_commit, tmp_b / "b", repo_dir=repo_dir)
            snippets = RLS._read_target_excerpts(bt, contract["target_files"])
        finally:
            shutil.rmtree(tmp_b, ignore_errors=True)
        files_blob = "\n\n".join(f"### {k}\n```python\n{v[:14000]}\n```" for k, v in snippets.items())

        # 2. Solution (edit-JSON)
        s_sys = (
            "You are Stage 05a (Reference Solution Generator) for pallets/click@8.5.0. "
            "Emit ONLY valid JSON with key `edits`: a list of "
            '{"path": "src/click/...", "target": "<exact existing snippet>", "replacement": "<new snippet>"}. '
            "Touch src/click/ ONLY, emit zero warnings, and preserve all existing Click P2P behavior."
        )
        s_usr = f"## Feature Contract\n```json\n{json.dumps(contract, indent=2)}\n```\n\n## Base Source Excerpts\n{files_blob}"
        s_rec = client.complete(task_id=tid, stage=f"amp_r{rnd}_05a_solution", system_prompt=s_sys, user_prompt=s_usr, json_mode=True, temperature=0.1)
        diff_txt, err = RLS._apply_edits_to_git_diff(repo_dir, base_commit, s_rec["response_text"])
        if err or not diff_txt.strip():
            rlog["error"] = f"05a_solution failed: {err}"
            rounds_log.append(rlog)
            continue
        (stage_dir / "solution.patch").write_text(diff_txt)

        # 3. Tests
        t_sys, t_usr = PR.tests_prompt(contract)
        t_rec = client.complete(task_id=tid, stage=f"amp_r{rnd}_05b_tests", system_prompt=t_sys, user_prompt=t_usr, temperature=0.1)
        test_txt = RLS._strip_fences(t_rec["response_text"], "python")
        try:
            compile(test_txt, "test_feature.py", "exec")
        except SyntaxError as exc:
            rlog["error"] = f"05b_tests syntax error: {exc}"
            rounds_log.append(rlog)
            continue
        (stage_dir / "test_feature.py").write_text(test_txt)

        # 4. Behavioral Instruction (with automated G2c behavioral repair if needed)
        i_sys, i_usr = PR.instruction_prompt(contract)
        i_sys += " Describe behavior (inputs -> observable outputs) ONLY; NEVER write internal call expressions like `json.loads(self.stdout, **kwargs)` or `not self.stdout.strip()`."
        i_rec = client.complete(task_id=tid, stage=f"amp_r{rnd}_06_instruction", system_prompt=i_sys, user_prompt=i_usr, temperature=0.1)
        instr_txt = i_rec["response_text"].strip() + "\n"
        (stage_dir / "instruction.md").write_text(instr_txt)
        (stage_dir / "reports").mkdir(exist_ok=True)
        (stage_dir / "reports" / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        g2c_pre = G.g2c_behavioral_spec(stage_dir)
        if not g2c_pre["pass"]:
            rep_sys = (
                "You are Stage 06b (G2c Behavioral-Spec Rewriter). Rewrite instruction.md strictly at the "
                "behavioral level (inputs -> observable outputs). Preserve every public API signature, "
                "parameter name, edge case, and verbatim error message, but remove ALL flagged internal "
                "implementation expressions. Return ONLY the rewritten Markdown."
            )
            rep_usr = (
                f"## Flagged Implementation Expressions (MUST REMOVE)\n{json.dumps(g2c_pre['flagged_implementation_spans'], indent=2)}\n\n"
                f"## Original instruction.md\n{instr_txt}"
            )
            i_rec = client.complete(task_id=tid, stage=f"amp_r{rnd}_06b_g2c_repair", system_prompt=rep_sys, user_prompt=rep_usr, role="REPAIR", temperature=0.1)
            instr_txt = i_rec["response_text"].strip() + "\n"
            (stage_dir / "instruction.md").write_text(instr_txt)

        # 5. Package (with 1 repair attempt)
        models_used = sorted({c_rec["model"], s_rec["model"], t_rec["model"], i_rec["model"]})
        pkg_ok = False
        last_err = ""
        for attempt in range(2):
            try:
                P.package_task(stage_dir, out_task_dir, base_commit=base_commit, models=models_used, repo_dir=repo_dir)
                pkg_ok = True
                break
            except Exception as exc:
                last_err = str(exc)
                if attempt == 0:
                    rep_sys = (
                        "You are SpecForge Repair Agent. Fix the reference solution patch so all F2P and P2P tests pass. "
                        "Emit ONLY valid JSON with key `edits`."
                    )
                    rep_usr = f"## Failure\n{last_err[-1500:]}\n\n## Contract\n{json.dumps(contract, indent=2)}\n\n## Base Source\n{files_blob[:15000]}"
                    r_rec = client.complete(task_id=tid, stage=f"amp_r{rnd}_repair", system_prompt=rep_sys, user_prompt=rep_usr, json_mode=True, temperature=0.1, role="REPAIR")
                    d2, e2 = RLS._apply_edits_to_git_diff(repo_dir, base_commit, r_rec["response_text"])
                    if not e2 and d2.strip():
                        (stage_dir / "solution.patch").write_text(d2)
        if not pkg_ok:
            rlog["error"] = f"packager failed: {last_err[:220]}"
            rounds_log.append(rlog)
            continue
        rlog["packaged"] = True

        # 6. Run Gate G7 Difficulty & Discrimination (k=3 x 2 models)
        g7 = DIFF.evaluate_difficulty_g7(
            out_task_dir,
            client,
            k=3,
            repo_dir=repo_dir,
            cassette_prefix=f"{tid}_r{rnd}",
        )
        rlog["G7"] = {
            "overall_pass_at_1": g7["overall_pass_at_1"],
            "tier": g7["tier"],
            "by_model": {m: {"passed": v["passed"], "k": v["k"], "pass_at_1": v["pass_at_1"]} for m, v in g7["by_model"].items()},
        }

        # Record G5 blind_solvers.json from G7's first trial of each model so run_gauntlet has G5
        solvers_summary = {}
        any_pass = False
        for idx_m, (mid, mdata) in enumerate(g7["by_model"].items()):
            tr0 = mdata["trials"][0]
            ok = tr0["passed"]
            any_pass = any_pass or ok
            solvers_summary[f"solver_{'a' if idx_m == 0 else 'b'}"] = {
                "model": mid,
                "applied": tr0["applied"],
                "reward": tr0["reward"],
                "classification": "pass" if ok else "solver_error",
            }
        (out_task_dir / "reports" / "blind_solvers.json").write_text(
            json.dumps({"gate": "G5", "solvers": solvers_summary, "shared_f2p_failures": [], "pass": any_pass}, indent=2) + "\n"
        )

        # 7. Run Full Gauntlet
        gauntlet = G.run_gauntlet(out_task_dir, repo_dir=repo_dir)
        rlog["gauntlet_gates"] = {gk: gv["pass"] for gk, gv in gauntlet["gates"].items()}
        rlog["gauntlet_pass"] = bool(gauntlet["all_passed"])
        rlog["added_lines"] = sum(
            1 for l in (out_task_dir / "solution" / "solution.patch").read_text().splitlines()
            if l.startswith("+") and not l.startswith("+++")
        )
        rounds_log.append(rlog)
        best_result = rlog

        if rlog["gauntlet_pass"] and g7["tier"] in ("Medium", "Hard"):
            break

    return {
        "source_task": source_task_dir.name,
        "amplified_task": tid,
        "rounds": rounds_log,
        "final": best_result,
    }
