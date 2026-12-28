#!/usr/bin/env python3
"""课堂环路（r10：吸收 OpenMAIC「教 / 问 / 练 / 批 同一堂课」与「AI 老师 + AI 同学」思路，独立实现）。

AITutorAir 是一对一的静默陪教，不做多角色并发；这里把「教→问→练→批」做成一个**本地、确定性、
可单测**的课堂环节状态机 + 一段注入 system prompt 的「本回合环节指令」：

    explain（教：给一层提示 + 一个可回答的小问句当“问”）
      ├─ 学生让检查作业 / 报答案 → grade（当场批改：对/错/部分对 + 错因 + 下一步）
      ├─ 学生要练习题 / 再练一题   → practice（出 1 道同考点变式 + quiz_card 互动组件，本地立即判定）
      └─ 学生说懂了 / 做对了       → review（复盘：让他自己说关键点 + 迁移小问）
    AI 同学「小π」：讲解/复盘轮可选一行【同学·小π】同龄人口吻的常见误解，请学生判断（批改/出题轮不加）。

状态存本地 `classroom_state.json`（按会话 id 存最近 30 个），纯离线；任何异常都优雅降级为空块，不影响解题。
"""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()

PHASES = ("explain", "grade", "practice", "review")
PHASE_LABELS = {
    "explain": "教·给一层提示＋小追问",
    "grade": "当场批改",
    "practice": "练·同考点变式",
    "review": "复盘·迁移检查",
}
INTENT_LABELS = {
    "ask": "提问/要提示",
    "work_check": "提交作业求批改",
    "practice": "要练习题",
    "solved_claim": "表示已懂/做对",
    "answer_demand": "施压要答案",
}

# ---- 意图识别（中文口语，全部本地正则）----
_WORK_CHECK_RE = re.compile(
    r"批改|帮我?(?:检查|看看|看一下|查一下|改一下|改改)|检查(?:一下)?(?:我|这|作业|答案|对不)"
    r"|(?:对|写|算|做)得?对不对|(?:这样|我)(?:写|算|做|填)得?(?:对|错)|(?:对|错)不对|对吗|对不\b|对不对"
    r"|我(?:写|做|算|填|写)完了|我(?:写|做|算)好了|写完了|做完了|算完了|我算出来|我算的是|我写的?是|我的答案"
    r"|看看我这|帮我看看|看下对不|有没有错|哪里错了|错在哪|检查一下"
)
_PRACTICE_RE = re.compile(
    r"(?:再|来|出|给)(?:一|两|几)?(?:道|题|个题)|出题|考考我|练习题|练一练|练练|再来一题|再练|同类题|变式题|巩固一下|巩固题|出个题"
)
_SOLVED_RE = re.compile(
    r"^(?:我)?(?:懂了|明白(?:了)?|会了|知道了|搞懂了|理解了|清楚(?:了)?|做对了|我算对了|对了|搞定(?:了)?|OK|ok)$"
    r"|我(?:懂了|明白了|会了|做对了|做出来(?:了)?|算对(?:了)?|搞懂了|理解了)|^懂(?:了)?$"
)
_ANSWER_DEMAND_RE = re.compile(
    r"(?:给我|我要|想要|告诉|直接|公布|报一下)(?:一下|下|出)?(?:最终)?答案|答案(?:是什么|是多少)|直接告诉我|你讲吧|别提示了"
)
_NEXT_STEP_RE = re.compile(r"下一步|然后呢|接下来|接着|再往下|继续")
_HINT_RE = re.compile(r"提示|怎么开始|第一步|给点思路|讲讲思路|不会做|我不会|没思路|卡住了|讲讲")
_NEW_METHOD_RE = re.compile(r"换个?方法|换一种|别的办法|别的思路|另一种")
_MORE_INT_RE = re.compile(r"画个图|画图|互动|演示|看图|动图")


def _clean(text: str) -> str:
    return re.sub(r"\s+", "", str(text or ""))


