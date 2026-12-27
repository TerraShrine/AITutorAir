#!/usr/bin/env python3
"""Round-9 simulation self-checks (offline, deterministic).

Covers the defects found by simulation:
1. speech-onset 4K prefetch is issued immediately and reused once by the solver
   (typed questions / later questions must request a fresh frame instead);
2. final-ASR queue keeps adjacent follow-up utterances in order under slow ASR,
   stays bounded, and never wedges after an exception;
3. model-angle + local projection fusion covers arbitrary rotation
   (0/15/35/45/90/135/180/270 with ±3° model noise) within 0.8°;
4. question-block expansion keeps every text row of a multi-line question
   (previously 180° questions collapsed to a single row) and deskews/outputs
   upright, uncut images for 0–360° rotations.
"""
from __future__ import annotations
import sys, tempfile, threading, time
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import board
import vision_region as vr

board.log = lambda *a, **k: None

ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


def norm_deg(a):
    return ((float(a) + 180.0) % 360.0) - 180.0


def ang_err(a, b):
    return abs(norm_deg(float(a) - float(b)))


def make_question_image(h=1200, w=1800):
    im = np.full((h, w, 3), 245, np.uint8)
    for i in range(7):
        text = ("18. (i) Solve x^2 - 4x + 3 = 0; (ii) sketch y = x^2 - 4x + 3 on [-1, 4]." if i == 0
                else f"Line {i + 1}: hence x = 1 or x = 3, and the curve meets the axis at (1, 0), (3, 0).")
        cv2.putText(im, text, (90, 150 + i * 120), cv2.FONT_HERSHEY_SIMPLEX, 0.85 if i == 0 else 0.8,
                    (15, 15, 15), 2, cv2.LINE_AA)
    return im


def make_4k_paper():
    im = np.full((2160, 3840, 3), 245, np.uint8)
    for i in range(12):
        cv2.putText(im, f"{18 if i > 4 else 17}. Question {i + 1}: The temperature follows theta(t) = a + b e^(-kt).",
                    (360, 300 + i * 150), cv2.FONT_HERSHEY_SIMPLEX, 1.25, (25, 25, 25), 2, cv2.LINE_AA)
    return im


def test_angle_fusion():
    im = make_question_image()
    bad = 0
    for ang in [0, 5, 15, 20, 25, -12, 35, 45, 60, 90, 135, 180, -90, 270, -135]:
        rot = vr.rotate_bound(im, ang) if ang else im
        for noise in (0, 3, -3):
            model = norm_deg(-ang + noise)
            fu = vr.estimate_skew_with_model(rot, model, 0.65)
            e = ang_err(fu["final"], -ang)
            if e > 0.8:
                bad += 1
                print(f"  angle FAIL rot={ang} noise={noise} final={fu['final']} want={-ang} err={e:.2f}")
    check(bad == 0, "模型角度+本地精修覆盖任意角度（45 组，误差<=0.8°）")


def test_deskew_full_question():
    im = make_question_image()
    bad = []
    for ang in [0, 15, 35, 45, 90, 180, 270, 135]:
        rot = vr.rotate_bound(im, ang) if ang else im
        g = cv2.cvtColor(rot, cv2.COLOR_BGR2GRAY)
        ys, xs = np.where(g < 100)
        h, w = g.shape
        region = (max(0, (xs.min() - 30) / w), max(0, (ys.min() - 30) / h),
                  min(1, (xs.max() + 30) / w), min(1, (ys.max() + 30) / h))
        raw, meta = vr.deskew_question_image(rot, region, -ang, min_width=900, max_height=1600, quality=93)
        if raw is None:
            bad.append((ang, "no output"))
            continue
        out = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        oh, ow = out.shape[:2]
        rows = len(vr._row_blocks(vr._text_mask(out), max(5, int(oh * 0.006))))
        est = vr.estimate_skew_angle(out)["angle"]
        if rows != 7 or abs(est) > 0.5 or meta.get("cut_ink_before") or meta.get("cut_ink_after"):
            bad.append((ang, f"rows={rows} est={est} cut={meta.get('cut_ink_before')}/{meta.get('cut_ink_after')} size={ow}x{oh}"))
    check(not bad, f"多行题块全角度摆正且 7 行完整不切字 {bad if bad else ''}")


