#!/usr/bin/env python3
"""Reproducible local-latency benchmark for the "<500 ms local first response" claim.

Measures real components on this machine (no cloud calls):
1. energy-gate voice activation latency (30 ms blocks, 60 ms activation window)
2. CameraBridge capture.request -> new 4K frame on disk (if bridge is running)
3. local preview decode (1024x576 JPEG)
4. local UI status update round-trip (Qt offscreen)
5. local question-block crop + deskew on a synthetic 4K workbook
6. local skew estimation on a 15-degree rotated synthetic 4K workbook

Writes JSON to docs/launch/local_500ms_benchmark.json.
"""
from __future__ import annotations
import json, os, sys, time, statistics, subprocess
from pathlib import Path
import cv2, numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "tutor"))
import vision_region as vr

def med(xs): return round(float(statistics.median(xs)) * 1000.0, 1)

def bench_gate():
    # Reproduces board.py's energy gate arithmetic: 30 ms blocks, 60 ms (2 blocks) activation.
    # Effective latency = 60 ms audio window + per-block compute cost (processing_median_ms).
    rng = np.random.default_rng(7)
    loud = (rng.normal(0, 1800, 480)).clip(-32768, 32767).astype(np.int16).tobytes()
    silent = np.zeros(480, np.int16).tobytes()
    proc = []
    for _ in range(15):
        active = False; loud_ms = 0; t0 = time.perf_counter()
        for pcm in [silent, loud, loud, silent]:
            arr = np.frombuffer(pcm, np.int16).astype(np.float32)
            rms = float(np.sqrt(np.mean(arr * arr))); peak = float(np.max(np.abs(arr)))
            is_loud = rms >= 55 or (peak >= 220 and rms >= 32)
            if not active and is_loud:
                loud_ms += 30
                if loud_ms >= 60:
                    active = True; proc.append(time.perf_counter() - t0); break
            elif not active:
                loud_ms = 0
        assert active
    processing_ms = med(proc)
    effective_ms = round(60.0 + processing_ms, 1)
    return {"audio_activation_window_ms": 60, "processing_median_ms": processing_ms, "median_latency_ms": effective_ms,
            "note": "effective latency = 60 ms activation window + processing time per 30 ms block"}

def _camera_running() -> bool:
    try:
        r = subprocess.run(["/usr/bin/pgrep", "-x", "CameraBridge"], capture_output=True, text=True, timeout=3)
        return r.returncode == 0 and bool(r.stdout.strip())
    except Exception:
        return False


def ensure_camera(cam: Path, jpg: Path):
    """If CameraBridge is not running (or its frame is stale), start it with the current defaults."""
    now = time.time()
    try:
        fresh = jpg.exists() and (now - jpg.stat().st_mtime) < 3.0
    except Exception:
        fresh = False
    if fresh and _camera_running():
        return True, "already running"
    app = HERE / "tutor" / "camera" / "CameraBridge.app"
    if not app.exists():
        return False, "CameraBridge.app not built"
    if _camera_running():
        # process alive but frame stale: leave restart to the app / user; try waiting briefly
        pass
    else:
        args = ["/usr/bin/open", "-g", str(app), "--args", "--out", str(cam),
                "--fps", "0.5", "--preview-fps", "2", "--preview-width", "800",
                "--preview-quality", "0.72", "--width", "auto", "--quality", "0.92"]
        try:
            subprocess.run(args, timeout=8, capture_output=True)
        except Exception as exc:
            return False, f"open failed: {exc}"
    for _ in range(40):
        time.sleep(0.25)
        try:
            if jpg.exists() and (time.time() - jpg.stat().st_mtime) < 2.0:
                return True, "started"
        except Exception:
            pass
    return False, "camera did not produce a fresh frame within 10 s"


def bench_capture():
    cam = Path.home() / "Library/Application Support/SkydiveTutor/camera"
    jpg = cam / "latest.jpg"; req = cam / "capture.request"
    cam.mkdir(parents=True, exist_ok=True)
    started, start_note = ensure_camera(cam, jpg)
    if not jpg.exists():
        return {"available": False, "reason": f"CameraBridge output not present ({start_note})"}
    try:
        meta = json.loads((cam / "meta.json").read_text())
    except Exception:
        meta = {}
    lat = []
    for _ in range(5):
        before = jpg.stat().st_mtime; t0 = time.perf_counter(); req.touch()
        while time.perf_counter() - t0 < 4.0:
            if jpg.stat().st_mtime != before:
                lat.append(time.perf_counter() - t0); break
            time.sleep(0.005)
        time.sleep(0.15)
    if not lat:
        return {"available": False, "reason": "no fresh frame within timeout", "camera": meta.get("device"), "camera_start": start_note}
    return {"available": True, "camera": meta.get("device"), "frame": f"{meta.get('width')}x{meta.get('height')}",
            "camera_start": start_note, "target_fps": meta.get("target_fps"), "preview_width": meta.get("preview_width"),
            "median_ms": med(lat), "trials": len(lat), "runs_ms": [round(x*1000,1) for x in lat]}

