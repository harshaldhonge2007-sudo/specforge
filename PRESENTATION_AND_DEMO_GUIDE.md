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
  > "Our 25-run orthogonality matrix shows `5/5` diagonal pass, `20/20` off-diagonal fail, and `0.00` symbol Jaccard overlap. Even better, our adversarial red-team caught a real `sitecustomize.py` exploit scoring `1.0` with no code—we fixed it via `/app/src/click` artifact narrowing, `python -s`, non-root `agent`, and a 128-bit verifier nonce, passing **`16/16` exploits at `0.0`**."

### `2:30 – 2:55` | Honest Limitations & Close
- **Visual:** Show `difficulty.json` (`12/15` Flash-Lite, `15/15` Flash, `5/5` Pro) + `mutation_survivors.md`.
- **Narration:**
  > "Honest accounting: deep F2P mutation kills `131/136` (`96.3%`) across 45+ operators without `mutmut`; across `35` recorded + IDE-subagent difficulty runs, Flash/Pro pass `100%` while Flash-Lite drops to `80%`; `origin/main` has zero collisions; standalone OpenAI API live runs remain blocked without an `.env` key. Everything offline reproduces in one clean-room command. Thank you."

---

## Part 2: 8-Slide Deck Blueprint

1. **Slide 1 — Title**: *SpecForge: Contract-First Coding Task Factory* · Track 1 · `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`).
2. **Slide 2 — Fixing the 4 SWE-bench Verified Defects**: Defect → SpecForge Gate (`G2`, `G5`, `G1`/`G3`/`G4`, `G2b`) → Empirical Negative Controls (`15/15` tripped, `0/5` FP).
3. **Slide 3 — Nine-Stage Causal Isolation Architecture**: `seam_miner` (`origin/main` fresh: `0` hits) → `slot_sampler` → `contract` → isolated `05a`/`05b`/`06` → Harbor `packager` → `G0–G6 + G2b` → `5×5` Matrix.
4. **Slide 4 — Five Orthogonal Click Features & Provenance**: Duration type, option `requires=`/`conflicts_with=` (GH `#257`/`#2342`/`cloup`), `prompt(max_attempts=)`, `help_group=` (GH `#373`), `Result.json()`.
5. **Slide 5 — Harbor v0.25 Isolation & Red-Team Discovery**: Caught pre-fix `E2`/`E6` `sitecustomize.py` `1.0` exploit; hardened (`/app/src/click`, `python -s`, `su agent`, 128-bit nonce) → **`16/16` PASS**, `0` exploits (`E1`–`E7`).
6. **Slide 6 — Deep Mutation & Difficulty Calibration**: `131/136` (**`96.3%`** F2P-only kill, `0` P2P-only kills, 4 equiv + 1 minor survivor analyzed); `35` recorded/IDE-subagent blind trials: `Flash-Lite` `12/15 (0.800)`, `Flash` `15/15 (1.000)`, `Pro` `5/5 (1.000)`.
7. **Slide 7 — Clean-Room Repeatability & Cross-Arch Proof**: Vendored `click.bundle`, multi-arch digest `python:3.12-slim@sha256:5b5fe805...`, **94/94 byte-identical replay** (`4m 12s`), `20/20` Harbor trials, `linux/amd64` + `--network none` verified.
8. **Slide 8 — Honest Limitations (`PHASE_AUDIT.md`) & 5-Min Judge Quickstart**: Custom mutator (`no mutmut`), stubbed `N10`/`N12` selftest controls, IDE subagents/cassettes + `BLOCKED` standalone OpenAI live runs (`no .env` key), Harbor `network_mode` workaround + `--network none` proof, 3-command verify path.