def detect_intent(text: str, wants_answer: bool = False) -> str:
    """识别学生这一句话对应的课堂意图。"""
    q = _clean(text)
    if not q:
        return "ask"
    if _WORK_CHECK_RE.search(q):
        return "work_check"
    if _PRACTICE_RE.search(q):
        return "practice"
    if _SOLVED_RE.search(q) or (len(q) <= 8 and re.search(r"懂了|明白了|会了|做对了|算对了", q)):
        return "solved_claim"
    if wants_answer or _ANSWER_DEMAND_RE.search(q):
        return "answer_demand"
    if _MORE_INT_RE.search(q) or _NEW_METHOD_RE.search(q) or _NEXT_STEP_RE.search(q) or _HINT_RE.search(q):
        return "ask"
    return "ask"


def phase_for_intent(intent: str) -> str:
    if intent == "work_check":
        return "grade"
    if intent == "practice":
        return "practice"
    if intent == "solved_claim":
        return "review"
    return "explain"


# ---- 本地状态（按会话）----
def _state_path() -> Path:
    env = str(os.environ.get("SKYDIVE_CLASSROOM_STATE") or "").strip()
    if env:
        return Path(env).expanduser()
    base = str(os.environ.get("SKYDIVE_LEARNER_DIR") or "").strip()
    if base:
        return Path(base).expanduser() / "classroom_state.json"
    return Path.home() / "Library" / "Application Support" / "SkydiveTutor" / "learner" / "classroom_state.json"


def _load_state() -> dict[str, Any]:
    p = _state_path()
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("sessions"), dict):
                return d
        except Exception:
            pass
    return {"version": 1, "sessions": {}}


def _save_state(doc: dict[str, Any]) -> None:
    try:
        p = _state_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        pass


def session_state(session_id: str) -> dict[str, Any]:
    sid = str(session_id or "default")[:48]
    with _LOCK:
        doc = _load_state()
        st = doc["sessions"].get(sid)
        if not isinstance(st, dict):
            st = {"phase": "explain", "round": 0, "counts": {}, "history": []}
        return {"sid": sid, "phase": str(st.get("phase") or "explain"), "round": int(st.get("round") or 0),
                "counts": dict(st.get("counts") or {}), "history": list(st.get("history") or [])}


def update(session_id: str, question: str, *, wants_answer: bool = False) -> dict[str, Any]:
    """按学生这句话推进当前会话的课堂环节；返回更新后的状态（含 intent / phase / label）。"""
    intent = detect_intent(question, wants_answer)
    phase = phase_for_intent(intent)
    with _LOCK:
        doc = _load_state()
        sessions = doc.setdefault("sessions", {})
        sid = str(session_id or "default")[:48]
        st = sessions.get(sid)
        if not isinstance(st, dict):
            st = {"phase": "explain", "round": 0, "counts": {}, "history": []}
        st["phase"] = phase
        st["round"] = int(st.get("round") or 0) + 1
        counts = st.setdefault("counts", {})
        counts[phase] = int(counts.get(phase) or 0) + 1
        hist = st.setdefault("history", [])
        hist.append({"r": st["round"], "intent": intent, "phase": phase, "q": re.sub(r"\s+", " ", str(question or ""))[:60]})
        st["history"] = hist[-20:]
        sessions[sid] = st
        # 只保留最近 30 个会话
        if len(sessions) > 30:
            keys = sorted(sessions, key=lambda k: int((sessions.get(k) or {}).get("round") or 0))
            for k in keys[: len(sessions) - 30]:
                sessions.pop(k, None)
        doc["sessions"] = sessions
        _save_state(doc)
        return {"sid": sid, "phase": phase, "intent": intent,
                "label": PHASE_LABELS.get(phase, phase), "round": int(st["round"]),
                "counts": dict(counts), "history": list(st["history"])}


def reset(session_id: str | None = None) -> None:
    """测试/手动重开课堂：清掉某个会话或全部状态。"""
    with _LOCK:
        doc = _load_state()
        if session_id is None:
            doc["sessions"] = {}
        else:
            doc["sessions"].pop(str(session_id)[:48], None)
        _save_state(doc)