def bench_preview_decode():
    p = Path.home() / "Library/Application Support/SkydiveTutor/camera/latest_preview.jpg"
    if not p.exists():
        return {"available": False}
    data = p.read_bytes(); ts = []
    for _ in range(30):
        t = time.perf_counter(); im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR); ts.append(time.perf_counter() - t)
    return {"available": True, "size": f"{im.shape[1]}x{im.shape[0]}", "median_ms": med(ts)}

def bench_ui():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtWidgets import QApplication, QLabel
        app = QApplication.instance() or QApplication([])
        lab = QLabel("idle"); ts = []
        for i in range(30):
            t = time.perf_counter(); lab.setText(f"listening · 听到声音，正在接收 {i}"); app.processEvents(); ts.append(time.perf_counter() - t)
        return {"available": True, "median_ms": med(ts)}
    except Exception as exc:
        return {"available": False, "reason": str(exc)[:120]}

def make_paper():
    im = np.full((2160, 3840, 3), 245, np.uint8)
    for i in range(12):
        cv2.putText(im, f"{18 if i > 4 else 17}. Question {i+1}: The temperature of tea follows theta(t) = a + b e^(-kt), with a,b,k constants.", (360, 300 + i * 150), cv2.FONT_HERSHEY_SIMPLEX, 1.25, (25, 25, 25), 2, cv2.LINE_AA)
    return im

def main():
    paper = make_paper()
    rotated = vr.rotate_bound(paper, 15)
    crop_ts, skew_ts, expand_ts = [], [], []
    for _ in range(3):
        t = time.perf_counter(); jpg, meta = vr.deskew_question_image(paper, (0.08, 0.45, 0.92, 0.92), -4.2, min_width=900, max_height=1600, quality=93); crop_ts.append(time.perf_counter() - t)
        t = time.perf_counter(); est = vr.estimate_skew_angle(rotated); skew_ts.append(time.perf_counter() - t)
        t = time.perf_counter(); box, bmeta = vr.expand_region_to_block(paper, (0.08, 0.45, 0.92, 0.92)); expand_ts.append(time.perf_counter() - t)
    gate = bench_gate(); cap = bench_capture(); prev = bench_preview_decode(); ui = bench_ui()
    complete = bool(cap.get("available"))
    first_stage_ms = (gate["median_latency_ms"] + cap["median_ms"] + ui["median_ms"]) if complete else None
    out = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "machine": "Intel Core i7 Mac (macOS 15.7.9)",
        "note": "Local first-response = voice energy-gate activation (60 ms window + processing) + 4K capture request completion + local UI status update. At speech onset the capture request is written immediately (prefetch) and overlaps ASR. Cloud/LLM generation latency is extra and depends on the chosen provider.",
        "local_first_response": {"complete": complete, "sum_ms": round(first_stage_ms, 1) if complete else None,
                                 "under_500ms": (bool(first_stage_ms < 500) if complete else None),
                                 "components": {"energy_gate": gate, "capture_request": cap, "preview_decode": prev, "ui_status_update": ui}},
        "local_crop_and_deskew": {"synthetic_4k_deskew_median_ms": med(crop_ts), "synthetic_4k_block_expand_median_ms": med(expand_ts), "preset_angle_deg": -4.2, "output": {"width": meta.get("width"), "height": meta.get("height"), "bytes": len(jpg) if jpg else 0}},
        "local_skew_estimation": {"synthetic_4k_rotated_15deg_median_ms": med(skew_ts), "estimated_angle_deg": est.get("angle"), "confidence": est.get("confidence")},
    }
    # Never overwrite the canonical benchmark with an incomplete run (e.g. camera stopped).
    canonical = HERE / "docs/launch/local_500ms_benchmark.json"
    if complete:
        out_path = canonical
    else:
        out_path = HERE / "docs/launch/local_500ms_benchmark.incomplete.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if not complete:
        print("BENCHMARK INCOMPLETE: capture_request unavailable; canonical benchmark was not overwritten.", file=sys.stderr)
        raise SystemExit(2)

if __name__ == "__main__":
    main()
