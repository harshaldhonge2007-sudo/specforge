"""Stage 03b: Automated Feature Ideator & Deterministic Funnel Filter (G1).

Proposes >=15 novel candidate features for `pallets/click` @ 8.5.0 using mined AST seams,
upstream blacklist, and change-type taxonomy, records the ideation LLM call as a
SHA-256-verified cassette, and applies purely deterministic filters:
  1. Schema & target-file existence validation against pinned base commit
  2. Upstream collision check (git grep against origin/main, 8.5.1, and blacklist)
  3. Symbol/name Jaccard deduplication against peers (and optionally baseline tasks)
  4. Difficulty-aware ranking & pairwise-disjoint (subsystem x change_type) selection

Emits a complete funnel report (`funnel.json`) documenting every candidate's outcome
and rejection reason.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from . import llm as L

CHANGE_TYPES = [
    "new_param_type",
    "declarative_validation",
    "cross_module_integration",
    "precedence_state_semantics",
    "help_formatting",
    "testing_utilities",
    "shell_completion",
    "error_diagnostics",
    "command_dispatch",
    "interactive_prompt",
]

BASELINE_PUBLIC_SYMBOLS = {
    "durationparamtype", "duration", "requires", "conflicts_with",
    "max_attempts", "help_group", "write_grouped_dl", "json",
}

DIFFICULTY_RANK = {"hard": 3, "medium": 2, "easy": 1}


def ideator_prompt(mined: dict[str, Any], *, count: int = 18, seed: int = 2) -> tuple[str, str]:
    sys_p = (
        "You are Stage 03 (Feature Ideator) of SpecForge, an automated coding benchmark factory "
        "for `pallets/click` 8.5.0. Emit ONLY valid JSON containing a top-level key `candidates` "
        f"(a list of at least {count} realistic, non-trivial NEW feature proposals for Click 8.5.0). "
        "Every proposal must be a genuine new feature or behavior change (NO bug fixes, NO features "
        "already in Click 8.5.0 / 8.5.1 / main, NO trivial 5-line wrappers). Prefer features that "
        "touch 2+ files or integrate across existing Click mechanisms (Context, ParameterSource, "
        "default_map, envvar, help formatting, to_info_dict, shell completion, error diagnostics)."
    )
    seams_compact = [
        {
            "module": s["module"],
            "subsystem": s["subsystem"],
            "classes": [{"name": c["name"], "methods": c["public_methods"][:8]} for c in s["classes"][:8]],
            "functions": s["functions"][:12],
        }
        for s in mined.get("seams", [])
    ]
    usr_p = (
        f"## Ideation Seed: {seed}\n"
        f"## Allowed Change Types\n{json.dumps(CHANGE_TYPES, indent=2)}\n\n"
        f"## Click 8.5.0 AST Seams\n{json.dumps(seams_compact, indent=2)}\n\n"
        f"## Upstream Blacklist & Post-8.5.0 Commits (OFF-LIMITS)\n"
        f"{json.dumps(mined.get('upstream_blacklist', {}), indent=2)}\n\n"
        "## Existing Baseline Tasks to Avoid Duplicating\n"
        "DurationParamType/DURATION, Option(requires/conflicts_with), prompt(max_attempts), "
        "Option(help_group)/write_grouped_dl, Result.json().\n\n"
        "Emit JSON:\n"
        '{\n  "candidates": [\n    {\n'
        '      "title": "...",\n'
        '      "slug": "snake_case_slug",\n'
        '      "subsystem": "Human Subsystem Name (click.<mod>)",\n'
        '      "subsystem_key": "types|core|termui|formatting|testing|decorators|shell_completion|utils|exceptions|parser",\n'
        '      "change_type": "<one of Allowed Change Types>",\n'
        '      "public_names": ["ClassOrFuncOrParam", ...],\n'
        '      "why_maintainer_accepts": "...",\n'
        '      "target_files": ["src/click/...", ...],\n'
        '      "interaction_points": ["Context.default_map", ...],\n'
        '      "expected_difficulty": "Medium" | "Hard" | "Easy",\n'
        '      "seed_brief": "Detailed 2-4 sentence behavioral brief describing public API, interactions, and edge cases."\n'
        "    }\n  ]\n}"
    )
    return sys_p, usr_p


def _tokenize_symbols(names: list[str], slug: str, title: str) -> set[str]:
    raw = " ".join(names) + " " + slug + " " + title
    toks = set(re.findall(r"[a-z][a-z0-9_]{2,}", raw.lower()))
    stop = {"click", "option", "command", "param", "type", "add", "support", "for", "with", "the", "and"}
    return toks - stop


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _git_file_exists(repo_dir: Path, commit: str, rel_path: str) -> bool:
    p = subprocess.run(
        ["git", "-C", str(repo_dir), "cat-file", "-e", f"{commit}:{rel_path}"],
        capture_output=True,
    )
    return p.returncode == 0


def _git_grep_refs(repo_dir: Path, symbol: str, refs: tuple[str, ...] = ("origin/main", "main", "8.5.1")) -> list[str]:
    """Check if a proposed public symbol already exists in upstream Click refs."""
    leaf = symbol.split(".")[-1].rstrip("()")
    if not leaf or len(leaf) < 4:
        return []
    # Match def/class/assignment or keyword arg definition in src/
    pat = rf"(\bdef\s+{re.escape(leaf)}\b|\bclass\s+{re.escape(leaf)}\b|\b{re.escape(leaf)}\s*[:=])"
    hits: list[str] = []
    for ref in refs:
        chk = subprocess.run(["git", "-C", str(repo_dir), "rev-parse", "--verify", ref], capture_output=True)
        if chk.returncode != 0:
            continue
        p = subprocess.run(
            ["git", "-C", str(repo_dir), "grep", "-n", "-E", pat, ref, "--", "src/click"],
            capture_output=True,
            text=True,
        )
        if p.returncode == 0 and p.stdout.strip():
            hits.extend(p.stdout.strip().splitlines()[:3])
            break
    return hits


def filter_and_select_candidates(
    raw_candidates: list[dict[str, Any]],
    mined: dict[str, Any],
    repo_dir: Path,
    base_commit: str,
    *,
    n: int = 5,
    avoid_baseline: bool = True,
    jaccard_threshold: float = 0.35,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply deterministic filters to proposed candidates and return (selected_slots, funnel_report)."""
    bl = mined.get("upstream_blacklist", {})
    banned_features = [b.lower() for b in bl.get("banned_features", [])]
    banned_ids = {b.lower() for b in bl.get("banned_identifiers", [])}

    records: list[dict[str, Any]] = []
    schema_valid: list[dict[str, Any]] = []

    # 1. Schema & target_files validation
    for idx, c in enumerate(raw_candidates):
        rec = {
            "index": idx,
            "slug": str(c.get("slug", f"cand_{idx}")).strip(),
            "title": str(c.get("title", "")).strip(),
            "subsystem_key": str(c.get("subsystem_key", "")).strip().lower(),
            "change_type": str(c.get("change_type", "")).strip().lower(),
            "public_names": list(c.get("public_names") or []),
            "target_files": list(c.get("target_files") or []),
            "expected_difficulty": str(c.get("expected_difficulty", "Medium")),
            "status": "proposed",
            "rejection_stage": None,
            "rejection_reason": None,
        }
        records.append(rec)

        if not rec["slug"] or not rec["title"] or not c.get("seed_brief") or not rec["public_names"]:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "schema_valid"
            rec["rejection_reason"] = "Missing required fields (slug/title/seed_brief/public_names)"
            continue
        tfiles = [f for f in rec["target_files"] if isinstance(f, str) and f.startswith("src/click/") and f.endswith(".py")]
        missing_files = [f for f in tfiles if not _git_file_exists(repo_dir, base_commit, f)]
        if not tfiles or missing_files:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "schema_valid"
            rec["rejection_reason"] = f"Invalid or nonexistent target_files: {missing_files or rec['target_files']}"
            continue
        rec["target_files"] = tfiles
        c["_rec"] = rec
        schema_valid.append(c)

    # 2. Upstream collision check (blacklist + git grep on origin/main & 8.5.1)
    upstream_clean: list[dict[str, Any]] = []
    for c in schema_valid:
        rec = c["_rec"]
        blob = f"{rec['title']} {c.get('seed_brief', '')} {' '.join(rec['public_names'])}".lower()
        bl_hit = next((b for b in banned_features if b in blob), None)
        id_hit = next((n for n in rec["public_names"] if n.split(".")[-1].rstrip("()").lower() in banned_ids), None)
        if bl_hit or id_hit:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "upstream_clean"
            rec["rejection_reason"] = f"Upstream blacklist hit: {bl_hit or id_hit}"
            continue

        # Check git grep against upstream main/8.5.1 for brand-new public names
        collision_hit = None
        for pub in rec["public_names"]:
            # Only flag if the symbol is claimed as a new class/func/kwarg and already exists in Click src
            leaf = pub.split(".")[-1].rstrip("()")
            if leaf.lower() in {"option", "command", "group", "context", "paramtype", "parameter", "result", "clirunner", "helpformatter"}:
                continue
            hits = _git_grep_refs(repo_dir, pub)
            if hits:
                collision_hit = f"{pub} -> {hits[0][:90]}"
                break
        if collision_hit:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "upstream_clean"
            rec["rejection_reason"] = f"Upstream symbol collision on main/8.5.1: {collision_hit}"
            continue

        if avoid_baseline:
            leaves = {p.split(".")[-1].rstrip("()").lower() for p in rec["public_names"]}
            overlap = leaves & BASELINE_PUBLIC_SYMBOLS
            if overlap:
                rec["status"] = "rejected"
                rec["rejection_stage"] = "upstream_clean"
                rec["rejection_reason"] = f"Overlaps curated baseline symbol(s): {sorted(overlap)}"
                continue

        upstream_clean.append(c)

    # 3. Symbol/name Jaccard deduplication
    deduped: list[dict[str, Any]] = []
    accepted_toks: list[tuple[str, set[str]]] = []
    for c in upstream_clean:
        rec = c["_rec"]
        toks = _tokenize_symbols(rec["public_names"], rec["slug"], rec["title"])
        dup_match = None
        for prev_slug, prev_toks in accepted_toks:
            j = _jaccard(toks, prev_toks)
            if j >= jaccard_threshold or rec["slug"] == prev_slug:
                dup_match = f"Jaccard={j:.2f} vs {prev_slug}"
                break
        if dup_match:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "deduped"
            rec["rejection_reason"] = f"Duplicate candidate ({dup_match})"
            continue
        accepted_toks.append((rec["slug"], toks))
        deduped.append(c)

    # 4. Difficulty-aware ranking + pairwise-disjoint (subsystem_key x change_type) selection
    def _rank_key(c: dict[str, Any]) -> tuple[int, int, int, str]:
        diff_score = DIFFICULTY_RANK.get(str(c.get("expected_difficulty", "Medium")).lower(), 2)
        multi_file = 1 if len(c.get("target_files", [])) >= 2 else 0
        interactions = len(c.get("interaction_points") or [])
        return (-diff_score, -multi_file, -interactions, str(c.get("slug", "")))

    ranked = sorted(deduped, key=_rank_key)
    selected: list[dict[str, Any]] = []
    seen_sub: set[str] = set()
    seen_ct: set[str] = set()

    for c in ranked:
        rec = c["_rec"]
        sk = rec["subsystem_key"] or Path(rec["target_files"][0]).stem
        ct = rec["change_type"] or "feature"
        if len(selected) >= n:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "orthogonal_selected"
            rec["rejection_reason"] = f"Cap reached (top {n} already selected)"
            continue
        if sk in seen_sub:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "orthogonal_selected"
            rec["rejection_reason"] = f"Subsystem '{sk}' already covered by higher-ranked candidate"
            continue
        if ct in seen_ct:
            rec["status"] = "rejected"
            rec["rejection_stage"] = "orthogonal_selected"
            rec["rejection_reason"] = f"Change type '{ct}' already covered by higher-ranked candidate"
            continue
        seen_sub.add(sk)
        seen_ct.add(ct)
        rec["status"] = "selected"
        idx_num = len(selected) + 1
        slot = {
            "task_id": f"task_ideated_{idx_num}",
            "number": f"{idx_num:02d}",
            "slug": rec["slug"],
            "subsystem": c.get("subsystem", f"Click ({sk})"),
            "subsystem_key": sk,
            "change_type": ct,
            "slot_label": f"{sk} x {ct}",
            "title": rec["title"],
            "target_files": rec["target_files"],
            "public_names": rec["public_names"],
            "why_maintainer_accepts": c.get("why_maintainer_accepts", ""),
            "interaction_points": c.get("interaction_points", []),
            "expected_difficulty": rec["expected_difficulty"],
            "seam_anchor": ", ".join(c.get("interaction_points", [])[:3]) or rec["target_files"][0],
            "seed_brief": c["seed_brief"],
        }
        selected.append(slot)

    # Remove internal _rec references
    for c in schema_valid:
        c.pop("_rec", None)

    funnel = {
        "counts": {
            "proposed": len(raw_candidates),
            "schema_valid": len(schema_valid),
            "upstream_clean": len(upstream_clean),
            "deduped": len(deduped),
            "orthogonal_selected": len(selected),
        },
        "candidates": records,
        "selected_slots": selected,
    }
    return selected, funnel


