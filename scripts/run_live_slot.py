#!/usr/bin/env python3
"""Run SpecForge live end-to-end slot generation, packaging, G0-G6 + G2b gauntlet,
automated gate-driven repair, and optional Harbor nop/oracle verification.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from specforge import gauntlet as G
from specforge import llm as L
from specforge import packager as P
from specforge import prompts as PR
from specforge import seam_miner as SM
from specforge import slot_sampler as SS
from specforge import validate as V

ROOT = Path(__file__).resolve().parent.parent
COMMIT = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"


def _strip_fences(raw: str, lang_hint: str = "") -> str:
    txt = raw.strip()
    if txt.startswith("```"):
        lines = txt.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        txt = "\n".join(lines).strip()
    return txt + ("\n" if txt else "")


def _read_target_excerpts(repo_dir: Path, target_files: list[str]) -> dict[str, str]:
    snippets: dict[str, str] = {}
    for rel in target_files:
        p = repo_dir / rel
        if p.is_file():
            txt = p.read_text()
            if len(txt) > 65000:
                lines = txt.splitlines()
                head = "\n".join(lines[:350])
                tail = "\n".join(lines[-350:])
                snippets[rel] = head + "\n\n# ... (middle omitted) ...\n\n" + tail
            else:
                snippets[rel] = txt
    return snippets


def _apply_edits_to_git_diff(
    repo_dir: Path,
    commit: str,
    raw_or_json: str,
) -> tuple[str, str | None]:
    """Turn either a search-and-replace JSON payload OR a unified diff into a valid git diff."""
    tmp = Path(tempfile.mkdtemp(prefix="sf_live_diff_"))
    try:
        tree = V.checkout(commit, tmp / "wt", repo_dir=repo_dir)
        if not (tree / ".git").exists():
            subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
            subprocess.run(["git", "config", "user.email", "specforge@local"], cwd=tree, check=True)
            subprocess.run(["git", "config", "user.name", "SpecForge"], cwd=tree, check=True)
            subprocess.run(["git", "add", "-A"], cwd=tree, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=tree, check=True)
        stripped = _strip_fences(raw_or_json).strip()
        try:
            payload = json.loads(stripped)
        except Exception:
            payload = None

        if isinstance(payload, dict) and isinstance(payload.get("edits"), list):
            for idx, ed in enumerate(payload["edits"]):
                rel = str(ed.get("path", "")).lstrip("/")
                if not rel.startswith("src/click/"):
                    return "", f"Illegal target path in edit[{idx}]: {rel}"
                fp = tree / rel
                if not fp.is_file():
                    return "", f"Target file not found: {rel}"
                content = fp.read_text()
                target = str(ed.get("target", ""))
                replacement = str(ed.get("replacement", ""))
                if not target:
                    if str(ed.get("append", "")):
                        fp.write_text(content.rstrip("\n") + "\n\n" + str(ed["append"]).lstrip("\n") + "\n")
                        continue
                    return "", f"Empty target in edit[{idx}] for {rel}"
                if target not in content:
                    return "", f"Target snippet not found in {rel} (edit[{idx}]): {target[:120]!r}"
                if content.count(target) > 1:
                    return "", f"Target snippet ambiguous ({content.count(target)} matches) in {rel}"
                fp.write_text(content.replace(target, replacement, 1))
            gd = subprocess.run(
                ["git", "diff"],
                cwd=tree,
                capture_output=True,
                text=True,
                check=True,
            )
            diff_txt = gd.stdout
            if not diff_txt.strip():
                return "", "Edits produced empty git diff"
            return diff_txt, None

        if "diff --git " in stripped:
            idx = stripped.index("diff --git ")
            diff_txt = stripped[idx:].strip() + "\n"
            pf = tmp / "cand.patch"
            pf.write_text(diff_txt)
            chk = subprocess.run(
                ["git", "apply", "--check", str(pf)],
                cwd=tree,
                capture_output=True,
                text=True,
            )
            if chk.returncode != 0:
                return "", f"git apply --check failed: {(chk.stdout + chk.stderr).strip()[:300]}"
            return diff_txt, None

        return "", "Response was neither valid JSON {edits:[...]} nor unified diff"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _solution_prompt_live(contract: dict[str, Any], file_snippets: dict[str, str]) -> tuple[str, str]:
    base_sys, base_usr = PR.solution_prompt(contract, file_snippets)
    sys_p = (
        base_sys
        + "\n\nOUTPUT FORMAT: Emit ONLY valid JSON of the form "
        '{"edits": [{"path": "src/click/...", "target": "<exact verbatim substring from file>", '
        '"replacement": "<updated code>"}]} (or empty target + "append" to append at EOF). '
        "Include enough surrounding lines in `target` so it matches uniquely once."
    )
    return sys_p, base_usr


def _blind_solver_prompt_live(instruction_md: str, target_files: list[str], repo_dir: Path) -> tuple[str, str]:
    snippets = _read_target_excerpts(repo_dir, target_files)
    files_blob = "\n\n".join(f"### {k}\n```python\n{v}\n```" for k, v in snippets.items())
    sys_p = (
        "You are an independent Blind Solver evaluating a coding benchmark task on pallets/click 8.5.0. "
        "Emit ONLY valid JSON of the form "
        '{"edits": [{"path": "src/click/...", "target": "<exact verbatim substring>", '
        '"replacement": "<updated code>"}]} (or {"path": "...", "target": "", "append": "..."} to append at EOF).'
    )
    usr_p = PR.blind_solver_prompt(instruction_md) + f"\n\n## Base Source Files\n{files_blob}"
    return sys_p, usr_p


def run_slot(
    *,
    slot: dict[str, Any],
    mined: dict[str, Any],
    client: L.CassetteClient,
    out_root: Path,
    run_harbor_docker: bool = False,
    max_repairs: int = 2,
) -> dict[str, Any]:
    tid = slot["task_id"]
    t0 = time.monotonic()
    stage_dir = out_root / "_staging" / tid
    task_out = out_root / tid
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    record: dict[str, Any] = {
        "task_id": tid,
        "slug": slot["slug"],
        "subsystem": slot["subsystem"],
        "change_type": slot["change_type"],
        "attempts": [],
        "status": "unknown",
        "gates": {},
        "harbor_nop": None,
        "harbor_oracle": None,
    }

    target_files = list(slot["target_files"])
    file_snippets = _read_target_excerpts(V.CLICK, target_files)
    seam_excerpt = "\n\n".join(f"### {k}\n{v[:4000]}" for k, v in file_snippets.items())

    # Stage 04: Contract
    c_sys, c_usr = PR.contract_prompt(slot, mined["upstream_blacklist"], seam_excerpt)
    c_rec = client.complete(
        task_id=tid,
        stage="04_contract",
        system_prompt=c_sys,
        user_prompt=c_usr,
        json_mode=True,
        temperature=0.1,
    )
    contract = c_rec["parsed"] or json.loads(_strip_fences(c_rec["response_text"]))
    contract["task_id"] = tid
    contract["slug"] = slot["slug"]
    contract.setdefault("subsystem", slot["subsystem"])
    contract.setdefault("subsystem_key", slot["subsystem_key"])
    contract.setdefault("change_type", slot["change_type"])
    contract.setdefault("title", slot["title"])
    contract["target_files"] = target_files
    (stage_dir / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
    record["attempts"].append({"stage": "04_contract", "model": c_rec["model"], "ok": True})

    # Stage 05a: Solution with up to 1 formatting repair if edit fails to apply
    sol_sys, sol_usr = _solution_prompt_live(contract, file_snippets)
    sol_patch = ""
    sol_err: str | None = None
    sol_models: set[str] = {c_rec["model"]}
    for s_try in range(2):
        st_name = "05a_solution" if s_try == 0 else f"05a_solution_repair_{s_try}"
        usr_in = sol_usr if s_try == 0 else (sol_usr + f"\n\n## Previous Patch Apply Error\n{sol_err}\nFix the exact target substring or diff and emit valid JSON.")
        s_rec = client.complete(
            task_id=tid,
            stage=st_name,
            system_prompt=sol_sys,
            user_prompt=usr_in,
            json_mode=True,
            temperature=0.1,
            role="SOLUTION" if s_try == 0 else "REPAIR",
        )
        sol_models.add(s_rec["model"])
        sol_patch, sol_err = _apply_edits_to_git_diff(V.CLICK, COMMIT, s_rec["response_text"])
        record["attempts"].append({"stage": st_name, "model": s_rec["model"], "ok": sol_err is None, "error": sol_err})
        if sol_err is None:
            break
    if sol_err is not None:
        record["status"] = "failed_solution_patch"
        record["error"] = sol_err
        record["elapsed_sec"] = round(time.monotonic() - t0, 2)
        return record
    (stage_dir / "solution.patch").write_text(sol_patch)

    # Stage 05b: Tests (isolated from solution.patch)
    t_sys, t_usr = PR.tests_prompt(contract)
    t_sys += "\nEmit ONLY raw Python code for tests/test_feature.py."
    t_rec = client.complete(
        task_id=tid,
        stage="05b_tests",
        system_prompt=t_sys,
        user_prompt=t_usr,
        json_mode=False,
        temperature=0.1,
    )
    sol_models.add(t_rec["model"])
    (stage_dir / "test_feature.py").write_text(_strip_fences(t_rec["response_text"]))
    record["attempts"].append({"stage": "05b_tests", "model": t_rec["model"], "ok": True})

    # Stage 06: Instruction (isolated from solution.patch & tests)
    i_sys, i_usr = PR.instruction_prompt(contract)
    i_sys += "\nEmit ONLY the clean Markdown contents of instruction.md."
    i_rec = client.complete(
        task_id=tid,
        stage="06_instruction",
        system_prompt=i_sys,
        user_prompt=i_usr,
        json_mode=False,
        temperature=0.1,
    )
    sol_models.add(i_rec["model"])
    instr_md = _strip_fences(i_rec["response_text"])
    (stage_dir / "instruction.md").write_text(instr_md)
    record["attempts"].append({"stage": "06_instruction", "model": i_rec["model"], "ok": True})

    # Stage 07 + 08 + Bounded Repair Loop
    solver_patches: dict[str, tuple[str, Path]] = {}
    for rep_round in range(max_repairs + 1):
        try:
            P.package_task(stage_dir, task_out, base_commit=COMMIT, models=sorted(sol_models), repo_dir=V.CLICK)
        except Exception as pkg_exc:
            err_msg = str(pkg_exc)[-1200:]
            record["attempts"].append({"stage": f"07_package_round_{rep_round}", "ok": False, "error": err_msg[:400]})
            if rep_round >= max_repairs:
                record["status"] = "rejected_package"
                record["error"] = err_msg
                record["elapsed_sec"] = round(time.monotonic() - t0, 2)
                return record
            # Repair tests if test failed under oracle / passed under nop; else repair solution
            if "Oracle broke P2P" in err_msg or "SyntaxError" in err_msg or "Feature tests failed under oracle" in err_msg:
                rt_rec = client.complete(
                    task_id=tid,
                    stage=f"05b_tests_repair_{rep_round + 1}",
                    system_prompt=t_sys,
                    user_prompt=t_usr + f"\n\n## Previous Package Failure\n{err_msg}\nEnsure all test_feature.py tests fail at Click 8.5.0 base and pass once the Contract is implemented.",
                    json_mode=False,
                    temperature=0.1,
                    role="REPAIR",
                )
                (stage_dir / "test_feature.py").write_text(_strip_fences(rt_rec["response_text"]))
                record["attempts"].append({"stage": f"05b_tests_repair_{rep_round + 1}", "model": rt_rec["model"], "ok": True})
            else:
                rs_rec = client.complete(
                    task_id=tid,
                    stage=f"05a_solution_repair_pkg_{rep_round + 1}",
                    system_prompt=sol_sys,
                    user_prompt=sol_usr + f"\n\n## Previous Package Failure\n{err_msg}\nFix src/click solution cleanly.",
                    json_mode=True,
                    temperature=0.1,
                    role="REPAIR",
                )
                new_patch, p_err = _apply_edits_to_git_diff(V.CLICK, COMMIT, rs_rec["response_text"])
                record["attempts"].append({"stage": f"05a_solution_repair_pkg_{rep_round + 1}", "model": rs_rec["model"], "ok": p_err is None, "error": p_err})
                if p_err is None:
                    (stage_dir / "solution.patch").write_text(new_patch)
            continue

        # Run Blind Solvers A & B cleanly
        solver_patches = {}
        bs_models: list[str] = []
        for s_label, s_key in (("solver_a", "08_blind_solver_a"), ("solver_b", "08_blind_solver_b")):
            bs_sys, bs_usr = _blind_solver_prompt_live(instr_md, target_files, V.CLICK)
            bs_rec = client.complete(
                task_id=tid,
                stage=s_key,
                system_prompt=bs_sys,
                user_prompt=bs_usr,
                json_mode=True,
                temperature=0.1,
            )
            bs_models.append(bs_rec["model"])
            bs_patch, bs_err = _apply_edits_to_git_diff(V.CLICK, COMMIT, bs_rec["response_text"])
            pfile = stage_dir / f"{s_key}.patch"
            pfile.write_text(bs_patch)
            solver_patches[s_label] = (bs_rec["model"], pfile)
            record["attempts"].append({"stage": s_key, "model": bs_rec["model"], "patch_valid": bs_err is None, "error": bs_err})

        P.package_task(stage_dir, task_out, base_commit=COMMIT, models=sorted(sol_models | set(bs_models)), repo_dir=V.CLICK)
        G.evaluate_blind_solvers(task_out, solver_patches, repo_dir=V.CLICK)
        gauntlet = G.run_gauntlet(task_out, repo_dir=V.CLICK)
        record["gates"] = {k: bool(v.get("pass")) for k, v in gauntlet["gates"].items()}
        record["all_gates_pass"] = bool(gauntlet["all_passed"])
        record["kill_pct"] = gauntlet["gates"]["G4"].get("kill_pct")
        record["elapsed_sec"] = round(time.monotonic() - t0, 2)

        if gauntlet["all_passed"]:
            record["status"] = "passed_all_gates"
            break

        # Failed a gate -> try bounded repair on instruction or test_feature if repair rounds remain
        failing = [k for k, ok in record["gates"].items() if not ok]
        record["attempts"].append({"stage": f"08_gauntlet_round_{rep_round}", "ok": False, "failing_gates": failing})
        if rep_round >= max_repairs:
            record["status"] = f"rejected_gates_{','.join(failing)}"
            break

        if any(g in failing for g in ("G2b", "G5", "G6")):
            ri_rec = client.complete(
                task_id=tid,
                stage=f"06_instruction_repair_{rep_round + 1}",
                system_prompt=i_sys,
                user_prompt=i_usr + f"\n\n## Gate Failures: {failing}\nDetails: {json.dumps({g: gauntlet['gates'][g] for g in failing}, default=str)[:1500]}\nClarify every missing public symbol, edge case, or ambiguity without leaking private helper/test names.",
                json_mode=False,
                temperature=0.1,
                role="REPAIR",
            )
            instr_md = _strip_fences(ri_rec["response_text"])
            (stage_dir / "instruction.md").write_text(instr_md)
            record["attempts"].append({"stage": f"06_instruction_repair_{rep_round + 1}", "model": ri_rec["model"], "ok": True})
        elif any(g in failing for g in ("G1", "G2", "G3", "G4")):
            rt_rec = client.complete(
                task_id=tid,
                stage=f"05b_tests_repair_gate_{rep_round + 1}",
                system_prompt=t_sys,
                user_prompt=t_usr + f"\n\n## Gate Failures: {failing}\nDetails: {json.dumps({g: gauntlet['gates'][g] for g in failing}, default=str)[:1500]}\nStrengthen/fix tests/test_feature.py so every requirement has strong F2P assertions without hidden identifiers.",
                json_mode=False,
                temperature=0.1,
                role="REPAIR",
            )
            (stage_dir / "test_feature.py").write_text(_strip_fences(rt_rec["response_text"]))
            record["attempts"].append({"stage": f"05b_tests_repair_gate_{rep_round + 1}", "model": rt_rec["model"], "ok": True})
        else:
            record["status"] = f"rejected_gates_{','.join(failing)}"
            break

    # Optional Harbor Docker nop + oracle run
    if run_harbor_docker and task_out.is_dir() and V.HARBOR.is_file():
        for agent in ("nop", "oracle"):
            jobs_dir = out_root / f"_harbor_jobs_{tid}_{agent}"
            if jobs_dir.exists():
                shutil.rmtree(jobs_dir)
            cmd = [str(V.HARBOR), "run", "-p", str(task_out), "-a", agent, "-n", "1", "-o", str(jobs_dir)]
            hp = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            out_txt = hp.stdout + hp.stderr
            m = re.findall(r"(Mean|mean)\s+([0-9.]+)", out_txt)
            reward = float(m[-1][1]) if m else None
            record[f"harbor_{agent}"] = {
                "returncode": hp.returncode,
                "mean_reward": reward,
                "output_tail": out_txt[-1200:],
            }
            (task_out / "logs" / f"harbor_live_{agent}.log").write_text(out_txt)
            shutil.rmtree(jobs_dir, ignore_errors=True)

    return record


def main() -> int:
    ap = argparse.ArgumentParser(description="Run live SpecForge slot(s)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cassettes", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--harbor", action="store_true")
    ap.add_argument("--max-calls", type=int, default=40)
    ap.add_argument("--max-tokens", type=int, default=400000)
    ap.add_argument("--max-repairs", type=int, default=2)
    args = ap.parse_args()

    out_root = Path(args.out).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    cass_dir = Path(args.cassettes).resolve()
    mined = SM.mine_seams_and_blacklist(V.CLICK, COMMIT)
    slots = SS.sample_slots(mined, n=args.n, seed=args.seed)

    client = L.CassetteClient(
        cass_dir,
        replay=False,
        model=os.environ.get("SPECFORGE_GENERATOR_MODEL", "gemini-4-hydrogen"),
        root=ROOT,
        max_calls=args.max_calls,
        max_tokens=args.max_tokens,
    )

    records = []
    for slot in slots:
        try:
            rec = run_slot(
                slot=slot,
                mined=mined,
                client=client,
                out_root=out_root,
                run_harbor_docker=args.harbor,
                max_repairs=args.max_repairs,
            )
        except Exception as exc:
            rec = {"task_id": slot["task_id"], "status": "aborted_error", "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        records.append(rec)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": args.seed,
        "n_slots": len(slots),
        "out_dir": str(out_root),
        "llm_stats": client.stats,
        "results": records,
    }
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"n_slots": len(slots), "llm_stats": client.stats, "statuses": [(r["task_id"], r.get("status"), r.get("all_gates_pass")) for r in records]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
