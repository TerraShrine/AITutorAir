#!/usr/bin/env python3
"""离线自检（r9）：early-stop ASR 提前转写 + 自适应端点 hangover（不联网、不用真麦克风/ASR 模型）。

覆盖（吸收 Freefall / OpenSkydive / StarDive 的「停顿先转写、继续说话就丢弃、完整意图提前收端点」做法）：
1. _intent_complete 规则判定
2. 停顿 350ms 触发提前转写（只对已说 ≥700ms 的句子；每次最多 2 次快照）
3. speech_end 时「没再开口」→ 直接复用提前转写文本，不再入队 final ASR
4. speech_end 时「又开口了」→ 丢弃快照，走原来的 final ASR
5. 提前转写文本像完整意图 → hangover 从 1400ms 降到 600ms；speech_start 恢复 1400ms
6. speech_end 时提前转写还在跑 → 挂起等它完成再自动 route（不重复跑 final ASR）
7. 回退开关 asr_early_stop_enabled=False → 完全走旧链路
"""
from __future__ import annotations

import sys
import tempfile
import threading
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
import board

board.log = lambda *a, **k: None

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


class FakeASR:
    """可控假 ASR：返回固定文本，可延迟。"""

    def __init__(self, text: str, delay: float = 0.0) -> None:
        self.text = text
        self.delay = delay
        self.calls = 0

    def _transcribe_sync(self, pcm: bytes, rate: int) -> str:
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        return self.text


def mk_engine(cfg_extra: dict | None = None):
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({
        "session_enabled": False, "voice_reply": False, "wake_mode": True,
        "kb_enabled": False, "qtypes_enabled": False, "edu_skills_enabled": False,
        "socratic_enabled": False, "memory_auto_learn": False, "background_tutor_enabled": False,
        "silent_upload_enabled": False,
    })
    if cfg_extra:
        cfg.update(cfg_extra)
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.vad = types.SimpleNamespace(cfg=types.SimpleNamespace(hangover_ms=int(cfg.get("vad_hangover_ms", 1400))))
    eng.routed: list[str] = []
    eng.final_enq: list[int] = []
    eng._route_utterance = lambda text, **k: eng.routed.append(text)  # type: ignore
    eng._enqueue_final_asr = lambda pcm, gen, t0: eng.final_enq.append(gen)  # type: ignore
    eng.set_state = lambda *a, **k: None  # type: ignore
    return eng


def wait_until(pred, timeout: float = 3.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.01)
    return pred()


print("== 1) _intent_complete ==")
eng = mk_engine()
for text, want in [
    ("加特林", False),
    ("加特林第二十一题怎么做", True),
    ("这题给我一点提示。", True),
    ("第二小问下一步怎么做？", True),
    ("今天天气不错，我们去吃饭吧。", False),  # 闲聊（句号结尾、无请求词）不缩短 hangover
    ("今天天气怎么样", True),
    ("嗯", False),
]:
    check(eng._intent_complete(text) is want, f"_intent_complete({text!r}) == {want}")

print("== 2) 提前转写触发条件（>700ms 且停顿 350ms） ==")
eng = mk_engine({"asr_early_stop_enabled": True})
eng.asr = FakeASR("加特林第二十一题怎么做", delay=0.0)
eng.asr_ready = True
eng._utt_buf = bytearray(b"\x00" * 32000)  # 1.0s @16k/16bit
eng._utt_ms = 1000
eng._quiet_run_ms = 200  # 尚未到 350ms 停顿
eng._maybe_start_early_asr(False)
check(eng._early_busy is False and eng.asr.calls == 0, "停顿未满 350ms：不启动提前转写")
eng._quiet_run_ms = 360
eng._maybe_start_early_asr(False)
check(wait_until(lambda: not eng._early_busy), "停顿满 350ms：启动提前转写并完成")
check(eng._early_text == "加特林第二十一题怎么做", "提前转写结果写入 _early_text")
check(int(eng.vad.cfg.hangover_ms) == 600, "提前转写像完整意图 → hangover 1400→600ms")
eng._on_speech_start()
check(int(eng.vad.cfg.hangover_ms) == 1400, "speech_start 恢复基础 hangover 1400ms")

