"""Download the SROIE receipts (Hugging Face mirror, pinned revision) and unpack them.

Writes, under data/raw/:
  {split}/{key}.jpg      the receipt images
  {split}.jsonl          one record per receipt: key, entities, words, bboxes, size

Usage (from the repository root):
  python scripts/fetch_data.py
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from PIL import Image

REPO = "jsdnrs/ICDAR2019-SROIE"
REVISION = "bffe40c26759f3376ec2b3ae9031dbba54cd587c"
FILES = {
    "train": ("data/train-00000-of-00001.parquet",
              "b18c16b4d8481e5e4537a1700e4616907fe4acd92d6362a7e430b0e866213887"),
    "test": ("data/test-00000-of-00001.parquet",
             "04f8f31b45944cc6e6459a7a95c851a721fc93ffec0a5c29ece9ded734a684c2"),
}
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def download(path: str, dest: Path, attempts: int = 30) -> None:
    """Resumable download: a broken connection restarts from the bytes already on disk."""
    if dest.exists():
        return
    url = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{path}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    for i in range(attempts):
        have = tmp.stat().st_size if tmp.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            with requests.get(url, stream=True, timeout=60, headers=headers) as r:
                if r.status_code == 416:
                    break
                r.raise_for_status()
                mode = "ab" if have and r.status_code == 206 else "wb"
                with open(tmp, mode) as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            break
        except (requests.ConnectionError, requests.exceptions.ChunkedEncodingError,
                requests.Timeout) as e:
            print(f"  retry {i + 1} after {type(e).__name__} at {have} bytes")
            time.sleep(min(2 * (i + 1), 20))
    else:
        raise RuntimeError(f"could not download {path}")
    tmp.rename(dest)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unpack(split: str, parquet: Path) -> int:
    df = pd.read_parquet(parquet)
    out_dir = RAW / split
    out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(RAW / f"{split}.jsonl", "w") as out:
        for row in df.itertuples(index=False):
            key = row.key
            img_path = out_dir / f"{key}.jpg"
            if not img_path.exists():
                raw = row.image["bytes"]
                img = Image.open(io.BytesIO(raw))
                if img.format == "JPEG":
                    img_path.write_bytes(raw)  # keep the original bytes, no re-encode
                else:
                    img.convert("RGB").save(img_path, quality=95)
            rec = {
                "key": key,
                "entities": {k: (v or "") for k, v in dict(row.entities).items()},
                "words": list(row.words),
                "bboxes": [list(map(int, b)) for b in row.bboxes],
                "size": dict(row.image_size),
            }
            out.write(json.dumps(rec) + "\n")
            n += 1
    return n


def main() -> int:
    manifest = {"repo": REPO, "revision": REVISION, "files": {}}
    for split, (path, expected) in FILES.items():
        dest = RAW / "parquet" / Path(path).name
        download(path, dest)
        digest = sha256(dest)
        if digest != expected:
            dest.unlink()
            raise RuntimeError(f"{path}: sha256 {digest} does not match the pinned {expected}")
        n = unpack(split, dest)
        manifest["files"][split] = {"path": path, "sha256": digest, "receipts": n}
        print(f"{split}: {n} receipts")
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
