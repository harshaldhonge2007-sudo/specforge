"""SpecForge Command-Line Interface (`specforge run ...`).

Executes the full 9-stage contract-first task factory:
  01 repo@base -> 02 seam_miner -> 03 slot_sampler -> 04 contract
  -> 05 solution+tests -> 06 instruction -> 07 packager
  -> 08 gauntlet (G0–G6 + blind solvers) -> 09 orthogonality matrix & ledger.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import doctor as D
from . import gauntlet as G
from . import ideator as ID
from . import llm as L
from . import matrix as M
from . import packager as P
from . import prompts as PR
from . import seam_miner as SM
from . import slot_sampler as SS
from . import validate as V
from . import verify_submission as VS


def _extract_code_block(text: str, lang_hint: str = "") -> str:
    m = re.search(rf"```(?:{lang_hint})?\n(.*?)```", text, flags=re.DOTALL)
    body = m.group(1) if m else text
    body = body.strip("\r\n")
    return body + "\n"


def _source_snippets(repo_dir: Path, base_commit: str, rel_files: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for rf in rel_files:
        p = subprocess.run(
            ["git", "-C", str(repo_dir), "show", f"{base_commit}:{rf}"],
            capture_output=True,
            text=True,
        )
        if p.returncode == 0:
            lines = p.stdout.splitlines()
            out[rf] = "\n".join(lines[:220])
    return out


def _normalize_task_artifacts(task_out: Path) -> None:
    """Normalize volatile temp paths, host paths, and platform/timing headers for byte-identical replay."""
    # Normalize G5 temp directory paths in blind_solvers.json and gauntlet.json
    temp_dir_pat = re.compile(r"/(?:private/var/folders|var/folders|tmp)/[^'\"]+/([^/'\"]+\.patch)")
    bs_path = task_out / "reports" / "blind_solvers.json"
    if bs_path.is_file():
        bs = json.loads(bs_path.read_text())
        for sv in bs.get("solvers", {}).values():
            if isinstance(sv, dict) and isinstance(sv.get("detail"), str):
                sv["detail"] = temp_dir_pat.sub(r"\1", sv["detail"])
        bs_path.write_text(json.dumps(bs, indent=2) + "\n")

    g_path = task_out / "reports" / "gauntlet.json"
    if g_path.is_file():
        gr = json.loads(g_path.read_text())
        gr["task_dir"] = task_out.name
        g5 = gr.get("gates", {}).get("G5", {})
        for sv in g5.get("solvers", {}).values():
            if isinstance(sv, dict) and isinstance(sv.get("detail"), str):
                sv["detail"] = temp_dir_pat.sub(r"\1", sv["detail"])
        g_path.write_text(json.dumps(gr, indent=2) + "\n")

    # Canonicalize nop.log & oracle.log from G1 results so cross-OS/Python-version
    # pytest stdout (temp checkout paths, durations, 3.12 vs 3.13 tracebacks,
    # macOS vs Linux 1-test skip count) never breaks byte-identical replay.
    g1 = gr.get("gates", {}).get("G1", {})
    nop = g1.get("nop", {})
    oras = g1.get("oracle_runs", [])
    if nop:
        nop_lines = [
            f"task={task_out.name} mode=nop reward={nop.get('reward')} pytest_rc={nop.get('pytest_rc')}",
            f"f2p={nop.get('f2p_passed')}/{nop.get('f2p_total')} p2p={nop.get('p2p_passed')}/{nop.get('p2p_total')}",
            "f2p_failed_ids:",
            *[f"  - {fid}" for fid in nop.get("f2p_failed_ids", [])],
            "p2p_failed_ids:",
            *[f"  - {pid}" for pid in nop.get("p2p_failed_ids", [])],
        ]
        (task_out / "logs" / "nop.log").write_text("\n".join(nop_lines) + "\n")
    if oras:
        ora_lines = [f"task={task_out.name} mode=oracle repeats={len(oras)} deterministic_3x={g1.get('oracle_deterministic_3x')}"]
        for i, o in enumerate(oras, 1):
            ora_lines.append(
                f"run_{i}: reward={o.get('reward')} pytest_rc={o.get('pytest_rc')} "
                f"f2p={o.get('f2p_passed')}/{o.get('f2p_total')} p2p={o.get('p2p_passed')}/{o.get('p2p_total')}"
            )
        (task_out / "logs" / "oracle.log").write_text("\n".join(ora_lines) + "\n")


def run_pipeline(args: argparse.Namespace) -> int:
    root = V.ROOT
    repo_dir = Path(args.repo).resolve()
    out_root = Path(args.out).resolve()
    cassettes_dir = Path(args.cassettes).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "reports").mkdir(parents=True, exist_ok=True)

    # Stage 01: Verify baseline
    print(f"[01/09] Verifying baseline repo {repo_dir} @ {args.commit} ...")
    baseline = SM.verify_baseline(repo_dir, args.commit)
    base_commit = baseline["commit"]
    print(f"        Pinned commit: {base_commit} ({baseline['license']})")

    # Stage 02: Seam miner & upstream blacklist
    print("[02/09] Mining AST extension seams & upstream blacklist ...")
    mined = SM.mine_seams_and_blacklist(repo_dir, base_commit)
    (out_root / "reports" / "seams_and_blacklist.json").write_text(
        json.dumps({"baseline": baseline, **mined}, indent=2) + "\n"
    )

    client = L.CassetteClient(
        cassettes_dir,
        replay=args.replay,
        model=args.model,
        root=root,
    )

    # Stage 03: Slot sampler (curated baseline or automated LLM Feature Ideator)
    if getattr(args, "ideate", False):
        print(f"[03/09] Running Stage 03b Feature Ideator (seed={args.seed}, n={args.n}) ...")
        slots, funnel = ID.ideate_slots(
            mined,
            client,
            repo_dir,
            base_commit,
            n=args.n,
            seed=args.seed,
        )
        (out_root / "reports" / "funnel.json").write_text(json.dumps(funnel, indent=2) + "\n")
    else:
        print(f"[03/09] Sampling {args.n} orthogonal (subsystem x change_type) slots ...")
        slots = SS.sample_slots(mined, n=args.n, seed=getattr(args, "seed", 0))
    (out_root / "reports" / "sampled_slots.json").write_text(json.dumps(slots, indent=2) + "\n")

    kept_dirs: list[Path] = []
    for slot in slots:
        tid = slot["task_id"]
        print(f"\n=== Forging {tid}: {slot['title']} [{slot['subsystem']}] ===")
        stage_dir = out_root / ".staging" / tid
        stage_dir.mkdir(parents=True, exist_ok=True)

        # Stage 04: Contract
        seam_info = next(
            (s for s in mined["seams"] if s["subsystem"] == slot["subsystem_key"]),
            {},
        )
        c_sys, c_usr = PR.contract_prompt(
            slot, mined["upstream_blacklist"], json.dumps(seam_info, indent=2)
        )
        c_rec = client.complete(
            task_id=tid,
            stage="04_contract",
            system_prompt=c_sys,
            user_prompt=c_usr,
            json_mode=True,
        )
        contract = c_rec["parsed"] or json.loads(c_rec["response_text"])
        (stage_dir / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        print(f"  [04] Contract: {len(contract['requirements'])} requirements ({', '.join(contract['requirements'])})")

        # Stage 05a: Reference solution (isolated from tests & instruction)
        snippets = _source_snippets(repo_dir, base_commit, contract.get("target_files", slot["target_files"]))
        s_sys, s_usr = PR.solution_prompt(contract, snippets)
        s_rec = client.complete(
            task_id=tid,
            stage="05a_solution",
            system_prompt=s_sys,
            user_prompt=s_usr,
        )
        patch_txt = _extract_code_block(s_rec["response_text"], "diff")
        (stage_dir / "solution.patch").write_text(patch_txt)

        # Stage 05b: Requirement-tagged F2P test suite (isolated from solution.patch)
        t_sys, t_usr = PR.tests_prompt(contract)
        t_rec = client.complete(
            task_id=tid,
            stage="05b_tests",
            system_prompt=t_sys,
            user_prompt=t_usr,
        )
        test_txt = _extract_code_block(t_rec["response_text"], "python")
        (stage_dir / "test_feature.py").write_text(test_txt)
        print("  [05] Isolated solution.patch + test_feature.py emitted")

        # Stage 06: Leak-safe instruction.md (sees ONLY contract.json)
        i_sys, i_usr = PR.instruction_prompt(contract)
        i_rec = client.complete(
            task_id=tid,
            stage="06_instruction",
            system_prompt=i_sys,
            user_prompt=i_usr,
        )
        instr_txt = i_rec["response_text"].strip() + "\n"
        (stage_dir / "instruction.md").write_text(instr_txt)
        (stage_dir / "reports").mkdir(exist_ok=True)
        (stage_dir / "reports" / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
        g2c_pre = G.g2c_behavioral_spec(stage_dir)
        i_models = {i_rec["model"]}
        if not g2c_pre["pass"]:
            rep_sys = (
                "You are Stage 06b (G2c Behavioral-Spec Rewriter) of SpecForge. "
                "Rewrite instruction.md strictly at the behavioral level (inputs -> observable outputs). "
                "Preserve EVERY public API signature, parameter name, edge case, and verbatim error message "
                "from the contract, but remove ALL internal implementation expressions (such as "
                "`json.loads(self.stdout, **kwargs)` or `not self.stdout.strip()`). Return ONLY the rewritten Markdown."
            )
            rep_usr = (
                f"## Flagged Implementation Expressions (MUST REMOVE)\n{json.dumps(g2c_pre['flagged_implementation_spans'], indent=2)}\n\n"
                f"## Original instruction.md\n{instr_txt}"
            )
            i_rec = client.complete(
                task_id=tid,
                stage="06_instruction_g2c_repair",
                system_prompt=rep_sys,
                user_prompt=rep_usr,
                role="REPAIR",
            )
            i_models.add(i_rec["model"])
            instr_txt = i_rec["response_text"].strip() + "\n"
            (stage_dir / "instruction.md").write_text(instr_txt)
            print(f"  [06b] G2c caught {g2c_pre['flagged_count']} impl span(s) -> auto-rewrote behavioral instruction.md")
        print(f"  [06] Leak-safe instruction.md emitted ({len(instr_txt.splitlines())} lines)")

        # Stage 08a: Resolve/run Blind Solvers from instruction ONLY before packaging
        # so task.toml declares every model from both generation and evaluation.
        tmp_bs = Path(tempfile.mkdtemp(prefix=f"sf_bs_{tid}_"))
        try:
            solver_patches: dict[str, tuple[str, Path]] = {}
            for s_key, s_label in (("08_blind_solver_a", "solver_a"), ("08_blind_solver_b", "solver_b")):
                bs_prompt = PR.blind_solver_prompt(instr_txt)
                bs_rec = client.complete(
                    task_id=tid,
                    stage=s_key,
                    system_prompt="You are an independent coding benchmark solver.",
                    user_prompt=bs_prompt,
                )
                pfile = tmp_bs / f"{s_label}.patch"
                pfile.write_text(_extract_code_block(bs_rec["response_text"], "diff"))
                solver_patches[s_label] = (bs_rec["model"], pfile)

            # Stage 07: Harbor v0.25.0 Packager
            task_out = out_root / tid
            models_used = sorted(
                {
                    c_rec["model"],
                    s_rec["model"],
                    t_rec["model"],
                    *i_models,
                    *(m for m, _ in solver_patches.values()),
                }
            )
            pkg_info = P.package_task(
                stage_dir,
                task_out,
                base_commit=base_commit,
                models=models_used,
                repo_dir=repo_dir,
            )
            rel_out = task_out.relative_to(root) if task_out.is_relative_to(root) else task_out
            print(
                f"  [07] Packaged -> {rel_out} "
                f"(F2P={pkg_info['f2p_count']}, P2P={pkg_info['p2p_count']}, harbor_lint=PASS)"
            )

            # Stage 08b: G5 Blind Solvers + G0–G6 Gauntlet
            G.evaluate_blind_solvers(task_out, solver_patches, repo_dir=repo_dir)
        finally:
            import shutil

            shutil.rmtree(tmp_bs, ignore_errors=True)

        gauntlet = G.run_gauntlet(task_out, repo_dir=repo_dir)
        _normalize_task_artifacts(task_out)
        gauntlet = json.loads((task_out / "reports" / "gauntlet.json").read_text())
        verdicts = " ".join(
            f"{gk}:{'PASS' if gv['pass'] else 'FAIL'}" for gk, gv in gauntlet["gates"].items()
        )
        print(f"  [08] Gauntlet: {verdicts} (kill={gauntlet['gates']['G4']['kill_pct']})")
        if not gauntlet["all_passed"]:
            print(f"  [!] Task {tid} failed Gauntlet!", file=sys.stderr)
            return 1
        kept_dirs.append(task_out)

    # Stage 09: Cross-task Orthogonality Matrix & Ledger
    print(f"\n[09/09] Computing {len(kept_dirs)}x{len(kept_dirs)} Orthogonality Matrix & Ledger ...")
    mat = M.compute_orthogonality_matrix(kept_dirs, repo_dir=repo_dir)
    (out_root / "reports" / "matrix.json").write_text(json.dumps(mat, indent=2) + "\n")
    ledger = M.write_ledger(kept_dirs, out_root / "ledger.jsonl")
    print(
        f"        Orthogonal={mat['orthogonal']} "
        f"(diagonal_all_pass={mat['diagonal_all_pass']}, off_diagonal_all_fail={mat['off_diagonal_all_fail']})"
    )
    print(f"        Wrote {len(ledger)} verified tasks to {out_root / 'ledger.jsonl'}")
    return 0 if mat["orthogonal"] else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="specforge", description="SpecForge Coding Task Factory")
    sub = p.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run the 9-stage task factory pipeline")
    run_p.add_argument("--repo", default="./click", help="Path to target git repository")
    run_p.add_argument(
        "--commit",
        default="8b19813f2bfca99f1018a587a8cf54fc959f2e5d",
        help="Base commit SHA or tag",
    )
    run_p.add_argument("--n", type=int, default=5, help="Number of distinct tasks to forge")
    run_p.add_argument("--out", default="./outputs", help="Output directory for Harbor task packages")
    run_p.add_argument("--cassettes", default="./cassettes", help="Directory for LLM record/replay cassettes")
    run_p.add_argument("--model", default="gpt-4.1", help="Model ID for live LLM calls")
    run_p.add_argument("--seed", type=int, default=0, help="Slot/ideation seed (0 = curated baseline)")
    run_p.add_argument("--ideate", action="store_true", help="Use Stage 03b LLM Feature Ideator + deterministic funnel instead of curated slots")
    run_p.add_argument("--replay", action="store_true", help="Replay recorded LLM cassettes offline (no API key)")

    g_p = sub.add_parser("gauntlet", help="Run G0-G6 Fairness Gauntlet on an existing task package")
    g_p.add_argument("task_dir", help="Path to packaged task directory")

    m_p = sub.add_parser("matrix", help="Compute N x N orthogonality matrix across outputs/")
    m_p.add_argument("--out", default="./outputs", help="Outputs directory containing task_1..task_N")

    sub.add_parser("selftest", help="Gate sensitivity (negative controls) + specificity on the 5 real tasks")

    doc_p = sub.add_parser("doctor", help="Check host dependencies (Python, git, less, pytest, Click SHA, Docker, Harbor)")
    doc_p.add_argument("--repo", default="./click", help="Path to target git repository")
    doc_p.add_argument(
        "--commit",
        default="8b19813f2bfca99f1018a587a8cf54fc959f2e5d",
        help="Expected Click base commit SHA",
    )
    doc_p.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    v_p = sub.add_parser("verify-submission", help="Run 11-point Track 1 Hackathon compliance audit (13-point with --deep)")
    v_p.add_argument("--out", default="./outputs", help="Outputs directory containing task_1..task_5")
    v_p.add_argument("--cassettes", default="./cassettes", help="Directory containing recorded cassettes")
    v_p.add_argument("--run-selftest", action="store_true", help="Re-run selftest live during verification (read-only)")
    v_p.add_argument("--deep", action="store_true", help="Recompute EVIDENCE_MANIFEST.sha256, live AST anti-tamper, and local nop/oracle F2P across all 5 tasks")
    return p


def _ensure_vendored_click() -> None:
    """If ./click is missing in a clean-room unzip, materialize it offline from vendor/click.bundle."""
    click_dir = V.ROOT / "click"
    bundle = V.ROOT / "vendor" / "click.bundle"
    if not (click_dir / ".git").exists() and bundle.is_file() and shutil.which("git"):
        subprocess.run(
            ["git", "clone", "-q", "-b", "pinned-base", str(bundle), str(click_dir)],
            check=True,
        )


def main(argv: list[str] | None = None) -> None:
    _ensure_vendored_click()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "doctor":
        rep = D.run_doctor(repo_dir=Path(args.repo).resolve(), expected_commit=args.commit)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            print(D.format_doctor_report(rep))
        sys.exit(0 if rep["ok"] else 2)
    elif args.cmd == "run":
        D.preflight_or_die(repo_dir=Path(args.repo).resolve(), expected_commit=args.commit)
        sys.exit(run_pipeline(args))
    elif args.cmd == "gauntlet":
        rep = G.run_gauntlet(Path(args.task_dir).resolve())
        print(json.dumps({k: v["pass"] for k, v in rep["gates"].items()}, indent=2))
        sys.exit(0 if rep["all_passed"] else 1)
    elif args.cmd == "matrix":
        out_root = Path(args.out).resolve()
        tdirs = sorted(p for p in out_root.glob("task_*") if p.is_dir())
        mat = M.compute_orthogonality_matrix(tdirs)
        (out_root / "reports" / "matrix.json").write_text(json.dumps(mat, indent=2) + "\n")
        M.write_ledger(tdirs, out_root / "ledger.jsonl")
        print(json.dumps({"orthogonal": mat["orthogonal"], "labels": mat["labels"]}, indent=2))
        sys.exit(0 if mat["orthogonal"] else 1)
    elif args.cmd == "selftest":
        from . import selftest as ST

        sys.exit(ST.main())
    elif args.cmd == "verify-submission":
        D.preflight_or_die()
        rep = VS.verify_submission(
            Path(args.out).resolve(),
            Path(args.cassettes).resolve(),
            run_selftest_now=args.run_selftest,
            deep=args.deep,
        )
        print(json.dumps(rep, indent=2))
        sys.exit(0 if rep["all_passed"] else 1)


if __name__ == "__main__":
    main()
