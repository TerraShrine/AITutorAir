#!/usr/bin/env python3
"""本机离线语音合成（Matcha-TTS zh-baker + Vocos，sherpa-onnx）。

用途：替代 macOS `say` 的 Tingting（机械、语速偏快），给 AI 辅导的语音提示提供更自然的本地女声。
特点：
- 纯离线、CPU 推理；模型已放在 ~/Library/Application Support/SkydiveTutor/models/tts
- 实测这台 Intel i7 上 RTF ≈ 0.25~0.40（40 字提示约 2~4 秒合成）
- 模型词典不含英文字母，因此读前把数学字母/函数名转成中文读音（t→提、Q(t)→丘 提），
  避免出现“字被跳过、话说一半”的问题。
"""
from __future__ import annotations

import os
import re
import threading
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

MODEL_ROOT = Path(os.path.expanduser("~/Library/Application Support/SkydiveTutor/models/tts"))
MATCHA_DIR = MODEL_ROOT / "matcha-icefall-zh-baker"
VOCODER = MODEL_ROOT / "vocos-22khz-univ.onnx"

_LETTER_CN = {
    "a": "诶", "b": "必", "c": "西", "d": "迪", "e": "伊", "f": "艾弗", "g": "吉",
    "h": "艾尺", "i": "艾", "j": "杰", "k": "开", "l": "艾尔", "m": "艾姆", "n": "恩",
    "o": "欧", "p": "皮", "q": "丘", "r": "阿尔", "s": "艾斯", "t": "提", "u": "由",
    "v": "维", "w": "达不溜", "x": "艾克斯", "y": "歪", "z": "贼",
}
_GREEK_CN = {
    "α": "阿尔法", "β": "贝塔", "γ": "伽马", "δ": "德尔塔", "ε": "艾普西龙", "θ": "西塔",
    "λ": "兰姆达", "μ": "缪", "π": "派", "ρ": "柔", "σ": "西格玛", "τ": "陶", "φ": "斐",
    "ω": "欧米伽", "Δ": "德尔塔", "Σ": "西格玛", "Ω": "欧米伽",
}
_FUNC_CN = [
    (r"(?<![A-Za-z])sin(?![A-Za-z])", "正弦"),
    (r"(?<![A-Za-z])cos(?![A-Za-z])", "余弦"),
    (r"(?<![A-Za-z])tan(?![A-Za-z])", "正切"),
    (r"(?<![A-Za-z])cot(?![A-Za-z])", "余切"),
    (r"(?<![A-Za-z])ln(?![A-Za-z])", "自然对数"),
    (r"(?<![A-Za-z])lg(?![A-Za-z])", "常用对数"),
    (r"(?<![A-Za-z])log(?![A-Za-z])", "对数"),
    (r"(?<![A-Za-z])lim(?![A-Za-z])", "极限"),
    (r"(?<![A-Za-z])max(?![A-Za-z])", "最大值"),
    (r"(?<![A-Za-z])min(?![A-Za-z])", "最小值"),
]

_LOCK = threading.Lock()
_TTS: Any = None
_LOAD_ERROR = ""
_LOAD_SECONDS = 0.0


def model_available() -> bool:
    return (MATCHA_DIR / "model-steps-3.onnx").exists() and (MATCHA_DIR / "tokens.txt").exists() and VOCODER.exists()


