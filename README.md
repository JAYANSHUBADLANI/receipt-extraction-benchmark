# Receipt extraction: OCR plus rules vs OCR plus a text LLM vs a local vision LLM

Scanned receipts have to become structured fields before an accounts payable system can
use them. I built the same four-field extractor (company, date, address, total) three
ways and compared them on the 361 labelled test receipts of SROIE (ICDAR 2019).
Everything runs locally on one laptop.

- **OCR + rules:** Tesseract 5.5.5, then regular expressions and layout rules written on
  the training split only.
- **OCR + text LLM:** the same Tesseract text sent to `qwen2.5:7b` (and `qwen2.5:14b`)
  in Ollama, with a JSON schema.
- **Vision LLM:** the receipt image sent to `qwen2.5vl:7b` in Ollama, with the same
  instructions and schema.
- **Hybrid:** rules first, and the 7B text model only for the fields the rules left
  empty.

## Result

Clean test set, 361 receipts, exact match after normalisation, 95% bootstrap intervals:

| System | Field accuracy | All 4 fields right | Seconds per receipt | Peak memory (GB) |
|---|---|---|---|---|
| OCR + rules | 45.8 [43.1, 48.5] | 6.4 [3.9, 9.1] | 0.61 | 0.05 |
| OCR + qwen2.5 7B | 55.5 [52.5, 58.5] | 11.6 [8.3, 15.2] | 9.01 | 5.13 |
| OCR + qwen2.5 14B | 50.2 [47.6, 52.7] | 2.2 [0.8, 3.9] | 12.82 | 9.58 |
| **qwen2.5-VL 7B (image)** | **91.3 [89.8, 92.8]** | **70.6 [65.9, 75.3]** | 11.10 | 6.86 |
| Hybrid (rules, then 7B for empty fields) | 47.4 [44.5, 50.1] | 6.6 [4.2, 9.4] | 2.75 | n/a |

The three claims I set out to test:

1. **A local vision model extracts the fields more accurately than OCR plus rules.**
   Held, by a wide margin: 91.3 against 45.8 field accuracy. The vision model got all
   four fields right on 234 receipts where the rules did not, and the rules beat it on 2
   (McNemar p = 5e-67).
2. **OCR text plus a text LLM recovers most of that gain at lower cost.** Did not hold.
   The 7B text model closes about a fifth of the gap (9.7 of 45.5 points), and it is
   barely cheaper than the vision model: 9.0 against 11.1 seconds and 5.1 against 6.9 GB.
   The 14B model is slower than both and scores below the 7B.
3. **The vision model degrades less when scan quality drops.** Held. At 10 degrees of
   rotation the OCR-fed systems lose 35 to 41 points of field accuracy, the vision model
   5.5.

The text models are capped by what Tesseract reads. In a reviewed sample of failures,
OCR misreads that the model copied are the largest cause of error for every OCR-fed
system. The vision model never sees that text.

## Per-field results

Clean test set, percent, 95% bootstrap intervals. Fuzzy means a rapidfuzz character
ratio of at least 90 on the normalised strings.

| System | Company | Date | Address | Total | Company fuzzy | Address fuzzy | Parse failures |
|---|---|---|---|---|---|---|---|
| OCR + rules | 30.5 [25.8, 35.2] | 72.3 [67.6, 77.0] | 26.0 [21.6, 30.2] | 54.6 [49.6, 59.8] | 52.1 [47.1, 57.1] | 64.5 [59.8, 69.5] | 0 |
| OCR + qwen2.5 7B | 33.0 [28.3, 38.0] | 72.0 [67.3, 76.7] | 39.9 [34.9, 44.9] | 77.3 [72.6, 81.7] | 50.1 [45.1, 55.1] | 79.2 [75.1, 83.4] | 0 |
| OCR + qwen2.5 14B | 37.7 [32.7, 42.9] | 73.4 [68.7, 77.8] | 12.7 [9.4, 16.3] | 77.0 [72.6, 81.4] | 52.1 [46.8, 57.3] | 75.3 [70.6, 79.5] | 0 |
| qwen2.5-VL 7B (image) | 91.4 [88.4, 94.2] | 98.1 [96.4, 99.4] | 78.7 [74.2, 82.8] | 97.2 [95.6, 98.9] | 94.7 [92.2, 97.0] | 97.8 [96.1, 99.2] | 0 |
| Hybrid | 30.5 [25.8, 35.2] | 72.9 [68.1, 77.6] | 26.0 [21.6, 30.2] | 60.1 [55.1, 65.1] | 52.1 [47.1, 57.1] | 65.4 [60.7, 70.1] | 0 |

