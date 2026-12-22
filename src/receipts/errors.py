"""Error analysis: tag every wrong field with a cause, and draw a reading sample.

Causes, checked in this order for a wrong (receipt, field) pair:
  parse_failure  the LLM reply did not parse, so every field is wrong
  missing        the system returned nothing but the receipt has a value
  format         the value is right but written differently: for company and address the
                 fuzzy ratio to gold is at least 90; for a date the system's text did not
                 parse to the gold date but contains the same digits
  ocr_misread    the predicted value is in the Tesseract text and is close to gold
                 (ratio >= 70 for text fields; one character edit for a total, at most
                 two for an ISO date), i.e. the system copied what the OCR mis-read
  wrong_pick     the predicted value is printed on the receipt (it is in the annotated
                 transcript) but it is a different item from the one asked for
  hallucinated   the predicted value is not printed anywhere on the receipt: not in the
                 annotated transcript and, for OCR-fed systems, not in the OCR text either
  misread        what remains: close to gold but not traceable to the OCR text (the vision
                 model, or an LLM that "corrected" OCR text into a different wrong value)

"Printed on the receipt" is judged against the annotated transcript that ships with
SROIE, not against any system's OCR, so the hallucination check does not depend on the
OCR quality of the system being judged.

The automatic tags are a first pass. For each system 20 failing receipts are drawn
(seed 7) and every wrong field in them is read by eye; the reviewed tags are in
results/error_review.csv. Reading adds two causes the automatic pass cannot see:
  boundary       the right item with extra or missing text (a registration number
                 appended to the company, a phone number on the address)
  label_noise    the prediction matches the printed receipt and the gold label does not
Hallucinations are reviewed on the whole test set rather than the sample: every field the
automatic pass tags as hallucinated for an LLM system goes into
results/hallucination_review.csv and is read by eye.

Neither review sheet is overwritten once it exists. When every row of
results/error_review.csv has a reviewed tag, the counts are written to
results/error_counts_reviewed.csv.

Text in the CSV files is written with non-ASCII characters escaped (\\u2014), as in
the JSONL prediction files.

Usage:
  python -m receipts.errors
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from rapidfuzz.distance import Levenshtein
from rapidfuzz.fuzz import partial_ratio, ratio

from .data import RESULTS, gold_text, load_split
from .evaluate import load_predictions
from .normalize import FIELDS, norm_date, norm_total, normalise
from .ocr import cache_path
from .systems import SYSTEMS

OCR_FED = {"rules", "text_7b", "text_14b", "hybrid"}
AMOUNT_TOKEN = re.compile(r"\d[\d,]*\.\d{1,2}|\d+")
REVIEW_SEED = 7
REVIEW_N = 20
LLM_SYSTEMS = ("text_7b", "text_14b", "vision_7b")
REVIEWED_ORDER = ["ocr_misread", "misread", "boundary", "wrong_pick", "format", "missing",
                  "hallucinated", "label_noise"]


def _write(df: pd.DataFrame, path, **kw) -> None:
    df.to_csv(path, encoding="ascii", errors="backslashreplace", **kw)


def reviewed_counts(rev: pd.DataFrame) -> pd.DataFrame:
    c = rev.pivot_table(index="reviewed_tag", columns="system", values="key", aggfunc="count", fill_value=0)
    c = c.reindex([o for o in REVIEWED_ORDER if o in c.index])
    c = c[[s for s in SYSTEMS if s in c.columns]]
    c.loc["wrong fields reviewed"] = c.sum()
    c.loc["receipts reviewed"] = rev.groupby("system")["key"].nunique()[c.columns]
    c.index.name = "cause"
    return c


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s.upper()).strip()


def _amounts(text: str) -> set[str]:
    return {norm_total(t) for t in AMOUNT_TOKEN.findall(text.replace(" ", ""))} | {
        norm_total(t) for t in AMOUNT_TOKEN.findall(text)
    }


def _dates(text: str) -> set[str]:
    out = set()
    for ln in text.splitlines():
        d = norm_date(ln)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            out.add(d)
    return out


def appears_in(field: str, pred_norm: str, text: str) -> bool:
    if not pred_norm:
        return False
    if field == "total":
        return pred_norm in _amounts(text)
    if field == "date":
        return pred_norm in _dates(text) or pred_norm in _flat(text)
    return partial_ratio(pred_norm, _flat(text)) >= 90


def _close(field: str, pred: str, gold: str) -> bool:
    if field in ("company", "address"):
        return ratio(pred, gold) >= 70
    limit = 1 if field == "total" else 2
    return 0 < Levenshtein.distance(pred, gold) <= limit


def tag(field: str, system: str, raw_pred: str, pred: str, gold: str, gold_txt: str, ocr_txt: str,
        parse_failed: bool) -> str:
    if parse_failed:
        return "parse_failure"
    if not pred:
        return "missing"
    if field in ("company", "address") and ratio(pred, gold) >= 90:
        return "format"
    if field == "date" and re.sub(r"\D", "", raw_pred) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pred):
        if sorted(re.sub(r"\D", "", raw_pred)) == sorted(re.sub(r"\D", "", gold)):
            return "format"
    if system in OCR_FED and appears_in(field, pred, ocr_txt) and _close(field, pred, gold):
        return "ocr_misread"
    if appears_in(field, pred, gold_txt):
        return "wrong_pick"
    if system in OCR_FED and appears_in(field, pred, ocr_txt):
        # in the OCR text but nowhere in the true transcript: an OCR artefact the system copied
        return "ocr_misread"
    if _close(field, pred, gold):
        return "misread"
    return "hallucinated"


def main() -> None:
    test = load_split("test")
    by_key = {r["key"]: r for r in test}
    rows = []
    for s in SYSTEMS:
        preds = load_predictions("test", "clean", s)
        if preds is None:
            continue
        for k, p in preds.items():
            rec = by_key[k]
            gtxt = gold_text(rec)
            cp = cache_path("test", k, "clean")
            otxt = pd.read_json(cp, typ="series")["text"] if cp.exists() else ""
            failed = p.get("parse_error") is not None
            for f in FIELDS:
                g = normalise(f, rec["entities"][f])
                pr = normalise(f, p["fields"].get(f, ""))
                if pr == g and not failed:
                    continue
                rows.append({"system": s, "key": k, "field": f, "gold": g, "pred": pr,
                             "raw_pred": p["fields"].get(f, ""),
                             "auto_tag": tag(f, s, p["fields"].get(f, ""), pr, g, gtxt, otxt, failed)})
    df = pd.DataFrame(rows)
    RESULTS.mkdir(exist_ok=True)
    _write(df, RESULTS / "error_tags_auto.csv", index=False)
    counts = df.pivot_table(index="auto_tag", columns="system", values="key", aggfunc="count", fill_value=0)
    _write(counts, RESULTS / "error_counts_auto.csv")
    print(counts.to_string())

    review_path = RESULTS / "error_review.csv"
    if review_path.exists():
        print(f"{review_path.name} exists, not overwriting the reviewed sheet")
    else:
        rng = np.random.default_rng(REVIEW_SEED)
        sample = []
        for s, g in df.groupby("system"):
            keys = sorted(g["key"].unique())
            pick = set(rng.choice(keys, size=min(REVIEW_N, len(keys)), replace=False))
            sample.append(g[g["key"].isin(pick)])
        rev = pd.concat(sample).assign(reviewed_tag="", note="")
        _write(rev, review_path, index=False)
        print(f"wrote {len(rev)} wrong fields from {REVIEW_N} receipts per system to {review_path.name}")

    hal_path = RESULTS / "hallucination_review.csv"
    if hal_path.exists():
        print(f"{hal_path.name} exists, not overwriting the reviewed sheet")
    else:
        hal = df[(df.auto_tag == "hallucinated") & df.system.isin(LLM_SYSTEMS)].assign(reviewed_tag="", note="")
        _write(hal, hal_path, index=False)
        print(f"wrote {len(hal)} flagged fields to {hal_path.name}")

    rev = pd.read_csv(review_path, dtype=str, keep_default_na=False)
    if (rev["reviewed_tag"] != "").all():
        _write(reviewed_counts(rev), RESULTS / "error_counts_reviewed.csv")
        print("wrote error_counts_reviewed.csv")


if __name__ == "__main__":
    main()
