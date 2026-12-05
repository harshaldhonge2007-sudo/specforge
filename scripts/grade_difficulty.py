"""Phase 6c: Multi-model, multi-sample difficulty calibration across task_1..task_5.

Combines sample 1 from recorded G5 blind-solver cassettes (08_blind_solver_a/b)
with independent sandbox runs in /tmp/sf_diff_task_{k}_{tag}, grades every
diff via validate.evaluate_patch_on_task, and writes outputs/reports/difficulty.json.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from specforge import validate as V

SANDBOX_TAGS: list[tuple[str, str, int]] = [
    ("gemini-3.5-flash-lite", "lite_2", 2),
    ("gemini-3.5-flash-lite", "lite_3", 3),
    ("gemini-3-flash", "flash_2", 2),
    ("gemini-3-flash", "flash_3", 3),
    ("gemini-4-pro", "pro_1", 1),
]


def _extract_diff_from_text(text: str) -> str:
    m = re.search(r"```(?:diff|patch)?\s*\n(.*?)```", text, flags=re.S)
    body = m.group(1) if m else text
    return body.rstrip() + "\n" if body.strip() else ""


def _collect_samples(ev_dir: Path) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    ev_dir.mkdir(parents=True, exist_ok=True)
    for k in range(1, 6):
        task_id = f"task_{k}"
        for stage, idx in [("08_blind_solver_a", 1), ("08_blind_solver_b", 1)]:
            cas = json.loads((ROOT / "cassettes" / task_id / f"{stage}.json").read_text())
            diff_text = _extract_diff_from_text(cas["response_text"])
            tag = f"{'lite' if stage.endswith('_a') else 'flash'}_{idx}"
            patch_path = ev_dir / f"{task_id}_{tag}.patch"
            patch_path.write_text(diff_text)
            samples.append(
                {
                    "task_id": task_id,
                    "task_num": k,
                    "model": cas["model"],
                    "sample_index": idx,
                    "tag": tag,
                    "source": f"cassettes/{task_id}/{stage}.json",
                    "patch_path": str(patch_path),
                    "diff_lines": len(diff_text.splitlines()),
                    "untracked_in_src": [],
                }
            )
        for model, tag, idx in SANDBOX_TAGS:
            sb = Path(f"/tmp/sf_diff_{task_id}_{tag}")
            if not sb.exists():
                samples.append(
                    {
                        "task_id": task_id,
                        "task_num": k,
                        "model": model,
                        "sample_index": idx,
                        "tag": tag,
                        "source": str(sb),
                        "patch_path": None,
                        "diff_lines": 0,
                        "untracked_in_src": [],
                        "missing_sandbox": True,
                    }
                )
                continue
            untracked = subprocess.run(
                ["git", "-C", str(sb), "ls-files", "--others", "--exclude-standard", "src/"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.splitlines()
            diff_text = subprocess.run(
                ["git", "-C", str(sb), "diff", "src/"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            patch_path = ev_dir / f"{task_id}_{tag}.patch"
            patch_path.write_text(diff_text)
            samples.append(
                {
                    "task_id": task_id,
                    "task_num": k,
                    "model": model,
                    "sample_index": idx,
                    "tag": tag,
                    "source": str(sb),
                    "patch_path": str(patch_path),
                    "diff_lines": len(diff_text.splitlines()),
                    "untracked_in_src": untracked,
                }
            )
    return samples


def _grade_one(item: dict[str, Any]) -> dict[str, Any]:
    out = dict(item)
    task_dir = ROOT / "outputs" / item["task_id"]
    p_str = item.get("patch_path")
    if item.get("missing_sandbox"):
        out.update({"applied": False, "passed": False, "reward": 0.0, "error": "missing sandbox"})
        return out
    patch_path = Path(p_str)
    if not patch_path.read_text().strip():
        out.update({"applied": False, "passed": False, "reward": 0.0, "error": "empty diff"})
        return out
    try:
        ev = V.evaluate_patch_on_task(task_dir, patch_path)
        passed = bool(
            ev["reward"] == 1.0
            and ev["f2p_passed"] == ev["f2p_total"]
            and ev["p2p_passed"] == ev["p2p_total"]
        )
        out.update(
            {
                "applied": True,
                "passed": passed,
                "reward": ev["reward"],
                "f2p_passed": ev["f2p_passed"],
                "f2p_total": ev["f2p_total"],
                "f2p_failed_ids": ev["f2p_failed_ids"],
                "p2p_passed": ev["p2p_passed"],
                "p2p_total": ev["p2p_total"],
                "p2p_failed_count": ev["p2p_total"] - ev["p2p_passed"],
                "pytest_rc": ev["pytest_rc"],
            }
        )
    except Exception as exc:
        msg = str(exc).replace(str(ROOT) + "/", "").replace(str(ROOT), ".")
        out.update({"applied": False, "passed": False, "reward": 0.0, "error": msg[:300]})
    return out


def _tier(per_model: dict[str, dict[str, Any]], overall_p1: float) -> str:
    lite_p1 = per_model.get("gemini-3.5-flash-lite", {}).get("pass_at_1", 0.0)
    flash_p1 = per_model.get("gemini-3-flash", {}).get("pass_at_1", 0.0)
    pro_p1 = per_model.get("gemini-4-pro", {}).get("pass_at_1", 0.0)
    if lite_p1 == 1.0 and flash_p1 == 1.0 and pro_p1 == 1.0:
        return "easy_well_specified (100% pass@1 across all models)"
    if overall_p1 >= 0.70:
        return "easy_to_moderate (most samples pass; occasional edge-case or formatting miss)"
    if overall_p1 >= 0.30:
        return "moderate (differentiates models cleanly)"
    return "hard"


def main() -> int:
    ev_dir = ROOT / "outputs" / "evidence" / "difficulty"
    samples = _collect_samples(ev_dir)
    with ProcessPoolExecutor(max_workers=5) as ex:
        graded = list(ex.map(_grade_one, samples))

    by_task: dict[str, Any] = {}
    by_model_global: dict[str, list[dict[str, Any]]] = {}

    for k in range(1, 6):
        tid = f"task_{k}"
        t_rows = [r for r in graded if r["task_id"] == tid]
        per_model: dict[str, Any] = {}
        for model in ["gemini-3.5-flash-lite", "gemini-3-flash", "gemini-4-pro"]:
            m_rows = sorted(
                [r for r in t_rows if r["model"] == model],
                key=lambda x: x["sample_index"],
            )
            by_model_global.setdefault(model, []).extend(m_rows)
            n = len(m_rows)
            passed = sum(1 for r in m_rows if r.get("passed"))
            per_model[model] = {
                "k_samples": n,
                "passed": passed,
                "pass_at_1": round(passed / n, 4) if n else None,
                "pass_at_k": 1.0 if passed > 0 else 0.0,
                "samples": [
                    {
                        "tag": r["tag"],
                        "applied": r.get("applied"),
                        "passed": r.get("passed"),
                        "reward": r.get("reward"),
                        "f2p": f"{r.get('f2p_passed', 0)}/{r.get('f2p_total', '?')}",
                        "p2p": f"{r.get('p2p_passed', 0)}/{r.get('p2p_total', '?')}",
                        "f2p_failed_ids": r.get("f2p_failed_ids", []),
                        "error": r.get("error"),
                        "diff_lines": r.get("diff_lines"),
                        "untracked_in_src": r.get("untracked_in_src"),
                    }
                    for r in m_rows
                ],
            }
        tot_n = len(t_rows)
        tot_p = sum(1 for r in t_rows if r.get("passed"))
        overall_p1 = round(tot_p / tot_n, 4) if tot_n else 0.0
        by_task[tid] = {
            "per_model": per_model,
            "total_samples": tot_n,
            "total_passed": tot_p,
            "overall_pass_at_1": overall_p1,
            "difficulty_tier": _tier(per_model, overall_p1),
        }

    model_summary = {}
    for model, rows in by_model_global.items():
        n = len(rows)
        p = sum(1 for r in rows if r.get("passed"))
        model_summary[model] = {
            "total_trials": n,
            "passed": p,
            "mean_pass_at_1": round(p / n, 4) if n else None,
        }

    report = {
        "protocol": {
            "sample_1_source": "Recorded G5 cassettes (08_blind_solver_a for flash-lite, 08_blind_solver_b for flash)",
            "additional_samples": "Fresh blind-solver runs inside isolated /tmp/sf_diff_* Click 8.5.0 worktrees",
            "evaluator": "specforge.validate.evaluate_patch_on_task (full F2P + P2P suite)",
        },
        "model_summary": model_summary,
        "tasks": by_task,
    }
    out_path = ROOT / "outputs" / "reports" / "difficulty.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n")

    lines = ["# Difficulty Calibration Summary", ""]
    for model, s in model_summary.items():
        lines.append(f"- **{model}**: {s['passed']}/{s['total_trials']} passed (mean pass@1 = {s['mean_pass_at_1']})")
    lines.append("")
    for tid, t in by_task.items():
        m = t["per_model"]
        lines.append(
            f"- **{tid}**: flash-lite {m['gemini-3.5-flash-lite']['passed']}/3 ({m['gemini-3.5-flash-lite']['pass_at_1']}), "
            f"flash {m['gemini-3-flash']['passed']}/3 ({m['gemini-3-flash']['pass_at_1']}), "
            f"pro {m['gemini-4-pro']['passed']}/1 ({m['gemini-4-pro']['pass_at_1']}) -> {t['difficulty_tier']}"
        )
    summary_txt = "\n".join(lines) + "\n"
    (ev_dir / "summary.txt").write_text(summary_txt)
    print(summary_txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
