"""Floor 05 (Sound): Generative WebAudio patches verified by OfflineAudioContext RMS."""

from __future__ import annotations

import html
import json
import tempfile
from pathlib import Path

from harness.browser import save_thumbnail, verify_web_dir
from harness.llm import ModelCandidate, call_free_pool
from harness.utils import (
    FloorOutcome,
    REPO_ROOT,
    check_js_syntax,
    extract_fenced_block,
    slugify,
    utc_now_iso,
    write_json,
)

FLOOR_ID = "05-sound"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID

THEMES = [
    "pentatonic glass chimes",
    "polyrhythmic bass pulse",
    "warm brass chord drone",
    "arpeggiated FM bell motif",
    "dub delay chord wash",
    "euclidean percussive groove",
    "clockwork music box",
    "deep oceanic subharmonic swell",
]

SYSTEM_PROMPT = """You are building Floor 05 (Sound Garden) of the Tower of Babel.
Write ONE pure zero-dependency JavaScript file (`patch.js`) using ONLY the native WebAudio API.

Contract (must follow exactly):
```js
window.BABEL_PATCH = {
  title: "Short evocative patch title",
  description: "One sentence describing the sound.",
  bpm: 112,
  schedule(ctx, destination, durationSeconds) {
    // Schedule oscillators / filters / gain envelopes from ctx.currentTime to ctx.currentTime + durationSeconds.
    // Must work identically in both live AudioContext and OfflineAudioContext!
  }
};
```

Rules:
- Return exactly ONE fenced ```js code block. No prose.
- Do NOT use `setInterval` or `setTimeout` inside `schedule` (use `ctx.currentTime + offset` WebAudio scheduling so `OfflineAudioContext` renders real audio!).
- Keep peak gain modest (<= 0.35) with smooth envelopes to avoid harsh clipping.
- Keep under 120 lines. Zero external samples or URLs."""

SEED_PATCH_JS = """window.BABEL_PATCH = {
  title: "Pentatonic Glass Chimes",
  description: "A shimmering D-major pentatonic FM chime arpeggio layered over a warm low fifth drone.",
  bpm: 108,
  schedule(ctx, destination, durationSeconds) {
    const start = ctx.currentTime;
    const scale = [293.66, 329.63, 369.99, 440.0, 493.88, 587.33, 659.25, 739.99];
    const step = 60 / this.bpm / 2;

    // Warm drone bed
    const drone = ctx.createOscillator();
    const droneFilter = ctx.createBiquadFilter();
    const droneGain = ctx.createGain();
    drone.type = "triangle";
    drone.frequency.setValueAtTime(146.83, start);
    droneFilter.type = "lowpass";
    droneFilter.frequency.setValueAtTime(420, start);
    droneGain.gain.setValueAtTime(0.001, start);
    droneGain.gain.exponentialRampToValueAtTime(0.11, start + 0.4);
    droneGain.gain.setValueAtTime(0.11, Math.max(start + 0.5, start + durationSeconds - 0.5));
    droneGain.gain.exponentialRampToValueAtTime(0.0001, start + durationSeconds);
    drone.connect(droneFilter).connect(droneGain).connect(destination);
    drone.start(start);
    drone.stop(start + durationSeconds + 0.05);

    // Chime notes
    const pattern = [0, 2, 4, 5, 3, 6, 4, 7, 5, 2, 1, 4];
    let idx = 0;
    for (let t = 0; t < durationSeconds - 0.1; t += step) {
      const freq = scale[pattern[idx % pattern.length]];
      const when = start + t;
      const osc = ctx.createOscillator();
      const mod = ctx.createOscillator();
      const modGain = ctx.createGain();
      const env = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, when);
      mod.type = "sine";
      mod.frequency.setValueAtTime(freq * 2.0, when);
      modGain.gain.setValueAtTime(freq * 0.35, when);
      modGain.gain.exponentialRampToValueAtTime(1.0, when + 0.45);

      env.gain.setValueAtTime(0.0001, when);
      env.gain.linearRampToValueAtTime(0.16, when + 0.015);
      env.gain.exponentialRampToValueAtTime(0.0001, when + 0.55);

      mod.connect(modGain).connect(osc.frequency);
      osc.connect(env).connect(destination);
      osc.start(when);
      mod.start(when);
      osc.stop(when + 0.6);
      mod.stop(when + 0.6);
      idx += 1;
    }
  }
};
"""


