# -*- coding: utf-8 -*-
"""七轮节拍复现：扫描、收口、扫描、导出、演练、扫描、导出。

两阶段，一条命令可复现题面路径：

1. 路径复现（不依赖服务）：用 git 初始快照里的键值阶源文证明「扫描见缺口」
   （相等反射辅证 + 插入命中都带 sorry），再读当前工作树（补收口后）证明
   两处缺口已灭、空表查找落空始终已收口、键表长度卡点仍保留。
2. 七轮节拍（打在运行中的服务上，默认 http://127.0.0.1:13010）：
   严格按 扫描→收口→扫描→导出→演练(E05)→扫描→导出 执行，逐拍断言：
   - 每轮班况扫描次数只增不减；
   - 每拍门槛与导出同真假且全绿，三通道同世代；
   - 对读命中标题已收口，空表查找落空七轮向量轮初=轮末且为已收口；
   - 辅证匣与对读栏成对同票（主绿辅齐 / 辅齐主收）；
   - 导出正文含「插入命中卡点 · 已收口」与辅证同票行；
   - 演练 E05「插入命中未收口」收口后核对通过。

退出码：0 全过；2 路径复现失败；3 某节拍断言失败；4 服务不可达。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

BASE_DEFAULT = "http://127.0.0.1:13010"
BEATS = ["扫描", "收口", "扫描", "导出", "演练", "扫描", "导出"]
HIT_TITLE = "插入命中卡点"
NIL_TITLE = "空表查找落空"
AUX_TITLE = "相等反射辅证"
E05 = "E05"


def call(base: str, path: str, method: str = "GET", body: dict | None = None, timeout: int = 180) -> dict:
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fail(code: int, beat: str, msg: str, extra: dict | None = None) -> int:
    row = {"节拍": beat, "错": msg}
    if extra:
        row.update(extra)
    print(json.dumps(row, ensure_ascii=False), flush=True)
    return code


def reproduce_path() -> tuple[bool, dict]:
    """基线(git HEAD)见缺口 → 工作树补收口后再扫描。"""
    from app.scanner import ProofWorkspace  # noqa: E402

    ws = ProofWorkspace(ROOT / "proofs")
    try:
        base_text = subprocess.run(
            ["git", "show", "HEAD:proofs/Lemmastep/MapStep.lean"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except Exception as ex:  # noqa: BLE001
        return False, {"阶段": "路径复现", "错": f"无法取 git 基线源文: {ex}"}
    fixed_text = (ROOT / "proofs" / "Lemmastep" / "MapStep.lean").read_text(encoding="utf-8")

    base = {
        "相等反射辅证": ws.theorem_has_gap(base_text, "beq_refl_gap"),
        "插入命中卡点": ws.theorem_has_gap(base_text, "lookup_cons_hit_gap"),
        "空表查找落空": ws.theorem_has_gap(base_text, "lookup_nil"),
        "键表长度卡点(应保留)": ws.theorem_has_gap(base_text, "keys_length_gap"),
    }
    fixed = {
        "相等反射辅证": ws.theorem_has_gap(fixed_text, "beq_refl_gap"),
        "插入命中卡点": ws.theorem_has_gap(fixed_text, "lookup_cons_hit_gap"),
        "空表查找落空": ws.theorem_has_gap(fixed_text, "lookup_nil"),
        "键表长度卡点(应保留)": ws.theorem_has_gap(fixed_text, "keys_length_gap"),
    }
    ok = (
        base["相等反射辅证"] is True
        and base["插入命中卡点"] is True
        and base["空表查找落空"] is False
        and fixed["相等反射辅证"] is False
        and fixed["插入命中卡点"] is False
        and fixed["空表查找落空"] is False
        and fixed["键表长度卡点(应保留)"] is True
    )
    return ok, {"基线扫描": base, "补收口后扫描": fixed, "路径复现": "通过" if ok else "失败"}


def gate_all_green(check: dict) -> tuple[bool, dict]:
    gates = check.get("门槛") or {}
    return all(bool(g.get("通过")) for g in gates.values()), gates


def pair_for(check_or_aux: dict, title: str) -> dict | None:
    pairs = check_or_aux.get("同票对") or []
    return next((p for p in pairs if p.get("主标题") == title or p.get("辅标题") == title), None)


def vector_from_rows(rows: list[dict]) -> dict[str, str]:
    return {str(r.get("标题")): str(r.get("状态")) for r in rows}


_EXPORT_ROW_RE = re.compile(r"^- 〔[^〕]+〕(.+?) · (已收口|未收口|未找到) · 期望")


def vector_from_export(export: dict) -> dict[str, str]:
    vec: dict[str, str] = {}
    for ln in export.get("行") or []:
        m = _EXPORT_ROW_RE.match(str(ln.get("内容", "")))
        if m:
            vec[m.group(1)] = m.group(2)
    return vec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os_environ_base())
    ap.add_argument("--no-path", action="store_true", help="跳过 git 基线路径复现，只跑七轮节拍")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    if not args.no_path:
        ok, evidence = reproduce_path()
        print(json.dumps({"阶段": "路径复现", **evidence}, ensure_ascii=False), flush=True)
        if not ok:
            return 2

    try:
        health = call(base, "/api/health", timeout=10)
        if health.get("状态") != "正常":
            return fail(4, "启动", f"健康检查异常: {health}")
        n0 = int(call(base, "/api/status").get("扫描次数") or 0)
    except (urllib.error.URLError, OSError) as ex:
        print(json.dumps({"节拍": "启动", "错": f"服务不可达 {base}: {ex}"}, ensure_ascii=False), flush=True)
        return 4

    counts: list[int] = []
    stamps: list[str] = []
    vec_start: dict[str, str] | None = None
    vec_end: dict[str, str] | None = None
    round_log: list[dict] = []

    def status_count(beat: str) -> int:
        n = int(call(base, "/api/status").get("扫描次数") or 0)
        counts.append(n)
        round_log.append({"节拍": beat, "班况扫描次数": n})
        print(json.dumps({"节拍": beat, "班况扫描次数": n}, ensure_ascii=False), flush=True)
        return n

    # 节拍 1：扫描（对读栏快照 + 辅证匣成对打开互证）
    beat = BEATS[0]
    check1 = call(base, "/api/check/run", "POST", {})
    green, gates = gate_all_green(check1)
    ch = check1.get("对读通道") or {}
    if len(set(ch.values())) != 1:
        return fail(3, beat, "对读通道未同世代", {"通道": ch})
    if not green:
        return fail(3, beat, "门槛非全绿", {"门槛": {k: g.get("通过") for k, g in gates.items()}})
    rows1 = (check1.get("扫描") or {}).get("条目") or []
    vec_start = vector_from_rows(rows1)
    if vec_start.get(NIL_TITLE) != "已收口":
        return fail(3, beat, f"{NIL_TITLE} 轮初不是已收口: {vec_start.get(NIL_TITLE)}")
    p_hit = pair_for(check1.get("扫描") or {}, HIT_TITLE)
    if not p_hit or not p_hit.get("同票") or p_hit.get("主状态") != "已收口" or p_hit.get("辅状态") != "已收口":
        return fail(3, beat, "命中主辅未同票已收口", {"同票对": p_hit})
    aux1 = call(base, "/api/aux")
    aux_rows = aux1.get("辅证") or []
    aux_row = next((r for r in aux_rows if r.get("标题") == AUX_TITLE), None)
    if not aux_row or aux_row.get("状态") != "已收口":
        return fail(3, beat, f"辅证匣「{AUX_TITLE}」未齐", {"辅证": aux_row})
    p_aux = pair_for(aux1, AUX_TITLE)
    if not p_aux or not p_aux.get("同票"):
        return fail(3, beat, "辅证匣同票对不一致", {"同票对": p_aux})
    status_count(beat)

    # 节拍 2：收口（收口灯「跑收口」门闩票：异常缺口必须收口）
    beat = BEATS[1]
    check2 = call(base, "/api/check/run", "POST", {})
    green2, gates2 = gate_all_green(check2)
    scan2 = check2.get("扫描") or {}
    if not green2:
        return fail(3, beat, "收口后门闩非全绿", {"门槛": {k: g.get("通过") for k, g in gates2.items()}, "异常条目": scan2.get("异常条目")})
    if scan2.get("异常条目"):
        return fail(3, beat, "收口后仍有异常条目", {"异常条目": scan2.get("异常条目")})
    if not (gates2.get("异常缺口") or {}).get("通过"):
        return fail(3, beat, "异常缺口门未过")
    status_count(beat)

    # 节拍 3：扫描（补收口后再扫描；对读命中已收口、空表查找仍已收口；向量不变）
    beat = BEATS[2]
    check3 = call(base, "/api/check/run", "POST", {})
    rows3 = (check3.get("扫描") or {}).get("条目") or []
    vec3 = vector_from_rows(rows3)
    if vec3.get(HIT_TITLE) != "已收口":
        return fail(3, beat, f"再扫描命中未收口: {vec3.get(HIT_TITLE)}")
    if vec3.get(NIL_TITLE) != "已收口":
        return fail(3, beat, f"再扫描空表查找落空被误标: {vec3.get(NIL_TITLE)}")
    if vec3 != vec_start:
        return fail(3, beat, "轮初→第三次扫描状态向量发生变化", {"差异": sorted(set(vec3.items()) ^ set(vec_start.items()))})
    aux3 = call(base, "/api/aux")
    if not any(r.get("标题") == AUX_TITLE and r.get("状态") == "已收口" for r in aux3.get("辅证") or []):
        return fail(3, beat, "再扫描辅证匣辅助仍未齐")
    status_count(beat)

    # 节拍 4：导出（含命中标题已收口 + 辅证同票行；导出与门槛同真假）
    beat = BEATS[3]
    exp4 = call(base, "/api/export/summary")
    if not exp4.get("整包通过") or not exp4.get("门槛全绿"):
        return fail(3, beat, "导出未随门槛通过", {"整包通过": exp4.get("整包通过"), "门槛全绿": exp4.get("门槛全绿")})
    text4 = exp4.get("正文") or ""
    hit_line = next((ln.get("内容", "") for ln in exp4.get("行") or [] if HIT_TITLE in str(ln.get("内容", "")) and "〔P04〕" in str(ln.get("内容", ""))), "")
    if HIT_TITLE not in hit_line or "已收口" not in hit_line:
        return fail(3, beat, "导出未含命中标题已收口", {"命中行": hit_line})
    if "辅证同票" not in text4 or AUX_TITLE not in text4:
        return fail(3, beat, "导出缺辅证同票互证行")
    stamp4 = next((str(ln.get("内容", "")) for ln in exp4.get("行") or [] if str(ln.get("内容", "")).startswith("时间")), "")
    stamps.append(stamp4)
    vec4 = vector_from_export(exp4)
    if vec4 != vec_start:
        return fail(3, beat, "导出向量与轮初不一致", {"差异": sorted(set(vec4.items()) ^ set((vec_start or {}).items()))})
    status_count(beat)

    # 节拍 5：演练 E05「插入命中未收口」收口后通过
    beat = BEATS[4]
    drill = call(base, "/api/drill/run", "POST", {"编号": E05})
    result = drill.get("结果") or {}
    if result.get("编号") != E05 or result.get("标题") != "插入命中未收口":
        return fail(3, beat, "演练回执标题/编号不符", {"结果": result})
    if not result.get("核对通过"):
        return fail(3, beat, "E05 收口后演练未通过", {"结果": result})
    if not (result.get("核对") or {}).get("已收口"):
        return fail(3, beat, "E05 核对项「已收口」非真", {"核对": result.get("核对")})
    dg = drill.get("门槛") or {}
    if not all(bool(g.get("通过")) for g in dg.values()):
        return fail(3, beat, "演练响应门槛非全绿", {"门槛": {k: g.get("通过") for k, g in dg.items()}})
    status_count(beat)

    # 节拍 6：扫描（演练后再扫描，向量仍与轮初一致）
    beat = BEATS[5]
    check6 = call(base, "/api/check/run", "POST", {})
    rows6 = (check6.get("扫描") or {}).get("条目") or []
    vec6 = vector_from_rows(rows6)
    if vec6 != vec_start:
        return fail(3, beat, "演练后扫描向量与轮初不一致", {"差异": sorted(set(vec6.items()) ^ set((vec_start or {}).items()))})
    if vec6.get(NIL_TITLE) != "已收口":
        return fail(3, beat, f"第六拍空表查找落空状态异常: {vec6.get(NIL_TITLE)}")
    status_count(beat)

    # 节拍 7：导出（七轮末向量 vs 轮初；空表查找落空仍已收口；时间戳可区分）
    beat = BEATS[6]
    exp7 = call(base, "/api/export/summary")
    if not exp7.get("整包通过"):
        return fail(3, beat, "末拍导出未通过")
    text7 = exp7.get("正文") or ""
    hit_line7 = next((ln.get("内容", "") for ln in exp7.get("行") or [] if HIT_TITLE in str(ln.get("内容", "")) and "〔P04〕" in str(ln.get("内容", ""))), "")
    if HIT_TITLE not in hit_line7 or "已收口" not in hit_line7:
        return fail(3, beat, "末拍导出未含命中标题已收口", {"命中行": hit_line7})
    stamp7 = next((str(ln.get("内容", "")) for ln in exp7.get("行") or [] if str(ln.get("内容", "")).startswith("时间")), "")
    stamps.append(stamp7)
    vec_end = vector_from_export(exp7)
    if vec_end != vec_start:
        return fail(3, beat, "七轮末状态向量与轮初不一致", {"差异": sorted(set(vec_end.items()) ^ set((vec_start or {}).items()))})
    if vec_end.get(NIL_TITLE) != "已收口":
        return fail(3, beat, "空表查找落空七轮末不是已收口")
    status_count(beat)

    # 班况扫描次数：七拍逐拍推进（每轮至少 +1，实际含该拍各端点扫描）
    deltas = [counts[i] - (n0 if i == 0 else counts[i - 1]) for i in range(len(counts))]
    if any(d <= 0 for d in deltas):
        return fail(3, "班况", "存在扫描次数未推进的轮次", {"轮初": n0, "逐轮": counts, "增量": deltas})
    if len(set(stamps)) != len(stamps):
        return fail(3, "导出", "两次导出时间戳不可区分", {"时间戳": stamps})

    print(
        json.dumps(
            {
                "结果": "SEVEN_ROUNDS_OK",
                "节拍序列": BEATS,
                "轮初扫描次数": n0,
                "七轮扫描次数": counts,
                "逐轮增量": deltas,
                "导出时间戳": stamps,
                "空表查找落空向量": vec_end.get(NIL_TITLE),
                "命中行": hit_line7,
                "状态向量一致": vec_end == vec_start,
                "演练E05": "核对通过",
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return 0


def os_environ_base() -> str:
    import os

    return os.environ.get("LEMMASTEP_BASE") or BASE_DEFAULT


if __name__ == "__main__":
    sys.exit(main())
