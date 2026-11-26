"""Moving shots stage.

Primary path: expect Wan 2.2 clips produced on Kaggle/Colab and dropped into
outputs/shots/{shot_id}.mp4. Until then, builds Ken Burns pans from keyframes
with FFmpeg so the film can still assemble end-to-end.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import time
from pathlib import Path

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


def ken_burns(src: Path, dst: Path, duration: float, seed: int | None) -> None:
    # Mild zoom; direction flips by seed parity for variety
    z_end = 1.12 if (seed or 0) % 2 == 0 else 1.08
    x = "iw/2-(iw/zoom/2)" if (seed or 0) % 3 else "iw/2-(iw/zoom/2)+10"
    vf = (
        "split[back][fore];[back]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,boxblur=20:2[blur];"
        "[fore]scale=720:960:force_original_aspect_ratio=decrease[center];[blur][center]overlay=(W-w)/2:(H-h)/2,setsar=1,"
        f"zoompan=z='min(zoom+0.0008\\,{z_end})':x='{x}':y='ih/2-(ih/zoom/2)':"
        f"d={int(duration * 24)}:s=720x1280:fps=24,"
        f"format=yuv420p"
    )
    cmd = [
        ffmpeg_bin(),
        "-y",
        "-loop",
        "1",
        "-i",
        str(src),
        "-vf",
        vf,
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-preset", "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(dst),
    ]
    t0 = time.perf_counter()
    subprocess.run(cmd, check=True, capture_output=True)
    latency = (time.perf_counter() - t0) * 1000
    log_run(
        stage="shots",
        model="ffmpeg-kenburns",
        parameters={"duration": duration, "seed": seed},
        seed=seed,
        latency_ms=latency,
        cost_usd=0.0,
        status="ok",
        input_ref=str(src),
        output_ref=str(dst),
        extra={"note": "Wan 2.2 clip not present; used Ken Burns fallback"},
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shot", help="Only process one shot id")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ffmpeg_bin()

    ensure_dirs()
    sb = validate_storyboard()
    shots = sb["shots"]
    if args.shot:
        shots = [s for s in shots if s["id"] == args.shot]
        if not shots:
            raise SystemExit(f"Unknown shot id: {args.shot}")

    for shot in shots:
        sid = shot["id"]
        keyframe = OUTPUT_DIR / "keyframes" / f"{sid}.png"
        wan_clip = OUTPUT_DIR / "shots" / f"{sid}_wan.mp4"
        out = OUTPUT_DIR / "shots" / f"{sid}.mp4"
        key = stable_hash(
            {
                "id": sid,
                "motion": shot["motion_prompt"],
                "duration": shot["duration_sec"],
                "version": 3,
                "seed": shot.get("seed"),
                "keyframe": hashlib.sha256(keyframe.read_bytes()).hexdigest() if keyframe.exists() else None,
                "wan": hashlib.sha256(wan_clip.read_bytes()).hexdigest() if wan_clip.exists() else None,
            }
        )
        cached = cache_get("shots", key)
        if cached and Path(cached["path"]).exists() and not args.force:
            print(f"- {sid}: cache hit")
            continue

        print(f"- {sid}")
        if wan_clip.exists():
            duration = float(shot["duration_sec"])
            subprocess.run([ffmpeg_bin(), "-y", "-i", str(wan_clip), "-an", "-vf",
                            "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,tpad=stop_mode=clone:stop_duration=90",
                            "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], check=True, capture_output=True)
            log_run(
                stage="shots",
                model="wan2.2-ti2v-5b",
                parameters={"source": "precomputed"},
                seed=shot.get("seed"),
                latency_ms=0,
                status="ok",
                input_ref=str(wan_clip),
                output_ref=str(out),
            )
        else:
            if not keyframe.exists():
                raise SystemExit(f"Missing keyframe for {sid}: {keyframe}. Run keyframes stage first.")
            ken_burns(keyframe, out, float(shot["duration_sec"]), shot.get("seed"))

        cache_set("shots", key, {"path": str(out)})

    print("Done: shots")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
