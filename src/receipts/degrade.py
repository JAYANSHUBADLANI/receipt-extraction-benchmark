"""Controlled image degradations for the robustness test.

The five conditions were fixed before any system was run on them:
  blur_1    Gaussian blur, radius 1.0
  blur_2    Gaussian blur, radius 2.0
  rot_3     rotation by 3 degrees, canvas expanded, white fill
  rot_10    rotation by 10 degrees, canvas expanded, white fill
  jpeg_10   re-encoded as JPEG at quality 10

Every operation is deterministic. The only randomness in the robustness run is the
choice of the receipt subset, drawn with numpy seed 20190601 (see `robustness_subset`).
Degraded images are written losslessly as PNG, except jpeg_10 which must be a JPEG.

Usage:
  python -m receipts.degrade
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .data import DATA, RAW, load_split

CONDITIONS = ("blur_1", "blur_2", "rot_3", "rot_10", "jpeg_10")
SUBSET_SEED = 20190601
SUBSET_SIZE = 100


def apply(img: Image.Image, condition: str) -> Image.Image:
    img = img.convert("RGB")
    if condition == "blur_1":
        return img.filter(ImageFilter.GaussianBlur(radius=1.0))
    if condition == "blur_2":
        return img.filter(ImageFilter.GaussianBlur(radius=2.0))
    if condition == "rot_3":
        return img.rotate(3, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    if condition == "rot_10":
        return img.rotate(10, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    if condition == "jpeg_10":
        return img  # the quality loss happens when it is saved
    raise ValueError(condition)


def degraded_path(split: str, key: str, condition: str) -> Path:
    ext = "jpg" if condition == "jpeg_10" else "png"
    return DATA / "degraded" / split / condition / f"{key}.{ext}"


def write_degraded(split: str, key: str, condition: str) -> Path:
    out = degraded_path(split, key, condition)
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    img = apply(Image.open(RAW / split / f"{key}.jpg"), condition)
    if condition == "jpeg_10":
        img.save(out, format="JPEG", quality=10)
    else:
        img.save(out, format="PNG")
    return out


def robustness_subset(keys: list[str], size: int = SUBSET_SIZE, seed: int = SUBSET_SEED) -> list[str]:
    keys = sorted(keys)
    if size >= len(keys):
        return keys
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(keys), size=size, replace=False)
    return sorted(keys[i] for i in idx)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--all", action="store_true", help="degrade every receipt, not the subset")
    args = ap.parse_args()
    keys = [r["key"] for r in load_split(args.split)]
    if not args.all:
        keys = robustness_subset(keys)
    for c in CONDITIONS:
        for k in keys:
            write_degraded(args.split, k, c)
        print(f"{c}: {len(keys)} images")


if __name__ == "__main__":
    main()
