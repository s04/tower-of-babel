"""Unified CLI runner for all six bounded floors of the Tower of Babel."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from harness.floors import shader_floor, sound_floor, tools_floor, toys_floor, world_floor, zig_floor
from harness.ledger import record_run
from harness.site_builder import build_site
from harness.utils import FloorOutcome, REPO_ROOT, write_json

FLOORS: list[tuple[str, str, Callable[..., FloorOutcome]]] = [
    ("01-zig", "Zig 0.16 Systems", zig_floor.run_floor),
    ("02-toys", "Daily Toys", toys_floor.run_floor),
    ("03-world", "Living World", world_floor.run_floor),
    ("04-shaders", "Shader Garden", shader_floor.run_floor),
    ("05-sound", "Sound Garden", sound_floor.run_floor),
    ("06-tools", "Micro-Utilities", tools_floor.run_floor),
]

FLOOR_MAP = {floor_id: runner for floor_id, _, runner in FLOORS}


def select_floors(choice: str, day_of_year: int) -> list[str]:
    if choice == "all":
        return [floor_id for floor_id, _, _ in FLOORS]
    if choice == "auto":
        return [FLOORS[day_of_year % len(FLOORS)][0]]
    if choice in FLOOR_MAP:
        return [choice]
    raise SystemExit(f"Unknown floor {choice!r}. Valid: auto, all, {', '.join(FLOOR_MAP)}")


def write_ci_outputs(outcomes: list[FloorOutcome], *, any_shipped: bool) -> None:
    out_path = os.getenv("GITHUB_OUTPUT")
    if out_path:
        with Path(out_path).open("a", encoding="utf-8") as handle:
            handle.write(f"shipped={'true' if any_shipped else 'false'}\n")
            handle.write(f"floors={','.join(o.floor for o in outcomes)}\n")

    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as handle:
            handle.write("## Tower of Babel Run\n\n")
            handle.write("| Floor | Status | Model | Repairs | Summary |\n")
            handle.write("| --- | --- | --- | ---: | --- |\n")
            for o in outcomes:
                model_label = o.routed_model or o.model or "-"
                handle.write(f"| `{o.floor}` | `{o.status}` | `{model_label}` | {o.repairs} | {o.summary} |\n")
            handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one or all bounded floors of the Tower of Babel.")
    parser.add_argument("--floor", default=os.getenv("BABEL_FLOOR", "auto"))
    parser.add_argument("--mode", choices=("live", "fixture"), default=os.getenv("BABEL_MODE", "live"))
    parser.add_argument("--max-repairs", type=int, default=int(os.getenv("BABEL_MAX_REPAIRS", "2")))
    parser.add_argument("--site-dir", default=str(REPO_ROOT / "_site"))
    parser.add_argument("--build-only", action="store_true", help="Rebuild the static site without running a floor.")
    args = parser.parse_args()

    ledger_path = REPO_ROOT / "data" / "leaderboard.json"
    site_dir = Path(args.site_dir)

    if args.build_only:
        build_site(REPO_ROOT, site_dir)
        print(f"Built site at {site_dir}")
        return 0

    now = datetime.now(timezone.utc)
    day_of_year = now.timetuple().tm_yday
    selected = select_floors(args.floor, day_of_year)

    outcomes: list[FloorOutcome] = []
    artifacts_dir = REPO_ROOT / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    for idx, floor_id in enumerate(selected):
        runner = FLOOR_MAP[floor_id]
        seed = day_of_year * 7 + idx
        outcome = runner(mode=args.mode, seed=seed, max_repairs=args.max_repairs)
        outcomes.append(outcome)

        # Save detailed debug transcript ONLY to gitignored artifacts/ (never bloats git!).
        write_json(
            artifacts_dir / f"{floor_id}-{outcome.slug}.json",
            {
                "outcome": outcome.to_ledger_entry(),
                "transcript": outcome.transcript or [],
            },
        )

        # Never pollute git leaderboard on skipped runs when all free providers are unreachable.
        if outcome.status != "skipped":
            record_run(ledger_path, outcome.to_ledger_entry())

        print(json.dumps(outcome.to_ledger_entry(), sort_keys=True))

    build_site(REPO_ROOT, site_dir)
    any_shipped = any(o.status == "shipped" for o in outcomes)
    write_ci_outputs(outcomes, any_shipped=any_shipped)

    # Return 0 cleanly if at least one floor ran (or all providers were rate-limited in live mode,
    # keeping Actions green while reporting skipped status in the step summary).
    if args.mode == "fixture" and not all(o.status == "shipped" for o in outcomes):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
