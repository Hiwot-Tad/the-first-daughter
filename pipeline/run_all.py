"""One-command end-to-end pipeline: validate → keyframes → shots → music → narration → assemble."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def step(label: str, args: list[str]) -> None:
    print(f"\n=== {label} ===", flush=True)
    subprocess.run([sys.executable, "-X", "utf8", "-m", *args], cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the full film pipeline")
    parser.add_argument("--force", action="store_true", help="Bypass caches")
    parser.add_argument("--shot", help="Limit keyframes/shots/narration to one shot id")
    args = parser.parse_args()

    force = ["--force"] if args.force else []
    shot = ["--shot", args.shot] if args.shot else []

    step("validate", ["pipeline.validate"])
    step("keyframes", ["pipeline.keyframes", *force, *shot])
    step("shots", ["pipeline.shots", *force, *shot])
    step("music", ["pipeline.music", *force])
    step("narration", ["pipeline.narration", *force, *shot])
    step("assemble", ["pipeline.assemble", "--aspect", "both"])
    print("\nFilm pipeline complete. See outputs/assembly/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
