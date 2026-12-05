# SpecForge setup notes (verified 2026-12-05)

Only facts observed from commands run in this workspace.

## Baseline
- Repo: https://github.com/pallets/click, cloned to `./click`
- Tag `8.5.0` -> `8b19813f2bfca99f1018a587a8cf54fc959f2e5d` (2026-08-21)
- NOTE: newer tag `8.5.1` exists -> `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (2026-11-05).
  User decision: stay on 8.5.0 unless the hackathon report names a different baseline. Re-confirm against the report.
- License: BSD-3-Clause (`pyproject.toml`, `LICENSE.txt`); `requires-python = ">=3.10"`
- 8.5.1 has no top-level `CHANGES.rst`; locate its changelog before building the upstream blacklist.

## Base suite (click @ 8.5.0, Python 3.13.7, `pip install -e .` + pytest)
- `python -m pytest -p no:cacheprovider -q` -> 1990 passed, 25 skipped, 1 xfailed, 31000 deselected, 2.69s
- `31000 deselected` is from click's own `addopts = "-m 'not stress'"`; P2P must use the same default selection.
- click sets `filterwarnings = ["error"]`; generated tests must not emit warnings.

## Harbor 0.25.0
- Must live in its own env (`.venv-harbor`): it imports `click`, which breaks when the editable click clone shares an env.
- Target-repo env: `.venv` (click editable + pytest).
- `harbor init <name> --task` ignores any path prefix and writes `./task`; the reference scaffold is saved in `./reference/harbor_init_task`.
- Emitted `task.toml`: `schema_version = "1.4"`, `[task] name/version/description/authors/keywords`, `[metadata]`, `[verifier]`, `[agent]`, `[environment]`, `[solution.env]`.
- Scaffold defaults `verifier.environment_mode = "separate"` with `tests/Dockerfile`.
  `VerifierEnvironmentMode` also allows `"shared"` (verifier runs in the agent's environment). Tasks here must set `"shared"`
  so `test.sh` can operate on `/app`; omit `tests/Dockerfile`.
- Scaffold `test.sh` writes `/logs/verifier/reward.txt` (1 or 0); ours writes a fractional reward via `grade.py`.

## Open items
- Docker daemon not running at 2026-12-05 01:54 (client 29.6.1 present). Needed for `harbor run`.
- LLM: user approved OpenAI `gpt-4.1` using `OPENAI_API_KEY` from the environment (declare in TECHNICAL.md).
- Hackathon report and deck template not accessible; user to supply key requirements.
