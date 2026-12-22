"""Per-system cost on this machine: seconds per receipt, peak memory, model size.

Peak memory is the peak resident set size of the processes that do the work, sampled
every 0.1 s while the system runs: the tesseract processes for OCR, and every Ollama
process (the server and its model runner) for the LLM systems. The Python driver is
excluded because it is the same for every system. The model is unloaded before each
LLM system is timed, so the load is counted in the peak but the first receipt is
discarded from the seconds-per-receipt figure.

Usage:
  python -m receipts.cost --n 5            # timing sample and runtime projection
"""

from __future__ import annotations

import argparse
import json
import threading
import time

import psutil
import requests

from . import llm
from .data import CACHE, RESULTS, load_split
from .degrade import CONDITIONS, SUBSET_SIZE
from .systems import MODELS, OLLAMA_SYSTEMS_IN_ORDER, predict


class PeakRSS:
    """Samples the summed RSS of matching processes in a background thread."""

    def __init__(self, names: tuple[str, ...], interval: float = 0.1):
        self.names = names
        self.interval = interval
        self.peak = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _sample(self) -> int:
        total = 0
        for p in psutil.process_iter(["name", "cmdline"]):
            try:
                label = (p.info["name"] or "") + " " + " ".join(p.info["cmdline"] or [])
                if any(n in label for n in self.names):
                    total += p.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return total

    def _run(self) -> None:
        while not self._stop.is_set():
            self.peak = max(self.peak, self._sample())
            time.sleep(self.interval)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()


def unload(model: str) -> None:
    requests.post(f"{llm.OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
    time.sleep(2)


def model_size_gb(model: str) -> float:
    r = requests.get(f"{llm.OLLAMA_URL}/api/tags", timeout=10)
    for m in r.json()["models"]:
        if m["name"] == model:
            return m["size"] / 1e9
    return float("nan")


def measure(system: str, keys: list[str]) -> dict:
    """Time a system on keys using a scratch cache, so measurement never feeds results."""
    scratch = llm.JsonlCache(CACHE / "timing_scratch.jsonl.tmp")
    scratch.rows.clear()
    if scratch.path.exists():
        scratch.path.unlink()
    client = llm.OllamaClient()
    names = ("tesseract",) if system == "rules" else ("ollama", "tesseract")
    for m in MODELS.values():
        try:
            unload(m)
        except requests.RequestException:
            pass
    # the OCR cache would hide Tesseract time, so OCR is rerun into a scratch folder
    from . import ocr as ocr_mod

    real_cache_path = ocr_mod.cache_path
    ocr_mod.cache_path = lambda split, key, condition: CACHE / "timing_ocr" / f"{key}.json"
    secs = []
    try:
        with PeakRSS(names) as mem:
            for k in keys:
                t0 = time.perf_counter()
                predict(system, "train", "clean", k, client, scratch)
                secs.append(time.perf_counter() - t0)
    finally:
        ocr_mod.cache_path = real_cache_path
        for p in (CACHE / "timing_ocr").glob("*.json"):
            p.unlink()
    scratch.path.unlink(missing_ok=True)
    steady = secs[1:] if len(secs) > 1 else secs
    return {
        "system": system,
        "n": len(keys),
        "first_receipt_seconds": secs[0],
        "seconds_per_receipt": sum(steady) / len(steady),
        "peak_rss_gb": mem.peak / 1e9,
        "model": MODELS.get(system, "tesseract"),
        "model_size_gb": model_size_gb(MODELS[system]) if system in MODELS else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--systems", nargs="*", default=["rules", *OLLAMA_SYSTEMS_IN_ORDER])
    args = ap.parse_args()
    # timing uses training receipts so that no test receipt is touched before the run
    keys = [r["key"] for r in load_split("train")][: args.n + 1]
    n_test = len(load_split("test"))
    rows = []
    for s in args.systems:
        row = measure(s, keys)
        clean_h = row["seconds_per_receipt"] * n_test / 3600
        rob_h = row["seconds_per_receipt"] * SUBSET_SIZE * len(CONDITIONS) / 3600
        row["projected_clean_hours"] = clean_h
        row["projected_robustness_hours"] = rob_h
        rows.append(row)
        print(json.dumps(row))
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "cost.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
