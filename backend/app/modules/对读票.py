# -*- coding: utf-8 -*-
"""对读栏与卡点台/导出同票。

接线后三通道（卡点台 / 对读栏 / 导出）始终拨到同一世代，且同一次扫描快照
驱动台、对读与导出。键值阶「插入命中」主票与「相等反射辅证」只走通一轴：

* 轴「辅证匣」（本仓选定并接线）：辅证状态跟辅证匣可核条目
  ``beq_refl_gap`` 的扫描结果走；主条目 ``lookup_cons_hit_gap`` 声明
  ``辅证锚``。主绿而辅不可核/未齐、或辅齐而主仍缺口，都判同票撕裂。
* 轴「主票内嵌反射证」：未接线、不允许并行走通，避免一主两票。

``同票校验`` 返回非空字符串列表即表示撕裂，调用方据此把「异常缺口」门染红。
"""
from __future__ import annotations

from typing import Any

from ..catalog import ENTRIES

# 三通道默认同世代；每次门闩评估再由 main 拨到当前扫描世代（扫描次数）。
_通道名: tuple[str, ...] = ("卡点台", "对读栏", "导出")
_通道世代: dict[str, int] = {name: 1 for name in _通道名}

# 唯一允许走通的同票轴；其它轴（如主票内嵌反射证）一律不接线。
ACTIVE_VOTE_AXIS = "辅证匣"


def 选定同票轴() -> str:
    """返回当前接线的辅证同票轴。"""
    return ACTIVE_VOTE_AXIS


def 通道世代() -> dict[str, int]:
    return dict(_通道世代)


def 拨同票(世代: int | None = None) -> None:
    """把三通道拨到同一世代。

    传 None 时只做「归一同值」而不改变当前世代（供导出闸在同快照内复用）。
    """
    target = _通道世代.get("导出", 1) if 世代 is None else int(世代)
    for k in list(_通道世代):
        _通道世代[k] = target


def _index_rows(rows: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_anchor = {str(r.get("锚")): r for r in rows if r.get("锚")}
    by_title = {str(r.get("标题")): r for r in rows if r.get("标题")}
    return by_anchor, by_title


def _pair_verdict(
    main: dict[str, Any] | None,
    aux: dict[str, Any] | None,
    main_title: str,
    aux_title: str,
) -> dict[str, Any]:
    """判定一对主/辅条目是否同票。"""
    if main is None or aux is None:
        return {
            "同票": False,
            "原因": "对读缺行",
            "主状态": (main or {}).get("状态", "缺失"),
            "辅状态": (aux or {}).get("状态", "缺失"),
        }
    main_status = str(main.get("状态") or "")
    aux_status = str(aux.get("状态") or "")
    main_sealed = main_status == "已收口"
    aux_verifiable = aux_status in ("已收口", "未收口")
    aux_sealed = aux_status == "已收口"

    if not aux_verifiable:
        reason = f"辅证不可核（辅证匣状态={aux_status}）"
    elif main_sealed and not aux_sealed:
        # 题面负例：主命中已收口，但辅证匣对应辅助仍未齐。
        reason = f"主命中已收口而辅证匣辅助未齐（主={main_status}，辅={aux_status}）"
    elif aux_sealed and not main_sealed:
        reason = f"辅证已齐而主条目仍缺口（主={main_status}，辅={aux_status}）"
    elif main_sealed and aux_sealed:
        reason = "主辅同票已收口"
    else:
        reason = f"主辅同票未收口（主={main_status}，辅={aux_status}）"
    return {
        "同票": main_sealed == aux_sealed and aux_verifiable,
        "原因": reason,
        "主状态": main_status,
        "辅状态": aux_status,
    }


def 辅证对读(scan: dict[str, Any]) -> list[dict[str, Any]]:
    """列出全部「主条目→辅证匣条目」同票对，供对读栏/辅证匣/导出互证。"""
    rows = scan.get("条目") or []
    by_anchor, by_title = _index_rows(rows)
    pairs: list[dict[str, Any]] = []
    for e in ENTRIES:
        aux_anchor = e.get("辅证锚")
        if not aux_anchor:
            continue
        axis = str(e.get("同票轴", ACTIVE_VOTE_AXIS))
        main_meta = e
        aux_meta = next((x for x in ENTRIES if x.get("锚") == aux_anchor), None)
        aux_title = str((aux_meta or {}).get("标题") or aux_anchor)
        if axis != ACTIVE_VOTE_AXIS:
            # 只许走通一轴：未选定的轴不出对读结论。
            pairs.append(
                {
                    "轴": axis,
                    "主锚": e["锚"],
                    "主标题": e["标题"],
                    "辅锚": aux_anchor,
                    "辅标题": aux_title,
                    "主状态": "未接线",
                    "辅状态": "未接线",
                    "同票": False,
                    "判定": "同票轴未接线",
                }
            )
            continue
        main = by_anchor.get(e["锚"]) or by_title.get(e["标题"])
        aux = by_anchor.get(str(aux_anchor)) or by_title.get(aux_title)
        verdict = _pair_verdict(main, aux, e["标题"], aux_title)
        pairs.append(
            {
                "轴": axis,
                "主锚": e["锚"],
                "主标题": e["标题"],
                "辅锚": str(aux_anchor),
                "辅标题": aux_title,
                "主状态": verdict["主状态"],
                "辅状态": verdict["辅状态"],
                "同票": bool(verdict["同票"]),
                "判定": verdict["原因"],
            }
        )
    return pairs


def 同票校验(scan: dict[str, Any]) -> list[str]:
    """返回撕裂说明列表；空列表表示三通道同世代且主辅同票。"""
    problems: list[str] = []
    gens = set(_通道世代.values())
    if len(gens) > 1:
        problems.append(f"台对读导出世代撕裂:{_通道世代}")
    rows = scan.get("条目") or []
    if not rows:
        problems.append("同票快照空")
        return problems
    for pair in 辅证对读(scan):
        if not pair["同票"]:
            problems.append(
                f"辅证同票撕裂:{pair['主标题']}⇄{pair['辅标题']}:{pair['判定']}"
            )
    return problems


def 快照指纹(scan: dict[str, Any]) -> str:
    rows = scan.get("条目") or []
    parts = [f"{r.get('标题')}={r.get('状态')}" for r in rows]
    return "|".join(parts)
