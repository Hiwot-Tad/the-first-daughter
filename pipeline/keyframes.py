"""Crop the bundled storyboard art, or generate new keyframes with Cloudflare."""

from __future__ import annotations

import argparse
import base64
import os
import sys
import time
from hashlib import sha256
from pathlib import Path

import requests
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential
from PIL import Image

from .common import (
    OUTPUT_DIR,
    ROOT,
    cache_get,
    cache_set,
    ensure_dirs,
    log_run,
    stable_hash,
    validate_storyboard,
)


def _is_transient(error: BaseException) -> bool:
    if isinstance(error, (requests.ConnectionError, requests.Timeout)):
        return True
    return isinstance(error, requests.HTTPError) and error.response.status_code in (429, 500, 502, 503, 504)


@retry(retry=retry_if_exception(_is_transient), stop=stop_after_attempt(3), wait=wait_exponential(), reraise=True)
def _cloudflare_flux(prompt: str, seed: int | None, output: Path) -> bytes:
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    model = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
    payload = {"prompt": prompt}
    if seed is not None:
        payload["seed"] = seed
    started = time.perf_counter()
    params = {"seed_requested": seed, "prompt_sha256": sha256(prompt.encode()).hexdigest()}
    try:
        response = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=120)
        response.raise_for_status()
        if response.headers.get("Content-Type", "").startswith("image/"):
            image = response.content
        else:
            result = response.json().get("result", {})
            image = base64.b64decode(result.get("image") or result["b64_json"], validate=True)
    except Exception as exc:
        error = type(exc).__name__
        if isinstance(exc, requests.HTTPError):
            error += f" HTTP {exc.response.status_code}"
        log_run(stage="keyframes", model=model, parameters=params, seed=seed,
                latency_ms=(time.perf_counter()-started)*1000, status="error", error=error)
        raise
    log_run(stage="keyframes", model=model, parameters=params, seed=seed,
            latency_ms=(time.perf_counter()-started)*1000, output_ref=str(output))
    return image


def generate_image(prompt: str, out_path: Path, seed: int | None, force: bool, panel: int) -> Path:
    has_cf = bool(os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN"))
    model = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    art = ROOT / "assets" / "storyboard-art.png"
    source = model if has_cf else sha256(art.read_bytes()).hexdigest()
    key = stable_hash({"prompt": prompt, "seed": seed, "source": source, "output": out_path.name, "panel": panel})
    cached = cache_get("keyframes", key)
    if cached and Path(cached["path"]).exists() and not force:
        print(f"  cache hit to {cached['path']}")
        return Path(cached["path"])

    out_path.parent.mkdir(parents=True, exist_ok=True)

    if has_cf:
        blob = _cloudflare_flux(prompt, seed, out_path)
        out_path.write_bytes(blob)
    else:
        started = time.perf_counter()
        with Image.open(art) as artwork:
            width, height = artwork.size
            col, row = panel % 3, panel // 3
            bounds = (round(col*width/3)+3, round(row*height/4)+3,
                      round((col+1)*width/3)-3, round((row+1)*height/4)-3)
            artwork.crop(bounds).convert("RGB").save(out_path)
        log_run(stage="keyframes", model="pillow-contact-sheet",
                parameters={"panel": panel + 1}, latency_ms=(time.perf_counter()-started)*1000,
                cost_usd=0.0, input_ref="assets/storyboard-art.png", output_ref=str(out_path))

    cache_set("keyframes", key, {"path": str(out_path), "model": model, "seed": seed})
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shot", help="Regenerate a single shot id, e.g. shot_03")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--refs-only", action="store_true")
    args = parser.parse_args()

    ensure_dirs()
    sb = validate_storyboard()
    style = sb["style"]["block"]
    character = sb["character"]["description"]

    ref_prompt = (
        f"character reference sheet of {character}, front view and three-quarter view, "
        f"neutral expression and soft smile, plain background, {style}"
    )
    golden_prompt = (
        f"golden reference portrait of {character}, medium close-up, calm hopeful expression, {style}"
    )

    print("Generating references")
    sheet = Path(sb["character"]["reference_sheet"])
    golden = Path(sb["character"]["golden_reference"])
    if not sheet.is_absolute():
        sheet = Path.cwd() / sheet
    if not golden.is_absolute():
        golden = Path.cwd() / golden
    generate_image(ref_prompt, sheet, seed=1, force=args.force and not args.shot, panel=10)
    generate_image(golden_prompt, golden, seed=2, force=args.force and not args.shot, panel=11)

    if args.refs_only:
        return 0

    shots = sb["shots"]
    if args.shot:
        shots = [s for s in shots if s["id"] == args.shot]
        if not shots:
            raise SystemExit(f"Unknown shot id: {args.shot}")

    print(f"Generating {len(shots)} keyframe(s)")
    for shot in shots:
        prompt = f"{shot['image_prompt']}. Character: {character}. Style: {style}"
        out = OUTPUT_DIR / "keyframes" / f"{shot['id']}.png"
        print(f"- {shot['id']}")
        generate_image(prompt, out, seed=shot.get("seed"), force=args.force, panel=int(shot["id"].split("_")[-1])-1)

    print("Done: keyframes")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
