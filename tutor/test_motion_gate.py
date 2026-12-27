#!/usr/bin/env python3
"""运动门控离线自检：运动时持续上传、停稳补终稿、静止不上传。不联网、不调用 API。"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import board  # noqa: E402


class Dummy:
    def __init__(self, **over):
        self.cfg = copy.deepcopy(board.load_config())
        self.cfg.update({"idle_motion_interval_s": 8, "idle_motion_first_delay_s": 0.8,
                         "idle_final_min_gap_s": 1.5, "idle_settle_s": 1.2,
                         "idle_static_heartbeat_s": 0})
        self.cfg.update(over)
        self._idle_motion_active = False
        self._idle_last_motion_at = 0.0
        self._idle_motion_started_at = 0.0
        self._idle_last_scan_at = 0.0

    def decide(self, now, moved):
        return board.BoardEngine._idle_decide(self, now, moved)


def simulate(d, t0, t1, moved_fn, step=0.4):
    """按 0.4s 采样返回 [(t, action)]，只记录真正扫描的动作。"""
    out = []
    t = t0
    while t <= t1 + 1e-9:
        a = d.decide(t, bool(moved_fn(t)))
        if a.startswith("scan_"):
            out.append((round(t, 1), a))
        t += step
    return out


def main() -> int:
    ok = True

    # 0) 像素运动判定：同帧/噪声/整体亮度漂移不算动；局部位移算动
    e = object.__new__(board.BoardEngine)
    e.cfg = copy.deepcopy(board.load_config())
    base = np.full((36, 64), 235, dtype=np.uint8)
    base[10:16, 10:40] = 30
    noise = np.clip(base.astype(np.int16) + np.random.RandomState(1).randint(-2, 3, base.shape), 0, 255).astype(np.uint8)
    bright = np.clip(base.astype(np.int16) - 12, 0, 255).astype(np.uint8)
    moved_frame = base.copy(); moved_frame[18:24, 20:50] = 40
    checks = [("same", False), ("noise", False), ("brightness", False), ("moved", True)]
    for name, exp in checks:
        got = board.BoardEngine._idle_moved(e, base, {"same": base, "noise": noise, "brightness": bright, "moved": moved_frame}[name])
        print(f"[motion] _idle_moved({name}) = {got} (expect {exp})")
        ok = ok and got == exp

    # A) 已静止：10 分钟内 0 次上传
    d = Dummy(); d._idle_last_scan_at = 990.0; d._idle_last_motion_at = 980.0
    a = simulate(d, 1000.0, 1600.0, lambda t: False)
    print(f"[case A static 600s] scans={len(a)} {a}")
    ok = ok and len(a) == 0

    # B) 从静止持续运动 30 秒，再停下
    d = Dummy(); d._idle_last_scan_at = 990.0; d._idle_last_motion_at = 980.0
    ev = simulate(d, 1000.0, 1030.0, lambda t: True)
    times = [t for t, _ in ev]
    print(f"[case B moving 30s] events={ev}")
    ok = ok and len(ev) >= 3 and all(a == "scan_motion" for _, a in ev)
    if len(times) >= 2:
        gaps = [round(b - a, 1) for a, b in zip(times, times[1:])]
        print(f"[case B intervals] {gaps} (expect ~8.0)")
        ok = ok and all(7.6 <= g <= 8.8 for g in gaps)
    ev2 = simulate(d, 1030.4, 1060.0, lambda t: False)
    print(f"[case B stopped] events={ev2} (expect one scan_settled then static)")
    ok = ok and len(ev2) == 1 and ev2[0][1] == "scan_settled"

    # C) 静止很久后只抖一下 0.4 秒：等停稳只补一张终稿，不连续上传
    d = Dummy(); d._idle_last_scan_at = 1200.0; d._idle_last_motion_at = 1190.0
    ev = simulate(d, 1300.0, 1310.0, lambda t: t < 1300.4)
    print(f"[case C short jitter] events={ev}")
    ok = ok and len(ev) == 1 and ev[0][1] == "scan_settled"

    # D) 停下并扫过终稿后：之后 20 分钟 0 次上传
    after = d._idle_last_scan_at
    ev = simulate(d, after + 0.4, after + 1200.0, lambda t: False)
    print(f"[case D static 20min after settle] scans={len(ev)}")
    ok = ok and len(ev) == 0

    # E) 可选静止心跳：heartbeat=300 时，静止 300 秒才慢扫一次
    d = Dummy(idle_static_heartbeat_s=300); d._idle_last_scan_at = 2000.0
    ev = simulate(d, 2000.4, 2700.0, lambda t: False)
    print(f"[case E static heartbeat 300s] events={ev}")
    ok = ok and len(ev) == 2 and all(a == "scan_heartbeat" for _, a in ev)

    # F) 首次启动没有历史扫描：锚点建立后安静 1.2 秒只扫一次
    d = Dummy(); d._idle_last_scan_at = 0.0; d._idle_motion_active = True
    d._idle_motion_started_at = 3000.0; d._idle_last_motion_at = 3000.0
    ev = simulate(d, 3000.4, 3020.0, lambda t: False)
    print(f"[case F startup] events={ev}")
    ok = ok and len(ev) == 1 and ev[0][1] == "scan_settled"

    # G) _idle_scan 端到端（假 httpx，不联网）：确认 _frame_images 三元组解包正确、摘要更新
    class FakeResp:
        status_code = 200
        text = ""
        def json(self):
            return {"choices": [{"message": {"content": "已看卷：第3题 二次函数"}}],
                    "usage": {"prompt_tokens": 800, "completion_tokens": 12}}
    class FakeClient:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, *a, **k): return FakeResp()
    real_client = board.httpx.Client
    board.httpx.Client = FakeClient
    try:
        s = object.__new__(board.BoardEngine)
        s.cfg = copy.deepcopy(board.load_config()); s.api_key = "test"; s.model = "deepseek-flash"
        s.api_url = "https://example.invalid/chat/completions"; s.page_summary = ""
        s._idle_anchor = None; s._idle_cooldown_s = 30.0; s._next_idle_due = 0.0
        s._frame_images = lambda fr: ("fake_full_b64", "fake_crop_b64", "整帧+裁剪(不旋转·放大)")
        s._save_idle_state = lambda small: None
        s._record_usage = lambda *a, **k: None
        s._emit = lambda *a, **k: None
        class F: small = np.zeros((36, 64), dtype=np.float32)
        s._idle_scan(F(), reason="scan_motion")
        print(f"[case G _idle_scan fake HTTP] summary={s.page_summary!r}")
        ok = ok and s.page_summary == "第3题 二次函数"  # page_summary 存去前缀后的正文，界面再统一加“已看卷：”
    finally:
        board.httpx.Client = real_client

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())