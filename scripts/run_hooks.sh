#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
# 四只钩可综合对拍：中拍、粘滞、双线旁路、合装（两种裁定口径各一道）
iverilog -g2012 -I rtl -o "$OUT/hooks.vvp" \
  rtl/mid_pulse.v rtl/sticky_err.v rtl/dual_lane.v rtl/batch_lane.v rtl/break_watch.v \
  tb/tb_neighbor_dual.v
vvp "$OUT/hooks.vvp" | tee "$OUT/hooks.log"
# 合装旁路钩两种口径的独立对拍
iverilog -g2012 -I rtl -o "$OUT/batch_cutbad.vvp" rtl/batch_lane.v tb/tb_batch_cutbad.v
vvp "$OUT/batch_cutbad.vvp" | tee "$OUT/batch_cutbad.log"
grep -q "TB_PASS batch_cutbad" "$OUT/batch_cutbad.log"
iverilog -g2012 -I rtl -o "$OUT/batch_allred.vvp" rtl/batch_lane.v tb/tb_batch_allred.v
vvp "$OUT/batch_allred.vvp" | tee "$OUT/batch_allred.log"
grep -q "TB_PASS batch_allred" "$OUT/batch_allred.log"
echo "HOOKS_PASS" | tee -a "$OUT/hooks.log"
