"""Floor 02 (Toys): Fresh-canvas single-file interactive HTML/JS toys verified in Chromium."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from harness.browser import save_thumbnail, verify_web_dir
from harness.llm import ModelCandidate, call_free_pool
from harness.utils import FloorOutcome, REPO_ROOT, extract_fenced_block, slugify, utc_now_iso, write_json

FLOOR_ID = "02-toys"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID

SPARK_A = [
    "falling sand",
    "orbital gravity",
    "cellular life",
    "pendulum waves",
    "magnetic particles",
    "boids flock",
    "spring cloth",
    "hexagonal maze",
    "ripple pond",
    "bouncing prisms",
    "recursive tree",
    "voronoi cells",
]

SPARK_B = [
    "click to spawn",
    "keyboard steering",
    "drag to sculpt",
    "slow-motion toggle",
    "trail persistence",
    "gravity flip",
    "color harmony",
    "one-button timing",
]

SYSTEM_PROMPT = """You are building Floor 02 (Daily Toys) of the Tower of Babel.
Build ONE self-contained, immediately visual, interactive HTML/CSS/JS micro-toy in a single `index.html` file.

Rules:
- Return exactly ONE fenced ```html code block. No prose outside the block.
- Zero external dependencies (no CDN links, no external fonts/images/scripts).
- Must render something visually rich IMMEDIATELY on load (do not wait for a start button on a blank screen).
- Respond to mouse/touch clicks or drags and keyboard Space/arrows.
- Include a compact title and 1-line control hint in the corner, and keep the entire file under 320 lines.
- Must run with zero console errors or uncaught exceptions."""

SEED_TOY_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbital Pendulum Harmonics</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0f172a; color: #e2e8f0; font-family: ui-sans-serif, system-ui, sans-serif; overflow: hidden; }
  canvas { display: block; width: 100vw; height: 100vh; cursor: crosshair; }
  .hud { position: fixed; top: 14px; left: 16px; background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(148, 163, 184, 0.3); padding: 10px 14px; border-radius: 6px; font-size: 13px; }
  .hud strong { display: block; font-size: 15px; margin-bottom: 2px; color: #f8fafc; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<div class="hud"><strong>Orbital Pendulum Harmonics</strong>Click to drop an attractor · Space to toggle trails</div>
<script>
const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d");
let w = 0, h = 0, trails = true, t = 0;
const attractors = [];
const orbs = [];

function resize() {
  w = canvas.width = window.innerWidth;
  h = canvas.height = window.innerHeight;
  if (!attractors.length) {
    attractors.push({ x: w * 0.38, y: h * 0.5 }, { x: w * 0.62, y: h * 0.5 });
  }
}
window.addEventListener("resize", resize);
resize();

for (let i = 0; i < 42; i++) {
  const angle = (i / 42) * Math.PI * 2;
  const r = 110 + (i % 5) * 28;
  orbs.push({
    x: w * 0.5 + Math.cos(angle) * r,
    y: h * 0.5 + Math.sin(angle) * r,
    vx: -Math.sin(angle) * 2.1,
    vy: Math.cos(angle) * 2.1,
    hue: 195 + (i * 4) % 140
  });
}

canvas.addEventListener("click", (e) => {
  attractors.push({ x: e.clientX, y: e.clientY });
  if (attractors.length > 5) attractors.shift();
});
window.addEventListener("keydown", (e) => {
  if (e.code === "Space") trails = !trails;
});

function tick() {
  t += 0.016;
  ctx.fillStyle = trails ? "rgba(15, 23, 42, 0.14)" : "#0f172a";
  ctx.fillRect(0, 0, w, h);

  for (const a of attractors) {
    ctx.beginPath();
    ctx.arc(a.x, a.y, 7, 0, Math.PI * 2);
    ctx.fillStyle = "#f59e0b";
    ctx.fill();
  }

  for (const o of orbs) {
    for (const a of attractors) {
      const dx = a.x - o.x, dy = a.y - o.y;
      const distSq = Math.max(900, dx * dx + dy * dy);
      const force = 160 / distSq;
      o.vx += dx * force;
      o.vy += dy * force;
    }
    o.vx *= 0.996;
    o.vy *= 0.996;
    o.x += o.vx;
    o.y += o.vy;
    ctx.beginPath();
    ctx.arc(o.x, o.y, 4.2, 0, Math.PI * 2);
    ctx.fillStyle = `hsl(${o.hue}, 85%, 64%)`;
    ctx.fill();
  }
  requestAnimationFrame(tick);
}
tick();
</script>
</body>
</html>
"""


def _existing_sparks() -> set[str]:
    seen: set[str] = set()
    if not FLOOR_DIR.exists():
        return seen
    for meta_path in FLOOR_DIR.glob("*/meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("spark"):
                seen.add(str(meta["spark"]))
        except Exception:
            continue
    return seen


def pick_spark(seed: int) -> str:
    seen = _existing_sparks()
    combos = [f"{a} + {b}" for a in SPARK_A for b in SPARK_B]
    fresh = [c for c in combos if c not in seen]
    pool = fresh if fresh else combos
    return pool[seed % len(pool)]


def _extract_title(html: str, fallback: str) -> str:
    start = html.lower().find("<title>")
    end = html.lower().find("</title>")
    if start != -1 and end > start:
        title = html[start + 7 : end].strip()
        if title:
            return title[:72]
    return fallback


def _has_forbidden_external_refs(html: str) -> list[str]:
    lower = html.lower()
    bad: list[str] = []
    for needle in ('src="http://', 'src="https://', "src='http://", "src='https://", 'href="https://cdn'):
        if needle in lower:
            bad.append(f"external dependency reference ({needle})")
    return bad


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()
    date_prefix = run_at[:10]
    spark = pick_spark(seed)
    slug = f"{date_prefix}-{slugify(spark)}"

    if mode == "fixture":
        slug = "seed-orbital-pendulum"
        with tempfile.TemporaryDirectory(prefix="babel-toy-") as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "index.html").write_text(SEED_TOY_HTML, encoding="utf-8")
            check = verify_web_dir(tmp_dir, min_stddev=8.0, interact=True)
        if not check.ok or not check.screenshot_bytes:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title="Orbital Pendulum Harmonics",
                slug=slug,
                artifact_path="",
                summary="Seed toy failed Playwright verification",
                provider="seed",
                model="seed/toy",
                routed_model="seed/toy",
                repairs=0,
                latency_seconds=0.0,
                mode=mode,
                run_at=run_at,
                detail=check.reason,
            )
        dest_dir = FLOOR_DIR / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "index.html").write_text(SEED_TOY_HTML, encoding="utf-8")
        save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
        meta = {
            "floor": FLOOR_ID,
            "slug": slug,
            "title": "Orbital Pendulum Harmonics",
            "spark": "orbital gravity + trail persistence",
            "status": "shipped",
            "mode": mode,
            "provider": "seed",
            "model": "seed/toy",
            "routedModel": "seed/toy",
            "repairs": 0,
            "visualStddev": check.visual_stddev,
            "runAt": run_at,
            "summary": "Foundation interactive orbital particle canvas verified in headless Chromium.",
        }
        write_json(dest_dir / "meta.json", meta)
        return FloorOutcome(
            floor=FLOOR_ID,
            status="shipped",
            title=meta["title"],
            slug=slug,
            artifact_path=f"floors/{FLOOR_ID}/{slug}/index.html",
            summary=meta["summary"],
            provider="seed",
            model="seed/toy",
            routed_model="seed/toy",
            repairs=0,
            latency_seconds=0.0,
            mode=mode,
            run_at=run_at,
        )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Today's creative spark: {spark}\n"
                "Design and build a memorable, playful single-file HTML5 canvas or SVG micro-toy inspired by this spark."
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
            temperature=0.7,
            max_tokens=6144,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title=spark.title(),
                slug=slug,
                artifact_path="",
                summary=f"No free model responded for spark '{spark}'",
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
        html = extract_fenced_block(reply.content, ("html",))
        ext_errors = _has_forbidden_external_refs(html)
        if ext_errors:
            check_ok = False
            reason = "; ".join(ext_errors)
            check = None
        else:
            with tempfile.TemporaryDirectory(prefix="babel-toy-") as tmp:
                tmp_dir = Path(tmp)
                (tmp_dir / "index.html").write_text(html, encoding="utf-8")
                check = verify_web_dir(tmp_dir, min_stddev=8.0, interact=True)
            check_ok = check.ok and check.screenshot_bytes is not None
            reason = check.reason

        transcript[-1]["browserOk"] = check_ok
        transcript[-1]["reason"] = reason
        if check_ok and check is not None and check.screenshot_bytes is not None:
            title = _extract_title(html, spark.title())
            dest_dir = FLOOR_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "index.html").write_text(html, encoding="utf-8")
            save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
            meta = {
                "floor": FLOOR_ID,
                "slug": slug,
                "title": title,
                "spark": spark,
                "status": "shipped",
                "mode": mode,
                "provider": provider,
                "model": req_model,
                "routedModel": routed_model,
                "repairs": repair_idx,
                "visualStddev": check.visual_stddev,
                "runAt": run_at,
                "summary": f"{routed_model} built '{title}' from spark '{spark}'.",
            }
            write_json(dest_dir / "meta.json", meta)
            return FloorOutcome(
                floor=FLOOR_ID,
                status="shipped",
                title=title,
                slug=slug,
                artifact_path=f"floors/{FLOOR_ID}/{slug}/index.html",
                summary=meta["summary"],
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
            messages.append({"role": "assistant", "content": f"```html\n{html[:6000]}```"})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Headless Chromium rejected that toy: {reason}\n"
                        "Fix it so it renders immediately with visible graphics, zero console errors, and no external CDNs. "
                        "Return one complete fenced ```html block."
                    ),
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title=spark.title(),
        slug=slug,
        artifact_path="",
        summary=f"{routed_model} failed toy verification for '{spark}'.",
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