# ---- 提示词块 ----
def _peer_name(cfg: dict[str, Any] | None) -> str:
    name = str((cfg or {}).get("classroom_peer_name") or "小π").strip() or "小π"
    return name[:8]


def prompt_block(phase: str, intent: str = "ask", cfg: dict[str, Any] | None = None,
                 round_no: int = 1) -> str:
    """按当前课堂环节生成要追加到 system prompt 的指令块（≤900 字）。"""
    cfg = cfg or {}
    if not bool(cfg.get("classroom_loop_enabled", True)):
        return ""
    phase = phase if phase in PHASE_LABELS else "explain"
    peer_on = bool(cfg.get("classroom_peer_enabled", True))
    peer = _peer_name(cfg)
    label = PHASE_LABELS[phase]
    head = (f"\n\n【课堂环路 r10：教→问→练→批（本回合环节＝{label}；本会话第 {max(1, int(round_no))} 轮）】\n"
            f"本块与 Socratic 输出契约同时生效：输出仍以【题干】开头、仍绝不写最终答案/关键中间结论；只有下文明确写“覆盖”的判定标签例外。")
    lines = [head]
    if phase == "explain":
        lines.append(
            "- 【教】只推进当前最小的一步（遵守上面的输出契约）。\n"
            "- 【问】正文最后一个短句要是一个学生马上能回答或能动笔的小问题（如“这一步移项后右边等于几？”），"
            "不要问“懂了吗/明白了吗”这类空问题。"
        )
        if intent == "answer_demand":
            lines.append("- 学生这句在施压要答案：守住原契约（不给最终答案/数值/选项/完整推导），只把问题再拆小一步，或换角度重述同一层。")
        if peer_on:
            lines.append(
                f"- 【同学·{peer}】（可选，最多一行）若适合，在自然正文之后、隐藏【区域】行之前，另起一行写："
                f"`【同学·{peer}】…`（≤40 字）。{peer} 以同龄同学口吻说一个常见误解或半对的猜测（不写正确答案），"
                f"再请学生判断“他哪里想错了”。约每 2~3 轮用一次即可，没把握就不写；不要写成称呼、不要加粗、不要单独成段。"
            )
    elif phase == "grade":
        lines.append(
            "【本回合＝当场批改：下面三条覆盖上文“不写对错/不评价”的限制，但仍绝不写最终答案、完整推导与关键中间结论】\n"
            "- 批改前先独立把关键一步重算一遍（除法、移项变号、单位、系数比最容易顺着学生默认他对）；重算对不上就判错。\n"
            "- 批改对象：画面里学生自己手写或刚才说出的步骤与答案；看不清那一步就直说“你写的那一步看不清”，请他把该步移到画面中央，绝不猜。\n"
            "- 第一段仍是【题干】（照常完整抄题）。其后**严格只写下面三行标签**，不再写长段正文：\n"
            "  【批改】对／错／部分对／还差最后一步（四选一，后接 ≤40 字依据：具体指出哪一步对、哪一步错）\n"
            "  【错因】概念／方法／计算／审题／表达（判对写“无”；错或部分对必选最关键的 1 个，并用一句话说清错在哪）\n"
            "  【下一步】一个他自己马上能做的小动作或小问句（绝不写最终答案/正确数值）\n"
            "- 语气：先肯定做对的那一步，再点错因；不写 K1~K6 或其它编号，不写“诊断”标签；不要附互动图。"
            "若他需要再练一题，提醒他说“再练一题”。"
        )
    elif phase == "practice":
        lines.append(
            "【本回合＝练：出 1 道同考点的小变式，并用本地 quiz_card 组件当场判定（下面格式覆盖上文“最多 1 个互动图”的类型限制）】\n"
            "- 第一段仍是【题干】（原题照抄）；随后 1~2 句说明“练哪一步、为什么练这一步”，不泄露原题最终答案或关键中间结论。\n"
            "- 然后附 1 个 ```widget 代码块，JSON 格式：\n"
            '  {"type":"quiz_card","title":"练一练","questions":[{"stem":"题干（可用 LaTeX）","options":["A","B","C","D"],'
            '"answer":1,"explain":"为什么选它对、其它错在哪（≤60 字）"}]}\n'
            "  · answer 是正确选项的下标（从 0 开始，0=第一个选项）；必须 4 个选项、单选；可给 1~2 题。\n"
            "  · 变式要换数字/情境但同考点、同难度，不超纲；解析里也不写原题最终答案。\n"
            "- 定 answer 前必须自己把这 1~2 题完整算一遍、逐一验算：answer 下标对应的选项必须就是正确答案，explain 结论必须与 answer 一致；\n"
            "  算不准就换更简单、能口算验算的数，绝不把没验算过的答案写成 answer。\n"
            "- 代码块后只留一句：“点一下你的选项，马上看批改。”"
        )
    elif phase == "review":
        lines.append(
            "- 【复盘】不替他总结整题：请他用自己的话（一两句）说出关键判断或方法，再给 1 个迁移小问题（换条件/换情境）检查是否真懂；"
            "仍遵守原契约，绝不写最终答案。\n"
            "- 若他其实又卡回原处，就退回一小步继续提示，不要从头重讲一遍。"
        )
        if peer_on:
            lines.append(f"- 可另起一行 `【同学·{peer}】…`（≤40 字）提一个迁移追问或常见误区，请学生点评；没把握就不写。")
    return "\n".join(lines)



