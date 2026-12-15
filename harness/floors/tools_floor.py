"""Floor 06 (Tools): Spec-driven micro-utilities verified by Playwright behavioral tests."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from harness.browser import save_thumbnail, verify_web_dir
from harness.llm import ModelCandidate, call_free_pool
from harness.utils import FloorOutcome, REPO_ROOT, extract_fenced_block, utc_now_iso, write_json

FLOOR_ID = "06-tools"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID


@dataclass(frozen=True)
class ToolSpec:
    slug: str
    title: str
    description: str
    contract: str
    verifier: Callable[[object], list[str]]
    seed_html: str | None = None


def _verify_contrast(page: object) -> list[str]:
    errs: list[str] = []
    page.fill("#fg", "#142238")  # type: ignore[attr-defined]
    page.fill("#bg", "#ffffff")  # type: ignore[attr-defined]
    page.dispatch_event("#fg", "input")  # type: ignore[attr-defined]
    page.dispatch_event("#bg", "input")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    ratio_text = str(page.text_content("#ratio") or "").strip()  # type: ignore[attr-defined]
    grade_text = str(page.text_content("#grade") or "").strip()  # type: ignore[attr-defined]
    if "15." not in ratio_text and "16." not in ratio_text:
        errs.append(f"expected #142238 on #ffffff contrast ~15.8:1, got '{ratio_text}'")
    if "AAA" not in grade_text.upper():
        errs.append(f"expected AAA grade for high contrast, got '{grade_text}'")
    page.fill("#fg", "#999999")  # type: ignore[attr-defined]
    page.dispatch_event("#fg", "input")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    low_grade = str(page.text_content("#grade") or "").strip().upper()  # type: ignore[attr-defined]
    if "FAIL" not in low_grade:
        errs.append(f"expected FAIL grade for #999999 on #ffffff, got '{low_grade}'")
    page.fill("#fg", "#142238")  # type: ignore[attr-defined]
    page.dispatch_event("#fg", "input")  # type: ignore[attr-defined]
    page.wait_for_timeout(120)  # type: ignore[attr-defined]
    return errs


def _verify_cron(page: object) -> list[str]:
    errs: list[str] = []
    page.fill("#cron-input", "30 9 * * 1-5")  # type: ignore[attr-defined]
    page.dispatch_event("#cron-input", "input")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    out = str(page.text_content("#cron-output") or "").lower()  # type: ignore[attr-defined]
    if "9" not in out or "30" not in out:
        errs.append(f"expected '30 9 * * 1-5' explanation to mention 9 and 30, got '{out}'")
    return errs


def _verify_json_fmt(page: object) -> list[str]:
    errs: list[str] = []
    page.fill("#json-in", '{"b":1,"a":[2,3]}')  # type: ignore[attr-defined]
    page.click("#format-btn")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    out = str(page.input_value("#json-out") or page.text_content("#json-out") or "")  # type: ignore[attr-defined]
    if "\n" not in out or '"a"' not in out:
        errs.append(f"expected pretty-printed JSON output, got '{out[:120]}'")
    return errs


def _verify_base64(page: object) -> list[str]:
    errs: list[str] = []
    page.fill("#plain", "Tower of Babel")  # type: ignore[attr-defined]
    page.click("#encode-btn")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    enc = str(page.input_value("#encoded") or page.text_content("#encoded") or "").strip()  # type: ignore[attr-defined]
    if enc != "VG93ZXIgb2YgQmFiZWw=":
        errs.append(f"expected VG93ZXIgb2YgQmFiZWw=, got '{enc}'")
    return errs


def _verify_case_converter(page: object) -> list[str]:
    errs: list[str] = []
    page.fill("#source-text", "hello world tower")  # type: ignore[attr-defined]
    page.dispatch_event("#source-text", "input")  # type: ignore[attr-defined]
    page.wait_for_timeout(150)  # type: ignore[attr-defined]
    snake = str(page.text_content("#out-snake") or "").strip()  # type: ignore[attr-defined]
    camel = str(page.text_content("#out-camel") or "").strip()  # type: ignore[attr-defined]
    if snake != "hello_world_tower":
        errs.append(f"expected snake_case 'hello_world_tower', got '{snake}'")
    if camel != "helloWorldTower":
        errs.append(f"expected camelCase 'helloWorldTower', got '{camel}'")
    return errs


SEED_CONTRAST_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>WCAG Color Contrast Checker</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: ui-sans-serif, system-ui, sans-serif; background: #edf2f7; color: #142238; padding: 24px; }
  .panel { max-width: 680px; margin: 0 auto; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 22px; }
  h1 { margin: 0 0 6px; font-size: 22px; }
  .sub { margin: 0 0 18px; color: #475569; font-size: 14px; }
  .inputs { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 18px; }
  label { display: grid; gap: 6px; font-size: 13px; font-weight: 600; }
  input { font-family: ui-monospace, monospace; padding: 9px 10px; border: 1px solid #94a3b8; border-radius: 4px; font-size: 14px; }
  .preview { padding: 24px; border-radius: 6px; border: 1px solid #cbd5e1; margin-bottom: 16px; }
  .preview h2 { margin: 0 0 6px; font-size: 20px; }
  .stats { display: flex; gap: 18px; align-items: baseline; }
  #ratio { font-size: 28px; font-weight: 700; font-family: ui-monospace, monospace; }
  #grade { font-weight: 700; padding: 4px 10px; border-radius: 4px; background: #e2e8f0; }
</style>
</head>
<body>
<main class="panel">
  <h1>WCAG Color Contrast Checker</h1>
  <p class="sub">Compute exact WCAG 2.1 luminance contrast ratios for any two hex colors.</p>
  <div class="inputs">
    <label>Foreground hex<input id="fg" value="#142238" /></label>
    <label>Background hex<input id="bg" value="#ffffff" /></label>
  </div>
  <div id="preview" class="preview">
    <h2>Sample heading text</h2>
    <p>Readable typography depends on sufficient foreground and background luminance separation.</p>
  </div>
  <div class="stats">
    <span id="ratio">15.86:1</span>
    <span id="grade">AAA</span>
  </div>
</main>
<script>
function parseHex(str) {
  const m = String(str || "").trim().match(/^#?([0-9a-f]{6})$/i);
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function luminance([r, g, b]) {
  const lin = [r, g, b].map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}
function update() {
  const fg = parseHex(document.getElementById("fg").value);
  const bg = parseHex(document.getElementById("bg").value);
  const ratioEl = document.getElementById("ratio");
  const gradeEl = document.getElementById("grade");
  const preview = document.getElementById("preview");
  if (!fg || !bg) {
    ratioEl.textContent = "Invalid hex";
    gradeEl.textContent = "FAIL";
    return;
  }
  const l1 = luminance(fg), l2 = luminance(bg);
  const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  ratioEl.textContent = ratio.toFixed(2) + ":1";
  let grade = "FAIL";
  if (ratio >= 7) grade = "AAA";
  else if (ratio >= 4.5) grade = "AA";
  else if (ratio >= 3) grade = "AA Large";
  gradeEl.textContent = grade;
  preview.style.color = "#" + fg.map((x) => x.toString(16).padStart(2, "0")).join("");
  preview.style.background = "#" + bg.map((x) => x.toString(16).padStart(2, "0")).join("");
}
document.getElementById("fg").addEventListener("input", update);
document.getElementById("bg").addEventListener("input", update);
update();
</script>
</body>
</html>
"""

TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        slug="color-contrast",
        title="WCAG Color Contrast Checker",
        description="Compute WCAG 2.1 contrast ratio and AA/AAA grade for foreground and background hex colors.",
        contract="Required element IDs: `<input id='fg'>`, `<input id='bg'>`, `<span id='ratio'>` (e.g. '15.86:1'), `<span id='grade'>` ('AAA', 'AA', 'AA Large', or 'FAIL'). Update live on `input` event.",
        verifier=_verify_contrast,
        seed_html=SEED_CONTRAST_HTML,
    ),
    ToolSpec(
        slug="cron-explainer",
        title="Cron Expression Explainer",
        description="Translate 5-field cron schedules into plain English and show upcoming run times.",
        contract="Required element IDs: `<input id='cron-input'>` (pre-filled with a valid 5-field cron) and `<div id='cron-output'>` displaying the plain-English schedule description. Update live on `input` event.",
        verifier=_verify_cron,
    ),
    ToolSpec(
        slug="json-formatter",
        title="JSON Formatter & Validator",
        description="Format, minify, and validate JSON locally in the browser with clear syntax error messages.",
        contract="Required element IDs: `<textarea id='json-in'>`, `<button id='format-btn'>`, and `<textarea id='json-out'>` (or `<pre id='json-out'>`). Clicking `#format-btn` pretty-prints `#json-in` with 2-space indentation into `#json-out`.",
        verifier=_verify_json_fmt,
    ),
    ToolSpec(
        slug="base64-url",
        title="Base64 Encoder & Decoder",
        description="Encode and decode UTF-8 text to standard and URL-safe Base64 locally.",
        contract="Required element IDs: `<textarea id='plain'>`, `<button id='encode-btn'>`, `<button id='decode-btn'>`, and `<textarea id='encoded'>`. Clicking `#encode-btn` Base64-encodes `#plain` into `#encoded`.",
        verifier=_verify_base64,
    ),
    ToolSpec(
        slug="case-converter",
        title="Identifier Case Converter",
        description="Convert phrases between snake_case, camelCase, PascalCase, kebab-case, and CONSTANT_CASE.",
        contract="Required element IDs: `<input id='source-text'>`, `<code id='out-snake'>`, `<code id='out-camel'>`, `<code id='out-kebab'>`. Update live on `input` event.",
        verifier=_verify_case_converter,
    ),
]

