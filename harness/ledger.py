"""Compact gold leaderboard and run ledger (keeps git tiny while tracking every model)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def load_ledger(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schemaVersion": 1, "runs": [], "models": {}, "floors": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def recompute_aggregates(runs: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    models: dict[str, dict[str, Any]] = {}
    floors: dict[str, dict[str, Any]] = {}
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_floor: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for run in runs:
        if run.get("mode") != "live":
            continue
        model_key = run.get("routedModel") or run.get("model") or "unknown"
        by_model[model_key].append(run)
        by_floor[run.get("floor", "unknown")].append(run)

    for model_key, items in sorted(by_model.items()):
        passed = sum(1 for item in items if item.get("status") == "shipped")
        repairs = [int(item.get("repairs", 0)) for item in items]
        latencies = [float(item.get("latencySeconds", 0.0)) for item in items if item.get("latencySeconds") is not None]
        floor_hits: dict[str, dict[str, int]] = {}
        for item in items:
            fl = item.get("floor", "unknown")
            bucket = floor_hits.setdefault(fl, {"attempts": 0, "shipped": 0})
            bucket["attempts"] += 1
            if item.get("status") == "shipped":
                bucket["shipped"] += 1
        models[model_key] = {
            "provider": items[-1].get("provider", ""),
            "attempts": len(items),
            "shipped": passed,
            "passRate": round(100.0 * passed / len(items), 1) if items else 0.0,
            "avgRepairs": round(sum(repairs) / len(repairs), 2) if repairs else 0.0,
            "avgLatencySeconds": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
            "byFloor": floor_hits,
        }

    for floor_key, items in sorted(by_floor.items()):
        passed = sum(1 for item in items if item.get("status") == "shipped")
        floors[floor_key] = {
            "attempts": len(items),
            "shipped": passed,
            "passRate": round(100.0 * passed / len(items), 1) if items else 0.0,
            "lastRunAt": items[-1].get("runAt", ""),
        }

    return models, floors


def record_run(path: Path, entry: dict[str, Any]) -> dict[str, Any]:
    ledger = load_ledger(path)
    runs: list[dict[str, Any]] = ledger.get("runs", [])
    runs.append(entry)
    # Keep the most recent 500 entries in the compact JSON ledger.
    runs = runs[-500:]
    models, floors = recompute_aggregates(runs)
    updated = {
        "schemaVersion": 1,
        "updatedAt": entry.get("runAt", ""),
        "totalRuns": len(runs),
        "models": models,
        "floors": floors,
        "runs": runs,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(updated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return updated