def build_sound_host_html(patch_js: str, routed_model: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tower of Babel · Sound Patch</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; background: #142238; color: #f8fafc; font-family: ui-sans-serif, system-ui, sans-serif; padding: 24px; }}
  .card {{ width: min(720px, 100%); background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 22px; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; }}
  p {{ margin: 0 0 14px; color: #cbd5e1; font-size: 14px; line-height: 1.45; }}
  .controls {{ display: flex; align-items: center; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }}
  button {{ background: #2563eb; color: #ffffff; border: 0; border-radius: 5px; padding: 9px 18px; font-weight: 600; cursor: pointer; font-size: 14px; }}
  button.secondary {{ background: #334155; }}
  .meta {{ font-family: ui-monospace, monospace; font-size: 12px; color: #94a3b8; }}
  canvas {{ width: 100%; height: 180px; display: block; background: #0f172a; border: 1px solid #334155; border-radius: 6px; }}
</style>
</head>
<body>
<div class="card">
  <h1 id="title">Sound Patch</h1>
  <p id="desc"></p>
  <div class="controls">
    <button id="play-btn" type="button">Play 8s loop</button>
    <button id="stop-btn" class="secondary" type="button">Stop</button>
    <span class="meta" id="status">Rendering waveform preview...</span>
    <span class="meta">{html.escape(routed_model)}</span>
  </div>
  <canvas id="wave" width="680" height="180"></canvas>
</div>
<script>
{patch_js}
</script>
<script>
const patch = window.BABEL_PATCH;
if (!patch || typeof patch.schedule !== "function") {{
  console.error("Missing window.BABEL_PATCH.schedule(ctx, destination, durationSeconds)");
  throw new Error("Invalid BABEL_PATCH contract");
}}
document.getElementById("title").textContent = patch.title || "Sound Patch";
document.getElementById("desc").textContent = patch.description || "";
document.title = patch.title || "Sound Patch";

const canvas = document.getElementById("wave");
const c2d = canvas.getContext("2d");
const statusEl = document.getElementById("status");
let liveCtx = null;

function drawWaveform(samples) {{
  const w = canvas.width, h = canvas.height;
  c2d.fillStyle = "#0f172a";
  c2d.fillRect(0, 0, w, h);
  c2d.strokeStyle = "#334155";
  c2d.beginPath();
  c2d.moveTo(0, h / 2);
  c2d.lineTo(w, h / 2);
  c2d.stroke();

  c2d.strokeStyle = "#38bdf8";
  c2d.lineWidth = 2;
  c2d.beginPath();
  const stride = Math.max(1, Math.floor(samples.length / w));
  for (let x = 0; x < w; x++) {{
    let peak = 0;
    const base = x * stride;
    for (let j = 0; j < stride && base + j < samples.length; j++) {{
      const v = Math.abs(samples[base + j]);
      if (v > peak) peak = v;
    }}
    const yTop = h / 2 - peak * (h * 0.44);
    const yBot = h / 2 + peak * (h * 0.44);
    c2d.moveTo(x, yTop);
    c2d.lineTo(x, yBot);
  }}
  c2d.stroke();
}}

async function renderPreview() {{
  const sampleRate = 22050;
  const duration = 2.0;
  const offline = new OfflineAudioContext(1, sampleRate * duration, sampleRate);
  patch.schedule(offline, offline.destination, duration);
  const buffer = await offline.startRendering();
  const data = buffer.getChannelData(0);
  let sumSq = 0;
  for (let i = 0; i < data.length; i++) sumSq += data[i] * data[i];
  const rms = Math.sqrt(sumSq / data.length);
  window.__BABEL_AUDIO_RMS = rms;
  window.__BABEL_PATCH_META = {{ title: patch.title || "", description: patch.description || "", bpm: patch.bpm || 120 }};
  drawWaveform(data);
  statusEl.textContent = `${{patch.bpm || 120}} BPM · RMS ${{rms.toFixed(4)}}`;
}}

renderPreview().catch((err) => {{
  console.error("OFFLINE_AUDIO_ERROR: " + err.message);
  statusEl.textContent = "Error: " + err.message;
}});

document.getElementById("play-btn").addEventListener("click", async () => {{
  if (liveCtx) {{ try {{ await liveCtx.close(); }} catch {{}} }}
  liveCtx = new (window.AudioContext || window.webkitAudioContext)();
  patch.schedule(liveCtx, liveCtx.destination, 8.0);
  statusEl.textContent = "Playing 8s WebAudio sequence...";
}});

document.getElementById("stop-btn").addEventListener("click", async () => {{
  if (liveCtx) {{ try {{ await liveCtx.close(); }} catch {{}} liveCtx = null; }}
  statusEl.textContent = "Stopped";
}});
</script>
</body>
</html>
"""


def _existing_themes() -> set[str]:
    seen: set[str] = set()
    if not FLOOR_DIR.exists():
        return seen
    for meta_path in FLOOR_DIR.glob("*/meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("theme"):
                seen.add(str(meta["theme"]))
        except Exception:
            continue
    return seen


def pick_theme(seed: int) -> str:
    seen = _existing_themes()
    fresh = [t for t in THEMES if t not in seen]
    pool = fresh if fresh else THEMES
    return pool[seed % len(pool)]


def verify_sound_patch(patch_js: str, routed_model: str):
    host_html = build_sound_host_html(patch_js, routed_model)
    extracted_meta: dict[str, object] = {}

    def _check_rms(page: object) -> list[str]:
        errs: list[str] = []
        rms = page.evaluate("() => window.__BABEL_AUDIO_RMS")  # type: ignore[attr-defined]
        meta = page.evaluate("() => window.__BABEL_PATCH_META || {}")  # type: ignore[attr-defined]
        if isinstance(meta, dict):
            extracted_meta.update(meta)
        if not isinstance(rms, (int, float)) or rms < 0.002:
            errs.append(f"OfflineAudioContext output is silent or missing (RMS={rms!r}, need >= 0.002)")
        return errs

    with tempfile.TemporaryDirectory(prefix="babel-sound-") as tmp:
        tmp_dir = Path(tmp)
        js_path = tmp_dir / "patch.js"
        js_path.write_text(patch_js, encoding="utf-8")
        syntax_ok, syntax_msg = check_js_syntax(js_path)
        if not syntax_ok:
            return False, f"JS syntax error: {syntax_msg}", None, host_html, extracted_meta
        (tmp_dir / "index.html").write_text(host_html, encoding="utf-8")
        check = verify_web_dir(tmp_dir, min_stddev=6.0, interact=False, wait_ms=800, custom_check=_check_rms)
    return check.ok, check.reason, check, host_html, extracted_meta


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()
    theme = pick_theme(seed)
    slug = f"{run_at[:10]}-{slugify(theme)}"

    if mode == "fixture":
        slug = "seed-pentatonic-chimes"
        ok, reason, check, host_html, patch_meta = verify_sound_patch(SEED_PATCH_JS, "seed/webaudio")
        if not ok or check is None or not check.screenshot_bytes:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title="Pentatonic Glass Chimes",
                slug=slug,
                artifact_path="",
                summary="Seed sound patch failed OfflineAudioContext check",
                provider="seed",
                model="seed/webaudio",
                routed_model="seed/webaudio",
                repairs=0,
                latency_seconds=0.0,
                mode=mode,
                run_at=run_at,
                detail=reason,
            )
        dest_dir = FLOOR_DIR / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "patch.js").write_text(SEED_PATCH_JS, encoding="utf-8")
        (dest_dir / "index.html").write_text(host_html, encoding="utf-8")
        save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
        meta = {
            "floor": FLOOR_ID,
            "slug": slug,
            "title": str(patch_meta.get("title") or "Pentatonic Glass Chimes"),
            "theme": "pentatonic glass chimes",
            "bpm": patch_meta.get("bpm", 108),
            "status": "shipped",
            "mode": mode,
            "provider": "seed",
            "model": "seed/webaudio",
            "routedModel": "seed/webaudio",
            "repairs": 0,
            "runAt": run_at,
            "summary": "Foundation WebAudio FM chime patch verified non-silent via OfflineAudioContext.",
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
            model="seed/webaudio",
            routed_model="seed/webaudio",
            repairs=0,
            latency_seconds=0.0,
            mode=mode,
            run_at=run_at,
        )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Today's generative sound theme: {theme}\nCompose a musical, non-silent WebAudio patch."},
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
            max_tokens=3072,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title=theme.title(),
                slug=slug,
                artifact_path="",
                summary=f"No free model responded for sound '{theme}'",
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
        patch_js = extract_fenced_block(reply.content, ("js", "javascript"))
        ok, reason, check, host_html, patch_meta = verify_sound_patch(patch_js, routed_model)
        transcript[-1]["audioOk"] = ok
        transcript[-1]["reason"] = reason
        if ok and check is not None and check.screenshot_bytes is not None:
            title = str(patch_meta.get("title") or theme.title())[:72]
            dest_dir = FLOOR_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "patch.js").write_text(patch_js, encoding="utf-8")
            (dest_dir / "index.html").write_text(host_html, encoding="utf-8")
            save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
            meta = {
                "floor": FLOOR_ID,
                "slug": slug,
                "title": title,
                "theme": theme,
                "bpm": patch_meta.get("bpm", 120),
                "status": "shipped",
                "mode": mode,
                "provider": provider,
                "model": req_model,
                "routedModel": routed_model,
                "repairs": repair_idx,
                "runAt": run_at,
                "summary": f"{routed_model} composed '{title}' ({theme}), verified non-silent.",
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
            messages.append({"role": "assistant", "content": f"```js\n{patch_js}```"})
            messages.append(
                {
                    "role": "user",
                    "content": f"WebAudio verification failed: {reason}\nFix `patch.js` and return one fenced ```js block.",
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title=theme.title(),
        slug=slug,
        artifact_path="",
        summary=f"{routed_model} failed sound verification for '{theme}'.",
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
