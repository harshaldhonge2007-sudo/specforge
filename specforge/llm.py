"""Unified LLM & Deterministic Cassette Record/Replay Engine for SpecForge.

Supports:
1. Offline replay mode (`--replay`): zero API keys, zero network, verifies prompt metadata
   and replays recorded stage artifacts from `cassettes/<task_id>/<stage>.json`.
2. Live mode: queries OpenAI-compatible APIs (`OPENAI_API_KEY` / `OPENAI_BASE_URL` /
   `GEMINI_API_KEY` / `GEMINI_BASE_URL` / `.env`) with optional per-role routing
   (`SPECFORGE_<ROLE>_MODEL`, `SPECFORGE_<ROLE>_API_KEY_ENV`, `SPECFORGE_<ROLE>_BASE_URL`),
   explicitly rejecting placeholder keys, applying call/token/backoff/error guardrails,
   and recording every call into `cassettes/` + `cassettes/manifest.jsonl`.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PLACEHOLDER_PREFIXES = ("your_", "sk-your", "replace_", "placeholder", "insert_", "todo")

# Provider-agnostic OpenAI-compatible presets (G11): any OpenAI-compatible endpoint works
# via SPECFORGE_<ROLE>_BASE_URL / SPECFORGE_<ROLE>_API_KEY_ENV or SPECFORGE_BASE_URL.
PROVIDER_BASE_URLS: dict[str, str] = {
    "GEMINI_API_KEY": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "OPENROUTER_API_KEY": "https://openrouter.ai/api/v1",
    "GROQ_API_KEY": "https://api.groq.com/openai/v1",
    "TOGETHER_API_KEY": "https://api.together.xyz/v1",
    "OLLAMA_API_KEY": "http://127.0.0.1:11434/v1",
    "LMSTUDIO_API_KEY": "http://127.0.0.1:1234/v1",
}

LOCAL_KEY_ENVS = {"OLLAMA_API_KEY", "LMSTUDIO_API_KEY"}

STAGE_ROLE_MAP: dict[str, tuple[str, ...]] = {
    "03_ideate": ("IDEATOR", "GENERATOR"),
    "04_contract": ("CONTRACT", "GENERATOR"),
    "05a_solution": ("SOLUTION", "GENERATOR"),
    "05b_tests": ("TESTS", "GENERATOR"),
    "06_instruction": ("INSTRUCTION", "GENERATOR"),
    "08_blind_solver_a": ("BLIND_SOLVER_A",),
    "08_blind_solver_b": ("BLIND_SOLVER_B",),
}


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


def _strip_json_fences(raw: str) -> str:
    txt = raw.strip()
    if txt.startswith("```"):
        lines = txt.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        txt = "\n".join(lines).strip()
    return txt


def _parse_json_response(raw: str) -> Any:
    txt = _strip_json_fences(raw)
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        idx = txt.find("{")
        if idx >= 0:
            obj, _ = json.JSONDecoder().raw_decode(txt, idx)
            return obj
        raise


def _is_non_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if "no credits remaining" in msg or "insufficient_quota" in msg or "billing" in msg:
        return True
    status = getattr(exc, "status_code", None)
    if isinstance(status, int) and status in (400, 401, 403, 404, 422):
        return True
    return False


class CassetteClient:
    """Records and replays LLM stage calls with full provenance and live guardrails."""

    def __init__(
        self,
        cassettes_dir: Path,
        *,
        replay: bool = False,
        model: str = "gpt-4.1",
        root: Path | None = None,
        max_calls: int | None = None,
        max_tokens: int | None = None,
        max_output_tokens: int | None = None,
        max_consecutive_errors: int | None = None,
    ) -> None:
        self.cassettes_dir = cassettes_dir
        self.replay = replay
        self.model = model
        self.max_calls = max_calls if max_calls is not None else int(os.environ.get("SPECFORGE_MAX_CALLS", 80))
        self.max_tokens = max_tokens if max_tokens is not None else int(os.environ.get("SPECFORGE_MAX_TOKENS", 600_000))
        self.max_output_tokens = (
            max_output_tokens
            if max_output_tokens is not None
            else int(os.environ.get("SPECFORGE_MAX_OUTPUT_TOKENS", 12288))
        )
        self.max_consecutive_errors = (
            max_consecutive_errors
            if max_consecutive_errors is not None
            else int(os.environ.get("SPECFORGE_MAX_CONSECUTIVE_ERRORS", 4))
        )
        self.stats: dict[str, Any] = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "errors": 0,
            "consecutive_errors": 0,
            "by_role": {},
            "by_model": {},
        }
        if root is not None:
            load_dotenv_clean(root)

    def resolve_route(self, stage: str, role: str | None = None) -> tuple[str, str, str, str | None]:
        """Return (resolved_role, model, api_key_env, base_url) for a stage."""
        if role:
            candidates = (role.upper(), "GENERATOR")
        elif stage.startswith("repair") or "repair" in stage:
            candidates = ("REPAIR", "GENERATOR")
        else:
            candidates = STAGE_ROLE_MAP.get(stage, ("GENERATOR",))

        resolved_role = candidates[0]
        resolved_model = self.model
        for r in candidates:
            m = os.environ.get(f"SPECFORGE_{r}_MODEL", "").strip()
            if m:
                resolved_model = m
                break

        api_key_env = "OPENAI_API_KEY"
        for r in candidates:
            env_name = os.environ.get(f"SPECFORGE_{r}_API_KEY_ENV", "").strip()
            if env_name:
                api_key_env = env_name
                break

        base_url: str | None = None
        for r in candidates:
            bu = os.environ.get(f"SPECFORGE_{r}_BASE_URL", "").strip()
            if bu:
                base_url = bu
                break
            bu_env = os.environ.get(f"SPECFORGE_{r}_BASE_URL_ENV", "").strip()
            if bu_env and os.environ.get(bu_env, "").strip():
                base_url = os.environ[bu_env].strip()
                break

        if not base_url:
            if api_key_env == "GEMINI_API_KEY":
                base_url = os.environ.get(
                    "GEMINI_BASE_URL",
                    PROVIDER_BASE_URLS["GEMINI_API_KEY"],
                ).strip()
            elif api_key_env in PROVIDER_BASE_URLS:
                prefix = api_key_env.replace("_API_KEY", "")
                base_url = os.environ.get(f"{prefix}_BASE_URL", PROVIDER_BASE_URLS[api_key_env]).strip()
            else:
                base_url = (
                    os.environ.get("SPECFORGE_BASE_URL", "").strip()
                    or os.environ.get("OPENAI_BASE_URL", "").strip()
                    or None
                )

        return resolved_role, resolved_model, api_key_env, base_url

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
        role: str | None = None,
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

        resolved_role, resolved_model, api_key_env, base_url = self.resolve_route(stage, role=role)
        key = os.environ.get(api_key_env)
        if api_key_env in LOCAL_KEY_ENVS and not key:
            key = "local-no-key-required"
        elif not is_valid_api_key(key):
            raise RuntimeError(
                f"Live LLM call requested for role {resolved_role} without a valid {api_key_env} "
                "(detected unset or placeholder key). Pass --replay to reproduce "
                "from recorded cassettes without an API key, or set a valid key in .env."
            )

        if self.stats["calls"] >= self.max_calls:
            raise RuntimeError(
                f"Guardrail triggered: max_calls={self.max_calls} reached before ({task_id}, {stage})."
            )
        if self.stats["total_tokens"] >= self.max_tokens:
            raise RuntimeError(
                f"Guardrail triggered: max_tokens={self.max_tokens} reached "
                f"(used {self.stats['total_tokens']}) before ({task_id}, {stage})."
            )
        if self.stats["consecutive_errors"] >= self.max_consecutive_errors:
            raise RuntimeError(
                f"Guardrail triggered: max_consecutive_errors={self.max_consecutive_errors} reached."
            )

        from openai import OpenAI

        client = OpenAI(api_key=key, base_url=base_url, timeout=90.0)
        kwargs: dict[str, Any] = {
            "model": resolved_model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if self.max_output_tokens > 0:
            if resolved_model.startswith(("gpt-5", "gpt-6", "o3", "o4")):
                kwargs["max_completion_tokens"] = self.max_output_tokens
            else:
                kwargs["max_tokens"] = self.max_output_tokens
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = None
        last_exc: Exception | None = None
        for attempt in range(4):
            try:
                resp = client.chat.completions.create(**kwargs)
                break
            except Exception as exc:
                last_exc = exc
                self.stats["errors"] += 1
                self.stats["consecutive_errors"] += 1
                if _is_non_retryable_error(exc) or attempt == 3:
                    raise RuntimeError(
                        f"Live LLM error for ({task_id}, {stage}, role={resolved_role}, "
                        f"model={resolved_model}): {type(exc).__name__}"
                    ) from exc
                if self.stats["consecutive_errors"] >= self.max_consecutive_errors:
                    raise RuntimeError(
                        f"Guardrail abort after {self.stats['consecutive_errors']} consecutive API errors "
                        f"on ({task_id}, {stage}, model={resolved_model})."
                    ) from exc
                time.sleep(2**attempt)

        assert resp is not None
        self.stats["consecutive_errors"] = 0
        self.stats["calls"] += 1
        usage = getattr(resp, "usage", None)
        p_tok = int(getattr(usage, "prompt_tokens", 0) or 0)
        c_tok = int(getattr(usage, "completion_tokens", 0) or 0)
        t_tok = int(getattr(usage, "total_tokens", p_tok + c_tok) or (p_tok + c_tok))
        self.stats["prompt_tokens"] += p_tok
        self.stats["completion_tokens"] += c_tok
        self.stats["total_tokens"] += t_tok

        for bucket, k in ((self.stats["by_role"], resolved_role), (self.stats["by_model"], resolved_model)):
            entry = bucket.setdefault(k, {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
            entry["calls"] += 1
            entry["prompt_tokens"] += p_tok
            entry["completion_tokens"] += c_tok
            entry["total_tokens"] += t_tok

        content = resp.choices[0].message.content or ""
        parsed = _parse_json_response(content) if json_mode else None
        self.record_entry(
            task_id=task_id,
            stage=stage,
            model=resolved_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_text=content,
            parsed=parsed,
            metadata={
                "role": resolved_role,
                "api_key_env": api_key_env,
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "total_tokens": t_tok,
            },
        )
        return json.loads(path.read_text())
