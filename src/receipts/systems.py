"""Run one extraction system over a set of receipts and write its predictions.

Systems:
  rules        Tesseract text, then the regular-expression and layout rules in rules.py
  text_7b      the same Tesseract text sent to qwen2.5:7b
  text_14b     the same Tesseract text sent to qwen2.5:14b (a larger text model, extra row)
  vision_7b    the receipt image sent to qwen2.5vl:7b
  hybrid       rules first; a field the rules left empty takes the text_7b value. The
               text_7b call is charged only to receipts where at least one field was empty.

Predictions go to results/predictions/{split}/{condition}/{system}.jsonl. LLM replies are
cached in data/cache/llm.jsonl, so an interrupted run resumes where it stopped.

Usage:
  python -m receipts.systems --system rules --split test --condition clean
  python -m receipts.systems --system vision_7b --split test --condition blur_2 --subset
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from . import llm, rules
from .data import CACHE, RESULTS, image_path, load_split
from .degrade import robustness_subset
from .normalize import FIELDS
from .ocr import ocr

MODELS = {"text_7b": "qwen2.5:7b", "text_14b": "qwen2.5:14b", "vision_7b": "qwen2.5vl:7b"}
SYSTEMS = ("rules", "text_7b", "text_14b", "vision_7b", "hybrid")
OLLAMA_SYSTEMS_IN_ORDER = ("text_7b", "text_14b", "vision_7b")
# The vision model sees each image scaled so its longer side is at most this many pixels.
# Chosen on training receipts for speed at no measured loss, see PROGRESS.md.
VISION_MAX_SIDE = 1280

LLM_CACHE = CACHE / "llm.jsonl"


def predictions_path(split: str, condition: str, system: str) -> Path:
    return RESULTS / "predictions" / split / condition / f"{system}.jsonl"


def _llm_row(cache: llm.JsonlCache, client, system: str, split: str, condition: str, key: str) -> dict:
    cache_key = f"{split}:{condition}"
    row = cache.get(system, cache_key, key)
    if row is not None:
        return row
    if system == "vision_7b":
        t0 = time.perf_counter()
        b64 = llm.encode_image(image_path(split, key, condition), VISION_MAX_SIDE)
        prep = time.perf_counter() - t0
        messages = llm.vision_prompt(b64)
    else:
        prep = 0.0
        messages = llm.text_prompt(ocr(split, key, condition)["text"])
    rec = llm.call_and_record(client, MODELS[system], messages)
    if rec["parse_error"] and rec["parse_error"].startswith("request_error"):
        # an infrastructure failure is not a model answer: stop rather than cache it
        raise RuntimeError(f"{system} {key}: {rec['parse_error']}")
    rec["seconds"] += prep
    row = {"system": system, "condition": cache_key, "key": key, "model": MODELS[system], **rec}
    cache.put(row)
    return row


def predict(system: str, split: str, condition: str, key: str, client, cache: llm.JsonlCache) -> dict:
    if system == "rules":
        o = ocr(split, key, condition)
        t0 = time.perf_counter()
        fields = rules.extract(o["text"])
        return {"key": key, "fields": fields, "parse_error": None,
                "seconds": o["seconds"] + time.perf_counter() - t0}
    if system in MODELS:
        row = _llm_row(cache, client, system, split, condition, key)
        secs = row["seconds"]
        if system != "vision_7b":
            secs += ocr(split, key, condition)["seconds"]
        fields = row["fields"] if row["fields"] is not None else {f: "" for f in FIELDS}
        return {"key": key, "fields": fields, "parse_error": row["parse_error"], "seconds": secs,
                "raw": row["raw"]}
    if system == "hybrid":
        o = ocr(split, key, condition)
        t0 = time.perf_counter()
        fields = rules.extract(o["text"])
        secs = o["seconds"] + time.perf_counter() - t0
        empty = [f for f in FIELDS if not fields[f].strip()]
        parse_error = None
        if empty:
            row = _llm_row(cache, client, "text_7b", split, condition, key)
            secs += row["seconds"]
            parse_error = row["parse_error"]
            if row["fields"] is not None:
                for f in empty:
                    fields[f] = row["fields"][f]
        return {"key": key, "fields": fields, "parse_error": parse_error, "seconds": secs,
                "llm_fields": empty}
    raise ValueError(system)


def run(system: str, split: str, condition: str, keys: list[str], client=None, cache=None,
        verbose: bool = True) -> Path:
    client = client or llm.OllamaClient()
    cache = cache or llm.JsonlCache(LLM_CACHE)
    out = predictions_path(split, condition, system)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, k in enumerate(keys, 1):
        rows.append(predict(system, split, condition, k, client, cache))
        if verbose and (i % 25 == 0 or i == len(keys)):
            print(f"{system} {condition}: {i}/{len(keys)}", flush=True)
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=SYSTEMS)
    ap.add_argument("--split", default="test")
    ap.add_argument("--condition", default="clean")
    ap.add_argument("--subset", action="store_true", help="only the fixed robustness subset")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    keys = [r["key"] for r in load_split(args.split)]
    if args.subset:
        keys = robustness_subset(keys)
    if args.limit:
        keys = keys[: args.limit]
    print(run(args.system, args.split, args.condition, keys))


if __name__ == "__main__":
    main()
