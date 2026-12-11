"""合跑裁定验收：

覆盖：
1. 不少于四套合跑样本（实际 8 套，含纯单份对照 + 两合法一非法的头/中/尾
   + 一合法两非法的头/中/尾）。
2. 同一“两合法 + 一非法”样本上，连坐清空 => 空集，只划非法 => 保留两份
   合法名称，两种规则结果截然不同。
3. 只划非法下，非法作业排位（头/中/尾）不得把合法名称挤掉。
4. 规则切换到对面，有效过关名册整表互换。
5. 冷启动（重新从落盘文件加载）后口径不变。
6. 单份成帧作业的通过判定口径不被改动。
7. 邻签槽位独立会话不被合跑改写；双线程并行读取维持原貌。
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harness import batch_policy as bp
from harness import dual_slot

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _isolated_policy_file(tmp_path, monkeypatch):
    """每套用例使用独立落盘文件，避免污染真实 data/runs。"""
    policy_file = tmp_path / "batch_policy.json"
    monkeypatch.setattr(bp, "POLICY_FILE", policy_file)
    yield policy_file


def _names(sample: str):
    return [j.name for j in bp.load_jobs(sample)]


def test_sample_count_at_least_four():
    # 合跑形态 + 纯单份对照，合计不得少于四套
    assert len(bp.SAMPLES) >= 4
    for sample in bp.SAMPLES:
        assert bp.load_jobs(sample)  # 每套夹具都可解析且非空


def test_solo_verdict_unchanged():
    # 单份成帧作业的通过判定口径不许改动：ok/bad 原样读入
    clean = bp.load_jobs("solo_clean")
    assert len(clean) == 1 and clean[0].solo_ok is True
    bad = bp.load_jobs("solo_bad")
    assert len(bad) == 1 and bad[0].solo_ok is False and bad[0].illegal is True


def test_solo_samples_identical_under_both_rules():
    # 纯单份对照在两种规则下名册一致，规则只管合跑队列
    cut = bp.effective_roster(bp.load_jobs("solo_clean"), bp.CUTBAD)
    red = bp.effective_roster(bp.load_jobs("solo_clean"), bp.ALLRED)
    assert cut == red == ["job_alpha"]
    cut_bad = bp.effective_roster(bp.load_jobs("solo_bad"), bp.CUTBAD)
    red_bad = bp.effective_roster(bp.load_jobs("solo_bad"), bp.ALLRED)
    assert cut_bad == red_bad == []


def test_two_good_one_bad_rules_sharply_distinct():
    # 同一“两份合法 + 一份非法”样本：空集 vs 保留两份合法名称
    for sample in ("two_good_bad_head", "two_good_bad_mid", "two_good_bad_tail"):
        jobs = bp.load_jobs(sample)
        red = bp.effective_roster(jobs, bp.ALLRED)
        cut = bp.effective_roster(jobs, bp.CUTBAD)
        assert red == [], f"{sample}: 连坐清空必须为空集"
        assert sorted(cut) == ["job_green_mid", "job_green_tail"] or \
            sorted(cut) == ["job_green_head", "job_green_tail"] or \
            sorted(cut) == ["job_green_head", "job_green_mid"]
        assert len(cut) == 2
        assert red != cut  # 两种规则结果必须截然不同


def test_allred_always_empty_with_any_illegal_placement():
    # 连坐清空：非法在头/中/尾，名册一律为空
    mixed = [
        "two_good_bad_head",
        "two_good_bad_mid",
        "two_good_bad_tail",
        "one_good_two_bad_head",
        "one_good_two_bad_mid",
        "one_good_two_bad_tail",
    ]
    for sample in mixed:
        jobs = bp.load_jobs(sample)
        assert bp.effective_roster(jobs, bp.ALLRED) == []


def test_cutbad_keeps_only_green_regardless_of_placement():
    # 只划非法：只留真正合格的作业，非法排位不得挤掉合法名称
    expected = {
        "two_good_bad_head": {"job_green_mid", "job_green_tail"},
        "two_good_bad_mid": {"job_green_head", "job_green_tail"},
        "two_good_bad_tail": {"job_green_head", "job_green_mid"},
        "one_good_two_bad_head": {"job_green_only"},
        "one_good_two_bad_mid": {"job_green_middle"},
        "one_good_two_bad_tail": {"job_green_last"},
    }
    for sample, want in expected.items():
        jobs = bp.load_jobs(sample)
        got = set(bp.effective_roster(jobs, bp.CUTBAD))
        assert got == want, f"{sample}: {got} != {want}"
        # 名册顺序保持队列原序，非法名一律不在册
        green_in_order = [j.name for j in jobs if j.solo_ok]
        assert bp.effective_roster(jobs, bp.CUTBAD) == green_in_order


def test_cutbad_drops_every_illegal_name():
    for sample in bp.SAMPLES:
        detail = bp.judge_sample(sample, bp.CUTBAD)
        illegal_names = {j["name"] for j in detail["jobs"] if j["illegal"]}
        assert illegal_names.isdisjoint(set(detail["roster"]))


def test_policy_swap_flips_whole_table():
    # 规则切换到对面，所有含非法样本的名册整表互换
    sample = "two_good_bad_mid"
    jobs = bp.load_jobs(sample)
    bp.save_policy(bp.ALLRED)
    under_red = bp.effective_roster(jobs)
    bp.save_policy(bp.CUTBAD)
    under_cut = bp.effective_roster(jobs)
    assert under_red == [] and under_cut == ["job_green_head", "job_green_tail"]
    # 全部样本的整表对比
    table_red = {d["sample"]: d["roster"] for d in bp.judge_all(bp.ALLRED)}
    table_cut = {d["sample"]: d["roster"] for d in bp.judge_all(bp.CUTBAD)}
    for sample in bp.SAMPLES:
        jobs = bp.load_jobs(sample)
        has_illegal = any(j.illegal for j in jobs)
        has_green = any(j.solo_ok for j in jobs)
        if has_illegal:
            assert table_red[sample] == []
        if has_illegal and has_green:
            # 同时含合法与非法作业：两种口径名册必须整表互换
            assert table_red[sample] != table_cut[sample]
        elif not has_green:
            # 全员非法：两种口径下名册都为空，属正确行为而非口径失效
            assert table_red[sample] == table_cut[sample] == []
        else:
            assert table_red[sample] == table_cut[sample]


def test_cold_start_keeps_policy(_isolated_policy_file):
    # 落盘后模拟冷启动：新“进程视角”只通过 current_policy() 读盘
    for rule in (bp.ALLRED, bp.CUTBAD):
        bp.save_policy(rule)
        reloaded = json.loads(Path(bp.POLICY_FILE).read_text(encoding="utf-8"))
        assert reloaded == {"policy": rule}
        assert bp.current_policy() == rule
        sample = "one_good_two_bad_mid"
        roster = bp.effective_roster(bp.load_jobs(sample))
        if rule == bp.ALLRED:
            assert roster == []
        else:
            assert roster == ["job_green_middle"]


def test_default_policy_is_cutbad_when_no_file():
    assert bp.current_policy() == bp.CUTBAD


def test_reject_unknown_policy():
    with pytest.raises(ValueError):
        bp.save_policy("batch_mystery")
    with pytest.raises(ValueError):
        bp.effective_roster(bp.load_jobs("solo_clean"), "nope")


def test_neighbor_slots_unaffected_by_batch_run(tmp_path, monkeypatch):
    # 邻签槽位：只跑合法单份作业的独立会话，名册与收字成列不受合跑牵连
    slot_root = tmp_path / "fixtures"
    (slot_root / "slot_a_line").mkdir(parents=True)
    (slot_root / "slot_b_line").mkdir(parents=True)
    (slot_root / "slot_a_line" / "bytes.txt").write_text("11\n22\n33\n", encoding="utf-8")
    (slot_root / "slot_b_line" / "bytes.txt").write_text("AA\nBB\nCC\n", encoding="utf-8")
    monkeypatch.setattr(dual_slot, "FIX", slot_root)

    before = dual_slot.probe_parallel()
    # 跑一轮含非法作业的合跑，并来回切换裁定口径
    bp.save_policy(bp.ALLRED)
    bp.judge_all()
    bp.save_policy(bp.CUTBAD)
    bp.judge_all()
    after = dual_slot.probe_parallel()

    assert before["ok"] and after["ok"]
    assert before["a"] == after["a"] == ["11", "22", "33"]
    assert before["b"] == after["b"] == ["AA", "BB", "CC"]
    assert before["a"] != before["b"]


def test_dual_thread_parallel_reads_stay_private(tmp_path, monkeypatch):
    # 邻线禁串页旁路的名册读数：双线程并行读取维持原貌
    slot_root = tmp_path / "fixtures"
    (slot_root / "slot_a_line").mkdir(parents=True)
    (slot_root / "slot_b_line").mkdir(parents=True)
    (slot_root / "slot_a_line" / "bytes.txt").write_text("01\n02\n", encoding="utf-8")
    (slot_root / "slot_b_line" / "bytes.txt").write_text("F1\nF2\n", encoding="utf-8")
    monkeypatch.setattr(dual_slot, "FIX", slot_root)

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1 = pool.submit(dual_slot.probe_parallel)
        r2 = pool.submit(dual_slot.probe_parallel)
        p1, p2 = r1.result(), r2.result()

    for probe in (p1, p2):
        assert probe["ok"]
        assert probe["a"] == ["01", "02"]
        assert probe["b"] == ["F1", "F2"]
        assert probe["a"] != probe["b"]