SYSTEM_PROMPT = """You are building Floor 06 (Micro-Utilities) of the Tower of Babel.
Build ONE clean, genuinely useful, zero-dependency single-file HTML/CSS/JS developer utility (`index.html`).

Rules:
- Return exactly ONE fenced ```html code block. No prose.
- Follow the exact required element IDs and interaction contract so automated Playwright behavioral tests pass.
- Zero external CDNs or libraries.
- Clean, legible UI with initial sample values so the page is immediately useful on load.
- Zero console errors or uncaught exceptions."""


def _shipped_slugs() -> set[str]:
    seen: set[str] = set()
    if not FLOOR_DIR.exists():
        return seen
    for meta_path in FLOOR_DIR.glob("*/meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("status") == "shipped" and meta.get("specSlug"):
                seen.add(str(meta["specSlug"]))
        except Exception:
            continue
    return seen


def pick_spec(seed: int) -> ToolSpec:
    shipped = _shipped_slugs()
    unshipped = [s for s in TOOL_SPECS if s.slug not in shipped]
    pool = unshipped if unshipped else TOOL_SPECS
    return pool[seed % len(pool)]


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()

    if mode == "fixture":
        spec = TOOL_SPECS[0]
        assert spec.seed_html is not None
        slug = f"seed-{spec.slug}"
        with tempfile.TemporaryDirectory(prefix="babel-tool-") as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "index.html").write_text(spec.seed_html, encoding="utf-8")
            check = verify_web_dir(tmp_dir, min_stddev=6.0, interact=False, custom_check=spec.verifier)
        if not check.ok or not check.screenshot_bytes:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title=spec.title,
                slug=slug,
                artifact_path="",
                summary=f"Seed utility {spec.title} failed behavioral Playwright tests",
                provider="seed",
                model="seed/tool",
                routed_model="seed/tool",
                repairs=0,
                latency_seconds=0.0,
                mode=mode,
                run_at=run_at,
                detail=check.reason,
            )
        dest_dir = FLOOR_DIR / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "index.html").write_text(spec.seed_html, encoding="utf-8")
        save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
        meta = {
            "floor": FLOOR_ID,
            "slug": slug,
            "specSlug": spec.slug,
            "title": spec.title,
            "status": "shipped",
            "mode": mode,
            "provider": "seed",
            "model": "seed/tool",
            "routedModel": "seed/tool",
            "repairs": 0,
            "runAt": run_at,
            "summary": f"Foundation utility '{spec.title}' verified by Playwright behavioral assertions.",
        }
        write_json(dest_dir / "meta.json", meta)
        return FloorOutcome(
            floor=FLOOR_ID,
            status="shipped",
            title=spec.title,
            slug=slug,
            artifact_path=f"floors/{FLOOR_ID}/{slug}/index.html",
            summary=meta["summary"],
            provider="seed",
            model="seed/tool",
            routed_model="seed/tool",
            repairs=0,
            latency_seconds=0.0,
            mode=mode,
            run_at=run_at,
        )

    spec = pick_spec(seed)
    slug = f"{run_at[:10]}-{spec.slug}"
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Utility: {spec.title}\nDescription: {spec.description}\n\nTest contract:\n{spec.contract}",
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
            temperature=0.3,
            max_tokens=6144,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title=spec.title,
                slug=slug,
                artifact_path="",
                summary=f"No free model responded for utility '{spec.title}'",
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
        html_code = extract_fenced_block(reply.content, ("html",))
        with tempfile.TemporaryDirectory(prefix="babel-tool-") as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "index.html").write_text(html_code, encoding="utf-8")
            check = verify_web_dir(tmp_dir, min_stddev=6.0, interact=False, custom_check=spec.verifier)
        transcript[-1]["toolOk"] = check.ok
        transcript[-1]["reason"] = check.reason
        if check.ok and check.screenshot_bytes is not None:
            dest_dir = FLOOR_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "index.html").write_text(html_code, encoding="utf-8")
            save_thumbnail(check.screenshot_bytes, dest_dir / "thumb.png")
            meta = {
                "floor": FLOOR_ID,
                "slug": slug,
                "specSlug": spec.slug,
                "title": spec.title,
                "status": "shipped",
                "mode": mode,
                "provider": provider,
                "model": req_model,
                "routedModel": routed_model,
                "repairs": repair_idx,
                "runAt": run_at,
                "summary": f"{routed_model} shipped '{spec.title}' passing all Playwright tests.",
            }
            write_json(dest_dir / "meta.json", meta)
            return FloorOutcome(
                floor=FLOOR_ID,
                status="shipped",
                title=spec.title,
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
            messages.append({"role": "assistant", "content": f"```html\n{html_code[:6000]}```"})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Playwright behavioral verification failed: {check.reason}\n"
                        f"Contract reminder: {spec.contract}\n"
                        "Fix the utility and return one complete fenced ```html block."
                    ),
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title=spec.title,
        slug=slug,
        artifact_path="",
        summary=f"{routed_model} failed utility tests for '{spec.title}'.",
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