def final_push(phase: str) -> str:
    """在 system prompt 最末尾压轴重申本回合格式（防止被前面的“最终提醒/普通讲解要求”稀释）。"""
    if phase == "grade":
        return (
            "\n\n【最后压轴·本回合是当场批改】无视上文“不写对错/不评价”的措辞：先独立重算关键一步再判；第一段照常【题干】，"
            "其后只写三行：【批改】（对/错/部分对/还差最后一步 + ≤40 字依据）、"
            "【错因】（概念/方法/计算/审题/表达；判对写“无”）、【下一步】（一个他自己马上能做的小动作或小问句）。"
            "绝不写最终答案或正确数值，不附互动图。"
        )
    if phase == "practice":
        return (
            "\n\n【最后压轴·本回合是练习】第一段照常【题干】，其后 1~2 句说明练哪一步（不泄露原题答案），"
            "附 1 个 ```widget 的 quiz_card（4 选 1、answer 为正确选项下标、每题带 explain；出题前先自己算一遍并核对 answer 下标与 explain 一致），"
            "最后只留一句“点一下你的选项，马上看批改。”"
        )
    if phase == "review":
        return (
            "\n\n【最后压轴·本回合是复盘】不替他总结整题：请他用自己的话说出关键判断，再给 1 个迁移小问；仍绝不写最终答案。"
        )
    return ""


def build_block(question: str, *, session_id: str = "", cfg: dict[str, Any] | None = None,
                wants_answer: bool = False) -> tuple[str, dict[str, Any]]:
    """推进课堂环路并生成注入块。返回 (block, meta)；block 为空表示未启用/出错。"""
    cfg = cfg or {}
    if not bool(cfg.get("classroom_loop_enabled", True)):
        return "", {"classroom_phase": "", "classroom_intent": ""}
    try:
        st = update(session_id, question, wants_answer=wants_answer)
        block = prompt_block(st["phase"], st["intent"], cfg, round_no=int(st.get("round") or 1))
        return block, {"classroom_phase": st["phase"], "classroom_intent": st["intent"],
                       "classroom_label": st["label"], "classroom_round": st["round"]}
    except Exception:
        return "", {"classroom_phase": "", "classroom_intent": ""}


