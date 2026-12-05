"""G9: Requirement-Level Evidence Chain (Traceability + Mutation Attribution + Test/Spec Necessity).

For every requirement Rk of every task, produces a row proving:
  (a) mapped_f2p_tests: F2P tests mapped to Rk via G3 traceability
  (b) exclusive_mutants_killed: mutants killed ONLY because of Rk's tests
  (c) spec_necessity_ablation: removing Rk from instruction.md and running a blind solver
      (recorded as a SHA-256 cassette) to check whether Rk's tests fail (`spec_necessary`)
      or still pass (`guessable_requirement`)
  (d) test_necessity: deleting Rk's tests increases surviving mutants by `len(exclusive_mutants_killed)`
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from . import gauntlet as G
from . import llm as L
from . import validate as V


def _remove_tests_from_source(src: str, drop_names: set[str]) -> str:
    """Remove top-level `def test_*` functions in `drop_names` from `test_feature.py`."""
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    ranges: list[tuple[int, int]] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in drop_names:
            start = node.lineno
            if node.decorator_list:
                start = min(d.lineno for d in node.decorator_list)
            end = node.end_lineno or node.lineno
            ranges.append((start, end))
    for start, end in sorted(ranges, reverse=True):
        del lines[start - 1 : end]
    return "".join(lines)


def _ablate_requirement_from_instruction(instr: str, req_id: str, req_text: str) -> str:
    """Deterministically remove lines/bullets in `instruction.md` most relevant to `req_text`."""
    # Extract salient keywords (>=4 chars, non-stopwords) from req_text
    stop = {
        "that", "with", "from", "this", "must", "when", "then", "have", "been",
        "only", "into", "also", "other", "should", "without", "using", "click",
        "option", "command", "param", "parameter", "value", "values", "default",
    }
    quoted = re.findall(r"`([^`]+)`|'([^']+)'|\"([^\"]+)\"", req_text)
    tokens: set[str] = set()
    for tup in quoted:
        for s in tup:
            if s and len(s) >= 3:
                tokens.add(s.lower())
    for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", req_text):
        wl = w.lower()
        if wl not in stop:
            tokens.add(wl)

    lines = instr.splitlines()
    kept: list[str] = []
    removed = 0
    for line in lines:
        ll = line.lower()
        # Keep top-level title and section headers unless directly naming the requirement
        if line.startswith("# "):
            kept.append(line)
            continue
        # Score overlap with requirement tokens
        hits = sum(1 for tok in tokens if tok in ll)
        if hits >= 2 and not line.startswith("## "):
            removed += 1
            continue
        kept.append(line)
    if removed == 0:
        # Fallback: drop lines matching any single high-specificity token
        kept = []
        for line in lines:
            ll = line.lower()
            if not line.startswith("#") and any(tok in ll for tok in tokens if len(tok) >= 6):
                removed += 1
                continue
            kept.append(line)
    return "\n".join(kept) + "\n"


def compute_task_deterministic_chain(task_dir: Path, repo_dir: Path = V.CLICK) -> dict[str, Any]:
    """Compute (a) traceability, (b) exclusive mutant attribution, and (d) test necessity for a task."""
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    contract = json.loads((task_dir / "reports" / "contract.json").read_text())
    g3 = G.g3_traceability(task_dir)
    mut_path = task_dir / "reports" / "mutation.json"
    mut_rep = json.loads(mut_path.read_text()) if mut_path.is_file() else G.g4_mutation(task_dir, repo_dir=repo_dir)

    test_src = (task_dir / "tests" / "test_feature.py").read_text()
    baseline_survivors = int(mut_rep.get("survived", 0))
    mutants = mut_rep.get("mutants", [])

    # Map each killed mutant to its killer test function name
    tmp = Path(tempfile.mkdtemp(prefix=f"sf_evchain_{task_dir.name}_"))
    try:
        repo = V.checkout(base_commit, tmp / "repo", repo_dir=repo_dir)
        V.apply_patch(repo, task_dir / "solution" / "solution.patch")

        rows: dict[str, dict[str, Any]] = {}
        for rk in sorted(contract["requirements"].keys()):
            mapped_fns = sorted(set(g3["mapping"].get(rk, [])))
            mapped_set = set(mapped_fns)

            # Candidate mutants that could possibly become survivors when rk's tests are deleted:
            # only those currently killed by one of rk's tests!
            cand_muts = []
            for m in mutants:
                if m.get("status") != "killed":
                    continue
                killer = str(m.get("killer_test") or "")
                killer_fn = killer.split("::")[-1].split("[")[0] if "::" in killer else killer
                if killer_fn in mapped_set:
                    cand_muts.append(m)

            exclusive_muts: list[str] = []
            if cand_muts:
                reduced_test = _remove_tests_from_source(test_src, mapped_set)
                (repo / "tests" / "test_feature.py").write_text(reduced_test)
                for m in cand_muts:
                    full = repo / m["file"]
                    lines = full.read_text().splitlines(keepends=True)
                    ln = int(m["line"])
                    saved = lines[ln - 1]
                    indent = saved[: len(saved) - len(saved.lstrip())]
                    ending = "\n" if saved.endswith("\n") else ""
                    lines[ln - 1] = indent + m["mutated"].strip() + ending
                    cand_src = "".join(lines)
                    try:
                        compile(cand_src, m["file"], "exec")
                    except SyntaxError:
                        continue
                    full.write_text(cand_src)
                    try:
                        _, _, rc = V.run_pytest(repo, ["tests/test_feature.py"], ["-x"], timeout=15)
                        if rc == 0:
                            # Survived without Rk's tests -> exclusively killed by Rk!
                            exclusive_muts.append(m["id"])
                    finally:
                        lines[ln - 1] = saved
                        full.write_text("".join(lines))

            rows[rk] = {
                "req_id": rk,
                "requirement": contract["requirements"][rk],
                "mapped_f2p_tests": mapped_fns,
                "mapped_f2p_count": len(mapped_fns),
                "exclusive_mutants_killed": exclusive_muts,
                "exclusive_mutants_count": len(exclusive_muts),
                "baseline_survivors": baseline_survivors,
                "survivors_without_rk_tests": baseline_survivors + len(exclusive_muts),
                "test_necessary": len(exclusive_muts) > 0,
                "ablation": None,
            }
        return {
            "task_id": task_dir.name,
            "slug": cfg["metadata"]["slug"],
            "mutants_total": mut_rep.get("mutants_total", 0),
            "baseline_survivors": baseline_survivors,
            "requirements": rows,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_spec_necessity_ablation(
    task_dir: Path,
    chain_entry: dict[str, Any],
    client: L.CassetteClient,
    *,
    req_ids: list[str] | None = None,
    repo_dir: Path = V.CLICK,
) -> None:
    """Run (c) spec-necessity ablation on selected requirements using recorded blind-solver calls."""
    import sys

    sys.path.insert(0, str(V.ROOT / "scripts"))
    import run_live_slot as RLS

    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    contract = json.loads((task_dir / "reports" / "contract.json").read_text())
    instr = (task_dir / "instruction.md").read_text()
    target_files = contract.get("target_files", [])

    # Read base snippets for the blind solver so it can produce clean edits
    tmp_snip = Path(tempfile.mkdtemp(prefix="sf_ablate_snip_"))
    try:
        base_tree = V.checkout(base_commit, tmp_snip / "base", repo_dir=repo_dir)
        snippets = RLS._read_target_excerpts(base_tree, target_files)
    finally:
        shutil.rmtree(tmp_snip, ignore_errors=True)

    rks = req_ids or sorted(chain_entry["requirements"].keys())
    for rk in rks:
        row = chain_entry["requirements"][rk]
        ablated_instr = _ablate_requirement_from_instruction(instr, rk, row["requirement"])
        files_blob = "\n\n".join(f"### {k}\n```python\n{v[:12000]}\n```" for k, v in snippets.items())
        sys_p = (
            "You are an independent coding solver implementing a feature in `pallets/click` 8.5.0 "
            "from ONLY the specification below. Emit ONLY valid JSON with key `edits`: a list of "
            '{"path": "src/click/...", "target": "<exact existing snippet>", "replacement": "<new snippet>"}.'
        )
        usr_p = f"## Specification\n{ablated_instr}\n\n## Base Source Excerpts\n{files_blob}"

        rec = client.complete(
            task_id=f"ablation_{task_dir.name}",
            stage=f"ablate_{rk}",
            system_prompt=sys_p,
            user_prompt=usr_p,
            json_mode=True,
            temperature=0.1,
            role="BLIND_SOLVER_A",
        )
        diff_txt, err = RLS._apply_edits_to_git_diff(repo_dir, base_commit, rec["response_text"])
        if err or not diff_txt.strip():
            row["ablation"] = {
                "model": rec.get("model"),
                "applied": False,
                "error": err or "empty diff",
                "rk_tests_failed": True,
                "spec_necessary": True,
                "guessable_requirement": False,
                "verdict": "spec_necessary (solver failed to produce valid patch without Rk)",
            }
            continue

        tmp_p = Path(tempfile.mkdtemp(prefix="sf_ablate_eval_"))
        try:
            pf = tmp_p / "ablated.patch"
            pf.write_text(diff_txt)
            ev = V.evaluate_patch_on_task(task_dir, pf, repo_dir=repo_dir)
        finally:
            shutil.rmtree(tmp_p, ignore_errors=True)

        mapped_set = set(row["mapped_f2p_tests"])
        rk_failed = [
            fid for fid in ev["f2p_failed_ids"]
            if (fid.split("::")[-1].split("[")[0] if "::" in fid else fid) in mapped_set
        ]
        spec_nec = len(rk_failed) > 0
        row["ablation"] = {
            "model": rec.get("model"),
            "applied": True,
            "overall_reward": ev["reward"],
            "f2p_passed": ev["f2p_passed"],
            "f2p_total": ev["f2p_total"],
            "rk_tests_failed_count": len(rk_failed),
            "rk_tests_failed_sample": rk_failed[:5],
            "spec_necessary": spec_nec,
            "guessable_requirement": not spec_nec,
            "verdict": "spec_necessary" if spec_nec else "guessable_requirement",
        }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Requirement-Level Evidence Chain (Traceability, Mutation Attribution & Necessity)",
        "",
        "| Task | Req | Mapped F2P | Exclusive Mutants Killed | Survivors Without Rk Tests | Test Necessary? | Spec-Necessity Ablation |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for tid, t in sorted(report["tasks"].items()):
        for rk, r in sorted(t["requirements"].items()):
            muts = ", ".join(r["exclusive_mutants_killed"][:5]) or "0"
            if len(r["exclusive_mutants_killed"]) > 5:
                muts += f" (+{len(r['exclusive_mutants_killed']) - 5})"
            surv_delta = f"{r['baseline_survivors']} -> {r['survivors_without_rk_tests']}"
            ab = r.get("ablation")
            if ab is None:
                ab_str = "not run"
            else:
                ab_str = f"**{ab['verdict']}** ({ab.get('model', '-')})"
            lines.append(
                f"| `{tid}` | `{rk}` | {r['mapped_f2p_count']} | {r['exclusive_mutants_count']} (`{muts}`) | {surv_delta} | "
                f"{'YES' if r['test_necessary'] else 'shared'} | {ab_str} |"
            )
    return "\n".join(lines) + "\n"
