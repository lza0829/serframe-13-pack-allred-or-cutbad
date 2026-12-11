"""冷启动验证：三个独立子进程，只通过落盘文件共享口径。

进程 A：切到连坐清空并打印名册
进程 B（全新解释器）：不写只闻，必须仍是连坐清空且名册一致
进程 C：切到只划非法后打印名册，必须与 A 的名册整表互换
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import batch_policy  # noqa: E402

RUNS = ROOT / "data" / "runs"

CHILD = r"""
import json, sys
sys.path.insert(0, "/workspace")
sys.path.insert(0, "/workspace/backend")
from harness import batch_policy as bp
action = sys.argv[1]
if action == "set":
    bp.save_policy(sys.argv[2])
rule = bp.current_policy()
table = {d["sample"]: d["roster"] for d in bp.judge_all(rule)}
print(json.dumps({"policy": rule, "table": table}, ensure_ascii=False))
"""


def run_child(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "-c", CHILD, *args],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> int:
    RUNS.mkdir(parents=True, exist_ok=True)
    policy_file = RUNS / "batch_policy.json"
    policy_file.unlink(missing_ok=True)

    a = run_child("set", "batch_allred")
    b = run_child("read")  # 全新进程，不设口径
    c = run_child("set", "batch_cutbad")

    failures = []
    if a["policy"] != "batch_allred" or b["policy"] != "batch_allred":
        failures.append(f"冷启动口径未保持：{a['policy']} -> {b['policy']}")
    if a["table"] != b["table"]:
        failures.append("冷启动后名册漂移")
    if c["policy"] != "batch_cutbad":
        failures.append("口径切换失败")

    for sample, red_roster in a["table"].items():
        cut_roster = c["table"][sample]
        jobs = batch_policy.load_jobs(sample)
        has_bad = any(j.illegal for j in jobs)
        has_good = any(j.solo_ok for j in jobs)
        if has_bad:
            if red_roster != []:
                failures.append(f"{sample}: 连坐清空必须空集，实得 {red_roster}")
        if has_bad and has_good and red_roster == cut_roster:
            failures.append(f"{sample}: 两种口径名册未整表互换")
        if not has_bad and red_roster != cut_roster:
            failures.append(f"{sample}: 纯合法队列两口径必须一致")

    # 再冷启动一次，口径必须仍是只划非法
    d = run_child("read")
    if d["policy"] != "batch_cutbad" or d["table"] != c["table"]:
        failures.append("二次冷启动后口径/名册漂移")

    print("A 连坐清空 mid 样本:", a["table"]["two_good_bad_mid"])
    print("B 冷启动   mid 样本:", b["table"]["two_good_bad_mid"])
    print("C 只划非法 mid 样本:", c["table"]["two_good_bad_mid"])
    print("D 再冷启   mid 样本:", d["table"]["two_good_bad_mid"])
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    print("COLD START OK：口径持久、整表互换、冷启不漂移")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
