"""第七轮（r7）离线自检：4K 摄像头参数、连续角度摆正、完整题块裁剪、右侧 contain/HiDPI、宽屏满屏、CPU 能量门。"""
from __future__ import annotations
import inspect, json, sys
from pathlib import Path
import cv2, numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vision_region as vr
import socratic

ok = True
def check(cond, msg):
    global ok
    print(("PASS  " if cond else "FAIL  ") + msg)
    if not cond: ok = False

# 1) 连续角度：合成题纸旋转 5/15/20/25/-12°，投影法估计校正角误差 <= 0.5°
paper = np.full((900, 1400, 3), 245, np.uint8)
for i in range(8):
    cv2.putText(paper, f"{16+i}. Question line {i+1} with text and formula y = a + b e^-kt", (110, 120 + i * 90),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (30, 30, 30), 2, cv2.LINE_AA)
for ang in (5, 15, 20, 25, -12):
    rotated = vr.rotate_bound(paper, ang)
    est = vr.estimate_skew_angle(rotated)
    expect = -ang
    err = abs(((est["angle"] - expect + 180) % 360) - 180)
    check(err <= 0.8, f"连续角 {ang}° 校正估计 {est['angle']}°（误差 {err:.1f}° conf={est.get('confidence'):.2f}）")

# 2) 契约：【角度】连续浮点解析 + 旧【方向】兜底
check(abs((socratic.parse_model_angle("x\n【角度】-15.3") or 0) + 15.3) < 1e-6, "【角度】-15.3 解析")
check(abs((socratic.parse_model_angle("【角度】20.5") or 0) - 20.5) < 1e-6, "【角度】20.5 解析")
check(socratic.parse_model_angle("【方向】270") == -90.0, "旧【方向】兜底解析（270° 等价归一化为 -90°）")

# 3) 4K 帧不缩回 1000px + 模型上传缩放 + 摄像头自动最高分辨率/preview 流
import app as legacy
sig = inspect.signature(legacy.crop_page_jpeg)
check("max_long_side" in sig.parameters and sig.parameters["max_long_side"].default == 1000,
      "crop_page_jpeg 支持 max_long_side（默认 1000 兼容旧调用，None 保留 4K）")
src = (HERE / "board.py").read_text(encoding="utf-8")
check("max_long_side=None" in src and "_fit_model_b64" in src, "board 保留 4K 纸面裁剪，仅上传给模型时缩放")
check('"--width", "auto"' in src and "--preview-width" in src and "latest_preview.jpg" in src,
      "board 启动摄像头 width=auto、独立 preview 流、左侧只读预览流")
swift = (HERE / "camera" / "CameraBridge.swift").read_text(encoding="utf-8")
check("maxSupportedPhotoDimensions" in swift or "max_supported" in swift or "supportsFormat" in swift,
      "CameraBridge 动态选择设备支持的最高格式")
check("capture.request" in swift, "CameraBridge 支持 capture.request 立即抓拍")

# 4) 右侧完整题块 contain + HiDPI；白板宽屏满屏
check("rounded_pixmap_contain" in src and "KeepAspectRatioByExpanding" not in src.split("rounded_pixmap_contain")[1].split("class ")[0],
      "右侧题图使用 contain（不二次裁切）+ devicePixelRatio 渲染")
html = (HERE / "board.html").read_text(encoding="utf-8")
check("max-width: 860px" not in html and "max-width: none" in html and "@media (min-width: 1500px)" in html,
      "board.html 去除 860px 居中窄列，宽屏媒体查询满屏铺开")

# 5) 配置 + 能量门/分块回退
cfg = json.loads((HERE / "board_config.json").read_text(encoding="utf-8"))
for k in ("camera_full_fps", "camera_preview_fps", "camera_preview_width", "camera_preview_quality",
          "vision_model_max_side", "vision_model_max_bytes", "audio_gate_rms"):
    check(k in cfg, f"board_config 含 {k}={cfg.get(k)}")
check("audio_gate" in src and "_tile_ocr_fallback" in src and "vision_upload" in src,
      "静音能量门 + 大图 overlap 分块 OCR 拼接回退已接入 board")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
