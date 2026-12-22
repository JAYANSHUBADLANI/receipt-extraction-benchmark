# Summary tables

Written by `python -m receipts.report` from the CSV files in this folder. Percentages, 95% bootstrap intervals in brackets.

## Clean test set (361 receipts), exact match after normalisation

| System | Field acc. | All 4 right | Company | Date | Address | Total | Company fuzzy | Address fuzzy | Parse fails |
|---|---|---|---|---|---|---|---|---|---|
| OCR + rules | 45.8 [43.1, 48.5] | 6.4 [3.9, 9.1] | 30.5 [25.8, 35.2] | 72.3 [67.6, 77.0] | 26.0 [21.6, 30.2] | 54.6 [49.6, 59.8] | 52.1 [47.1, 57.1] | 64.5 [59.8, 69.5] | 0 |
| OCR + qwen2.5 7B | 55.5 [52.5, 58.5] | 11.6 [8.3, 15.2] | 33.0 [28.3, 38.0] | 72.0 [67.3, 76.7] | 39.9 [34.9, 44.9] | 77.3 [72.6, 81.7] | 50.1 [45.1, 55.1] | 79.2 [75.1, 83.4] | 0 |
| OCR + qwen2.5 14B | 50.2 [47.6, 52.7] | 2.2 [0.8, 3.9] | 37.7 [32.7, 42.9] | 73.4 [68.7, 77.8] | 12.7 [9.4, 16.3] | 77.0 [72.6, 81.4] | 52.1 [46.8, 57.3] | 75.3 [70.6, 79.5] | 0 |
| qwen2.5-VL 7B (image) | 91.3 [89.8, 92.8] | 70.6 [65.9, 75.3] | 91.4 [88.4, 94.2] | 98.1 [96.4, 99.4] | 78.7 [74.2, 82.8] | 97.2 [95.6, 98.9] | 94.7 [92.2, 97.0] | 97.8 [96.1, 99.2] | 0 |
| Hybrid (rules, then 7B for empty fields) | 47.4 [44.5, 50.1] | 6.6 [4.2, 9.4] | 30.5 [25.8, 35.2] | 72.9 [68.1, 77.6] | 26.0 [21.6, 30.2] | 60.1 [55.1, 65.1] | 52.1 [47.1, 57.1] | 65.4 [60.7, 70.1] | 0 |

## Paired tests: all four fields right

| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |
|---|---|---|---|---|---|---|---|
| OCR + rules | OCR + qwen2.5 7B | 6.4 | 11.6 | -5.3 [-8.9, -1.9] | 10 | 29 | 0.0034 |
| OCR + rules | OCR + qwen2.5 14B | 6.4 | 2.2 | 4.2 [1.7, 6.6] | 18 | 3 | 0.0015 |
| OCR + rules | qwen2.5-VL 7B (image) | 6.4 | 70.6 | -64.3 [-69.3, -59.3] | 2 | 234 | 5.1e-67 |
| OCR + rules | Hybrid (rules, then 7B for empty fields) | 6.4 | 6.6 | -0.3 [-0.8, 0.0] | 0 | 1 | 1 |
| OCR + qwen2.5 7B | OCR + qwen2.5 14B | 11.6 | 2.2 | 9.4 [6.4, 12.7] | 37 | 3 | 1.9e-08 |
| OCR + qwen2.5 7B | qwen2.5-VL 7B (image) | 11.6 | 70.6 | -59.0 [-64.3, -54.0] | 4 | 217 | 5.8e-59 |
| OCR + qwen2.5 7B | Hybrid (rules, then 7B for empty fields) | 11.6 | 6.6 | 5.0 [1.7, 8.3] | 28 | 10 | 0.0051 |
| OCR + qwen2.5 14B | qwen2.5-VL 7B (image) | 2.2 | 70.6 | -68.4 [-73.4, -63.4] | 1 | 248 | 5.5e-73 |
| OCR + qwen2.5 14B | Hybrid (rules, then 7B for empty fields) | 2.2 | 6.6 | -4.4 [-6.9, -1.9] | 3 | 19 | 0.00086 |
| qwen2.5-VL 7B (image) | Hybrid (rules, then 7B for empty fields) | 70.6 | 6.6 | 64.0 [59.0, 69.0] | 233 | 2 | 1e-66 |

