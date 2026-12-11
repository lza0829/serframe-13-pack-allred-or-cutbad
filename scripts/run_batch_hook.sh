#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
iverilog -g2012 -I rtl -o "$OUT/batch_cutbad.vvp" rtl/batch_lane.v tb/tb_batch_cutbad.v
vvp "$OUT/batch_cutbad.vvp" | tee "$OUT/batch_cutbad.log"
grep -q "TB_PASS batch_cutbad" "$OUT/batch_cutbad.log"
iverilog -g2012 -I rtl -o "$OUT/batch_allred.vvp" rtl/batch_lane.v tb/tb_batch_allred.v
vvp "$OUT/batch_allred.vvp" | tee "$OUT/batch_allred.log"
grep -q "TB_PASS batch_allred" "$OUT/batch_allred.log"
echo "BATCH_HOOK_PASS" | tee -a "$OUT/batch_allred.log"
