"""Music stage.

Expects ACE-Step candidates produced on Kaggle/Colab in outputs/music/.
Until then, generates a quiet procedural bed with FFmpeg so assembly works.
"""

from __future__ import annotations

import argparse
import math
import subprocess
import sys
import time
import wave
from pathlib import Path
from hashlib import sha256

from .common import (
    OUTPUT_DIR,
    cache_get,
    cache_set,
    ensure_dirs,
    ffmpeg_bin,
    log_run,
    stable_hash,
    validate_storyboard,
)


def total_duration(sb: dict) -> float:
    return sum(s["duration_sec"] for s in sb["shots"]) + sb["end_card"]["duration_sec"]


def compose_score(path: Path, duration: float, bpm: int) -> None:
    """Render an original instrumental with a recurring four-note piano motif."""
    import numpy as np

    rate = 24000
    beat = 60 / bpm
    count = round(duration * rate)
    mix = np.zeros(count)
    chords = [(43, 55, 59, 62), (40, 55, 59, 64), (48, 55, 60, 64), (50, 57, 62, 66)]
    motifs = [(67, 71, 69, 67), (64, 67, 71, 67), (67, 72, 71, 67), (66, 69, 74, 69)]

    def note(start: float, length: float, pitch: int, gain: float, pad: bool) -> None:
        offset = round(start * rate)
        frequency = math.tau * 440 * 2 ** ((pitch - 69) / 12)
        available = min(round(length * rate), count - offset)
        if available <= 0:
            return
        t = np.arange(available) / rate
        phase = frequency * t
        envelope = np.minimum(1, np.minimum(t / (0.35 if pad else 0.018), (length - t) / 0.35))
        decay = 1 if pad else np.exp(-2.2 * t / length)
        tone = np.sin(phase) + 0.22 * np.sin(phase * 2) + 0.08 * np.sin(phase * 3)
        mix[offset:offset+available] += gain * envelope * decay * tone

    bars = math.ceil(duration / (beat * 4))
    for bar in range(bars):
        start = bar * 4 * beat
        index = bar % len(chords)
        if bar == bars - 1:
            index = 0
        for offset, pitch in enumerate(chords[index]):
            note(start + offset * 0.025, beat * 4.1, pitch, 0.039, True)
        if not 20 <= start < 45 or bar % 2 == 0:
            for offset, pitch in enumerate(motifs[index]):
                note(start + offset * beat, beat * 1.5, pitch, 0.13 if start > 45 else 0.09, False)
    indices = np.arange(count)
    fade = np.minimum(1, np.minimum(indices / (rate * 0.7), (count - indices) / (rate * 2.4)))
    samples = (32767 * np.clip(mix, -1, 1) * fade).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(samples.tobytes())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--select",
        help="Choose candidate filename stem already in outputs/music/, e.g. candidate_02",
    )
    args = parser.parse_args()

    ensure_dirs()
    sb = validate_storyboard()
    duration = total_duration(sb)
    music_dir = OUTPUT_DIR / "music"
    selected = music_dir / "score.wav"

    choice = args.select or sb["music"].get("selected_candidate")
    src = None
    if choice:
        candidates = sorted(music_dir.glob(f"{Path(choice).stem}.*"))
        src = music_dir / Path(choice).name
        if not src.is_file():
            src = next((candidate for candidate in candidates if candidate.suffix in {".wav", ".mp3"}), None)
        if src is None:
            raise SystemExit(f"Candidate not found: {choice}")

    key = stable_hash({
        "version": "original-score-v2",
        "bpm": sb["music"].get("bpm"),
        "duration": duration,
        "source": sha256(src.read_bytes()).hexdigest() if src else None,
    })
    cached = cache_get("music", key)
    if cached and not args.force:
        print("Score cache hit")
        return 0

    if src:
        # normalize to wav via ffmpeg if needed
        t0 = time.perf_counter()
        subprocess.run(
            [ffmpeg_bin(), "-y", "-i", str(src), "-t", str(duration), str(selected)],
            check=True,
            capture_output=True,
        )
        log_run(
            stage="music",
            model="ffmpeg-score-import",
            parameters={"candidate": str(src), "duration": duration},
            latency_ms=(time.perf_counter() - t0) * 1000,
            cost_usd=0.0,
            status="ok",
            input_ref=str(src),
            output_ref=str(selected),
        )
        print(f"Selected {src.name} to {selected}")
    else:
        started = time.perf_counter()
        compose_score(selected, duration, bpm=int(sb["music"].get("bpm") or 78))
        log_run(
            stage="music",
            model="procedural-original-score",
            parameters={"duration": duration, "bpm": sb["music"].get("bpm")},
            latency_ms=(time.perf_counter()-started)*1000,
            cost_usd=0.0,
            status="ok",
            output_ref=str(selected),
        )
        print(f"Wrote original score to {selected}")

    cache_set("music", key, {"path": str(selected)})
    print("Done: music")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