The text LLMs help most on the total (77 against 55 for rules), where the job is picking
the right number from a list of numbers. On the date they do no better than the rules, and
on the company field the gain is 2.5 points for the 7B and 7.2 for the 14B. Both fields fail mainly because the OCR
mis-read them, and a text model cannot undo that.

The 14B model's 12.7 on exact address is a formatting effect: it drops the commas from
addresses (`NO 57 JALAN SS 3/29 47300 PETALING JAYA`). On the fuzzy address score it is
at 75.3, close to the 7B.

## Paired tests

McNemar's exact test on per-receipt correctness (all four fields right), with a paired
bootstrap interval on the difference. Per-field tables are in
[results/summary.md](results/summary.md).

| A | B | A - B [95% CI] | Only A right | Only B right | McNemar p |
|---|---|---|---|---|---|
| OCR + rules | OCR + 7B | -5.3 [-8.9, -1.9] | 10 | 29 | 0.0034 |
| OCR + rules | OCR + 14B | 4.2 [1.7, 6.6] | 18 | 3 | 0.0015 |
| OCR + rules | Vision 7B | -64.3 [-69.3, -59.3] | 2 | 234 | 5.1e-67 |
| OCR + rules | Hybrid | -0.3 [-0.8, 0.0] | 0 | 1 | 1 |
| OCR + 7B | OCR + 14B | 9.4 [6.4, 12.7] | 37 | 3 | 1.9e-08 |
| OCR + 7B | Vision 7B | -59.0 [-64.3, -54.0] | 4 | 217 | 5.8e-59 |
| OCR + 7B | Hybrid | 5.0 [1.7, 8.3] | 28 | 10 | 0.0051 |
| OCR + 14B | Vision 7B | -68.4 [-73.4, -63.4] | 1 | 248 | 5.5e-73 |
| OCR + 14B | Hybrid | -4.4 [-6.9, -1.9] | 3 | 19 | 0.00086 |
| Vision 7B | Hybrid | 64.0 [59.0, 69.0] | 233 | 2 | 1e-66 |

Two comparisons are not significant. Rules against the hybrid on all four fields differs
by one receipt. The hybrid only fills empty fields, so it cannot fix a field the rules
filled wrongly. On the date field alone, rules and the 7B text model are a tie (p = 1).

## Robustness

A fixed subset of 100 test receipts (seed 20190601), each degraded five ways: Gaussian
blur of radius 1 and 2, rotation by 3 and 10 degrees (canvas expanded, white fill) and
JPEG quality 10. No system gets deskewing or any other preprocessing. Field accuracy,
with the drop from the same 100 clean receipts and its paired bootstrap interval:

| System | Clean | Blur 1 | Blur 2 | Rotate 3 | Rotate 10 | JPEG 10 |
|---|---|---|---|---|---|---|
| OCR + rules | 43.8 | 47.2 (drop -3.5 [-7.2, 0.0]) | 30.2 (drop 13.5 [7.8, 20.0]) | 35.2 (drop 8.5 [4.5, 12.5]) | 8.5 (drop 35.2 [30.0, 40.2]) | 39.2 (drop 4.5 [1.2, 8.0]) |
| OCR + qwen2.5 7B | 53.8 | 57.2 (drop -3.5 [-7.8, 0.8]) | 39.0 (drop 14.8 [8.2, 21.5]) | 44.0 (drop 9.8 [5.0, 14.2]) | 12.5 (drop 41.2 [36.0, 46.5]) | 48.0 (drop 5.8 [1.8, 9.8]) |
| OCR + qwen2.5 14B | 49.5 | 50.7 (drop -1.2 [-4.5, 2.2]) | 36.2 (drop 13.2 [7.5, 18.8]) | 43.0 (drop 6.5 [2.2, 10.5]) | 12.8 (drop 36.8 [32.5, 41.2]) | 43.5 (drop 6.0 [2.2, 9.8]) |
| qwen2.5-VL 7B (image) | 92.2 | 91.8 (drop 0.5 [-0.8, 2.0]) | 89.5 (drop 2.8 [0.2, 5.8]) | 92.2 (drop 0.0 [-2.5, 2.2]) | 86.8 (drop 5.5 [3.2, 8.0]) | 91.0 (drop 1.2 [-0.2, 3.0]) |
| Hybrid | 45.5 | 49.5 (drop -4.0 [-8.0, -0.2]) | 33.8 (drop 11.8 [5.8, 18.2]) | 37.0 (drop 8.5 [4.2, 12.8]) | 9.5 (drop 36.0 [30.8, 41.0]) | 40.8 (drop 4.8 [1.2, 8.2]) |

