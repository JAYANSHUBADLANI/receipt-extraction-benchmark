import numpy as np
import pytest
from PIL import Image

from receipts.degrade import CONDITIONS, apply, robustness_subset
from receipts.errors import appears_in, tag
from receipts.evaluate import score_table


def test_robustness_subset_is_fixed_and_sorted():
    keys = [f"K{i:03d}" for i in range(361)]
    a = robustness_subset(keys)
    b = robustness_subset(list(reversed(keys)))
    assert a == b == sorted(a)
    assert len(a) == 100 and len(set(a)) == 100
    assert robustness_subset(keys[:50]) == keys[:50]


@pytest.mark.parametrize("condition", CONDITIONS)
def test_degradations_are_deterministic(condition):
    rng = np.random.default_rng(0)
    img = Image.fromarray(rng.integers(0, 255, (60, 40, 3), dtype=np.uint8))
    a, b = apply(img, condition), apply(img, condition)
    assert np.array_equal(np.asarray(a), np.asarray(b))


def test_rotation_expands_canvas_and_blur_keeps_size():
    img = Image.new("RGB", (40, 100), "white")
    assert apply(img, "rot_10").size[0] > 40
    assert apply(img, "blur_2").size == (40, 100)


def test_score_table_by_hand():
    gold = {"r1": {"company": "ABC SDN BHD", "date": "01/02/2018", "address": "JALAN 1", "total": "3.00"},
            "r2": {"company": "XYZ", "date": "05/06/2018", "address": "LOT 5", "total": "10.00"}}
    preds = {
        # r1: company has a spacing difference (exact after normalisation), total written RM 3
        "r1": {"fields": {"company": "abc  sdn bhd", "date": "2018-02-01", "address": "JALAN 2", "total": "RM 3"},
               "parse_error": None, "seconds": 1.0},
        # r2: a parse failure is wrong on every field even though the fields are blank
        "r2": {"fields": {"company": "", "date": "", "address": "", "total": ""},
               "parse_error": "not_json", "seconds": 2.0},
    }
    t = score_table(gold, preds, ["r1", "r2"]).set_index("key")
    assert t.loc["r1", ["company", "date", "address", "total"]].tolist() == [True, True, False, True]
    assert t.loc["r1", "field_mean"] == 0.75
    assert not t.loc["r1", "all"]
    assert not t.loc["r1", "address_fuzzy"]  # "JALAN 2" vs "JALAN 1": ratio 85.7 < 90
    assert t.loc["r2", "field_mean"] == 0.0 and t.loc["r2", "parse_failure"]


def test_appears_in_and_tags():
    receipt = "ABC TRADING\nDATE 01/02/2018\nSUBTOTAL 9.00\nTOTAL 10.00\n"
    assert appears_in("total", "9.00", receipt)
    assert not appears_in("total", "99.00", receipt)
    assert appears_in("date", "2018-02-01", receipt)
    # a printed subtotal picked as the total is a wrong pick, not a hallucination
    assert tag("total", "vision_7b", "9.00", "9.00", "10.00", receipt, "", False) == "wrong_pick"
    assert tag("total", "vision_7b", "55.00", "55.00", "10.00", receipt, "", False) == "hallucinated"
    assert tag("total", "vision_7b", "", "", "10.00", receipt, "", False) == "missing"
    # copied from an OCR misread: close to gold and present in the OCR text
    assert tag("total", "rules", "10.80", "10.80", "10.00", receipt, "TOTAL 10.80", False) == "ocr_misread"


def test_reviewed_counts_by_hand():
    import pandas as pd

    from receipts.errors import reviewed_counts

    rev = pd.DataFrame({
        "system": ["rules", "rules", "rules", "vision_7b"],
        "key": ["a", "a", "b", "c"],
        "reviewed_tag": ["ocr_misread", "missing", "ocr_misread", "misread"],
    })
    c = reviewed_counts(rev)
    assert list(c.columns) == ["rules", "vision_7b"]
    assert c.loc["ocr_misread", "rules"] == 2 and c.loc["misread", "vision_7b"] == 1
    assert c.loc["wrong fields reviewed"].tolist() == [3, 1]
    assert c.loc["receipts reviewed"].tolist() == [2, 1]
