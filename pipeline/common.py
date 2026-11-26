"""Shared helpers: storyboard load/validate, caching, run logging, env."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

STORYBOARD_PATH = ROOT / "storyboard.json"
SCHEMA_PATH = ROOT / "schema" / "storyboard.schema.json"
RUNS_LOG = ROOT / os.getenv("RUNS_LOG", "runs.jsonl")
OUTPUT_DIR = ROOT / os.getenv("OUTPUT_DIR", "outputs")
CACHE_DIR = ROOT / os.getenv("CACHE_DIR", "cache")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_storyboard(path: Path = STORYBOARD_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_schema(path: Path = SCHEMA_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate_storyboard(data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = data if data is not None else load_storyboard()
    schema = load_schema()
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        messages = []
        for err in errors:
            loc = ".".join(str(p) for p in err.path) or "(root)"
            messages.append(f"{loc}: {err.message}")
        raise ValueError("storyboard.json failed schema validation:\n- " + "\n- ".join(messages))
    ids = [shot["id"] for shot in data["shots"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Shot IDs must be unique")
    runtime = sum(s["duration_sec"] for s in data["shots"]) + data["end_card"]["duration_sec"]
    target = data["duration_target_sec"]
    if not target["min"] <= runtime <= target["max"]:
        raise ValueError(f"Timeline runs {runtime}s outside {target}")
    return data


def stable_hash(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def cache_path(stage: str, key: str) -> Path:
    path = CACHE_DIR / stage
    path.mkdir(parents=True, exist_ok=True)
    return path / f"{key}.json"


def cache_get(stage: str, key: str) -> dict[str, Any] | None:
    path = cache_path(stage, key)
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        record = json.load(f)
    artifact = Path(record["path"])
    if artifact.is_file() and record.get("digest") == hashlib.sha256(artifact.read_bytes()).hexdigest():
        return record
    return None


def cache_set(stage: str, key: str, value: dict[str, Any]) -> None:
    path = cache_path(stage, key)
    value["digest"] = hashlib.sha256(Path(value["path"]).read_bytes()).hexdigest()
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def log_run(
    *,
    stage: str,
    model: str,
    parameters: dict[str, Any] | None = None,
    seed: int | None = None,
    latency_ms: float | None = None,
    cost_usd: float | None = None,
    status: str = "ok",
    input_ref: str | None = None,
    output_ref: str | None = None,
    error: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    prefix = str(ROOT) + os.sep
    input_ref = input_ref[len(prefix):].replace(os.sep, "/") if input_ref and input_ref.startswith(prefix) else input_ref
    output_ref = output_ref[len(prefix):].replace(os.sep, "/") if output_ref and output_ref.startswith(prefix) else output_ref
    record = {
        "ts": utc_now(),
        "stage": stage,
        "model": model,
        "parameters": parameters or {},
        "seed": seed,
        "latency_ms": latency_ms,
        "cost_usd": cost_usd,
        "status": status,
        "input_ref": input_ref,
        "output_ref": output_ref,
        "error": error,
    }
    if extra:
        record["extra"] = extra
    RUNS_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RUNS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def timed() -> tuple[float, Any]:
    """Context-style helper: start = timed()[0]; ...; ms = (time.perf_counter()-start)*1000."""
    return time.perf_counter(), None


def ensure_dirs() -> None:
    for sub in (
        "keyframes",
        "shots",
        "music",
        "narration",
        "assembly",
        "references",
    ):
        (OUTPUT_DIR / sub).mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def ffmpeg_bin() -> str:
    """Resolve ffmpeg even when this terminal's PATH predates a winget install."""
    override = os.getenv("FFMPEG_PATH")
    if override and Path(override).exists():
        _prepend_ffmpeg_dir(Path(override).parent)
        return override
    which = shutil.which("ffmpeg")
    if which:
        return which
    packages = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if packages.exists():
        found = sorted(packages.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"))
        if found:
            _prepend_ffmpeg_dir(found[-1].parent)
            return str(found[-1])
    raise SystemExit(
        "ffmpeg not found. Install with: winget install --id Gyan.FFmpeg -e "
        "then open a NEW terminal, or set FFMPEG_PATH in .env"
    )


def _prepend_ffmpeg_dir(directory: Path) -> None:
    os.environ["PATH"] = str(directory) + os.pathsep + os.environ.get("PATH", "")


def require_env(*names: str) -> dict[str, str]:
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Copy .env.example to .env and fill them in."
        )
    return {n: os.environ[n] for n in names}
