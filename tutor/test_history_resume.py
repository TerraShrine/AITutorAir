#!/usr/bin/env python3
"""离线自检：历史“继续讨论此题”→下一次加特林带着旧题+旧解答继续；历史 payload 带 session_id。"""
from __future__ import annotations
import sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
import board
board.log = lambda *a, **k: None
from session_store import SessionStore

ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond: ok = False

with tempfile.TemporaryDirectory(prefix="skydive_history_resume_") as td:
    base = Path(td)
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({"session_enabled": True, "wake_mode": True, "voice_reply": False,
                "session_synthesis_delay_s": 60.0})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""
    eng._write_request_log = lambda rec: None  # type: ignore
    eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore
    eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)
    eng._session_topic = None
    eng._session_supplements = []
    eng._session_resume = None
    eng._resume_context = None
    asked: list[tuple[str, str | None]] = []
    eng.ask_async = lambda q, session_id=None: asked.append((q, session_id or eng._current_session_id))  # type: ignore
    eng._emit = lambda name, **data: None  # type: ignore

    def speak(t):
        eng._route_utterance(t)

    # 造一条旧记录，验证 payload 带 session_id
    sid0 = eng.store.start_session()["id"]
    eng.store.record_user(sid0, "question", "第17题：已知函数 f(x)=x^2+2x")
    eng.store.record_assistant(sid0, "answer", "### 思路\n先配方看对称轴 x=-1，再讨论区间最值。", seconds=2.0,
                               question="第17题：已知函数 f(x)=x^2+2x")
    entries0 = board.build_history_entries(eng.store, max_sessions=20)
    hit = None
    for e in entries0:
        if (e.get("payload") or {}).get("session_id") == sid0:
            hit = e
            break
    check(hit is not None and (hit.get("payload") or {}).get("session_id") == sid0, "历史条目 payload 带 session_id")
    check(any((c.get("payload") or {}).get("session_id") == sid0 for c in (hit.get("children") or [])),
          "历史子条目（单次快答）payload 也带 session_id")

    # 选中历史继续讨论
    old_payload = {"session_id": sid0, "question": "第17题：已知函数 f(x)=x^2+2x",
                   "text": "### 思路\n先配方看对称轴 x=-1，再讨论区间最值。", "note": "历史回看"}
    eng.set_resume_context(old_payload)
    check(eng._resume_context and eng._resume_context["session_id"] == sid0, "set_resume_context 保存旧题、旧解答、session_id")

    # 下一次“加特林”新 session 首问：包装旧上下文
    speak("加特林 再详细讲讲第二小问的区间最值")
    check(eng.session_active and len(asked) == 1, "加特林 开启新 session 并提交首问")
    q1, sid1 = asked[-1]
    check(sid1 and sid1 != sid0, "开启了新 session（id 与旧会话不同）")
    check("【继续讨论之前的问题】" in q1 and "第17题：已知函数 f(x)=x^2+2x" in q1
          and "先配方看对称轴 x=-1" in q1 and "现在我的新要求：再详细讲讲第二小问的区间最值" in q1,
          "首问自动带上旧题+旧解答+新要求，交给 DeepSeek 续讲")
    rec1 = eng.store.get(sid1) or {}
    check("【继续讨论之前的问题】" in (rec1.get("base_question") or ""), "新 session 的 base_question 也保存续聊上下文（之后整段打通不丢）")
    check(eng._session_resume is None and eng._resume_context is None, "续聊上下文只用一次，不黏到后续会话")

    # 同 session 补充：结合上下文继续
    speak("顺便画个图说明")
    check(len(asked) == 2, "补充要求也会提交")
    q2 = asked[-1][0]
    check("【继续讨论之前的问题】" in q2 and "顺便画个图说明" in q2, "补充要求仍带着原题上下文")

    speak("结束")
    check(not eng.session_active, "结束关闭 session")

    # 下一次普通“加特林”：不再携带旧上下文
    speak("加特林 第4题怎么做")
    check(len(asked) == 3 and "【继续讨论之前的问题】" not in asked[-1][0] and asked[-1][0] == "第4题怎么做",
          "之后新的普通会话不携带旧上下文")
    speak("结束")

    # 选历史后先只喊“加特林”，再说问题，也能续聊
    eng.set_resume_context(old_payload)
    speak("加特林")
    check(eng.session_active and len(asked) == 3, "只喊加特林先唤醒，不提交")
    speak("把对称轴那一步再讲慢一点")
    check(len(asked) == 4 and "【继续讨论之前的问题】" in asked[-1][0] and "把对称轴那一步再讲慢一点" in asked[-1][0],
          "唤醒后的第一句作为续聊首问")
    speak("结束")

    # 选历史后“问题+结束”同一句：也要带上下文
    eng.set_resume_context(old_payload)
    speak("加特林")
    speak("第三问的几何意义是什么 结束 后面这句忽略")
    check(len(asked) == 5 and "【继续讨论之前的问题】" in asked[-1][0] and "第三问的几何意义是什么" in asked[-1][0]
          and "后面这句忽略" not in asked[-1][0], "同句“续聊问题+结束”：带上下文且忽略结束后的内容")
    check(not eng.session_active and eng._session_resume is None, "同句结束后上下文清空")

    # 暂停/唤醒模式重置时清空上下文
    eng.set_resume_context(old_payload)
    eng.set_wake_mode(True)
    check(eng._resume_context is None and eng._session_resume is None, "set_wake_mode 重置续聊上下文")
    eng.set_wake_mode(False)

    eng.stop_evt.set()
    try: eng.solver.shutdown(wait=False)
    except Exception: pass

# 历史对话框有“继续讨论此题”按钮并回调 on_continue
from PySide6.QtWidgets import QApplication
from history_dialog import HistoryDialog
app = QApplication.instance() or QApplication(sys.argv)
cont, shown = [], []
dlg = HistoryDialog(None, None, lambda p: shown.append(p), lambda s: [], on_continue=lambda p: cont.append(p))
dlg._payload = old_payload
check(dlg.btn_continue.text() == "继续讨论此题", "历史对话框新增“继续讨论此题”按钮")
dlg._continue()
check(cont and cont[-1]["question"].startswith("第17题") and not shown, "点击“继续讨论此题”走 on_continue 回调（不触发只读回看）")
dlg._payload = old_payload
dlg._show()
check(shown and shown[-1]["text"].startswith("### 思路"), "“显示到白板”仍走只读回看 on_show")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
