#!/usr/bin/env bash
set -euo pipefail

uv run python -m unittest discover -s tests -v
uv run python -m harness.run --floor all --mode fixture --site-dir _site

uv run python - <<'PY'
from pathlib import Path
from harness.browser import verify_web_dir

site = Path("_site")
assert (site / "index.html").is_file(), "_site/index.html missing"
assert (site / "styles.css").is_file(), "_site/styles.css missing"
check = verify_web_dir(site, viewport=(1280, 900), min_stddev=8.0, interact=False)
assert check.ok, f"built site failed headless Chromium verification: {check.reason}"
print("Site verification accepted:", check.reason)
PY
