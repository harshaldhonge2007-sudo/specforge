# SpecForge — Walkthrough Video Script (<=3 Min) & 8-Slide Deck Blueprint

Prepared for **Innodata AI Hackathon — Track 1 (Coding Task Factory)** (`pallets/click` @ `8.5.0`, `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`).

---

## Part 1: <=3-Minute Demo Video Script (`2m 50s` Runtime)

### `0:00 – 0:20` | Hook: Why `nop=0 / oracle=1` Fails (`index.html` Hero)
- **Visual:** Showcase hero (`5/5 verified`), highlight the 4 SWE-bench Verified defects.
- **Narration:**
  > "Most coding task generators check `nop = 0` and `oracle = 1` and stop. SWE-bench Verified proved why that fails: benchmarks silently ship private-detail tests, missing spec edge cases, weak assertions, and leaked diffs. SpecForge prevents all four structurally on `pallets/click` 8.5.0."

### `0:20 – 1:00` | Clean-Room Docker Replay + 10/10 Compliance (Terminal)
- **Visual:** Run `docker build -t specforge . && docker run --rm specforge` (or show [cleanroom_docker_verify.txt](outputs/evidence/cleanroom/cleanroom_docker_verify.txt)).
- **Narration:**
  > "No API keys and no live GitHub clone needed: our Dockerfile clones Click from a SHA-verified vendored bundle, replays all 9 causally isolated stages from 30 recorded, prompt-digest-checked cassettes, confirms **94 of 94 replayed files are byte-identical** between macOS and Debian Docker in 4 minutes 12 seconds, and clears all 10 compliance checks."

### `1:00 – 1:30` | Negative Controls & Prompt-Leakage Gate (`specforge selftest`)
- **Visual:** Show `outputs/reports/gate_sensitivity.md` table & `#gauntlet`.
- **Narration:**
  > "To prove our gates actually catch broken benchmarks, `specforge selftest` injects 15 deterministic negative-control defects—test tampering, socket imports, hidden kwargs, missing R-tags, weak assertions (`72.7%` kill), mutant-stubbed shared spec gaps (`N10`), copied patch lines (`G2b`), and a 1-line stub (`N12`). **15 out of 15 trip their exact gate offline with zero false positives across all 5 real tasks.**"

### `1:30 – 2:00` | Harbor v0.25 Validation & Cross-Arch Parity (Terminal)
- **Visual:** Run/show `bash scripts/validate_all_harbor.sh` + `amd64_task1_verifier.txt`.
- **Narration:**
  > "Across Harbor v0.25's isolated containers pinned by multi-arch OCI digest, all 5 `nop` baselines score `0.000`, all 15 `oracle` trials (`3x` per task) score `1.000` with zero errors, and explicit `--platform linux/amd64` + `--network none` runs confirm identical `26` F2P and `1,991` P2P counts."

### `2:00 – 2:30` | `5×5` Matrix & Security Red-Team (`#matrix` + Terminal)
- **Visual:** Scroll `#matrix`, then show `redteam_before_fix.json` vs `redteam.json`.
- **Narration:**
  > "Our 25-run orthogonality matrix shows `5/5` diagonal pass, `20/20` off-diagonal fail, and `0.00` symbol Jaccard overlap. Even better, our adversarial red-team caught *two* real `1.0` exploits—`sitecustomize.py` before Phase 4, and in-package `_sf_report._OUT` hijacking during hostile audit—and we closed both via `/app/src/click` narrowing, closure isolation, `PYTEST_RC` + `-rA` log verification, and static tamper scans, passing **`20/20` exploits at `0.0`**."

### `2:30 – 2:55` | Honest Limitations & Close
- **Visual:** Show `difficulty.json` (`12/15` Flash-Lite, `15/15` Flash, `5/5` Pro) + `live_demo_3a.json` + `HOSTILE_AUDIT.md`.
- **Narration:**
  > "Honest accounting: tasks are Easy-to-Moderate (`91.4%` recorded pass@1, `5/5` live Gemini second-impl pass; `task_5` has `8` mutants); custom AST mutator without `mutmut`; live Gemini `seed=1` generation caught an import bug and cleanly rejected `G5 spec_gap`; OpenAI cross-family strongest-solver runs remain blocked on `429 no credits`. Everything offline reproduces in one `--network none` Docker command."

---

## Part 2: 8-Slide Deck Blueprint

1. **Slide 1 — Title**: *SpecForge: Contract-First Coding Task Factory* · Track 1 · `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`).
2. **Slide 2 — Fixing the 4 SWE-bench Verified Defects**: Defect → SpecForge Gate (`G2`, `G5`, `G1`/`G3`/`G4`, `G2b`) → Empirical Negative Controls (`15/15` tripped, `0/5` FP).
3. **Slide 3 — Nine-Stage Causal Isolation Architecture**: `seam_miner` (`origin/main` fresh: `0` hits) → `slot_sampler` → `contract` → isolated `05a`/`05b`/`06` → Harbor `packager` → `G0–G6 + G2b` → `5×5` Matrix.
4. **Slide 4 — Five Orthogonal Click Features & Provenance**: Duration type, option `requires=`/`conflicts_with=` (GH `#257`/`#2342`/`cloup`), `prompt(max_attempts=)`, `help_group=` (GH `#373`), `Result.json()`.
5. **Slide 5 — Harbor v0.25 Isolation & Two Real Exploit Fixes**: Caught pre-fix `sitecustomize.py` `1.0` exploit AND hostile-audit `_sf_report._OUT` hijack (`1.0`); closed both (closure isolation, `PYTEST_RC` + `-rA` cross-check, tamper scan) → **`20/20` PASS**, `0` exploits (`E1`–`E9`).
6. **Slide 6 — Deep Mutation, Difficulty & Live Checks**: `131/136` (**`96.3%`** F2P-only kill); Easy-to-Moderate `35` recorded/IDE-subagent trials (`Flash-Lite` `12/15`, `Flash` `15/15`, `Pro` `5/5`); **`5/5` live Gemini second-impls at `1.0`**; live `3a` slot (`task_live_1`) caught import violation & rejected `G5 spec_gap`.
7. **Slide 7 — Clean-Room Repeatability & Cross-Arch Proof**: Vendored `click.bundle`, multi-arch digest `python:3.12-slim@sha256:5b5fe805...`, **`openai==3.63.0` pinned**, byte-identical `--network none` replay, `20/20` Harbor trials, `3×` P2P (`0` flakes), `linux/amd64` (`26/26 + 1,991/1,991`).
8. **Slide 8 — Known Limitations (`HOSTILE_AUDIT.md`) & 5-Min Judge Quickstart**: Custom mutator (`no mutmut`), `task_5` (`8` mutants), `click#257`, heuristic `G6`, stubbed `N10`/`N12`, OpenAI `429 no credits`, 3-command verify path.
