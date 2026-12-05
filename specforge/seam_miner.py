"""Stages 01 & 02: Baseline Verification, AST Seam Miner, and Upstream Blacklist."""
from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path
from typing import Any


def verify_baseline(repo_dir: Path, expected_commit: str) -> dict[str, Any]:
    """Verify target repo git state, exact 40-char commit hash, and license."""
    if not (repo_dir / ".git").exists():
        raise RuntimeError(f"Not a git repository: {repo_dir}")
    resolved = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", f"{expected_commit}^{{commit}}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if len(resolved) != 40:
        raise RuntimeError(f"Expected 40-char commit SHA, got: {resolved!r}")

    status = subprocess.run(
        ["git", "-C", str(repo_dir), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    pyproject = subprocess.run(
        ["git", "-C", str(repo_dir), "show", f"{resolved}:pyproject.toml"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    license_match = re.search(r'license\s*=\s*"([^"]+)"', pyproject)
    return {
        "repo": "pallets/click",
        "commit": resolved,
        "working_tree_clean": status == "",
        "license": license_match.group(1) if license_match else "BSD-3-Clause",
    }


def _git_show(repo_dir: Path, rev_path: str) -> str:
    p = subprocess.run(
        ["git", "-C", str(repo_dir), "show", rev_path],
        capture_output=True,
        text=True,
    )
    return p.stdout if p.returncode == 0 else ""


def _upstream_main_record(repo_dir: Path) -> dict[str, Any]:
    """Recorded (not live) origin/main snapshot from outputs/reports/upstream_freshness.json,
    produced by scripts/upstream_freshness.py. Keeps replay deterministic and offline."""
    fp = Path(__file__).resolve().parent.parent / "outputs" / "reports" / "upstream_freshness.json"
    if not fp.is_file():
        return {"source": "upstream_main", "recorded": False}
    d = json.loads(fp.read_text())
    return {
        "source": "upstream_main",
        "recorded": True,
        "origin_main_sha": d["origin_main_sha"],
        "fetched_at_utc": d["fetched_at_utc"],
        "commits_after_base": d["commits_8_5_0_to_origin_main"],
        "any_collision_review": d["any_collision_review"],
        "per_task_verdict": {t: e["verdict"] for t, e in d["tasks"].items()},
    }


def mine_seams_and_blacklist(repo_dir: Path, base_commit: str) -> dict[str, Any]:
    """Extract AST extension seams at `base_commit` and build upstream feature blacklist."""
    modules = [
        "src/click/types.py",
        "src/click/core.py",
        "src/click/termui.py",
        "src/click/formatting.py",
        "src/click/testing.py",
        "src/click/decorators.py",
        "src/click/shell_completion.py",
    ]
    seams: list[dict[str, Any]] = []
    for mod in modules:
        src = _git_show(repo_dir, f"{base_commit}:{mod}")
        if not src:
            continue
        tree = ast.parse(src, filename=mod)
        classes: list[dict[str, Any]] = []
        top_funcs: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    n.name
                    for n in node.body
                    if isinstance(n, ast.FunctionDef) and not n.name.startswith("__")
                ]
                bases = [ast.unparse(b) for b in node.bases]
                classes.append(
                    {
                        "name": node.name,
                        "bases": bases,
                        "lineno": node.lineno,
                        "public_methods": methods[:15],
                    }
                )
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                top_funcs.append(node.name)
        seams.append(
            {
                "module": mod,
                "subsystem": Path(mod).stem,
                "classes": classes,
                "functions": top_funcs,
            }
        )

    # Mine upstream blacklist from CHANGES.md (8.5.0 & prior) + commits after base_commit
    changes = _git_show(repo_dir, f"{base_commit}:CHANGES.md")
    recent_section = changes.split("## Version 8.3.0")[0] if "## Version 8.3.0" in changes else changes[:6000]
    code_tokens = sorted(set(re.findall(r"`([A-Za-z_][A-Za-z0-9_().=]*)`", recent_section)))

    post_commits: list[str] = []
    for ref in ("8.5.1", "origin/main", "main"):
        log_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "log", "--oneline", f"{base_commit}..{ref}"],
            capture_output=True,
            text=True,
        )
        if log_proc.returncode == 0 and log_proc.stdout.strip():
            post_commits.extend(log_proc.stdout.strip().splitlines())

    banned_features = [
        "powershell shell completion",
        "Argument(help=...)",
        "Positional arguments help section",
        "custom_version_option",
        "_click_default_help",
        "Option.get_help_spec",
        "click.Path generic path_type",
        "unstyle full CSI grammar",
    ]
    return {
        "base_commit": base_commit,
        "upstream_main": _upstream_main_record(repo_dir),
        "seams": seams,
        "upstream_blacklist": {
            "banned_features": banned_features,
            "banned_identifiers": [
                "custom_version_option", "get_help_spec", "_click_default_help",
                "PowerShellComplete", "powershell_source", "context_settings",
            ],
            "recent_changelog_identifiers": code_tokens[:60],
            "post_base_commits": sorted(set(post_commits))[:40],
        },
    }


if __name__ == "__main__":
    import sys

    r = Path(sys.argv[1]).resolve()
    c = sys.argv[2]
    info = verify_baseline(r, c)
    mined = mine_seams_and_blacklist(r, info["commit"])
    print(json.dumps({"baseline": info, "seams_count": len(mined["seams"])}, indent=2))
