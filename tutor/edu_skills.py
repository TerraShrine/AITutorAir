#!/usr/bin/env python3
"""教育方法技能包接入层（skills/education-skills/）。

manifest.json 列出 11 个方法型技能（苏格拉底提问、支架式教学、成长型思维、主动回忆、
费曼技巧、错因诊断、可视化优先、最近发展区、学习动机、考试焦虑、家长沟通）。
学生在提问里流露出学习状态/方法需求（“错题总是错”“考前焦虑”“背了就忘”“不想学”…）时，
按关键词匹配 1 个最相关的技能，把「核心做法 + 话术示例」注入 system prompt，纯离线、零成本。
普通学科题不命中、不加 token。
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PKG_DIR = ROOT / "skills" / "education-skills"
MANIFEST_PATH = PKG_DIR / "manifest.json"

# 口语化/同义说法补充（manifest 里没有的词）
EXTRA_KEYWORDS: dict[str, list[str]] = {
    "exam-anxiety": ["睡不着", "心慌", "怕考不好", "考试紧张", "一考试就", "心态崩"],
    "motivation": ["不想学", "没动力", "不想写作业", "提不起劲", "拖延症", "坚持不下去"],
    "growth-mindset": ["学不会", "我太笨", "没天赋", "不是学数学的料", "考砸了", "想放弃"],
    "error-diagnosis": ["总是错", "又错了", "为什么老错", "老是在这错", "改错"],
    "active-recall": ["记不住", "背了就忘", "背了就忘", "怎么背", "复习方法", "怎么复习"],
    "feynman": ["讲不清", "说不明白", "好像懂了但不会做", "懂是懂了不会做", "听懂了但", "听懂了不会", "上课听懂了"],
    "parent-talk": ["孩子", "家长", "爸爸", "妈妈"],
}

# 太泛/跨语境的词：命中也不算，避免每道题都注入（如物理“压力”“分层液体”、作文“为什么”）
_STOP = {
    "为什么", "理解", "提示", "支持", "进度", "复习", "诊断", "示范", "难度", "选题",
    "图表", "图示", "压力", "分层", "记忆", "知识", "沟通", "家人", "家庭作业", "学习计划",
}

_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {"mtime": 0.0, "manifest": None, "texts": {}}


def _load() -> dict[str, Any]:
    try:
        mt = MANIFEST_PATH.stat().st_mtime
    except OSError:
        return {"skills": []}
    if _CACHE["manifest"] is not None and _CACHE["mtime"] == mt:
        return _CACHE["manifest"]
    with _LOCK:
        try:
            data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"skills": []}
        _CACHE["mtime"] = mt
        _CACHE["manifest"] = data
        _CACHE["texts"] = {}
        return data


def _skill_text(skill: dict[str, Any]) -> str:
    rel = str(skill.get("path") or "")
    if not rel:
        return ""
    p = PKG_DIR / rel
    key = str(p)
    with _LOCK:
        if key in _CACHE["texts"]:
            return _CACHE["texts"][key]
    try:
        txt = p.read_text(encoding="utf-8-sig")
    except Exception:
        txt = ""
    with _LOCK:
        _CACHE["texts"][key] = txt
    return txt


def _strip_frontmatter(text: str) -> str:
    s = (text or "").lstrip("\ufeff").strip()
    if s.startswith("---"):
        m = re.match(r"^---\s*\n.*?\n---\s*\n?", s, flags=re.S)
        if m:
            s = s[m.end():].strip()
    return s


def match(question: str, limit: int = 1) -> list[dict[str, Any]]:
    """按学生这句话里的学习状态/方法关键词匹配教育技能；普通学科题返回空。"""
    q = re.sub(r"\s+", " ", str(question or "")).strip()
    if len(q) < 2:
        return []
    data = _load()
    scored: list[tuple[float, dict[str, Any]]] = []
    for sk in data.get("skills", []) or []:
        if not isinstance(sk, dict):
            continue
        score = 0.0
        kws = list(sk.get("keywords") or []) + list(EXTRA_KEYWORDS.get(str(sk.get("id") or ""), []))
        for kw in kws:
            k = str(kw or "").strip()
            if not k or k in _STOP:
                continue
            if k.lower() in q.lower():
                score += max(2.0, len(k) * 1.2)
        name = str(sk.get("name") or "")
        if name and name in q:
            score += 4.0
        if score >= 2.3:
            scored.append((score, sk))
    scored.sort(key=lambda x: -x[0])
    out = []
    for sc, sk in scored[:limit]:
        d = dict(sk)
        d["score"] = round(sc, 2)
        out.append(d)
    return out


def prompt_block(question: str, max_chars: int = 900) -> tuple[str, dict[str, Any]]:
    """返回可注入 system prompt 的教育技能块（只命中才注入；≤max_chars）。"""
    hits = match(question, limit=1)
    if not hits:
        return "", {}
    sk = hits[0]
    txt = _strip_frontmatter(_skill_text(sk))
    if not txt:
        return "", {}
    # 去掉“来源”段，控制长度
    txt = re.split(r"\n##\s*来源", txt, maxsplit=1)[0].strip()
    if len(txt) > max_chars:
        txt = txt[:max_chars].rstrip() + "…"
    name = str(sk.get("name") or sk.get("id") or "")
    block = (
        f"\n\n【教育方法技能（本地技能包命中：{name}；只作为你这一轮的教学方式参考，"
        "不要向学生提及技能名、来源或后台字样；若与当前 Socratic 输出契约冲突，以契约为准）】\n"
        + txt
    )
    return block, {"id": str(sk.get("id") or ""), "name": name, "score": sk.get("score", 0)}


def stats() -> dict[str, Any]:
    data = _load()
    skills = data.get("skills", []) or []
    missing = [s.get("id") for s in skills if not (PKG_DIR / str(s.get("path") or "")).exists()]
    return {"count": len(skills), "missing": missing, "dir": str(PKG_DIR)}


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "我一做错题就粗心，订正也静不下心，怎么办"
    blk, meta = prompt_block(q)
    print("query:", q)
    print("meta:", meta)
    print("block chars:", len(blk))
    print(blk[:600])