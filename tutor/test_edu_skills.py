#!/usr/bin/env python3
"""离线自检：教育方法技能包（skills/education-skills）匹配与引擎注入。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import board
import edu_skills

FAILED: list[str] = []


def check(cond: bool, msg: str) -> None:
    if cond:
        print("PASS " + msg)
    else:
        print("FAIL " + msg)
        FAILED.append(msg)


# ---------- 1. 技能包完整性 ----------
st = edu_skills.stats()
check(st["count"] >= 11 and not st["missing"], f"教育技能包 ≥11 个且文件齐全（{st['count']} 个，缺 {st['missing']}）")
man = json.loads((ROOT / "skills" / "education-skills" / "manifest.json").read_text(encoding="utf-8"))
ids = {s["id"] for s in man["skills"]}
for want in ("socratic-questioning", "scaffolding", "growth-mindset", "active-recall", "feynman",
             "error-diagnosis", "visual-first", "zpd", "motivation", "exam-anxiety", "parent-talk"):
    check(want in ids, f"manifest 含 {want}")
for s in man["skills"]:
    txt = (ROOT / "skills" / "education-skills" / s["path"]).read_text(encoding="utf-8")
    check(("## 核心做法" in txt or "## 核心做法" in txt) and "## 来源" in txt and "http" in txt,
          f"{s['id']}: 有核心做法与来源 URL")
    check(bool(s.get("keywords")) and bool(s.get("one_line")), f"{s['id']}: manifest 字段齐")

# ---------- 2. 匹配 ----------
cases = [
    ("我错题总是粗心，订正也静不下心，怎么办", "error-diagnosis"),
    ("考前很焦虑睡不着", "exam-anxiety"),
    ("背了就忘怎么复习", "active-recall"),
    ("我不想学，没动力", "motivation"),
    ("上课听懂了但做题不会", "feynman"),
    ("妈妈总催我写作业怎么办", "parent-talk"),
    ("我学不会，是不是没天赋", "growth-mindset"),
]
for q, want in cases:
    hits = edu_skills.match(q)
    got = hits[0]["id"] if hits else ""
    check(got == want, f"「{q}」→ {want}（实际 {got or '无'}）")

for q in ("第3题求导数", "物理压力怎么算", "化学分液漏斗怎么用", "正方体求二面角", "伏安法测电阻"):
    check(not edu_skills.match(q), f"普通学科题不误注入：「{q}」")

block, meta = edu_skills.prompt_block("我错题总是粗心，订正也静不下心，怎么办", max_chars=900)
check(meta.get("id") == "error-diagnosis" and len(block) <= 1200 and "【教育方法技能" in block
      and "## 来源" not in block and "http" not in block, "prompt_block 命中错因诊断且去掉来源、控制长度")
blk0, meta0 = edu_skills.prompt_block("第3题求导数")
check(blk0 == "" and meta0 == {}, "未命中返回空块")

# ---------- 3. 引擎注入 ----------
cfg = dict(board.DEFAULT_CONFIG)
cfg.update({"voice_reply": False, "kb_enabled": False, "qtypes_enabled": True, "socratic_enabled": True})
eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
eng.api_key = ""; eng._write_request_log = lambda rec: None; eng.store = None  # type: ignore
meta_e = {}
msgs = eng._build_messages("我错题总是粗心，订正也静不下心，怎么办", "F", None, meta_out=meta_e)
sys_e = msgs[0]["content"]
check(meta_e.get("edu_skill") == "error-diagnosis" and "【教育方法技能（本地技能包命中：错因归类诊断" in sys_e,
      "引擎在 system prompt 注入教育方法技能块并记录 meta.edu_skill")

meta_n = {}
msgs_n = eng._build_messages("求函数 f(x)=x^3-3x 的单调区间", "F", None, meta_out=meta_n)
check(meta_n.get("edu_skill") == "" and "【教育方法技能" not in msgs_n[0]["content"],
      "普通数学题不注入教育技能块")

# 可以关闭
cfg2 = dict(cfg); cfg2["edu_skills_enabled"] = False
eng2 = board.BoardEngine(cfg2, callbacks=None, enable_idle=False)
eng2.api_key = ""; eng2._write_request_log = lambda rec: None; eng2.store = None  # type: ignore
meta_off = {}
msgs_off = eng2._build_messages("考前很焦虑睡不着", "F", None, meta_out=meta_off)
check(meta_off.get("edu_skill") == "" and "【教育方法技能" not in msgs_off[0]["content"],
      "edu_skills_enabled=false 时不注入")

print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})"))
if FAILED:
    for f in FAILED:
        print("  - " + f)
    raise SystemExit(1)