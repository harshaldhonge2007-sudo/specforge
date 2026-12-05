"""Unit tests for G2c behavioral-spec check, G7 pass@k/tiering, and G11 provider-agnostic LLM routing."""
from __future__ import annotations

import os
from pathlib import Path
from unittest import mock

from specforge import difficulty as DIFF
from specforge import gauntlet as G
from specforge import llm as L
from specforge import validate as V


def test_g2c_behavioral_spec_sensitivity_and_specificity(tmp_path: Path):
    # Clean behavioral spec passes
    td = tmp_path / "t_ok"
    (td / "reports").mkdir(parents=True)
    (td / "reports" / "contract.json").write_text('{"error_messages": ["Cannot decode JSON from empty stdout."]}')
    (td / "instruction.md").write_text(
        "# Add `Result.json()`\n\n"
        "Signature:\n```python\ndef json(self, **kwargs: t.Any) -> t.Any:\n```\n"
        "When standard output is empty or whitespace-only, raise `ValueError(\"Cannot decode JSON from empty stdout.\")`.\n"
    )
    assert G.g2c_behavioral_spec(td)["pass"] is True

    # Over-prescriptive spec fails
    (td / "instruction.md").write_text(
        "# Add `Result.json()`\n"
        "Check `not self.stdout.strip()` and then return `json.loads(self.stdout, **kwargs)`.\n"
    )
    bad = G.g2c_behavioral_spec(td)
    assert bad["pass"] is False
    assert bad["flagged_count"] == 2


def test_g7_pass_at_k_and_tier_classification():
    assert DIFF.pass_at_k(3, 0, 1) == 0.0
    assert DIFF.pass_at_k(3, 3, 1) == 1.0
    assert DIFF.pass_at_k(3, 1, 3) == 1.0
    assert DIFF.classify_tier(0.95) == "Easy"
    assert DIFF.classify_tier(0.80) == "Medium"
    assert DIFF.classify_tier(0.50) == "Hard"


def test_g11_provider_agnostic_routing(tmp_path: Path):
    c = L.CassetteClient(tmp_path, replay=False, model="llama-3.3-70b")
    with mock.patch.dict(
        os.environ,
        {
            "SPECFORGE_BLIND_SOLVER_A_API_KEY_ENV": "OPENROUTER_API_KEY",
            "SPECFORGE_BLIND_SOLVER_A_MODEL": "anthropic/claude-3.7-sonnet",
            "SPECFORGE_BLIND_SOLVER_B_API_KEY_ENV": "OLLAMA_API_KEY",
            "SPECFORGE_BLIND_SOLVER_B_MODEL": "qwen2.5-coder:32b",
        },
        clear=False,
    ):
        role_a, mod_a, key_a, url_a = c.resolve_route("08_blind_solver_a")
        assert role_a == "BLIND_SOLVER_A"
        assert mod_a == "anthropic/claude-3.7-sonnet"
        assert key_a == "OPENROUTER_API_KEY"
        assert url_a == "https://openrouter.ai/api/v1"

        role_b, mod_b, key_b, url_b = c.resolve_route("08_blind_solver_b")
        assert role_b == "BLIND_SOLVER_B"
        assert mod_b == "qwen2.5-coder:32b"
        assert key_b == "OLLAMA_API_KEY"
        assert url_b == "http://127.0.0.1:11434/v1"
