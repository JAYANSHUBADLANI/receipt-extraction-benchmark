"""Pick the Tesseract page segmentation mode on training receipts.

For each candidate mode, compare the OCR text with the annotated transcript using a
character-level similarity (rapidfuzz ratio on whitespace-collapsed upper-case text).

Usage (from the repository root):
  python scripts/choose_psm.py --n 40
"""

from __future__ import annotations

import argparse
import re

import numpy as np
from rapidfuzz.fuzz import ratio

from receipts.data import gold_text, image_path, load_split
from receipts.ocr import run_tesseract


def flat(s: str) -> str:
    return re.sub(r"\s+", " ", s.upper()).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    args = ap.parse_args()
    recs = load_split("train")
    rng = np.random.default_rng(0)
    pick = [recs[i] for i in sorted(rng.choice(len(recs), args.n, replace=False))]
    for psm in (3, 4, 6, 11):
        scores = [ratio(flat(run_tesseract(image_path("train", r["key"]), psm)), flat(gold_text(r))) for r in pick]
        print(f"psm {psm}: mean similarity {np.mean(scores):.1f} over {len(pick)} train receipts")


if __name__ == "__main__":
    main()
