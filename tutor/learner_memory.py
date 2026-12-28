#!/usr/bin/env python3
"""学习者记忆 L1 / L2 / L3（r10：吸收 DeepTutor「可检视的终身个性化记忆」思路，独立实现）。

设计要点（全部本地文件，纯离线，不联网、无向量库、无账号）：
- **L1 轨迹** `learner_l1.jsonl`：只追加的学习事件（提问 / 当场批改 / 练习 / 会话结束），每条带 id、时间、学科、知识点、判定、错因、证据文本。
- **L2 事实** `learner_l2.json`：按「学科 + 知识点」聚合成可编辑的事实条目：掌握状态、连续答对、错因计数、下次复习时间（简化间隔表：1 / 2 / 4 / 7 / 15 / 30 天，答错 12 小时），每条保留 evidence（L1 事件 id）。
- **L3 概括** `learner_l3.json`：跨条目的学习画像（各科近期掌握度、最该补的薄弱点、常见错因分布、今日到期复习），供每次提问拼成 ≤420 字注入块。

数据目录：环境变量 `SKYDIVE_LEARNER_DIR` 或 `~/Library/Application Support/SkydiveTutor/learner`。
所有函数遇到损坏/缺失文件都优雅降级为空，不影响解题主链路。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()

ERROR_TYPES = ("概念", "方法", "计算", "审题", "表达")
# 连续答对次数 → 下次复习间隔（天）；首次答对 1 天后再见
INTERVALS_D = (1.0, 2.0, 4.0, 7.0, 15.0, 30.0)
WRONG_INTERVAL_D = 0.5
MASTER_STREAK = 3

ERROR_ALIASES: dict[str, str] = {
    "概念不清": "概念", "概念": "概念",
    "方法不会": "方法", "方法": "方法",
    "计算错误": "计算", "计算失误": "计算", "计算": "计算",
    "审题": "审题", "漏读": "审题", "审题失误": "审题", "读题": "审题",
    "表达": "表达", "表达不规范": "表达", "书写": "表达",
}


def data_dir() -> Path:
    env = str(os.environ.get("SKYDIVE_LEARNER_DIR") or "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / "Library" / "Application Support" / "SkydiveTutor" / "learner"


def _l1_path() -> Path:
    return data_dir() / "learner_l1.jsonl"


def _l2_path() -> Path:
    return data_dir() / "learner_l2.json"


def _l3_path() -> Path:
    return data_dir() / "learner_l3.json"


def _now() -> _dt.datetime:
    return _dt.datetime.now()


def _iso(dt: _dt.datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _parse_ts(s: Any) -> _dt.datetime | None:
    try:
        return _dt.datetime.strptime(str(s or "")[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def normalize_error_type(raw: Any) -> str:
    t = re.sub(r"\s+", "", str(raw or ""))
    if not t or t in ("无", "none", "-", "—", "N/A"):
        return ""
    if t in ERROR_ALIASES:
        return ERROR_ALIASES[t]
    for k, v in ERROR_ALIASES.items():
        if k and k in t:
            return v
    for v in ERROR_TYPES:
        if v in t:
            return v
    return ""


def _clean_topic(s: Any, max_chars: int = 28) -> str:
    t = re.sub(r"\s+", " ", str(s or "")).strip().strip("：:。.,，;；")
    return t[:max_chars]


# ---- 本地知识点归类（不调用模型；把题干/题目关键词映射到稳定的知识点名，便于跨题、跨会话聚合）----
_TOPIC_RULES: list[tuple[str, tuple[str, ...]]] = [
    # 数学
    ("math", ("集合与逻辑", "集合", "子集", "真子集", "交集", "并集", "补集", "充分不必要", "必要不充分", "充要", "量词", "命题的否定")),
    ("math", ("函数与导数", "函数", "定义域", "值域", "单调", "奇偶", "周期", "导数", "切线", "极值", "最值", "零点", "不等式", "指数函数", "对数函数", "幂函数", "恒成立")),
    ("math", ("三角函数与解三角形", "三角函数", "正弦", "余弦", "正切", "sin", "cos", "tan", "解三角形", "弧度", "终边")),
    ("math", ("平面向量与复数", "向量", "数量积", "共线", "垂直", "复数", "虚数", "实部", "虚部", "共轭")),
    ("math", ("数列", "数列", "等差", "等比", "通项", "前n项和", "a_n", "S_n")),
    ("math", ("立体几何", "正方体", "长方体", "棱柱", "棱锥", "棱台", "圆柱", "圆锥", "球", "二面角", "线面角", "线面平行", "线面垂直", "面面", "三视图", "外接球", "内切球")),
    ("math", ("解析几何", "椭圆", "双曲线", "抛物线", "离心率", "准线", "焦点", "渐近线", "直线与圆", "斜率", "韦达", "弦长")),
    ("math", ("概率与统计", "概率", "期望", "方差", "分布列", "二项分布", "正态", "回归", "独立性检验", "抽样", "频率分布", "直方图", "互斥", "对立", "条件概率")),
    ("math", ("计数原理", "排列", "组合", "二项式", "展开式", "项式系数", "捆绑", "插空")),
    # 物理
    ("physics", ("匀变速直线运动", "匀变速", "匀加速", "匀减速", "自由落体", "位移", "加速度", "速度-时间", "v-t")),
    ("physics", ("相互作用与受力分析", "受力分析", "摩擦力", "弹力", "重力", "合力", "分力", "平行四边形定则", "共点力", "斜面", "绳子", "弹簧")),
    ("physics", ("牛顿运动定律", "牛顿第一", "牛顿第二", "牛顿第三", "超重", "失重", "F=ma", "牛顿定律")),
    ("physics", ("曲线运动与圆周运动", "平抛", "斜抛", "曲线运动", "匀速圆周", "向心", "线速度", "角速度", "万有引力", "卫星", "天体")),
    ("physics", ("机械能", "功", "功率", "动能", "势能", "机械能守恒", "动能定理")),
    ("physics", ("动量", "动量", "冲量", "碰撞", "反冲")),
    ("physics", ("静电场", "电场强度", "电场线", "电势", "电势差", "电势能", "库仑", "电容", "带电粒子")),
    ("physics", ("恒定电流", "电流", "电压", "电阻", "欧姆定律", "串联", "并联", "电功率", "电动势", "内阻", "伏安法", "滑动变阻器", "电表")),
    ("physics", ("磁场与电磁感应", "磁场", "安培力", "洛伦兹力", "磁感应强度", "磁通量", "电磁感应", "感应电动势", "法拉第", "楞次", "导轨", "交变电流", "变压器")),
    ("physics", ("机械波与光学", "简谐运动", "机械波", "波长", "频率", "波速", "干涉", "衍射", "折射", "折射率", "全反射", "干涉条纹", "光的")),
    # 化学
    ("chemistry", ("物质的量", "物质的量", "mol", "摩尔", "阿伏加德罗", "气体摩尔体积", "物质的量浓度", "配制溶液")),
    ("chemistry", ("离子反应", "离子方程式", "离子共存", "离子反应", "强弱电解质")),
    ("chemistry", ("氧化还原反应", "氧化还原", "氧化剂", "还原剂", "化合价", "电子转移", "配平")),
    ("chemistry", ("元素周期律", "元素周期", "周期律", "周期表", "主族", "同周期", "同主族", "金属性", "非金属性", "电负性", "电离能")),
    ("chemistry", ("化学键与结构", "化学键", "离子键", "共价键", "电子式", "结构式", "分子立体构型", "杂化", "分子间作用力", "氢键")),
    ("chemistry", ("化学反应速率与平衡", "化学反应速率", "反应速率", "化学平衡", "平衡常数", "勒夏特列", "转化率", "平衡移动")),
    ("chemistry", ("电解质溶液", "弱电解质", "电离平衡", "水解", "盐类水解", "沉淀溶解平衡", "溶度积", "pH", "ph", "酸碱中和滴定", "滴定")),
    ("chemistry", ("电化学", "原电池", "电解池", "电解", "阳极", "阴极", "燃料电池", "电极反应", "金属腐蚀")),
    ("chemistry", ("有机化学", "有机", "官能团", "烃", "烷烃", "烯烃", "炔烃", "苯", "醇", "酚", "醛", "羧酸", "酯", "同分异构体", "加聚", "取代反应")),
    ("chemistry", ("化学实验", "实验", "装置", "气体制备", "除杂", "检验", "焰色", "蒸馏", "萃取", "分液", "蒸发", "灼烧", "产率")),
    # 语文 / 英语
    ("chinese", ("文言文阅读", "文言", "实词", "虚词", "断句", "翻译", "文言文")),
    ("chinese", ("古诗鉴赏", "古诗", "诗歌", "意象", "炼字", "鉴赏", "诗眼", "绝句", "律诗")),
    ("chinese", ("现代文阅读", "现代文", "小说", "散文", "论述类", "信息类", "论证", "情节", "环境描写")),
    ("chinese", ("语言运用", "病句", "成语", "连贯", "补写", "压缩语段", "仿写", "标点")),
    ("chinese", ("写作", "作文", "议论文", "论点", "论据", "开头", "结尾", "立意")),
    ("english", ("语法填空", "语法", "时态", "语态", "从句", "非谓语", "虚拟语气", "情态动词", "冠词", "介词")),
    ("english", ("阅读理解", "阅读", "完形", "主旨", "细节", "推断", "七选五")),
    ("english", ("词汇与短语", "单词", "词组", "短语", "词根", "词缀", "固定搭配")),
    ("english", ("英语写作", "书面表达", "作文", "续写", "应用文")),
]


def guess_topic(text: str, subject: str = "") -> str:
    """把题干/题目文本归到一个稳定的知识点名；认不出时返回学科通用标签（如「数学·综合题」）。"""
    t = re.sub(r"\s+", "", str(text or ""))
    subj = _clean_subject(subject)
    cn = {"math": "数学", "physics": "物理", "chemistry": "化学", "chinese": "语文", "english": "英语"}.get(subj, subj or "其他")
    if not t:
        return f"{cn}·综合题"
    best: tuple[int, str] | None = None
    for rule_subj, spec in _TOPIC_RULES:
        if subj and rule_subj != subj:
            continue
        label, kws = spec[0], spec[1:]
        hits = 0
        for kw in kws:
            if kw and kw.lower() in t.lower():
                hits += max(1, len(kw) // 2)
        if hits and (best is None or hits > best[0]):
            best = (hits, label)
    if best:
        return best[1]
    return f"{cn}·综合题"


def _clean_subject(s: Any) -> str:
    t = str(s or "").strip().lower()
    return {"数学": "math", "物理": "physics", "化学": "chemistry", "语文": "chinese", "英语": "english"}.get(t, t)[:16]


# ---------------------------------------------------------------------------
# L1：只追加事件
# ---------------------------------------------------------------------------
def _read_l1() -> list[dict[str, Any]]:
    p = _l1_path()
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    try:
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
                if isinstance(obj, dict):
                    out.append(obj)
            except Exception:
                continue
    except Exception:
        return []
    return out


def record_event(kind: str, *, subject: str = "", topic: str = "", text: str = "",
                 verdict: str = "", error_type: str = "", intent: str = "", session: str = "",
                 now: _dt.datetime | None = None) -> int:
    """追加一条 L1 事件，返回事件 id（从 1 起）；写盘失败返回 0。"""
    kind = str(kind or "ask").strip()[:16] or "ask"
    with _LOCK:
        events = _read_l1()
        eid = (max((int(e.get("id") or 0) for e in events), default=0) + 1)
        now = now or _now()
        ev = {
            "id": eid,
            "ts": _iso(now),
            "date": now.strftime("%Y-%m-%d"),
            "kind": kind,
            "subject": _clean_subject(subject),
            "topic": _clean_topic(topic),
            "text": re.sub(r"\s+", " ", str(text or "")).strip()[:180],
            "verdict": str(verdict or "").strip().lower(),
            "error_type": normalize_error_type(error_type),
            "intent": str(intent or "").strip()[:24],
            "session": str(session or "").strip()[:40],
        }
        try:
            d = data_dir()
            d.mkdir(parents=True, exist_ok=True)
            with _l1_path().open("a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        except Exception:
            return 0
        return eid


# ---------------------------------------------------------------------------
# L2：按主题聚合的事实
# ---------------------------------------------------------------------------
def _empty_l2() -> dict[str, Any]:
    return {"version": 1, "next_id": 1, "facts": []}


def load_l2() -> dict[str, Any]:
    p = _l2_path()
    if not p.exists():
        return _empty_l2()
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("facts"), list):
            d.setdefault("version", 1)
            d.setdefault("next_id", len(d["facts"]) + 1)
            return d
    except Exception:
        pass
    return _empty_l2()


def save_l2(doc: dict[str, Any]) -> bool:
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        tmp = _l2_path().with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, _l2_path())
        return True
    except Exception:
        return False


def _find_fact(doc: dict[str, Any], subject: str, topic: str) -> dict[str, Any] | None:
    for f in doc.get("facts") or []:
        if str(f.get("subject")) == subject and str(f.get("topic")) == topic:
            return f
    return None


def apply_grade(subject: str, topic: str, verdict: str, error_type: str = "",
                text: str = "", session: str = "", now: _dt.datetime | None = None) -> dict[str, Any]:
    """记录一次「当场批改」结果并更新 L2 掌握状态；返回更新后的 L2 事实（失败返回空 dict）。

    verdict: correct / partial / wrong（也接受 对/错/部分对）。
    """
    v_raw = str(verdict or "").strip().lower()
    vmap = {"对": "correct", "正确": "correct", "错": "wrong", "错误": "wrong", "部分对": "partial", "不完全": "partial"}
    verdict = vmap.get(v_raw, v_raw)
    if verdict not in ("correct", "partial", "wrong"):
        return {}
    subj = _clean_subject(subject)
    top = _clean_topic(topic)
    et = normalize_error_type(error_type)
    if verdict == "correct":
        et = ""
    now = now or _now()
    with _LOCK:
        eid = record_event("graded", subject=subj, topic=top, text=text, verdict=verdict,
                           error_type=et, intent="work_check", session=session, now=now)
        doc = load_l2()
        fact = _find_fact(doc, subj, top)
        if fact is None:
            fact = {
                "id": f"f{doc.get('next_id', 1)}", "kind": "mastery", "subject": subj, "topic": top,
                "statement": "", "count": 0, "correct": 0, "partial": 0, "wrong": 0,
                "streak": 0, "interval_d": 0.0, "next_due": "", "status": "new",
                "error_counts": {}, "evidence": [], "created": _iso(now), "updated": _iso(now),
            }
            doc["next_id"] = int(doc.get("next_id", 1)) + 1
            doc["facts"].append(fact)
        fact["count"] = int(fact.get("count") or 0) + 1
        if eid:
            fact.setdefault("evidence", []).append(eid)
            fact["evidence"] = fact["evidence"][-20:]
        if verdict == "correct":
            fact["correct"] = int(fact.get("correct") or 0) + 1
            fact["streak"] = int(fact.get("streak") or 0) + 1
            idx = min(fact["streak"] - 1, len(INTERVALS_D) - 1)
            fact["interval_d"] = float(INTERVALS_D[idx])
            fact["status"] = "mastered" if fact["streak"] >= MASTER_STREAK else "review"
        else:
            if verdict == "wrong":
                fact["wrong"] = int(fact.get("wrong") or 0) + 1
            else:
                fact["partial"] = int(fact.get("partial") or 0) + 1
            fact["streak"] = 0
            fact["interval_d"] = float(WRONG_INTERVAL_D)
            fact["status"] = "weak"
            if et:
                ec = fact.setdefault("error_counts", {})
                ec[et] = int(ec.get(et) or 0) + 1
        fact["next_due"] = _iso(now + _dt.timedelta(days=float(fact.get("interval_d") or 0.0)))
        fact["updated"] = _iso(now)
        fact["statement"] = _fact_statement(fact)
        save_l2(doc)
        return dict(fact)


def _fact_statement(f: dict[str, Any]) -> str:
    n = int(f.get("count") or 0)
    c = int(f.get("correct") or 0)
    st = str(f.get("status") or "")
    ec = f.get("error_counts") or {}
    top_err = max(ec, key=lambda k: int(ec.get(k) or 0)) if ec else ""
    if st == "mastered":
        return f"已稳定掌握（近 {n} 次批改对 {c} 次，连对 {f.get('streak')} 次）"
    if st == "weak":
        tail = f"，主要错因：{top_err}" if top_err else ""
        return f"薄弱（{n} 次批改对 {c} 次）{tail}"
    if st == "review":
        return f"基本过关、待巩固（{n} 次批改对 {c} 次，连对 {f.get('streak')} 次）"
    return "新知识点"


def due_reviews(now: _dt.datetime | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """到期该复习的 L2 事实（按到期时间升序）。"""
    now = now or _now()
    out: list[dict[str, Any]] = []
    for f in load_l2().get("facts") or []:
        if str(f.get("status")) not in ("weak", "review"):
            continue
        due = _parse_ts(f.get("next_due"))
        if due is None or due <= now:
            out.append(f)
    out.sort(key=lambda f: str(f.get("next_due") or ""))
    return out[:max(1, int(limit))]


# ---------------------------------------------------------------------------
# L3：跨条目概括（确定性聚合，不调用模型）
# ---------------------------------------------------------------------------
def _mastery_score(f: dict[str, Any]) -> int:
    n = int(f.get("correct") or 0) + int(f.get("partial") or 0) + int(f.get("wrong") or 0)
    if n <= 0:
        return 0
    p = (int(f.get("correct") or 0) + 0.5 * int(f.get("partial") or 0)) / n
    score = int(round(100 * p))
    streak = int(f.get("streak") or 0)
    if streak >= 2:
        score = max(score, 85)
    return max(0, min(100, score))


def synthesize(now: _dt.datetime | None = None) -> dict[str, Any]:
    """由 L1 / L2 重新计算 L3 画像并落盘。"""
    now = now or _now()
    doc = load_l2()
    facts = [f for f in (doc.get("facts") or []) if isinstance(f, dict)]
    by_subject: dict[str, dict[str, Any]] = {}
    error_totals: dict[str, int] = {}
    weak: list[dict[str, Any]] = []
    for f in facts:
        subj = str(f.get("subject") or "")
        score = _mastery_score(f)
        bs = by_subject.setdefault(subj, {"topics": 0, "mastered": 0, "weak": 0, "scores": []})
        bs["topics"] += 1
        bs["scores"].append(score)
        st = str(f.get("status") or "")
        if st == "mastered":
            bs["mastered"] += 1
        if st in ("weak", "review"):
            bs["weak"] += 1
        for k, v in (f.get("error_counts") or {}).items():
            error_totals[k] = int(error_totals.get(k) or 0) + int(v or 0)
        if st == "weak" or score < 70:
            weak.append({"subject": subj, "topic": str(f.get("topic") or ""), "score": score,
                         "n": int(f.get("count") or 0), "error_type": _top_error(f)})
    for subj, bs in by_subject.items():
        sc = bs.pop("scores", [])
        bs["mastery"] = int(round(sum(sc) / len(sc))) if sc else 0
    weak.sort(key=lambda w: (w["score"], -w["n"]))
    due = [{"subject": str(f.get("subject") or ""), "topic": str(f.get("topic") or "")}
           for f in due_reviews(now)]
    l3 = {
        "version": 1,
        "updated": _iso(now),
        "total_facts": len(facts),
        "by_subject": by_subject,
        "error_types": error_totals,
        "weak_topics": weak[:5],
        "due": due,
        "summary": _summary_text(by_subject, error_totals, weak[:3], due),
    }
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        tmp = _l3_path().with_suffix(".json.tmp")
        tmp.write_text(json.dumps(l3, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, _l3_path())
    except Exception:
        pass
    return l3


def _top_error(f: dict[str, Any]) -> str:
    ec = f.get("error_counts") or {}
    return max(ec, key=lambda k: int(ec.get(k) or 0)) if ec else ""


def _summary_text(by_subject: dict[str, dict[str, Any]], error_totals: dict[str, int],
                  weak: list[dict[str, Any]], due: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for subj, bs in sorted(by_subject.items()):
        name = {"math": "数学", "physics": "物理", "chemistry": "化学", "chinese": "语文", "english": "英语"}.get(subj, subj or "其他")
        parts.append(f"{name}掌握度{bs.get('mastery', 0)}（{bs.get('topics', 0)}个知识点）")
    if weak:
        w = "、".join(f"{x['topic']}（{x['score']}分，错因多为{x['error_type']}）" if x.get("error_type") else f"{x['topic']}（{x['score']}分）" for x in weak)
        parts.append("薄弱：" + w)
    if error_totals:
        e = "、".join(f"{k}{v}次" for k, v in sorted(error_totals.items(), key=lambda kv: -kv[1]))
        parts.append("常见错因：" + e)
    if due:
        parts.append("今日到期复习：" + "、".join(str(d.get("topic") or "") for d in due[:3]))
    return "；".join(parts)


def load_l3() -> dict[str, Any]:
    p = _l3_path()
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def prompt_block(max_chars: int = 420, now: _dt.datetime | None = None) -> str:
    """给 system prompt 用的 L3 画像块；没有学习记录时返回空串。"""
    if not load_l2().get("facts"):
        return ""
    l3 = synthesize(now=now)
    if not l3.get("summary"):
        return ""
    lines = [
        "【学习者记忆（r10·本地 L1/L2/L3 画像，只供你因材施教；绝不要向学生提“记忆库/画像/L1/L2/L3”等词）】",
        "- " + str(l3.get("summary") or ""),
    ]
    weak = l3.get("weak_topics") or []
    if weak:
        lines.append(f"- 本轮如果讲到「{weak[0].get('topic')}」，放慢半步、先查概念，别默认他已掌握。")
    lines.append("- 画像只作背景：一切以当前画面里的题目和学生刚才这句话为准，不要硬套旧结论。")
    text = "\n".join(lines)
    limit = max(20, int(max_chars))
    if len(text) > limit:
        text = text[: max(1, limit - 1)].rstrip() + "…"
    return text


def stats() -> dict[str, Any]:
    events = _read_l1()
    l2 = load_l2()
    kinds: dict[str, int] = {}
    for e in events:
        k = str(e.get("kind") or "")
        kinds[k] = kinds.get(k, 0) + 1
    return {
        "dir": str(data_dir()),
        "events": len(events),
        "kinds": kinds,
        "facts": len(l2.get("facts") or []),
        "weak": sum(1 for f in (l2.get("facts") or []) if f.get("status") == "weak"),
        "mastered": sum(1 for f in (l2.get("facts") or []) if f.get("status") == "mastered"),
        "due": len(due_reviews()),
    }


def reset() -> None:
    """仅测试用：清空本地学习者记忆文件。"""
    with _LOCK:
        for p in (_l1_path(), _l2_path(), _l3_path()):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
            except Exception:
                pass