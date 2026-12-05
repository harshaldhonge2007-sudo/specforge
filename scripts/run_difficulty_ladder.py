#!/usr/bin/env python3
"""G2: Run Difficulty Ladder & Complexity Amplifier (`outputs/reports/difficulty_ladder.json`).

Evaluates baseline difficulty from `outputs/reports/difficulty.json`, then runs SpecForge's
Complexity Amplifier on Easy tasks (`task_5` and `task_3`) into `outputs_amplified/` with
recorded cassettes under `cassettes_amplified/`, measuring before-vs-after pass@1 across
two model sizes (`gemini-3.5-flash-lite` and `gemini-3.8-flash`, k=3 each).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from specforge import amplifier as AMP
from specforge import difficulty as DIFF
from specforge import llm as L
from specforge import validate as V

COMMIT = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"

GUIDANCE_MAP = {
    "task_5": (
        "Amplify `Result.json()` into a multi-file testing & output utility touching BOTH "
        "`src/click/testing.py` AND `src/click/utils.py` (or `src/click/core.py`): "
        "add `Result.json(*, strict=True, **kwargs)` PLUS `Result.ndjson(**kwargs)` for "
        "newline-delimited JSON streams AND `CliRunner.invoke_json(cli, args=None, *, expected_exit_code=0, **invoke_kwargs)` "
        "that enforces exit code, preserves stderr isolation, and integrates cleanly with `runner.charset` and `Result`."
    ),
    "task_3": (
        "Amplify `click.prompt(max_attempts=...)` across `src/click/termui.py` AND `src/click/core.py`: "
        "expose `prompt_max_attempts: int | None = None` on `click.Option` (and `@click.option`), "
        "forward it cleanly when `Option.prompt_for_value(ctx)` invokes `click.prompt`, reject invalid values "
        "in `Option.__init__`, conditionally serialize `prompt_max_attempts` in `Option.to_info_dict()` only when set, "
        "and ensure `ParameterSource.PROMPT` vs `DEFAULT_MAP`/`ENVIRONMENT` precedence is preserved."
    ),
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run G2 Complexity Amplifier & Difficulty Ladder.")
    ap.add_argument("--tasks", nargs="+", default=["task_5", "task_3"])
    ap.add_argument("--max-rounds", type=int, default=1)
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()

    L.load_dotenv_clean(ROOT)
    os.environ.setdefault("SPECFORGE_GENERATOR_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_GENERATOR_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_REPAIR_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_REPAIR_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_MODEL", "gemini-3.5-flash-lite")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_B_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_B_MODEL", "gemini-3.5-flash-lite")

    out_amp = ROOT / "outputs_amplified"
    out_amp.mkdir(parents=True, exist_ok=True)
    cas_amp = ROOT / "cassettes_amplified"
    client = L.CassetteClient(cas_amp, replay=args.replay, model="gemini-3.5-flash-lite", root=ROOT, max_calls=60, max_output_tokens=12288)

    base_diff = json.loads((ROOT / "outputs" / "reports" / "difficulty.json").read_text())
    t0 = time.time()
    entries: list[dict[str, Any]] = []

    for tid in args.tasks:
        src_dir = ROOT / "outputs" / tid
        dst_dir = out_amp / f"{tid}_amplified"
        base_entry = base_diff.get("tasks", {}).get(tid, {})
        base_bm = base_entry.get("per_model") or base_entry.get("by_model") or {}
        base_passed = sum(v.get("passed", 0) for v in base_bm.values())
        base_total = sum(v.get("k_samples", v.get("k", 0)) for v in base_bm.values())
        base_p1 = round(base_passed / max(1, base_total), 4)
        base_added = sum(
            1 for l in (src_dir / "solution" / "solution.patch").read_text().splitlines()
            if l.startswith("+") and not l.startswith("+++")
        )
        print(f"[ladder] Amplifying {tid} (baseline pass@1={base_p1}, added_lines={base_added}) ...", flush=True)
        res = AMP.amplify_task(
            src_dir,
            dst_dir,
            client,
            base_commit=COMMIT,
            max_rounds=args.max_rounds,
            extra_guidance=GUIDANCE_MAP.get(tid, ""),
        )
        fin = res.get("final") or {}
        entries.append({
            "task_id": tid,
            "before": {
                "overall_pass_at_1": base_p1,
                "tier": DIFF.classify_tier(base_p1),
                "added_lines": base_added,
                "by_model": {m: {"passed": v["passed"], "k": v["k"], "pass_at_1": v["pass_at_1"]} for m, v in base_bm.items()},
            },
            "after": fin,
            "amplification": res,
        })
        print(f"  -> after: packaged={fin.get('packaged')} gauntlet={fin.get('gauntlet_pass')} G7={fin.get('G7')}", flush=True)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "replay" if args.replay else "live_gemini_api",
        "entries": entries,
        "llm_stats": client.stats,
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    dest = ROOT / "outputs" / "reports" / "difficulty_ladder.json"
    dest.write_text(json.dumps(report, indent=2) + "\n")
    print(f"[ladder] Wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
