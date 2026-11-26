"""Narration stage — Gemini TTS per shot, with offline silence fallback."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
import os
import sys
import time
import wave
from functools import lru_cache
from pathlib import Path

from .common import (
    OUTPUT_DIR,
    ROOT,
    cache_get,
    cache_set,
    ensure_dirs,
    ffmpeg_bin,
    log_run,
    require_env,
    stable_hash,
    validate_storyboard,
)


def write_silence(path: Path, duration: float) -> None:
    sr = 24000
    n = int(sr * duration)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"\x00\x00" * n)


def synthesize_gemini(text: str, style: str, voice: str, model: str, out_path: Path) -> None:
    require_env("GEMINI_API_KEY")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    t0 = time.perf_counter()
    try:
        response = client.models.generate_content(
            model=model,
            contents=f"Say calmly: {text}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                    )
                ),
            ),
        )
        latency = (time.perf_counter() - t0) * 1000
        # Extract PCM / inline audio depending on SDK shape
        part = response.candidates[0].content.parts[0]
        inline = getattr(part, "inline_data", None)
        if inline is None:
            raise RuntimeError("No audio inline_data in TTS response")
        data = inline.data
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Gemini TTS often returns raw PCM; wrap as wav if needed
        if out_path.suffix.lower() == ".wav" and not data[:4] == b"RIFF":
            _pcm16_to_wav(out_path, data, sample_rate=24000)
        else:
            out_path.write_bytes(data)
        log_run(
            stage="narration",
            model=model,
            parameters={"voice": voice, "style": style, "chars": len(text)},
            latency_ms=latency,
            cost_usd=0.0,
            status="ok",
            output_ref=str(out_path),
        )
    except Exception as exc:  # noqa: BLE001
        latency = (time.perf_counter() - t0) * 1000
        log_run(
            stage="narration",
            model=model,
            parameters={"voice": voice},
            latency_ms=latency,
            status="error",
            error=str(exc),
        )
        raise


@retry(retry=retry_if_exception_type((OSError, TimeoutError)), stop=stop_after_attempt(3), wait=wait_exponential(), reraise=True)
def synthesize_edge(text: str, voice: str, out: Path, shot: str) -> None:
    import edge_tts

    started = time.perf_counter()
    params = {"voice": voice, "shot": shot, "chars": len(text), "rate": "+0%"}
    try:
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "voice.mp3"
            asyncio.run(edge_tts.Communicate(text, voice).save(str(mp3)))
            subprocess.run([ffmpeg_bin(), "-y", "-i", str(mp3), "-ar", "24000",
                            "-ac", "1", str(out)], check=True, capture_output=True)
    except Exception as exc:
        log_run(stage="narration", model="edge-tts", parameters=params,
                latency_ms=(time.perf_counter()-started)*1000, status="error",
                error=type(exc).__name__)
        raise
    log_run(stage="narration", model="edge-tts", parameters=params,
            latency_ms=(time.perf_counter()-started)*1000, output_ref=str(out))


@lru_cache(maxsize=1)
def load_mms():
    import torch
    from transformers import AutoTokenizer, VitsModel

    torch.set_num_threads(min(4, os.cpu_count() or 1))
    checkpoint = "facebook/mms-tts-amh"
    revision = "e366aee5e22a72b9a3333e081ddafb234538d9bb"
    tokenizer = AutoTokenizer.from_pretrained(checkpoint, revision=revision)
    model = VitsModel.from_pretrained(checkpoint, revision=revision, use_safetensors=True).eval()
    return tokenizer, model


def synthesize_mms(text: str, out: Path, shot: str, seed: int) -> None:
    import torch
    tokenizer, model = load_mms()
    started = time.perf_counter()
    torch.manual_seed(seed)
    with torch.inference_mode():
        signal = model(**tokenizer(text, return_tensors="pt")).waveform[0]
    pcm = (signal.clamp(-1, 1) * 32767).to(torch.int16).numpy().tobytes()
    _pcm16_to_wav(out, pcm, model.config.sampling_rate)
    log_run(stage="narration", model="facebook/mms-tts-amh",
            parameters={"shot": shot, "chars": len(text), "device": "cpu"}, seed=seed,
            latency_ms=(time.perf_counter()-started)*1000, cost_usd=0.0, output_ref=str(out))


def _pcm16_to_wav(path: Path, pcm: bytes, sample_rate: int = 24000) -> None:
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shot", help="Only one shot id")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_dirs()
    sb = validate_storyboard()
    tts = sb.get("tts", {})
    voice = tts.get("voice", "Kore")
    style = tts.get("style", "calm, warm, unhurried")
    model = tts.get("model") or os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
    has_key = bool(os.getenv("GEMINI_API_KEY"))

    shots = sb["shots"]
    if args.shot:
        shots = [s for s in shots if s["id"] == args.shot]
        if not shots:
            raise SystemExit(f"Unknown shot id: {args.shot}")

    bundle = ROOT / "assets" / "narration"
    manifest = bundle / "manifest.json"
    bundled = json.loads(manifest.read_text(encoding="utf8")) if manifest.exists() else {}
    for shot in shots:
        sid = shot["id"]
        text = shot["narration"]
        out = OUTPUT_DIR / "narration" / f"{sid}.wav"
        seed = shot.get("seed", 42)
        source_key = stable_hash({"text": text, "model": model, "seed": seed})
        bundled_wav = bundle / f"{sid}.wav"
        reusable = model == "mms-tts-amh" and bundled.get(sid) == source_key and bundled_wav.is_file()
        backend = model if has_key or model in {"edge-tts", "mms-tts-amh"} else "silence"
        key = stable_hash({"voice": voice, "style": style, "source": source_key, "shot": sid,
                           "duration": shot["duration_sec"] if backend == "silence" else None,
                           "backend": backend})
        cached = cache_get("narration", key)
        if cached and Path(cached["path"]).exists() and not args.force:
            print(f"- {sid}: cache hit")
            continue

        print(f"- {sid}")
        if reusable and not args.force:
            shutil.copyfile(bundled_wav, out)
            print("  reused bundled speech")
        elif model == "mms-tts-amh":
            synthesize_mms(text, out, sid, seed)
        elif model == "edge-tts":
            synthesize_edge(text, voice, out, sid)
        elif has_key:
            synthesize_gemini(text, style, voice, model, out)
        else:
            write_silence(out, float(shot["duration_sec"]))
            log_run(
                stage="narration",
                model="silence-placeholder",
                parameters={"reason": "missing GEMINI_API_KEY"},
                latency_ms=0,
                status="fallback",
                output_ref=str(out),
            )
            print("  silence placeholder (no GEMINI_API_KEY)")
        cache_set("narration", key, {"path": str(out)})

    print("Done: narration")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
