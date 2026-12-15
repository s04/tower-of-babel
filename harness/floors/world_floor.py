"""Floor 03 (Living World): Structured JSON world evolution rendered by the harness."""

from __future__ import annotations

import html
import json
import tempfile
from pathlib import Path
from typing import Any

from harness.browser import save_thumbnail, verify_web_dir
from harness.llm import ModelCandidate, call_free_pool
from harness.utils import FloorOutcome, REPO_ROOT, extract_json_object, slugify, utc_now_iso, write_json

FLOOR_ID = "03-world"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID
WORLD_PATH = FLOOR_DIR / "world.json"

ALLOWED_TERRAINS = {"peak", "sea", "forest", "ruin", "city", "desert", "marsh"}
BANNED_META_WORDS = ("github actions", "stats.json", "timestamp", "memory.md", "wake log", "html page")

SYSTEM_PROMPT = """You are a chronicler adding ONE new turn to the Living World on Floor 03 of the Tower of Babel.
You do NOT edit HTML. The harness renders the map and chronicle from structured JSON.

Return exactly ONE fenced ```json object with these fields:
{
  "name": "Short evocative place or landmark name (2-4 words, unique)",
  "terrain": "one of: peak, sea, forest, ruin, city, desert, marsh",
  "x": 120,
  "y": 140,
  "connectsTo": "id of an existing place (or empty string if first)",
  "inhabitant": "A creature, guild, or wanderer found here (3-8 words)",
  "chronicle": "Two vivid sentences describing what arrived, changed, or was discovered here."
}

Rules:
- x must be an integer between 90 and 710; y between 70 and 430.
- Choose coordinates at least 75px away from existing places so the map stays readable.
- Never mention GitHub, AI models, timestamps, JSON, or the harness inside the lore.
- Build on previous places and inhabitants so the world feels genuinely continuous."""


def load_world() -> dict[str, Any]:
    if WORLD_PATH.exists():
        return json.loads(WORLD_PATH.read_text(encoding="utf-8"))
    return {"schemaVersion": 1, "places": [], "events": []}


def validate_move(move: dict[str, Any], world: dict[str, Any]) -> tuple[bool, str]:
    name = str(move.get("name") or "").strip()
    terrain = str(move.get("terrain") or "").strip().lower()
    inhabitant = str(move.get("inhabitant") or "").strip()
    chronicle = str(move.get("chronicle") or "").strip()
    connects_to = str(move.get("connectsTo") or "").strip()

    if len(name) < 3 or len(name) > 48:
        return False, "name must be 3..48 characters"
    if terrain not in ALLOWED_TERRAINS:
        return False, f"terrain must be one of {sorted(ALLOWED_TERRAINS)}"
    if len(inhabitant) < 4 or len(inhabitant) > 90:
        return False, "inhabitant must be 4..90 characters"
    if len(chronicle) < 30 or len(chronicle) > 420:
        return False, "chronicle must be 30..420 characters"

    combined_lower = f"{name} {inhabitant} {chronicle}".lower()
    for banned in BANNED_META_WORDS:
        if banned in combined_lower:
            return False, f"lore must stay in-world (contained banned meta term '{banned}')"

    try:
        x = int(move.get("x"))
        y = int(move.get("y"))
    except (TypeError, ValueError):
        return False, "x and y must be integers"
    if not (90 <= x <= 710 and 70 <= y <= 430):
        return False, "x must be in 90..710 and y in 70..430"

    existing_places = world.get("places", [])
    existing_ids = {p["id"] for p in existing_places}
    existing_names = {p["name"].lower() for p in existing_places}
    if name.lower() in existing_names:
        return False, f"duplicate place name '{name}'"
    if existing_places and connects_to and connects_to not in existing_ids:
        return False, f"connectsTo '{connects_to}' does not match an existing place id"
    for p in existing_places:
        dx = int(p["x"]) - x
        dy = int(p["y"]) - y
        if dx * dx + dy * dy < 60 * 60:
            return False, f"coordinates ({x}, {y}) are too close to existing place '{p['name']}' ({p['x']}, {p['y']})"
    return True, "ok"


