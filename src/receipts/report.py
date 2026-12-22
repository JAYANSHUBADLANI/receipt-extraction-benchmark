"""Write results/summary.md: the tables the README quotes, built only from results/ files.

Usage:
  python -m receipts.report
"""

from __future__ import annotations

import json

import pandas as pd

from .data import RESULTS

ORDER = ["rules", "text_7b", "text_14b", "vision_7b", "hybrid"]
LABEL = {
    "rules": "OCR + rules",
    "text_7b": "OCR + qwen2.5 7B",
    "text_14b": "OCR + qwen2.5 14B",
    "vision_7b": "qwen2.5-VL 7B (image)",
    "hybrid": "Hybrid (rules, then 7B for empty fields)",
}


def pct(v: float) -> str:
    return f"{100 * v:.1f}"


def _systems(df: pd.DataFrame, col: str = "system") -> list[str]:
    return [s for s in ORDER if s in set(df[col])]


def headline_table(m: pd.DataFrame) -> str:
    cols = ["field_accuracy", "receipt_accuracy", "company_exact", "date_exact", "address_exact",
            "total_exact", "company_fuzzy90", "address_fuzzy90"]
    head = "| System | Field acc. | All 4 right | Company | Date | Address | Total | Company fuzzy | Address fuzzy | Parse fails |"
    lines = [head, "|" + "---|" * 10]
    for s in _systems(m):
        sub = m[m.system == s].set_index("metric")
        cells = [f"{pct(sub.loc[c, 'value'])} [{pct(sub.loc[c, 'ci_low'])}, {pct(sub.loc[c, 'ci_high'])}]"
                 for c in cols]
        lines.append(f"| {LABEL[s]} | " + " | ".join(cells) + f" | {int(sub.loc['parse_failures','value'])} |")
    return "\n".join(lines)


def paired_table(p: pd.DataFrame, outcome: str) -> str:
    sub = p[p.outcome == outcome]
    lines = ["| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |",
             "|" + "---|" * 8]
    for r in sub.itertuples():
        lines.append(f"| {LABEL[r.system_a]} | {LABEL[r.system_b]} | {pct(r.acc_a)} | {pct(r.acc_b)} | "
                     f"{pct(r.diff)} [{pct(r.diff_ci_low)}, {pct(r.diff_ci_high)}] | {r.only_a_right} | "
                     f"{r.only_b_right} | {r.mcnemar_p:.2g} |")
    return "\n".join(lines)


def robustness_table(rob: pd.DataFrame) -> str:
    conds = ["clean", "blur_1", "blur_2", "rot_3", "rot_10", "jpeg_10"]
    lines = ["| System | " + " | ".join(conds) + " |", "|" + "---|" * (len(conds) + 1)]
    for s in _systems(rob):
        sub = rob[rob.system == s].set_index("condition")
        cells = []
        for c in conds:
            if c not in sub.index:
                cells.append("n/a")
            elif c == "clean":
                cells.append(pct(sub.loc[c, "field_accuracy"]))
            else:
                r = sub.loc[c]
                cells.append(f"{pct(r.field_accuracy)} (drop {pct(r["drop"])} [{pct(r.drop_ci_low)}, {pct(r.drop_ci_high)}])")
        lines.append(f"| {LABEL[s]} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def cost_table(cost: list[dict], m: pd.DataFrame) -> str:
    lines = ["| System | Seconds per receipt (timing sample) | Seconds per receipt (full clean run) | Peak RSS of worker processes (GB) | Model size (GB) |",
             "|---|---|---|---|---|"]
    by = {c["system"]: c for c in cost}
    for s in _systems(m):
        full = m[(m.system == s) & (m.metric == "seconds_per_receipt")]["value"].iloc[0]
        c = by.get(s)
        sample = f"{c['seconds_per_receipt']:.2f}" if c else "n/a"
        rss = f"{c['peak_rss_gb']:.2f}" if c else "n/a"
        size = f"{c['model_size_gb']:.1f}" if c and c.get("model_size_gb") else "n/a"
        lines.append(f"| {LABEL[s]} | {sample} | {full:.2f} | {rss} | {size} |")
    return "\n".join(lines)


def main() -> None:
    m = pd.read_csv(RESULTS / "metrics_clean.csv")
    p = pd.read_csv(RESULTS / "paired_tests_clean.csv")
    rob = pd.read_csv(RESULTS / "robustness.csv")
    cost = json.loads((RESULTS / "cost.json").read_text()) if (RESULTS / "cost.json").exists() else []
    parts = [
        "# Summary tables",
        "",
        "Written by `python -m receipts.report` from the CSV files in this folder. Percentages, "
        "95% bootstrap intervals in brackets.",
        "",
        "## Clean test set (361 receipts), exact match after normalisation",
        "",
        headline_table(m),
        "",
        "## Paired tests: all four fields right",
        "",
        paired_table(p, "all"),
        "",
    ]
    for f in ("company", "date", "address", "total"):
        parts += [f"## Paired tests: {f}", "", paired_table(p, f), ""]
    parts += ["## Robustness: field accuracy on the 100-receipt subset", "", robustness_table(rob), "",
              "## Cost on this machine", "", cost_table(cost, m), ""]
    err = RESULTS / "error_counts_reviewed.csv"
    if err.exists():
        e = pd.read_csv(err, index_col=0)
        e = e.rename(columns=LABEL)
        parts += ["## Error causes (reviewed sample: 20 failing receipts per system)", "",
                  e.to_markdown(), ""]
    hal = RESULTS / "hallucination_review.csv"
    if hal.exists():
        h = pd.read_csv(hal)
        n = h[h.reviewed_tag == "hallucinated"].groupby("system").size()
        lines = ["| System | Values printed nowhere on the receipt (of 1,444 fields) | Flagged by the automatic check |",
                 "|---|---|---|"]
        for s in ["text_7b", "text_14b", "vision_7b"]:
            lines.append(f"| {LABEL[s]} | {int(n.get(s, 0))} | {int((h.system == s).sum())} |")
        parts += ["## Hallucinations on the full clean test set (every flagged field read by eye)", "",
                  "\n".join(lines), ""]
    (RESULTS / "summary.md").write_text("\n".join(parts))
    print((RESULTS / "summary.md").read_text())


if __name__ == "__main__":
    main()
