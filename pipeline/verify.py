"""Verify that the exported media matches its storyboard and write a JSON manifest."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import wave

import numpy as np

from .common import OUTPUT_DIR, ffmpeg_bin, validate_storyboard


def main() -> int:
    storyboard = validate_storyboard()
    assembly = OUTPUT_DIR / "assembly"
    target = sum(shot["duration_sec"] for shot in storyboard["shots"]) + storyboard["end_card"]["duration_sec"]
    ffmpeg = ffmpeg_bin()
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise SystemExit("Install ffprobe alongside FFmpeg")
    report = {"target_duration_sec": target, "narration": [], "exports": []}

    for shot in storyboard["shots"]:
        path = OUTPUT_DIR / "narration" / f"{shot['id']}.wav"
        with wave.open(str(path), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
            samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(float)
        rms = float(np.sqrt(np.mean(samples ** 2)) / 32768)
        if rms < 0.001:
            raise ValueError(f"{shot['id']}: silent narration")
        report["narration"].append({"shot": shot["id"], "raw_sec": round(duration, 3), "rms": round(rms, 4)})

    expected = " ".join(shot["narration_en_subtitle"] for shot in storyboard["shots"])
    cues = re.split(r"\r?\n\s*\r?\n", (assembly / "subtitles.en.srt").read_text(encoding="utf-8").strip())
    rendered = " ".join(" ".join(cue.splitlines()[2:]) for cue in cues)
    if expected.split() != rendered.split():
        raise ValueError("Subtitle cues dropped or added words")
    report["subtitle_cues"] = len(cues)

    for name, dimensions in (("vertical", (720, 1280)), ("horizontal", (1280, 720))):
        path = assembly / f"film_{name}.mp4"
        probe = subprocess.check_output([ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
        details = json.loads(probe)
        video = next(s for s in details["streams"] if s["codec_type"] == "video")
        audio = next(s for s in details["streams"] if s["codec_type"] == "audio")
        duration = float(details["format"]["duration"])
        if (video["width"], video["height"]) != dimensions or video["codec_name"] != "h264" or audio["codec_name"] != "aac":
            raise ValueError(f"{name}: unexpected video or audio format")
        if not 60 <= duration <= 90 or abs(duration - target) > 0.06:
            raise ValueError(f"{name}: unexpected duration {duration}s")
        scan = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
                               "-vn", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                              capture_output=True, check=True, text=True)
        levels = json.loads(re.findall(r"\{[^{}]+\}", scan.stderr)[-1])
        report["exports"].append({"file": path.name, "size": dimensions, "duration_sec": duration,
                                  "integrated_lufs": float(levels["input_i"]), "true_peak_dbtp": float(levels["input_tp"])})
    output = assembly / "verification.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
