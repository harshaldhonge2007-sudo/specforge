"""Stage 09: 5×5 Cross-Task Orthogonality Matrix, Ledger Writer, and Showcase Sync."""
from __future__ import annotations

import ast
import json
import re
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import validate as V


def _patch_symbols_and_files(repo_dir: Path, base_commit: str, patch_path: Path) -> tuple[set[str], set[str]]:
    """Extract modified file paths and newly/modified AST symbol names for Jaccard comparison."""
    files: set[str] = set()
    symbols: set[str] = set()
    cur_file = ""
    for line in patch_path.read_text().splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            files.add(cur_file)
        elif line.startswith("+") and not line.startswith("+++"):
            for m in re.finditer(r"\b(?:class|def)\s+([A-Za-z_][A-Za-z0-9_]*)", line[1:]):
                symbols.add(f"{cur_file}::{m.group(1)}")
            for m in re.finditer(r"^([A-Z_][A-Z0-9_]*)\s*(?::|=)", line[1:].strip()):
                symbols.add(f"{cur_file}::{m.group(1)}")
    if not symbols:
        symbols = set(files)
    return files, symbols


def _eval_cell(args: tuple[Path, Path, Path]) -> dict[str, Any]:
    dst_task, patch_i, repo_dir = args
    return V.evaluate_patch_on_task(dst_task, patch_i, repo_dir=repo_dir)


def compute_orthogonality_matrix(
    task_dirs: list[Path],
    *,
    repo_dir: Path = V.CLICK,
) -> dict[str, Any]:
    from concurrent.futures import ProcessPoolExecutor

    labels = [d.name for d in task_dirs]
    cfg0 = tomllib.loads((task_dirs[0] / "task.toml").read_text())
    base_commit = cfg0["metadata"]["base_commit"]

    file_sets: list[set[str]] = []
    sym_sets: list[set[str]] = []
    for d in task_dirs:
        fset, sset = _patch_symbols_and_files(repo_dir, base_commit, d / "solution" / "solution.patch")
        file_sets.append(fset)
        sym_sets.append(sset)

    pairs = [
        (dst_task, src_task / "solution" / "solution.patch", repo_dir)
        for src_task in task_dirs
        for dst_task in task_dirs
    ]
    with ProcessPoolExecutor(max_workers=min(5, len(pairs))) as ex:
        evals = list(ex.map(_eval_cell, pairs))

    cells: list[list[dict[str, Any]]] = []
    diagonal_all_pass = True
    off_diagonal_all_fail = True

    idx = 0
    for i, src_task in enumerate(task_dirs):
        row: list[dict[str, Any]] = []
        for j, dst_task in enumerate(task_dirs):
            ev = evals[idx]
            idx += 1
            is_diag = i == j
            observed = "PASS" if ev["reward"] == 1.0 else "FAIL"
            if is_diag and ev["reward"] != 1.0:
                diagonal_all_pass = False
            if not is_diag and ev["reward"] != 0.0:
                off_diagonal_all_fail = False

            union_sym = sym_sets[i] | sym_sets[j]
            sym_jaccard = len(sym_sets[i] & sym_sets[j]) / len(union_sym) if union_sym else 0.0
            union_file = file_sets[i] | file_sets[j]
            file_jaccard = len(file_sets[i] & file_sets[j]) / len(union_file) if union_file else 0.0

            row.append(
                {
                    "oracle_task": labels[i],
                    "tests_task": labels[j],
                    "expected": "pass" if is_diag else "fail",
                    "observed": observed,
                    "reward": ev["reward"],
                    "f2p_passed": ev["f2p_passed"],
                    "f2p_total": ev["f2p_total"],
                    "symbol_jaccard": round(sym_jaccard, 2),
                    "file_jaccard": round(file_jaccard, 2),
                    "jaccard": f"{sym_jaccard:.2f} sym / {file_jaccard:.2f} file",
                    "jaccardScore": round(sym_jaccard, 2),
                }
            )
        cells.append(row)

    return {
        "generated_at": "deterministic-base-8b19813f2bfc",
        "labels": labels,
        "diagonal_all_pass": diagonal_all_pass,
        "off_diagonal_all_fail": off_diagonal_all_fail,
        "orthogonal": diagonal_all_pass and off_diagonal_all_fail,
        "cells": cells,
    }


def write_ledger(task_dirs: list[Path], out_jsonl: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for d in task_dirs:
        cfg = tomllib.loads((d / "task.toml").read_text())
        gauntlet = json.loads((d / "reports" / "gauntlet.json").read_text())
        g = gauntlet["gates"]
        solvers = g["G5"].get("solvers", {})
        s_vals = [
            f"{v['reward']:.2f}" for _, v in sorted(solvers.items())
        ]
        blind_str = " / ".join(s_vals) if s_vals else "N/A"
        # Ledger passes if G5 passed
        blind_pip = "PASS" if g["G5"]["pass"] else "FAIL"
        row = {
            "task": d.name,
            "slug": cfg["metadata"]["slug"],
            "title": cfg["task"]["description"],
            "subsystem": cfg["metadata"]["subsystem"],
            "base_commit": cfg["metadata"]["base_commit"],
            "f2p_count": g["G1"]["nop"]["f2p_total"],
            "p2p_count": g["G1"]["nop"]["p2p_total"],
            "nop": f"{g['G1']['nop']['reward']:.1f}",
            "oracle": f"{g['G1']['oracle_runs'][0]['reward']:.1f}",
            "oracle3x": "PASS" if g["G1"]["oracle_deterministic_3x"] else "FAIL",
            "mutationPct": g["G4"]["kill_pct"],
            "mutationKillRate": g["G4"]["kill_rate"],
            "blindSolverAB": blind_pip,
            "blindSolverDetail": blind_str,
            "realism": f"{g['G6']['average']:.1f}/5.0",
            "harborLint": "PASS" if g["G0"]["harbor_lint_clean"] else "FAIL",
            "manualEdits": 0,
            "gates": {k: ("PASS" if v["pass"] else "FAIL") for k, v in g.items()},
        }
        rows.append(row)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return rows


if __name__ == "__main__":
    outputs_root = Path(sys.argv[1]).resolve()
    tdirs = sorted(p for p in outputs_root.glob("task_*") if p.is_dir())
    mat = compute_orthogonality_matrix(tdirs)
    (outputs_root / "reports").mkdir(exist_ok=True)
    (outputs_root / "reports" / "matrix.json").write_text(json.dumps(mat, indent=2) + "\n")
    ledger = write_ledger(tdirs, outputs_root / "ledger.jsonl")
    print(json.dumps({"orthogonal": mat["orthogonal"], "tasks": len(ledger)}, indent=2))
    sys.exit(0 if mat["orthogonal"] else 1)
