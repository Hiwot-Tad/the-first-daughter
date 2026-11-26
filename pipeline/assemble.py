"""Assembly: concat shots, mix + duck audio, burn subtitles, end card, dual export."""

from __future__ import annotations

import argparse
import time
import wave
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from .common import OUTPUT_DIR, ensure_dirs, ffmpeg_bin, log_run, validate_storyboard


def run_ffmpeg(args: list[str], cwd: Path | None = None) -> None:
    subprocess.run([ffmpeg_bin(), "-y", *args], cwd=cwd, check=True, capture_output=True)


def write_srt(sb: dict, path: Path) -> None:
    lines = []
    t = 0.0
    for shot in sb["shots"]:
        duration = float(shot["duration_sec"])
        text = shot["narration_en_subtitle"]
        phrases = re.split(r"(?<=[.!?])\s+", text)
        cues = []
        for phrase in phrases:
            wrapped = textwrap.wrap(phrase, width=38, break_long_words=False)
            cues.extend("\n".join(wrapped[i:i+2]) for i in range(0, len(wrapped), 2))
        total = sum(len(cue) for cue in cues)
        start = t
        for cue in cues:
            end = start + duration * len(cue) / total
            lines.extend((str(len(lines) // 4 + 1), f"{_ts(start)} --> {_ts(end)}", cue, ""))
            start = end
        t += duration
    path.write_text("\n".join(lines), encoding="utf-8")


def _ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def make_end_card(sb: dict, path: Path, size: tuple[int, int]) -> None:
    from PIL import Image, ImageDraw

    w, h = size
    img = Image.new("RGB", (w, h), (18, 20, 28))
    draw = ImageDraw.Draw(img)
    title = sb["end_card"]["text"]
    sub = sb["end_card"].get("subtitle") or sb["title"]
    from PIL import ImageFont
    font = ImageFont.load_default(size=90)
    small = ImageFont.load_default(size=42)
    draw.text((w / 2, h * 0.46), title, font=font, anchor="mm", fill=(240, 230, 210))
    draw.text((w / 2, h * 0.52), sub, font=small, anchor="mm", fill=(180, 170, 150))
    img.save(path)


def concat_video(paths: list[Path], out: Path) -> None:
    lst = out.parent / "concat_list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in paths), encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])


def build_narration_track(sb: dict, out: Path) -> None:
    parts = []
    for shot in sb["shots"]:
        wav = OUTPUT_DIR / "narration" / f"{shot['id']}.wav"
        if not wav.exists():
            raise SystemExit(f"Missing narration: {wav}")
        # pad/trim each line to shot duration
        padded = OUTPUT_DIR / "narration" / f"{shot['id']}_pad.wav"
        dur = float(shot["duration_sec"])
        with wave.open(str(wav), "rb") as source:
            seconds = source.getnframes() / source.getframerate()
        speed = max(1, seconds / (dur - 0.15))
        if speed > 1.9:
            raise ValueError(f"{shot['id']}: {seconds:.2f}s narration needs more timeline space ({dur}s)")
        run_ffmpeg(
            [
                "-i",
                str(wav),
                "-af",
                f"atempo={speed:.6f},apad=whole_dur={dur}",
                "-ar", "24000", "-ac", "1",
                "-t",
                str(dur),
                str(padded),
            ]
        )
        if speed > 1:
            log_run(stage="assemble", model="ffmpeg-atempo", parameters={"shot": shot["id"],
                    "raw_sec": round(seconds, 3), "slot_sec": dur, "tempo": round(speed, 3)},
                    status="ok", input_ref=str(wav), output_ref=str(padded))
        parts.append(padded)
    tail = out.parent / "narration_end_card.wav"
    run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(sb["end_card"]["duration_sec"]), str(tail)])
    parts.append(tail)
    lst = out.parent / "narration_concat.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])


def mix_duck(narration: Path, music: Path, out: Path) -> None:
    # sidechaincompress: voice ducks music
    filt = (
        "[1:a]apad,volume=0.30[m];"
        "[0:a]asplit=2[v][sc];"
        "[m][sc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[ducked];"
        "[v][ducked]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )
    run_ffmpeg(
        [
            "-i",
            str(narration),
            "-i",
            str(music),
            "-filter_complex",
            filt,
            "-map",
            "[aout]",
            "-ar", "48000",
            str(out),
        ]
    )


def export(picture: Path, audio: Path, srt: Path, out: Path, size: str) -> None:
    w, h = (720, 1280) if size == "9:16" else (1280, 720)
    framing = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        if size == "9:16" else
        f"split[back][fore];[back]scale=320:180:force_original_aspect_ratio=increase,crop=320:180,boxblur=7:2,scale={w}:{h}[blur];"
        f"[fore]crop=iw:iw,scale={h}:{h}[center];[blur][center]overlay=(W-w)/2:0"
    )
    vf = framing + f",subtitles={srt.name}:force_style='FontSize=17,MarginV=39,Outline=2,Shadow=0'"
    run_ffmpeg(
        [
            "-i",
            str(picture),
            "-i",
            str(audio),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-preset", "veryfast", "-movflags", "+faststart",
            str(out),
        ], cwd=srt.parent,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--radio", action="store_true", help="Render a black-screen narration prototype")
    parser.add_argument("--aspect", choices=["9:16", "16:9", "both"], default="both")
    args = parser.parse_args()

    ffmpeg_bin()
    ensure_dirs()
    sb = validate_storyboard()
    asm = OUTPUT_DIR / "assembly"
    asm.mkdir(parents=True, exist_ok=True)

    if args.radio:
        started = time.perf_counter()
        from .music import total_duration
        narration = asm / "radio_narration.wav"
        build_narration_track(sb, narration)
        mix = asm / "radio_mix.wav"
        mix_duck(narration, OUTPUT_DIR / "music" / "score.wav", mix)
        run_ffmpeg(["-f", "lavfi", "-i", "color=c=black:s=640x360:r=24",
                    "-i", str(mix), "-t", str(total_duration(sb)), "-c:v", "libx264",
                    "-c:a", "aac", str(asm / "radio_cut.mp4")])
        log_run(stage="assemble", model="ffmpeg", parameters={"aspect": "radio"},
                latency_ms=(time.perf_counter()-started)*1000, cost_usd=0.0,
                output_ref=str(asm / "radio_cut.mp4"))
        return 0

    shot_paths = []
    for shot in sb["shots"]:
        p = OUTPUT_DIR / "shots" / f"{shot['id']}.mp4"
        if not p.exists():
            raise SystemExit(f"Missing shot video: {p}. Run shots stage first.")
        shot_paths.append(p)

    end_img = asm / "end_card.png"
    end_vid = asm / "end_card.mp4"
    make_end_card(sb, end_img, (720, 1280))
    run_ffmpeg(
        [
            "-loop",
            "1",
            "-framerate", "24",
            "-i",
            str(end_img),
            "-t",
            str(sb["end_card"]["duration_sec"]),
            "-vf",
            "scale=720:1280,format=yuv420p",
            "-c:v",
            "libx264",
            str(end_vid),
        ]
    )

    picture = asm / "picture_timeline.mp4"
    concat_video(shot_paths + [end_vid], picture)

    srt = asm / "subtitles.en.srt"
    write_srt(sb, srt)

    narration = asm / "narration_full.wav"
    build_narration_track(sb, narration)

    music = OUTPUT_DIR / "music" / "score.wav"
    if not music.exists():
        raise SystemExit("Missing music score. Run music stage first.")

    mix = asm / "mix.wav"
    mix_duck(narration, music, mix)

    targets = ["9:16", "16:9"] if args.aspect == "both" else [args.aspect]
    for ar in targets:
        name = "film_vertical.mp4" if ar == "9:16" else "film_horizontal.mp4"
        out = asm / name
        started = time.perf_counter()
        export(picture, mix, srt, out, ar)
        log_run(
            stage="assemble",
            model="ffmpeg",
            parameters={"aspect": ar},
            latency_ms=(time.perf_counter()-started)*1000,
            cost_usd=0.0,
            status="ok",
            output_ref=str(out),
        )
        print(f"Wrote {out}")

    print("Done: assemble")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or b"").decode("utf-8", errors="replace")[-2000:]
        print(f"ERROR ffmpeg: {err}", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
