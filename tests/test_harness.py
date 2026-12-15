"""Deterministic unit tests for the Tower of Babel harness."""

from __future__ import annotations

import unittest

from harness.floors.world_floor import validate_move
from harness.ledger import recompute_aggregates
from harness.llm import ModelCandidate, extract_usable_content, rotate_candidates
from harness.run import select_floors
from harness.utils import extract_fenced_block, extract_json_object


class HarnessTests(unittest.TestCase):
    def test_extract_usable_content_rejects_reasoning_only_null(self) -> None:
        empty_body = {"choices": [{"finish_reason": "length", "message": {"content": None, "reasoning": "thinking"}}]}
        self.assertEqual(extract_usable_content(empty_body), "")
        whitespace_body = {"choices": [{"message": {"content": "   \n"}}]}
        self.assertEqual(extract_usable_content(whitespace_body), "")
        good_body = {"choices": [{"message": {"content": "```zig\npub fn ok() void {}\n```"}}]}
        self.assertIn("pub fn ok", extract_usable_content(good_body))

    def test_rotate_candidates(self) -> None:
        pool = [
            ModelCandidate("a", "m1", "https://a", "k"),
            ModelCandidate("b", "m2", "https://b", "k"),
            ModelCandidate("c", "m3", "https://c", "k"),
        ]
        rotated = rotate_candidates(pool, 4)
        self.assertEqual([c.model for c in rotated], ["m2", "m3", "m1"])

    def test_extract_fenced_and_json(self) -> None:
        raw = "Here is code:\n```glsl\n#version 300 es\nvoid main() {}\n```\nDone."
        self.assertEqual(extract_fenced_block(raw, ("glsl",)), "#version 300 es\nvoid main() {}\n")
        obj = extract_json_object('Sure:\n```json\n{"name":"Glass Harbor","x":200}\n```')
        self.assertIsNotNone(obj)
        assert obj is not None
        self.assertEqual(obj["name"], "Glass Harbor")

    def test_world_move_blocks_meta_and_proximity(self) -> None:
        world = {"places": [{"id": "salt-spire", "name": "Salt Spire", "x": 200, "y": 200}]}
        bad_meta = {
            "name": "Wake Log Station",
            "terrain": "city",
            "x": 400,
            "y": 300,
            "connectsTo": "salt-spire",
            "inhabitant": "Keepers of the archive",
            "chronicle": "They updated stats.json and refreshed the timestamp every morning on the cliff.",
        }
        ok, reason = validate_move(bad_meta, world)
        self.assertFalse(ok)
        self.assertIn("meta", reason)

        too_close = {
            "name": "Chalk Pier",
            "terrain": "sea",
            "x": 210,
            "y": 210,
            "connectsTo": "salt-spire",
            "inhabitant": "Net menders of the outer reef",
            "chronicle": "Lantern barges moor along the limestone steps before the tide slips out into the bay.",
        }
        ok, reason = validate_move(too_close, world)
        self.assertFalse(ok)
        self.assertIn("close", reason)

        good = dict(too_close, x=420, y=280)
        ok, _ = validate_move(good, world)
        self.assertTrue(ok)

    def test_ledger_aggregates_only_live_runs(self) -> None:
        runs = [
            {"floor": "01-zig", "mode": "fixture", "status": "shipped", "routedModel": "seed/zig", "repairs": 0, "latencySeconds": 0.2},
            {"floor": "01-zig", "mode": "live", "provider": "groq", "status": "shipped", "routedModel": "llama-3.3-70b", "repairs": 1, "latencySeconds": 2.4, "runAt": "2026-12-15T00:00:00Z"},
            {"floor": "02-toys", "mode": "live", "provider": "groq", "status": "failed", "routedModel": "llama-3.3-70b", "repairs": 2, "latencySeconds": 3.6, "runAt": "2026-12-15T01:00:00Z"},
        ]
        models, floors = recompute_aggregates(runs)
        self.assertEqual(list(models.keys()), ["llama-3.3-70b"])
        self.assertEqual(models["llama-3.3-70b"]["passRate"], 50.0)
        self.assertEqual(floors["01-zig"]["shipped"], 1)

    def test_floor_rotation(self) -> None:
        seen = {select_floors("auto", d)[0] for d in range(6)}
        self.assertEqual(len(seen), 6)


if __name__ == "__main__":
    unittest.main()