class FakeCamera(threading.Thread):
    """Polls capture.request; after `delay` seconds writes a fresh latest.jpg."""
    def __init__(self, cam: Path, delay=0.12):
        super().__init__(daemon=True)
        self.cam = cam
        self.delay = delay
        self.stop_evt = threading.Event()
        self.requests = 0
        self.full = threading.Event()

    def run(self):
        req = self.cam / "capture.request"
        jpg = self.cam / "latest.jpg"
        last = req.stat().st_mtime_ns if req.exists() else 0
        while not self.stop_evt.is_set():
            if req.exists():
                cur = req.stat().st_mtime_ns
                if cur != last:
                    last = cur
                    self.requests += 1
                    time.sleep(self.delay)
                    jpg.write_bytes(b"\xff\xd8\xff\xd9")
            time.sleep(0.01)


def test_prefetch_and_frame_reuse():
    import shutil
    old_cam = board.CAMDIR
    with tempfile.TemporaryDirectory(prefix="skydive_sim_cam_") as td:
        cam = Path(td) / "camera"
        cam.mkdir()
        jpg = cam / "latest.jpg"
        jpg.write_bytes(b"\xff\xd8\xff\xd9")
        old = time.time() - 5
        import os
        os.utime(jpg, (old, old))
        board.CAMDIR = cam
        try:
            fake = FakeCamera(cam)
            fake.start()
            cfg = dict(board.DEFAULT_CONFIG)
            cfg.update({"session_enabled": True, "wake_mode": False, "voice_reply": False})
            eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
            eng.api_key = ""
            eng._write_request_log = lambda rec: None  # type: ignore
            eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore
            events = []
            eng._emit = lambda name, **data: events.append(("emit", name, data))  # type: ignore
            eng.set_state = lambda st, detail="": events.append(("state", st, detail))  # type: ignore
            eng._stage = lambda key, text: events.append(("stage", key, text))  # type: ignore

            eng._speech_t0 = time.time()
            t = time.perf_counter()
            eng._begin_listening_reply()
            call_s = time.perf_counter() - t
            req = cam / "capture.request"
            check(req.exists() and call_s < 0.05, f"语音起音立即写抓拍请求且音频回调不阻塞（{call_s * 1000:.1f} ms）")
            check(any(e[0] == "state" and e[1] == "listening" for e in events)
                  and any(e[0] == "stage" and e[1] == "receive" for e in events),
                  "语音起音同步进入 listening / receive 状态")
            time.sleep(0.30)  # simulate ASR running while 4K frame lands
            req_before = req.stat().st_mtime_ns
            t = time.perf_counter()
            got = eng._request_fresh_frame(timeout=0.9)
            reuse_s = time.perf_counter() - t
            check(got and reuse_s < 0.08 and req.stat().st_mtime_ns == req_before,
                  f"求解阶段复用语音起音预取帧，不再等待二次抓拍（{reuse_s * 1000:.1f} ms）")
            # typed question / later question: must request a fresh frame
            t = time.perf_counter()
            got2 = eng._request_fresh_frame(timeout=1.0)
            wait_s = time.perf_counter() - t
            check(got2 and wait_s >= 0.1 and req.stat().st_mtime_ns != req_before,
                  f"后续打字问题强制抓新帧（{wait_s * 1000:.1f} ms）")
            # stale prefetch marker (>15 s) is not reused
            eng._speech_t0 = time.time() - 30
            eng._speech_capture_requested_at = time.time() - 29
            before = req.stat().st_mtime_ns
            got3 = eng._request_fresh_frame(timeout=1.0)
            check(got3 and req.stat().st_mtime_ns != before, "超过 15 秒的旧预取标记不会被复用")
            fake.stop_evt.set()
            eng.stop_evt.set()
            try:
                eng.asr_exec.shutdown(wait=False)
            except Exception:
                pass
            try:
                eng.partial_exec.shutdown(wait=False)
            except Exception:
                pass
            try:
                eng.solver.shutdown(wait=False)
            except Exception:
                pass
        finally:
            board.CAMDIR = old_cam


