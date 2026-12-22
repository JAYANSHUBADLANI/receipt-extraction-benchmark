"""Local LLM clients (Ollama) and the fixed extraction prompt.

Every call uses temperature 0 and a fixed seed, and asks Ollama for JSON constrained to
the field schema. A reply that does not parse into the schema is recorded as a parse
failure and scored as wrong on every field. Nothing is retried.
"""

from __future__ import annotations

import base64
import io
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import requests
from PIL import Image

from .normalize import FIELDS

OLLAMA_URL = "http://localhost:11434"

SCHEMA = {
    "type": "object",
    "properties": {f: {"type": "string"} for f in FIELDS},
    "required": list(FIELDS),
}

INSTRUCTIONS = """Extract four fields from this receipt and return them as JSON with the keys company, date, address and total.
- company: the name of the business that issued the receipt, exactly as printed.
- date: the date of the transaction, exactly as printed.
- address: the address of the business that issued the receipt, exactly as printed, with its lines joined by single spaces.
- total: the final total amount the customer paid (after any rounding), written as plain digits with a decimal point and no currency, for example 12.50.
Copy text from the receipt rather than rephrasing it. If a field is not on the receipt, return an empty string for it."""


def text_prompt(ocr_text: str) -> list[dict]:
    return [
        {
            "role": "user",
            "content": INSTRUCTIONS
            + "\n\nThe receipt was read by OCR and may contain recognition errors. OCR text:\n\"\"\"\n"
            + ocr_text.strip()
            + "\n\"\"\"",
        }
    ]


def vision_prompt(image_b64: str) -> list[dict]:
    return [{"role": "user", "content": INSTRUCTIONS, "images": [image_b64]}]


def encode_image(path: Path, max_side: int | None) -> str:
    img = Image.open(path).convert("RGB")
    if max_side and max(img.size) > max_side:
        scale = max_side / max(img.size)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


class ChatClient(Protocol):
    def chat(self, model: str, messages: list[dict]) -> dict: ...


@dataclass
class OllamaClient:
    url: str = OLLAMA_URL
    num_ctx: int = 8192
    num_predict: int = 512  # longest reply seen in any run is 170 tokens; this only stops runaways
    timeout: float = 600.0

    def chat(self, model: str, messages: list[dict]) -> dict:
        body = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": SCHEMA,
            "keep_alive": "30m",
            "options": {"temperature": 0, "seed": 0, "num_ctx": self.num_ctx, "num_predict": self.num_predict},
        }
        r = requests.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)
        r.raise_for_status()
        j = r.json()
        return {
            "content": j["message"]["content"],
            "prompt_tokens": j.get("prompt_eval_count"),
            "output_tokens": j.get("eval_count"),
        }

    def available_models(self) -> list[str]:
        r = requests.get(f"{self.url}/api/tags", timeout=10)
        r.raise_for_status()
        return [m["name"] for m in r.json()["models"]]


def parse_reply(content: str) -> tuple[dict | None, str | None]:
    """Parse a reply into the four-field schema. Returns (fields, None) or (None, reason)."""
    try:
        obj = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None, "not_json"
    if not isinstance(obj, dict):
        return None, "not_object"
    missing = [f for f in FIELDS if f not in obj]
    if missing:
        return None, "missing:" + ",".join(missing)
    out = {}
    for f in FIELDS:
        v = obj[f]
        if v is None:
            v = ""
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            v = str(v)
        if not isinstance(v, str):
            return None, f"bad_type:{f}"
        out[f] = v
    return out, None


class JsonlCache:
    """Append-only JSONL cache keyed by (system, condition, receipt key)."""

    def __init__(self, path: Path):
        self.path = path
        self.rows: dict[tuple[str, str, str], dict] = {}
        if path.exists():
            with open(path) as f:
                for line in f:
                    if line.strip():
                        row = json.loads(line)
                        self.rows[(row["system"], row["condition"], row["key"])] = row

    def get(self, system: str, condition: str, key: str) -> dict | None:
        return self.rows.get((system, condition, key))

    def put(self, row: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as f:
            f.write(json.dumps(row) + "\n")
        self.rows[(row["system"], row["condition"], row["key"])] = row


def call_and_record(client: ChatClient, model: str, messages: list[dict]) -> dict:
    t0 = time.perf_counter()
    try:
        reply = client.chat(model, messages)
        error = None
    except requests.RequestException as e:
        reply = {"content": "", "prompt_tokens": None, "output_tokens": None}
        error = f"request_error:{type(e).__name__}"
    seconds = time.perf_counter() - t0
    fields, reason = parse_reply(reply["content"]) if error is None else (None, error)
    return {
        "raw": reply["content"],
        "fields": fields,
        "parse_error": reason,
        "seconds": seconds,
        "prompt_tokens": reply["prompt_tokens"],
        "output_tokens": reply["output_tokens"],
    }
