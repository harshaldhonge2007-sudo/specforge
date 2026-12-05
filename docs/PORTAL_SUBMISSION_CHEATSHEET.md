# Hack2Skill Portal Submission Cheatsheet (Pre-Filled)

- **Track:** Track 1 — Coding Task Factory
- **GitHub Repository URL:** `https://github.com/harshaldhonge2007-sudo/specforge`
- **Approved Target Repository:** `pallets/click` (`BSD-3-Clause`)
- **Pinned Base Tag & 40-Char SHA:** `8.5.0` — `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`
- **Release Tag & Archive:** `submission-final-4` (`specforge_submission_final4.zip` + `.sha256`)

## 150-Word Project Summary (Copy-Paste Ready)

SpecForge is an automated, contract-first coding task factory for evaluating AI coding agents on `pallets/click@8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`). Beyond standard Harbor `nop = 0.0` / `oracle = 1.0` validation, SpecForge structurally eliminates the four SWE-bench Verified benchmark defects through causal isolation (reference solutions, F2P tests, and instructions are generated independently from a pinned JSON Feature Contract) and a 9-gate Fairness Gauntlet (`G0–G6`, `G2b` prompt-leakage, `G2c` behavioral-spec check) plus Gate `G7` Difficulty Ladder & Complexity Amplifier. Every LLM call is SHA-256 prompt-hashed into offline replay cassettes (`--replay`). Across 5 orthogonal Click tasks, SpecForge produces a Requirement-Level Evidence Chain (`40/40` traced requirements, `21/40` exclusive-mutant test-necessity proofs, `15` live spec-necessity ablations), AST-based verifier anti-tampering (`22/22` local / `20/20` Harbor red-team), `25/25` F2P zero-flake verification, and a live Stage 03b Feature Ideator funnel.

## 3 Headline Metrics

1. **Requirement-Level Evidence Chain:** `40/40` requirements mapped to F2P tests, `21/40` backed by exclusive mutants killed ONLY by that requirement's tests, and `11/15` live spec-necessity ablations proven non-guessable (`4/15` honestly flagged guessable).
2. **Falsifiable Quality & Security Gates:** `11/11` `verify-submission` checks, `16/16` `selftest` negative-control sensitivity (`0/5` false positives), `22/22` local AST anti-tamper red-team (incl. docstring/comment negative controls), and `25/25` F2P zero-flake runs across varied `COLUMNS`/`PYTHONHASHSEED`/`TZ`/`LANG`/shuffled order.
3. **Byte-Identical Offline Replay & Complexity Amplification:** `94/94` files reproduced byte-for-byte offline with zero API keys; Complexity Amplifier escalated `task_5` from `Easy (1.000, 8 lines)` to `task_5_amplified` `Medium (0.8333, 30 lines; flash-lite 2/3 vs flash 3/3)`.

## Judge Quickstart Command

```bash
git clone https://github.com/harshaldhonge2007-sudo/specforge.git && cd specforge && docker build -t specforge . && docker run --rm --network none specforge
```

## Declared Models & Tools (Exactly What Ran)

- **Models:**
  - `gemini-4-carbon`: Recorded Stages `04–06` for curated baseline `task_1..task_5` (`cassettes/`).
  - `gemini-3.5-flash-lite`: Live `G2c` Stage `06b` rewrite & blind solvers (`task_5`), live `G9` spec-necessity ablations (`cassettes_ablation/`), live `G1` funnel v2 (`cassettes_factory/`), live `G2` Complexity Amplifier & `G7` trials (`cassettes_amplified/`), recorded `G5` & IDE difficulty trials.
  - `gemini-3.5-flash`: Live `G1` funnel v1, live `G7` difficulty trials (`cassettes_amplified/`), live second-impl experiment, live `3a` demo.
  - `gemini-3.8-flash` & `gemini-4-hydrogen`: Live `3a` demo & live second-impl experiment (`outputs/evidence/hostile/second_impl_experiment.json`).
  - `gemini-3-flash` & `gemini-4-pro`: Recorded `G5` & IDE difficulty trials (`outputs/reports/difficulty.json`).
- **Tools:** `harbor==0.25.0`, Docker Engine `29.6.1`, `python:3.12-slim@sha256:5b5fe805...`, Python `3.13.7` (host), `pytest==8.4.1` (Docker) / `9.2.0` (host), `openai==3.63.0`, `git`, `less`, `specforge==1.0.0`.

## Honest Limitations Paragraph (Copy-Paste Ready)

We disclose all limitations transparently: (1) Cross-family OpenAI solver validation (`gpt-4.1`/`gpt-5.4`) remains blocked by `429: no credits remaining` and no local Ollama/LM Studio server was available, although `specforge/llm.py` is provider-agnostic across OpenRouter, Groq, Together, Ollama, and LM Studio. (2) Our 5 curated baseline tasks are Easy-to-Moderate (`91.4%` pass@1); Complexity Amplification escalated `task_5` to `task_5_amplified` passing **all 9 gauntlet gates (`G4=95.2%`)** at **`Medium (83.3%)`**. (3) Our throttled live Stage 03b Feature Ideator funnel (`seed=2`, `22` live calls, `0` API errors, `5/5` valid contracts, `3/5` reaching Stage 07) yielded `0/5` gauntlet-passing tasks on the first pass (catching `PytestUnknownMarkWarning` under `filterwarnings=error` and oracle mismatches), demonstrating strict gate enforcement. (4) `mutmut==3.10.0` cross-check generated `9` mutants on `task_5` (vs SpecForge's `10`) before hitting Click's `filterwarnings=['error']` during stats collection; `G6` is a deterministic structural heuristic; and `COLUMNS=60` fails upstream Click's own `test_custom_parser` while all `25/25` F2P runs had `0` flakes.
