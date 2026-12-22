"""LLM systems run against a fake client: no Ollama and no network needed."""

import json

import pytest

from receipts import llm, systems


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, model, messages):
        self.calls.append((model, messages))
        return {"content": self.replies.pop(0), "prompt_tokens": 10, "output_tokens": 5}


GOOD = json.dumps({"company": "ABC", "date": "01/02/2018", "address": "JALAN 1", "total": "3.00"})


@pytest.mark.parametrize(
    "content, ok, reason",
    [
        (GOOD, True, None),
        ("not json", False, "not_json"),
        ("[1, 2]", False, "not_object"),
        (json.dumps({"company": "A"}), False, "missing:date,address,total"),
        (json.dumps({"company": "A", "date": None, "address": "", "total": 3.5}), True, None),
        (json.dumps({"company": ["A"], "date": "", "address": "", "total": ""}), False, "bad_type:company"),
    ],
)
def test_parse_reply(content, ok, reason):
    fields, err = llm.parse_reply(content)
    assert (fields is not None) == ok
    assert err == reason


def test_null_and_number_are_coerced():
    fields, _ = llm.parse_reply(json.dumps({"company": "A", "date": None, "address": "", "total": 3.5}))
    assert fields["date"] == "" and fields["total"] == "3.5"


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """Point OCR and image lookups at fixed values so no files or Tesseract are needed."""
    monkeypatch.setattr(systems, "ocr", lambda split, key, condition: {"text": f"OCR {key}", "seconds": 0.5})
    monkeypatch.setattr(systems.llm, "encode_image", lambda path, max_side: "aW1n")
    monkeypatch.setattr(systems, "image_path", lambda split, key, condition: tmp_path / f"{key}.jpg")
    monkeypatch.setattr(systems, "RESULTS", tmp_path)
    monkeypatch.setattr(systems, "predictions_path",
                        lambda split, condition, system: tmp_path / f"{system}_{condition}.jsonl")
    return tmp_path


def test_text_system_uses_ocr_text_and_caches(isolated):
    client = FakeClient([GOOD])
    cache = llm.JsonlCache(isolated / "cache.jsonl")
    out = systems.run("text_7b", "test", "clean", ["r1"], client=client, cache=cache, verbose=False)
    row = json.loads(out.read_text())
    assert row["fields"]["company"] == "ABC"
    assert row["seconds"] >= 0.5  # OCR time is charged to the text system
    model, messages = client.calls[0]
    assert model == "qwen2.5:7b" and "OCR r1" in messages[0]["content"]
    # second run reads the cache: no further client calls, even with a fresh cache object
    client2 = FakeClient([])
    systems.run("text_7b", "test", "clean", ["r1"], client=client2,
                cache=llm.JsonlCache(isolated / "cache.jsonl"), verbose=False)
    assert client2.calls == []


def test_vision_system_sends_image(isolated):
    client = FakeClient([GOOD])
    cache = llm.JsonlCache(isolated / "cache.jsonl")
    systems.run("vision_7b", "test", "clean", ["r1"], client=client, cache=cache, verbose=False)
    model, messages = client.calls[0]
    assert model == "qwen2.5vl:7b" and messages[0]["images"] == ["aW1n"]


def test_parse_failure_is_recorded_not_retried(isolated):
    client = FakeClient(["oops"])
    cache = llm.JsonlCache(isolated / "cache.jsonl")
    out = systems.run("text_7b", "test", "clean", ["r1"], client=client, cache=cache, verbose=False)
    row = json.loads(out.read_text())
    assert row["parse_error"] == "not_json"
    assert row["fields"] == {"company": "", "date": "", "address": "", "total": ""}
    assert len(client.calls) == 1


def test_hybrid_fills_only_empty_rule_fields(isolated, monkeypatch):
    monkeypatch.setattr(systems.rules, "extract",
                        lambda text: {"company": "RULE CO", "date": "", "address": "RULE ADDR", "total": ""})
    client = FakeClient([GOOD])
    cache = llm.JsonlCache(isolated / "cache.jsonl")
    out = systems.run("hybrid", "test", "clean", ["r1"], client=client, cache=cache, verbose=False)
    row = json.loads(out.read_text())
    assert row["fields"] == {"company": "RULE CO", "date": "01/02/2018", "address": "RULE ADDR", "total": "3.00"}
    assert row["llm_fields"] == ["date", "total"]


def test_hybrid_skips_llm_when_rules_fill_everything(isolated, monkeypatch):
    monkeypatch.setattr(systems.rules, "extract",
                        lambda text: {"company": "A", "date": "B", "address": "C", "total": "1.00"})
    client = FakeClient([])
    cache = llm.JsonlCache(isolated / "cache.jsonl")
    systems.run("hybrid", "test", "clean", ["r1"], client=client, cache=cache, verbose=False)
    assert client.calls == []