print("== 3) speech_end 无再开口 → 直接复用提前转写（跳过 final ASR） ==")
eng = mk_engine({"asr_early_stop_enabled": True})
eng.session_active = True
eng.asr = FakeASR("加特林第二十一题怎么做", delay=0.0)
eng.asr_ready = True
eng._on_speech_start()
eng._utt_buf = bytearray(b"\x00" * 32000)
eng._utt_ms = 1000
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
check(wait_until(lambda: not eng._early_busy and eng._early_text != ""), "提前转写完成")
eng._on_speech_end(b"\x00" * 32000, eng._utterance_gen, eng._speech_t0)
check(wait_until(lambda: len(eng.routed) == 1) and eng.routed == ["加特林第二十一题怎么做"],
      "speech_end：直接复用提前转写文本并路由（不再等 final ASR）")
check(eng.final_enq == [], "speech_end：没有入队 final ASR（省掉整段重转等待）")
check(eng.asr.calls == 1, "整句只转写 1 次")

print("== 4) 又开口了 → 丢弃快照，走原有 final ASR ==")
eng = mk_engine({"asr_early_stop_enabled": True})
eng.session_active = True
eng.asr = FakeASR("加特林", delay=0.0)
eng.asr_ready = True
eng._on_speech_start()
eng._utt_buf = bytearray(b"\x00" * 32000)
eng._utt_ms = 1000
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
wait_until(lambda: not eng._early_busy)
eng._early_loud_after_ms = 300  # 模拟继续说话 300ms
eng._utt_buf.extend(b"\x00" * 64000)
eng._utt_ms = 3000
eng._on_speech_end(b"\x00" * 96000, eng._utterance_gen, eng._speech_t0)
check(eng.routed == [], "又开口：不直接复用旧快照")
check(eng.final_enq == [eng._utterance_gen], "又开口：照旧入队 final ASR 重转")

print("== 5) speech_end 时提前转写还在跑 → 挂起等它完成自动路由 ==")
eng = mk_engine({"asr_early_stop_enabled": True})
eng.session_active = True
eng.asr = FakeASR("这题给我一点提示", delay=0.35)
eng.asr_ready = True
eng._on_speech_start()
eng._utt_buf = bytearray(b"\x00" * 32000)
eng._utt_ms = 1000
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
check(eng._early_busy is True, "提前转写已起跑（仍在转写中）")
eng._on_speech_end(b"\x00" * 32000, eng._utterance_gen, eng._speech_t0)
check(eng._await_early_route is True and eng.final_enq == [], "speech_end：挂起等提前转写，不重复入队 final ASR")
check(wait_until(lambda: eng.routed == ["这题给我一点提示"], timeout=3.0),
      "提前转写完成后自动路由（只转写 1 次）")
check(eng.asr.calls == 1, "同样只转写 1 次")

print("== 6) 回退开关关闭 → 完全走旧链路 ==")
eng = mk_engine({"asr_early_stop_enabled": False})
eng.session_active = True
eng.asr = FakeASR("随便", delay=0.0)
eng.asr_ready = True
eng._on_speech_start()
eng._utt_buf = bytearray(b"\x00" * 32000)
eng._utt_ms = 1000
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
check(eng._early_busy is False, "asr_early_stop_enabled=False：不启动提前转写")
eng._on_speech_end(b"\x00" * 32000, eng._utterance_gen, eng._speech_t0)
check(eng.final_enq == [eng._utterance_gen], "关闭后 speech_end 走原 final ASR 路径")

print("== 7) 每次能量门激活最多 2 次快照；不足 min_ms 不快照 ==")
eng = mk_engine({"asr_early_stop_enabled": True})
eng.asr = FakeASR("嗯", delay=0.0)
eng.asr_ready = True
eng._utt_buf = bytearray(b"\x00" * 16000)
eng._utt_ms = 400
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
check(eng._early_busy is False, "只说 400ms（<700ms）：不快照")
eng._utt_ms = 800
eng._maybe_start_early_asr(False)
wait_until(lambda: not eng._early_busy)
eng._early_loud_after_ms = 300
eng._utt_ms = 1400
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
wait_until(lambda: not eng._early_busy)
eng._early_loud_after_ms = 300
eng._utt_ms = 2000
eng._quiet_run_ms = 400
eng._maybe_start_early_asr(False)
time.sleep(0.05)
check(eng._early_count == 2, "同一句最多 2 次提前转写快照（防 CPU 空转）")

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)