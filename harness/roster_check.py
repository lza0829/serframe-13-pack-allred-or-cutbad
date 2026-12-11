"""名册互证：收字成列、奇偶裁定页对各份合跑作业的过关说法，
必须与通关并卷上的有效过关名册完全对得上账。

单份成帧作业的通过判定口径不变：作业自身能否亮绿仍由夹具的 ok/bad
（即 batch_policy.BatchJob.solo_ok）决定。互证层只约束“合跑本轮”页面
对外宣称哪些作业算过关——名册之外的作业一律不得宣称本轮过关。
"""

from __future__ import annotations

from harness import batch_policy


def per_job_claims(policy: str | None = None) -> list[dict]:
    """收字成列 / 奇偶裁定页对每套合跑样本里每份作业的本轮过关宣称。

    宣称规则：作业自身单跑可亮绿，且仍在当前口径的有效名册内，
    页面才允许写“过”；否则写“划名”或“单跑不亮绿”。
    """
    rule = policy or batch_policy.current_policy()
    claims: list[dict] = []
    for sample in batch_policy.SAMPLES:
        detail = batch_policy.judge_sample(sample, rule)
        roster = set(detail["roster"])
        for job in detail["jobs"]:
            if not job["solo_ok"]:
                claim = "单跑不亮绿"
            elif job["name"] in roster:
                claim = "过"
            else:
                claim = "划名"
            claims.append(
                {
                    "sample": sample,
                    "job": job["name"],
                    "solo_ok": job["solo_ok"],
                    "on_roster": job["on_roster"],
                    "claim": claim,
                    "claimed_pass": claim == "过",
                }
            )
    return claims


def claimed_pass_names(policy: str | None = None) -> dict[str, set[str]]:
    """每个合跑样本被收字/奇偶页宣称本轮过关的作业名集合。"""
    out: dict[str, set[str]] = {s: set() for s in batch_policy.SAMPLES}
    for c in per_job_claims(policy):
        if c["claimed_pass"]:
            out[c["sample"]].add(c["job"])
    return out


def crosscheck(policy: str | None = None) -> dict:
    """对账：页面宣称集合必须逐样本等于有效名册集合。"""
    rule = policy or batch_policy.current_policy()
    roster = {d["sample"]: set(d["roster"])
              for d in batch_policy.judge_all(rule)}
    claims = claimed_pass_names(rule)
    mismatches: list[dict] = []
    for sample in batch_policy.SAMPLES:
        if claims[sample] != roster[sample]:
            mismatches.append(
                {
                    "sample": sample,
                    "roster": sorted(roster[sample]),
                    "claimed": sorted(claims[sample]),
                }
            )
    return {
        "policy": rule,
        "ok": not mismatches,
        "mismatches": mismatches,
        "roster": {k: sorted(v) for k, v in roster.items()},
        "claims": {k: sorted(v) for k, v in claims.items()},
    }


def crosscheck_view() -> dict:
    result = crosscheck()
    rule = result["policy"]
    if result["ok"]:
        lines = [
            f"口径【{batch_policy.policy_label(rule)}】下，收字成列与奇偶裁定页",
            "宣称的过关作业与有效过关名册逐样本一致，账面对齐。",
        ]
    else:
        lines = ["名册页与收字页说法不一："]
        for m in result["mismatches"]:
            lines.append(
                f"{m['sample']}：名册={m['roster']} 页面宣称={m['claimed']}"
            )
    rows = []
    for sample in batch_policy.SAMPLES:
        rows.append(
            [
                sample,
                "、".join(result["roster"][sample]) or "（空集）",
                "、".join(result["claims"][sample]) or "（空集）",
                "对齐" if result["claims"][sample] == result["roster"][sample]
                else "对不上",
            ]
        )
    return {
        "title": "名册互证",
        "summary": "名册与收字页账面对齐" if result["ok"] else "名册互证未过",
        "lines": lines,
        "table": {
            "headers": ["合跑样本", "有效名册", "收字/奇偶页宣称", "对账"],
            "rows": rows,
        },
        "ok": result["ok"],
    }
