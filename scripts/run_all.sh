#!/usr/bin/env bash
# Every stage, in order, from the repository root. Each stage caches its work, so this
# can be stopped and rerun: finished receipts are read back, not recomputed.
#   bash scripts/run_all.sh
set -euo pipefail

PY=${PY:-.venv/bin/python}

$PY scripts/fetch_data.py
$PY -m receipts.ocr --split test --condition clean
$PY -m receipts.degrade --split test
for c in blur_1 blur_2 rot_3 rot_10 jpeg_10; do
  $PY -m receipts.ocr --split test --condition "$c" --keys $($PY -c "
from receipts.data import load_split
from receipts.degrade import robustness_subset
print(' '.join(robustness_subset([r['key'] for r in load_split('test')])))")
done

for s in rules text_7b text_14b vision_7b hybrid; do
  $PY -m receipts.systems --system "$s" --split test --condition clean
  for c in blur_1 blur_2 rot_3 rot_10 jpeg_10; do
    $PY -m receipts.systems --system "$s" --split test --condition "$c" --subset
  done
done

$PY -m receipts.evaluate
$PY -m receipts.errors
$PY -m receipts.report
