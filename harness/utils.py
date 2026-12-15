"""Shared parsing, validation, and filesystem helpers for Tower of Babel floors."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class FloorOutcome:
    floor: str
    status: str  # "shipped" | "failed" | "skipped"
    title: str
    slug: str
    artifact_path: str
    summary: str
    provider: str
    model: str
    routed_model: str
    repairs: int
    latency_seconds: float
    mode: str
    run_at: str
    detail: str = ""
    transcript: list[dict[str, Any]] | None = None

    def to_ledger_entry(self) -> dict[str, Any]:
        return {
            "floor": self.floor,
            "status": self.status,
            "title": self.title,
            "slug": self.slug,
            "artifactPath": self.artifact_path,
            "summary": self.summary,
            "provider": self.provider,
            "model": self.model,
            "routedModel": self.routed_model,
            "repairs": self.repairs,
            "latencySeconds": round(self.latency_seconds, 2),
            "mode": self.mode,
            "runAt": self.run_at,
            "date": self.run_at[:10],
            "detail": self.detail[:400],
        }


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned[:48] or "entry"


def extract_fenced_block(content: str, preferred_langs: tuple[str, ...] = ()) -> str:
    """Extract the best matching fenced code block, or fall back to raw trimmed text."""
    pattern = re.compile(r"```([a-zA-Z0-9_+-]*)[ \t]*\n(.*?)```", re.DOTALL)
    matches = pattern.findall(content)
    if matches:
        for lang in preferred_langs:
            for found_lang, body in matches:
                if found_lang.strip().lower() == lang.lower():
                    return body.strip() + "\n"
        return matches[0][1].strip() + "\n"
    return content.strip() + "\n"


def extract_json_object(content: str) -> dict[str, Any] | None:
    """Parse a JSON object from either a fenced block or raw assistant output."""
    candidate = extract_fenced_block(content, ("json",)).strip()
    for raw in (candidate, content.strip()):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(raw[start : end + 1])
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
    return None


def check_js_syntax(js_path: Path) -> tuple[bool, str]:
    """Run `node --check` on a JS file when Node is available."""
    try:
        proc = subprocess.run(
            ["node", "--check", str(js_path)],
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
    except FileNotFoundError:
        return True, "node not installed; skipped syntax check"
    if proc.returncode == 0:
        return True, "ok"
    return False, (proc.stderr or proc.stdout).strip()[:1200]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