## Paired tests: company

| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |
|---|---|---|---|---|---|---|---|
| OCR + rules | OCR + qwen2.5 7B | 30.5 | 33.0 | -2.5 [-6.1, 1.4] | 21 | 30 | 0.26 |
| OCR + rules | OCR + qwen2.5 14B | 30.5 | 37.7 | -7.2 [-11.4, -3.0] | 15 | 41 | 0.00069 |
| OCR + rules | qwen2.5-VL 7B (image) | 30.5 | 91.4 | -60.9 [-65.9, -56.0] | 1 | 221 | 6.6e-65 |
| OCR + rules | Hybrid (rules, then 7B for empty fields) | 30.5 | 30.5 | 0.0 [0.0, 0.0] | 0 | 0 | 1 |
| OCR + qwen2.5 7B | OCR + qwen2.5 14B | 33.0 | 37.7 | -4.7 [-8.6, -0.6] | 19 | 36 | 0.03 |
| OCR + qwen2.5 7B | qwen2.5-VL 7B (image) | 33.0 | 91.4 | -58.4 [-63.4, -53.5] | 2 | 213 | 8.8e-61 |
| OCR + qwen2.5 7B | Hybrid (rules, then 7B for empty fields) | 33.0 | 30.5 | 2.5 [-1.4, 6.1] | 30 | 21 | 0.26 |
| OCR + qwen2.5 14B | qwen2.5-VL 7B (image) | 37.7 | 91.4 | -53.7 [-59.3, -48.2] | 5 | 199 | 2.2e-52 |
| OCR + qwen2.5 14B | Hybrid (rules, then 7B for empty fields) | 37.7 | 30.5 | 7.2 [3.0, 11.4] | 41 | 15 | 0.00069 |
| qwen2.5-VL 7B (image) | Hybrid (rules, then 7B for empty fields) | 91.4 | 30.5 | 60.9 [56.0, 65.9] | 221 | 1 | 6.6e-65 |

## Paired tests: date

| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |
|---|---|---|---|---|---|---|---|
| OCR + rules | OCR + qwen2.5 7B | 72.3 | 72.0 | 0.3 [-1.9, 2.2] | 8 | 7 | 1 |
| OCR + rules | OCR + qwen2.5 14B | 72.3 | 73.4 | -1.1 [-3.3, 1.1] | 6 | 10 | 0.45 |
| OCR + rules | qwen2.5-VL 7B (image) | 72.3 | 98.1 | -25.8 [-30.5, -21.1] | 4 | 97 | 3.4e-24 |
| OCR + rules | Hybrid (rules, then 7B for empty fields) | 72.3 | 72.9 | -0.6 [-1.4, 0.0] | 0 | 2 | 0.5 |
| OCR + qwen2.5 7B | OCR + qwen2.5 14B | 72.0 | 73.4 | -1.4 [-3.6, 0.6] | 5 | 10 | 0.3 |
| OCR + qwen2.5 7B | qwen2.5-VL 7B (image) | 72.0 | 98.1 | -26.0 [-30.7, -21.3] | 4 | 98 | 1.7e-24 |
| OCR + qwen2.5 7B | Hybrid (rules, then 7B for empty fields) | 72.0 | 72.9 | -0.8 [-2.8, 1.1] | 5 | 8 | 0.58 |
| OCR + qwen2.5 14B | qwen2.5-VL 7B (image) | 73.4 | 98.1 | -24.7 [-29.4, -19.9] | 4 | 93 | 4.6e-23 |
| OCR + qwen2.5 14B | Hybrid (rules, then 7B for empty fields) | 73.4 | 72.9 | 0.6 [-1.7, 2.5] | 9 | 7 | 0.8 |
| qwen2.5-VL 7B (image) | Hybrid (rules, then 7B for empty fields) | 98.1 | 72.9 | 25.2 [20.5, 29.9] | 95 | 4 | 1.2e-23 |

## Paired tests: address

| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |
|---|---|---|---|---|---|---|---|
| OCR + rules | OCR + qwen2.5 7B | 26.0 | 39.9 | -13.9 [-18.0, -10.0] | 7 | 57 | 7.6e-11 |
| OCR + rules | OCR + qwen2.5 14B | 26.0 | 12.7 | 13.3 [8.6, 18.0] | 64 | 16 | 5.9e-08 |
| OCR + rules | qwen2.5-VL 7B (image) | 26.0 | 78.7 | -52.6 [-58.2, -47.4] | 7 | 197 | 2.1e-49 |
| OCR + rules | Hybrid (rules, then 7B for empty fields) | 26.0 | 26.0 | 0.0 [0.0, 0.0] | 0 | 0 | 1 |
| OCR + qwen2.5 7B | OCR + qwen2.5 14B | 39.9 | 12.7 | 27.1 [22.4, 31.9] | 100 | 2 | 2.1e-27 |
| OCR + qwen2.5 7B | qwen2.5-VL 7B (image) | 39.9 | 78.7 | -38.8 [-44.3, -33.5] | 8 | 148 | 1.7e-34 |
| OCR + qwen2.5 7B | Hybrid (rules, then 7B for empty fields) | 39.9 | 26.0 | 13.9 [10.0, 18.0] | 57 | 7 | 7.6e-11 |
| OCR + qwen2.5 14B | qwen2.5-VL 7B (image) | 12.7 | 78.7 | -65.9 [-70.9, -60.9] | 2 | 240 | 8.3e-69 |
| OCR + qwen2.5 14B | Hybrid (rules, then 7B for empty fields) | 12.7 | 26.0 | -13.3 [-18.0, -8.6] | 16 | 64 | 5.9e-08 |
| qwen2.5-VL 7B (image) | Hybrid (rules, then 7B for empty fields) | 78.7 | 26.0 | 52.6 [47.4, 58.2] | 197 | 7 | 2.1e-49 |

## Paired tests: total

| A | B | A acc. | B acc. | A - B [95% CI] | only A right | only B right | McNemar p |
|---|---|---|---|---|---|---|---|
| OCR + rules | OCR + qwen2.5 7B | 54.6 | 77.3 | -22.7 [-27.7, -18.0] | 11 | 93 | 2.5e-17 |
| OCR + rules | OCR + qwen2.5 14B | 54.6 | 77.0 | -22.4 [-27.4, -17.7] | 10 | 91 | 1.7e-17 |
| OCR + rules | qwen2.5-VL 7B (image) | 54.6 | 97.2 | -42.7 [-47.9, -37.7] | 5 | 159 | 8.2e-41 |
| OCR + rules | Hybrid (rules, then 7B for empty fields) | 54.6 | 60.1 | -5.5 [-7.8, -3.3] | 0 | 20 | 1.9e-06 |
| OCR + qwen2.5 7B | OCR + qwen2.5 14B | 77.3 | 77.0 | 0.3 [-2.2, 2.8] | 11 | 10 | 1 |
| OCR + qwen2.5 7B | qwen2.5-VL 7B (image) | 77.3 | 97.2 | -19.9 [-24.7, -15.5] | 4 | 76 | 2.8e-18 |
| OCR + qwen2.5 7B | Hybrid (rules, then 7B for empty fields) | 77.3 | 60.1 | 17.2 [12.7, 21.9] | 73 | 11 | 2.2e-12 |
| OCR + qwen2.5 14B | qwen2.5-VL 7B (image) | 77.0 | 97.2 | -20.2 [-24.7, -15.8] | 3 | 76 | 2.7e-19 |
| OCR + qwen2.5 14B | Hybrid (rules, then 7B for empty fields) | 77.0 | 60.1 | 16.9 [12.2, 21.6] | 75 | 14 | 3e-11 |
| qwen2.5-VL 7B (image) | Hybrid (rules, then 7B for empty fields) | 97.2 | 60.1 | 37.1 [32.1, 42.4] | 139 | 5 | 4.5e-35 |

## Robustness: field accuracy on the 100-receipt subset

