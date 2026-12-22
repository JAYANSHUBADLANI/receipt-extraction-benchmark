"""Hand-written extraction rules over Tesseract text.

Developed only on the training split (scripts/rules_dev.py prints the train scores and
failures used while writing them). Each extractor takes the OCR text and returns the raw
string it picked, or "" when it finds nothing. Normalisation happens later, in the same
way for every system.
"""

from __future__ import annotations

import re

AMOUNT = r"(?:RM\s*)?(\d{1,3}(?:,\d{3})+\.\s?\d{2}|\d+[.,]\s?\d{2})(?!\d)"
AMOUNT_RE = re.compile(AMOUNT)

DATE_PATTERNS = [
    re.compile(r"\b\d{1,2}\s?[/\-.]\s?\d{1,2}\s?[/\-.]\s?(?:\d{4}|\d{2})\b"),
    re.compile(r"\b\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}\b"),
    re.compile(
        r"\b\d{1,2}\s?[\-/ ]?\s?(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC)[A-Z]*\.?"
        r"\s?[\-/, ]?\s?(?:\d{4}|\d{2})\b",
        re.I,
    ),
    re.compile(
        r"\b(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC)[A-Z]*\.?\s?\d{1,2},?\s?\d{4}\b",
        re.I,
    ),
]

COMPANY_MARKERS = re.compile(
    r"\b(SDN\.?\s*BHD|S/B|BHD|BERHAD|ENTERPRISE|ENTERPRISES|TRADING|PLT|RESTAURANT|RESTORAN|"
    r"HARDWARE|STATIONERY|STATIONARY|MART|MARKET|SUPERMARKET|STORE|STORES|BOOKSTORE|"
    r"COMPANY|CO\.|HOLDINGS|INDUSTRIES|ELECTRICAL|PHARMACY|BAKERY|CAFE|KEDAI|"
    r"PERNIAGAAN|SYARIKAT|TRADERS|MACHINERY|CORPORATION|LIMITED|LTD)\b",
    re.I,
)
NOISE_LINE = re.compile(
    r"^(TAX\s*INVOICE|INVOICE|RECEIPT|OFFICIAL RECEIPT|CASH\s*(SALES|BILL)?|SIMPLIFIED|WELCOME|"
    r"THANK\s*YOU|COPY|ORIGINAL)\b",
    re.I,
)
ADDRESS_STOP = re.compile(
    r"\b(TEL|PHONE|FAX|H/P|HP|GST|SST|REG|CO\.?\s*NO|COMPANY\s*NO|ROC|INVOICE|RECEIPT|DATE|"
    r"CASHIER|DOC|BILL|E-?MAIL|WEBSITE|WWW|TAX|TABLE|FORMERLY|KNOWN)\b",
    re.I,
)
ADDRESS_HINT = re.compile(
    r"\b(JALAN|JLN|TAMAN|TMN|LOT|NO\.?|LORONG|PERSIARAN|BANDAR|KAWASAN|KG|KAMPUNG|BATU|"
    r"SELANGOR|JOHOR|KUALA|LUMPUR|PETALING|JAYA|SHAH ALAM|KLANG|PUCHONG|SEREMBAN|MELAKA|"
    r"PENANG|PERAK|PAHANG|KEDAH|NEGERI|SEMBILAN|SUBANG|CHERAS|KEPONG|AMPANG|BLOCK|BLK|"
    r"FLOOR|WISMA|PLAZA|MALL|INDUSTRIAL|PARK|CENTRE|CENTER|ROAD|STREET|SECTION|SEKSYEN|"
    r"BUKIT|ULU|SG|SUNGAI|SRI|SERI)\b|\b\d{5}\b",
    re.I,
)

# Ordered from most to least specific: the first family that yields an amount wins.
TOTAL_KEYS = [
    re.compile(r"(ROUND\W*\w{0,4}\W*(TOTAL|AMT|AMOUNT)|TOTAL\W*(ROUND(ED|ING)?|AFTER\s*ROUND))", re.I),
    re.compile(r"(GRAND\s*TOTAL|NETT?\s*TOTAL|TOTAL\s*(AMOUNT|AMT|PAYABLE|DUE|SALES?|INCL))", re.I),
    re.compile(r"(?<!SUB)(?<!SUB-)(?<!SUB )\bTOTAL\b(?!\s*(QTY|QUANTITY|ITEM|ITEMS|GST|TAX|SST|DISCOUNT|SAVING|EXCL))", re.I),
    re.compile(r"\b(AMOUNT\s*DUE|AMT\s*DUE|NET\s*AMOUNT|PAYMENT)\b", re.I),
]


