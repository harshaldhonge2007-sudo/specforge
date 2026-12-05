"""Phase 3: Deep patch-scoped mutation runner (F2P kills + separate P2P kills + survivor dump)."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from specforge import gauntlet as G


def _run_task(k: int) -> tuple[str, dict]:
    td = ROOT / "outputs" / f"task_{k}"
    rep = G.g4_mutation(td, max_mutants=60, check_p2p=True, write_report=False)
    return f"task_{k}", rep


def main() -> int:
    with ProcessPoolExecutor(max_workers=5) as ex:
        res = dict(ex.map(_run_task, range(1, 6)))

    out_json = ROOT / "outputs" / "reports" / "mutation_deep.json"
    out_json.write_text(json.dumps(res, indent=2) + "\n")
    lines: list[str] = []
    for k, r in res.items():
        hdr = (
            f"=== {k}: F2P kill {r['killed']}/{r['mutants_total']} ({r['kill_pct']}) pass={r['pass']} "
            f"| P2P killed={r['p2p_killed_count']} (P2P-only={r['p2p_only_killed_count']}) ==="
        )
        print(hdr)
        lines.append(hdr)
        for s in r["survivors"]:
            row = (
                f"  SURV {s['id']} {s['file']}:{s['line']} [{s['operator']}] "
                f"p2p_killed={s.get('killed_by_p2p')} ({s.get('p2p_killer_test')}) "
                f"| {s['original']} -> {s['mutated']}"
            )
            print(row)
            lines.append(row)
    (ROOT / "outputs" / "evidence" / "mutation_deep_raw.txt").write_text("\n".join(lines) + "\n")
    return 0 if all(r["pass"] for r in res.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
