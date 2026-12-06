# SpecForge — 8-Slide Deck & <=3-Minute Demo Guide

**Track 1: Coding Task Factory** · `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`)

---

## 8-Slide Presentation Outline

1. **Slide 1 — Title & Thesis:** *SpecForge: Contract-First Coding Task Factory with Requirement-Level Evidence.* Most pipelines stop at `nop = 0.0` / `oracle = 1.0`, which misses SWE-bench's 4 structural defects (over-strict tests, spec gaps, weak suites, prompt leakage).
2. **Slide 2 — Architecture (9 Stages + Causal Isolation + Stage 03b Ideator):** Show `seam_miner` -> `ideator / slot_sampler` -> `contract.json` -> 3 causally isolated generators (`solution.patch`, `test_feature.py`, `instruction.md`) -> Harbor v0.25 packager -> **9-Gate Fairness Gauntlet (`G0–G6`, `G2b`, `G2c`) + Gate `G7` Difficulty Ladder** -> `5×5` Orthogonality.
3. **Slide 3 — Live Factory Funnel (What the Factory Rejects):** Show [funnel.json](outputs_factory/reports/funnel.json) & [g1_funnel_v1_before_fix.json](outputs/evidence/winning_push/g1_funnel_v1_before_fix.json): `18` LLM-proposed candidates filtered deterministically (upstream collision vs `origin/main` & `8.5.1`, symbol Jaccard dedup, subsystem×change_type orthogonality), real Stage 07 non-F2P rejection, real `live_demo_3a` `G5 spec_gap` rejection.
4. **Slide 4 — Difficulty Ladder & Complexity Amplifier (G2 + G3):** Show baseline `32/35 (91.4%)` Easy-to-Moderate calibration -> **Complexity Amplifier** escalating `task_5` (`Easy 1.000`, `8` lines) to `task_5_amplified` (Round 2: `9/9` gates PASS, `G4 = 95.2%`, `Medium 0.8333`, `30` lines; `flash-lite 3/3` vs `flash 2/3`), PLUS **Gate `G2c`** catching 4 implementation-expression leaks on `task_5` and auto-rewriting at the behavioral level.
5. **Slide 5 — Requirement-Level Evidence Chain (Headline Novelty, G9):** Show [requirement_evidence.md](outputs/reports/requirement_evidence.md): `40/40` requirements mapped to F2P tests, `21/40` proven test-necessary via **exclusive mutant attribution**, and `15` live **spec-necessity ablations** (`11/15` proven `spec_necessary`, `4/15` honestly flagged `guessable_requirement`).
6. **Slide 6 — Security, Mutation & Flakiness Depth:** AST-based executable-only anti-tamper (`22/22` local red-team incl. docstring/comment negative controls + `22/22` Harbor Docker red-team closing `E2` `sitecustomize` and `E6` `_sf_report._OUT` hijack); 60+ operator F2P-only mutator; `25/25` F2P zero-flake matrix (`COLUMNS=60..300`, `PYTHONHASHSEED`, `TZ`, `LANG`, shuffled order).
7. **Slide 7 — Repeatability & Judge Verification:** `specforge doctor`, 3 working `git clone` quickstart paths (Docker one-liner, host, release zip), `11/11` `verify-submission`, `16/16` `selftest` sensitivity (`0/5` FP), `94/94` byte-identical offline `--replay`, `5×5` orthogonality (`0.00` symbol Jaccard), GitHub Actions CI.
8. **Slide 8 — Honest Limitations & Model/Tool Disclosure:** OpenAI `429` block (no cross-family solver run, though `llm.py` is provider-agnostic), `mutmut==3.10.0` cross-check (`9` mutants vs `10`, blocked by Click's `filterwarnings=['error']`), `0/5` live funnel yield reported truthfully, `task_5_amplified` staged in `outputs_amplified/`, exact model & tool list.

---

## <=3-Minute Walkthrough Video Script (2:50 total)

- **0:00–0:25 — The Problem & Thesis:** Explain why `nop=0 / oracle=1` is necessary but insufficient; introduce SpecForge's Contract-First Causal Isolation + Fairness Gauntlet.
- **0:25–1:05 — Headline Novelty (Showcase UI `index.html`):**
  - Show **`#funnel`** (18 proposed -> deterministic filters -> real rejections).
  - Show **`#difficulty`** (baseline Easy-to-Moderate heatmap + Complexity Amplifier `task_5` `100%` -> `83.3% Medium`).
  - Show **`#evidence`** (Requirement-Level Evidence Chain: `40/40` mapped, `21/40` exclusive mutants, `11/15` live spec-necessity ablations + `4` guessable flagged).
- **1:05–1:55 — Terminal Live Proof (~20s live execution, fits comfortably in 50s):**
  - Run `./bin/specforge doctor` (~1s preflight check).
  - Run `./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes --deep` (~8s live recomputation!) -> highlight `13/13 PASS`, `16/16` sensitivity (`0/5` FP), `913/913` manifest SHA-256, live AST anti-tamper + local F2P `nop=0.0`/`oracle=1.0` across all 5 tasks.
  - Show `5×5` orthogonality (`#matrix`) & point to `--run-selftest` (~75s) and `--replay` for offline deep reproduction.
- **1:55–2:25 — Verifier Hardening & Harbor `nop`/`oracle`:**
  - Briefly show the real red-team exploits caught & closed (`sitecustomize.py`, `_sf_report._OUT` hijack, and `exec`/`eval`/`import_module` AST+runtime guards) + AST anti-tamper negative controls + contamination-hardened single-commit Dockerfiles + Harbor `nop=0.0` / `3× oracle=1.0`.
- **2:25–2:50 — Candor & Closing:**
  - State limitations honestly (OpenAI `429`, `mutmut==3.10.0` blocked by Click's `filterwarnings=['error']`, `COLUMNS=60` upstream Click P2P width sensitivity vs `25/25` F2P zero-flake) and point judges to the 1-line Docker command in `README.md`.
