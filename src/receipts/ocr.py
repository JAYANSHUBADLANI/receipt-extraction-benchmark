"""Tesseract OCR with an on-disk cache.

Every system that reads OCR text (rules, text LLM, hybrid) reads the same cached output,
so the comparison between them is about extraction, not about OCR runs differing.
No system gets any rotation correction or other preprocessing: all three see the same
pixels for a given condition.

Usage:
  python -m receipts.ocr --split test --condition clean
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pytesseract
from PIL import Image

from .data import CACHE, image_path, load_split

# Page segmentation mode 6 ("a single uniform block of text") was chosen on
# the training split, see scripts/choose_psm.py and PROGRESS.md.
PSM = 6


def tesseract_version() -> str:
    return str(pytesseract.get_tesseract_version())


def run_tesseract(path: Path, psm: int = PSM) -> str:
    img = Image.open(path)
    return pytesseract.image_to_string(img, lang="eng", config=f"--oem 1 --psm {psm}")


def cache_path(split: str, key: str, condition: str) -> Path:
    return CACHE / "ocr" / split / condition / f"{key}.json"


def ocr(split: str, key: str, condition: str = "clean") -> dict:
    """Return {"text": ..., "seconds": ...}, computing and caching it on first call."""
    cp = cache_path(split, key, condition)
    if cp.exists():
        return json.loads(cp.read_text())
    t0 = time.perf_counter()
    text = run_tesseract(image_path(split, key, condition))
    out = {"text": text, "seconds": time.perf_counter() - t0, "psm": PSM}
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(out))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--condition", default="clean")
    ap.add_argument("--keys", nargs="*")
    args = ap.parse_args()
    keys = args.keys or [r["key"] for r in load_split(args.split)]
    for i, k in enumerate(keys, 1):
        ocr(args.split, k, args.condition)
        if i % 50 == 0:
            print(f"{i}/{len(keys)}")


if __name__ == "__main__":
    main()
