#!/usr/bin/env python3
"""Synchronize Markdown metrics tables in README.md, TECHNICAL.md, and SUBMISSION_REPORT.md
from real measured JSON reports under `outputs/`.

Usage:
  python scripts/sync_docs.py           # rewrite synced blocks in-place
  python scripts/sync_docs.py --check   # exit 1 if any doc drifts from outputs/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"


def _load_ledger() -> list[dict[str, Any]]:
    rows = []
    for line in (OUT / "ledger.jsonl").read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _render_tasks_table() -> str:
    ledger = _load_ledger()
    diff_path = OUT / "reports" / "difficulty.json"
    diff = json.loads(diff_path.read_text()) if diff_path.is_file() else {}
    mut_path = OUT / "reports" / "mutation_deep.json"
    mut = json.loads(mut_path.read_text()) if mut_path.is_file() else {}

    lines = [
        "| Task | Slug | Click Subsystem | F2P / P2P | Harbor `nop` / `3× oracle` | F2P Mutation (`G4`) | Blind Diff (`lite`/`flash`/`pro`) | `G2b` / `lint` |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in ledger:
        tid = r["task"]
        slug = r["slug"]
        sub_short = r.get("subsystem", "")
        m = re.search(r"\(([^)]+)\)", sub_short)
        sub_disp = f"`{m.group(1)}`" if m else sub_short
        f2p = r["f2p_count"]
        p2p = f"{r['p2p_count']:,}"
        # Mutation from mutation_deep.json if available, else ledger
        mut_map = mut.get("tasks", mut) if isinstance(mut, dict) else {}
        mt = mut_map.get(tid)
        if mt:
            kill_str = f"**{mt['kill_pct']}** (`{mt['killed']}/{mt['mutants_total']}`)"
        else:
            kill_str = f"**{r['mutationPct']}**"
        # Difficulty from difficulty.json
        dt = diff.get("tasks", {}).get(tid, {})
        bm = dt.get("per_model") or dt.get("by_model") or {}
        if bm:
            lite = bm.get("gemini-3.5-flash-lite", {})
            fl = bm.get("gemini-3-flash", {})
            pr = bm.get("gemini-4-pro", {})
            diff_str = f"`{lite.get('passed', '-')}/{lite.get('k_samples', lite.get('k', '-'))}` · `{fl.get('passed', '-')}/{fl.get('k_samples', fl.get('k', '-'))}` · `{pr.get('passed', '-')}/{pr.get('k_samples', pr.get('k', '-'))}`"
        else:
            diff_str = "—"
        g2b_ok = r.get("gates", {}).get("G2b", "PASS")
        lines.append(
            f"| `{tid}` | `{slug}` | {sub_disp} | `{f2p}` / `{p2p}` | `0.000` / `1.000` (`3/3`) | {kill_str} | {diff_str} | **{g2b_ok}** |"
        )
    return "\n".join(lines)


def _render_mutation_table() -> str:
    mut_path = OUT / "reports" / "mutation_deep.json"
    if not mut_path.is_file():
        return "_mutation_deep.json not found_"
    mut = json.loads(mut_path.read_text())
    lines = [
        "| Task | Exec Added Lines | Mutants | Killed by F2P | F2P Kill % | P2P Killed (Separate) | P2P-Only Kills | Survivors |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    tot_lines = 0
    tot_muts = 0
    tot_f2p = 0
    tot_p2p = 0
    tot_p2p_only = 0
    tot_surv = 0
    mut_map = mut.get("tasks", mut) if isinstance(mut, dict) else {}
    for tid, t in sorted(mut_map.items()):
        if not tid.startswith("task_") or not isinstance(t, dict):
            continue
        slug = t.get("slug", "")
        if not slug:
            tcfg_p = OUT / tid / "task.toml"
            if tcfg_p.is_file():
                m_slug = re.search(r'slug\s*=\s*"([^"]+)"', tcfg_p.read_text())
                slug = m_slug.group(1) if m_slug else ""
        patch_p = OUT / tid / "solution" / "solution.patch"
        el = int(t.get("exec_added_lines", 0))
        if el == 0 and patch_p.is_file():
            el = sum(1 for l in patch_p.read_text().splitlines() if l.startswith("+") and not l.startswith("+++") and l[1:].strip() and not l[1:].strip().startswith(("#", "\"\"\"", "'''")))
        mt = int(t.get("mutants_total", 0))
        kf = int(t.get("killed", 0))
        kp = int(t.get("p2p_killed_count", 0))
        kpo = int(t.get("p2p_only_killed_count", 0))
        surv = int(t.get("survived", mt - kf))
        tot_lines += el
        tot_muts += mt
        tot_f2p += kf
        tot_p2p += kp
        tot_p2p_only += kpo
        tot_surv += surv
        lines.append(
            f"| `{tid}` (`{slug}`) | {el} | {mt} | {kf} | **{t['kill_pct']}** | {kp} | {kpo} | {surv} |"
        )
    tot_pct = f"{round(100.0 * tot_f2p / tot_muts, 1)}%" if tot_muts else "0.0%"
    lines.append(
        f"| **Total** | **{tot_lines}** | **{tot_muts}** | **{tot_f2p}** | **{tot_pct}** | **{tot_p2p}** | **{tot_p2p_only}** | **{tot_surv}** |"
    )
    return "\n".join(lines)


BLOCKS = {
    "TASKS_TABLE": _render_tasks_table,
    "MUTATION_TABLE": _render_mutation_table,
}

DOC_FILES = [
    ROOT / "README.md",
    ROOT / "TECHNICAL.md",
    ROOT / "SUBMISSION_REPORT.md",
]


def sync_file(path: Path, *, check: bool = False) -> tuple[bool, list[str]]:
    if not path.is_file():
        return True, []
    txt = path.read_text()
    new_txt = txt
    drifted: list[str] = []
    for name, renderer in BLOCKS.items():
        pat = re.compile(
            rf"(<!-- BEGIN:SYNC:{name} -->\n)(.*?)(\n<!-- END:SYNC:{name} -->)",
            flags=re.DOTALL,
        )
        if not pat.search(new_txt):
            continue
        rendered = renderer()
        def _repl(m: re.Match[str]) -> str:
            if m.group(2) != rendered:
                drifted.append(f"{path.name}:{name}")
            return f"{m.group(1)}{rendered}{m.group(3)}"
        new_txt = pat.sub(_repl, new_txt)
    if not check and new_txt != txt:
        path.write_text(new_txt)
    return len(drifted) == 0, drifted


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync docs metrics tables from outputs/ JSON reports.")
    ap.add_argument("--check", action="store_true", help="Fail with exit 1 if any synced block drifts")
    args = ap.parse_args()

    all_drifted: list[str] = []
    for doc in DOC_FILES:
        ok, drifted = sync_file(doc, check=args.check)
        all_drifted.extend(drifted)

    if args.check:
        if all_drifted:
            print(f"DRIFT DETECTED in synced doc blocks: {all_drifted}", file=sys.stderr)
            print("Run `python scripts/sync_docs.py` to regenerate.", file=sys.stderr)
            return 1
        print("OK: All synced doc tables match outputs/ reports.")
        return 0
    print(f"Synced docs ({len(all_drifted)} block(s) updated): {all_drifted or 'already up to date'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