def test_asr_queue():
    import shutil
    with tempfile.TemporaryDirectory(prefix="skydive_sim_asr_") as td:
        cfg = dict(board.DEFAULT_CONFIG)
        cfg.update({"session_enabled": True, "wake_mode": True, "voice_reply": False,
                    "session_synthesis_delay_s": 60.0})
        eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
        eng.api_key = ""
        eng._write_request_log = lambda rec: None  # type: ignore
        eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore
        processed = []
        gate = threading.Event()

        def fake_job(pcm, gen, speech_t0, enq_at=None):
            text = pcm.decode()
            if text == "block":
                gate.wait(2.0)
            if text == "boom":
                raise RuntimeError("simulated failure")
            processed.append(text)

        eng._final_asr_job = fake_job  # type: ignore
        # three utterances: first is slow; the next two must not be lost (old single slot lost one)
        gate.clear()
        eng._enqueue_final_asr(b"block", 1, time.time())
        time.sleep(0.05)
        eng._enqueue_final_asr(b"B", 2, time.time())
        eng._enqueue_final_asr(b"C", 3, time.time())
        gate.set()
        t0 = time.time()
        while len(processed) < 3 and time.time() - t0 < 3.0:
            time.sleep(0.02)
        check(processed[:3] == ["block", "B", "C"], f"慢转写期间相邻两段追问不丢且按序处理：{processed[:3]}")
        # bounded queue: 1 running + 3 queued -> oldest pending dropped, newest 2 kept
        processed.clear()
        gate.clear()
        eng._enqueue_final_asr(b"block", 11, time.time())
        time.sleep(0.05)
        eng._enqueue_final_asr(b"B2", 12, time.time())
        eng._enqueue_final_asr(b"C2", 13, time.time())
        eng._enqueue_final_asr(b"D2", 14, time.time())
        gate.set()
        t0 = time.time()
        while len(processed) < 3 and time.time() - t0 < 3.0:
            time.sleep(0.02)
        time.sleep(0.15)
        check(processed[:3] == ["block", "C2", "D2"] and "B2" not in processed,
              f"ASR 待识别队列有界（最多 2 段），积压时丢最旧保留最近：{processed[:3]}")
        # exception must not wedge the drain loop
        processed.clear()
        eng._enqueue_final_asr(b"boom", 21, time.time())
        eng._enqueue_final_asr(b"Y", 22, time.time())
        t0 = time.time()
        while len(processed) < 1 and time.time() - t0 < 2.0:
            time.sleep(0.02)
        check("Y" in processed, f"单个 ASR 任务异常不会卡死后续队列：{processed}")
        eng.stop_evt.set()
        try:
            eng.asr_exec.shutdown(wait=False)
        except Exception:
            pass
        try:
            eng.partial_exec.shutdown(wait=False)
        except Exception:
            pass
        try:
            eng.solver.shutdown(wait=False)
        except Exception:
            pass


def test_4k_perf_guard():
    paper = make_4k_paper()
    rotated = vr.rotate_bound(paper, 15)
    t = time.perf_counter()
    fu = vr.estimate_skew_with_model(rotated, -15.0, 0.65)
    dt = time.perf_counter() - t
    check(ang_err(fu["final"], -15.0) <= 0.8 and dt < 1.2,
          f"4K 图任意角度精修精度与耗时正常（{fu['final']}°，{dt:.2f}s）")
    jpg, meta = vr.deskew_question_image(paper, (0.08, 0.45, 0.92, 0.92), -4.2,
                                         min_width=900, max_height=1600, quality=93)
    check(bool(jpg) and meta.get("method") == "text_block",
          f"4K 题块裁切正常（{meta.get('width')}x{meta.get('height')}）")


if __name__ == "__main__":
    test_angle_fusion()
    test_deskew_full_question()
    test_prefetch_and_frame_reuse()
    test_asr_queue()
    test_4k_perf_guard()
    print("RESULT:", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)