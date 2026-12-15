"""Headless Chromium verification via Playwright: zero errors, visual entropy, and thumbnails."""

from __future__ import annotations

import functools
import http.server
import io
import socketserver
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageStat


@dataclass
class BrowserCheckResult:
    ok: bool
    reason: str
    console_errors: list[str]
    page_errors: list[str]
    failed_requests: list[str]
    visual_stddev: float
    screenshot_bytes: bytes | None = None


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _serve_directory(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def image_visual_stddev(png_bytes: bytes) -> float:
    """Measure average RGB standard deviation so blank/flat renders are rejected."""
    with Image.open(io.BytesIO(png_bytes)) as img:
        rgb = img.convert("RGB")
        stat = ImageStat.Stat(rgb)
        return round(sum(stat.stddev) / 3.0, 2)


def save_thumbnail(png_bytes: bytes, dest: Path, max_width: int = 640) -> None:
    """Save an optimized PNG thumbnail under ~40 KB for git-friendly gallery cards."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(png_bytes)) as img:
        rgb = img.convert("RGB")
        if rgb.width > max_width:
            ratio = max_width / float(rgb.width)
            rgb = rgb.resize((max_width, max(1, int(rgb.height * ratio))), Image.Resampling.LANCZOS)
        # Quantize to 128-color adaptive palette to keep thumbnails crisp and tiny in git.
        pal = rgb.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        pal.save(dest, format="PNG", optimize=True)


def verify_web_dir(
    directory: Path,
    *,
    entry: str = "index.html",
    viewport: tuple[int, int] = (800, 520),
    wait_ms: int = 600,
    min_stddev: float = 6.0,
    interact: bool = True,
    custom_check: Callable[[object], list[str]] | None = None,
    enable_webgl: bool = False,
) -> BrowserCheckResult:
    """Serve a directory locally, open in headless Chromium, and verify runtime + visual quality."""
    from playwright.sync_api import sync_playwright

    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    custom_errors: list[str] = []
    screenshot: bytes | None = None
    stddev = 0.0

    server, port = _serve_directory(directory)
    url = f"http://127.0.0.1:{port}/{entry}"
    launch_args = ["--no-sandbox"]
    if enable_webgl:
        launch_args.extend(["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])

    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(headless=True, args=launch_args)
            except Exception:
                browser = pw.chromium.launch(headless=True, channel="chrome", args=launch_args)
            context = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
            page = context.new_page()

            def _on_console(msg: object) -> None:
                if getattr(msg, "type", "") == "error":
                    console_errors.append(str(getattr(msg, "text", "")))

            def _on_pageerror(err: object) -> None:
                page_errors.append(str(err))

            def _on_response(resp: object) -> None:
                resp_url = str(getattr(resp, "url", ""))
                status = int(getattr(resp, "status", 200))
                if resp_url.startswith(f"http://127.0.0.1:{port}/") and status >= 400 and not resp_url.endswith("/favicon.ico"):
                    failed_requests.append(f"{status} {resp_url}")

            page.on("console", _on_console)
            page.on("pageerror", _on_pageerror)
            page.on("response", _on_response)

            page.goto(url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(wait_ms)

            if interact:
                try:
                    page.mouse.click(viewport[0] // 2, viewport[1] // 2)
                    page.keyboard.press("Space")
                    page.wait_for_timeout(200)
                except Exception:
                    pass

            if custom_check is not None:
                custom_errors = custom_check(page)

            screenshot = page.screenshot(type="png")
            stddev = image_visual_stddev(screenshot)
            browser.close()
    except Exception as exc:
        return BrowserCheckResult(
            ok=False,
            reason=f"browser launch/load failed: {exc}",
            console_errors=console_errors,
            page_errors=page_errors,
            failed_requests=failed_requests,
            visual_stddev=0.0,
            screenshot_bytes=None,
        )
    finally:
        server.shutdown()
        server.server_close()

    reasons: list[str] = []
    if page_errors:
        reasons.append("pageerror: " + "; ".join(page_errors[:3]))
    if console_errors:
        reasons.append("console.error: " + "; ".join(console_errors[:3]))
    if failed_requests:
        reasons.append("failed local requests: " + "; ".join(failed_requests[:3]))
    if custom_errors:
        reasons.append("behavioral checks failed: " + "; ".join(custom_errors[:5]))
    if stddev < min_stddev:
        reasons.append(f"render looks blank or uniform (visual stddev {stddev:.2f} < {min_stddev:.2f})")

    if reasons:
        return BrowserCheckResult(
            ok=False,
            reason=" | ".join(reasons),
            console_errors=console_errors,
            page_errors=page_errors,
            failed_requests=failed_requests,
            visual_stddev=stddev,
            screenshot_bytes=screenshot,
        )

    return BrowserCheckResult(
        ok=True,
        reason=f"verified in headless Chromium (stddev={stddev:.1f}, 0 errors)",
        console_errors=[],
        page_errors=[],
        failed_requests=[],
        visual_stddev=stddev,
        screenshot_bytes=screenshot,
    )
