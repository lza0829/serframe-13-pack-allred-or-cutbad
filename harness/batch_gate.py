"""合装波形门与有效过关名册视图。

- 合装波形门：run_batch_hook.sh 对拍 batch_lane 两种口径的 RTL 行为。
- 有效过关名册：batch_policy.judge_all 按当前落盘口径裁定全部合跑样本。
"""

from __future__ import annotations

from pathlib import Path

from harness import batch_policy, suite
from harness.batch_policy import ALLRED, CUTBAD, POLICIES

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def gate_view() -> dict:
    """合装波形门：两种口径的合装钩对拍必须同时干净亮绿。"""
    ok, log = suite._run("run_batch_hook.sh")
    cut_log = (RUNS / "batch_cutbad.log").read_text(encoding="utf-8", errors="replace") \
        if (RUNS / "batch_cutbad.log").exists() else ""
    red_log = (RUNS / "batch_allred.log").read_text(encoding="utf-8", errors="replace") \
        if (RUNS / "batch_allred.log").exists() else ""
    cut_ok = "TB_PASS batch_cutbad" in cut_log
    red_ok = "TB_PASS batch_allred" in red_log
    ok = ok and cut_ok and red_ok
    return {
        "title": "合装波形门",
        "summary": "连坐清空与只划非法两道合装钩对拍均亮绿" if ok else "合装波形门未过",
        "lines": [
            f"只划非法钩：{'过' if cut_ok else '未过'}",
            f"连坐清空钩：{'过' if red_ok else '未过'}",
            *[ln for ln in log.splitlines() if ln.strip()][-4:],
        ],
        "table": {
            "headers": ["对拍项", "结果"],
            "rows": [
                ["只划非法波形", "过" if cut_ok else "未过"],
                ["连坐清空波形", "过" if red_ok else "未过"],
            ],
        },
        "ok": ok,
    }


def policy_view() -> dict:
    rule = batch_policy.current_policy()
    return {
        "title": "合装裁定口径",
        "summary": f"当前口径：{batch_policy.policy_label(rule)}",
        "lines": [
            f"连坐清空（{ALLRED}）：队列掺入任一非法作业，有效过关名册一律为空。",
            f"只划非法（{CUTBAD}）：仅摘非法作业名，合法作业不论排位全部留名。",
            "口径已落盘，冷启动后仍按同一口径裁定。",
        ],
        "table": {
            "headers": ["口径", "含义", "当前"],
            "rows": [
                [ALLRED, "连坐清空", "选用" if rule == ALLRED else ""],
                [CUTBAD, "只划非法", "选用" if rule == CUTBAD else ""],
            ],
        },
        "policy": rule,
        "ok": True,
    }


def switch_policy(policy: str) -> dict:
    if policy not in POLICIES:
        raise ValueError(f"未知合跑裁定口径：{policy!r}")
    batch_policy.save_policy(policy)
    return roster_view()


def roster_view() -> dict:
    """有效过关名册：全部合跑样本按当前口径裁定后的名册总表。"""
    rule = batch_policy.current_policy()
    details = batch_policy.judge_all(rule)
    rows = []
    for d in details:
        roster = "、".join(d["roster"]) if d["roster"] else "（空集）"
        rows.append([d["sample"], "含非法" if d["has_illegal"] else "全合法", roster])
    return {
        "title": "有效过关名册",
        "summary": f"当前口径【{batch_policy.policy_label(rule)}】下的合跑名册总表",
        "lines": [
            f"口径：{rule}（{batch_policy.policy_label(rule)}）",
            "名册只收自身单跑可亮绿且未被当前口径除名的作业。",
        ],
        "table": {
            "headers": ["合跑样本", "队列构成", "有效过关名册"],
            "rows": rows,
        },
        "details": details,
        "policy": rule,
        "ok": True,
    }


def roster_claims() -> dict[str, set[str]]:
    """各合跑样本的有效名册集合，供收字成列、奇偶裁定页互证。"""
    rule = batch_policy.current_policy()
    return {d["sample"]: set(d["roster"]) for d in batch_policy.judge_all(rule)}
