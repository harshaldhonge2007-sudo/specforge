"""Phase 1: upstream freshness check. For each task, git-grep origin/main (src, tests, docs,
CHANGES.md) and the 8.5.0..origin/main log for the task's public names, plus `gh` search of
issues/PRs. Writes outputs/reports/upstream_freshness.json. Network is dev-tooling only."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLICK = ROOT / "click"
BASE = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"

# (task, regex-for-git-grep -E, human label)
NAMES = {
    "task_1": [(r"DurationParamType", "DurationParamType"), (r"click\.DURATION|\bDURATION\b", "DURATION"),
               (r"class .*Duration", "class *Duration*")],
    "task_2": [(r"conflicts_with", "conflicts_with"), (r"\brequires\s*[:=]", "requires= / requires:")],
    "task_3": [(r"max_attempts", "max_attempts")],
    "task_4": [(r"help_group", "help_group"), (r"write_grouped_dl", "write_grouped_dl")],
    "task_5": [(r"def json\(", "Result.json (def json()"), (r"result\.json\(|Result\.json", "result.json(")],
}
GH_QUERIES = {
    "task_1": ["Duration type", "timedelta param type"],
    "task_2": ["conflicts_with", "mutually exclusive options", "dependent options requires"],
    "task_3": ["prompt max_attempts", "prompt retry limit"],
    "task_4": ["help_group", "option groups help", "group options in help"],
    "task_5": ["Result.json", "CliRunner json output"],
}
PATHS = ["src", "tests", "docs", "CHANGES.md", "README.md", "examples"]


def git(*args: str) -> str:
    p = subprocess.run(["git", "-C", str(CLICK), *args], capture_output=True, text=True)
    return p.stdout


def grep_at(rev: str, pattern: str) -> list[str]:
    out = git("grep", "-n", "-E", pattern, rev, "--", *PATHS)
    return [l for l in out.splitlines() if l.strip()]


def gh_search(kind: str, q: str) -> list[dict]:
    p = subprocess.run(["gh", kind, "list", "-R", "pallets/click", "--search", q, "--state", "all",
                        "--limit", "10", "--json", "number,title,state,url"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        return [{"error": p.stderr.strip()[:200]}]
    return json.loads(p.stdout or "[]")


def main() -> int:
    origin_main = git("rev-parse", "origin/main").strip()
    log = git("log", "--oneline", f"{BASE}..origin/main").splitlines()
    unreleased = git("show", "origin/main:CHANGES.md")[:6000]
    report = {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pinned_base": BASE,
        "origin_main_sha": origin_main,
        "origin_main_commit_date": git("log", "-1", "--format=%cI", "origin/main").strip(),
        "tags_after_8_5_0": [t for t in git("tag", "--sort=creatordate").split() if t == "8.5.1"],
        "commits_8_5_0_to_origin_main": len(log),
        "changes_md_head_origin_main": unreleased.splitlines()[:40],
        "tasks": {},
    }
    any_hit = False
    for task, pats in NAMES.items():
        entry = {"names": [], "gh": {}}
        for pat, label in pats:
            base_hits = grep_at(BASE, pat)
            main_hits = grep_at("origin/main", pat)
            # a "new" hit = present on origin/main but absent at pinned base
            base_set = {h.split(":", 2)[2] for h in base_hits if h.count(":") >= 2}
            new_hits = [h for h in main_hits if h.count(":") >= 2 and h.split(":", 2)[2] not in base_set]
            entry["names"].append({"pattern": pat, "label": label, "hits_at_base": len(base_hits),
                                   "hits_at_origin_main": len(main_hits), "new_on_main": new_hits[:20]})
            if new_hits:
                any_hit = True
        for kind in ("issue", "pr"):
            for q in GH_QUERIES[task]:
                entry["gh"][f"{kind}:{q}"] = gh_search(kind, q)
        entry["verdict"] = "COLLISION_REVIEW" if any(n["new_on_main"] for n in entry["names"]) else "NO_HITS_ON_MAIN"
        report["tasks"][task] = entry
    report["any_collision_review"] = any_hit
    out = ROOT / "outputs/reports/upstream_freshness.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({t: e["verdict"] for t, e in report["tasks"].items()}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
