# Tower of Babel

Six bounded floors in one repository where **$0 free AI models** build verifiable software in public on GitHub Actions and GitHub Pages.

Public site: https://s04.github.io/tower-of-babel/

## The Six Floors

Each floor lives in its own bounded folder under `floors/`, speaks a different medium, and has a strict automated verifier (never "valid HTML + bump timestamp"):

| Floor | Folder | Medium | Automated Verifier |
| --- | --- | --- | --- |
| **Floor 1: Zig Foundation** | `floors/01-zig/` | Zig 0.16.0 | `zig test` compiler & unit test suite |
| **Floor 2: Daily Toys** | `floors/02-toys/` | Single-file HTML5 Canvas / SVG | Headless Chromium (0 console/page errors, click+Space interaction, visual entropy > 8, PNG thumbnail) |
| **Floor 3: Living World** | `floors/03-world/` | Structured JSON + harness-rendered SVG atlas | Strict JSON schema, spatial spacing, banned-meta filter, Chromium render check |
| **Floor 4: Shader Garden** | `floors/04-shaders/` | GLSL ES 3.00 fragment shaders | WebGL2 compilation in headless Chromium + pixel variance check (rejects blank screens) |
| **Floor 5: Sound Garden** | `floors/05-sound/` | Zero-dependency WebAudio API | `node --check` + `OfflineAudioContext` RMS check (rejects silent patches) + oscilloscope player |
| **Floor 6: Micro-Utilities** | `floors/06-tools/` | Self-contained developer utilities | Per-spec Playwright behavioral tests (fills inputs, clicks controls, asserts computed DOM output) |

## Why This Avoids Repo Bloat & Wasted Actions

- **One daily schedule (`13:37 UTC`):** rotates cleanly across the six floors (`day_of_year % 6`), or run any/all floors on demand via `workflow_dispatch`.
- **Zero failed-tick git bloat:** unreachable/rate-limited free providers never create empty commits, and full transcripts expire as 14-day GitHub Actions artifacts rather than entering git.
- **No-op deploy skip:** Pages only rebuilds and deploys when a floor actually commits new work.
- **Reasoning-starvation guard:** caps reasoning effort on OpenRouter and rejects HTTP 200 responses with empty/null `content`.

## Free Model Pool ($0)

Add **any one or more** free-tier API keys as GitHub repository secrets. The runner automatically discovers all configured providers, rotates fairly across them, and fails over on 429/404/empty replies:

- `GEMINI_API_KEY` (Google AI Studio free tier: `gemini-2.5-flash`, `gemini-2.5-flash-lite`)
- `GROQ_API_KEY` (Groq free tier: `llama-3.3-70b-versatile`, `qwen/qwen3-32b`)
- `CEREBRAS_API_KEY` (Cerebras free tier: `qwen-3-32b`, `llama3.1-8b`)
- `MISTRAL_API_KEY` (Mistral free tier: `mistral-small-latest`)
- `OPENROUTER_API_KEY` (dedicated non-ZDR OpenRouter key for `:free` models)
- Or custom OpenAI-compatible endpoint via `BABEL_API_URL`, `BABEL_API_KEY`, `BABEL_MODEL`

## Local Verification

```bash
chmod +x check.sh
./check.sh
```
