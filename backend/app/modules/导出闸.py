# -*- coding: utf-8 -*-
"""导出摘要与门槛同快照、同真假。

接线后：``摘要是否通过`` 与门槛全绿同真假（异常缺口红则摘要不得通过），
并在导出时刻调用对读票把三通道拨到同世代；``备注行`` 输出主辅同票对，
让导出正文自带「命中标题已收口 ⇄ 辅证匣条目已收口」的互证记录。
"""
from __future__ import annotations

from typing import Any

from . import 对读票


def 摘要是否通过(scan: dict[str, Any], gates: dict[str, Any]) -> bool:
    # 导出与门槛同票：先归一对读通道，再与全部门闩同真假。
    对读票.拨同票()
    return bool(gates) and all(bool(g.get("通过")) for g in (gates or {}).values())


def 备注行(scan: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for pair in 对读票.辅证对读(scan):
        if pair["同票"] and pair["主状态"] == "已收口":
            lines.append(
                f"辅证同票（轴：{pair['轴']}）：{pair['主标题']} · 已收口 ⇄ "
                f"辅证匣「{pair['辅标题']}」· {pair['辅状态']} —— {pair['判定']}"
            )
        else:
            lines.append(
                f"辅证同票撕裂（轴：{pair['轴']}）：{pair['主标题']} · {pair['主状态']} ⇄ "
                f"辅证匣「{pair['辅标题']}」· {pair['辅状态']} —— {pair['判定']}"
            )
    return lines
