#!/usr/bin/env python3
"""离线自检：数学口语化清洗 + 本地神经网络 TTS（Matcha-TTS + Vocos）。"""
from __future__ import annotations
import sys, time, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
import board, socratic, local_tts

ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False

# 1) 新契约不再强制【口播】：首段为【题干】，口播标签属于被禁止的旧固定标签
blk, meta = socratic.prompt_block("第17题：已知函数 f(x)=x^3-3x，求过点(-1,-1)的切线方程，我不会", board.DEFAULT_CONFIG)
check("【题干】" in blk and "【口播】不是可选项" not in blk, "新契约不再强制【口播】行，首段为【题干】")

# 2) 历史日志里实际读坏的公式句：不能再出现 cdot / ^ / \ / 花括号 / 负号乱读
raw1 = "【诊断】K2 方法不会 · L1b\n【提示 L1b】「把 $t=0$ 代进 $Q(t)=a+b\\cdot e^{-bt}$，题目给的 $Q(0)=0$ 能定出 $a$ 吗？」\n【停顿】先自己想一分钟。"
sp1 = socratic.voice_text(raw1)
check(all(x not in sp1 for x in ["cdot", "\\", "^", "{", "}", "$"]), f"提示公式里不再朗读 LaTeX 代码（{sp1!r}）")
check("负bt" in sp1 and "乘" in sp1 and "次方" in sp1, f"指数/乘法已转中文口语（{sp1!r}）")
raw2 = "【诊断】K2 方法不会 · L1b\n【提示 L1b】「取 $f(x)=x$，$g(x)=x^2$，代入结论①的 $f(a-b)$ 与 $g(a)-g(b)$ 比一比。」\n【停顿】先写。"
sp2 = socratic.voice_text(raw2)
check("第1点" in sp2 and "f(a 减 b)" in sp2 and "g(a) 减 g(b)" in sp2 and "的平方" in sp2,
      f"圈号、括号内减号与平方都读对（{sp2!r}）")
# 2b) 不再优先读【口播】；白板隐藏口播与旧标签
raw3 = "【诊断】K2 方法不会 · L1b\n【提示 L1b】「把 $a=0$ 代进二次式。」\n【停顿】先写一分钟。\n【口播】把 a 等于零代进去，它还是二次方程吗？"
sp3 = socratic.voice_text(raw3)
check("二次式" in sp3 and "它还是二次方程" not in sp3, "不再优先朗读【口播】，改为取第一段可读引导")
check("【口播】" not in socratic.clean_for_board(raw3), "白板隐藏【口播】行，不重复显示")

# 3) 本地 TTS 文本规范化：字母要读出来，不能被词典跳过；括号/星号要清掉
prep = local_tts.prepare_text(sp1)
check("提" in prep and "丘" in prep and "诶" in prep and "次方" in prep, f"Matcha 文本：字母已转中文读音（{prep!r}）")
check(all(x not in prep for x in "()[]{}*#$^_\\"), f"Matcha 文本不含词典不认的符号（{prep!r}）")
check("正弦" in local_tts.prepare_text("sin α 加 cos β") and "余弦" in local_tts.prepare_text("sin α 加 cos β"),
      "sin/cos 等函数名整体读成中文")
check(local_tts.prepare_text("   $$$###  ") == "", "纯符号文本返回空，交给回退")

# 4) 模型存在时真实合成一段（首次加载约 12 秒）
check(local_tts.model_available(), "本地模型文件已安装（matcha-icefall-zh-baker + vocos）")
if local_tts.model_available():
    t0 = time.time()
    res = local_tts.synthesize("把 t 等于零代进题目条件，能定出 a 吗？", speed=0.88, threads=4)
    load_s = time.time() - t0
    check(res is not None, f"本地语音合成成功（含首次加载 {load_s:.1f}s）")
    if res is not None:
        pcm, sr, secs, prepared = res
        dur = len(pcm) / max(1, sr)
        rtf = secs / max(dur, 0.01)
        check(dur > 1.0 and sr >= 16000, f"输出音频有效（{dur:.1f}s @ {sr}Hz）")
        check(rtf < 1.5, f"合成速度快于实时（RTF {rtf:.2f}，耗时 {secs:.2f}s）")
        check("提" in prepared and "诶" in prepared, "朗读文本已把 t/a 读出来")
        with tempfile.TemporaryDirectory(prefix="local_tts_") as td:
            wav = Path(td) / "sample.wav"
            local_tts.write_wav(pcm, sr, wav)
            check(wav.exists() and wav.stat().st_size > 40000, f"WAV 落盘有效（{wav.stat().st_size if wav.exists() else 0} bytes）")

# 5) BoardEngine 本地分支：合成成功时走本地播放、不调用 say；失败时回退 say
with tempfile.TemporaryDirectory(prefix="tts_board_") as td:
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({"voice_reply": True, "tts_engine": "local", "tts_use_builtin_speaker": True, "tts_rate": 190})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""
    eng._kill_tts = lambda: None  # type: ignore
    import numpy as np
    calls = {"local": 0, "play": 0, "say": 0}
    eng._synth_local = lambda text: (calls.__setitem__("local", calls["local"] + 1) or (np.zeros(22050, dtype=np.float32), 22050))  # type: ignore
    eng._play_pcm_via_builtin = lambda pcm, sr: (calls.__setitem__("play", calls["play"] + 1) or True)  # type: ignore
    eng._speak_via_builtin = lambda text, voice, rate: (calls.__setitem__("say", calls["say"] + 1) or True)  # type: ignore
    eng._speak_text("本地语音测试")
    check(calls == {"local": 1, "play": 1, "say": 0}, f"本地合成成功时只走本地播放（{calls}）")
    eng._synth_local = lambda text: None  # type: ignore
    eng._speak_text("回退测试")
    check(calls["say"] == 1 and calls["local"] == 1, f"本地合成失败时回退 say（{calls}）")

    # 并发到达两条播报：只播最新一条，旧的一条合成完也不能抢声卡
    import threading, time as _time
    played = []
    def slow_synth(text):
        _time.sleep(0.35)
        return (np.zeros(2205, dtype=np.float32), 22050)
    def mock_play(pcm, sr):
        played.append("play")
        return True
    eng._synth_local = slow_synth  # type: ignore
    eng._play_pcm_via_builtin = mock_play  # type: ignore
    t1 = threading.Thread(target=eng._speak_text, args=("旧播报",))
    t1.start(); _time.sleep(0.08)
    t2 = threading.Thread(target=eng._speak_text, args=("新播报",))
    t2.start(); t1.join(timeout=5); t2.join(timeout=5)
    check(played == ["play"] and eng._speech_epoch >= 3, f"并发播报只保留最新一条（播放次数 {len(played)}）")
    eng.stop_evt.set()
    try: eng.solver.shutdown(wait=False)
    except Exception: pass

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