def prepare_text(text: str) -> str:
    """把提示整理成 Matcha 能正确朗读的中文口语句子（去掉词典不认识的符号/字母串）。"""
    s = str(text or "").strip()
    if not s:
        return ""
    s = re.sub(r"```widget[ \t]*\n[\s\S]*?```", " ", s)
    s = s.replace("**", "").replace("`", "").replace("$", "")
    # 常见函数名先整体换成中文，避免按单字母拆开读成“艾斯 艾 恩”
    for pat, rep in _FUNC_CN:
        s = re.sub(pat, rep, s, flags=re.I)
    # 希腊字母
    for k, v in _GREEK_CN.items():
        s = s.replace(k, v)
    # 数学符号读法（保留在 socratic.to_spoken 之后的兜底）
    for a, b in [
        ("≤", "小于等于"), ("≥", "大于等于"), ("≠", "不等于"), ("≈", "约等于"), ("±", "正负"),
        ("×", "乘"), ("·", "乘"), ("÷", "除以"), ("∠", "角"), ("△", "三角形"), ("∞", "无穷"),
        ("∈", "属于"), ("⊆", "包含于"), ("⊂", "包含于"), ("∪", "并"), ("∩", "交"), ("∅", "空集"),
        ("∴", "所以"), ("∵", "因为"), ("°", "度"),
    ]:
        s = s.replace(a, b)
    # 字母按中文读音读（字母间留空格，避免与相邻汉字粘连）
    s = re.sub(r"[A-Za-z]", lambda m: " " + _LETTER_CN[m.group(0).lower()] + " ", s)
    # 圈号读法
    for i, ch in enumerate("①②③④⑤⑥⑦⑧⑨⑩", 1):
        s = s.replace(ch, f"第{i}点")
    # Matcha 词典不认括号、方括号、井号等；用空格隔开，避免每个括号都停顿
    s = re.sub(r"[()\[\]{}（）【】\[\]《》<>]", " ", s)
    s = re.sub(r"[#*_^~|\\/]", " ", s)
    s = s.replace("=", "等于").replace("+", "加").replace("-", "减")
    s = re.sub(r"[「」“”『』\"']", "", s)
    s = re.sub(r"[，,]{2,}", "，", s)
    s = re.sub(r"\s+", " ", s).strip(" ，,。；;：:")
    # 只保留中文、数字、少量标点和空格；防止漏掉的奇怪字符导致 OOV
    s = re.sub(r"[^\u4e00-\u9fff0-9，。！？；：、\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not re.search(r"[\u4e00-\u9fff0-9]", s):
        return ""
    # 句末补句号，避免合成尾音被截断
    if s and s[-1] not in "。！？；":
        s += "。"
    return s


def load(threads: int = 4, debug: bool = False) -> bool:
    """惰性加载模型；成功返回 True。线程安全，失败会记住原因并回退。"""
    global _TTS, _LOAD_ERROR, _LOAD_SECONDS
    with _LOCK:
        if _TTS is not None:
            return True
        if _LOAD_ERROR:
            return False
        if not model_available():
            _LOAD_ERROR = f"模型文件不全：{MATCHA_DIR} / {VOCODER}"
            return False
        try:
            import sherpa_onnx
            t0 = time.time()
            cfg = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(
                    matcha=sherpa_onnx.OfflineTtsMatchaModelConfig(
                        acoustic_model=str(MATCHA_DIR / "model-steps-3.onnx"),
                        vocoder=str(VOCODER),
                        lexicon=str(MATCHA_DIR / "lexicon.txt"),
                        tokens=str(MATCHA_DIR / "tokens.txt"),
                        dict_dir=str(MATCHA_DIR / "dict"),
                    ),
                    num_threads=max(1, int(threads)),
                    debug=bool(debug),
                    provider="cpu",
                ),
                rule_fsts=",".join(str(MATCHA_DIR / x) for x in ("phone.fst", "date.fst", "number.fst")),
                max_num_sentences=1,
            )
            _TTS = sherpa_onnx.OfflineTts(cfg)
            _LOAD_SECONDS = time.time() - t0
            return True
        except Exception as exc:  # pragma: no cover - environment dependent
            _LOAD_ERROR = f"{type(exc).__name__}: {exc}"
            _TTS = None
            return False


def load_error() -> str:
    return _LOAD_ERROR


def load_seconds() -> float:
    return _LOAD_SECONDS


def is_loaded() -> bool:
    return _TTS is not None


def synthesize(text: str, speed: float = 0.88, sid: int = 0, threads: int = 4) -> tuple[np.ndarray, int, float, str] | None:
    """合成语音。返回 (pcm float32 in [-1,1], sample_rate, synth_seconds, 朗读文本)；失败返回 None。"""
    prepared = prepare_text(text)
    if not prepared:
        return None
    if not load(threads=threads):
        return None
    t0 = time.time()
    try:
        audio = _TTS.generate(prepared, sid=int(sid), speed=float(speed))
        pcm = np.asarray(audio.samples, dtype=np.float32)
        sr = int(audio.sample_rate or 22050)
        if pcm.size == 0:
            return None
        pcm = np.clip(pcm, -1.0, 1.0)
        return pcm, sr, time.time() - t0, prepared
    except Exception as exc:  # pragma: no cover
        global _LOAD_ERROR
        _LOAD_ERROR = f"合成异常：{type(exc).__name__}: {exc}"
        return None


def write_wav(pcm: np.ndarray, sr: int, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(data.tobytes())
