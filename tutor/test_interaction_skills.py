#!/usr/bin/env python3
"""r9 互动技能（H11/H12/H7）离线自检：台账注入 + 学科判定 + 默认兜底组件 + 白名单一致。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import interaction_skills as isk  # noqa: E402
import board  # noqa: E402

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


st = isk.stats()
check(st["ledger_entries"] == 297, f"五科台账共 297 条（{st['ledger_entries']}）")
check(st["new_learned"] == 284, f"new_learned 共 284 条（{st['new_learned']}）")
exp = {"math": (112, 106), "chinese": (36, 34), "english": (36, 35), "physics": (57, 55), "chemistry": (56, 54)}
for subj, (n, nw) in exp.items():
    got = st["subjects"][subj]
    check(got["entries"] == n and got["new_learned"] == nw, f"{subj}: {n} 条 / new_learned {nw}（实际 {got}）")

# 学科判定
cases = {
    "三角函数 y=sin x 图像": "math",
    "斜面受力分析求加速度": "physics",
    "酸碱中和滴定曲线": "chemistry",
    "《登高》意象赏析": "chinese",
    "一般现在时和过去时区别": "english",
}
for q, want in cases.items():
    got = isk.subject_of(q)
    check(got == want, f"subject_of({q!r}) == {want}（实际 {got}）")

# 提示块：按学科注入对应组件与参数提示
for q, needle in (
    ("三角函数图像怎么画", "unit_circle"),
    ("斜面受力分析求加速度", "mechanics_slope"),
    ("化学平衡移动方向", "equilibrium"),
    ("古诗词意象赏析", "poetry_timeline"),
    ("英语时态的区别", "tense_switch"),
):
    blk = isk.prompt_block(q)
    check(needle in blk and "```widget" in blk, f"prompt_block({q!r}) 含 {needle} 与 widget 契约")
    check(len(blk) <= 1400, f"prompt_block({q!r}) 长度 ≤1400（{len(blk)}）")

blk_empty = isk.prompt_block("你好")
check(blk_empty == "", "无学科线索时返回空串（不打扰解题）")

# 兜底：五科默认组件都在 WIDGET_TYPES 白名单里
for subj in ("math", "physics", "chemistry", "chinese", "english"):
    fb = isk.fallback_widget("随便", subject=subj)
    check(bool(fb) and fb.get("type") in board.WIDGET_TYPES, f"fallback_widget[{subj}] → {fb and fb.get('type')} 在白名单")
    check("示例互动" in str((fb or {}).get("title", "")) + str((fb or {}).get("note", "")), f"fallback[{subj}] 标有「示例互动」")

# 台账 widget 名全部可映射到可渲染类型
unmapped: list[str] = []
for subj in isk.LEDGER_FILES:
    for e in isk.load_ledger(subj):
        w = isk.map_widget(str(e.get("widget") or ""), subj)
        if w not in board.WIDGET_TYPES:
            unmapped.append(f"{subj}:{e.get('widget')}→{w}")
check(not unmapped, f"台账全部 widget 映射到白板可渲染类型（未映射 {unmapped[:5]}，共 {len(unmapped)}）")

# 注入接线：board.py 在 system prompt 拼装处调用 prompt_block，_on_done 有兜底
src = (HERE / "board.py").read_text(encoding="utf-8")
check("interaction_skills.prompt_block(" in src, "board.py system prompt 注入 prompt_block")
check("interaction_skills.fallback_widget(" in src, "board.py _on_done 有学科默认互动兜底")
check("互动技能（r9）" in src or "互动技能（r9）" in isk.prompt_block("三角函数"), "提示块标题带 r9 互动技能")

# H13：预思考延伸到互动
for q, needle in (("三角函数 y=sin x 图像", "unit_circle"), ("斜面受力分析求加速度", "mechanics_slope"),
                  ("化学平衡移动方向", "equilibrium"), ("古诗词意象赏析", "poetry_timeline"),
                  ("英语时态的区别", "tense_switch")):
    pb = isk.prethink_block(q)
    check(bool(pb) and "后台已备互动方案" in pb and needle in pb, f"prethink_block({q!r}) 含 {needle} 与「后台已备互动方案」")
    check(len(pb) <= 700, f"prethink_block({q!r}) 长度 ≤700（{len(pb)}）")
check(isk.prethink_block("你好") == "", "无学科线索时 prethink_block 返回空串")
check("interaction_skills.prethink_block(" in src, "board.py 预思考命中处注入 prethink_block")

passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)