#!/usr/bin/env python3
"""离线自检：长句转写期间用户又开口，上一段（含加特林/首问）不得被丢弃。"""
from __future__ import annotations
import sys, tempfile, threading, time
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

class FakeASR:
    def __init__(self, text): self.text = text
    def _transcribe_sync(self, pcm, sr): return self.text

with tempfile.TemporaryDirectory(prefix="skydive_asr_queue_") as td:
    base = Path(td)
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({"session_enabled": True, "wake_mode": True, "voice_reply": False,
                "session_synthesis_delay_s": 60.0})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""
    eng._write_request_log = lambda rec: None  # type: ignore
    eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore
    eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)
    eng._session_topic = None; eng._session_supplements = []
    eng._session_resume = None; eng._resume_context = None
    asked: list[str] = []
    eng.ask_async = lambda q, session_id=None: asked.append(q)  # type: ignore
    eng._emit = lambda name, **data: None  # type: ignore
    eng.asr = FakeASR("加特林，我的17题还是不太会做，你帮我想想怎么做")
    eng.asr_ready = True
    eng.asr_lock = threading.Lock()
    eng._load_asr = lambda: None  # type: ignore
    eng._utterance_gen = 2  # 模拟：第一段还在转写时，用户 1.4 秒后又说了一句，speech_start 已把代数加到 2
    eng._final_asr_job(b"fake-pcm", 1, time.time())
    check(len(asked) == 1 and asked[0] == "我的17题还是不太会做，你帮我想想怎么做",
          "晚到的上一段转写仍被处理：加特林唤醒 + 首问没有丢")
    check(eng.session_active, "新会话已开启")
    # 同会话：第一问转写期间又补了一句，上一问不能丢
    eng._utterance_gen = 4
    eng.asr = FakeASR("顺便画个函数图说明")
    eng._final_asr_job(b"fake-pcm2", 3, time.time())
    check(len(asked) == 2 and "顺便画个函数图说明" in asked[-1], "转写期间又补一句：上一问先答，补句进入同会话")
    # 暂停时仍应丢弃（用户主动暂停不该继续解题）
    eng.paused = True
    eng._utterance_gen = 5
    eng.asr = FakeASR("加特林 暂停时说的话")
    eng._final_asr_job(b"fake-pcm3", 5, time.time())
    check(len(asked) == 2, "主动暂停时 ASR 结果不触发")
    eng.paused = False
    eng.stop_evt.set()
    try: eng.solver.shutdown(wait=False)
    except Exception: pass

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
