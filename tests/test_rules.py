from receipts.rules import extract, extract_address, extract_company, extract_date, extract_total

RECEIPT = """TAN CHAY YEE
ABC HO TRADING
NO.2&4, JALAN HARMONI 3/2,
TAMAN DESA HARMONI,
81100 JOHOR BAHRU JOHOR.
TEL : 07-358 9876
CASH BILL
DATE: 09/01/2019 TIME: 10:32
ITEM QTY AMOUNT
CEMENT 2 30.00
SUB TOTAL 30.00
GST 6% 1.80
TOTAL 31.80
ROUNDING -0.80
CASH 50.00
"""


def test_company_picks_line_with_business_marker():
    assert extract_company(RECEIPT) == "ABC HO TRADING"


def test_company_joins_split_sdn_bhd():
    text = "KEDAI ROTI MAJU\nSDN BHD\n(12345-A)\nJALAN 1\n"
    assert extract_company(text) == "KEDAI ROTI MAJU SDN BHD"


def test_company_falls_back_to_first_wordy_line():
    assert extract_company("TAX INVOICE\n12345\nMIXED VEG HOUSE\n") == "MIXED VEG HOUSE"


def test_address_lines_until_phone():
    assert extract_address(RECEIPT) == "NO.2&4, JALAN HARMONI 3/2, TAMAN DESA HARMONI, 81100 JOHOR BAHRU JOHOR."


def test_date_prefers_date_line():
    text = "INV 12/34/5678\nDATE: 09/01/2019\n"
    assert extract_date(text) == "09/01/2019"
    assert extract_date("printed 25 MAR 2018 thanks") == "25 MAR 2018"
    assert extract_date("no date here") == ""


def test_total_skips_subtotal_and_prefers_rounded():
    assert extract_total(RECEIPT) == "31.80"
    text = "SUB TOTAL 10.03\nTOTAL 10.03\nROUNDED TOTAL 10.05\n"
    assert extract_total(text) == "10.05"
    assert extract_total("TOTAL QTY 3\nNETT TOTAL RM 1,234.50\n") == "1,234.50"


def test_total_on_next_line():
    assert extract_total("GRAND TOTAL\nRM 12.30\n") == "12.30"


def test_extract_returns_all_fields():
    out = extract("")
    assert out == {"company": "", "date": "", "address": "", "total": ""}
