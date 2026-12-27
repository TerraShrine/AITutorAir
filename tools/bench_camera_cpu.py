#!/usr/bin/env python3
"""Measure CameraBridge CPU under old (4fps/1024 preview, 1fps 4K) vs new (2fps/800 preview, 0.5fps 4K) args.
Spawns its own CameraBridge with its own output dir and always terminates it in finally."""
from __future__ import annotations
import json, os, shutil, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "tutor/camera/CameraBridge.app/Contents/MacOS/CameraBridge"
OUT = Path("/tmp/ATA_cam_bench")

def sample(outdir: Path, args: list[str], warm_s=3.5, n=4) -> dict:
    if outdir.exists(): shutil.rmtree(outdir)
    outdir.mkdir(parents=True)
    log = open(outdir / "stderr.txt", "wb")
    p = subprocess.Popen([str(EXE), "--out", str(outdir), *args], stdout=subprocess.DEVNULL, stderr=log)
    try:
        time.sleep(warm_s)
        cpus = []
        for _ in range(n):
            try:
                r = subprocess.run(["top", "-l", "2", "-s", "1", "-stats", "pid,cpu,command", "-pid", str(p.pid)], capture_output=True, text=True, timeout=6)
                vals = []
                for line in r.stdout.splitlines():
                    parts = line.split()
                    if len(parts) >= 2 and parts[0] == str(p.pid):
                        try: vals.append(float(parts[1]))
                        except ValueError: pass
                if vals: cpus.append(vals[-1])
            except Exception:
                pass
            time.sleep(0.4)
        meta = {}
        mp = outdir / "meta.json"
        if mp.exists():
            try: meta = json.loads(mp.read_text())
            except Exception: pass
        return {"args": args, "cpu_samples_percent": cpus, "cpu_mean_percent": round(statistics.mean(cpus), 1) if cpus else None,
                "cpu_median_percent": round(statistics.median(cpus), 1) if cpus else None,
                "meta": {k: meta.get(k) for k in ("width", "height", "target_fps", "target_preview_fps", "preview_width", "preview_bytes", "bytes", "fps", "preview_fps")}}
    finally:
        try:
            p.terminate(); p.wait(timeout=3)
        except Exception:
            try: p.kill(); p.wait(timeout=3)
            except Exception: pass
        log.close()
        if p.poll() is None:
            try: os.kill(p.pid, 9)
            except Exception: pass
        if outdir.exists(): shutil.rmtree(outdir, ignore_errors=True)

def main():
    old = sample(OUT, ["--fps", "1", "--preview-fps", "4", "--preview-width", "1024", "--preview-quality", "0.72", "--width", "auto", "--quality", "0.92"])
    new = sample(OUT, ["--fps", "0.5", "--preview-fps", "2", "--preview-width", "800", "--preview-quality", "0.72", "--width", "auto", "--quality", "0.92"])
    out = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "old_default": old, "new_default": new}
    dst = ROOT / "docs/launch/camera_cpu_benchmark.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
