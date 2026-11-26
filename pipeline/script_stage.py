"""Optional script stage: expand / translate narration helpers via Gemini.

Default: no-op if storyboard already has narration. Use --draft to ask Gemini
for a tighter radio-cut pass (logged to runs.jsonl).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

from .common import log_run, require_env, validate_storyboard


def draft_tighten(storyboard: dict) -> str:
    require_env("GEMINI_API_KEY")
    from google import genai

    model = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    narration = [f"{s['id']}: {s['narration']}" for s in storyboard["shots"]]
    prompt = (
        "Tighten this short-film narration for a calm 60-90s voice-over. "
        "Keep meaning, cut filler, keep shot ids. Return JSON array of "
        "{id, narration} only.\n\n" + "\n".join(narration)
    )
    t0 = time.perf_counter()
    try:
        response = client.models.generate_content(model=model, contents=prompt)
        latency = (time.perf_counter() - t0) * 1000
        text = response.text or ""
        log_run(
            stage="script",
            model=model,
            parameters={"task": "tighten_narration"},
            latency_ms=latency,
            cost_usd=0.0,
            status="ok",
            output_ref="inline",
        )
        return text
    except Exception as exc:  # noqa: BLE001
        latency = (time.perf_counter() - t0) * 1000
        log_run(
            stage="script",
            model=model,
            parameters={"task": "tighten_narration"},
            latency_ms=latency,
            status="error",
            error=str(exc),
        )
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Script / narration helper stage")
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Call Gemini to propose tightened narration (does not write storyboard)",
    )
    args = parser.parse_args()
    sb = validate_storyboard()
    if not args.draft:
        print("Script stage: storyboard already carries narration. Pass --draft to propose edits.")
        print(json.dumps({"shots": len(sb["shots"]), "language": sb["language"]}, indent=2))
        return 0
    print(draft_tighten(sb))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
