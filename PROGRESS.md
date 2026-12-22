# Working log

## 2026-12-04

**Environment.** MacBook Air, Apple M5 (10 cores: 4 performance, 6 efficiency), 16 GB
RAM, macOS 27.2.1. I installed Tesseract with Homebrew (5.5.5, leptonica 1.87.0,
English and OSD data only). Ollama 0.33.3 was already running with `qwen2.5:7b` (4.7 GB)
and `qwen2.5:14b` (9.0 GB).

**Vision model.** I compared the vision builds in the Ollama library: `qwen2.5vl:7b` is
a 6.0 GB download, `llama3.2-vision:11b` is 7.8 GB. I took the Qwen 2.5 VL 7B because it
is the same family and size as the text model `qwen2.5:7b`, which makes claim 2 a
like-for-like comparison, and because about 6 GB of weights plus the image context fits
in 16 GB beside the operating system. The two models are never loaded together; the
runs are sequential and each model is unloaded before the next system is timed.

**Second OCR engine.** Not added. EasyOCR and PaddleOCR both pull in a deep-learning
framework, and a fourth system would have to be run on every degraded condition too. I
kept the time for the three systems in scope.

**Data.** Two candidates:

- SROIE (ICDAR 2019): 626 train and 347 test receipts in the original release, with
  company, date, address and total labelled for each, plus line transcripts. CC-BY-4.0.
  The organisers' site needs a login, so I used the Hugging Face copy
  `jsdnrs/ICDAR2019-SROIE`, which adds the 14 test receipts whose key labels were
  missing from the original task 3 release (361 test receipts in total) and fixes some
  labels. Pinned to revision `bffe40c`, both parquet files checked by SHA-256 in
  `scripts/fetch_data.py`. About 510 MB.
- CORD v2 (`naver-clova-ix/cord-v2`): 800 train, 100 validation, 100 test, CC-BY-4.0,
  about 2.3 GB. Indonesian receipts labelled for menu items, subtotal and total.

I chose SROIE as the benchmark. Its four fields are the header fields an accounts payable
system actually needs (who, when, where, how much), its test set is 3.6 times the size of
CORD's, and it ships the true transcript of every receipt, which I use to decide whether a
predicted value appears anywhere on the receipt. I evaluate on all 361 test receipts.

A label I noticed on the first look: test receipt `X00016469670` has the postcode written
`B1750` in its gold address where the receipt says `81750`. Some labels are wrong, and a
system that reads the receipt correctly is marked wrong there. That goes into the
"ways this could be wrong" section.

**Images.** Median size is about 850 x 1700 pixels, but a tenth of the receipts have a
long side of 7,000 pixels or more (high-resolution scans of long receipts).

**Tesseract mode.** On 40 training receipts (seed 0) I compared page segmentation modes
by character similarity between the OCR text and the true transcript: psm 3 scored 79.7,
psm 4 80.5, psm 6 81.1, psm 11 75.7. I use psm 6 for every OCR-fed system.

**Decisions fixed before any test receipt was scored.**

- Fuzzy match for company and address: rapidfuzz ratio of at least 90 on the normalised
  strings.
- Degradations: Gaussian blur radius 1 and 2, rotation 3 and 10 degrees, JPEG quality 10.
- No system gets rotation correction or any other preprocessing. All three see the same
  pixels for a given condition.
- A reply that does not parse into the schema is scored wrong on all four fields and is
  not retried. A failed HTTP request is not a model answer, so it stops the run instead
  of being cached.

**Rules.** I wrote the rules against the training OCR text only, reading failures with
`scripts/rules_dev.py`. Changes I made along the way, each from a training failure:
Tesseract reads `SDN` as `SON`, so the company marker accepts both; names split over two
lines ("... ENTERPRISE (SETIA" / "ALAM) SDN BHD") are joined; amounts with a decimal comma
(`33,90`) or a space after the point (`73. 00`) are accepted; a zero amount on a rounding
line is skipped; the bare word TOTAL is not used as a last resort because it caught
subtotals; and a date must fall in 2010-2030, since Tesseract turns 2018 into 2048 or
2078 often enough to matter. Final training scores, exact match after normalisation:
company 0.316, date 0.751, address 0.209, total 0.567 (626 receipts). Most of the
remaining training failures are OCR misreads of the right line, not wrong lines. I froze
the rules here, before running them on any test receipt.

**Text prompt.** On 12 training receipts `qwen2.5:7b` returned totals such as `.91` and
`strconv(33.90)`. I added "after any rounding" and "plain digits with a decimal point
... for example 12.50" to the total instruction; after that 10 of the 12 totals matched.
The prompt has not changed since. The vision model gets exactly the same instructions,
without the OCR text.