def ideate_slots(
    mined: dict[str, Any],
    client: L.CassetteClient,
    repo_dir: Path,
    base_commit: str,
    *,
    n: int = 5,
    propose_count: int = 18,
    seed: int = 2,
    avoid_baseline: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run LLM Stage 03 Feature Ideator (recorded as cassette) + deterministic filters."""
    sys_p, usr_p = ideator_prompt(mined, count=propose_count, seed=seed)
    rec = client.complete(
        task_id="ideation",
        stage=f"03_ideate_seed_{seed}",
        system_prompt=sys_p,
        user_prompt=usr_p,
        json_mode=True,
        temperature=0.4,
        role="IDEATOR",
    )
    parsed = rec.get("parsed")
    if not isinstance(parsed, dict) or not isinstance(parsed.get("candidates"), list):
        parsed = L._parse_json_response(rec["response_text"])
    raw_candidates = parsed.get("candidates", []) if isinstance(parsed, dict) else []
    selected, funnel = filter_and_select_candidates(
        raw_candidates,
        mined,
        repo_dir,
        base_commit,
        n=n,
        avoid_baseline=avoid_baseline,
    )
    funnel["model"] = rec.get("model")
    funnel["seed"] = seed
    funnel["prompt_sha256"] = rec.get("prompt_sha256")
    return selected, funnel
