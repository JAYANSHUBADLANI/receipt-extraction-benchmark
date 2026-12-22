"""Loading SROIE receipts written by scripts/fetch_data.py."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
CACHE = DATA / "cache"
RESULTS = ROOT / "results"


def load_split(split: str) -> list[dict]:
    path = RAW / f"{split}.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run python scripts/fetch_data.py first")
    with open(path) as f:
        recs = [json.loads(line) for line in f]
    return sorted(recs, key=lambda r: r["key"])


def image_path(split: str, key: str, condition: str = "clean") -> Path:
    if condition == "clean":
        return RAW / split / f"{key}.jpg"
    from .degrade import degraded_path

    return degraded_path(split, key, condition)


def gold_text(rec: dict) -> str:
    """The annotated transcript of every text region, in reading order as given."""
    return "\n".join(rec["words"])
