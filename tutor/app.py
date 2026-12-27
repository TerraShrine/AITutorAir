#!/usr/bin/env python3
"""AITutorAir（旧 Word 版）：摄像头直连 + 本地语音监听 + DeepSeek 视觉解题 + 自动写入 Word。

独立于通用桌面 agent 循环，只保留“看试卷 -> 听学生提问 -> 解题 -> 写 Word”这一条链路。
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import datetime as _dt
import fcntl
import io
import json
import os
import queue
import re
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import cv2
import httpx
import numpy as np

APPDIR = Path.home() / "Library" / "Application Support" / "SkydiveTutor"
CAMDIR = APPDIR / "camera"
SOLUTION_DIR = APPDIR / "solutions"
LOG_PATH = APPDIR / "tutor.log"
USAGE_PATH = APPDIR / "usage.jsonl"
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
CAMERA_APP = Path(__file__).resolve().parent / "camera" / "CameraBridge.app"
CREDENTIALS_PATH = Path.home() / "Library" / "Application Support" / "Skydive-Agent" / "credentials.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "model": "deepseek-flash",
    "api_base_url": "https://api.deepseek.com/v1",
    "idle_first_scan_delay_s": 6,
    "idle_min_interval_s": 15,
    "idle_change_threshold": 0.045,
    "idle_scan_max_tokens": 220,
    "solve_max_tokens": 2200,
    "temperature": 0.1,
    "request_timeout_s": 120,
    "voice": "Tingting",
    "tts_use_builtin_speaker": True,
    "speak_answers": True,
    "auto_write_word": True,
    "activate_word_after_write": True,
    "camera_fps": 4,
    "preview_jpeg_quality": 85,
}

SOLVE_SYSTEM = """你是一位严谨、速度优先的高中理科辅导老师，正在通过摄像头看学生的纸质试卷。你会收到两张图：图1是摄像头原始画面，图2是自动裁剪放大的试卷区域（可能没有）。只依据图片中真实可见的内容作答，绝不能编造看不到的题干、选项或数据。

输出必须严格使用以下四段，纯文本，不要 Markdown（不要 #、*、```），不要客套话：
【题目】用一两行复述你看到的题号与关键条件；若图上只有答案没有题干，就如实写“图上为答案页，可见……”，只讲解能确认的内容。
【思路】指出考点与关键突破口，2~4 句。
【解答】分步写清推导、计算或判断，每步一行，用“①②③”编号。公式一律用 Word 可直接显示的 Unicode 写法（例如 2H₂O₂ → 2H₂O + O₂↑、Fe³⁺、SO₄²⁻、x²、√、≤、△），不要写 LaTeX 代码、不要加 $ 符号。
【答案】给出最终答案，简洁明确。

规则：
1. 学生指定题号时，只做该题，并在【题目】开头写清题号。
2. 学生说“这道题/这些题”而图中有多题时，优先做最清晰、最居中的那一题，并在【题目】中写清题号；不要停下来反问。
3. 若关键条件确实看不清，直接写“看不清第X题的条件，请把试卷靠近或摆正”，不要猜测。
4. 全文控制在 550 字以内，优先保证思路和关键步骤完整。"""

SCAN_SYSTEM = "你负责看摄像头里的纸质试卷，只做快速巡查，不解题，不寒暄，不编造。"

WORD_SCRIPT = r"""
on run argv
    set textPath to item 1 of argv
    set activateAfter to item 2 of argv
    set newText to read (POSIX file textPath) as «class utf8»
    tell application "Microsoft Word"
        if (count of documents) = 0 then
            make new document
        end if
        set d to active document
        set docName to name of d
        set oldText to content of text object of d
        end key selection move a story item
        if (length of oldText) > 1 then
            type text selection text ((ASCII character 12) & newText)
        else
            type text selection text newText
        end if
        if activateAfter is "1" then activate
        return docName
    end tell
