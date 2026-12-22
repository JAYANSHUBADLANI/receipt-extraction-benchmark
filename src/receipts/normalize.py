"""Field normalisation applied identically to gold labels and to every system's output.

Rules:
  company, address: upper case, '&amp;' decoded, whitespace collapsed, spaces removed
                    on both sides of ',' '.' ';' ':' (so "BAHRU, JOHOR" and "BAHRU,JOHOR"
                    are the same) and trailing punctuation stripped.
  date:             parsed day-first (the receipts are Malaysian) and written as ISO
                    YYYY-MM-DD. Two-digit years map to 20YY. Unparseable dates are kept
                    as their cleaned text, so they can only match an identical string.
  total:            currency words and symbols dropped, thousands separators removed,
                    written with exactly two decimals. Unparseable values become "".
"""

from __future__ import annotations

import re
from datetime import date

MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
FIELDS = ("company", "date", "address", "total")


def _clean_text(s: str | None) -> str:
    if s is None:
        return ""
    s = str(s).replace("&amp;", "&").upper()
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*([,.;:])\s*", r"\1", s)
    s = s.strip(" ,.;:")
    return s


def norm_company(s: str | None) -> str:
    return _clean_text(s)


def norm_address(s: str | None) -> str:
    return _clean_text(s)


def _year(y: str) -> int:
    v = int(y)
    return 2000 + v if len(y) == 2 else v


def _safe_date(y: int, m: int, d: int) -> str | None:
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def norm_date(s: str | None) -> str:
    if s is None:
        return ""
    t = re.sub(r"\s+", " ", str(s).upper()).strip()
    if not t:
        return ""
    # ISO first: 2018-03-25
    m = re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", t)
    if m:
        r = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if r:
            return r
    # numeric day-first: 25/03/2018, 25-03-18, 25.03.2018
    m = re.search(r"\b(\d{1,2})\s?[-/.]\s?(\d{1,2})\s?[-/.]\s?(\d{4}|\d{2})\b", t)
    if m:
        r = _safe_date(_year(m.group(3)), int(m.group(2)), int(m.group(1)))
        if r:
            return r
    mon = "|".join(sorted(MONTHS, key=len, reverse=True))
    # 25 MAR 2018, 25-MAR-18, 25MAR2018
    m = re.search(rf"\b(\d{{1,2}})\s?[-/ ]?\s?({mon})[A-Z]*\.?\s?[-/, ]?\s?(\d{{4}}|\d{{2}})\b", t)
    if m:
        r = _safe_date(_year(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
        if r:
            return r
    # MAR 25, 2018
    m = re.search(rf"\b({mon})[A-Z]*\.?\s?(\d{{1,2}}),?\s?(\d{{4}})\b", t)
    if m:
        r = _safe_date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
        if r:
            return r
    return t


def norm_total(s: str | None) -> str:
    if s is None:
        return ""
    t = str(s).upper().replace("RM", "").replace("MYR", "").replace("$", "")
    t = re.sub(r"\s+", "", t)
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+", t)
    if not m:
        return ""
    num = m.group(0)
    # a comma followed by exactly two digits at the end is a decimal comma
    if re.fullmatch(r"-?\d+,\d{2}", num):
        num = num.replace(",", ".")
    num = num.replace(",", "")
    try:
        return f"{float(num):.2f}"
    except ValueError:
        return ""


NORMALISERS = {
    "company": norm_company,
    "date": norm_date,
    "address": norm_address,
    "total": norm_total,
}


def normalise(field: str, value: str | None) -> str:
    return NORMALISERS[field](value)


def normalise_record(rec: dict) -> dict:
    return {f: normalise(f, rec.get(f)) for f in FIELDS}
