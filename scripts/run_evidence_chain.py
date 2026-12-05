#!/usr/bin/env python3
"""G9: Build Requirement-Level Evidence Chain (`outputs/reports/requirement_evidence.{json,md}`).

For every requirement R1..R8 across task_1..task_5:
  (a) Mapped F2P tests (G3 traceability)
  (b) Exclusive mutants killed ONLY because of Rk's tests
  (c) Spec-necessity ablation (remove Rk from instruction.md -> run blind solver -> check if Rk's tests fail)
  (d) Test-necessity (surviving mutants baseline -> without Rk's tests)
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

from specforge import evidence_chain as EC
from specforge import llm as L
from specforge import validate as V


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Requirement-Level Evidence Chain (G9).")
    ap.add_argument("--ablate-per-task", type=int, default=3, help="Number of requirements per task to run live spec-necessity ablation on (0 to skip, 8 for all)")
    ap.add_argument("--replay", action="store_true", help="Replay ablation cassettes offline")
    ap.add_argument("--cassettes", default=str(ROOT / "cassettes_ablation"))
    args = ap.parse_args()

    L.load_dotenv_clean(ROOT)
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_API_KEY_ENV", "GEMINI_API_KEY")
    os.environ.setdefault("SPECFORGE_BLIND_SOLVER_A_MODEL", "gemini-3.5-flash-lite")

    out_root = ROOT / "outputs"
    tdirs = sorted(p for p in out_root.glob("task_*") if p.is_dir())
    client = L.CassetteClient(Path(args.cassettes), replay=args.replay, model="gemini-3.5-flash-lite", root=ROOT, max_calls=50, max_output_tokens=8192)

    t0 = time.time()
    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "ablation_mode": "replay" if args.replay else "live_gemini_api",
        "tasks": {},
    }

    for td in tdirs:
        print(f"[evidence_chain] Computing deterministic traceability + mutation attribution for {td.name} ...", flush=True)
        entry = EC.compute_task_deterministic_chain(td)
        if args.ablate_per_task > 0:
            # Prefer requirements that have exclusive mutants first so ablation tests high-signal requirements
            ranked_rks = sorted(
                entry["requirements"].keys(),
                key=lambda rk: (-entry["requirements"][rk]["exclusive_mutants_count"], rk),
            )[: args.ablate_per_task]
            print(f"  [ablation] Running spec-necessity ablation on {td.name}: {ranked_rks} ...", flush=True)
            EC.run_spec_necessity_ablation(td, entry, client, req_ids=ranked_rks)
            for rk in ranked_rks:
                ab = entry["requirements"][rk]["ablation"]
                print(f"    {td.name} {rk}: {ab['verdict']} (rk_failed={ab.get('rk_tests_failed_count', 'n/a')})", flush=True)
        report["tasks"][td.name] = entry

    # Compute summary stats
    total_reqs = 0
    reqs_with_f2p = 0
    reqs_with_exclusive_mut = 0
    ablated_total = 0
    spec_necessary_cnt = 0
    guessable_cnt = 0
    for t in report["tasks"].values():
        for r in t["requirements"].values():
            total_reqs += 1
            if r["mapped_f2p_count"] > 0:
                reqs_with_f2p += 1
            if r["test_necessary"]:
                reqs_with_exclusive_mut += 1
            if r["ablation"] is not None:
                ablated_total += 1
                if r["ablation"]["spec_necessary"]:
                    spec_necessary_cnt += 1
                else:
                    guessable_cnt += 1

    report["summary"] = {
        "total_requirements": total_reqs,
        "mapped_to_f2p": reqs_with_f2p,
        "with_exclusive_mutants_test_necessary": reqs_with_exclusive_mut,
        "ablated_requirements": ablated_total,
        "spec_necessary_count": spec_necessary_cnt,
        "guessable_count": guessable_cnt,
        "llm_stats": client.stats,
        "elapsed_seconds": round(time.time() - t0, 1),
    }

    (out_root / "reports" / "requirement_evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    (out_root / "reports" / "requirement_evidence.md").write_text(EC.render_markdown(report))
    print(f"[evidence_chain] Done: {json.dumps(report['summary'], indent=2)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
