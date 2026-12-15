"""Floor 04 (Shaders): GLSL ES 3.00 fragment shaders verified via WebGL2 in headless Chromium."""

from __future__ import annotations

import html
import json
import tempfile
from pathlib import Path

from harness.browser import save_thumbnail, verify_web_dir
from harness.llm import ModelCandidate, call_free_pool
from harness.utils import FloorOutcome, REPO_ROOT, extract_fenced_block, slugify, utc_now_iso, write_json

FLOOR_ID = "04-shaders"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID

THEMES = [
    "concentric interference ripples",
    "voronoi stained glass",
    "kaleidoscopic polar symmetry",
    "neon topographic contour lines",
    "solar eclipse corona",
    "molten lava metaballs",
    "warped checkerboard tunnel",
    "northern lights curtains",
    "crystalline diffraction grating",
    "cybernetic oscilloscope grid",
]

SYSTEM_PROMPT = """You are building Floor 04 (Shader Garden) of the Tower of Babel.
Write ONE pure GLSL ES 3.00 fragment shader (`shader.frag`).

Rules:
- Return exactly ONE fenced ```glsl code block. No prose.
- Start with `#version 300 es` and `precision highp float;`.
- Available uniforms:
  - `uniform vec2 u_resolution;`
  - `uniform float u_time;`
  - `uniform vec2 u_mouse;`
- Output color via `out vec4 fragColor;` with alpha `1.0`.
- Must produce rich, non-blank, high-contrast color patterns at `u_time = 1.0`.
- Keep under 90 lines. Avoid undefined behavior or non-standard GLSL extensions."""

SEED_FRAG = """#version 300 es
precision highp float;

uniform vec2 u_resolution;
uniform float u_time;
uniform vec2 u_mouse;
out vec4 fragColor;

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / min(u_resolution.x, u_resolution.y);
    float r = length(uv);
    float a = atan(uv.y, uv.x);
    float w1 = sin(r * 18.0 - u_time * 2.2 + cos(a * 6.0));
    float w2 = cos((uv.x * 9.0 + sin(uv.y * 6.0 + u_time)) * 1.4);
    float band = 0.5 + 0.5 * sin(w1 * 2.4 + w2 * 1.8);
    vec3 deep = vec3(0.06, 0.14, 0.28);
    vec3 cobalt = vec3(0.11, 0.36, 0.84);
    vec3 brass = vec3(0.92, 0.65, 0.16);
    vec3 col = mix(deep, cobalt, smoothstep(0.15, 0.72, band));
    col = mix(col, brass, smoothstep(0.76, 0.98, band) * (1.0 - smoothstep(0.35, 0.95, r)));
    fragColor = vec4(col, 1.0);
}
"""


def build_shader_host_html(title: str, frag_source: str, subtitle: str) -> str:
    safe_frag_json = json.dumps(frag_source)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #090d16; color: #f8fafc; font-family: ui-sans-serif, system-ui, sans-serif; overflow: hidden; }}
  canvas {{ display: block; width: 100vw; height: 100vh; }}
  .hud {{ position: fixed; bottom: 14px; left: 16px; background: rgba(9, 13, 22, 0.78); border: 1px solid rgba(148, 163, 184, 0.3); padding: 8px 12px; border-radius: 6px; font-size: 12px; }}
  .hud strong {{ display: block; font-size: 14px; }}
</style>
</head>
<body>
<canvas id="gl"></canvas>
<div class="hud"><strong>{html.escape(title)}</strong>{html.escape(subtitle)}</div>
<script>
const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl2");
if (!gl) {{
  console.error("WebGL2 unavailable");
  throw new Error("WebGL2 unavailable");
}}

const vsSrc = `#version 300 es
in vec2 a_pos;
void main() {{ gl_Position = vec4(a_pos, 0.0, 1.0); }}`;
const fsSrc = {safe_frag_json};

function compile(type, src) {{
  const sh = gl.createShader(type);
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {{
    const log = gl.getShaderInfoLog(sh) || "shader compile failed";
    console.error("GLSL_COMPILE_ERROR: " + log);
    throw new Error(log);
  }}
  return sh;
}}

const prog = gl.createProgram();
gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {{
  const log = gl.getProgramInfoLog(prog) || "program link failed";
  console.error("GLSL_LINK_ERROR: " + log);
  throw new Error(log);
}}

const buf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
const loc = gl.getAttribLocation(prog, "a_pos");
gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

const uRes = gl.getUniformLocation(prog, "u_resolution");
const uTime = gl.getUniformLocation(prog, "u_time");
const uMouse = gl.getUniformLocation(prog, "u_mouse");
let mouse = [0.5, 0.5];

