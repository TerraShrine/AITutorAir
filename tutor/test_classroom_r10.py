#!/usr/bin/env python3
"""r10 课堂环路 + 学习者记忆 + quiz_card 离线自检（不联网、不启 GUI、不写真实用户目录）。

覆盖：
1. classroom_loop：意图识别（批改 / 练习 / 懂了 / 要答案 / 普通提问）、四环节映射、状态落盘与轮次、prompt_block 各环节要点、
   关闭开关后为空、extract_grade / extract_peer 解析；
2. learner_memory：L1 追加、apply_grade（对→连对/间隔 1→2→4 天；错→weak+错因）、due_reviews、synthesize→L3 画像、prompt_block、
   guess_topic 五科归类、reset；
3. record_outcome：批改轮→graded 事实；练习/复盘/提问→对应 L1 事件；开关关闭不写；
4. 接线静态检查：board.py 注入 classroom_loop.build_block / learner_memory.prompt_block / record_outcome / 压轴块；
   board.py 与 board.html 的 WIDGET_TYPES 均含 quiz_card（33 种）；board.html 已加载 widgets/quiz_card.js 且无外链；配置样例含 5 个新键。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

_TMP = Path(tempfile.mkdtemp(prefix="ata_r10_test_"))
os.environ["SKYDIVE_LEARNER_DIR"] = str(_TMP / "learner")
os.environ.pop("SKYDIVE_CLASSROOM_STATE", None)

import classroom_loop as cl  # noqa: E402
import learner_memory as lm  # noqa: E402

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


# ---------------- 1. 课堂环路：意图识别 ----------------
cases = [
    ("我写完了，帮我检查一下", False, "work_check", "grade"),
    ("这题我算的是 x=2，你看对不对", False, "work_check", "grade"),
    ("帮我批改一下这一步", False, "work_check", "grade"),
    ("再练一题", False, "practice", "practice"),
    ("考考我吧，出个题", False, "practice", "practice"),
    ("我懂了", False, "solved_claim", "review"),
    ("做对了！", False, "solved_claim", "review"),
    ("直接告诉我答案", True, "answer_demand", "explain"),
    ("下一步怎么走", False, "ask", "explain"),
    ("这题不会，给点提示", False, "ask", "explain"),
]
for text, wa, want_intent, want_phase in cases:
    got = cl.detect_intent(text, wants_answer=wa)
    check(got == want_intent, f"intent({text!r}) = {got}（期望 {want_intent}）")
    check(cl.phase_for_intent(got) == want_phase, f"phase({got}) = {cl.phase_for_intent(got)}（期望 {want_phase}）")
check(cl.detect_intent("") == "ask", "空文本→ask")

# ---------------- 2. 状态机与持久化 ----------------
cl.reset()
st1 = cl.update("sess-A", "这题不会，给点提示")
check(st1["phase"] == "explain" and st1["round"] == 1, f"首轮 explain / round 1（{st1['phase']}, {st1['round']}）")
st2 = cl.update("sess-A", "我写完了，帮我检查一下")
check(st2["phase"] == "grade" and st2["round"] == 2 and st2["counts"].get("grade") == 1, "第二轮进入 grade 并计数")
st3 = cl.update("sess-A", "再练一题")
check(st3["phase"] == "practice" and st3["counts"].get("practice") == 1, "第三轮进入 practice")
st4 = cl.update("sess-A", "我懂了")
check(st4["phase"] == "review" and len(st4["history"]) == 4, "第四轮进入 review，history 4 条")
cl.update("sess-B", "这题不会")
check(cl.session_state("sess-A")["round"] == 4 and cl.session_state("sess-B")["round"] == 1, "不同会话状态互不干扰")
check(cl.session_state("sess-A")["history"][1]["intent"] == "work_check", "history 记录意图")
state_file = Path(os.environ["SKYDIVE_LEARNER_DIR"]) / "classroom_state.json"
check(state_file.exists(), "课堂状态落盘 classroom_state.json")
try:
    raw_disk = json.loads(state_file.read_text(encoding="utf-8"))
    check("sess-A" in raw_disk.get("sessions", {}), "落盘内容含 sess-A")
except Exception as exc:
    check(False, f"状态 JSON 可解析（{exc}）")
cl.reset("sess-A")
check(cl.session_state("sess-A")["round"] == 0, "reset(sess-A) 后轮次归零")

# ---------------- 3. prompt_block 各环节 ----------------
b_ex = cl.prompt_block("explain", "ask", {"classroom_loop_enabled": True, "classroom_peer_enabled": True, "classroom_peer_name": "小π"}, 3)
check("课堂环路 r10" in b_ex and "教·给一层提示" in b_ex, "explain 块含环路标题与环节名")
check("【问】" in b_ex and "【教】" in b_ex, "explain 块含 教 / 问 指令")
check("【同学·小π】" in b_ex and "可选" in b_ex, "explain 块含可选 AI 同学行（小π）")
b_gr = cl.prompt_block("grade", "work_check", {"classroom_loop_enabled": True})
for needle in ("【批改】", "【错因】", "【下一步】", "概念／方法／计算／审题／表达", "覆盖", "绝不写最终答案"):
    check(needle in b_gr, f"grade 块含「{needle}」")
check("同学·" not in b_gr, "grade 块不加 AI 同学行")
b_pr = cl.prompt_block("practice", "practice", {"classroom_loop_enabled": True})
for needle in ("quiz_card", '"answer"', "同考点", "answer 是正确选项的下标"):
    check(needle in b_pr, f"practice 块含「{needle}」")
b_rv = cl.prompt_block("review", "solved_claim", {"classroom_loop_enabled": True, "classroom_peer_enabled": True})
check("【复盘】" in b_rv and "迁移" in b_rv, "review 块含复盘与迁移检查")
check(cl.prompt_block("explain", "ask", {"classroom_loop_enabled": False}) == "", "classroom_loop_enabled=False → 空块")
b_np = cl.prompt_block("explain", "ask", {"classroom_loop_enabled": True, "classroom_peer_enabled": False})
check("【同学·" not in b_np, "classroom_peer_enabled=False → 无同学行")
check(cl.prompt_block("grade", "work_check", {"classroom_loop_enabled": True, "classroom_peer_name": "阿数"}) != "", "自定义配置下 grade 仍可用")
b_custom = cl.prompt_block("explain", "ask", {"classroom_loop_enabled": True, "classroom_peer_enabled": True, "classroom_peer_name": "阿数"})
check("【同学·阿数】" in b_custom, "classroom_peer_name 可配置")
blk, meta = cl.build_block("我写完了，帮我检查一下", session_id="sess-C", cfg={"classroom_loop_enabled": True})
check(meta.get("classroom_phase") == "grade" and meta.get("classroom_intent") == "work_check" and "当场批改" in blk,
      f"build_block 返回 grade 元信息（{meta}）")
blk0, meta0 = cl.build_block("我写完了", session_id="sess-C", cfg={"classroom_loop_enabled": False})
check(blk0 == "" and meta0.get("classroom_phase") == "", "build_block 关闭时返回空")

# ---------------- 4. 输出解析 ----------------
g1 = cl.extract_grade("【题干】已知…\n【批改】错。第二步移项时符号错了。\n【错因】计算。两边同时除以负数没有变号。\n【下一步】只检查这一步的符号。\n【区域】10,10,900,400\n【角度】0")
check(g1["verdict"] == "wrong" and g1["error_type"] == "计算", f"extract_grade 错/计算（{g1}）")
g2 = cl.extract_grade("【批改】部分对：前两步正确。\n【错因】概念：把奇函数当成偶函数。\n【下一步】…")
check(g2["verdict"] == "partial" and g2["error_type"] == "概念", f"extract_grade 部分对/概念（{g2}）")
g3 = cl.extract_grade("【批改】对，答案正确。\n【错因】无\n【下一步】…")
check(g3["verdict"] == "correct" and g3["error_type"] == "", f"extract_grade 对→空错因（{g3}）")
g4 = cl.extract_grade("【批改】还差最后一步：再求一次导数。\n【错因】方法。")
check(g4["verdict"] == "partial" and g4["error_type"] == "方法", f"extract_grade 还差最后一步/方法（{g4}）")
check(cl.extract_grade("没有批改标签")["verdict"] == "", "无批改标签→空判定")
check("哪里想错了" in cl.extract_peer("正文\n【同学·小π】我觉得应该先求导，哪里想错了？\n【区域】0,0,1,1"), "extract_peer 抽出同学行")
check(cl.extract_peer("正文没有同学行") == "", "无同学行→空串")

# ---------------- 5. 学习者记忆 L1 / L2 / L3 ----------------
lm.reset()
check(lm.load_l2()["facts"] == [] and lm.prompt_block() == "", "空记忆：无事实、prompt_block 为空")
eid = lm.record_event("ask", subject="math", topic="函数与导数", text="已知函数 f(x)=x^2-2x", intent="ask", session="s1")
check(eid == 1, f"L1 追加返回 id=1（{eid}）")
check(len(lm._read_l1()) == 1, "L1 文件 1 条事件")

t0 = _dt.datetime(2026, 12, 28, 10, 0, 0)
# 第一次对 → streak 1 → 间隔 1 天
f1 = lm.apply_grade("math", "函数与导数", "对", "", text="f(x)=x^2-2x", now=t0)
check(f1.get("correct") == 1 and f1.get("streak") == 1 and f1.get("status") == "review" and f1.get("interval_d") == 1.0,
      f"首对：review / 连对1 / 间隔1天（{f1.get('status')},{f1.get('streak')},{f1.get('interval_d')}）")
check(f1.get("next_due") == "2026-12-29 10:00:00", f"next_due = +1 天（{f1.get('next_due')}）")
# 第二次对（同日后续）→ streak 2 → 2 天
f2 = lm.apply_grade("math", "函数与导数", "correct", "", now=t0 + _dt.timedelta(minutes=5))
check(f2.get("streak") == 2 and f2.get("interval_d") == 2.0 and f2.get("status") == "review", "二连对：间隔 2 天")
# 第三次对 → streak 3 → 4 天 → mastered
f3 = lm.apply_grade("math", "函数与导数", "correct", "", now=t0 + _dt.timedelta(minutes=10))
check(f3.get("streak") == 3 and f3.get("interval_d") == 4.0 and f3.get("status") == "mastered", "三连对：mastered / 间隔 4 天")
# 答错 → streak 0 / weak / 12 小时 / 错因计数
f4 = lm.apply_grade("math", "函数与导数", "错", "计算", now=t0 + _dt.timedelta(minutes=20))
check(f4.get("streak") == 0 and f4.get("status") == "weak" and f4.get("interval_d") == 0.5, "答错：weak / 12 小时")
check((f4.get("error_counts") or {}).get("计算") == 1, "答错：错因计数 计算=1")
check(f4.get("wrong") == 1 and f4.get("count") == 4 and len(f4.get("evidence") or []) == 4, "计数/证据 id 累积")
check("计算" in str(f4.get("statement")), f"L2 statement 写主要错因（{f4.get('statement')}）")
# 别名归一
f5 = lm.apply_grade("math", "函数与导数", "部分对", "审题失误", now=t0 + _dt.timedelta(minutes=30))
check(f5.get("status") == "weak" and (f5.get("error_counts") or {}).get("审题") == 1, "部分对→weak，错因别名 审题失误→审题")
check(lm.normalize_error_type("概念不清") == "概念" and lm.normalize_error_type("无") == "" and lm.normalize_error_type("") == "", "错因归一化")
check(lm.apply_grade("math", "函数与导数", "不知道", "") == {}, "非法 verdict 返回空 dict")

# 到期复习：刚错完（12 小时后到期）→ due 空；+13 小时 → 到期
check(all(x.get("topic") != "函数与导数" for x in lm.due_reviews(now=t0 + _dt.timedelta(hours=1))), "12 小时内不到期")
due = lm.due_reviews(now=t0 + _dt.timedelta(hours=13))
check(any(x.get("topic") == "函数与导数" for x in due), "13 小时后到期出现 函数与导数")

# L3 画像
l3 = lm.synthesize(now=t0 + _dt.timedelta(hours=13))
check(l3["total_facts"] == 1 and l3["by_subject"]["math"]["topics"] == 1, "L3 统计 1 个知识点")
check(l3["error_types"].get("计算") == 1 and l3["error_types"].get("审题") == 1, "L3 错因汇总")
check(l3["weak_topics"] and l3["weak_topics"][0]["topic"] == "函数与导数", "L3 薄弱首位 = 函数与导数")
check("数学" in l3["summary"] and "函数与导数" in l3["summary"], f"L3 摘要含学科与薄弱点（{l3['summary']}）")
pb = lm.prompt_block(max_chars=420, now=t0 + _dt.timedelta(hours=13))
check("学习者记忆" in pb and "函数与导数" in pb and len(pb) <= 420, f"prompt_block 含画像且 ≤420 字（{len(pb)}）")
pb2 = lm.prompt_block(max_chars=60, now=t0 + _dt.timedelta(hours=13))
check(len(pb2) <= 60, f"prompt_block max_chars 生效（{len(pb2)}）")

# 多学科
lm.apply_grade("physics", "匀变速直线运动", "wrong", "计算", now=t0)
lm.apply_grade("chemistry", "氧化还原反应", "correct", "无", now=t0)
l3b = lm.synthesize(now=t0)
check(set(l3b["by_subject"]) == {"math", "physics", "chemistry"}, f"L3 三学科都在（{sorted(l3b['by_subject'])}）")
check(l3b["by_subject"]["chemistry"]["mastery"] == 100, f"化学首对掌握度 100（{l3b['by_subject']['chemistry']}）")

# guess_topic
gt = [
    ("已知函数 f(x)=x^3-3x 的单调区间", "math", "函数与导数"),
    ("正方体 ABCD-A1B1C1D1 中求异面直线所成角", "math", "立体几何"),
    ("椭圆 x^2/4+y^2/3=1 的离心率", "math", "解析几何"),
    ("等差数列前 n 项和", "math", "数列"),
    ("斜面受力分析求加速度", "physics", "相互作用与受力分析"),
    ("伏安法测电阻内接外接", "physics", "恒定电流"),
    ("氧化还原反应配平", "chemistry", "氧化还原反应"),
    ("弱电解质电离平衡 pH", "chemistry", "电解质溶液"),
    ("文言文虚词释义", "chinese", "文言文阅读"),
    ("一般现在时被动语态", "english", "语法填空"),
]
for txt, subj, want in gt:
    got = lm.guess_topic(txt, subj)
    check(got == want, f"guess_topic({subj}, {txt[:14]}…) = {got}（期望 {want}）")
check(lm.guess_topic("", "math").endswith("综合题"), "空文本→学科·综合题")

st = lm.stats()
check(st["events"] == len(lm._read_l1()) and st["facts"] == 3, f"stats 事件/事实数一致（{st}）")

# ---------------- 6. record_outcome 落库 ----------------
lm.reset()
ans_grade = "【题干】已知函数 $f(x)=x^2-2x$，求它的最小值。\n【批改】错。配方时常数项写错了。\n【错因】计算。第三步把 -1 写成了 +1。\n【下一步】重新检查配方那一步。"
out = cl.record_outcome("我写完了，帮我检查一下", ans_grade, {"classroom_phase": "grade", "classroom_intent": "work_check", "socratic": "math"},
                        session_id="sess-X", cfg={"learner_memory_enabled": True}, now=t0)
check(out.get("kind") == "graded" and out.get("verdict") == "wrong" and out.get("error_type") == "计算" and out.get("topic") == "函数与导数",
      f"record_outcome 批改→graded/错/计算/函数与导数（{out.get('kind')},{out.get('verdict')},{out.get('error_type')},{out.get('topic')}）")
check(bool(out.get("fact")) and out["fact"].get("status") == "weak", "批改结果更新 L2 事实为 weak")
out2 = cl.record_outcome("再练一题", "【题干】已知函数…", {"classroom_phase": "practice", "classroom_intent": "practice", "socratic": "math"},
                         session_id="sess-X", cfg={"learner_memory_enabled": True}, now=t0)
check(out2.get("kind") == "practice", "record_outcome 练习→practice 事件")
out3 = cl.record_outcome("我懂了", "【题干】已知函数…", {"classroom_phase": "review", "classroom_intent": "solved_claim", "socratic": "math"},
                         session_id="sess-X", cfg={"learner_memory_enabled": True}, now=t0)
check(out3.get("kind") == "review", "record_outcome 复盘→review 事件")
out4 = cl.record_outcome("下一步", "【题干】已知函数…", {"classroom_phase": "explain", "classroom_intent": "ask", "socratic": "math"},
                         session_id="sess-X", cfg={"learner_memory_enabled": True}, now=t0)
check(out4.get("kind") == "ask", "record_outcome 讲解→ask 事件")
out5 = cl.record_outcome("再练一题", "【题干】…", {"classroom_phase": "practice"}, session_id="sess-X", cfg={"learner_memory_enabled": False})
check(out5 == {}, "learner_memory_enabled=False → 不落库")
kinds = [e.get("kind") for e in lm._read_l1()]
check(kinds.count("graded") == 1 and kinds.count("practice") == 1 and kinds.count("review") == 1 and kinds.count("ask") == 1,
      f"L1 事件类型齐全（{kinds}）")
out6 = cl.record_outcome("检查", "【批改】没写标签", {"classroom_phase": "grade", "socratic": "math"}, cfg={"learner_memory_enabled": True})
check(out6 == {}, "批改输出无法解析判定 → 不落库")

# ---------------- 7. 接线与白名单静态检查 ----------------
src = (HERE / "board.py").read_text(encoding="utf-8")
html = (HERE / "board.html").read_text(encoding="utf-8")
ex = json.loads((HERE / "board_config.example.json").read_text(encoding="utf-8"))
for needle in ("classroom_loop.build_block(", "learner_memory.prompt_block(", "classroom_loop.record_outcome(",
               "classroom_loop.final_push("):
    check(needle in src, f"board.py 含接线「{needle}」")
for needle in ("最后压轴·本回合是当场批改", "最后压轴·本回合是练习", "最后压轴·本回合是复盘"):
    check(needle in cl.final_push({"grade": "grade", "practice": "practice", "review": "review"}[
        {"最后压轴·本回合是当场批改": "grade", "最后压轴·本回合是练习": "practice", "最后压轴·本回合是复盘": "review"}[needle]]),
        f"final_push 含「{needle}」")
check(cl.final_push("explain") == "", "explain 无压轴段")
for k in ("classroom_loop_enabled", "classroom_peer_enabled", "classroom_peer_name", "learner_memory_enabled", "learner_memory_max_chars"):
    check(k in src and k in ex, f"board.py / 配置样例 含 {k}")
check('"quiz_card"' in src, "board.py WIDGET_TYPES 含 quiz_card")
check('"quiz_card"]' in html and '<script src="widgets/quiz_card.js"></script>' in html, "board.html 注册 quiz_card 并加载脚本")
m = re.search(r"var WIDGET_TYPES = \[(.*?)\];", html, re.S)
html_types = re.findall(r'"([a-z_0-9]+)"', m.group(1)) if m else []
check(len(html_types) == 33 and "quiz_card" in html_types, f"board.html WIDGET_TYPES 33 项含 quiz_card（{len(html_types)}）")
wjs = (HERE / "widgets" / "quiz_card.js").read_text(encoding="utf-8")
check('register("quiz_card"' in wjs, "quiz_card.js 自注册")
check("http://" not in wjs and "https://" not in wjs, "quiz_card.js 无外链（离线）")
check("__quiz_card" in wjs and "pick" in wjs and "reset" in wjs, "quiz_card 带测试钩子 pick/reset")
check("【同学·" in cl.prompt_block("explain", "ask", {"classroom_loop_enabled": True}) or "【同学·小π】" in cl.prompt_block("explain", "ask", {}), "默认同学名 小π")

shutil.rmtree(_TMP, ignore_errors=True)
passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)