| System | clean | blur_1 | blur_2 | rot_3 | rot_10 | jpeg_10 |
|---|---|---|---|---|---|---|
| OCR + rules | 43.8 | 47.2 (drop -3.5 [-7.2, 0.0]) | 30.2 (drop 13.5 [7.8, 20.0]) | 35.2 (drop 8.5 [4.5, 12.5]) | 8.5 (drop 35.2 [30.0, 40.2]) | 39.2 (drop 4.5 [1.2, 8.0]) |
| OCR + qwen2.5 7B | 53.8 | 57.2 (drop -3.5 [-7.8, 0.8]) | 39.0 (drop 14.8 [8.2, 21.5]) | 44.0 (drop 9.8 [5.0, 14.2]) | 12.5 (drop 41.2 [36.0, 46.5]) | 48.0 (drop 5.8 [1.8, 9.8]) |
| OCR + qwen2.5 14B | 49.5 | 50.7 (drop -1.2 [-4.5, 2.2]) | 36.2 (drop 13.2 [7.5, 18.8]) | 43.0 (drop 6.5 [2.2, 10.5]) | 12.8 (drop 36.8 [32.5, 41.2]) | 43.5 (drop 6.0 [2.2, 9.8]) |
| qwen2.5-VL 7B (image) | 92.2 | 91.8 (drop 0.5 [-0.8, 2.0]) | 89.5 (drop 2.8 [0.2, 5.8]) | 92.2 (drop 0.0 [-2.5, 2.2]) | 86.8 (drop 5.5 [3.2, 8.0]) | 91.0 (drop 1.2 [-0.2, 3.0]) |
| Hybrid (rules, then 7B for empty fields) | 45.5 | 49.5 (drop -4.0 [-8.0, -0.2]) | 33.8 (drop 11.8 [5.8, 18.2]) | 37.0 (drop 8.5 [4.2, 12.8]) | 9.5 (drop 36.0 [30.8, 41.0]) | 40.8 (drop 4.8 [1.2, 8.2]) |

## Cost on this machine

| System | Seconds per receipt (timing sample) | Seconds per receipt (full clean run) | Peak RSS of worker processes (GB) | Model size (GB) |
|---|---|---|---|---|
| OCR + rules | 0.33 | 0.61 | 0.05 | n/a |
| OCR + qwen2.5 7B | 9.65 | 9.01 | 5.13 | 4.7 |
| OCR + qwen2.5 14B | 18.80 | 12.82 | 9.58 | 9.0 |
| qwen2.5-VL 7B (image) | 9.92 | 11.10 | 6.86 | 6.0 |
| Hybrid (rules, then 7B for empty fields) | n/a | 2.75 | n/a | n/a |

## Error causes (reviewed sample: 20 failing receipts per system)

| cause                 |   OCR + rules |   OCR + qwen2.5 7B |   OCR + qwen2.5 14B |   qwen2.5-VL 7B (image) |   Hybrid (rules, then 7B for empty fields) |
|:----------------------|--------------:|-------------------:|--------------------:|------------------------:|-------------------------------------------:|
| ocr_misread           |            28 |                 18 |                  16 |                       0 |                                         26 |
| misread               |             0 |                  3 |                   0 |                      10 |                                          0 |
| boundary              |             1 |                  7 |                  11 |                       1 |                                          5 |
| wrong_pick            |            11 |                  3 |                   2 |                       2 |                                          8 |
| format                |             2 |                  2 |                   5 |                       6 |                                          0 |
| missing               |             6 |                  4 |                   5 |                       0 |                                          0 |
| hallucinated          |             0 |                  1 |                   0 |                       0 |                                          0 |
| label_noise           |             0 |                  0 |                   0 |                       2 |                                          0 |
| wrong fields reviewed |            48 |                 38 |                  39 |                      21 |                                         39 |
| receipts reviewed     |            20 |                 20 |                  20 |                      20 |                                         20 |

## Hallucinations on the full clean test set (every flagged field read by eye)

| System | Values printed nowhere on the receipt (of 1,444 fields) | Flagged by the automatic check |
|---|---|---|
| OCR + qwen2.5 7B | 8 | 18 |
| OCR + qwen2.5 14B | 8 | 22 |
| qwen2.5-VL 7B (image) | 0 | 1 |
