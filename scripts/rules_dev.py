"""Score the rules on the training split and print failures. Used while writing rules.py.

Usage (from the repository root):
  python scripts/rules_dev.py            # train scores per field
  python scripts/rules_dev.py --show total --n 15
"""

from __future__ import annotations

import argparse

from receipts.data import load_split
from receipts.normalize import FIELDS, normalise_record
from receipts.ocr import ocr
from receipts.rules import extract


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", choices=FIELDS)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    recs = load_split("train")[: args.limit]
    hits = {f: 0 for f in FIELDS}
    shown = 0
    for r in recs:
        text = ocr("train", r["key"])["text"]
        pred = normalise_record(extract(text))
        gold = normalise_record(r["entities"])
        for f in FIELDS:
            hits[f] += pred[f] == gold[f]
        if args.show and pred[args.show] != gold[args.show] and shown < args.n:
            shown += 1
            print(f"--- {r['key']}\n  gold: {gold[args.show]!r}\n  pred: {pred[args.show]!r}")
    print({f: round(hits[f] / len(recs), 3) for f in FIELDS}, "n =", len(recs))


if __name__ == "__main__":
    main()
