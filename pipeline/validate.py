"""Validate storyboard.json against schema/storyboard.schema.json."""

from __future__ import annotations

import sys

from .common import validate_storyboard


def main() -> int:
    data = validate_storyboard()
    n = len(data["shots"])
    total = sum(s["duration_sec"] for s in data["shots"]) + data["end_card"]["duration_sec"]
    print(f"OK: storyboard '{data['title']}' - {n} shots, ~{total:.0f}s including end card")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 - CLI surface
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