Rotation by 10 degrees breaks Tesseract's line finding, and everything downstream of it
fails with it. A light blur slightly helps the OCR-fed systems (negative drops), which I
read as the blur smoothing scanner noise. The vision model's largest drop is 5.5 points.

## Cost on this machine

MacBook Air, Apple M5 (10 cores), 16 GB RAM, macOS 27.2.1, Ollama 0.33.3, all models
Q4_K_M quantised as Ollama ships them.

| System | Seconds per receipt, timing sample | Seconds per receipt, full clean run | Peak memory of worker processes (GB) | Model size (GB) |
|---|---|---|---|---|
| OCR + rules | 0.33 | 0.61 | 0.05 | n/a |
| OCR + qwen2.5 7B | 9.65 | 9.01 | 5.13 | 4.7 |
| OCR + qwen2.5 14B | 18.80 | 12.82 | 9.58 | 9.0 |
| qwen2.5-VL 7B (image) | 9.92 | 11.10 | 6.86 | 6.0 |
| Hybrid | n/a | 2.75 | n/a | n/a |

The timing sample is five training receipts per system after one warm-up receipt, with
nothing else running, and peak resident memory sampled from the Ollama runner and
Tesseract processes. The full-run column is the mean over the 361 test receipts and
includes Tesseract time for the OCR-fed systems. The hybrid calls the 7B model on 90 of
361 receipts. The vision model runs about five times slower when another model shares the
GPU, so every run here was sequential.

## Error analysis

The automatic tagger in [src/receipts/errors.py](src/receipts/errors.py) is a first
pass. For each system I read every wrong field in 20 failing receipts (seed 7) and tagged
it by hand; the tags and a note on each are in
[results/error_review.csv](results/error_review.csv).

| Cause | OCR + rules | OCR + 7B | OCR + 14B | Vision 7B | Hybrid |
|---|---|---|---|---|---|
| OCR misread copied | 28 | 18 | 16 | 0 | 26 |
| Misread by the model | 0 | 3 | 0 | 10 | 0 |
| Right item, wrong span | 1 | 7 | 11 | 1 | 5 |
| Wrong item picked | 11 | 3 | 2 | 2 | 8 |
| Format only | 2 | 2 | 5 | 6 | 0 |
| Missing | 6 | 4 | 5 | 0 | 0 |
| Hallucinated | 0 | 1 | 0 | 0 | 0 |
| Gold label wrong | 0 | 0 | 0 | 2 | 0 |
| Wrong fields in the sample | 48 | 38 | 39 | 21 | 39 |

- **OCR-fed systems** fail mostly on characters Tesseract got wrong (`SON BHD` for
  `SDN BHD`, `2078` for `2018`, `$S7/26` for `SS7/26`). A text model copies them.
- **The text LLMs** add a span problem the rules do not have. They append the company
  registration number (`GARDENIA BAKERIES (KL) SDN BHD (139386 X)`) or the phone number
  to the address. The 14B model does this more often than the 7B.
- **The vision model's** errors are single-character misreads in long addresses and dates
  (`47180` for `47100`, `2015` for `2018`), punctuation differences, and two receipts where
  it gave the brand at the top of the receipt (`BURGER KING`) instead of the operating
  company the label wants. In two of its 21 wrong fields, it matches the receipt and the
  gold label does not.
- **Missing values** from the text models come mostly from receipts where Tesseract
  returned no usable text at all.

**Hallucinations, counted on the full test set.** A value printed nowhere on the receipt
is worse than a wrong pick, so I did not rely on the sample here. I read every field the
automatic check flagged for the three LLM systems (41 fields) against the SROIE
transcript and the OCR text ([results/hallucination_review.csv](results/hallucination_review.csv)).

| System | Values printed nowhere on the receipt (of 1,444 fields) | Flagged automatically |
|---|---|---|
| OCR + qwen2.5 7B | 8 | 18 |
| OCR + qwen2.5 14B | 8 | 22 |
| qwen2.5-VL 7B (image) | 0 | 1 |

Almost all of the text models' invented values are totals: when the OCR garbles the
total line, the model returns a number that is not on the receipt rather than leaving the
field empty. The other flags were OCR noise or extra text that the check could not match
back to the transcript.

