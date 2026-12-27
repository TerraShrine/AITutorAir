#!/usr/bin/env python3
"""MiniSkydive 本地知识库检索（纯离线、无第三方依赖）。

读取 knowledge/chunks.jsonl（由 tools/build_kb.py 构建），用中文二元组 + 英文词做轻量 BM25 检索，
按问题关键词返回最相关的教材/方法论/易混点/错题解析片段，供 board.py 注入 DeepSeek 提示词。
"""
from __future__ import annotations

import json
import math
import os
import pickle
import re
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
KB_DIR = ROOT / "knowledge"
CHUNKS_PATH = KB_DIR / "chunks.jsonl"
CACHE_PATH = KB_DIR / ".index_cache.pkl"
CACHE_VERSION = 5

# 常见口水词二元组：不参与检索，避免“怎么做/这道题”之类把无关切片拉进来
STOP_TERMS = {
    "怎么", "么做", "这道", "道题", "这道", "道题", "一下", "帮我", "我看", "看看", "看看", "什么", "为什", "么是",
    "可以", "这个", "那个", "的是", "是不", "不是", "请问", "如何", "怎样", "多少", "求解", "解答", "答案", "思路",
    "提示", "过程", "题目", "题怎", "告诉", "给我", "一个", "我们", "你们", "现在", "应该", "需要", "么办", "么样",
    "请问", "我想", "想问", "问一", "一道", "这是", "这是", "里怎", "里这", "给我", "一些", "一点", "不要", "别太",
    "不用", "直接", "然后", "接着", "再给", "如果", "但是", "因为", "所以", "就是", "还是", "或者", "以及", "关于",
    "不会", "懂了", "没懂", "没听", "明白", "老师", "同学", "孩子", "我的", "你帮", "请帮", "帮我看", "看一下",
    "请", "的", "了", "吗", "呢", "吧", "啊", "呀", "和", "与", "在", "是", "有", "把", "被", "给", "让", "对", "就",
    "说法", "法正", "正确", "确的", "下列", "列说", "选项", "选哪", "哪项", "哪一", "一项", "看第", "第题", "这一", "一题",
    "看这", "题思", "道题", "这道", "看看", "一下", "帮我", "思路", "解法", "过程", "答案", "怎么", "什么", "为什么",
}
# 不参与索引的单字（太常见，容易把“第19题”之类匹配到所有带“题”的段落）
STOP_SINGLE = set("题的了吗呢吧啊呀我你他她它们是在有和与就都也很还又再给帮看问说做想要能会可以这那哪什怎对错多少几个")

SUBJECT_HINTS = {
    "数学": r"函数|方程|不等式|集合|向量|几何|三角|数列|导数|复数|概率|对数|指数|抛物|双曲|椭圆|圆|根|定义域|值域|单调|奇偶|零点|面积|体积|直线|平面|角|sin|cos|tan|log",
    "物理": r"力|加速度|速度|位移|牛顿|电场|磁场|电流|电压|电阻|功率|动能|势能|动量|冲量|圆周|万有引力|机械能|压强|浮力|摩擦力|弹簧|超重|失重|碰撞|简谐|波|光",
    "化学": r"化学|反应|离子|氧化|还原|化合价|方程式|mol|摩尔|溶液|沉淀|气体|酸碱|盐|金属|非金属|有机|官能团|电子式|元素周期",
    "英语": r"英语|单词|词组|短语|语法|从句|时态|完形|阅读|写作|作文|翻译|english|grammar|vocab",
    "语文": r"语文|文言|古诗|诗歌|默写|鉴赏|现代文|论证|修辞|病句|成语|作文",
    "历史": r"历史|朝代|革命|战争|条约|制度|改革|思想|运动|工业|古代|近代",
}

_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
_ALNUM_RE = re.compile(r"[a-zA-Z0-9]{2,}")


