"""Call each configured provider once and log latency to runs.jsonl."""

from __future__ import annotations

import os
import sys
import time

from .common import log_run, validate_storyboard


def test_gemini_text() -> None:
    if not os.getenv("GEMINI_API_KEY"):
        log_run(stage="smoke", model="gemini-text", status="skip", error="no GEMINI_API_KEY")
        print("skip gemini text")
        return
    from google import genai

    model = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    t0 = time.perf_counter()
    try:
        r = client.models.generate_content(model=model, contents="Reply with the single word: ok")
        log_run(
            stage="smoke",
            model=model,
            latency_ms=(time.perf_counter() - t0) * 1000,
            status="ok",
            extra={"preview": (r.text or "")[:40]},
        )
        print(f"ok gemini text ({model})")
    except Exception as exc:  # noqa: BLE001
        log_run(
            stage="smoke",
            model=model,
            latency_ms=(time.perf_counter() - t0) * 1000,
            status="error",
            error=str(exc),
        )
        print(f"FAIL gemini text: {exc}")


def test_cloudflare() -> None:
    if not (os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN")):
        log_run(stage="smoke", model="cloudflare-flux", status="skip", error="no CLOUDFLARE_*")
        print("skip cloudflare")
        return
    import requests

    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    model = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
    t0 = time.perf_counter()
    try:
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"},
            json={"prompt": "a single warm orange circle on dark background, minimal"},
            timeout=120,
        )
        log_run(
            stage="smoke",
            model=model,
            latency_ms=(time.perf_counter() - t0) * 1000,
            status="ok" if resp.ok else "error",
            error=None if resp.ok else resp.text[:300],
        )
        print("ok cloudflare" if resp.ok else f"FAIL cloudflare: {resp.status_code}")
    except Exception as exc:  # noqa: BLE001
        log_run(
            stage="smoke",
            model=model,
            latency_ms=(time.perf_counter() - t0) * 1000,
            status="error",
            error=str(exc),
        )
        print(f"FAIL cloudflare: {exc}")


def main() -> int:
    validate_storyboard()
    print("storyboard: OK")
    test_gemini_text()
    test_cloudflare()
    print("Smoke test finished — see runs.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
