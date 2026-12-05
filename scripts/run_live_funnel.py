#!/usr/bin/env python3
"""G1: Live End-to-End Feature Ideation & Task Factory Funnel (`outputs_factory/`).

Runs Stage 03b Feature Ideator (proposing >=15 candidates via live Gemini API, recorded
as SHA-256 cassettes under `cassettes_factory/`), applies deterministic filters
(schema, upstream collision vs origin/main & 8.5.1, symbol Jaccard dedup, pairwise-disjoint
subsystem x change_type ranking), and executes the full live SpecForge pipeline
(Stages 04-08 with 1 automated repair pass) on the top N selected candidates.

Writes `outputs_factory/reports/funnel.json` with full candidate-level rejection reasons,
token/call counts, and truthful measured yield rate.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from specforge import gauntlet as G
from specforge import ideator as ID
from specforge import llm as L
from specforge import packager as P
from specforge import prompts as PR
from specforge import seam_miner as SM
from specforge import validate as V
import run_live_slot as RLS

COMMIT = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"


def _forge_single_ideated_slot(
    slot: dict[str, Any],
    mined: dict[str, Any],
    client: L.CassetteClient,
    out_root: Path,
    repo_dir: Path,
    base_commit: str,
) -> dict[str, Any]:
    tid = slot["task_id"]
    stage_dir = out_root / ".staging" / tid
    stage_dir.mkdir(parents=True, exist_ok=True)
    res: dict[str, Any] = {
        "task_id": tid,
        "slug": slot["slug"],
        "title": slot["title"],
        "subsystem_key": slot["subsystem_key"],
        "change_type": slot["change_type"],
        "contract_valid": False,
        "packaged": False,
        "gauntlet_pass": False,
        "rejection_stage": None,
        "rejection_reason": None,
        "repairs_attempted": 0,
    }

    # Stage 04: Contract
    seam_info = next((s for s in mined["seams"] if s["subsystem"] == slot["subsystem_key"]), {})
    c_sys, c_usr = PR.contract_prompt(slot, mined["upstream_blacklist"], json.dumps(seam_info, indent=2)[:8000])
    try:
        c_rec = client.complete(
            task_id=tid,
            stage="04_contract",
            system_prompt=c_sys,
            user_prompt=c_usr,
            json_mode=True,
            temperature=0.2,
        )
        contract = c_rec.get("parsed") or L._parse_json_response(c_rec["response_text"])
        if not isinstance(contract, dict) or not contract.get("requirements") or not contract.get("public_names"):
            raise ValueError("Contract missing requirements or public_names")
        contract["task_id"] = tid
        contract["slug"] = slot["slug"]
        contract.setdefault("title", slot["title"])
        contract.setdefault("subsystem", slot["subsystem"])
        contract.setdefault("subsystem_key", slot["subsystem_key"])
        contract.setdefault("change_type", slot["change_type"])
        contract["target_files"] = [
            f for f in (contract.get("target_files") or slot["target_files"])
            if isinstance(f, str) and f.startswith("src/click/") and f.endswith(".py")
        ] or slot["target_files"]
        (stage_dir / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        res["contract_valid"] = True
    except Exception as exc:
        res["rejection_stage"] = "contract_valid"
        res["rejection_reason"] = f"Stage 04 contract error: {str(exc)[:180]}"
        return res

    # Read base snippets
    tmp_base = Path(tempfile.mkdtemp(prefix=f"sf_fbase_{tid}_"))
    try:
        base_tree = V.checkout(base_commit, tmp_base / "base", repo_dir=repo_dir)
        snippets = RLS._read_target_excerpts(base_tree, contract["target_files"])
    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)

    # Stage 05a: Solution (edit-JSON format for reliable git diff, with 1 retry on parse/target miss)
    files_blob = "\n\n".join(f"### {k}\n```python\n{v[:24000]}\n```" for k, v in snippets.items())
    s_sys = (
        "You are Stage 05a (Isolated Reference Solution Generator) of SpecForge for pallets/click@8.5.0. "
        "Emit ONLY valid JSON with key `edits`: a list of objects "
        '{"path": "src/click/...", "target": "<exact existing snippet from base>", "replacement": "<new snippet>"}. '
        "Keep each `target` short (5-15 exact contiguous lines from the excerpt below). "
        "Never touch tests/, never use network imports, and avoid adding new top-level imports in __init__.py."
    )
    s_usr = f"## Feature Contract\n```json\n{json.dumps(contract, indent=2)}\n```\n\n## Base Source Excerpts\n{files_blob}"
    s_rec = None
    diff_txt = ""
    last_s_err = ""
    for s_try in range(2):
        try:
            usr_now = s_usr if s_try == 0 else f"## Previous Edit Error\n{last_s_err}\n\n{s_usr}"
            s_rec = client.complete(
                task_id=tid,
                stage="05a_solution" if s_try == 0 else "05a_solution_retry",
                system_prompt=s_sys,
                user_prompt=usr_now,
                json_mode=True,
                temperature=0.1,
            )
            diff_txt, err = RLS._apply_edits_to_git_diff(repo_dir, base_commit, s_rec["response_text"])
            if err or not diff_txt.strip():
                last_s_err = f"Solution diff error: {err}"
                continue
            (stage_dir / "solution.patch").write_text(diff_txt)
            last_s_err = ""
            break
        except Exception as exc:
            last_s_err = str(exc)
    if last_s_err or s_rec is None:
        res["rejection_stage"] = "packaged"
        res["rejection_reason"] = f"Stage 05a solution failed: {last_s_err[:180]}"
        return res

    # Stage 05b: Tests
    t_sys, t_usr = PR.tests_prompt(contract)
    try:
        t_rec = client.complete(task_id=tid, stage="05b_tests", system_prompt=t_sys, user_prompt=t_usr, temperature=0.1)
        test_txt = RLS._strip_fences(t_rec["response_text"], "python")
        compile(test_txt, "test_feature.py", "exec")
        (stage_dir / "test_feature.py").write_text(test_txt)
    except Exception as exc:
        res["rejection_stage"] = "packaged"
        res["rejection_reason"] = f"Stage 05b tests failed: {str(exc)[:180]}"
        return res

    # Stage 06: Instruction
    i_sys, i_usr = PR.instruction_prompt(contract)
    try:
        i_rec = client.complete(task_id=tid, stage="06_instruction", system_prompt=i_sys, user_prompt=i_usr, temperature=0.1)
        instr_txt = i_rec["response_text"].strip() + "\n"
        (stage_dir / "instruction.md").write_text(instr_txt)
        (stage_dir / "reports").mkdir(exist_ok=True)
        (stage_dir / "reports" / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        g2c_pre = G.g2c_behavioral_spec(stage_dir)
        if not g2c_pre["pass"]:
            rep_sys = (
                "You are Stage 06b (G2c Behavioral-Spec Rewriter). Rewrite instruction.md strictly at the "
                "behavioral level (inputs -> observable outputs), removing ALL flagged implementation expressions "
                "while preserving every public signature, parameter name, edge case, and exact error string."
            )
            rep_usr = f"## Flagged\n{json.dumps(g2c_pre['flagged_implementation_spans'], indent=2)}\n\n## Original\n{instr_txt}"
            i_rec = client.complete(task_id=tid, stage="06b_g2c_repair", system_prompt=rep_sys, user_prompt=rep_usr, role="REPAIR", temperature=0.1)
            instr_txt = i_rec["response_text"].strip() + "\n"
            (stage_dir / "instruction.md").write_text(instr_txt)
    except Exception as exc:
        res["rejection_stage"] = "packaged"
        res["rejection_reason"] = f"Stage 06 instruction failed: {str(exc)[:180]}"
        return res

    # Stage 07: Package (with 1 repair attempt — routes to test repair if non-F2P, else solution repair)
    task_out = out_root / tid
    models_used = sorted({c_rec["model"], s_rec["model"], t_rec["model"], i_rec["model"]})
    pkg_ok = False
    last_pkg_err = ""
    for attempt in range(2):
        try:
            P.package_task(stage_dir, task_out, base_commit=base_commit, models=models_used, repo_dir=repo_dir)
            pkg_ok = True
            break
        except Exception as exc:
            last_pkg_err = str(exc)
            if attempt == 0:
                res["repairs_attempted"] += 1
                if "unexpectedly passed at unpatched base" in last_pkg_err:
                    rep_sys = (
                        "You are SpecForge Repair Agent. The listed tests unexpectedly PASSED on the unpatched "
                        "Click 8.5.0 base (not F2P). Rewrite `test_feature.py` so EVERY test fails on unpatched "
                        "base and passes only with the new feature. Keep `# Rk` tags and import `click` inside "
                        "test bodies. Return ONLY Python code inside ```python."
                    )
                    rep_usr = (
                        f"## Non-F2P Error\n{last_pkg_err[-1200:]}\n\n"
                        f"## Contract\n{json.dumps(contract, indent=2)}\n\n"
                        f"## Current test_feature.py\n```python\n{(stage_dir / 'test_feature.py').read_text()}\n```"
                    )
                    try:
                        r_rec = client.complete(
                            task_id=tid,
                            stage="repair_07_tests",
                            system_prompt=rep_sys,
                            user_prompt=rep_usr,
                            temperature=0.1,
                            role="REPAIR",
                        )
                        t2 = RLS._strip_fences(r_rec["response_text"], "python")
                        compile(t2, "test_feature.py", "exec")
                        (stage_dir / "test_feature.py").write_text(t2)
                    except Exception:
                        break
                else:
                    rep_sys = (
                        "You are SpecForge Repair Agent. Fix the reference solution patch so all F2P and P2P tests pass. "
                        "Emit ONLY valid JSON with key `edits` (list of {path, target, replacement} against base Click 8.5.0)."
                    )
                    rep_usr = (
                        f"## Failure\n{last_pkg_err[-1500:]}\n\n"
                        f"## Contract\n{json.dumps(contract, indent=2)}\n\n"
                        f"## Base Source Excerpts\n{files_blob[:16000]}"
                    )
                    try:
                        r_rec = client.complete(
                            task_id=tid,
                            stage="repair_07_solution",
                            system_prompt=rep_sys,
                            user_prompt=rep_usr,
                            json_mode=True,
                            temperature=0.1,
                            role="REPAIR",
                        )
                        diff2, err2 = RLS._apply_edits_to_git_diff(repo_dir, base_commit, r_rec["response_text"])
                        if not err2 and diff2.strip():
                            (stage_dir / "solution.patch").write_text(diff2)
                    except Exception:
                        break
    if not pkg_ok:
        res["rejection_stage"] = "packaged"
        res["rejection_reason"] = f"Stage 07 packager failed: {last_pkg_err[:220]}"
        return res
    res["packaged"] = True

    # Stage 08a: Blind Solvers A & B (from instruction.md ONLY)
    tmp_bs = Path(tempfile.mkdtemp(prefix=f"sf_fbs_{tid}_"))
    try:
        solver_patches: dict[str, tuple[str, Path]] = {}
        bs_sys = (
            "You are an independent coding solver implementing a feature in `pallets/click` 8.5.0 "
            "from ONLY instruction.md. Emit ONLY valid JSON with key `edits`: "
            '[{"path": "src/click/...", "target": "<exact base snippet>", "replacement": "<new snippet>"}].'
        )
        bs_usr = f"## instruction.md\n{instr_txt}\n\n## Base Source Excerpts\n{files_blob[:16000]}"
        for s_key, s_label, s_role in (
            ("08_blind_solver_a", "solver_a", "BLIND_SOLVER_A"),
            ("08_blind_solver_b", "solver_b", "BLIND_SOLVER_B"),
        ):
            bs_rec = client.complete(
                task_id=tid,
                stage=s_key,
                system_prompt=bs_sys,
                user_prompt=bs_usr,
                json_mode=True,
                temperature=0.1,
                role=s_role,
            )
            pfile = tmp_bs / f"{s_label}.patch"
            bs_diff, _ = RLS._apply_edits_to_git_diff(repo_dir, base_commit, bs_rec["response_text"])
            pfile.write_text(bs_diff or "")
            solver_patches[s_label] = (bs_rec["model"], pfile)
        G.evaluate_blind_solvers(task_out, solver_patches, repo_dir=repo_dir)
    finally:
        shutil.rmtree(tmp_bs, ignore_errors=True)

    # Stage 08b: Full Gauntlet
    gauntlet = G.run_gauntlet(task_out, repo_dir=repo_dir)
    failed_gates = [gk for gk, gv in gauntlet["gates"].items() if not gv["pass"]]
    res["gauntlet_gates"] = {gk: gv["pass"] for gk, gv in gauntlet["gates"].items()}
    res["g4_kill_pct"] = gauntlet["gates"]["G4"]["kill_pct"]
    res["gauntlet_pass"] = bool(gauntlet["all_passed"])
    if not res["gauntlet_pass"]:
        res["rejection_stage"] = "gauntlet_pass"
        res["rejection_reason"] = f"Failed gauntlet gate(s): {', '.join(failed_gates)}"
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Run live G1 Feature Ideator + Factory Funnel.")
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--propose", type=int, default=18)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--out", default=str(ROOT / "outputs_factory"))
    ap.add_argument("--cassettes", default=str(ROOT / "cassettes_factory"))
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--delay", type=float, default=3.0, help="Polite inter-slot delay (seconds) to avoid RPM throttling")
    args = ap.parse_args()

    L.load_dotenv_clean(ROOT)
    # Route roles to verified live Gemini models via env vars (overridable by caller)
    os.environ.setdefault("SPECFORGE_IDEATOR_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_IDEATOR_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_GENERATOR_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_GENERATOR_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_REPAIR_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_REPAIR_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_B_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_B_MODEL", "gemini-3.5-flash-lite")

    out_root = Path(args.out).resolve()
    cassettes_dir = Path(args.cassettes).resolve()
    (out_root / "reports").mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    mined = SM.mine_seams_and_blacklist(V.CLICK, COMMIT)
    client = L.CassetteClient(cassettes_dir, replay=args.replay, model="gemini-3.5-flash", root=ROOT, max_calls=60, max_tokens=800_000)

    print(f"[funnel] Stage 03b: Ideating {args.propose} candidates (seed={args.seed}, replay={args.replay}) ...", flush=True)
    selected, funnel = ID.ideate_slots(
        mined,
        client,
        V.CLICK,
        COMMIT,
        n=args.n,
        propose_count=args.propose,
        seed=args.seed,
    )
    print(f"[funnel] Deterministic filter counts: {funnel['counts']}", flush=True)

    forge_results: list[dict[str, Any]] = []
    for idx_s, slot in enumerate(selected):
        if idx_s > 0 and not args.replay and args.delay > 0:
            time.sleep(args.delay)
        print(f"\n[funnel] Forging {slot['task_id']}: {slot['title']} ({slot['subsystem_key']} x {slot['change_type']}) ...", flush=True)
        fr = _forge_single_ideated_slot(slot, mined, client, out_root, V.CLICK, COMMIT)
        forge_results.append(fr)
        print(
            f"  -> contract={fr['contract_valid']} packaged={fr['packaged']} gauntlet={fr['gauntlet_pass']} "
            f"reason={fr['rejection_reason']}",
            flush=True,
        )

    # Merge forge outcomes back into funnel report
    by_slug = {r["slug"]: r for r in forge_results}
    for c in funnel["candidates"]:
        fr = by_slug.get(c["slug"])
        if fr:
            if fr["gauntlet_pass"]:
                c["status"] = "final_pass"
            else:
                c["status"] = "rejected"
                c["rejection_stage"] = fr["rejection_stage"]
                c["rejection_reason"] = fr["rejection_reason"]

    funnel["counts"]["contract_valid"] = sum(1 for r in forge_results if r["contract_valid"])
    funnel["counts"]["packaged"] = sum(1 for r in forge_results if r["packaged"])
    funnel["counts"]["gauntlet_pass"] = sum(1 for r in forge_results if r["gauntlet_pass"])
    funnel["counts"]["final"] = funnel["counts"]["gauntlet_pass"]
    funnel["yield_rate_of_selected"] = round(
        funnel["counts"]["final"] / max(1, funnel["counts"]["orthogonal_selected"]), 4
    )
    funnel["forge_results"] = forge_results
    funnel["llm_stats"] = client.stats
    funnel["elapsed_seconds"] = round(time.time() - t0, 1)
    funnel["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    funnel["mode"] = "replay" if args.replay else "live_gemini_api"

    dest = out_root / "reports" / "funnel.json"
    dest.write_text(json.dumps(funnel, indent=2) + "\n")
    print(f"\n[funnel] Wrote {dest}")
    print(f"[funnel] Summary counts: {json.dumps(funnel['counts'])}")
    print(f"[funnel] LLM stats: calls={client.stats['calls']}, total_tokens={client.stats['total_tokens']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
