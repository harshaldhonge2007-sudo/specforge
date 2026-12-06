"""Unit tests for SpecForge core factory modules: seam_miner, slot_sampler, llm, doctor."""
from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock

import pytest

from specforge import doctor as D
from specforge import llm as L
from specforge import seam_miner as SM
from specforge import slot_sampler as SS
from specforge import validate as V

PINNED = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"


def test_seam_miner_baseline_and_seams():
    info = SM.verify_baseline(V.CLICK, PINNED)
    assert info["commit"] == PINNED
    assert info["repo"] == "pallets/click"
    assert info["license"] == "BSD-3-Clause"

    mined = SM.mine_seams_and_blacklist(V.CLICK, PINNED)
    assert len(mined["seams"]) >= 7
    subsystems = {s["subsystem"] for s in mined["seams"]}
    assert {"types", "core", "termui", "formatting", "testing"}.issubset(subsystems)
    assert "custom_version_option" in mined["upstream_blacklist"]["banned_identifiers"]


def test_slot_sampler_orthogonality_and_blacklist():
    mined = SM.mine_seams_and_blacklist(V.CLICK, PINNED)
    slots = SS.sample_slots(mined, n=5, seed=0)
    assert len(slots) == 5
    assert len({s["subsystem_key"] for s in slots}) == 5
    assert len({s["change_type"] for s in slots}) == 5

    # Seed 1 & 2 produce distinct extended slots
    s1 = SS.sample_slots(mined, n=1, seed=1)
    assert s1[0]["task_id"] == "task_live_1"
    s2 = SS.sample_slots(mined, n=5, seed=2)
    assert len(s2) == 5
    assert len({s["task_id"] for s in s2}) == 5

    chk = SS.collision_check(slots, mined)
    assert chk["pass"] is True


def test_llm_api_key_validation_and_json_parser():
    assert not L.is_valid_api_key(None)
    assert not L.is_valid_api_key("")
    assert not L.is_valid_api_key("short")
    assert not L.is_valid_api_key("your_actual_api_key_here")
    assert not L.is_valid_api_key("sk-your-placeholder-key-1234567890")
    assert L.is_valid_api_key("sk-valid-key-0123456789abcdef")

    assert L._parse_json_response('```json\n{"a": 1}\n```') == {"a": 1}
    assert L._parse_json_response('prefix {"a": 2} trailing noise') == {"a": 2}


def test_llm_cassette_record_replay_and_drift(tmp_path: Path):
    cdir = tmp_path / "cassettes"
    rec_client = L.CassetteClient(cdir, replay=False, model="test-model")
    rec_client.record_entry(
        task_id="task_x",
        stage="04_contract",
        model="test-model",
        system_prompt="sys prompt",
        user_prompt="usr prompt",
        response_text='{"ok": true}',
        parsed={"ok": True},
    )

    rep_client = L.CassetteClient(cdir, replay=True, model="test-model")
    out = rep_client.complete(
        task_id="task_x",
        stage="04_contract",
        system_prompt="sys prompt",
        user_prompt="usr prompt",
        json_mode=True,
    )
    assert out["parsed"] == {"ok": True}

    # 1-byte prompt drift must fail closed
    with pytest.raises(RuntimeError, match="Replay prompt drift"):
        rep_client.complete(
            task_id="task_x",
            stage="04_contract",
            system_prompt="sys prompt!",
            user_prompt="usr prompt",
        )

    # Missing cassette must raise FileNotFoundError
    with pytest.raises(FileNotFoundError):
        rep_client.complete(
            task_id="task_x",
            stage="missing_stage",
            system_prompt="s",
            user_prompt="u",
        )


def test_llm_live_guardrails(tmp_path: Path):
    cdir = tmp_path / "cassettes"
    with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-valid-fake-key-0123456789abcdef"}):
        client = L.CassetteClient(cdir, replay=False, max_calls=0)
        with pytest.raises(RuntimeError, match="max_calls=0"):
            client.complete(task_id="t", stage="04_contract", system_prompt="s", user_prompt="u")

        client2 = L.CassetteClient(cdir, replay=False, max_tokens=10)
        client2.stats["total_tokens"] = 10
        with pytest.raises(RuntimeError, match="max_tokens=10"):
            client2.complete(task_id="t", stage="04_contract", system_prompt="s", user_prompt="u")

        client3 = L.CassetteClient(cdir, replay=False, max_consecutive_errors=2)
        client3.stats["consecutive_errors"] = 2
        with pytest.raises(RuntimeError, match="max_consecutive_errors=2"):
            client3.complete(task_id="t", stage="04_contract", system_prompt="s", user_prompt="u")


def test_doctor_detects_missing_less():
    orig_which = D.shutil.which

    def fake_which(name: str):
        if name == "less":
            return None
        return orig_which(name)

    with mock.patch.object(D.shutil, "which", side_effect=fake_which):
        rep = D.run_doctor(V.CLICK)
        assert rep["ok"] is False
        assert "less" in rep["failed_required"]
        txt = D.format_doctor_report(rep)
        assert "test_echo_via_pager" in txt


def test_doctor_detects_missing_git():
    orig_which = D.shutil.which

    def fake_which(name: str):
        if name == "git":
            return None
        return orig_which(name)

    with mock.patch.object(D.shutil, "which", side_effect=fake_which):
        rep = D.run_doctor(V.CLICK)
        assert rep["ok"] is False
        assert "git" in rep["failed_required"]
        assert "click@pinned-commit" in rep["failed_required"]