def render_world_html(world: dict[str, Any]) -> str:
    terrain_colors = {
        "peak": "#475569",
        "sea": "#0284c7",
        "forest": "#15803d",
        "ruin": "#92400e",
        "city": "#1d4ed8",
        "desert": "#b45309",
        "marsh": "#0f766e",
    }
    places = world.get("places", [])
    by_id = {p["id"]: p for p in places}

    edges_svg: list[str] = []
    for p in places:
        target = by_id.get(p.get("connectsTo", ""))
        if target:
            edges_svg.append(
                f'<line x1="{target["x"]}" y1="{target["y"]}" x2="{p["x"]}" y2="{p["y"]}" '
                'stroke="#64748b" stroke-width="2" stroke-dasharray="5 5" opacity="0.7" />'
            )

    nodes_svg: list[str] = []
    for idx, p in enumerate(places, start=1):
        color = terrain_colors.get(p.get("terrain", "city"), "#1d4ed8")
        nodes_svg.append(
            f'<g class="place" data-turn="{idx}">'
            f'<circle cx="{p["x"]}" cy="{p["y"]}" r="12" fill="{color}" stroke="#f8fafc" stroke-width="2.5" />'
            f'<text x="{p["x"]}" y="{p["y"] + 4}" text-anchor="middle" fill="#ffffff" font-size="10" font-weight="700">{idx}</text>'
            f'<text x="{p["x"]}" y="{p["y"] + 27}" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="600">{html.escape(p["name"])}</text>'
            "</g>"
        )

    chronicle_items = "\n".join(
        f'<li><div class="meta">Turn {idx} · {html.escape(p.get("terrain", ""))} · {html.escape(p.get("routedModel", ""))}</div>'
        f'<strong>{html.escape(p["name"])}</strong> ({html.escape(p.get("inhabitant", ""))})<p>{html.escape(p.get("chronicle", ""))}</p></li>'
        for idx, p in enumerate(reversed(places), start=1)
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tower of Babel · Living World Atlas</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: ui-sans-serif, system-ui, sans-serif; background: #edf2f7; color: #142238; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 20px; display: grid; grid-template-columns: 1.45fr 1fr; gap: 20px; }}
  .map-box, .log-box {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 16px; }}
  h1 {{ margin: 0 0 6px; font-size: 20px; }}
  .sub {{ margin: 0 0 12px; color: #475569; font-size: 13px; }}
  svg {{ width: 100%; height: auto; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 4px; }}
  ul {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 12px; max-height: 460px; overflow: auto; }}
  li {{ border-left: 3px solid #1d4ed8; padding-left: 10px; }}
  .meta {{ font-size: 11px; color: #64748b; font-family: ui-monospace, monospace; }}
  li p {{ margin: 4px 0 0; font-size: 13px; line-height: 1.45; color: #334155; }}
  @media (max-width: 820px) {{ .wrap {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <section class="map-box">
    <h1>Living World Atlas</h1>
    <p class="sub">{len(places)} charted landmark(s). Every node is a schema-checked JSON turn added by a free model.</p>
    <svg viewBox="0 0 800 500" role="img" aria-label="Living World map">
      <defs>
        <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#e2e8f0" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="800" height="500" fill="url(#grid)" />
      {''.join(edges_svg)}
      {''.join(nodes_svg)}
    </svg>
  </section>
  <section class="log-box">
    <h1>Chronicle</h1>
    <p class="sub">Newest turns first.</p>
    <ul>{chronicle_items}</ul>
  </section>
</div>
</body>
</html>
"""


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()
    world = load_world()

    if mode == "fixture":
        if not world["places"]:
            world["places"].append(
                {
                    "id": "salt-spire",
                    "name": "Salt Spire",
                    "terrain": "peak",
                    "x": 220,
                    "y": 170,
                    "connectsTo": "",
                    "inhabitant": "Lantern-bearers of the First Arch",
                    "chronicle": "Surveyors carved a brass meridian into the chalk cliff above the tidal flats. Each dusk their lenses signal across the estuary to whatever settlement rises next.",
                    "mode": "fixture",
                    "provider": "seed",
                    "routedModel": "seed/world",
                    "runAt": run_at,
                }
            )
            world["places"].append(
                {
                    "id": "reed-ferry",
                    "name": "Reed Ferry",
                    "terrain": "marsh",
                    "x": 450,
                    "y": 290,
                    "connectsTo": "salt-spire",
                    "inhabitant": "Bell-ringers and flatboat weavers",
                    "chronicle": "A braided causeway now links the Salt Spire down to the warm reed channels. Travellers trade copper wire for dried peat and hand-drawn maps of the shifting shoals.",
                    "mode": "fixture",
                    "provider": "seed",
                    "routedModel": "seed/world",
                    "runAt": run_at,
                }
            )
        rendered = render_world_html(world)
        with tempfile.TemporaryDirectory(prefix="babel-world-") as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "index.html").write_text(rendered, encoding="utf-8")
            check = verify_web_dir(tmp_dir, min_stddev=8.0, interact=False)
        if not check.ok or not check.screenshot_bytes:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title="Living World Atlas",
                slug="seed-world",
                artifact_path="",
                summary="Seed world render failed verification",
                provider="seed",
                model="seed/world",
                routed_model="seed/world",
                repairs=0,
                latency_seconds=0.0,
                mode=mode,
                run_at=run_at,
                detail=check.reason,
            )
        FLOOR_DIR.mkdir(parents=True, exist_ok=True)
        write_json(WORLD_PATH, world)
        (FLOOR_DIR / "index.html").write_text(rendered, encoding="utf-8")
        save_thumbnail(check.screenshot_bytes, FLOOR_DIR / "thumb.png")
        return FloorOutcome(
            floor=FLOOR_ID,
            status="shipped",
            title="Salt Spire & Reed Ferry",
            slug="seed-world",
            artifact_path=f"floors/{FLOOR_ID}/index.html",
            summary=f"Foundation Living World initialized with {len(world['places'])} landmarks.",
            provider="seed",
            model="seed/world",
            routed_model="seed/world",
            repairs=0,
            latency_seconds=0.0,
            mode=mode,
            run_at=run_at,
        )

    compact_places = [
        {"id": p["id"], "name": p["name"], "terrain": p["terrain"], "x": p["x"], "y": p["y"], "inhabitant": p["inhabitant"]}
        for p in world.get("places", [])[-20:]
    ]
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Current world ({len(world.get('places', []))} total landmarks):\n"
                f"```json\n{json.dumps(compact_places, indent=2)}\n```\n"
                "Add ONE brand-new connected landmark and chronicle entry."
            ),
        },
    ]

    pinned: ModelCandidate | None = None
    total_latency = 0.0
    transcript: list[dict[str, object]] = []
    last_err = ""
    provider = "none"
    req_model = ""
    routed_model = ""

    for repair_idx in range(max_repairs + 1):
        reply, used = call_free_pool(
            messages,
            seed=seed,
            pinned=pinned,
            temperature=0.75,
            max_tokens=2048,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title="Living World Turn",
                slug=f"{run_at[:10]}-world",
                artifact_path="",
                summary="No free model responded for Living World turn",
                provider=reply.provider,
                model=reply.requested_model,
                routed_model=reply.routed_model,
                repairs=repair_idx,
                latency_seconds=total_latency,
                mode=mode,
                run_at=run_at,
                detail=reply.error,
                transcript=transcript,
            )
        if pinned is None and used is not None:
            pinned = used
        provider = reply.provider
        req_model = reply.requested_model
        routed_model = reply.routed_model
        move = extract_json_object(reply.content)
        if move is None:
            ok, reason = False, "response did not contain a valid JSON object"
        else:
            ok, reason = validate_move(move, world)

        transcript[-1]["valid"] = ok
        transcript[-1]["reason"] = reason
        if ok and move is not None:
            place_id = slugify(str(move["name"]))
            existing_ids = {p["id"] for p in world["places"]}
            if place_id in existing_ids:
                place_id = f"{place_id}-{len(world['places']) + 1}"
            new_place = {
                "id": place_id,
                "name": str(move["name"]).strip(),
                "terrain": str(move["terrain"]).strip().lower(),
                "x": int(move["x"]),
                "y": int(move["y"]),
                "connectsTo": str(move.get("connectsTo") or (world["places"][-1]["id"] if world["places"] else "")).strip(),
                "inhabitant": str(move["inhabitant"]).strip(),
                "chronicle": str(move["chronicle"]).strip(),
                "mode": mode,
                "provider": provider,
                "routedModel": routed_model,
                "runAt": run_at,
            }
            world["places"].append(new_place)
            rendered = render_world_html(world)
            with tempfile.TemporaryDirectory(prefix="babel-world-") as tmp:
                tmp_dir = Path(tmp)
                (tmp_dir / "index.html").write_text(rendered, encoding="utf-8")
                check = verify_web_dir(tmp_dir, min_stddev=8.0, interact=False)
            FLOOR_DIR.mkdir(parents=True, exist_ok=True)
            write_json(WORLD_PATH, world)
            (FLOOR_DIR / "index.html").write_text(rendered, encoding="utf-8")
            if check.screenshot_bytes:
                save_thumbnail(check.screenshot_bytes, FLOOR_DIR / "thumb.png")
            return FloorOutcome(
                floor=FLOOR_ID,
                status="shipped",
                title=new_place["name"],
                slug=f"{run_at[:10]}-{place_id}",
                artifact_path=f"floors/{FLOOR_ID}/index.html",
                summary=f"{routed_model} charted '{new_place['name']}' ({new_place['terrain']}).",
                provider=provider,
                model=req_model,
                routed_model=routed_model,
                repairs=repair_idx,
                latency_seconds=total_latency,
                mode=mode,
                run_at=run_at,
                transcript=transcript,
            )

        last_err = reason
        if repair_idx < max_repairs:
            messages.append({"role": "assistant", "content": reply.content[:1500]})
            messages.append(
                {
                    "role": "user",
                    "content": f"Schema check rejected that move: {reason}. Return ONE valid fenced ```json object.",
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title="Living World Turn",
        slug=f"{run_at[:10]}-world",
        artifact_path="",
        summary=f"{routed_model} failed Living World schema validation.",
        provider=provider,
        model=req_model,
        routed_model=routed_model,
        repairs=max_repairs,
        latency_seconds=total_latency,
        mode=mode,
        run_at=run_at,
        detail=last_err,
        transcript=transcript,
    )
