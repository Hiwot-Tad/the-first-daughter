# FAILURES.md

Record real blockers. Format: **what broke → what we tried → what fixed it / workaround**.

## Template

### F001 — title
- **When:**
- **Broke:**
- **Tried:**
- **Fixed / workaround:**
- **Evidence:** (runs.jsonl line, screenshot note, quota message)

---

## Log

### F003 — Gemini 2.0 Flash 404
- **When:** first `python -m pipeline.smoke_test` with Gemini key
- **Broke:** `404 NOT_FOUND` — `models/gemini-2.0-flash is no longer available`; API asked for `gemini-3.8-flash`
- **Tried:** default from `.env.example`
- **Fixed / workaround:** set `GEMINI_TEXT_MODEL=gemini-3.8-flash` in `.env` and code defaults
- **Evidence:** smoke_test stderr 404 message

### F002 — ffmpeg not found on PATH
- **When:** first `python -m pipeline.assemble` / music complete
- **Broke:** `ffmpeg not found on PATH` — assemble (and Ken Burns shots) cannot run
- **Tried:** checked `where ffmpeg`; winget/choco available
- **Fixed / workaround:** installed via `winget install --id Gyan.FFmpeg -e`; refreshed PATH in a new terminal
- **Evidence:** terminal error; F002 install succeeded

### F001 — Repo bootstrap (scaffold)
- **When:** project start
- **Broke:** N/A — scaffolding only
- **Tried:** —
- **Fixed / workaround:** Pipeline falls back to placeholders / Ken Burns / silence when APIs or GPU notebooks are unavailable so assembly can still be developed.
- **Evidence:** `pipeline/keyframes.py`, `pipeline/shots.py`, `pipeline/narration.py`, `pipeline/music.py`

_Add quota, OOM, TTS pronunciation, identity drift, and language failures below as they happen._

### F004 - Hosted voice and provider access

- The text smoke test returned 503 and Cloudflare credentials were unavailable.
- Gemini 2.5 Flash Preview TTS and Gemini 3.8 Flash TTS both returned 400 for speechConfig on the configured API path.
- Edge listed the Amharic voices but the speech WebSocket failed DNS resolution on synthesis. Retrying did not produce an audio file.
- The fallback trials are recorded in runs.jsonl.

### F005 - Assembly blockers

- The motion entry point called an undefined have_ffmpeg function. Replaced it with the shared FFmpeg resolver and rendered all ten shots.
- Windows default text encoding crashed the score script after it wrote the WAV. The entry point now launches stages in UTF-8 mode.
- The prior subtitle writer discarded all text after two wrapped lines. It now splits the complete passage across two-line cues.
- The original mux used the short narration duration and could cut the end card. The audio timeline now includes the end-card tail at matching frame rate.

A later Edge retry generated two lines but failed on a third with NoAudioReceived. A local Meta MMS checkpoint synthesized Amharic on CPU and removed per-shot dependence on the speech endpoint.
