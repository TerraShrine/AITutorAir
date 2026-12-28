#!/usr/bin/env python3
"""r11 对外展示截图（真实打包 App 窗口截图 + 真实 StageFlow 组件 2× 大图；合成题/合成会话，无真实作业）。

产出（docs/screenshots/）：
  aitutorair_r11_classroom_teach_ask.png   1000×900 整窗：课堂 教→问 + AI 同学小π + 互动组件 + 完整状态机(命中预思考)
  aitutorair_r11_classroom_grade_quiz.png  1000×900 整窗：当场批改（批改/错因/下一步）+ quiz_card 点错后红绿对照
  aitutorair_r11_standby_silent.png        1000×900 整窗：静默陪教 standby + 静默上行 60 s
  aitutorair_r11_stateflow_big.png         真实 StageFlow 组件 2× 大图（568×632）：10 节点/15 边/ms 余辉
  aitutorair_r11_stateflow_rail.png        从上图整窗截出的中缝状态机小图（282×316 原始像素）
并写出同名 .dump.json（供 tools/r11_ui_gate.py --scan 做几何+像素门禁）。

运行：.venv/bin/python tools/make_r11_screens.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

ROOT = Path(__file__).resolve().parents[1]
APP_LAUNCHER = ROOT / "tutor" / "build" / "AITutorAir.app" / "Contents" / "MacOS" / "launcher"
SCENES = ROOT / "tools" / "r11_scenes"
SS = ROOT / "docs" / "screenshots"
SS.mkdir(parents=True, exist_ok=True)
TMP = Path("/tmp/r11_shots")
TMP.mkdir(parents=True, exist_ok=True)

SHOTS = [
    ("classroom", "1000x1068", "aitutorair_r11_classroom_teach_ask"),
    ("grade", "1000x1068", "aitutorair_r11_classroom_grade_quiz"),
    ("standby", "1000x1068", "aitutorair_r11_standby_silent"),
]


def shoot(scene: str, size: str, out_stem: str) -> None:
    dump = TMP / f"{scene}_{size}.json"
    env = dict(os.environ)
    env.update({"QT_QPA_PLATFORM": "offscreen", "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu",
                "AI_FUZHU_NO_ENGINE": "1", "AI_FUZHU_WIN_SIZE": size,
                "AI_FUZHU_GUI_DEMO_JSON": str(SCENES / f"{scene}.json"),
                "AI_FUZHU_GUI_DUMP": str(dump), "AI_FUZHU_SMOKE_MS": "8000", "AI_FUZHU_GATE_QUIT": "1", "AI_FUZHU_NO_PREVIEW_CACHE": "1"})
    cmd = [str(APP_LAUNCHER)] if APP_LAUNCHER.is_file() else [sys.executable, str(ROOT / "tutor" / "board.py")]
    with open(TMP / f"{scene}_{size}.log", "w", encoding="utf-8") as lf:
        subprocess.run(cmd, env=env, stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, timeout=75)
    png = dump.with_suffix(".png")
    if not png.is_file():
        raise SystemExit(f"截图失败：{scene} {size} 未产出 {png}")
    dst = SS / f"{out_stem}.png"
    shutil.copyfile(png, dst)
    d = json.loads(dump.read_text(encoding="utf-8"))
    d["scene"] = scene
    d["shot"] = dst.name
    (SS / f"{out_stem}.png.dump.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", dst.name, dst.stat().st_size, flush=True)


def render_big_flow() -> None:
    sys.path.insert(0, str(ROOT / "tutor"))
    from PySide6.QtCore import Qt, QPoint
    from PySide6.QtGui import QPixmap, QPainter, QColor, QImage
    from PySide6.QtWidgets import QApplication
    import ui_stageflow as u

    app = QApplication.instance() or QApplication([])
    flow = u.StageFlow(stats_path=None)
    flow.setStyleSheet("background:transparent;")
    flow.resize(u.StageFlow.CARD_W, u.StageFlow.CARD_H)
    flow.reduced_motion = True
    flow.set_node("solving", "命中预思考 · 上传模型解读")
    flow.silent_enabled = True
    flow.silent_status = "done"
    flow.silent_interval_s = 60
    flow.sub = {"prethink_hit": True, "prethink_count": 3, "silent": "静默上行 60s"}
    now = flow._now()
    for k, ms in {"e1_standby_listening": 420, "e2_listening_recognizing": 310, "e3_recognizing_solving": 180,
                  "e4_solving_board": 210, "e8_bg_watch_prethink": 95, "e9_prethink_solving": 240}.items():
        flow._stats[k] = u._EdgeStat()
        flow._stats[k].add(now - 30.0, ms)
    # 2× 大图（HiDPI 放大，矢量图标仍锐利）
    scale = 2
    W, H = u.StageFlow.CARD_W * scale, u.StageFlow.CARD_H * scale
    img = QImage(W, H, QImage.Format_ARGB32)
    img.setDevicePixelRatio(scale)
    img.fill(QColor("#ffffff"))
    flow.render(img, QPoint(0, 0))
    out = SS / "aitutorair_r11_stateflow_big.png"
    img.save(str(out))
    print("saved", out.name, out.stat().st_size, flush=True)


def crop_rail_flow() -> None:
    from PIL import Image
    src = SS / "aitutorair_r11_classroom_teach_ask.png"
    d = json.loads((SS / "aitutorair_r11_classroom_teach_ask.png.dump.json").read_text(encoding="utf-8"))
    r = ((d.get("gate") or {}).get("rects") or {}).get("stage_flow")
    if not r:
        print("skip crop: no stage_flow rect")
        return
    im = Image.open(src)
    x, y, w, h = r
    im.crop((x, y, x + w, y + h)).save(SS / "aitutorair_r11_stateflow_rail.png")
    print("saved aitutorair_r11_stateflow_rail.png", (w, h), flush=True)


def main() -> int:
    for scene, size, stem in SHOTS:
        shoot(scene, size, stem)
    render_big_flow()
    crop_rail_flow()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())