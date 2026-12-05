# SpecForge — Walkthrough Video Script & Pitch Deck Blueprint

Prepared for **Innodata AI Hackathon — Track 1 (Coding Task Factory)** submission & live finals.

---

## Part 1: 3-Minute Walkthrough Demo Video Script

### 0:00 – 0:30 | Hook & Problem Framing (Open `index.html` Hero + Flow)
- **Visual:** Open the SpecForge `"THERMAL"` showcase (`http://localhost:8765`). Hover across `SPEC FORGE` (`5/5 verified` lit in the bottom-left pill) and scroll smoothly through **Nine stages**.
- **Narration:**
  > "Most synthetic coding task generators stop as soon as `nop` scores `0.0` and `oracle` scores `1.0`. OpenAI's audit of SWE-bench proved why that fails: benchmarks silently ship over-strict tests, hidden helper names, weak assertions, and leaked solutions. **SpecForge** fixes this structurally for `pallets/click` (`8.5.0`, commit `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`)."

### 0:30 – 1:15 | Live Offline Pipeline Replay & Compliance Audit (Terminal)
- **Visual:** Run the key-free deterministic cassette replay and compliance audit:
  ```bash
  ./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --replay
  ./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes
  ```
- **Narration:**
  > "Judges don't need an API key to reproduce our factory. Stage 1 pins Click `8.5.0`. Stage 2 parses Click's AST and builds an upstream exclusion blacklist across `CHANGES.md` and `8.5.1`. Stage 3 samples 5 disjoint `(subsystem × change_type)` slots. Stage 4 emits a numbered Feature Contract (`R1`–`R8`), and Stages 5 and 6 generate `solution.patch`, `test_feature.py`, and `instruction.md` in causally isolated contexts so `instruction.md` never sees the reference diff."

### 1:15 – 2:05 | Harbor v0.25 Separate Verifier & Seven-Gate Gauntlet (Terminal + `#gauntlet`)
- **Visual:** Show `harbor lint` returning exit code `0` and Harbor `nop` (`0.000`) + `3× oracle` (`1.000`) results, then switch to `#gauntlet` on the showcase and hover real mutant squares across tasks `01`–`05`.
  ```bash
  .venv-harbor/bin/harbor lint outputs/task_2
  .venv-harbor/bin/harbor run -p outputs/task_5 -a nop -o outputs/harbor_jobs --job-name demo_nop
  .venv-harbor/bin/harbor run -p outputs/task_5 -a oracle -k 3 -n 3 -o outputs/harbor_jobs --job-name demo_oracle
  ```
- **Narration:**
  > "Every task runs in Harbor v0.25 with `verifier.environment_mode = 'separate'`, `artifacts = ['/app/src']`, non-root `agent` user, and `network_mode = 'no-network'` on the verifier container — passing `harbor lint` with zero warnings and preventing reward hacking. Every task clears all 7 gates: `G2` AST hidden-name checks, `G3` 100% requirement traceability across 134 F2P tests, `G4` AST/operator mutation testing at `90.5%` to `100%` kill rates, and `G5` independent Blind Solver audits using Gemini 3.5 Flash-Lite and Gemini 3 Flash."

### 2:05 – 2:40 | Authentic Repair Loop & 5×5 Orthogonality Matrix (`#tasks` Drawer + `#matrix`)
- **Visual:** Click **Details ↗** on Task 02 (`Option requires= / conflicts_with=`), flip through the **Contract & F2P**, **instruction.md**, **solution.patch**, and **Blind Solvers** tabs, then scroll to **Isolation (`5×5` Matrix)**.
- **Narration:**
  > "Zero manual edits were made. When Attempt 1 on Tasks 2 and 4 unconditionally added empty keys to `Option.to_info_dict()`, Gate `G1`'s 1,990-test regression suite caught the `test_info_dict.py` snapshot failure and repaired it automatically on Attempt 2. Finally, our 25-run `5×5` cross-task matrix proves 5/5 diagonal passes, 20/20 off-diagonal fails, and `0.00` off-diagonal symbol Jaccard overlap."

### 2:40 – 3:00 | Closing (`#ledger` + `#scope`)
- **Visual:** Open **Track 1 compliance & scope (`8/8 PASS`)** drawer.
- **Narration:**
  > "Five idiomatic Click features, 134 traced F2P tests, 9,950 regression checks per pass, 20 Harbor Docker runs, SHA-256 cassette replay, and zero hand fixes. Thank you."

---

## Part 2: Slide-by-Slide Portal Deck Content (8 Slides)

1. **Slide 1 — Title**: *SpecForge: Contract-First Coding Task Factory with 7-Gate Fairness Gauntlet* · Track 1 · Target: `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`).
2. **Slide 2 — Why `nop=0 / oracle=1` Is Not Enough**: The 4 benchmark failure modes (over-strict tests, hidden names, weak tests, leaked instructions) and how Contract-First Causal Isolation prevents them before generation starts.
3. **Slide 3 — Nine-Stage Automated Pipeline**: `repo@base` → `seam_miner` (AST + `8.5.0`/`8.5.1` blacklist) → `slot_sampler` → `FeatureContract` → parallel isolated `solution.patch` / `test_feature.py` / `instruction.md` → Harbor v0.25 `packager` → `G0–G6 Gauntlet ⇄ Repair Loop` → `5×5 Matrix & Ledger`.
4. **Slide 4 — Anti-Tampering Harbor v0.25 Container Design**: Separate verifier container (`artifacts = ["/app/src"]`), `verifier.environment.network_mode = "no-network"`, non-root `agent` user, pinned `pytest==8.4.1`, `harbor lint = 0 warnings`, in-process `_sf_report.py` pytest hook.
5. **Slide 5 — Five Orthogonal Click Tasks**: Table of Tasks 1–5 (`DurationParamType`, `Option requires=/conflicts_with=`, `prompt(max_attempts=N)`, `Option help_group= + write_grouped_dl`, `Result.json()`) across 5 distinct Click modules (`types`, `core`, `termui`, `formatting`, `testing`).
6. **Slide 6 — Validation Evidence & Mutation Hardening**: `20/20` Harbor Docker runs (`nop = 0.000`, `3× oracle = 1.000`), `134` F2P tests + `1,990` P2P tests per task, `57/60` (`95.0%` aggregate, `90.5%`–`100.0%` per task) mutants killed, `9/10` independent blind-solver passes (`Flash-Lite` exposes discriminative difficulty on `task_1` while `Flash` scores `5/5`).
7. **Slide 7 — Real Automated Repairs Caught by the Gauntlet**: Concrete Attempt 1 → Attempt 2 traces (`tests/test_info_dict.py` P2P snapshot compatibility on `task_2`/`task_4`, `filterwarnings=['error']` `get_binary_stream` deprecation on `task_5`, `less` pager binary in container image).
8. **Slide 8 — Reproducibility & Model/Tool Disclosure**: One-command offline `--replay` with SHA-256 cassette verification, `specforge verify-submission` (`8/8 PASS`), full disclosure of Gemini 4 Carbon, Gemini 3.5 Flash-Lite, Gemini 3 Flash, OpenAI `gpt-4.1` live support, Harbor `0.25.0`, Docker `29.6.1`, `pytest` `8.4.1`.
