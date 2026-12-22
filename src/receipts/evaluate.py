"""Score predictions against the gold labels and write the results tables.

Definitions:
  field accuracy     share of (receipt, field) pairs that match exactly after normalisation,
                     reported per field and averaged over the four fields.
  receipt accuracy   share of receipts with all four fields exactly right.
  fuzzy accuracy     company and address only: rapidfuzz ratio >= 90 (see metrics.py).
  parse failures     LLM replies that did not parse into the schema; every field of such a
                     receipt is scored wrong.

Each headline number has a 95% percentile bootstrap interval over receipts (2,000
resamples, seed 0). Each pair of systems gets an exact McNemar test on per-receipt
correctness: once for each field and once for all four fields together.

Usage:
  python -m receipts.evaluate
"""

from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd

from .data import RESULTS, load_split
from .degrade import CONDITIONS, robustness_subset
from .metrics import FUZZY_FIELDS, FUZZY_THRESHOLD, bootstrap_ci, bootstrap_diff_ci, fuzzy, mcnemar
from .normalize import FIELDS, normalise_record
from .systems import SYSTEMS, predictions_path


def load_predictions(split: str, condition: str, system: str) -> dict[str, dict] | None:
    p = predictions_path(split, condition, system)
    if not p.exists():
        return None
    with open(p) as f:
        return {r["key"]: r for r in map(json.loads, f)}


def score_table(gold: dict[str, dict], preds: dict[str, dict], keys: list[str]) -> pd.DataFrame:
    """One row per receipt: exact hit per field, fuzzy hit for fuzzy fields, parse flag."""
    rows = []
    for k in keys:
        g = normalise_record(gold[k])
        p = preds[k]
        pn = normalise_record(p["fields"])
        failed = p.get("parse_error") is not None
        row = {"key": k, "parse_failure": failed, "seconds": p["seconds"]}
        for f in FIELDS:
            row[f] = (not failed) and pn[f] == g[f]
        for f in FUZZY_FIELDS:
            row[f"{f}_fuzzy"] = (not failed) and fuzzy(pn[f], g[f])
        row["all"] = all(row[f] for f in FIELDS)
        row["field_mean"] = float(np.mean([row[f] for f in FIELDS]))
        rows.append(row)
    return pd.DataFrame(rows)


def _ci_row(system: str, metric: str, values) -> dict:
    m, lo, hi = bootstrap_ci(np.asarray(values, dtype=float))
    return {"system": system, "metric": metric, "value": m, "ci_low": lo, "ci_high": hi}


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    test = load_split("test")
    gold = {r["key"]: r["entities"] for r in test}
    keys = sorted(gold)

    # ---- clean test set -------------------------------------------------------
    tables: dict[str, pd.DataFrame] = {}
    for s in SYSTEMS:
        preds = load_predictions("test", "clean", s)
        if preds is None:
            continue
        missing = [k for k in keys if k not in preds]
        if missing:
            raise SystemExit(f"{s}: {len(missing)} test receipts have no prediction")
        tables[s] = score_table(gold, preds, keys)

    metric_rows = []
    for s, t in tables.items():
        metric_rows.append(_ci_row(s, "field_accuracy", t["field_mean"]))
        metric_rows.append(_ci_row(s, "receipt_accuracy", t["all"]))
        for f in FIELDS:
            metric_rows.append(_ci_row(s, f"{f}_exact", t[f]))
        for f in FUZZY_FIELDS:
            metric_rows.append(_ci_row(s, f"{f}_fuzzy{int(FUZZY_THRESHOLD)}", t[f"{f}_fuzzy"]))
        metric_rows.append({"system": s, "metric": "parse_failures", "value": int(t["parse_failure"].sum()),
                            "ci_low": None, "ci_high": None})
        metric_rows.append({"system": s, "metric": "seconds_per_receipt", "value": float(t["seconds"].mean()),
                            "ci_low": None, "ci_high": None})
    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(RESULTS / "metrics_clean.csv", index=False, float_format="%.6f")

    pair_rows = []
    for a, b in itertools.combinations(tables, 2):
        for col in ("all",) + FIELDS:
            r = mcnemar(tables[a][col].to_numpy(), tables[b][col].to_numpy())
            d, lo, hi = bootstrap_diff_ci(tables[a][col].to_numpy(), tables[b][col].to_numpy())
            pair_rows.append({"system_a": a, "system_b": b, "outcome": col,
                              "acc_a": tables[a][col].mean(), "acc_b": tables[b][col].mean(),
                              "diff": d, "diff_ci_low": lo, "diff_ci_high": hi,
                              "only_a_right": r["only_a"], "only_b_right": r["only_b"],
                              "mcnemar_p": r["p_value"]})
    pd.DataFrame(pair_rows).to_csv(RESULTS / "paired_tests_clean.csv", index=False, float_format="%.6g")

    per_receipt = pd.concat([t.assign(system=s) for s, t in tables.items()])
    per_receipt.to_csv(RESULTS / "per_receipt_clean.csv", index=False)

    # ---- robustness on the fixed subset --------------------------------------
    subset = robustness_subset(keys)
    rob_rows = []
    for s, t_clean in tables.items():
        base = t_clean.set_index("key").loc[subset]
        rob_rows.append({"system": s, "condition": "clean", "n": len(subset),
                         "field_accuracy": base["field_mean"].mean(),
                         "receipt_accuracy": base["all"].mean(),
                         "drop": 0.0, "drop_ci_low": 0.0, "drop_ci_high": 0.0,
                         "receipt_drop": 0.0, "parse_failures": int(base["parse_failure"].sum())})
        for c in CONDITIONS:
            preds = load_predictions("test", c, s)
            if preds is None or any(k not in preds for k in subset):
                continue
            t = score_table(gold, preds, subset).set_index("key").loc[subset]
            d, lo, hi = bootstrap_diff_ci(base["field_mean"].to_numpy(), t["field_mean"].to_numpy())
            rob_rows.append({"system": s, "condition": c, "n": len(subset),
                             "field_accuracy": t["field_mean"].mean(),
                             "receipt_accuracy": t["all"].mean(),
                             "drop": d, "drop_ci_low": lo, "drop_ci_high": hi,
                             "receipt_drop": base["all"].mean() - t["all"].mean(),
                             "parse_failures": int(t["parse_failure"].sum())})
            per_field = {f"{f}_exact": t[f].mean() for f in FIELDS}
            rob_rows[-1].update(per_field)
    pd.DataFrame(rob_rows).to_csv(RESULTS / "robustness.csv", index=False, float_format="%.6f")
    print(metrics.pivot(index="metric", columns="system", values="value").round(3).to_string())


if __name__ == "__main__":
    main()
