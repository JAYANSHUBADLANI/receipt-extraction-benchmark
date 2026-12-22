import pytest

from receipts.normalize import norm_address, norm_company, norm_date, norm_total, normalise_record


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("25/03/2018", "2018-03-25"),
        ("25-03-18", "2018-03-25"),
        ("25.03.2018", "2018-03-25"),
        ("Date: 05/01/2017 10:32", "2017-01-05"),
        ("2018-03-25", "2018-03-25"),
        ("25 MAR 2018", "2018-03-25"),
        ("25-Mar-18", "2018-03-25"),
        ("25MAR2018", "2018-03-25"),
        ("Mar 25, 2018", "2018-03-25"),
        ("12 SEPT 2017", "2017-09-12"),
        ("", ""),
        (None, ""),
        ("not a date", "NOT A DATE"),
        ("31/02/2018", "31/02/2018"),
    ],
)
def test_norm_date(raw, expected):
    assert norm_date(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("31.00", "31.00"),
        ("RM 31.00", "31.00"),
        ("RM31", "31.00"),
        ("1,234.5", "1234.50"),
        ("12,50", "12.50"),
        ("$ 9.9", "9.90"),
        ("TOTAL 7.00", "7.00"),
        ("", ""),
        (None, ""),
        ("abc", ""),
    ],
)
def test_norm_total(raw, expected):
    assert norm_total(raw) == expected


def test_norm_company_and_address():
    assert norm_company("  abc  ho trading ") == "ABC HO TRADING"
    assert norm_company("Syarikat  Perniagaan Gin Kee.") == "SYARIKAT PERNIAGAAN GIN KEE"
    assert norm_company("A &amp; B SDN BHD") == "A & B SDN BHD"
    assert norm_address("NO.2&4 , JALAN HARMONI 3/2,\nTAMAN DESA") == "NO.2&4,JALAN HARMONI 3/2,TAMAN DESA"
    # spacing after punctuation is not a difference
    assert norm_address("81200 JOHOR BAHRU, JOHOR") == norm_address("81200 JOHOR BAHRU,JOHOR")
    assert norm_address(None) == ""


def test_normalise_record_fills_missing_fields():
    out = normalise_record({"company": "x", "total": "RM 3"})
    assert out == {"company": "X", "date": "", "address": "", "total": "3.00"}
