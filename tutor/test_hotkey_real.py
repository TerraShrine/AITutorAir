#!/usr/bin/env python3
"""真实 Quartz 全局热键测试（B2，非纯单测模拟）：
用 CGEventPost 向 HID 事件流投递真实的 flagsChanged 事件（左 Ctrl / 左 Shift），
验证 BoardEngine 的 CGEventTap listen-only 全局热键监听能收到事件并正确开关门控；
并验证 改热键、切回 standby、关闭唤醒词 时监听线程的启停。

仅在 macOS 可跑；非 macOS 直接跳过（exit 0）。
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

if sys.platform != "darwin":
    print("SKIP 非 macOS")
    sys.exit(0)

import board

board.log = lambda *a, **k: None
import Quartz  # type: ignore

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


def wait_until(pred, timeout: float = 2.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.02)
    return pred()


def post_modifier(keycode: int, down: bool, mask: int) -> None:
    ev = Quartz.CGEventCreateKeyboardEvent(None, keycode, bool(down))
    Quartz.CGEventSetType(ev, Quartz.kCGEventFlagsChanged)
    Quartz.CGEventSetFlags(ev, mask if down else 0)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


CTRL_KEY, CTRL_MASK = 59, int(Quartz.kCGEventFlagMaskControl)
SHIFT_KEY, SHIFT_MASK = 56, int(Quartz.kCGEventFlagMaskShift)
OPT_KEY, OPT_MASK = 58, int(Quartz.kCGEventFlagMaskAlternate)
CMD_KEY, CMD_MASK = 55, int(Quartz.kCGEventFlagMaskCommand)

cfg = dict(board.DEFAULT_CONFIG)
cfg.update({
    "session_enabled": False, "voice_reply": False, "wake_mode": True,
    "wake_listen_mode": "hotkey", "wake_hotkey": "left_ctrl",
    "kb_enabled": False, "qtypes_enabled": False, "edu_skills_enabled": False,
    "socratic_enabled": False, "memory_auto_learn": False, "background_tutor_enabled": False,
    "silent_upload_enabled": False,
})
states: list[tuple[str, str]] = []
eng = board.BoardEngine(cfg, callbacks={"state": lambda state="", detail="": states.append((state, detail))}, enable_idle=False)

eng._sync_hotkey_settings()
check(eng._hotkey_mode_evt.is_set(), "hotkey 模式：门控事件已置位（未按热键时音频回调直接 return）")
check(wait_until(lambda: eng._hotkey_monitor_thread is not None and eng._hotkey_monitor_thread.is_alive(), 2.0),
      "全局热键监听线程已启动")
time.sleep(0.5)
check(eng._hotkey_poll_only is False and eng._hotkey_last_error == "",
      f"CGEventTap listen-only 创建成功（错误={eng._hotkey_last_error!r}）")

# 1) 左 Ctrl 按下 → 门控打开；松开 → 门控关闭
post_modifier(CTRL_KEY, True, CTRL_MASK)
check(wait_until(lambda: eng._hotkey_down.is_set(), 2.0), "真实 flagsChanged(Ctrl↓) → BoardEngine 热键按下")
check("已按住 左 Ctrl" in eng._idle_wait_detail(), "按下后待命提示切换为「已按住 左 Ctrl · 说「加特林」唤醒」")
post_modifier(CTRL_KEY, False, 0)
check(wait_until(lambda: not eng._hotkey_down.is_set(), 2.0), "真实 flagsChanged(Ctrl↑) → BoardEngine 热键松开")
check("热键待命" in eng._idle_wait_detail() and "按住 左 Ctrl" in eng._idle_wait_detail(),
      "松开后待命提示回到「热键待命 · 按住 左 Ctrl 后说「加特林」」")

# 2) 无关修饰键（Option）不应误触发
post_modifier(OPT_KEY, True, OPT_MASK)
time.sleep(0.3)
check(not eng._hotkey_down.is_set(), "按 Option 不误触发（当前热键是左 Ctrl）")
post_modifier(OPT_KEY, False, 0)
time.sleep(0.1)

# 3) 改热键为 left_shift：旧键失效、新键生效
eng.cfg["wake_hotkey"] = "left_shift"
eng._sync_hotkey_settings()
check(wait_until(lambda: eng._hotkey_monitor_thread is not None and eng._hotkey_monitor_thread.is_alive(), 2.0),
      "改热键为左 Shift：监听线程已用新键重启")
time.sleep(0.4)
post_modifier(CTRL_KEY, True, CTRL_MASK)
time.sleep(0.3)
check(not eng._hotkey_down.is_set(), "改键后：按左 Ctrl 不再触发")
post_modifier(CTRL_KEY, False, 0)
post_modifier(SHIFT_KEY, True, SHIFT_MASK)
check(wait_until(lambda: eng._hotkey_down.is_set(), 2.0), "改键后：按左 Shift 触发热键按下（真实事件）")
post_modifier(SHIFT_KEY, False, 0)
check(wait_until(lambda: not eng._hotkey_down.is_set(), 2.0), "左 Shift 松开：门控关闭")

# 4) 改热键为右 Option / Command 也应能改（只验证配置同步，不逐个投递）
for key_name in ("right_option", "left_command"):
    eng.cfg["wake_hotkey"] = key_name
    eng._sync_hotkey_settings()
    time.sleep(0.25)
    check(eng._hotkey_monitor_thread is not None and eng._hotkey_monitor_thread.is_alive(),
          f"热键可配置为 {key_name}（{eng._hotkey_label()}）并重启监听")

# 5) 切回 standby：门控关闭、监听线程停止
eng.cfg["wake_listen_mode"] = "standby"
eng._sync_hotkey_settings()
check(not eng._hotkey_mode_evt.is_set(), "切回 standby：门控事件清除（长时间待命监听）")
check(eng._hotkey_monitor_thread is None and not eng._hotkey_down.is_set(),
      "切回 standby：全局热键监听线程停止、热键态清除")

# 6) 关闭唤醒词（wake_mode=False）：热键门控也不启用
eng.cfg["wake_mode"] = False
eng.cfg["wake_listen_mode"] = "hotkey"
eng._sync_hotkey_settings()
check(not eng._hotkey_gate_enabled() and not eng._hotkey_mode_evt.is_set(),
      "关闭唤醒词（wake_mode=False）：热键门控不启用，音频常开")
eng.stop_evt.set()
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)