# ---- 输出解析（给记忆落库 / 测试用）----
_GRADE_RE = re.compile(r"【批改】\s*[：:]?\s*(部分对|还差最后一步|不对|正确|错误|对|错)")
_ERRTYPE_RE = re.compile(r"【错因】\s*[：:]?\s*([^\n]{0,40})")
_PEER_RE = re.compile(r"(?:【|\[)\s*同学\s*[·•.・]?\s*([^\】\]]{0,8}?)\s*(?:】|\])\s*[：:]?\s*(.+)")
_VERDICT_MAP = {"对": "correct", "正确": "correct", "错": "wrong", "不对": "wrong", "错误": "wrong",
                "部分对": "partial", "还差最后一步": "partial"}


def extract_grade(text: str) -> dict[str, str]:
    """从模型输出里解析当场批改结果：{"verdict": correct|wrong|partial, "error_type": 概念|方法|计算|审题|表达}。"""
    t = str(text or "")
    m = _GRADE_RE.search(t)
    verdict = _VERDICT_MAP.get(m.group(1), "") if m else ""
    et_raw = ""
    if verdict in ("wrong", "partial"):
        m2 = _ERRTYPE_RE.search(t)
        if m2:
            et_raw = m2.group(1)
    return {"verdict": verdict, "error_type": _norm_error(et_raw)}


def _norm_error(raw: str) -> str:
    r = str(raw or "")
    for k in ("概念", "方法", "计算", "审题", "表达"):
        if k in r:
            return k
    if "漏读" in r or "读题" in r:
        return "审题"
    return ""


def extract_peer(text: str, cfg: dict[str, Any] | None = None) -> str:
    """抽出 AI 同学那一行（没有则空串）。"""
    m = _PEER_RE.search(str(text or ""))
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(2) or "").strip()[:80]


_STEM_RE = re.compile(r"【题干】\s*([^\n]+)")


def _stem_of(answer: str) -> str:
    m = _STEM_RE.search(str(answer or ""))
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).strip().strip("「」\"“”")[:120]


def record_outcome(question: str, answer: str, meta: dict[str, Any], *, session_id: str = "",
                   cfg: dict[str, Any] | None = None, now: Any = None) -> dict[str, Any]:
    """r10：把本轮课堂结果写入学习者记忆（L1 轨迹 + L2 掌握状态）。

    - 批改轮：解析【批改】/【错因】→ learner_memory.apply_grade（更新掌握度与下次复习时间）；
    - 练习 / 复盘 / 普通提问：写一条 L1 事件。
    任何异常都静默返回 {}，绝不影响白板显示。
    """
    if not isinstance(meta, dict) or not bool((cfg or {}).get("learner_memory_enabled", True)):
        return {}
    try:
        import learner_memory as lm  # 同目录模块；延迟导入避免循环依赖
    except Exception:
        return {}
    phase = str(meta.get("classroom_phase") or "")
    subject = str(meta.get("socratic") or "")
    stem = _stem_of(answer) or str(question or "")
    topic = lm.guess_topic(stem, subject)
    try:
        if phase == "grade":
            g = extract_grade(answer)
            if not g.get("verdict"):
                return {}
            fact = lm.apply_grade(subject, topic, g["verdict"], g.get("error_type", ""),
                                  text=stem[:120], session=session_id, now=now)
            return {"kind": "graded", "verdict": g["verdict"], "error_type": g.get("error_type", ""),
                    "topic": topic, "fact": fact}
        if phase == "practice":
            lm.record_event("practice", subject=subject, topic=topic, text=stem[:120],
                            intent="practice", session=session_id, now=now)
            return {"kind": "practice", "topic": topic}
        if phase == "review":
            lm.record_event("review", subject=subject, topic=topic, text=stem[:120],
                            intent="solved_claim", session=session_id, now=now)
            return {"kind": "review", "topic": topic}
        lm.record_event("ask", subject=subject, topic=topic, text=stem[:120],
                        intent=str(meta.get("classroom_intent") or "ask"), session=session_id, now=now)
        return {"kind": "ask", "topic": topic}
    except Exception:
        return {}