end run
"""


# ----------------------------------------------------------------------------- utils
def ensure_dirs() -> None:
    for p in (APPDIR, CAMDIR, SOLUTION_DIR):
        p.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    line = f"[{_dt.datetime.now().strftime('%H:%M:%S')}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        if LOG_PATH.exists() and LOG_PATH.stat().st_size > 2_000_000:
            LOG_PATH.write_text("", encoding="utf-8")
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception as exc:
            log(f"config.json 读取失败，使用默认配置: {exc}")
    else:
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return cfg


def load_api_key() -> str:
    env_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("SKYDIVE_API_TOKEN") or ""
    if env_key.strip():
        return env_key.strip()
    try:
        if CREDENTIALS_PATH.exists():
            data = json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
            key = str(data.get("vision_llm_api_key") or "").strip()
            if key:
                return key
    except Exception:
        pass
    for name in (".env.local", ".env"):
        p = ROOT / name
        if not p.exists():
            continue
        try:
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                m = re.match(r"\s*(?:export\s+)?(SKYDIVE_API_TOKEN|DEEPSEEK_API_KEY)\s*=\s*[\"']?([^\"'#\s]+)", line)
                if m:
                    return m.group(2).strip()
        except Exception:
            pass
    return ""


def strip_markdown(text: str) -> str:
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"^```[^\n]*\n?", "", t, flags=re.M)
    t = re.sub(r"\n?```\s*$", "", t)
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = re.sub(r"\$([^$\n]+)\$", r"\1", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def is_filler(text: str) -> bool:
    t = re.sub(r"[\s，。！？、,.!?~～…：:；;\"'“”‘’（）()\-]+", "", text).strip().lower()
    if len(t) <= 1:
        return True
    fillers = {
        "嗯", "嗯嗯", "啊", "啊啊", "哦", "哦哦", "呃", "呃呃", "唉", "诶", "欸", "哈", "哈哈",
        "好的", "好", "行", "可以", "对", "是的", "谢谢", "嗯好", "好嘞", "ok", "okay", "thankyou",
        "so", "the", "and", "um", "uh", "hmm", "嗯哼", "啊哈",
    }
    if t in fillers:
        return True
    if re.fullmatch(r"(?:嗯|啊|哦|呃|唉|诶|哈|ok|okay|so|the|um|uh)+", t):
        return True
    return False


@dataclass
class Frame:
    ts: float
    data: bytes
    sharp: float
    small: np.ndarray
    im: np.ndarray


def page_present(fr: Frame) -> bool:
    """粗判画面中央是否有亮色纸面，避免镜头被遮挡时白调 API。"""
    try:
        g = cv2.cvtColor(fr.im, cv2.COLOR_BGR2GRAY)
        h, w = g.shape[:2]
        roi = g[int(h * 0.10): int(h * 0.96), int(w * 0.18): int(w * 0.86)]
        if roi.size == 0:
            return False
        _, th = cv2.threshold(cv2.GaussianBlur(roi, (5, 5), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        bright = float(th.mean()) / 255.0
        return 0.12 <= bright <= 0.92
    except Exception:
        return False


def crop_page_jpeg(fr: Frame, quality: int = 86, max_long_side: int | None = 1000) -> tuple[bytes | None, tuple[int, int, int, int] | None]:
    """从整帧中裁出试卷区域。max_long_side 默认 1000px（旧调用兼容）；传 None/0 保留原始高分辨率（4K 用）。"""
    try:
        im = fr.im
        h, w = im.shape[:2]
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        th[: int(h * 0.04), :] = 0
        th[int(h * 0.98):, :] = 0
        th[:, : int(w * 0.06)] = 0
        th[:, int(w * 0.94):] = 0
        th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21)))
        contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        best: tuple[float, int, int, int, int] | None = None
        for c in contours:
            x, y, cw, ch = cv2.boundingRect(c)
            area = cw * ch / float(w * h)
            if area < 0.10 or area > 0.94:
                continue
            cx = (x + cw / 2) / w
            cy = (y + ch / 2) / h
            score = (cw * ch) * (1.0 - 0.7 * abs(cx - 0.5) - 0.3 * abs(cy - 0.5))
            if best is None or score > best[0]:
                best = (score, x, y, cw, ch)
        if best is not None:
            _, x, y, cw, ch = best
            m = int(cw * 0.035)
            x = max(0, x - m)
            y = max(0, y - m)
            cw = min(w - x, cw + 2 * m)
            ch = min(h - y, ch + 2 * m)
            crop = im[y: y + ch, x: x + cw]
        else:
            x, y = int(w * 0.28), int(h * 0.10)
            cw, ch = int(w * 0.54), int(h * 0.88)
            crop = im[y: y + ch, x: x + cw]
        if crop.size == 0:
            return None, None
        long_side = max(crop.shape[:2])
        if max_long_side and int(max_long_side) > 0:
            scale = float(max_long_side) / float(long_side)
            if abs(scale - 1.0) > 0.05:
                crop = cv2.resize(crop, (max(1, int(crop.shape[1] * scale)), max(1, int(crop.shape[0] * scale))),
                                  interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ok:
            return None, None
        return buf.tobytes(), (x, y, cw, ch)
    except Exception:
        return None, None


def image_b64(jpeg_bytes: bytes) -> str:
    return base64.b64encode(jpeg_bytes).decode("ascii")


def _find_builtin_speaker_index() -> int | None:
    try:
        import sounddevice as sd
        for idx, d in enumerate(sd.query_devices()):
            if int(d.get("max_output_channels") or 0) > 0 and re.search(
                    r"(MacBook|Mac mini|iMac).*(扬声器|Speakers)|Built-in.*(Speaker|Output)|内置扬声器", str(d.get("name", ""))):
                return idx
    except Exception:
        pass
    return None


class _CoreAudioMute:
    """按设备名找到内置扬声器并读取/设置静音，用于语音播报时临时出声。"""
    _instance: "_CoreAudioMute | None" = None

    def __init__(self) -> None:
        self.ca = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        self.cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
        self.dev_id = self._find_speaker()

    @classmethod
    def instance(cls) -> "_CoreAudioMute":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @staticmethod
    def _fourcc(s: str) -> int:
        return struct.unpack(">I", s.encode("ascii"))[0]

    class _Addr(ctypes.Structure):
        _fields_ = [("mSelector", ctypes.c_uint32), ("mScope", ctypes.c_uint32), ("mElement", ctypes.c_uint32)]

    def _addr(self, sel: str, scope: str, elem: int) -> Any:
        return self._Addr(self._fourcc(sel), self._fourcc(scope), elem)

    def _get_bytes(self, obj: int, sel: str, scope: str, elem: int, size: int) -> bytes | None:
        addr = self._addr(sel, scope, elem)
        buf = (ctypes.c_ubyte * size)()
        sz = ctypes.c_uint32(size)
        rc = self.ca.AudioObjectGetPropertyData(ctypes.c_uint32(obj), ctypes.byref(addr), 0, None, ctypes.byref(sz), buf)
        return bytes(buf[:sz.value]) if rc == 0 else None

    def _name(self, obj: int) -> str:
        data = self._get_bytes(obj, "lnam", "glob", 0, 8)
        if not data or len(data) < 8:
            return ""
        cfstr = ctypes.c_void_p.from_buffer_copy(data[:8]).value
        if not cfstr:
            return ""
        out = ctypes.create_string_buffer(512)
        if self.cf.CFStringGetCString(cfstr, out, 512, 0x08000100):
            return out.value.decode("utf-8", "ignore")
        return ""

    def _find_speaker(self) -> int | None:
        data = self._get_bytes(1, "dev#", "glob", 0, 64 * 4)
        if not data:
            return None
        n = len(data) // 4
        ids = struct.unpack(f"<{n}I", data[: n * 4])
        for dev in ids:
            name = self._name(dev)
            if re.search(r"(MacBook|Mac mini|iMac).*(扬声器|Speakers)|内置扬声器", name):
                return int(dev)
        return None

    def get_mute(self) -> int | None:
        if not self.dev_id:
            return None
        data = self._get_bytes(self.dev_id, "mute", "outp", 0, 4)
        if not data or len(data) < 4:
            return None
        return struct.unpack("<I", data[:4])[0]

    def set_mute(self, muted: int) -> bool:
        if not self.dev_id:
            return False
        addr = self._addr("mute", "outp", 0)
        v = ctypes.c_uint32(int(muted))
        rc = self.ca.AudioObjectSetPropertyData(ctypes.c_uint32(self.dev_id), ctypes.byref(addr), 0, None, 4, ctypes.byref(v))
        return rc == 0


def append_answer_to_word(question: str, answer: str, cfg: dict[str, Any]) -> tuple[bool, str]:
    """把一段解答写进当前 Word 文档末尾；若文档非空，先另起一页。"""
    clean = strip_markdown(answer)
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    qshort = re.sub(r"\s+", " ", question).strip()[:64]
    section = (
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🕘 {now}   学生提问：{qshort}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{clean}\n"
    )
    script_path = APPDIR / "word_write.applescript"
    text_path = APPDIR / "word_pending.txt"
    try:
        script_path.write_text(WORD_SCRIPT, encoding="utf-8")
        text_path.write_text(section, encoding="utf-8")
    except Exception as exc:
        return False, f"写入临时文件失败：{exc}"

    def _run_once() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/usr/bin/osascript", str(script_path), str(text_path), "1" if cfg.get("activate_word_after_write", True) else "0"],
            capture_output=True, text=True, timeout=25,
        )

    try:
        res = _run_once()
        if res.returncode != 0 and ("not running" in res.stderr.lower() or "can’t get application" in res.stderr.lower()
                                    or "无法找到应用程序" in res.stderr or "连接" in res.stderr):
            subprocess.run(["/usr/bin/open", "-a", "Microsoft Word"], timeout=10)
            time.sleep(3.0)
            res = _run_once()
        if res.returncode != 0:
            err = (res.stderr or res.stdout or "").strip().replace("\n", " ")[:260]
            return False, f"Word 写入失败：{err}"
        return True, (res.stdout or "").strip()
    except subprocess.TimeoutExpired:
        return False, "Word 写入超时（可能被弹窗挡住）"
    except Exception as exc:
        return False, f"Word 写入异常：{exc}"


# ----------------------------------------------------------------------------- engine
class TutorEngine:
    def __init__(self, cfg: dict[str, Any], callbacks: dict[str, Callable[..., Any]] | None = None,
                 speak: bool | None = None, write_word: bool | None = None, enable_idle: bool = True) -> None:
        ensure_dirs()
        self.cfg = cfg
        self.cb = callbacks or {}
        self.speak_enabled = bool(cfg.get("speak_answers", True)) if speak is None else bool(speak)
        self.write_word = bool(cfg.get("auto_write_word", True)) if write_word is None else bool(write_word)
        self.enable_idle = enable_idle
        self.api_key = load_api_key()
        self.api_url = str(cfg["api_base_url"]).rstrip("/") + "/chat/completions"
        self.model = str(cfg["model"])
        self.stop_evt = threading.Event()
        self.paused = False
        self.state = "idle"
        self.state_detail = ""

        self.frames: deque[Frame] = deque(maxlen=40)
        self.frames_lock = threading.Lock()
        self.latest_frame: Frame | None = None

        self.audio_q: "queue.Queue[bytes]" = queue.Queue(maxsize=400)
        self.vad = None
        self.asr = None
        self.asr_ready = False
        self.asr_lock = threading.Lock()
        self._utterance_gen = 0
        self._speech_t0 = 0.0
        self._partial_busy = False
        self._partial_last_at = 0.0
        self._partial_last_text = ""

        self._ask_gen = 0
        self._ask_lock = threading.Lock()
        self._answer_buf: list[str] = []
        self.solver = ThreadPoolExecutor(max_workers=2, thread_name_prefix="tutor-solve")
        self.asr_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tutor-asr")
        self.partial_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tutor-partial")

        self.tts_proc: subprocess.Popen[str] | None = None
        self.tts_active = False
        self.tts_lock = threading.Lock()
        self.camera_started_by_us = False
        self._last_camera_spawn = 0.0

        self.idle_busy = False
        self._last_scan_small: np.ndarray | None = None
        self._last_scan_sharp = 0.0
        self._last_scan_at = 0.0
        self._next_idle_due = time.time() + float(cfg.get("idle_first_scan_delay_s", 6))
        self.page_summary = ""
        self.usage_events: deque[dict[str, Any]] = deque(maxlen=800)
        self._load_recent_usage()
        self._threads: list[threading.Thread] = []

    # ---- events
    def _emit(self, name: str, **data: Any) -> None:
        fn = self.cb.get(name)
        if fn is None:
            return
        try:
            fn(**data)
        except Exception as exc:
            log(f"callback {name} 异常: {exc}")

    def set_state(self, state: str, detail: str = "") -> None:
        self.state = state
        self.state_detail = detail
        self._emit("state", state=state, detail=detail)

    def _load_recent_usage(self) -> None:
        try:
            if not USAGE_PATH.exists():
                return
            cutoff = time.time() - 26 * 3600
            for line in USAGE_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[-1500:]:
                try:
                    rec = json.loads(line)
                    if float(rec.get("ts", 0)) >= cutoff:
                        self.usage_events.append(rec)
                except Exception:
                    continue
        except Exception:
            pass

    def usage_costs(self) -> tuple[float, float]:
        now = time.time()
        day0 = _dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        last_hour = sum(float(r.get("cost_cny", 0)) for r in self.usage_events if float(r.get("ts", 0)) >= now - 3600)
        today = sum(float(r.get("cost_cny", 0)) for r in self.usage_events if float(r.get("ts", 0)) >= day0)
        return last_hour, today

    def _record_usage(self, kind: str, usage: dict[str, Any], latency: float) -> None:
        prompt = int(usage.get("prompt_tokens") or 0)
        completion = int(usage.get("completion_tokens") or 0)
        # 用户提供的标准价：输入 ¥1/M、输出 ¥4/M（周末/夜间半价、工作日高峰翻倍未计入）
        cost = prompt * 1.0 / 1_000_000 + completion * 4.0 / 1_000_000
        rec = {
            "ts": time.time(), "kind": kind, "model": self.model,
            "prompt_tokens": prompt, "completion_tokens": completion,
            "cost_cny": round(cost, 6), "latency_s": round(latency, 2),
        }
        self.usage_events.append(rec)
        try:
            with USAGE_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
        self._emit("usage", record=rec)

    # ---- lifecycle
    def start(self, camera: bool = True, audio: bool = True) -> None:
        if camera:
            self.ensure_camera()
            self._spawn(self._frame_loop, "frame-sampler")
            deadline = time.time() + 6.0
            while time.time() < deadline and self.latest_frame is None and not self.stop_evt.is_set():
                time.sleep(0.1)
        self._spawn(self._preload_asr, "asr-preload")
        if audio:
            self._spawn(self._audio_loop, "audio-loop")
        if camera and self.enable_idle:
            self._spawn(self._idle_loop, "idle-watch")
        self.set_state("idle", "待机中 · 纸面变化时自动看卷")

    def _spawn(self, fn: Callable[..., Any], name: str) -> None:
        t = threading.Thread(target=fn, name=name, daemon=True)
        t.start()
        self._threads.append(t)

    def shutdown(self) -> None:
        self.stop_evt.set()
        self._kill_tts()
        try:
            self.solver.shutdown(wait=False, cancel_futures=True)
            self.asr_exec.shutdown(wait=False, cancel_futures=True)
            self.partial_exec.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        # 退出辅导程序时一并关闭摄像头桥接，避免后台继续占用摄像头
        try:
            subprocess.run(["/usr/bin/pkill", "-x", "CameraBridge"], timeout=3)
        except Exception:
            pass

    def ensure_camera(self) -> bool:
        """检查摄像头桥接是否在出帧；没有则自动启动它。"""
        jpg = CAMDIR / "latest.jpg"
        now = time.time()
        fresh = jpg.exists() and (now - jpg.stat().st_mtime) < 3.0
        if fresh:
            return True
        if now - self._last_camera_spawn < 8.0:
            return False
        self._last_camera_spawn = now
        if not CAMERA_APP.exists():
            self._emit("error", message="摄像头桥接 App 不存在，请重新构建 tutor/camera")
            return False
        try:
            subprocess.run([
                "/usr/bin/open", "-n", str(CAMERA_APP), "--args",
                "--out", str(CAMDIR), "--fps", str(int(self.cfg.get("camera_fps", 4))),
                "--width", "1280", "--quality", "0.85",
            ], timeout=8, capture_output=True)
            self.camera_started_by_us = True
            log("已请求启动 CameraBridge")
        except Exception as exc:
            log(f"启动 CameraBridge 失败: {exc}")
            return False
        for _ in range(24):
            if self.stop_evt.is_set():
                return False
            time.sleep(0.25)
            if jpg.exists() and (time.time() - jpg.stat().st_mtime) < 2.0:
                log("CameraBridge 画面已就绪")
                return True
        return False

    # ---- camera frames
    def _frame_loop(self) -> None:
        jpg = CAMDIR / "latest.jpg"
        last_mtime = 0.0
        last_check_spawn = time.time()
        while not self.stop_evt.is_set():
            try:
                if jpg.exists():
                    mt = jpg.stat().st_mtime
                    if mt != last_mtime:
                        last_mtime = mt
                        data = jpg.read_bytes()
                        arr = np.frombuffer(data, np.uint8)
                        im = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                        if im is not None and im.shape[0] >= 240 and im.shape[1] >= 320:
                            gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                            small = cv2.resize(gray, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32)
                            mid = cv2.resize(gray, (640, 360), interpolation=cv2.INTER_AREA)
                            sharp = float(cv2.Laplacian(mid, cv2.CV_32F).var())
                            fr = Frame(ts=time.time(), data=data, sharp=sharp, small=small, im=im)
                            with self.frames_lock:
                                self.frames.append(fr)
                                self.latest_frame = fr
                elif time.time() - last_check_spawn > 4.0:
                    last_check_spawn = time.time()
                    self.ensure_camera()
            except Exception as exc:
                log(f"frame loop: {exc}")
            self.stop_evt.wait(0.09)

    def _fresh_frame(self, max_age: float = 2.5) -> Frame | None:
        with self.frames_lock:
            fr = self.latest_frame
        if fr is not None and time.time() - fr.ts <= max_age:
            return fr
        return None

    def _select_frame(self, speech_t0: float | None = None) -> Frame | None:
        """从最近的摄像头缓存里选最清晰的一帧。

        注意要在“现在”的最近窗口里选，而不是整个说话期间；否则一句长话说完时，
        说话开头的那帧可能已经超过 4 秒被判成过期。
        """
        now = time.time()
        with self.frames_lock:
            frames = list(self.frames)
        if not frames:
            return None
        if now - frames[-1].ts > 3.5:
            return None
        recent = [f for f in frames if f.ts >= now - 2.5 and f.small.mean() > 12]
        if not recent:
            # 最近画面很暗（被遮住/镜头关闭），让模型/界面明确提示
            return None
        return max(recent, key=lambda f: f.sharp)

    def _frame_images(self, fr: Frame) -> tuple[str, str | None, tuple[int, int, int, int] | None]:
        full_b64 = image_b64(fr.data)
        crop, bbox = crop_page_jpeg(fr)
        return full_b64, (image_b64(crop) if crop else None), bbox

    # ---- idle "watching"
    def _idle_loop(self) -> None:
        while not self.stop_evt.is_set():
            self.stop_evt.wait(1.0)
            if not self.enable_idle or self.paused or self.state != "idle" or self.idle_busy:
                continue
            now = time.time()
            if now < self._next_idle_due:
                continue
            fr = self._fresh_frame(3.0)
            if fr is None:
                self.ensure_camera()
                continue
            if not page_present(fr):
                self._next_idle_due = now + 8.0
                if self.page_summary != "未看到试卷":
                    self.page_summary = "未看到试卷"
                    self._emit("page_summary", text="未看到试卷")
                continue
            if self._last_scan_small is not None:
                diff = float(np.mean(np.abs(fr.small - self._last_scan_small))) / 255.0
                if diff < float(self.cfg.get("idle_change_threshold", 0.045)) and fr.sharp <= self._last_scan_sharp * 1.45:
                    # 纸面没变：不调用 API，继续本地看着
                    self._next_idle_due = now + 3.0
                    continue
            self.idle_busy = True
            self._next_idle_due = now + float(self.cfg.get("idle_min_interval_s", 15))
            try:
                self._idle_scan(fr)
            except Exception as exc:
                log(f"idle scan 失败: {exc}")
            finally:
                self.idle_busy = False

    def _idle_scan(self, fr: Frame) -> None:
        if not self.api_key:
            self._emit("error", message="未找到 DeepSeek API Key")
            self._next_idle_due = time.time() + 60
            return
        full_b64, crop_b64, _ = self._frame_images(fr)
        content: list[dict[str, Any]] = [
            {"type": "text", "text": "看看现在的纸面：用一句不超过35字的中文回答，格式为“已看卷：<标题或可见题号>”。如果没看到纸面试卷，只答“未看到试卷”。不要解题。"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + full_b64}},
        ]
        if crop_b64:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + crop_b64}})
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": SCAN_SYSTEM}, {"role": "user", "content": content}],
            "max_tokens": int(self.cfg.get("idle_scan_max_tokens", 220)),
            "temperature": 0.1,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        t0 = time.time()
        last_err = ""
        for attempt in range(2):
            try:
                with httpx.Client(timeout=httpx.Timeout(40.0, connect=8.0)) as client:
                    r = client.post(self.api_url, headers={"Authorization": "Bearer " + self.api_key}, json=payload)
                if r.status_code == 200:
                    data = r.json()
                    text = strip_markdown(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    text = re.sub(r"\s+", " ", text)[:80]
                    if text:
                        self.page_summary = text
                        self._last_scan_small = fr.small.copy()
                        self._last_scan_sharp = fr.sharp
                        self._last_scan_at = time.time()
                        self._record_usage("idle", data.get("usage") or {}, time.time() - t0)
                        self._emit("page_summary", text=text)
                        log(f"idle scan ok ({time.time()-t0:.1f}s): {text}")
                        return
                last_err = f"HTTP {r.status_code}: {r.text[:160]}"
            except Exception as exc:
                last_err = str(exc)[:160]
            # 回退：部分模型/网关不识别 thinking 字段，去掉后用普通非流式再试
            payload.pop("thinking", None)
            payload["max_tokens"] = max(int(payload.get("max_tokens", 220)), 500)
        log(f"idle scan 未成功: {last_err}")

    # ---- audio / ASR
    def _preload_asr(self) -> None:
        try:
            from skydive_agent.audio.asr import ASRConfig, LocalSenseVoiceASR
            if self.asr is None:
                self.asr = LocalSenseVoiceASR(ASRConfig(mode="local"), auto_download=False)
            t0 = time.time()
            self.asr._ensure_loaded_sync()
            self.asr_ready = True
            log(f"ASR ready in {time.time()-t0:.1f}s")
            self._emit("asr_ready", seconds=time.time() - t0)
        except Exception as exc:
            log(f"ASR 加载失败: {exc}\n{traceback.format_exc()}")
            self._emit("error", message=f"本地语音模型加载失败：{exc}")

    def _audio_loop(self) -> None:
        try:
            import sounddevice as sd
            from skydive_agent.audio.vad import VADConfig, make_vad
            self.vad = make_vad(VADConfig(
                backend="silero", sample_rate=16000, frame_ms=30, start_ms=90, hangover_ms=420,
                streaming_partial=True, partial_min_ms=300, partial_interval_ms=260,
            ))
        except Exception as exc:
            log(f"VAD/麦克风初始化失败: {exc}")
            self._emit("error", message=f"麦克风初始化失败：{exc}")
            return

        blocksize = 480  # 30 ms @ 16 kHz

        def _cb(indata, frames, t, status):
            if self.stop_evt.is_set():
                return
            try:
                self.audio_q.put_nowait(bytes(indata))
            except queue.Full:
                pass

        try:
            with sd.RawInputStream(samplerate=16000, blocksize=blocksize, channels=1, dtype="int16", callback=_cb):
                self._emit("mic_ready")
                log("麦克风监听已启动")
                while not self.stop_evt.is_set():
                    try:
                        pcm = self.audio_q.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    # 解题、说话、暂停时丢弃麦克风数据，防止把 TTS 自己录进去
                    if self.paused or self.tts_active or self.state in ("solving", "writing", "speaking"):
                        while not self.audio_q.empty():
                            try:
                                self.audio_q.get_nowait()
                            except queue.Empty:
                                break
                        try:
                            self.vad.reset()
                        except Exception:
                            pass
                        continue
                    try:
                        events = self.vad.feed(pcm)
                    except Exception as exc:
                        log(f"vad.feed 异常: {exc}")
                        continue
                    for ev in events:
                        if ev.kind == "speech_start":
                            self._utterance_gen += 1
                            self._speech_t0 = time.time()
                            self._partial_last_text = ""
                            self._emit("transcript", text="", final=False)
                            self.set_state("listening", "正在听…")
                        elif ev.kind == "speech_partial":
                            self._maybe_partial_asr(ev.pcm, self._utterance_gen)
                        elif ev.kind == "speech_end":
                            gen = self._utterance_gen
                            self.set_state("recognizing", "正在识别语音…")
                            self.asr_exec.submit(self._final_asr_job, ev.pcm, gen, self._speech_t0)
        except Exception as exc:
            log(f"麦克风监听异常: {exc}\n{traceback.format_exc()}")
            self._emit("error", message=f"麦克风监听不可用：{exc}")

    def _maybe_partial_asr(self, pcm: bytes, gen: int) -> None:
        now = time.time()
        if self._partial_busy or not self.asr_ready or now - self._partial_last_at < 0.45 or len(pcm) < 9600:
            return
        self._partial_busy = True
        self._partial_last_at = now

        def _run() -> None:
            try:
                with self.asr_lock:
                    text = self.asr._transcribe_sync(pcm, 16000).strip()
                if gen == self._utterance_gen and self.state == "listening" and text and text != self._partial_last_text and not is_filler(text):
                    self._partial_last_text = text
                    self._emit("transcript", text=text, final=False)
            except Exception:
                pass
            finally:
                self._partial_busy = False

        self.partial_exec.submit(_run)

    def _final_asr_job(self, pcm: bytes, gen: int, speech_t0: float) -> None:
        t0 = time.time()
        try:
            if self.asr is None:
                from skydive_agent.audio.asr import ASRConfig, LocalSenseVoiceASR
                self.asr = LocalSenseVoiceASR(ASRConfig(mode="local"), auto_download=False)
            with self.asr_lock:
                text = self.asr._transcribe_sync(pcm, 16000).strip()
        except Exception as exc:
            log(f"ASR 失败: {exc}")
            if gen == self._utterance_gen:
                self.set_state("idle", "待机中 · 语音识别失败")
                self._emit("error", message=f"语音识别失败：{exc}")
            return
        latency = time.time() - t0
        log(f"ASR {latency:.2f}s -> {text!r}")
        if gen != self._utterance_gen or self.stop_evt.is_set() or self.paused:
            return
        if not text or is_filler(text):
            self._emit("transcript", text="", final=True)
            self.set_state("idle", "待机中 · 纸面变化时自动看卷")
            return
        self._emit("transcript", text=text, final=True)
        self.ask_async(text, speech_t0=speech_t0)
        # 用文字冒烟测试时（没有麦克风）会走 --ask 分支

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        if paused:
            self._ask_gen += 1
            self._kill_tts()
            self.set_state("paused", "已暂停（点“继续”恢复监听）")
        else:
            try:
                if self.vad is not None:
                    self.vad.reset()
            except Exception:
                pass
            while not self.audio_q.empty():
                try:
                    self.audio_q.get_nowait()
                except queue.Empty:
                    break
            self._emit("transcript", text="", final=True)
            self.set_state("idle", "待机中 · 纸面变化时自动看卷")

    # ---- solving
    def _build_messages(self, question: str, full_b64: str, crop_b64: str | None) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = [
            {"type": "text", "text": "图1：摄像头原始画面；图2：自动裁剪放大的纸面区域。"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + full_b64}},
        ]
        if crop_b64:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + crop_b64}})
        content.append({
            "type": "text",
            "text": f"学生刚才问：『{question}』\n请现在完成解答；只输出规定的四段，稍后会自动原样写进 Word。",
        })
        return [{"role": "system", "content": SOLVE_SYSTEM}, {"role": "user", "content": content}]

    def ask_async(self, question: str, speech_t0: float | None = None) -> None:
        question = re.sub(r"\s+", " ", question).strip()
        if not question or self.paused:
            return
        if self.tts_active:
            self._kill_tts()
        self._ask_gen += 1
        ag = self._ask_gen
        self._answer_buf = []
        self._emit("question", text=question)
        self._emit("answer_reset")
        self.set_state("solving", "正在看卷并解题…")
        self.solver.submit(self._solve_worker, question, ag, speech_t0)

    def ask_sync(self, question: str) -> tuple[bool, str, dict[str, Any]]:
        """供 --ask 冒烟测试使用（不依赖 Qt 主循环）。"""
        info: dict[str, Any] = {}
        done = threading.Event()
        old_done = self.cb.get("answer_done")

        def _capture(**kw: Any) -> None:
            info.update(kw)
            done.set()

        self.cb["answer_done"] = _capture
        try:
            self.ask_async(question)
            done.wait(timeout=150.0)
            if not info:
                return False, "", {"error": "等待模型返回超时"}
            return bool(info.get("word_ok", False)), str(info.get("text") or ""), info
        finally:
            if old_done is not None:
                self.cb["answer_done"] = old_done
            else:
                self.cb.pop("answer_done", None)

    def _solve_worker(self, question: str, ag: int, speech_t0: float | None) -> None:
        t0 = time.time()
        word_ok = False
        word_info = ""
        try:
            if not self.api_key:
                raise RuntimeError("未找到 DeepSeek API Key（.env.local / credentials.json）")
            fr = self._select_frame(speech_t0)
            if fr is None:
                raise RuntimeError("摄像头没有画面，请确认摄像头已正对试卷")
            full_b64, crop_b64, _ = self._frame_images(fr)
            messages = self._build_messages(question, full_b64, crop_b64)
            payload: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "stream_options": {"include_usage": True},
                "max_tokens": int(self.cfg.get("solve_max_tokens", 2200)),
                "temperature": float(self.cfg.get("temperature", 0.1)),
            }
            parts: list[str] = []
            usage: dict[str, Any] = {}
            first_at: float | None = None
            headers = {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"}
            timeout = httpx.Timeout(float(self.cfg.get("request_timeout_s", 120)), connect=10.0, write=30.0)
            with httpx.Client(timeout=timeout) as client:
                with client.stream("POST", self.api_url, headers=headers, json=payload) as resp:
                    if resp.status_code != 200:
                        body = resp.read().decode("utf-8", errors="ignore")
                        raise RuntimeError(f"DeepSeek HTTP {resp.status_code}: {body[:220]}")
                    for line in resp.iter_lines():
                        if self.stop_evt.is_set() or ag != self._ask_gen:
                            return
                        if not line:
                            continue
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except Exception:
                            continue
                        if obj.get("usage"):
                            usage = obj["usage"]
                        for ch in obj.get("choices") or []:
                            delta = ch.get("delta") or {}
                            piece = delta.get("content") or ""
                            if piece:
                                if first_at is None:
                                    first_at = time.time()
                                    self.set_state("solving", f"找到思路，正在写解答…（{first_at - t0:.1f}s）")
                                parts.append(piece)
                                self._emit("answer_delta", text=piece)
            if ag != self._ask_gen or self.stop_evt.is_set():
                return
            answer = strip_markdown("".join(parts))
            if not answer:
                raise RuntimeError("DeepSeek 这次没有返回解答内容，请再说一次")
            elapsed = time.time() - t0
            self._record_usage("solve", usage, elapsed)
            log(f"解答完成 {elapsed:.2f}s（首字 {((first_at - t0) if first_at else -1):.2f}s），{len(answer)} 字")
            # 保存到本地，方便回看
            try:
                stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                (SOLUTION_DIR / f"{stamp}.txt").write_text(
                    f"提问：{question}\n耗时：{elapsed:.2f}s\n\n{answer}\n", encoding="utf-8")
            except Exception:
                pass
            # 写入 Word
            if self.write_word:
                self.set_state("writing", "正在写入 Word…")
                word_ok, word_info = append_answer_to_word(question, answer, self.cfg)
                if word_ok:
                    log(f"已写入 Word，文档：{word_info}")
                else:
                    log(word_info)
                    self._emit("error", message=word_info)
            # 更新纸面签名，避免刚答完又触发一次空闲扫描
            self._last_scan_small = fr.small.copy()
            self._last_scan_sharp = fr.sharp
            self._last_scan_at = time.time()
            self._emit("answer_done", text=answer, question=question, seconds=elapsed,
                       word_ok=word_ok, word_info=word_info, usage=usage)
            # 语音总结
            if self.speak_enabled and word_ok:
                self.set_state("speaking", "已写入 Word，语音讲解中…")
                self._speak(self._tts_summary(answer))
            if ag == self._ask_gen and not self.stop_evt.is_set():
                self.set_state("idle", "待机中 · 纸面变化时自动看卷" if word_ok or not self.write_word else "待机中 · 上次未写入 Word")
        except Exception as exc:
            if ag != self._ask_gen or self.stop_evt.is_set():
                return
            msg = str(exc)
            log(f"解题失败: {msg}\n{traceback.format_exc()}")
            self._emit("error", message=msg)
            self._emit("answer_done", text="", question=question, seconds=time.time() - t0,
                       word_ok=False, word_info="", usage={})
            self.set_state("idle", "待机中 · 上次解题失败")

    # ---- TTS
    @staticmethod
    def _tts_summary(answer: str) -> str:
        m = re.search(r"【答案】\s*(.*?)(?=\n【|\Z)", answer, re.S)
        if m:
            body = re.sub(r"\s+", " ", m.group(1)).strip()
            body = re.sub(r"[【】\[\]《》#*`]", "", body)
            if len(body) > 48:
                body = body[:48] + "…"
            return "答案：" + body
        m = re.search(r"【思路】\s*(.*?)(?=\n【|\Z)", answer, re.S)
        if m:
            body = re.sub(r"\s+", " ", m.group(1)).strip()[:70]
            return "思路：" + body
        return "解答已经写入 Word，请查看。"

    def _speak_via_builtin(self, text: str, voice: str) -> bool:
        """先生成语音，再经内置扬声器播放；若内置扬声器处于静音，仅播放期间临时取消静音。"""
        try:
            import wave
            import sounddevice as sd
            idx = _find_builtin_speaker_index()
            if idx is None:
                return False
            aiff = APPDIR / "tts.aiff"
            wav = APPDIR / "tts.wav"
            subprocess.run(["/usr/bin/say", "-v", voice, "-r", "225", "-o", str(aiff), text],
                           check=True, timeout=30, capture_output=True)
            subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@44100", "-c", "1", str(aiff), str(wav)],
                           check=True, timeout=20, capture_output=True)
            with wave.open(str(wav), "rb") as wf:
                sr = wf.getframerate()
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            if pcm.size == 0:
                return False
            ctrl = _CoreAudioMute.instance()
            old_mute = ctrl.get_mute()
            changed = old_mute == 1 and ctrl.set_mute(0)
            if changed:
                time.sleep(0.12)
            try:
                sd.play(pcm, sr, device=idx)
                sd.wait()
            finally:
                if changed:
                    time.sleep(0.08)
                    ctrl.set_mute(1)
            return True
        except Exception as exc:
            log(f"内置扬声器播报失败，回退系统 say: {exc}")
            return False

    def _speak(self, text: str) -> None:
        if not text.strip():
            return
        voice = str(self.cfg.get("voice", "Tingting"))
        self._kill_tts()
        try:
            self.tts_active = True
            if self.cfg.get("tts_use_builtin_speaker", True) and self._speak_via_builtin(text, voice):
                return
            with self.tts_lock:
                self.tts_proc = subprocess.Popen(
                    ["/usr/bin/say", "-v", voice, "-r", "225", text],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True,
                )
            proc = self.tts_proc
            try:
                proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception as exc:
            log(f"TTS 失败: {exc}")
        finally:
            time.sleep(0.25)
            self.tts_active = False
            with self.tts_lock:
                self.tts_proc = None
            try:
                if self.vad is not None:
                    self.vad.reset()
            except Exception:
                pass
            while not self.audio_q.empty():
                try:
                    self.audio_q.get_nowait()
                except queue.Empty:
                    break

    def _kill_tts(self) -> None:
        with self.tts_lock:
            proc = self.tts_proc
            self.tts_proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        self.tts_active = False

        # 允许 TTS 播放结束后清空积压的麦克风数据，避免把自己截进去
        self._flush_audio()

    def _flush_audio(self) -> None:
        while not self.audio_q.empty():
            try:
                self.audio_q.get_nowait()
            except queue.Empty:
                break


# ----------------------------------------------------------------------------- GUI
def run_gui(cfg: dict[str, Any]) -> int:
    from PySide6.QtCore import QObject, Qt, QTimer, Signal
    from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
    from PySide6.QtWidgets import (
        QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
        QSizePolicy, QTextBrowser, QVBoxLayout, QWidget,
    )

    class Bridge(QObject):
        state = Signal(str, str)
        transcript = Signal(str, bool)
        question = Signal(str)
        answer_reset = Signal()
        answer_delta = Signal(str)
        answer_done = Signal(dict)
        page_summary = Signal(str)
        error = Signal(str)
        asr_ready = Signal(float)
        usage = Signal(dict)
        mic_ready = Signal()

    class TutorWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("AITutorAir")
            self.resize(440, 500)
            self.move(28, 96)
            self.setMinimumSize(400, 440)
            flags = Qt.Window | Qt.WindowTitleHint | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint
            if cfg.get("always_on_top", True):
                flags |= Qt.WindowStaysOnTopHint
            self.setWindowFlags(flags)
            self.setWindowIcon(self._make_icon())
            self._answer_text = ""
            self._last_jpg_mtime = 0.0
            self._last_pix: QPixmap | None = None
            self._build_ui()
            self.bridge = Bridge()
            self.engine = TutorEngine(cfg, callbacks={
                "state": lambda state, detail: self.bridge.state.emit(state, detail),
                "transcript": lambda text, final: self.bridge.transcript.emit(text, final),
                "question": lambda text: self.bridge.question.emit(text),
                "answer_reset": lambda: self.bridge.answer_reset.emit(),
                "answer_delta": lambda text: self.bridge.answer_delta.emit(text),
                "answer_done": lambda **kw: self.bridge.answer_done.emit(kw),
                "page_summary": lambda text: self.bridge.page_summary.emit(text),
                "error": lambda message: self.bridge.error.emit(message),
                "asr_ready": lambda seconds: self.bridge.asr_ready.emit(seconds),
                "usage": lambda record: self.bridge.usage.emit(record),
                "mic_ready": lambda: self.bridge.mic_ready.emit(),
            })
            self._wire()
            self.engine.start(camera=True, audio=True)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self._tick)
            self.timer.start(120)

        def _make_icon(self) -> QIcon:
            pm = QPixmap(128, 128)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#2f6bff"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(6, 6, 116, 116, 28, 28)
            p.setPen(QColor("white"))
            f = QFont("PingFang SC", 54)
            f.setBold(True)
            p.setFont(f)
            p.drawText(pm.rect(), Qt.AlignCenter, "辅")
            p.end()
            return QIcon(pm)

        def _build_ui(self) -> None:
            root = QWidget()
            root.setObjectName("root")
            outer = QVBoxLayout(root)
            outer.setContentsMargins(14, 14, 14, 14)
            outer.setSpacing(10)

            card = QFrame()
            card.setObjectName("card")
            lay = QVBoxLayout(card)
            lay.setContentsMargins(12, 12, 12, 12)
            lay.setSpacing(8)

            top = QHBoxLayout()
            self.dot = QLabel("●")
            self.dot.setStyleSheet("color:#2fbf71; font-size:14px;")
            self.status = QLabel("正在启动…")
            self.status.setObjectName("status")
            self.status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            self.status.setWordWrap(True)
            self.btn_pause = QPushButton("暂停")
            self.btn_pause.setFixedWidth(58)
            top.addWidget(self.dot)
            top.addWidget(self.status, 1)
            top.addWidget(self.btn_pause)
            lay.addLayout(top)

            self.preview = QLabel("正在打开摄像头…")
            self.preview.setObjectName("preview")
            self.preview.setAlignment(Qt.AlignCenter)
            self.preview.setFixedSize(410, 231)
            self.preview.setStyleSheet("background:#111827; color:#9ca3af; border-radius:10px;")
            lay.addWidget(self.preview, 0, Qt.AlignHCenter)

            self.transcript = QLabel("")
            self.transcript.setObjectName("transcript")
            self.transcript.setWordWrap(True)
            self.transcript.setMinimumHeight(20)
            lay.addWidget(self.transcript)

            ans_title = QHBoxLayout()
            self.answer_head = QLabel("解题与写 Word")
            self.answer_head.setObjectName("sectionTitle")
            self.pin = QCheckBox("窗口置顶")
            self.pin.setChecked(bool(cfg.get("always_on_top", True)))
            ans_title.addWidget(self.answer_head)
            ans_title.addStretch(1)
            ans_title.addWidget(self.pin)
            lay.addLayout(ans_title)

            self.answer = QTextBrowser()
            self.answer.setObjectName("answer")
            self.answer.setOpenExternalLinks(False)
            self.answer.setPlaceholderText("等待你开口提问。纸面发生变化时会自动看卷，但不会一直调用 API。")
            self.answer.setStyleSheet(
                "QTextBrowser { background:#f7f8fc; border:1px solid #e6e9f2; border-radius:10px; "
                "padding:8px; font-size:13px; line-height:1.5; }"
            )
            lay.addWidget(self.answer, 1)

            bottom = QHBoxLayout()
            self.cost = QLabel("近1小时 ¥0.000 · 今日 ¥0.000")
            self.cost.setObjectName("cost")
            self.word_state = QLabel("Word：待命")
            self.word_state.setObjectName("wordState")
            bottom.addWidget(self.cost)
            bottom.addStretch(1)
            bottom.addWidget(self.word_state)
            lay.addLayout(bottom)

            outer.addWidget(card)
            self.setCentralWidget(root)
            self.setStyleSheet("""
                QWidget#root { background:#eef1f8; }
                QFrame#card { background:#ffffff; border-radius:16px; }
                QLabel { color:#1f2937; font-family:"PingFang SC"; font-size:13px; }
                QLabel#status { font-size:14px; font-weight:600; }
                QLabel#transcript { color:#374151; font-size:13px; }
                QLabel#sectionTitle { color:#6b7280; font-size:12px; font-weight:600; }
                QLabel#cost, QLabel#wordState { color:#6b7280; font-size:11px; }
                QPushButton { background:#eef1ff; color:#2848c7; border:none; border-radius:8px;
                              padding:6px 10px; font-family:"PingFang SC"; font-size:12px; font-weight:600; }
                QPushButton:hover { background:#dfe5ff; }
                QPushButton:checked { background:#2f6bff; color:white; }
                QCheckBox { color:#6b7280; font-family:"PingFang SC"; font-size:12px; spacing:5px; }
            """)

        def _wire(self) -> None:
            b = self.bridge
            b.state.connect(self._on_state)
            b.transcript.connect(self._on_transcript)
            b.question.connect(self._on_question)
            b.answer_reset.connect(self._on_answer_reset)
            b.answer_delta.connect(self._on_answer_delta)
            b.answer_done.connect(self._on_answer_done)
            b.page_summary.connect(self._on_page_summary)
            b.error.connect(self._on_error)
            b.asr_ready.connect(lambda _: self._set_hint(""))
            b.mic_ready.connect(lambda: None)
            self.btn_pause.clicked.connect(self._toggle_pause)
            self.pin.toggled.connect(self._toggle_pin)

        def _toggle_pin(self, on: bool) -> None:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
            self.show()

        def _toggle_pause(self) -> None:
            paused = not self.engine.paused
            self.engine.set_paused(paused)
            self.btn_pause.setText("继续" if paused else "暂停")

        def _on_state(self, state: str, detail: str) -> None:
            colors = {"idle": "#2fbf71", "listening": "#f59e0b", "recognizing": "#f59e0b",
                      "solving": "#2f6bff", "writing": "#2f6bff", "speaking": "#8b5cf6",
                      "paused": "#9ca3af"}
            self.dot.setStyleSheet(f"color:{colors.get(state, '#2fbf71')}; font-size:14px;")
            label = {"idle": "待机中", "listening": "正在听…", "recognizing": "正在识别语音…",
                     "solving": "正在解题…", "writing": "正在写入 Word…", "speaking": "语音讲解中…",
                     "paused": "已暂停"}.get(state, state)
            self.status.setText(f"{label}" + (f" · {detail}" if detail and state != "idle" else ""))
            if state == "idle":
                self._set_hint(detail)

        def _set_hint(self, detail: str) -> None:
            if self.engine.page_summary:
                s = self.engine.page_summary
            elif not self.engine.asr_ready:
                s = "语音模型加载中…"
            else:
                s = "纸面未变化时不调用 API；开口提问会立即抓帧解题。"
            self.status.setText("待机中 · " + s if self.engine.state == "idle" else self.status.text())

        def _on_transcript(self, text: str, final: bool) -> None:
            if text:
                self.transcript.setText(("你：" if final else "正在听：") + text)
            else:
                self.transcript.setText("")

        def _on_question(self, text: str) -> None:
            self.transcript.setText("你：" + text)
            self._answer_text = ""
            self.answer.setPlainText("正在看卷并解题…")

        def _on_answer_reset(self) -> None:
            self._answer_text = ""
            self.answer.setPlainText("正在看卷并解题…")

        def _on_answer_delta(self, chunk: str) -> None:
            self._answer_text += chunk
            self.answer.setPlainText(self._answer_text)
            sb = self.answer.verticalScrollBar()
            sb.setValue(sb.maximum())

        def _on_answer_done(self, info: dict) -> None:
            text = str(info.get("text") or "")
            if text:
                self._answer_text = text
                self.answer.setPlainText(text)
            ok = bool(info.get("word_ok"))
            if ok:
                self.word_state.setText(f"Word：已写入（{info.get('word_info') or '当前文档'}）")
            elif self.engine.write_word:
                self.word_state.setText("Word：未写入")
            if not self.engine.speak_enabled or not ok:
                self._set_hint("")

        def _on_page_summary(self, text: str) -> None:
            if self.engine.state == "idle":
                self.status.setText("待机中 · " + text)
            if not self._answer_text:
                self.answer.setPlaceholderText(text + "\n\n等待你开口提问；回答会自动写进当前 Word 文档。")

        def _on_error(self, message: str) -> None:
            self.transcript.setText("⚠︎ " + message)
            if self.word_state.text().startswith("Word："):
                self.word_state.setText("Word：写入异常")

        def _tick(self) -> None:
            jpg = CAMDIR / "latest.jpg"
            try:
                if jpg.exists():
                    mt = jpg.stat().st_mtime
                    if mt != self._last_jpg_mtime:
                        self._last_jpg_mtime = mt
                        data = jpg.read_bytes()
                        pm = QPixmap()
                        if pm.loadFromData(data, "JPG"):
                            self._last_pix = pm
                if self._last_pix is not None:
                    self.preview.setPixmap(self._last_pix.scaled(
                        self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                elif not jpg.exists():
                    self.preview.setText("摄像头未就绪\n请检查「CameraBridge」的摄像头权限")
            except Exception:
                pass
            h, d = self.engine.usage_costs()
            self.cost.setText(f"近1小时 ¥{h:.3f} · 今日 ¥{d:.3f}")
            if self.engine.state == "solving" and not self._answer_text and self.engine._fresh_frame(3.0) is None:
                self.status.setText("正在解题 · 等待摄像头画面…")

        def closeEvent(self, event) -> None:  # type: ignore[override]
            try:
                self.timer.stop()
                self.engine.shutdown()
            except Exception:
                pass
            event.accept()

    app = QApplication(sys.argv)
    app.setApplicationName("AITutorAir")
    win = TutorWindow()
    win.show()
    return app.exec()


# ----------------------------------------------------------------------------- CLI
def main() -> int:
    parser = argparse.ArgumentParser(description="AITutorAir（旧 Word 版）")
    parser.add_argument("--ask", help="不解 GUI、直接问一个问题并写入 Word（自检用）")
    parser.add_argument("--no-speak", action="store_true")
    parser.add_argument("--no-word", action="store_true")
    parser.add_argument("--no-idle", action="store_true")
    parser.add_argument("--audio-test", action="store_true", help="只启动语音监听并在终端打印识别结果")
    args = parser.parse_args()
    ensure_dirs()
    cfg = load_config()

    # 单实例：防止重复双击启动两个监听进程（--ask / --audio-test 自检除外）
    if not args.ask and not args.audio_test:
        _lock = (APPDIR / "tutor.lock").open("w")
        try:
            fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("AITutorAir 已在运行，忽略重复启动", flush=True)
            return 0

    if args.ask:
        log(f"=== --ask 自检：{args.ask}")
        result: dict[str, Any] = {}

        def _done(**kw):
            result.update(kw)
            txt = kw.get("text") or ""
            print("\n===== 解答 =====\n" + txt + "\n================", flush=True)
            print(f"word_ok={kw.get('word_ok')} word_info={kw.get('word_info')} seconds={kw.get('seconds'):.2f}", flush=True)

        engine = TutorEngine(cfg, callbacks={
            "state": lambda **kw: print(f"[state] {kw.get('state')} {kw.get('detail','')}", flush=True),
            "answer_delta": lambda **kw: None,
            "answer_done": _done,
            "error": lambda **kw: print(f"[error] {kw.get('message')}", flush=True),
            "page_summary": lambda **kw: print(f"[page] {kw.get('text')}", flush=True),
        }, speak=False if args.no_speak else None, write_word=False if args.no_word else None, enable_idle=False)
        engine.start(camera=True, audio=False)
        ok = False
        try:
            _word_ok, _text, _info = engine.ask_sync(args.ask)
            print("\n===== 解答 =====\n" + _text + "\n================", flush=True)
            print(f"word_ok={_info.get('word_ok')} word_info={_info.get('word_info')} seconds={float(_info.get('seconds') or 0):.2f}", flush=True)
            ok = bool(_text) and (bool(_info.get("word_ok")) or args.no_word)
        finally:
            engine.shutdown()
        return 0 if ok else 1

    if args.audio_test:
        def _cb(name: str):
            return lambda **kw: print(f"[{name}] {kw}", flush=True)
        engine = TutorEngine(cfg, callbacks={
            "state": _cb("state"), "transcript": _cb("transcript"), "answer_done": _cb("answer_done"),
            "error": _cb("error"), "asr_ready": _cb("asr_ready"), "mic_ready": _cb("mic_ready"),
        }, speak=False, write_word=False, enable_idle=False)
        engine.start(camera=True, audio=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            engine.shutdown()
        return 0

    return run_gui(cfg)


if __name__ == "__main__":
    sys.exit(main())