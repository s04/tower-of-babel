"""Multi-provider $0 free-model LLM client with rotation, reasoning caps, and failover."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class ModelCandidate:
    provider: str
    model: str
    api_url: str
    api_key: str
    is_openrouter: bool = False


@dataclass
class LlmReply:
    ok: bool
    provider: str
    requested_model: str
    routed_model: str
    content: str
    latency_seconds: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: str = ""
    attempts: list[dict[str, Any]] | None = None


def _split_csv(value: str | None, default: list[str]) -> list[str]:
    if not value:
        return list(default)
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or list(default)


def discover_free_candidates() -> list[ModelCandidate]:
    """Build an ordered pool of $0 free-tier OpenAI-compatible model candidates from env."""
    candidates: list[ModelCandidate] = []

    custom_url = os.getenv("BABEL_API_URL", "").strip()
    custom_key = os.getenv("BABEL_API_KEY", "").strip()
    custom_models = _split_csv(os.getenv("BABEL_MODEL"), [])
    if custom_url and custom_models:
        for model in custom_models:
            candidates.append(
                ModelCandidate(
                    provider="custom",
                    model=model,
                    api_url=custom_url,
                    api_key=custom_key,
                    is_openrouter="openrouter.ai" in custom_url,
                )
            )

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        for model in _split_csv(
            os.getenv("BABEL_GEMINI_MODELS"),
            ["gemini-2.5-flash", "gemini-2.5-flash-lite"],
        ):
            candidates.append(
                ModelCandidate(
                    provider="gemini",
                    model=model,
                    api_url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                    api_key=gemini_key,
                )
            )

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        for model in _split_csv(
            os.getenv("BABEL_GROQ_MODELS"),
            ["llama-3.3-70b-versatile", "qwen/qwen3-32b"],
        ):
            candidates.append(
                ModelCandidate(
                    provider="groq",
                    model=model,
                    api_url="https://api.groq.com/openai/v1/chat/completions",
                    api_key=groq_key,
                )
            )

    cerebras_key = os.getenv("CEREBRAS_API_KEY", "").strip()
    if cerebras_key:
        for model in _split_csv(
            os.getenv("BABEL_CEREBRAS_MODELS"),
            ["qwen-3-32b", "llama3.1-8b"],
        ):
            candidates.append(
                ModelCandidate(
                    provider="cerebras",
                    model=model,
                    api_url="https://api.cerebras.ai/v1/chat/completions",
                    api_key=cerebras_key,
                )
            )

    mistral_key = os.getenv("MISTRAL_API_KEY", "").strip()
    if mistral_key:
        for model in _split_csv(
            os.getenv("BABEL_MISTRAL_MODELS"),
            ["mistral-small-latest"],
        ):
            candidates.append(
                ModelCandidate(
                    provider="mistral",
                    model=model,
                    api_url="https://api.mistral.ai/v1/chat/completions",
                    api_key=mistral_key,
                )
            )

    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if openrouter_key:
        for model in _split_csv(
            os.getenv("BABEL_OPENROUTER_MODELS"),
            [
                "google/gemma-4-31b-it:free",
                "meta/muse-ember-1.1:free",
                "nvidia/nemotron-3-ultra-550b-a55b:free",
                "z-ai/glm-5.3:free",
                "openrouter/free",
            ],
        ):
            candidates.append(
                ModelCandidate(
                    provider="openrouter",
                    model=model,
                    api_url="https://openrouter.ai/api/v1/chat/completions",
                    api_key=openrouter_key,
                    is_openrouter=True,
                )
            )

    return candidates


def rotate_candidates(candidates: list[ModelCandidate], seed: int) -> list[ModelCandidate]:
    """Rotate candidates deterministically so every free model gets benchmarked fairly."""
    if len(candidates) <= 1:
        return list(candidates)
    offset = seed % len(candidates)
    return candidates[offset:] + candidates[:offset]


def extract_usable_content(body: dict[str, Any]) -> str:
    """Return stripped non-empty assistant content, rejecting reasoning-only null replies."""
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""
    message = first.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if not isinstance(content, str):
        return ""
    return content if content.strip() else ""


def _build_payload(
    candidate: ModelCandidate,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": candidate.model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if candidate.is_openrouter:
        effort = os.getenv("BABEL_REASONING_EFFORT", "low").strip()
        if effort and effort != "none":
            payload["reasoning"] = {"effort": effort}
    return payload


def _call_single(
    candidate: ModelCandidate,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> tuple[bool, dict[str, Any] | str, int | str, float]:
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "tower-of-babel/0.1",
    }
    if candidate.api_key:
        headers["Authorization"] = f"Bearer {candidate.api_key}"
    if candidate.is_openrouter:
        headers["HTTP-Referer"] = "https://github.com/s04/tower-of-babel"
        headers["X-OpenRouter-Title"] = "Tower of Babel"

    payload = _build_payload(
        candidate,
        messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    data = json.dumps(payload).encode("utf-8")
    req = Request(candidate.api_url, data=data, headers=headers, method="POST")
    started = time.monotonic()
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            elapsed = time.monotonic() - started
            body = json.loads(raw)
            return True, body, resp.status, elapsed
    except HTTPError as exc:
        elapsed = time.monotonic() - started
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return False, detail, exc.code, elapsed
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        elapsed = time.monotonic() - started
        return False, str(exc)[:500], "network_error", elapsed


def call_free_pool(
    messages: list[dict[str, str]],
    *,
    candidates: list[ModelCandidate] | None = None,
    seed: int = 0,
    pinned: ModelCandidate | None = None,
    temperature: float = 0.4,
    max_tokens: int = 6144,
    timeout: int = 90,
) -> tuple[LlmReply, ModelCandidate | None]:
    """Call free-model candidates in order until one returns non-empty usable content."""
    pool = [pinned] if pinned is not None else rotate_candidates(
        candidates if candidates is not None else discover_free_candidates(),
        seed,
    )
    if not pool:
        return (
            LlmReply(
                ok=False,
                provider="none",
                requested_model="",
                routed_model="",
                content="",
                latency_seconds=0.0,
                error="No free LLM API keys configured (set GEMINI_API_KEY, GROQ_API_KEY, CEREBRAS_API_KEY, MISTRAL_API_KEY, or OPENROUTER_API_KEY).",
                attempts=[],
            ),
            None,
        )

    attempts: list[dict[str, Any]] = []
    last_error = "all free model candidates failed"

    for idx, candidate in enumerate(pool):
        ok, body_or_err, status, elapsed = _call_single(
            candidate,
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        if ok and isinstance(body_or_err, dict):
            content = extract_usable_content(body_or_err)
            if content:
                usage = body_or_err.get("usage") or {}
                routed = str(body_or_err.get("model") or candidate.model)
                attempts.append(
                    {
                        "provider": candidate.provider,
                        "model": candidate.model,
                        "routedModel": routed,
                        "status": status,
                        "ok": True,
                        "latencySeconds": round(elapsed, 2),
                    }
                )
                return (
                    LlmReply(
                        ok=True,
                        provider=candidate.provider,
                        requested_model=candidate.model,
                        routed_model=routed,
                        content=content,
                        latency_seconds=round(elapsed, 2),
                        prompt_tokens=int(usage.get("prompt_tokens") or 0),
                        completion_tokens=int(usage.get("completion_tokens") or 0),
                        attempts=attempts,
                    ),
                    candidate,
                )
            reason = "HTTP 200 returned empty/null content (likely reasoning-token exhaustion)"
        else:
            reason = f"HTTP {status}: {body_or_err}"

        last_error = f"{candidate.provider}/{candidate.model} -> {reason}"
        attempts.append(
            {
                "provider": candidate.provider,
                "model": candidate.model,
                "status": status,
                "ok": False,
                "latencySeconds": round(elapsed, 2),
                "error": reason[:300],
            }
        )
        if idx + 1 < len(pool) and status == 429:
            time.sleep(2)

    return (
        LlmReply(
            ok=False,
            provider=pool[0].provider,
            requested_model=pool[0].model,
            routed_model="",
            content="",
            latency_seconds=sum(a["latencySeconds"] for a in attempts),
            error=last_error,
            attempts=attempts,
        ),
        None,
    )
