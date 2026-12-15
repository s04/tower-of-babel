"""Build the unified Tower of Babel static site from all six bounded floors."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any

from harness.ledger import load_ledger

FLOOR_SPECS = [
    {
        "id": "06-tools",
        "level": 6,
        "name": "Micro-Utilities",
        "language": "HTML + JS + Playwright tests",
        "verifier": "Behavioral input/output assertions",
        "blurb": "Client-side developer utilities checked by real form fills, clicks, and DOM assertions.",
    },
    {
        "id": "05-sound",
        "level": 5,
        "name": "Sound Garden",
        "language": "WebAudio API",
        "verifier": "OfflineAudioContext non-silent RMS",
        "blurb": "Procedural zero-dependency WebAudio patches verified to produce audible waveforms.",
    },
    {
        "id": "04-shaders",
        "level": 4,
        "name": "Shader Garden",
        "language": "GLSL ES 3.00",
        "verifier": "WebGL2 compile + pixel variance",
        "blurb": "Pure fragment shaders compiled in headless WebGL2 and checked against blank renders.",
    },
    {
        "id": "03-world",
        "level": 3,
        "name": "Living World",
        "language": "Structured JSON + SVG Atlas",
        "verifier": "Strict schema + anti-meta filter",
        "blurb": "One continuous illustrated atlas where models submit JSON moves and the harness renders the map.",
    },
    {
        "id": "02-toys",
        "level": 2,
        "name": "Daily Toys",
        "language": "Single-file HTML5 Canvas",
        "verifier": "Headless Chromium + visual entropy",
        "blurb": "Fresh-canvas interactive micro-toys built from 2-part creative sparks with live screenshots.",
    },
    {
        "id": "01-zig",
        "level": 1,
        "name": "Zig Foundation",
        "language": "Zig 0.16.0",
        "verifier": "zig test compiler & unit suite",
        "blurb": "Hard systems exercises in Zig 0.16 judged by an unforgiving compiler and test harness.",
    },
]


def _collect_floor_items(repo_root: Path, floor_id: str) -> list[dict[str, Any]]:
    floor_dir = repo_root / "floors" / floor_id
    if not floor_dir.exists():
        return []

    if floor_id == "03-world":
        world_path = floor_dir / "world.json"
        if not world_path.exists():
            return []
        world = json.loads(world_path.read_text(encoding="utf-8"))
        places = world.get("places", [])
        thumb = f"floors/{floor_id}/thumb.png" if (floor_dir / "thumb.png").exists() else ""
        return [
            {
                "slug": p["id"],
                "title": p["name"],
                "subtitle": f"{p.get('terrain', '')} · {p.get('inhabitant', '')}",
                "summary": p.get("chronicle", ""),
                "model": p.get("routedModel", "seed/world"),
                "runAt": p.get("runAt", ""),
                "mode": p.get("mode", "fixture"),
                "href": f"floors/{floor_id}/index.html",
                "thumb": thumb if idx == 0 else "",
            }
            for idx, p in enumerate(reversed(places))
        ]

    items: list[dict[str, Any]] = []
    for meta_path in sorted(floor_dir.glob("*/meta.json"), reverse=True):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        item_dir = meta_path.parent
        rel_dir = f"floors/{floor_id}/{item_dir.name}"
        if floor_id == "01-zig":
            code = ""
            sol_path = item_dir / "solution.zig"
            if sol_path.exists():
                code = sol_path.read_text(encoding="utf-8")
            items.append(
                {
                    "slug": meta.get("slug", item_dir.name),
                    "title": meta.get("title", item_dir.name),
                    "subtitle": f"Difficulty {meta.get('difficulty', '-')}/5 · {meta.get('testDurationSeconds', 0)}s test",
                    "summary": meta.get("summary", ""),
                    "model": meta.get("routedModel") or meta.get("model") or "-",
                    "runAt": meta.get("runAt", ""),
                    "mode": meta.get("mode", "fixture"),
                    "href": f"{rel_dir}/solution.zig",
                    "code": code,
                    "thumb": "",
                }
            )
        else:
            thumb = f"{rel_dir}/thumb.png" if (item_dir / "thumb.png").exists() else ""
            items.append(
                {
                    "slug": meta.get("slug", item_dir.name),
                    "title": meta.get("title", item_dir.name),
                    "subtitle": meta.get("spark") or meta.get("theme") or meta.get("specSlug") or "",
                    "summary": meta.get("summary", ""),
                    "model": meta.get("routedModel") or meta.get("model") or "-",
                    "runAt": meta.get("runAt", ""),
                    "mode": meta.get("mode", "fixture"),
                    "href": f"{rel_dir}/index.html",
                    "thumb": thumb,
                }
            )
    items.sort(key=lambda x: (x.get("mode") == "live", x.get("runAt", "")), reverse=True)
    return items


def _render_leaderboard_html(ledger: dict[str, Any]) -> str:
    models: dict[str, Any] = ledger.get("models") or {}
    if not models:
        return (
            '<div class="empty-note">'
            "<strong>Waiting for the first live free-model key.</strong> "
            "Every floor below already carries a compiler- or Chromium-verified seed brick. "
            "Add any $0 free key (<code>GEMINI_API_KEY</code>, <code>GROQ_API_KEY</code>, "
            "<code>CEREBRAS_API_KEY</code>, <code>MISTRAL_API_KEY</code>, or a non-ZDR <code>OPENROUTER_API_KEY</code>) "
            "to populate the live leaderboard across all six floors."
            "</div>"
        )
    ordered = sorted(models.items(), key=lambda kv: (-kv[1]["passRate"], -kv[1]["shipped"], kv[0]))
    rows_html: list[str] = []
    for model_name, stats in ordered:
        rows_html.append(
            "<tr>"
            f"<td><code>{html.escape(model_name)}</code></td>"
            f"<td>{html.escape(str(stats.get('provider', '')))}</td>"
            f"<td class=\"num\">{stats['shipped']}/{stats['attempts']}</td>"
            f"<td class=\"num\"><strong>{stats['passRate']:.1f}%</strong></td>"
            f"<td class=\"num\">{stats['avgRepairs']:.2f}</td>"
            f"<td class=\"num\">{stats['avgLatencySeconds']:.1f}s</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table><thead><tr>'
        '<th>Free model</th><th>Provider</th><th class="num">Shipped</th>'
        '<th class="num">Pass rate</th><th class="num">Avg repairs</th><th class="num">Avg latency</th>'
        "</tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table></div>"
    )


def _render_floor_panel(spec: dict[str, Any], items: list[dict[str, Any]]) -> str:
    cards: list[str] = []
    for item in items:
        badge_cls = "badge live" if item.get("mode") == "live" else "badge seed"
        badge_txt = "live free model" if item.get("mode") == "live" else "verified seed"
        media_html = ""
        if item.get("thumb"):
            media_html = (
                f'<a class="thumb-link" href="{html.escape(item["href"])}" target="_blank" rel="noopener">'
                f'<img src="{html.escape(item["thumb"])}" alt="{html.escape(item["title"])}" />'
                "</a>"
            )
        elif item.get("code"):
            preview = "\n".join(item["code"].splitlines()[:14])
            media_html = f'<pre class="code-preview"><code>{html.escape(preview)}</code></pre>'

        open_label = "View Zig source" if spec["id"] == "01-zig" else "Open live artifact"
        cards.append(
            '<article class="brick">'
            f"{media_html}"
            '<div class="brick-body">'
            f'<div class="brick-head"><h3>{html.escape(item["title"])}</h3><span class="{badge_cls}">{badge_txt}</span></div>'
            + (f'<p class="brick-sub">{html.escape(item["subtitle"])}</p>' if item.get("subtitle") else "")
            + f'<p class="brick-summary">{html.escape(item["summary"])}</p>'
            + '<div class="brick-foot">'
            + f'<code>{html.escape(item["model"])}</code>'
            + f'<a class="open-btn" href="{html.escape(item["href"])}" target="_blank" rel="noopener">{open_label}</a>'
            + "</div></div></article>"
        )

    body = "".join(cards) if cards else '<p class="empty-note">No verified bricks on this floor yet.</p>'
    return (
        f'<section class="floor-section" id="floor-{spec["id"]}" data-floor="{spec["id"]}">'
        '<header class="floor-header">'
        f'<div><h2>Floor {spec["level"]}: {html.escape(spec["name"])}</h2>'
        f'<p class="floor-blurb">{html.escape(spec["blurb"])}</p></div>'
        '<dl class="floor-spec">'
        f'<div><dt>Medium</dt><dd>{html.escape(spec["language"])}</dd></div>'
        f'<div><dt>Verifier</dt><dd>{html.escape(spec["verifier"])}</dd></div>'
        "</dl></header>"
        f'<div class="brick-grid">{body}</div>'
        "</section>"
    )


def build_site(repo_root: Path, output_dir: Path) -> None:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Copy floor artifacts and gold ledger cleanly into _site/.
    floors_src = repo_root / "floors"
    if floors_src.exists():
        shutil.copytree(floors_src, output_dir / "floors")
    data_src = repo_root / "data"
    if data_src.exists():
        shutil.copytree(data_src, output_dir / "data")

    ledger = load_ledger(repo_root / "data" / "leaderboard.json")
    floor_items = {spec["id"]: _collect_floor_items(repo_root, spec["id"]) for spec in FLOOR_SPECS}
    total_bricks = sum(len(items) for items in floor_items.values())
    live_bricks = sum(1 for items in floor_items.values() for it in items if it.get("mode") == "live")

    elevation_rows: list[str] = []
    for spec in FLOOR_SPECS:
        count = len(floor_items[spec["id"]])
        width_pct = 70 + (6 - spec["level"]) * 6  # tapers upward like an architectural tower elevation
        elevation_rows.append(
            f'<a class="tier" href="#floor-{spec["id"]}" style="--tier-w:{width_pct}%">'
            f'<span class="tier-num">F{spec["level"]}</span>'
            f'<span class="tier-name">{html.escape(spec["name"])}</span>'
            f'<span class="tier-lang">{html.escape(spec["language"])}</span>'
            f'<span class="tier-count">{count}</span>'
            "</a>"
        )

    floor_panels_html = "\n".join(_render_floor_panel(spec, floor_items[spec["id"]]) for spec in FLOOR_SPECS)
    leaderboard_html = _render_leaderboard_html(ledger)

    index_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tower of Babel · Free-Model Software Elevation</title>
<meta name="description" content="Six bounded floors where free AI models build verifiable Zig, interactive toys, living lore, WebGL shaders, WebAudio patches, and micro-utilities in public.">
<link rel="stylesheet" href="styles.css">
</head>
<body>
<header class="masthead">
  <div class="masthead-inner">
    <div class="intro">
      <h1>Tower of Babel</h1>
      <p class="lead">
        Six bounded floors where $0 free AI models build real artifacts in public.
        Every brick is judged by a compiler, WebGL2, OfflineAudioContext, or headless Chromium before it lands.
      </p>
      <div class="metrics">
        <div><strong>{total_bricks}</strong><span>verified bricks</span></div>
        <div><strong>{live_bricks}</strong><span>from live free models</span></div>
        <div><strong>6</strong><span>bounded floors</span></div>
      </div>
    </div>
    <nav class="elevation" aria-label="Tower floor elevation">
      {''.join(elevation_rows)}
    </nav>
  </div>
</header>

<main class="canvas">
  <section class="leaderboard-band" id="leaderboard">
    <div class="band-head">
      <h2>Free-Model Leaderboard</h2>
      <p>Aggregated pass rate, repair depth, and latency across all six floors (<a href="data/leaderboard.json">JSON ledger</a>).</p>
    </div>
    {leaderboard_html}
  </section>

  {floor_panels_html}
</main>

<footer class="site-footer">
  <p>
    Built unattended by <a href="https://github.com/s04/tower-of-babel">s04/tower-of-babel</a>.
    Failed runs never bloat git; raw transcripts expire as Actions artifacts.
  </p>
</footer>
</body>
</html>
"""

    styles_css = """* { box-sizing: border-box; }
:root {
  --paper: #edf2f7;
  --plate: #ffffff;
  --ink: #142238;
  --muted: #475569;
  --rule: #cbd5e1;
  --cobalt: #1d4ed8;
  --cobalt-soft: #dbeafe;
  --brass: #b45309;
  --brass-soft: #fef3c7;
}
html { scroll-behavior: smooth; }
body {
  margin: 0;
  color: var(--ink);
  background-color: var(--paper);
  background-image:
    linear-gradient(to right, rgba(20, 34, 56, 0.045) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(20, 34, 56, 0.045) 1px, transparent 1px);
  background-size: 28px 28px;
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.5;
}
a { color: var(--cobalt); }
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.84em;
  background: #f1f5f9;
  padding: 2px 5px;
  border-radius: 3px;
}

.masthead {
  background: var(--ink);
  color: #f8fafc;
  border-bottom: 3px solid var(--cobalt);
  padding: 36px 20px 40px;
}
.masthead-inner {
  max-width: 1180px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1.05fr 1.15fr;
  gap: 32px;
  align-items: center;
}
.intro h1 {
  margin: 0 0 12px;
  font-size: clamp(2rem, 4vw, 3rem);
  letter-spacing: -0.025em;
  line-height: 1.08;
}
.lead {
  margin: 0 0 22px;
  color: #cbd5e1;
  font-size: 1.02rem;
  max-width: 54ch;
}
.metrics {
  display: flex;
  gap: 24px;
  flex-wrap: wrap;
}
.metrics div {
  border-left: 2px solid #38bdf8;
  padding-left: 12px;
}
.metrics strong {
  display: block;
  font-size: 1.55rem;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.metrics span {
  font-size: 0.85rem;
  color: #94a3b8;
}

/* Signature architectural tower elevation */
.elevation {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
}
.tier {
  width: var(--tier-w, 100%);
  display: grid;
  grid-template-columns: 36px 1fr auto 34px;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.34);
  border-radius: 4px;
  color: #f8fafc;
  text-decoration: none;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}
.tier:hover, .tier:focus-visible {
  background: rgba(29, 78, 216, 0.36);
  border-color: #60a5fa;
  outline: none;
}
.tier-num {
  font-family: ui-monospace, monospace;
  font-weight: 700;
  color: #fbbf24;
  font-size: 0.85rem;
}
.tier-name { font-weight: 600; font-size: 0.95rem; }
.tier-lang { font-size: 0.78rem; color: #94a3b8; }
.tier-count {
  text-align: right;
  font-family: ui-monospace, monospace;
  font-weight: 700;
  background: rgba(15, 23, 42, 0.65);
  padding: 2px 7px;
  border-radius: 3px;
  font-size: 0.8rem;
}

.canvas {
  max-width: 1180px;
  margin: 0 auto;
  padding: 32px 20px 56px;
  display: grid;
  gap: 32px;
}

.leaderboard-band, .floor-section {
  background: var(--plate);
  border: 1px solid var(--rule);
  border-radius: 6px;
  padding: 22px 24px;
}
.band-head h2, .floor-header h2 {
  margin: 0 0 4px;
  font-size: 1.35rem;
  letter-spacing: -0.015em;
}
.band-head p, .floor-blurb {
  margin: 0;
  color: var(--muted);
  font-size: 0.94rem;
  max-width: 68ch;
}
.band-head { margin-bottom: 16px; }

.floor-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding-bottom: 16px;
  margin-bottom: 18px;
  border-bottom: 1px solid var(--rule);
  flex-wrap: wrap;
}
.floor-spec {
  margin: 0;
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
}
.floor-spec dt { font-size: 0.75rem; color: var(--muted); }
.floor-spec dd { margin: 0; font-size: 0.86rem; font-weight: 600; }

.brick-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 18px;
}
.brick {
  border: 1px solid var(--rule);
  border-radius: 5px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: #f8fafc;
}
.thumb-link {
  display: block;
  background: #0f172a;
  aspect-ratio: 16 / 10;
  overflow: hidden;
  border-bottom: 1px solid var(--rule);
}
.thumb-link img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.code-preview {
  margin: 0;
  padding: 12px 14px;
  background: #0f172a;
  color: #e2e8f0;
  font-size: 0.76rem;
  line-height: 1.45;
  overflow-x: auto;
  border-bottom: 1px solid var(--rule);
  max-height: 200px;
}
.code-preview code { background: transparent; color: inherit; padding: 0; }
.brick-body {
  padding: 14px 16px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}
.brick-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.brick-head h3 { margin: 0; font-size: 1.02rem; }
.badge {
  font-size: 0.72rem;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 3px;
  white-space: nowrap;
}
.badge.live { background: var(--cobalt-soft); color: var(--cobalt); }
.badge.seed { background: var(--brass-soft); color: var(--brass); }
.brick-sub { margin: 0; font-size: 0.82rem; color: var(--muted); font-weight: 500; }
.brick-summary { margin: 0; font-size: 0.88rem; color: #334155; flex: 1; }
.brick-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding-top: 8px;
  border-top: 1px solid #e2e8f0;
  flex-wrap: wrap;
}
.open-btn {
  display: inline-block;
  font-size: 0.84rem;
  font-weight: 600;
  text-decoration: none;
  padding: 5px 11px;
  border-radius: 4px;
  background: var(--ink);
  color: #ffffff;
}
.open-btn:hover { background: var(--cobalt); }

.empty-note {
  margin: 0;
  padding: 14px 16px;
  background: #f8fafc;
  border-left: 3px solid var(--brass);
  border-radius: 4px;
  font-size: 0.92rem;
  color: #334155;
}
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--rule); }
th { font-weight: 600; color: var(--muted); font-size: 0.82rem; }
.num { text-align: right; font-variant-numeric: tabular-nums; }

.site-footer {
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 20px 36px;
  color: var(--muted);
  font-size: 0.88rem;
}

@media (max-width: 860px) {
  .masthead-inner { grid-template-columns: 1fr; }
  .tier { width: 100% !important; grid-template-columns: 34px 1fr 34px; }
  .tier-lang { display: none; }
}
@media (max-width: 520px) {
  .leaderboard-band, .floor-section { padding: 16px; }
  .brick-grid { grid-template-columns: 1fr; }
}
"""

    (output_dir / "index.html").write_text(index_html, encoding="utf-8")
    (output_dir / "styles.css").write_text(styles_css, encoding="utf-8")
    (output_dir / ".nojekyll").write_text("", encoding="utf-8")