def tokenize(text: str) -> list[str]:
    """中文连续字符转二元组（单字段保留单字），英文/数字保留整词。"""
    out: list[str] = []
    for seg in _CJK_RE.findall(str(text or "")):
        if len(seg) == 1:
            if seg not in STOP_TERMS and seg not in STOP_SINGLE:
                out.append(seg)
            continue
        for i in range(len(seg) - 1):
            bg = seg[i:i + 2]
            if bg not in STOP_TERMS:
                out.append(bg)
    for w in _ALNUM_RE.findall(str(text or "")):
        w = w.lower()
        if w.isdigit() and len(w) < 3:  # 单/双位数字不参与检索（题号、页码噪声太多）
            continue
        out.append(w)
    return out


def guess_subject(question: str) -> str | None:
    q = str(question or "")
    best, best_n = None, 0
    for subj, pat in SUBJECT_HINTS.items():
        n = len(re.findall(pat, q, flags=re.I))
        if n > best_n:
            best, best_n = subj, n
    return best if best_n >= 1 else None


class KnowledgeBase:
    def __init__(self, chunks_path: Path = CHUNKS_PATH) -> None:
        self.chunks_path = Path(chunks_path)
        self.docs: list[dict[str, Any]] = []
        self.tokens: list[set[str]] = []
        self.df: dict[str, int] = {}
        self.loaded = False
        self.load_error = ""
        self._lock = threading.Lock()

    def _read_chunks(self) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        if not self.chunks_path.exists():
            return docs
        with self.chunks_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    docs.append(json.loads(line))
                except Exception:
                    continue
        return docs

    def load(self) -> bool:
        if self.loaded:
            return bool(self.docs)
        with self._lock:
            if self.loaded:
                return bool(self.docs)
            if not self.chunks_path.exists():
                self.load_error = f"知识库文件不存在：{self.chunks_path}"
                self.loaded = True
                return False
            try:
                mtime = self.chunks_path.stat().st_mtime
                cache = None
                if CACHE_PATH.exists():
                    try:
                        with CACHE_PATH.open("rb") as f:
                            cache = pickle.load(f)
                    except Exception:
                        cache = None
                if isinstance(cache, dict) and cache.get("version") == CACHE_VERSION and cache.get("mtime") == mtime:
                    self.docs = cache["docs"]
                    self.tokens = [set(t) for t in cache["tokens"]]
                    self.df = cache["df"]
                else:
                    self.docs = self._read_chunks()
                    self.tokens = []
                    self.df = {}
                    for d in self.docs:
                        # 标题/主题权重更高：在元数据字段上多算一次
                        meta = f"{d.get('title','')} {d.get('topic','')} {d.get('lesson','')} {d.get('chapter','')}"
                        toks = set(tokenize(d.get("text", ""))) | set(tokenize(meta))
                        self.tokens.append(toks)
                        for t in toks:
                            self.df[t] = self.df.get(t, 0) + 1
                    try:
                        tmp = CACHE_PATH.with_suffix(".pkl.tmp")
                        with tmp.open("wb") as f:
                            pickle.dump({"version": CACHE_VERSION, "mtime": mtime, "docs": self.docs,
                                         "tokens": [list(t) for t in self.tokens], "df": self.df}, f)
                        os.replace(tmp, CACHE_PATH)
                    except Exception:
                        pass
            except Exception as exc:
                self.load_error = f"{type(exc).__name__}: {exc}"
                self.docs, self.tokens, self.df = [], [], {}
            self.loaded = True
            return bool(self.docs)

    def warm_up(self) -> None:
        try:
            self.load()
        except Exception:
            pass

    def search(self, question: str, k: int = 3, max_chars_per_hit: int = 230) -> list[dict[str, Any]]:
        if not self.load():
            return []
        q = str(question or "").strip()
        if len(q) < 3:
            return []
        q_terms = list(dict.fromkeys(tokenize(q)))
        if not q_terms:
            return []
        n_docs = len(self.docs)
        idf = {t: math.log((n_docs + 1) / (self.df.get(t, 0) + 1)) + 1.0 for t in q_terms}
        subj_hint = guess_subject(q)
        scored: list[tuple[float, int]] = []
        qset = set(q_terms)
        for idx, dtoks in enumerate(self.tokens):
            hit = qset & dtoks
            if not hit:
                continue
            score = 0.0
            for t in hit:
                # 稀有词（df 小）权重更高；过长文档轻微归一化
                score += idf[t]
            if len(hit) < 2 and len(q_terms) >= 4:
                score *= 0.55  # 只命中一个二元组时降权，避免误召回
            d = self.docs[idx]
            if subj_hint and d.get("subject") == subj_hint:
                score *= 1.25
            if d.get("source_type") in ("教材", "知识点", "易混辨析", "粗心陷阱", "原题精讲"):
                score *= 1.08
            scored.append((score, idx))
        if not scored:
            return []
        scored.sort(reverse=True)
        top_score = scored[0][0]
        # 动态阈值：太弱的相关不要（省 token，也避免答非所问）
        min_score = max(3.2, top_score * 0.42)
        hits: list[dict[str, Any]] = []
        for score, idx in scored[: max(k * 4, 12)]:
            if len(hits) >= k:
                break
            if score < min_score:
                break
            d = dict(self.docs[idx])
            d["score"] = round(score, 3)
            text = d.get("text", "")
            snippet = text[:max_chars_per_hit]
            if len(text) > max_chars_per_hit:
                # 尽量截到命中词附近
                pos = -1
                for t in q_terms:
                    p = text.find(t)
                    if p >= 0 and (pos < 0 or p < pos):
                        pos = p
                if pos > max_chars_per_hit * 0.6:
                    start = max(0, pos - 60)
                    snippet = text[start:start + max_chars_per_hit]
                    if start > 0:
                        snippet = "…" + snippet
                if len(text) > len(snippet):
                    snippet = snippet.rstrip() + "…"
            d["snippet"] = snippet
            hits.append(d)
        return hits

    def context_for(self, question: str, k: int = 3, max_chars: int = 760) -> tuple[str, list[dict[str, Any]]]:
        hits = self.search(question, k=k)
        if not hits:
            return "", []
        lines: list[str] = []
        used = 0
        for h in hits:
            meta = f"{h.get('subject','')}·{h.get('source_type','')}·{h.get('title','')}"
            if h.get("page"):
                meta += f" P{h['page']}"
            line = f"- [{meta}] {h.get('snippet','')}"
            if used + len(line) > max_chars and lines:
                break
            lines.append(line)
            used += len(line)
        header = ("【本地知识库检索片段（离线教材/方法论/易混点；只作背景参考，若与题面或最新教材表述冲突，以试卷题面为准；"
                  "不要向学生提及“知识库/检索”这些后台字样）】")
        return header + "\n" + "\n".join(lines), hits

    def stats(self) -> dict[str, Any]:
        self.load()
        by_type: dict[str, int] = {}
        for d in self.docs:
            t = d.get("source_type", "?")
            by_type[t] = by_type.get(t, 0) + 1
        return {"loaded": self.loaded, "docs": len(self.docs), "by_type": by_type,
                "chars": sum(len(d.get("text", "")) for d in self.docs), "error": self.load_error}


_KB_SINGLETON: KnowledgeBase | None = None
_KB_LOCK = threading.Lock()


def get_kb() -> KnowledgeBase:
    global _KB_SINGLETON
    if _KB_SINGLETON is None:
        with _KB_LOCK:
            if _KB_SINGLETON is None:
                _KB_SINGLETON = KnowledgeBase()
    return _KB_SINGLETON


def search(question: str, k: int = 3) -> list[dict[str, Any]]:
    return get_kb().search(question, k=k)


def context_for(question: str, k: int = 3, max_chars: int = 760) -> tuple[str, list[dict[str, Any]]]:
    return get_kb().context_for(question, k=k, max_chars=max_chars)


def warm_up() -> None:
    get_kb().warm_up()


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "二次方程根的分布 判别式 对称轴"
    kb = get_kb()
    ctx, hits = kb.context_for(q)
    print("stats:", kb.stats())
    print("query:", q)
    print("hits:", len(hits))
    for h in hits:
        print(f"  [{h['score']}] {h['subject']}·{h['source_type']}·{h['title']}: {h['snippet'][:90]}")
    print("context chars:", len(ctx))