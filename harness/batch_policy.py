"""合跑裁定：多份成帧作业装入同一队列后，通关并卷上的有效过关名册怎么裁。

两种口径（policies/ 下的策略轴）：
- batch_allred  连坐清空：队列里只要有一份非法，有效过关名册一律为空，
  其余作业即便各自单跑能亮绿也不得留名。
- batch_cutbad  只划非法：仅把非法作业移出名册，自身能够亮绿的合法作业
  全部继续保留，且不受非法作业所处排位（头/中/尾）影响。

单份成帧作业的通过判定口径不在本模块改动：作业的单跑判定直接从夹具的
ok/bad 标记读入，本模块只负责“合跑队列名册”这一层的裁定。

裁定口径落盘在 data/runs/batch_policy.json，冷启动后仍按同一口径执行。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data" / "fixtures" / "batch_runs"
RUNS = ROOT / "data" / "runs"
POLICY_FILE = RUNS / "batch_policy.json"

ALLRED = "batch_allred"   # 连坐清空
CUTBAD = "batch_cutbad"   # 只划非法
POLICIES = (ALLRED, CUTBAD)
_POLICY_LABELS = {
    ALLRED: "连坐清空",
    CUTBAD: "只划非法",
}

# 合跑样本（合跑形态 + 纯单份对照，合计不少于四套）
SAMPLES = (
    "solo_clean",
    "solo_bad",
    "two_good_bad_head",
    "two_good_bad_mid",
    "two_good_bad_tail",
    "one_good_two_bad_head",
    "one_good_two_bad_mid",
    "one_good_two_bad_tail",
)


@dataclass(frozen=True)
class BatchJob:
    """一份成帧作业在合跑队列里的记录。

    solo_ok 是该作业“单独运行单份成帧作业”时的通过判定，
    口径与既有单跑对拍一致，这里只读取、不改写。
    """

    name: str
    solo_ok: bool

    @property
    def illegal(self) -> bool:
        # 止位规则非法的作业，单跑即不能亮绿
        return not self.solo_ok


def load_jobs(sample: str) -> list[BatchJob]:
    path = FIX / f"{sample}.txt"
    jobs: list[BatchJob] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            raise ValueError(f"合跑夹具 {sample} 存在残行：{raw!r}")
        name, verdict = parts[0], parts[1].lower()
        if verdict not in ("ok", "bad"):
            raise ValueError(f"合跑夹具 {sample} 判定标记非法：{verdict!r}")
        jobs.append(BatchJob(name=name, solo_ok=(verdict == "ok")))
    if not jobs:
        raise ValueError(f"合跑夹具 {sample} 为空")
    return jobs


def current_policy() -> str:
    """读取当前裁定口径；未落盘时默认只划非法，并补写落盘。"""
    if POLICY_FILE.exists():
        data = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
        policy = str(data.get("policy", "")).strip()
        if policy in POLICIES:
            return policy
    return CUTBAD


def save_policy(policy: str) -> str:
    """切换裁定口径并落盘，冷启动后仍紧扣该口径。"""
    if policy not in POLICIES:
        raise ValueError(f"未知合跑裁定口径：{policy!r}")
    RUNS.mkdir(parents=True, exist_ok=True)
    POLICY_FILE.write_text(
        json.dumps({"policy": policy}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return policy


def policy_label(policy: str) -> str:
    return _POLICY_LABELS[policy]


def effective_roster(jobs: list[BatchJob], policy: str | None = None) -> list[str]:
    """按所选口径裁定有效过关名册。

    连坐清空：任一作业非法 => 名册为空集。
    只划非法：名册 = 全部自身单跑可亮绿的作业名，非法作业一律摘名，
    合法名称不会被非法作业的排位（头/中/尾）挤掉。
    """
    rule = policy or current_policy()
    if rule not in POLICIES:
        raise ValueError(f"未知合跑裁定口径：{rule!r}")
    green = [j.name for j in jobs if j.solo_ok]
    if rule == CUTBAD:
        return green
    # ALLRED：队列掺入任一非法作业，整册清空
    if any(j.illegal for j in jobs):
        return []
    return green


def judge_sample(sample: str, policy: str | None = None) -> dict:
    """对一套合跑样本出裁定明细，供通关并卷与收字成列互证。"""
    rule = policy or current_policy()
    jobs = load_jobs(sample)
    roster = effective_roster(jobs, rule)
    return {
        "sample": sample,
        "policy": rule,
        "policy_label": _POLICY_LABELS[rule],
        "jobs": [
            {
                "name": j.name,
                "solo_ok": j.solo_ok,
                "illegal": j.illegal,
                "on_roster": j.name in roster,
            }
            for j in jobs
        ],
        "roster": roster,
        "has_illegal": any(j.illegal for j in jobs),
    }


def judge_all(policy: str | None = None) -> list[dict]:
    rule = policy or current_policy()
    return [judge_sample(sample, rule) for sample in SAMPLES]
