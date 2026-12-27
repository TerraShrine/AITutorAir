#!/usr/bin/env python3
"""离线自检：唤醒词【加特林】严格开关、结束后的静默、语速 0.8 倍。"""
from __future__ import annotations

import sys
import tempfile
import time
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


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


with tempfile.TemporaryDirectory(prefix="skydive_wake_rules_") as td:
    base = Path(td)
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({"session_enabled": False, "wake_mode": True, "tts_rate": 216,
                "voice_reply": False, "session_synthesis_delay_s": 60.0})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""  # 离线自检：绝不发真实 API
    eng._write_request_log = lambda rec: None  # type: ignore
    synth_calls: list[tuple[str | None, bool, str]] = []
    eng._submit_session_synthesis = lambda sid, display=True, reason="auto": synth_calls.append((sid, display, reason))  # type: ignore
    eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)
    eng._session_topic = None
    eng._session_supplements = []
    asked: list[tuple[str, str | None]] = []
    eng.ask_async = lambda q, session_id=None: asked.append((q, session_id))  # type: ignore
    emitted: list[str] = []
    eng._emit = lambda name, **data: emitted.append(str(data.get("text", "")))  # type: ignore

    def speak(t: str) -> None:
        eng._route_utterance(t)

    # 1) 未唤醒：没有“加特林”三字，任何话都不响应、不上传 DeepSeek
    speak("第3题怎么做")
    speak("机枪 第3题怎么画图")
    speak("结束 然后把第4题讲了")
    check(len(asked) == 0 and not eng.session_active, "待命时无「加特林」的话都不触发（含单独的“机枪”、单独的“结束”）")

    # 2) 加特林唤醒并说问题
    speak("加特林 第3题怎么做")
    check(eng.session_active and len(asked) == 1 and asked[-1][0] == "第3题怎么做", "含「加特林」才开启 session 并处理问题")
    sid = eng._current_session_id
    check(bool(sid) and eng.store.get(sid) is not None, "已创建 session 记录")

    # 3) 会话内不带加特林的任何话都作为补充响应
    speak("再讲得细一点")
    speak("画个函数图")
    check(len(asked) == 3 and eng.session_active, "会话内不带触发词的后续话都响应（累计补充 2 条）")
    check(len((eng.store.get(sid) or {}).get("supplements") or []) == 2, "补充已记入同一 session")

    # 4) “结束”立即结束 session；它后面的话忽略
    speak("结束 第9题怎么做")
    check(not eng.session_active and eng._current_session_id is None, "听到「结束」立即结束 session")
    check(len((eng.store.get(sid) or {}).get("supplements") or []) == 2, "「结束」后面的“第9题怎么做”未被当成补充")
    rec = eng.store.get(sid) or {}
    check(bool(rec.get("ended_at")), "session 已关闭记录 ended_at")

    # 5) 结束后说什么都不响应，直到下次出现“加特林”
    for junk in ["第4题怎么做", "继续讲", "结束", "机枪在哪里买", "帮我看看这道题", "记住我喜欢先看思路"]:
        speak(junk)
    check(len(asked) == 3, "单独的“机枪”不算触发词；不含「加特林」的话在结束后不触发任何请求")
    check(not eng.session_active, "结束后仍保持待命（说“结束”或“记住…”也不会重新开启）")

    # 5b) 唤醒词后的短问题（只有 2 个字“画图”）也必须响应
    speak("加特林 画图")
    check(eng.session_active and len(asked) == 4 and asked[-1][0] == "画图", "「加特林 画图」短问题也立即响应")
    speak("结束")
    check(not eng.session_active, "短问题会话可说结束关闭")

    # 6) 新的“加特林”才开启新 session
    n_before = len(asked)
    speak("加特林 第8题怎么做")
    check(eng.session_active and len(asked) == n_before + 1 and asked[-1][0] == "第8题怎么做", "再次出现「加特林」开启新 session")
    new_sid = eng._current_session_id
    check(bool(new_sid) and new_sid != sid, "新 session id 与旧的不同")

    # 6b) 只要话里含“加特林”三个字（如“加特林机枪”）就开启新 session
    speak("结束")
    n_before = len(asked)
    speak("加特林机枪 第8题怎么做")
    check(eng.session_active and len(asked) == n_before + 1 and asked[-1][0] == "第8题怎么做", "含“加特林”三字的“加特林机枪”也能开启新 session")

    # 7) 只喊“加特林”只唤醒，不请求；随后第一句话算首问
    speak("结束")
    check(not eng.session_active, "再次「结束」关闭新 session")
    n_before = len(asked)
    speak("加特林")
    check(eng.session_active and len(asked) == n_before, "单独喊「加特林」只唤醒不触发 DeepSeek")
    speak("第10题怎么做")
    check(len(asked) == n_before + 1 and asked[-1][0] == "第10题怎么做", "唤醒后的第一句作为首问响应")

    # 8) “问题 + 结束”同一句：只处理结束之前的问题，后面忽略
    speak("结束")
    n_before = len(asked)
    speak("加特林")
    speak("第12题怎么做 结束 第13题快讲")
    check(len(asked) == n_before + 1 and asked[-1][0] == "第12题怎么做", "同句“问题+结束+后续”：只处理问题，后续忽略")
    check(not eng.session_active, "同句结束后回到待命")
    speak("第13题怎么做")
    check(len(asked) == n_before + 1, "结束后再提第13题也不响应")

    # 9) 语速：回退 say 已放慢到 190；本地语音用 local_tts_speed 控制
    default_rate = int(board.DEFAULT_CONFIG.get("tts_rate", 0))
    real_cfg = board.load_config()
    check(default_rate == 190, f"DEFAULT_CONFIG tts_rate=190（比旧 216 更慢），实际 {default_rate}")
    check(int(real_cfg.get("tts_rate", 0)) == 190, f"board_config.json tts_rate=190，实际 {real_cfg.get('tts_rate')}")
    check(str(real_cfg.get("tts_engine", "")).lower() == "off" and not bool(real_cfg.get("voice_reply", False)),
          "R2-A 默认关闭语音输出（tts_engine=off / voice_reply=false）")
    captured = {}
    eng.cfg["voice_reply"] = True  # 仅本用例强制打开，测 say 回退路径
    eng.cfg["tts_engine"] = "say"  # 强制测试 say 回退路径
    eng.cfg["tts_rate"] = int(real_cfg.get("tts_rate", 0))
    eng._kill_tts = lambda: None  # type: ignore
    eng._speak_via_builtin = lambda text, voice, rate: (captured.update(rate=rate, voice=voice, text=text) or True)  # type: ignore
    eng._speak_text("测试语速")
    check(captured.get("rate") == 190, f"say 回退实际使用 rate=190，实际 {captured.get('rate')}")

    eng.stop_evt.set()
    try:
        eng.solver.shutdown(wait=False)
    except Exception:
        pass

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
