#!/usr/bin/env python3
"""MiniSkydive 题型技能库：匹配题型 → 生成具体化的讲解提示（含互动图形指令），并记录未匹配题型供后续沉淀。"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "skills" / "question_types.json"
PENDING_PATH = ROOT / "skills" / "pending_types.jsonl"
_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {"mtime": 0.0, "data": None}


def _load() -> dict[str, Any]:
    try:
        mtime = REGISTRY_PATH.stat().st_mtime
    except OSError:
        return {"types": [], "widget_guide": ""}
    if _CACHE.get("data") is not None and _CACHE.get("mtime") == mtime:
        return _CACHE["data"]
    with _LOCK:
        try:
            data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"types": [], "widget_guide": ""}
        _CACHE["mtime"] = mtime
        _CACHE["data"] = data
        return data


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", str(s or "")).lower()


def match(question: str, limit: int = 1) -> list[dict[str, Any]]:
    """按关键词长度加权匹配题型；返回得分最高的前 limit 个题型。"""
    q = _norm(question)
    if len(q) < 2:
        return []
    data = _load()
    scored: list[tuple[float, dict[str, Any]]] = []
    for t in data.get("types", []):
        if not isinstance(t, dict):
            continue
        score = 0.0
        name = _norm(t.get("name", ""))
        if name and name in q:
            score += 12
        for kw in t.get("keywords", []) or []:
            k = _norm(kw)
            if k and k in q:
                score += max(2.0, len(k) * 1.2)
        ex = t.get("exclude") or []
        if any(_norm(x) in q for x in ex):
            continue
        # 3 字关键词（二面角/伏安法/滴定管…）×1.2=3.6 应能单独命中；2 字关键词（空间/证明）不单独触发
        if score >= 3.5:
            scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    out = []
    for sc, t in scored[:limit]:
        d = dict(t)
        d["score"] = round(sc, 2)
        out.append(d)
    return out


def prompt_block(question: str, include_widget: bool = True) -> tuple[str, list[dict[str, Any]]]:
    """返回要追加到 system prompt 的题型具体化提示，以及命中的题型列表。"""
    hits = match(question, limit=1)
    if not hits:
        return "", []
    t = hits[0]
    data = _load()
    lines = [
        "",
        "",
        "【题型技能（本地题型库自动匹配，请按这个题型的讲法具体化呈现；仍遵守默认启发模式/要答案才给答案）】",
        f"题型：{t.get('name','')}（{t.get('subject','')}）",
    ]
    if t.get("prompt_hint"):
        lines.append("讲法要点：" + str(t["prompt_hint"]))
    if t.get("must_teach"):
        lines.append("必须讲到：" + "；".join(str(x) for x in t["must_teach"]))
    if t.get("common_pitfalls"):
        lines.append("要顺手点破的易错点：" + "；".join(str(x) for x in t["common_pitfalls"]))
    if include_widget and t.get("visual") and data.get("widget_guide"):
        lines.append(
            "互动图形（本题型已标记为可视化，必须遵守）：请在正文最后务必附上一个 ```widget 代码块，不要省略、不要改成文字描述；"
            "JSON 要合法、简短（点不超过 6 个），图形必须能拖动且与本题思路直接相关。格式如下："
            + str(data["widget_guide"])
        )
    return "\n".join(lines), hits


def note_unmatched(question: str) -> None:
    """没有匹配到题型时记录到待归纳列表（本地、离线，最多保留最近 300 条）。"""
    q = re.sub(r"\s+", " ", str(question or "")).strip()
    if len(q) < 6 or len(q) > 220:
        return
    # 过滤“记住/忘记”等系统指令与过泛的句子
    if re.match(r"^(记住|忘记|忘掉|删除记忆)", q):
        return
    if not re.search(r"[\u4e00-\u9fff]{4,}|[a-zA-Z]{4,}", q):
        return
    try:
        PENDING_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            lines: list[str] = []
            if PENDING_PATH.exists():
                try:
                    lines = PENDING_PATH.read_text(encoding="utf-8").splitlines()[-299:]
                except Exception:
                    lines = []
            rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "question": q}
            lines.append(json.dumps(rec, ensure_ascii=False))
            PENDING_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass


def stats() -> dict[str, Any]:
    data = _load()
    return {"types": len(data.get("types", [])), "path": str(REGISTRY_PATH)}


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "二次方程两根都大于1求参数范围"
    block, hits = prompt_block(q)
    print("query:", q)
    for h in hits:
        print("hit:", h["id"], h["name"], h["score"], "visual=", h.get("visual"))
    print("block chars:", len(block))
    print(block[:600])