window.addEventListener("mousemove", (e) => {{
  mouse = [e.clientX / Math.max(1, window.innerWidth), 1.0 - e.clientY / Math.max(1, window.innerHeight)];
}});

function render(ms) {{
  const w = canvas.width = window.innerWidth;
  const h = canvas.height = window.innerHeight;
  gl.viewport(0, 0, w, h);
  gl.useProgram(prog);
  if (uRes) gl.uniform2f(uRes, w, h);
  if (uTime) gl.uniform1f(uTime, 1.0 + ms * 0.001);
  if (uMouse) gl.uniform2f(uMouse, mouse[0], mouse[1]);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  requestAnimationFrame(render);
}}
requestAnimationFrame(render);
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


def verify_shader(title: str, frag_source: str, subtitle: str):
    host_html = build_shader_host_html(title, frag_source, subtitle)
    with tempfile.TemporaryDirectory(prefix="babel-shader-") as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "index.html").write_text(host_html, encoding="utf-8")
        check = verify_web_dir(tmp_dir, min_stddev=10.0, interact=False, enable_webgl=True, wait_ms=450)
    return check, host_html


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()
    theme = pick_theme(seed)
    slug = f"{run_at[:10]}-{slugify(theme)}"

    if mode == "fixture":
        slug = "seed-interference-ripples"
        title = "Concentric Interference Ripples"
        check, host_html = verify_shader(title, SEED_FRAG, "GLSL ES 3.00 · seed foundation")
        if not check.ok or not check.screenshot_bytes:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title=title,
                slug=slug,
                artifact_path="",
                summary="Seed shader failed WebGL verification",
                provider="seed",
                model="seed/glsl",
                routed_model="seed/glsl",
                repairs=0,
                latency_seconds=0.0,
                mode=mode,
                run_at=run_at,
                detail=check.reason,
            )
        dest_dir = FLOOR_DIR / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "shader.frag").write_text(SEED_FRAG, encoding="utf-8")
        (dest_dir / "index.html").write_text(host_html, encoding="utf-8")
        save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
        meta = {
            "floor": FLOOR_ID,
            "slug": slug,
            "title": title,
            "theme": "concentric interference ripples",
            "status": "shipped",
            "mode": mode,
            "provider": "seed",
            "model": "seed/glsl",
            "routedModel": "seed/glsl",
            "repairs": 0,
            "visualStddev": check.visual_stddev,
            "runAt": run_at,
            "summary": "Foundation GLSL ES 3.00 interference shader compiled and rendered via WebGL2.",
        }
        write_json(dest_dir / "meta.json", meta)
        return FloorOutcome(
            floor=FLOOR_ID,
            status="shipped",
            title=title,
            slug=slug,
            artifact_path=f"floors/{FLOOR_ID}/{slug}/index.html",
            summary=meta["summary"],
            provider="seed",
            model="seed/glsl",
            routed_model="seed/glsl",
            repairs=0,
            latency_seconds=0.0,
            mode=mode,
            run_at=run_at,
        )

    title = theme.title()
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Today's visual shader theme: {theme}\nWrite a striking GLSL ES 3.00 fragment shader."},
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
            temperature=0.65,
            max_tokens=3072,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title=title,
                slug=slug,
                artifact_path="",
                summary=f"No free model responded for shader '{theme}'",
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
        frag = extract_fenced_block(reply.content, ("glsl", "frag", "c"))
        check, host_html = verify_shader(title, frag, f"GLSL ES 3.00 · {routed_model}")
        transcript[-1]["webglOk"] = check.ok
        transcript[-1]["reason"] = check.reason
        if check.ok and check.screenshot_bytes is not None:
            dest_dir = FLOOR_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "shader.frag").write_text(frag, encoding="utf-8")
            (dest_dir / "index.html").write_text(host_html, encoding="utf-8")
            save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
            meta = {
                "floor": FLOOR_ID,
                "slug": slug,
                "title": title,
                "theme": theme,
                "status": "shipped",
                "mode": mode,
                "provider": provider,
                "model": req_model,
                "routedModel": routed_model,
                "repairs": repair_idx,
                "visualStddev": check.visual_stddev,
                "runAt": run_at,
                "summary": f"{routed_model} compiled a WebGL2 shader for '{theme}' (stddev {check.visual_stddev:.1f}).",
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
        last_err = check.reason
        if repair_idx < max_repairs:
            messages.append({"role": "assistant", "content": f"```glsl\n{frag}```"})
            messages.append(
                {
                    "role": "user",
                    "content": f"WebGL2 shader check failed: {check.reason}\nFix the GLSL ES 3.00 fragment shader and return one fenced ```glsl block.",
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title=title,
        slug=slug,
        artifact_path="",
        summary=f"{routed_model} failed shader compilation/render for '{theme}'.",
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
