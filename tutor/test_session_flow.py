#!/usr/bin/env python3
"""离线自检：session 界定/补充合并/整段打通/历史回填（不联网、不写真实数据）。"""
from __future__ import annotations

import copy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import board

# 测试不写真实 tutor.log（避免自检记录混入用户日志）
board.log = lambda *a, **k: None
from session_store import SessionStore, combine_session_question

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


with tempfile.TemporaryDirectory(prefix="skydive_session_test_") as td:
    base = Path(td)
    # 记忆/日志全部指向临时目录，避免污染真实数据
    board.MEMORY_PATH = base / "memory.json"
    board.MEMORY_MD_PATH = base / "memory.md"
    board.REQUESTS_JSONL_PATH = base / "requests.jsonl"
    board.REQUESTS_LOG_PATH = base / "requests.log"
    board.BOARD_USAGE_PATH = base / "usage.jsonl"
    board.SOLUTION_DIR = base / "solutions"
    board.SOLUTION_DIR.mkdir()

    # A) SessionStore 持久化与历史回填
    legacy_dir = base / "legacy_solutions"
    legacy_dir.mkdir()
    (legacy_dir / "board_20261226_210000.md").write_text(
        "提问：旧问题一：求函数最大值\n耗时：3.21s\n\n### 题目\n旧答案一\n", encoding="utf-8")
    (legacy_dir / "board_20261226_211500.md").write_text(
        "提问：旧问题二：几何证明\n耗时：2.50s\n\n### 题目\n旧答案二\n", encoding="utf-8")
    st_path = base / "sessions.json"
    store = SessionStore(st_path, legacy_dir, backfill=True)
    st = store.stats()
    check(st["sessions"] == 2 and st["legacy"] == 2, f"旧 solutions 回填 2 条：{st}")
    check(store.backfill_legacy() == 0, "旧 solutions 只回填一次，不重复")
    s = store.start_session()
    sid = s["id"]
    store.record_user(sid, "question", "二次方程两根都大于1怎么做")
    store.record_assistant(sid, "answer", "单次快答A", seconds=2.1, question="二次方程两根都大于1怎么做")
    store.record_user(sid, "supplement", "补充要求：不要直接给答案，要多讲为什么")
    comb = store.combined_question(sid)
    check("二次方程两根都大于1怎么做" in comb and "补充要求：不要直接给答案，要多讲为什么" in comb and "整体" in comb,
          "session 合并原问题+补充")
    rec = store.get(sid)
    check(rec["revision"] == 2 and rec["synthesis_revision"] == -1, "每次提问/补充 revision 递增")
    store.record_assistant(sid, "synthesis", "整段打通B", seconds=4.2, question=comb)
    store.close_session(sid, "end")
    store2 = SessionStore(st_path, legacy_dir, backfill=True)
    rec2 = store2.get(sid)
    check(rec2 and rec2["final_answer"] == "整段打通B" and rec2["ended_at"] and rec2["synthesis_revision"] == 2,
          "整段打通版/结束时间持久化且重启可读")
    check(store2.get("legacy_20261226_210000")["raw_answer"].startswith("### 题目\n旧答案一"),
          "旧记录可回看问题+解答")
    entries = board.build_history_entries(store2, max_sessions=50)
    newest = entries[0]
    check(newest["tag"] == "已打通" and len(newest["children"]) == 2
          and "整段打通版" in newest["children"][-1]["label"]
          and newest["children"][-1]["payload"]["text"] == "整段打通B"
          and "单次快答" in newest["children"][0]["label"],
          "历史树：最新会话含单次快答+整段打通版，可选回看")
    legacy_entries = [e for e in entries if e["tag"] == "旧记录"]
    check(len(legacy_entries) == 2 and "旧问题一" in legacy_entries[-1]["title"],
          "历史树：旧记录也出现在回看列表")

    # B) 路由：加特林开 session / 补充累积 / 下一个加特林结束旧 session / 结束收尾
    cfg = copy.deepcopy(board.load_config())
    cfg.update({"session_enabled": False, "memory_auto_learn": False, "kb_enabled": False,
                "qtypes_enabled": False, "voice_reply": False, "wake_mode": True,
                "session_synthesis_delay_s": 0.8})
    eng = board.BoardEngine(cfg, callbacks={}, enable_idle=False)
    eng.store = SessionStore(base / "route_sessions.json", base / "empty_solutions", backfill=False)
    eng.cfg = cfg
    logs: list[dict] = []
    asks: list[tuple[str, str | None]] = []
    scheduled: list[str] = []
    submitted: list[tuple[str | None, bool, str]] = []
    eng._write_request_log = lambda rec: logs.append(dict(rec))
    eng.ask_async = lambda question, session_id=None: asks.append((question, session_id if session_id is not None else eng._current_session_id))
    eng._schedule_session_synthesis = lambda sid, delay=None: scheduled.append(sid)
    eng._submit_session_synthesis = lambda sid, display=True, reason="auto": submitted.append((sid, display, reason))

    eng._route_utterance("机枪 语文病句怎么改")
    check(len(eng.store.list_sessions()) == 0 and not asks, "待命时只说‘机枪’不唤醒、不建 session")

    eng._route_utterance("加特林 语文病句怎么改")
    s1 = eng._current_session_id
    check(s1 is not None and len(asks) == 1 and asks[-1][1] == s1 and asks[-1][0] == "语文病句怎么改",
          "‘加特林’开新 session 并记录首问")
    rec = eng.store.get(s1)
    check(rec["base_question"] == "语文病句怎么改" and rec["revision"] == 1 and len(rec["turns"]) == 1,
          "首问写入 session")

    eng._on_answer_recorded(s1, "语文病句怎么改", "快答1", 2.0, {"prompt_tokens": 10, "completion_tokens": 5}, "快速模式")
    rec = eng.store.get(s1)
    check(rec["raw_answer"] == "快答1" and scheduled[-1] == s1, "快答写回 session 并安排安静后整段打通")

    eng._route_utterance("再加一点提示")
    check(len(asks) == 2 and asks[-1][1] == s1 and "补充要求：再加一点提示" in asks[-1][0],
          "不带加特林的后续话作为同一 session 补充合并")
    rec = eng.store.get(s1)
    check(rec["revision"] == 2 and rec["supplements"] == ["再加一点提示"], "补充累积到 session revision=2")

    eng._route_utterance("加特林机枪 第5题怎么做")
    s2 = eng._current_session_id
    old = eng.store.get(s1)
    check(s2 and s2 != s1 and old["ended_at"] and old["closed_reason"] == "next_wake",
          "下一个‘加特林’开始前结束旧 session")
    check(asks[-1][0] == "第5题怎么做" and asks[-1][1] == s2, "新 session 首问单独记录")
    # 旧 session 有未打通的新补充 → 后台补打通（display=False，不覆盖新会话）
    check(any(x[0] == s1 and x[1] is False for x in submitted), "旧 session 未打通时后台补做且不覆盖新白板")

    # 整段打通任务：假模型输出 + 假摄像头帧，验证传给模型的确实是合并后的整段会话
    eng.cfg["kb_enabled"] = False
    eng.cfg["qtypes_enabled"] = False
    captured = {}
    def fake_solve_fast(messages, question, meta=None):
        captured["system"] = messages[0]["content"]
        captured["user"] = messages[1]["content"][-1]["text"]
        captured["question"] = question
        captured["meta"] = dict(meta or {})
        return "### 题目\n整段打通内容\n```widget\n{\"type\":\"flowchart\",\"steps\":[{\"title\":\"看条件\"}]}\n```", {"prompt_tokens": 100, "completion_tokens": 50}, ""
    eng._solve_fast = fake_solve_fast
    eng._select_frame = lambda: object()
    eng._frame_images = lambda fr: ("full_b64", "crop_b64", "整帧+裁剪(测试)")
    eng._record_usage = lambda *a, **k: None
    done_events: list[dict] = []
    eng.cb["answer_done"] = lambda **kw: done_events.append(kw)
    eng._current_session_id = s1
    eng._session_synthesis_job(s1, display=True, reason="auto")
    rec1 = eng.store.get(s1)
    check("【整段会话打通模式" in captured.get("system", "") and "整段会话打通" in captured.get("user", ""),
          "整段打通请求带专用系统提示+合并会话")
    check("补充要求：再加一点提示" in captured.get("question", "") and captured.get("meta", {}).get("synthesis") is True,
          "整段打通使用原问+补充的合并内容")
    check(rec1["final_answer"].startswith("### 题目") and rec1["synthesis_revision"] == rec1["revision"] == 2,
          "整段打通结果写回 session 并标记已打通")
    check(done_events and done_events[-1].get("kind") == "session_synthesis" and "整段打通内容" in done_events[-1].get("text", ""),
          "整段打通完成会推给白板且标明 session_synthesis")

    # 显式“结束”：没有新问题 → 关闭当前 session 并立即整段打通
    eng._current_session_id = s2
    eng._route_utterance("结束")
    rec2 = eng.store.get(s2)
    check(not eng.session_active and rec2["ended_at"] and rec2["closed_reason"] == "end",
          "‘结束’关闭当前 session 回到待命")
    check(any(x[0] == s2 and x[1] is True and x[2] == "end" for x in submitted),
          "‘结束’触发当前 session 整段打通（显示到白板）")

    # 同一句“问题+结束”：先答问题再整段打通
    asks.clear(); submitted.clear()
    eng._route_utterance("加特林 第8题怎么做结束")
    s3 = asks[-1][1]
    check(bool(s3) and not eng.session_active and asks[-1][0] == "第8题怎么做" and eng._current_session_id is None,
          "‘问题+结束’先答问题且归属刚才的 session")
    rec3 = eng.store.get(s3)
    check(rec3["base_question"] == "第8题怎么做" and rec3["ended_at"], "同句结束的 session 已记录并关闭")
    eng._on_answer_recorded(s3, "第8题怎么做", "快答3", 2.0, {}, "快速模式")
    check(any(x[0] == s3 and x[1] is True and x[2] == "end" for x in submitted),
          "同句结束后快答完成 → 立即整段打通")

    eng.shutdown()

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
