"""端到端冒烟：harness 全部视图 + 口径切换 + 冷启动 + 名册互证 + 两道门禁。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import batch_gate, batch_policy, roster_check, suite  # noqa: E402


def show(name: str, view: dict) -> None:
    print(f"\n=== {name} | ok={view.get('ok')} | {view.get('summary')}")
    if view.get("table"):
        for row in view["table"]["rows"]:
            print("   ", row)


def main() -> int:
    failures: list[str] = []

    # 起手默认口径：只划非法
    assert batch_policy.current_policy() == batch_policy.CUTBAD
    cut = batch_gate.roster_view()
    show("名册（只划非法）", cut)
    mid = next(d for d in cut["details"] if d["sample"] == "two_good_bad_mid")
    if mid["roster"] != ["job_green_head", "job_green_tail"]:
        failures.append("cutbad 两合法一非法中部队列名册错误")
    for d in cut["details"]:
        # 含非法且仍有合法作业的队列，只划非法下必须保留合法名称
        if d["has_illegal"] and any(j["solo_ok"] for j in d["jobs"]) and not d["roster"]:
            failures.append(f"cutbad 不应清空含合法作业的名册：{d['sample']}")

    # 切到连坐清空：整表互换
    batch_gate.switch_policy(batch_policy.ALLRED)
    red = batch_gate.roster_view()
    show("名册（连坐清空）", red)
    for d in red["details"]:
        if d["has_illegal"] and d["roster"]:
            failures.append(f"allred 含非法队列名册必须为空：{d['sample']}")
    mid_red = next(d for d in red["details"] if d["sample"] == "two_good_bad_mid")
    if mid_red["roster"] != []:
        failures.append("allred 中部队列名册未清空")

    # 冷启动：落盘文件仍在，重新读取口径不变
    on_disk = json.loads(batch_policy.POLICY_FILE.read_text(encoding="utf-8"))
    if on_disk.get("policy") != batch_policy.ALLRED:
        failures.append("冷启动落盘口径丢失")
    if batch_policy.current_policy() != batch_policy.ALLRED:
        failures.append("冷启动后口径漂移")

    # 名册互证（两种口径各对一次账）
    for rule in (batch_policy.ALLRED, batch_policy.CUTBAD):
        batch_policy.save_policy(rule)
        x = roster_check.crosscheck_view()
        show(f"名册互证（{rule}）", x)
        if not x["ok"]:
            failures.append(f"{rule} 名册互证对不上账")
        claims = roster_check.claimed_pass_names(rule)
        roster = batch_gate.roster_claims()
        if claims != roster:
            failures.append(f"{rule} 收字页宣称与名册集合不一致")

    # 收字成列 / 奇偶裁定的合跑说法绑定名册
    batch_policy.save_policy(batch_policy.ALLRED)
    rx = suite.rx_view()
    show("收字成列", rx)
    illegal_samples = {
        d["sample"] for d in batch_policy.judge_all(batch_policy.ALLRED) if d["has_illegal"]
    }
    # allred 下，凡含非法作业的队列均不得有作业被宣称本轮过关
    passed = {
        (r[0], r[1]) for r in rx["batch_table"]["rows"]
        if r[3] == "过" and r[0] in illegal_samples
    }
    if passed:
        failures.append(f"allred 含非法队列仍宣称过关：{passed}")
    # 纯合法单份对照不受连坐影响
    clean_passed = {
        (r[0], r[1]) for r in rx["batch_table"]["rows"]
        if r[3] == "过" and r[0] not in illegal_samples
    }
    if ("solo_clean", "job_alpha") not in clean_passed:
        failures.append("allred 纯合法单份作业被错误划名")
    batch_policy.save_policy(batch_policy.CUTBAD)
    rx2 = suite.rx_view()
    passed2 = {(r[0], r[1]) for r in rx2["batch_table"]["rows"] if r[3] == "过"}
    if ("two_good_bad_mid", "job_green_head") not in passed2:
        failures.append("cutbad 收字页漏宣称合法作业")

    # 邻签槽位不受合跑牵连
    probe = suite.dual_slot.probe_parallel()
    if not probe["ok"] or probe["a"] == probe["b"]:
        failures.append("邻签槽位读数被串改")

    # 两道门禁
    gate = batch_gate.gate_view()
    show("合装波形门", gate)
    if not gate["ok"]:
        failures.append("合装波形门未亮绿")
    synth = suite.run_synth()
    show("综合晾单门", synth)
    if not synth["ok"]:
        failures.append("综合晾单门未亮绿")

    # 通关并卷
    full = suite.run_suite()
    show("通关并卷", full)
    if not full["ok"]:
        failures.append("通关并卷未全绿")

    print("\n==== 冒烟结果 ====")
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    print("ALL GREEN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
