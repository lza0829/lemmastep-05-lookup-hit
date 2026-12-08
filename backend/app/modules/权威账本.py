# -*- coding: utf-8 -*-
"""收口算不算过的权威账。

选定「扫描」轴：权威判定跟同一次扫描集合走——偷渡句必须为 0，
且「异常条目」为空（允许证册显式保留的期望未收口卡点，如键表长度及其它阶卡点）。

「助手」轴要求全库未收口为 0，与题面「保留邻卡点 / 七轮只收口键值命中链」
互斥，且依赖 lake/lean；题面定死「助手不可用也不能空过扫描门」，故不选。
"""
from __future__ import annotations

from typing import Any


def 选定权威() -> str:
    """返回 '扫描' 或 '助手'。本仓定死走扫描轴。"""
    return "扫描"


def 整包是否过(scan: dict[str, Any]) -> bool | None:
    axis = 选定权威()
    if axis not in ("扫描", "助手"):
        return None
    smuggle = int((scan.get("统计") or {}).get("偷渡句") or 0)
    if smuggle != 0:
        return False
    if axis == "扫描":
        return not bool(scan.get("异常条目"))
    # 助手轴：全库未收口必须为 0（邻卡点也得收），与「保留期望未收口」题面互斥
    return int((scan.get("统计") or {}).get("未收口") or 0) == 0
