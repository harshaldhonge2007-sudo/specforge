"""Gate G7: Difficulty & Discrimination Evaluator + Pass@k Tiering (G2).

Runs k>=3 blind solvers across >=2 model sizes (recorded as SHA-256 cassettes),
computes pass@1 and pass@k from measured outcomes only, and assigns difficulty tiers:
  - Easy:   overall pass@1 > 0.90
  - Medium: 0.67 < overall pass@1 <= 0.90
  - Hard:   overall pass@1 <= 0.67
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from . import llm as L
from . import validate as V


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator: 1 - comb(n - c, k) / comb(n, k)."""
    if n <= 0 or k <= 0:
        return 0.0
    if c >= n:
        return 1.0
    if n - c < k:
        return 1.0
    return round(1.0 - (math.comb(n - c, k) / math.comb(n, k)), 4)


def classify_tier(pass_at_1: float) -> str:
    if pass_at_1 > 0.90:
        return "Easy"
    if pass_at_1 > 0.67:
        return "Medium"
    return "Hard"


def evaluate_difficulty_g7(
    task_dir: Path,
    client: L.CassetteClient,
    *,
    models: list[tuple[str, str]] | None = None,
    k: int = 3,
    temperature: float = 0.4,
    repo_dir: Path = V.CLICK,
    cassette_prefix: str | None = None,
) -> dict[str, Any]:
    """Run k blind-solver trials per model on `task_dir` and return a G7 Difficulty report."""
    sys.path.insert(0, str(V.ROOT / "scripts"))
    import run_live_slot as RLS

    models = models or [
        ("BLIND_SOLVER_A", "gemini-3.5-flash-lite"),
        ("BLIND_SOLVER_B", "gemini-3.5-flash"),
    ]
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    contract = json.loads((task_dir / "reports" / "contract.json").read_text())
    instr = (task_dir / "instruction.md").read_text()
    target_files = contract.get("target_files", [])

    tmp_snip = Path(tempfile.mkdtemp(prefix="sf_g7_snip_"))
    try:
        base_tree = V.checkout(base_commit, tmp_snip / "base", repo_dir=repo_dir)
        snippets = RLS._read_target_excerpts(base_tree, target_files)
    finally:
        shutil.rmtree(tmp_snip, ignore_errors=True)

    files_blob = "\n\n".join(f"### {k_f}\n```python\n{v[:14000]}\n```" for k_f, v in snippets.items())
    sys_p = (
        "You are an independent coding solver implementing a feature in `pallets/click` 8.5.0 "
        "from ONLY instruction.md. Emit ONLY valid JSON with key `edits`: a list of "
        '{"path": "src/click/...", "target": "<exact existing snippet>", "replacement": "<new snippet>"}.'
    )
    usr_p = f"## instruction.md\n{instr}\n\n## Base Source Excerpts\n{files_blob}"

    tid = cassette_prefix or task_dir.name
    by_model: dict[str, Any] = {}
    total_trials = 0
    total_passed = 0

    for role_name, model_id in models:
        trials: list[dict[str, Any]] = []
        passed_cnt = 0
        for run_idx in range(1, k + 1):
            stage_name = f"g7_{model_id.replace('/', '_')}_k{run_idx}"
            # Route explicitly to this model via CassetteClient
            old_model = client.model
            client.model = model_id
            try:
                rec = client.complete(
                    task_id=tid,
                    stage=stage_name,
                    system_prompt=sys_p,
                    user_prompt=usr_p,
                    json_mode=True,
                    temperature=temperature,
                    role=role_name,
                )
            finally:
                client.model = old_model

            diff_txt, err = RLS._apply_edits_to_git_diff(repo_dir, base_commit, rec["response_text"])
            if err or not diff_txt.strip():
                trials.append({"k": run_idx, "applied": False, "reward": 0.0, "passed": False, "error": err or "empty diff"})
                continue

            tmp_p = Path(tempfile.mkdtemp(prefix="sf_g7_eval_"))
            try:
                pf = tmp_p / "cand.patch"
                pf.write_text(diff_txt)
                ev = V.evaluate_patch_on_task(task_dir, pf, repo_dir=repo_dir)
            finally:
                shutil.rmtree(tmp_p, ignore_errors=True)

            ok = ev["reward"] == 1.0
            if ok:
                passed_cnt += 1
            trials.append({
                "k": run_idx,
                "applied": True,
                "reward": ev["reward"],
                "f2p_passed": ev["f2p_passed"],
                "f2p_total": ev["f2p_total"],
                "p2p_passed": ev["p2p_passed"],
                "p2p_total": ev["p2p_total"],
                "passed": ok,
            })

        total_trials += k
        total_passed += passed_cnt
        by_model[model_id] = {
            "k": k,
            "passed": passed_cnt,
            "pass_at_1": round(passed_cnt / k, 4),
            "pass_at_k": pass_at_k(k, passed_cnt, k),
            "trials": trials,
        }

    overall_p1 = round(total_passed / max(1, total_trials), 4)
    tier = classify_tier(overall_p1)
    model_rates = [v["pass_at_1"] for v in by_model.values()]
    discriminates = (max(model_rates) - min(model_rates)) > 0.0 if len(model_rates) >= 2 else False

    return {
        "gate": "G7",
        "task_id": task_dir.name,
        "slug": cfg["metadata"]["slug"],
        "models_tested": [m for _, m in models],
        "k_per_model": k,
        "total_trials": total_trials,
        "total_passed": total_passed,
        "overall_pass_at_1": overall_p1,
        "tier": tier,
        "discriminates_across_models": discriminates,
        "by_model": by_model,
        "pass": tier in ("Medium", "Hard"),
    }