**Vision resolution.** Some scans are 7,000 pixels tall, so the image has to be shrunk
before it goes to the model. On 8 training receipts I tried a long side of 1024, 1280 and
1600 pixels: 25, 27 and 26 of the 32 fields right. I use 1280 for every condition. The
seconds from that comparison are not usable, because another model was loaded at the same
time (see below).

**Timing.** Five training receipts per system after one warm-up receipt, with the peak
resident memory of the Ollama runner and Tesseract processes sampled during the run:
rules 0.33 s, 7B 9.65 s, 14B 18.8 s, vision 9.92 s per receipt. The first vision timing
came out near 50 s per receipt; the 7B run was still going on the GPU. Measured alone it
is 9.9 s. From here on only one model runs at a time, and the 14B model and the vision
model are never loaded together (9.6 and 6.9 GB resident on a 16 GB machine). Projected
total for every system on the clean set and the five subsets was about 9 hours, so I ran
it in the background in this order: rules, 7B, vision, 14B.

**Hybrid.** Rules first; for each receipt where a rule returned nothing, the 7B answer is
used for the empty fields only. The 7B answers were already cached from the 7B run, so the
hybrid needed no new model calls. Its time per receipt counts the 7B seconds only on the
receipts where it actually needed the model (90 of 361 on the clean set).

**A runaway reply.** One 14B request (receipt `X51007339121`, blur 2) did not finish
within the 10 minute client timeout: the model kept generating inside the JSON format.
The longest reply in the 2,000 or so finished calls was 170 tokens, so I capped
generation at 512 tokens. That changes nothing already scored. With the cap, that
receipt's reply stops partway through the JSON, fails to parse, and is scored wrong,
which is the rule for every other unparseable reply. It is the only parse failure in
the whole study.

**Normaliser change after scoring.** Reading the first error sample, I found gold
`JOHOR BAHRU,JOHOR` against predicted `JOHOR BAHRU, JOHOR` marked as a miss. The
normaliser removed spaces before punctuation but not after it, so a pure spacing
difference was counted as an error. I changed it to drop whitespace on both sides of
`, . ; :` for company and address, applied it to gold and predictions alike, and
rescored without rerunning any model. Field accuracy rose for every system: rules
44.7 to 45.8, 7B 53.8 to 55.5, 14B 50.1 to 50.2, vision 89.4 to 91.3. No ordering
changed. I left everything else in the normaliser as it was. In particular, commas are
not removed: the 14B model drops the commas from addresses (`NO 57 JALAN SS 3/29 47300
PETALING JAYA`), and that counts against it on exact match. Its fuzzy address score
(75.3) shows how close those answers are.

**Error review.** The automatic tagger is a first pass. For each system I read every wrong
field in 20 failing receipts (seed 7), 185 fields in all, and wrote a tag and a note into
`results/error_review.csv`. Reading them, I needed two causes the tagger does not have:
`boundary` (the right item with extra or missing text, most often a company registration
number like `(139386 X)` appended to the name) and `label_noise` (the system matches the
printed receipt and the gold label does not; for example the receipt prints
`AEON CO. (M) BHD`, and the gold adds `SDN`). The tagger's `format` bucket, fuzzy ratio
of 90 or more, was hiding real digit misreads such as postcode `47180` for `47100`; I
moved those to `misread` or `ocr_misread`.

Hallucinations are counted on the full test set, not only the sample. I read all 41
fields the automatic check flagged for the three LLM systems
(`results/hallucination_review.csv`). Most flags are dates copied with OCR noise
around them or addresses with a phone number attached, which the check cannot match
back to the transcript. After reading them: 7B 8, 14B 8, vision 0 values printed
nowhere on the receipt, almost all of them totals. Rules cannot invent text, and the
hybrid only takes 7B answers for empty fields.

**Results, clean test set (361 receipts).** Field accuracy: rules 45.8, 7B 55.5, 14B 50.2,
vision 91.3, hybrid 47.4. All four fields right: 6.4, 11.6, 2.2, 70.6, 6.6. Claim 1
holds, and by a margin I did not expect. Claim 2 does not: the 7B text model recovers
about a fifth of the gap between rules and vision, and it is not much cheaper (9.0 against
11.1 s per receipt, 5.1 against 6.9 GB). The 14B model is slower than both and loses to
the 7B on addresses because of the dropped commas. Claim 3 holds: at 10 degrees of
rotation the OCR-fed systems lose 35 to 41 points of field accuracy and the vision model
loses 5.5.