## Ways this could be wrong

- **The vision model may have seen SROIE in training.** SROIE has been public since 2019,
  and Qwen's vision models are trained on large document collections. I cannot check
  this. If it happened, claim 1 overstates the gap on unseen receipts. Testing on
  receipts that were never published would settle it.
- **Exact match depends on the normaliser.** I changed one rule after the first scoring,
  so that spacing after a comma no longer counts as a difference (logged with the
  before and after numbers in [PROGRESS.md](PROGRESS.md)). Every system went up by 0.1
  to 1.9 points and no ordering changed. Commas themselves are not removed, which costs
  the 14B model on addresses.
- **Some gold labels are wrong.** Examples: postcode `B1750` for `81750` on
  `X00016469670`, `INTERANTIONAL` on one Unihakka receipt, `SDN` added to AEON's name. A
  system that reads the receipt correctly loses those fields. This hurts the most
  accurate system most.
- **The test set is 361 receipts, not the original 347.** The Hugging Face copy I used
  adds 14 receipts that were missing key labels in the original release, and corrects some
  labels. Numbers are not directly comparable with the 2019 leaderboard.
- **Robustness uses 100 receipts.** The intervals are wider than on the full set, and
  the degradations are synthetic. Real phone photos have perspective, shadows and folds.
- **One run per system.** Temperature 0 and a fixed seed make the LLM runs repeatable on
  this machine, but a different Ollama build or quantisation could shift them.
- **The vision model sees images at 1,280 pixels on the long side.** I picked that on 8
  training receipts (27 of 32 fields, against 25 at 1,024 and 26 at 1,600). A larger size
  might help the longest receipts.
- **Timing comes from one machine and a small sample.** The 14B timing sample (18.8 s)
  is well above its full-run mean (12.8 s). Five receipts is a small sample; the full-run
  column is the better guide.
- **The text prompt was tuned once on 12 training receipts** to stop malformed totals. A
  more carefully tuned prompt, or a larger text model, could close more of the gap, but
  the reviewed errors say the OCR text is the main limit.

## Reproduce

Requirements: Python 3.11 or later, Homebrew, Ollama. About 20 GB of disk for the three
models and 0.5 GB for the data. Every command runs from the repository root.

```bash
brew install tesseract
ollama pull qwen2.5:7b
ollama pull qwen2.5:14b
ollama pull qwen2.5vl:7b
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

Tests need no data, no Ollama and no network:

```bash
.venv/bin/pytest -q
```

Download SROIE (pinned revision, SHA-256 checked) and run every stage. Each stage caches
its work, so the script can be stopped and rerun. The full run took about 7.5 hours of
model time on the machine above.

```bash
.venv/bin/python scripts/fetch_data.py
bash scripts/run_all.sh
```

Single stages:

```bash
.venv/bin/python -m receipts.systems --system vision_7b --split test --condition clean
.venv/bin/python -m receipts.systems --system rules --split test --condition rot_10 --subset
.venv/bin/python -m receipts.evaluate
.venv/bin/python -m receipts.errors
.venv/bin/python -m receipts.report
```

`receipts.report` writes [results/summary.md](results/summary.md), which holds every
table above. `receipts.errors` does not overwrite an existing reviewed sheet.

## Layout

```
scripts/fetch_data.py   download and unpack SROIE
scripts/run_all.sh      every stage in order
scripts/rules_dev.py    rule development on the training split
scripts/choose_psm.py   Tesseract page segmentation comparison
src/receipts/
  data.py       splits, image paths, transcripts
  normalize.py  field normalisation shared by gold and predictions
  ocr.py        Tesseract with a per-receipt cache
  rules.py      regular expressions and layout rules
  llm.py        Ollama client, prompts, schema, response cache
  systems.py    the five systems and the prediction files
  degrade.py    blur, rotation and JPEG degradations
  evaluate.py   accuracy, bootstrap intervals, McNemar, robustness
  cost.py       timing and peak memory
  errors.py     automatic error tags and the review sample
  report.py     results/summary.md
results/        metrics, paired tests, robustness, cost, error review, predictions
```

## Data and licence

SROIE (ICDAR 2019 Robust Reading Challenge on Scanned Receipts OCR and Information
Extraction), CC-BY-4.0, from the Hugging Face copy `jsdnrs/ICDAR2019-SROIE` at revision
`bffe40c`. The images are not in this repository; `scripts/fetch_data.py` downloads them.
Code is under the MIT licence.
