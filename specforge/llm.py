"""Unified LLM & Deterministic Cassette Record/Replay Engine for SpecForge.

Supports:
1. Offline replay mode (`--replay`): zero API keys, zero network, verifies prompt metadata
   and replays recorded stage artifacts from `cassettes/<task_id>/<stage>.json`.
2. Live mode: queries OpenAI-compatible APIs (`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `.env`),
   explicitly rejecting placeholder keys such as `your_actual_api_key_here`, and records
   every call into `cassettes/` + `cassettes/manifest.jsonl`.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PLACEHOLDER_PREFIXES = ("your_", "sk-your", "replace_", "placeholder", "insert_", "todo")


def load_dotenv_clean(root: Path) -> None:
    """Load `.env` if present, overriding shell placeholders."""
    env_file = root / ".env"
    if env_file.is_file():
        for raw in env_file.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if v and not v.lower().startswith(PLACEHOLDER_PREFIXES):
                os.environ[k] = v


def is_valid_api_key(val: str | None) -> bool:
    if not val:
        return False
    s = val.strip()
    if len(s) < 20:
        return False
    if s.lower().startswith(PLACEHOLDER_PREFIXES) or "actual_api_key" in s.lower():
        return False
    return True


def prompt_digest(system_prompt: str, user_prompt: str) -> str:
    h = hashlib.sha256()
    h.update(system_prompt.encode("utf-8"))
    h.update(b"\x00")
    h.update(user_prompt.encode("utf-8"))
    return h.hexdigest()


class CassetteClient:
    """Records and replays LLM stage calls with full provenance."""

    def __init__(
        self,
        cassettes_dir: Path,
        *,
        replay: bool = False,
        model: str = "gpt-4.1",
        root: Path | None = None,
    ) -> None:
        self.cassettes_dir = cassettes_dir
        self.replay = replay
        self.model = model
        if root is not None:
            load_dotenv_clean(root)

    def cassette_path(self, task_id: str, stage: str) -> Path:
        return self.cassettes_dir / task_id / f"{stage}.json"

    def record_entry(
        self,
        *,
        task_id: str,
        stage: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        response_text: str,
        parsed: Any = None,
        metadata: dict[str, Any] | None = None,
    ) -> Path:
        path = self.cassette_path(task_id, stage)
        path.parent.mkdir(parents=True, exist_ok=True)
        digest = prompt_digest(system_prompt, user_prompt)
        record = {
            "task_id": task_id,
            "stage": stage,
            "model": model,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "prompt_sha256": digest,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "response_text": response_text,
            "parsed": parsed,
            "metadata": metadata or {},
        }
        path.write_text(json.dumps(record, indent=2) + "\n")
        manifest = self.cassettes_dir / "manifest.jsonl"
        summary = {
            "task_id": task_id,
            "stage": stage,
            "model": model,
            "prompt_sha256": digest,
            "cassette": str(path.relative_to(self.cassettes_dir.parent)),
            "recorded_at": record["recorded_at"],
        }
        existing = []
        if manifest.is_file():
            existing = [
                json.loads(line)
                for line in manifest.read_text().splitlines()
                if line.strip()
            ]
            existing = [
                e for e in existing if not (e["task_id"] == task_id and e["stage"] == stage)
            ]
        existing.append(summary)
        manifest.write_text("".join(json.dumps(e) + "\n" for e in existing))
        return path

    def complete(
        self,
        *,
        task_id: str,
        stage: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = False,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        path = self.cassette_path(task_id, stage)
        if self.replay:
            if not path.is_file():
                raise FileNotFoundError(
                    f"Replay cassette missing for ({task_id}, {stage}): {path}"
                )
            rec = json.loads(path.read_text())
            expected = prompt_digest(system_prompt, user_prompt)
            recorded = rec.get("prompt_sha256")
            if expected != recorded:
                raise RuntimeError(
                    f"Replay prompt drift detected for ({task_id}, {stage}): "
                    f"computed sha256={expected} != recorded sha256={recorded}. "
                    "Re-record cassettes before replaying."
                )
            return rec

        key = os.environ.get("OPENAI_API_KEY")
        if not is_valid_api_key(key):
            raise RuntimeError(
                "Live LLM call requested without a valid OPENAI_API_KEY "
                "(detected unset or placeholder key). Pass --replay to reproduce "
                "from recorded cassettes without an API key, or set a valid key in .env."
            )

        from openai import OpenAI

        client = OpenAI(api_key=key, base_url=os.environ.get("OPENAI_BASE_URL") or None)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = client.chat.completions.create(**kwargs)
        content = resp.choices[0].message.content or ""
        parsed = json.loads(content) if json_mode else None
        self.record_entry(
            task_id=task_id,
            stage=stage,
            model=self.model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_text=content,
            parsed=parsed,
        )
        return json.loads(path.read_text())