def _lines(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]


def _letters(s: str) -> int:
    return sum(c.isalpha() for c in s)


SUFFIX_ONLY = re.compile(r"[\(\)\s\w]{0,6}\)?\s*(S[DO0]N\.?\s*BHD\.?|BHD\.?|S/B)\)?\.?", re.I)
ADDRESS_START = re.compile(r"^(NO\b|NO\.|LOT\b|JALAN\b|JLN\b|\d+[,\-]|\d+\s+JALAN)", re.I)


def _is_address_like(ln: str) -> bool:
    return bool(ADDRESS_START.search(ln) or re.search(r"\b\d{5}\b", ln))


def extract_company(text: str) -> str:
    lines = _lines(text)[:10]
    for i, ln in enumerate(lines):
        if not COMPANY_MARKERS.search(ln) or _is_address_like(ln):
            continue
        if SUFFIX_ONLY.fullmatch(ln) and i == 0:
            continue
        name = ln
        # a name broken over two lines: "XYZ HARDWARE" / "(M) SDN BHD", or a short tail
        if (SUFFIX_ONLY.fullmatch(ln) or ln.startswith(")") or _letters(ln) < 6) and i > 0:
            name = f"{lines[i - 1]} {ln}"
        elif i + 1 < len(lines) and (name.endswith("&") or SUFFIX_ONLY.fullmatch(lines[i + 1])
                                     or lines[i + 1].startswith("(") and "BHD" in lines[i + 1].upper()):
            name = f"{name} {lines[i + 1]}"
        return name
    for ln in lines:
        if NOISE_LINE.search(ln) or _letters(ln) < 3 or _is_address_like(ln):
            continue
        if _letters(ln) / max(len(ln), 1) < 0.5:
            continue
        return ln
    return ""


def extract_address(text: str) -> str:
    lines = _lines(text)[:20]
    company = extract_company(text)
    start = 0
    for i, ln in enumerate(lines):
        if company and (ln == company or company.endswith(ln)):
            start = i + 1
            break
    picked: list[str] = []
    for ln in lines[start:]:
        if ADDRESS_STOP.search(ln):
            if picked:
                break
            continue
        # company registration numbers often sit on their own line under the name
        if not picked and re.fullmatch(r"[\(\[]?[\w\s\-]*\d{3,}[\w\-]*[\)\]]?", ln) and not ADDRESS_HINT.search(ln):
            continue
        if ADDRESS_HINT.search(ln) or picked:
            if picked and not ADDRESS_HINT.search(ln) and len(picked) >= 2:
                break
            picked.append(ln)
            if len(picked) >= 5:
                break
    return " ".join(picked)


def _plausible(raw: str) -> bool:
    """A date that parses and falls in 2010-2030 (training receipts are 2016-2019)."""
    from .normalize import norm_date

    d = norm_date(raw)
    return bool(re.fullmatch(r"20[123]\d-\d{2}-\d{2}", d))


def extract_date(text: str) -> str:
    lines = _lines(text)
    dated = [ln for ln in lines if re.search(r"\bDATE\b|\bTARIKH\b", ln, re.I)]
    first = ""
    for group in (dated, lines):
        for ln in group:
            for pat in DATE_PATTERNS:
                for m in pat.finditer(ln):
                    if _plausible(m.group(0)):
                        return m.group(0)
                    first = first or m.group(0)
    return first


def _amount_on(line: str) -> str | None:
    """The last money amount on a line, ignoring zero amounts (rounding adjustments)."""
    found = [a for a in AMOUNT_RE.findall(line) if re.sub(r"[^\d]", "", a).strip("0")]
    return found[-1] if found else None


def extract_total(text: str) -> str:
    lines = _lines(text)
    for key in TOTAL_KEYS:
        for i, ln in enumerate(lines):
            if key.search(ln):
                amt = _amount_on(ln)
                if amt is None and i + 1 < len(lines):
                    nxt = lines[i + 1]
                    if re.fullmatch(r"[A-Z:\s]*(RM)?\s*[\d.,]+", nxt, re.I):
                        amt = _amount_on(nxt)
                if amt is not None:
                    return amt
    return ""


def extract(text: str) -> dict[str, str]:
    return {
        "company": extract_company(text),
        "date": extract_date(text),
        "address": extract_address(text),
        "total": extract_total(text),
    }
