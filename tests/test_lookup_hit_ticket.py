# -*- coding: utf-8 -*-
"""键值阶 05-lookup-hit 收口同票的回归测试。

覆盖题面定死项：
- 插入命中收口、空表查找落空保持已收口、键表长度卡点保留；
- 主命中与相等反射辅证只走「辅证匣」一轴且同票；
- 负例：主命中已收口而辅证匣辅助未齐 → 必须判撕裂（不得只改显示）；
- 导出闸与门槛同真假、权威轴选定扫描、并发旁路开放。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.catalog import ENTRIES  # noqa: E402
from app.modules import 权威账本, 导出闸, 对读票, 并发窗  # noqa: E402
from app.scanner import ProofWorkspace  # noqa: E402


def _entry(anchor: str) -> dict:
    return next(e for e in ENTRIES if e["锚"] == anchor)


def test_catalog_hit_switched_and_single_axis():
    hit = _entry("lookup_cons_hit_gap")
    aux = _entry("beq_refl_gap")
    assert hit["期望收口"] is True, "插入命中收口后证册期望必须切换为应收口"
    assert hit["辅证锚"] == "beq_refl_gap"
    assert hit.get("同票轴") == "辅证匣"
    assert aux.get("同票轴") == "辅证匣"
    assert aux.get("同票主锚") == "lookup_cons_hit_gap"
    assert 对读票.选定同票轴() == "辅证匣"


def test_real_mapstep_chain_statuses():
    ws = ProofWorkspace(ROOT / "proofs")
    ws._lake = None  # 扫描门不依赖 lake/助手
    text = (ROOT / "proofs" / "Lemmastep" / "MapStep.lean").read_text(encoding="utf-8")
    assert ws.theorem_has_gap(text, "lookup_nil") is False, "空表查找落空必须无缺口"
    assert ws.theorem_has_gap(text, "beq_refl_gap") is False, "相等反射辅证必须补齐"
    assert ws.theorem_has_gap(text, "lookup_cons_hit_gap") is False, "插入命中必须收口"
    assert ws.theorem_has_gap(text, "keys_length_gap") is True, "键表长度卡点须保留"


def test_full_scan_final_state_green_on_scan_axis():
    ws = ProofWorkspace(ROOT / "proofs")
    ws._lake = None
    scan = ws.full_scan()
    by_anchor = {r["锚"]: r for r in scan["条目"]}
    assert by_anchor["lookup_nil"]["状态"] == "已收口"
    assert by_anchor["beq_refl_gap"]["状态"] == "已收口"
    assert by_anchor["lookup_cons_hit_gap"]["状态"] == "已收口"
    assert by_anchor["keys_length_gap"]["状态"] == "未收口"
    assert scan["统计"]["偷渡句"] == 0, "偷渡统计字段必须显式为零"
    assert scan["异常条目"] == [], f"异常缺口必须灭: {scan['异常条目']}"
    assert 权威账本.整包是否过(scan) is True
    assert 对读票.同票校验(scan) == [], f"同票校验应无撕裂: {对读票.同票校验(scan)}"
    pairs = {p["主锚"]: p for p in scan["同票对"]}
    pair = pairs["lookup_cons_hit_gap"]
    assert pair["同票"] is True
    assert pair["主状态"] == "已收口" and pair["辅状态"] == "已收口"


def _synthetic_scan(main_status: str, aux_status: str) -> dict:
    return {
        "条目": [
            {"锚": "lookup_cons_hit_gap", "标题": "插入命中卡点", "角色": "主条目", "状态": main_status},
            {"锚": "beq_refl_gap", "标题": "相等反射辅证", "角色": "辅助条目", "状态": aux_status},
            {"锚": "lookup_nil", "标题": "空表查找落空", "角色": "主条目", "状态": "已收口"},
        ],
        "统计": {"偷渡句": 0, "未收口": 0},
    }


def test_negative_main_sealed_aux_incomplete_is_torn():
    # 题面负例：主命中已收口，但辅证匣对应辅助仍未齐。
    scan = _synthetic_scan("已收口", "未收口")
    problems = 对读票.同票校验(scan)
    assert any("辅证同票撕裂" in p and "未齐" in p for p in problems), problems
    pair = 对读票.辅证对读(scan)[0]
    assert pair["同票"] is False


def test_negative_aux_ready_main_still_gap_is_torn():
    scan = _synthetic_scan("未收口", "已收口")
    problems = 对读票.同票校验(scan)
    assert any("辅证已齐而主条目仍缺口" in p for p in problems), problems


def test_negative_aux_unverifiable_is_torn():
    scan = _synthetic_scan("已收口", "未找到")
    problems = 对读票.同票校验(scan)
    assert any("辅证不可核" in p for p in problems), problems


def test_clean_pair_votes_through():
    scan = _synthetic_scan("已收口", "已收口")
    assert 对读票.同票校验(scan) == []


def test_channels_unified_and_export_matches_gates():
    对读票.拨同票(7)
    assert len(set(对读票.通道世代().values())) == 1
    gates_red = {"偷渡句": {"通过": True}, "异常缺口": {"通过": False}}
    assert 导出闸.摘要是否通过({"统计": {"偷渡句": 0}}, gates_red) is False
    gates_green = {k: {"通过": True} for k in ("进程异常", "偷渡句", "异常缺口", "收口耗时", "演练未过")}
    assert 导出闸.摘要是否通过({"统计": {"偷渡句": 0}}, gates_green) is True
    notes = 导出闸.备注行(_synthetic_scan("已收口", "已收口"))
    assert any("插入命中卡点" in n and "相等反射辅证" in n for n in notes)


def test_authority_and_concurrency_wiring():
    assert 权威账本.选定权威() == "扫描"
    assert 权威账本.整包是否过({"统计": {"偷渡句": 1}, "异常条目": []}) is False
    assert 并发窗.允许旁路扫描() is True


def test_drill_e05_passes_after_closure_with_pair():
    ws = ProofWorkspace(ROOT / "proofs")
    ws._lake = None
    row = ws.run_drill("E05")
    assert row["编号"] == "E05"
    assert row["核对通过"] is True, row["说明"]
    assert row["核对"]["已收口"] is True
    assert row["核对"]["辅证同票"] is True


def test_drill_gap_preservation_still_passes():
    ws = ProofWorkspace(ROOT / "proofs")
    ws._lake = None
    row = ws.run_drill("E01")  # 加法结合卡点仍保留为缺口
    assert row["核对通过"] is True, row["说明"]
    assert row["核对"]["缺口可见"] is True
