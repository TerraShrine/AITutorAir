#!/usr/bin/env python3
"""离线自测：``vision_region`` 方向检测/融合、兜底区域定位、区域裁剪放大。

运行：
    .venv/bin/python tutor/test_vision_region.py

约定（与 ``vision_region.detect_angle`` 一致）：返回值是“还需顺时针旋转多少度
转正”，0/90/180/270。cv2 定义：``ROTATE_90_CLOCKWISE`` 为顺时针 90°。
因此：
- 原图顺时针转 90° 得到的图，需顺时针 270° 回正 -> 检测应返回 270；
- 顺时针转 180° -> 返回 180；
- 顺时针转 270°（=逆时针 90°）-> 返回 90。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tutor"))

import vision_region as vr  # noqa: E402

ASSETS = ROOT / "docs" / "instruction_assets"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def _gray(im: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) if im.ndim == 3 else im


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    ga = _gray(a).astype(float).ravel()
    gb = _gray(b).astype(float).ravel()
    if ga.shape != gb.shape:
        gb = cv2.resize(_gray(b), (a.shape[1], a.shape[0])).astype(float).ravel()
    if ga.std() < 1e-6 or gb.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(ga, gb)[0, 1])


def _load(name: str) -> np.ndarray:
    im = cv2.imread(str(ASSETS / name))
    assert im is not None, f"样例读取失败: {name}"
    return im


def _make_three_question_page() -> tuple[np.ndarray, list[tuple[int, int]]]:
    """合成一页三道左对齐题目，返回图像与各题纵向 (y0, y1) 带。"""
    from PIL import Image, ImageDraw, ImageFont

    w, h = 900, 1200
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    font_candidates = [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
    ]
    font_path = next((p for p in font_candidates if os.path.exists(p)), None)
    font = ImageFont.truetype(font_path, 34) if font_path else ImageFont.load_default()

    blocks = [
        [("12. 已知函数 f(x)=x²−2ax+3（a 为常数）。", 80),
         ("(1) 若 a=1，求 f(x) 在 [0,3] 上的最小值；", 150),
         ("(2) 若 f(x)≥0 恒成立，求 a 的范围。", 220)],
        [("13. 物体匀速直线运动，初速度 v0=5 m/s。", 480),
         ("(1) 求 10 s 内的位移；", 550),
         ("(2) 加速度 0.2 m/s²，求第 5 s 末速度。", 620)],
        [("14. 阅读材料：Shanghai is a modern city.", 880),
         ("(1) 概括材料主要内容；", 950),
         ("(2) 结合实际谈谈看法。", 1020)],
    ]
    bands: list[tuple[int, int]] = []
    for lines in blocks:
        y0 = min(y for _, y in lines) - 12
        y1 = max(y for _, y in lines) + 46
        bands.append((y0, y1))
        for text, y in lines:
            d.text((70, y), text, fill="black", font=font)
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    return arr, bands


def main() -> int:
    # ---------- 1. 原始正向样例：detect_angle 必须为 0 ----------
    sample = _load("question_orientation_sample_20261227.jpg")
    ang0 = vr.detect_angle(sample)
    check("原始样例 detect_angle == 0", ang0 == 0, f"angle={ang0}")

    fixed, fixed_ang = vr.fix_orientation(sample)
    same_shape = fixed.shape == sample.shape
    pixel_diff = float(np.abs(_gray(fixed).astype(float) - _gray(sample).astype(float)).mean())
    check("fix_orientation(0°) 尺度不变、像素近似不变",
          same_shape and pixel_diff < 3.0,
          f"shape={fixed.shape} mean|diff|={pixel_diff:.2f} angle={fixed_ang}")

    # ---------- 2. 90/180/270 旋转样例：应返回回正所需角度 ----------
    expected = {
        "question_rot90.jpg": 270,    # 顺时针 90° -> 需顺时针 270° 回正
        "question_rot180.jpg": 180,
        "question_rot270.jpg": 90,    # 顺时针 270° -> 需顺时针 90° 回正
    }
    for fname, want in expected.items():
        im = _load(fname)
        got = vr.detect_angle(im)
        check(f"{fname} detect_angle == {want}", got == want, f"got={got}")

    # 现场再转一遍，交叉验证旋转定义没有用反
    r90 = cv2.rotate(sample, cv2.ROTATE_90_CLOCKWISE)
    r180 = cv2.rotate(sample, cv2.ROTATE_180)
    r270 = cv2.rotate(sample, cv2.ROTATE_90_COUNTERCLOCKWISE)
    check("现场 顺时针90° -> 270", vr.detect_angle(r90) == 270, f"got={vr.detect_angle(r90)}")
    check("现场 顺时针180° -> 180", vr.detect_angle(r180) == 180, f"got={vr.detect_angle(r180)}")
    check("现场 顺时针270° -> 90", vr.detect_angle(r270) == 90, f"got={vr.detect_angle(r270)}")

    # ---------- 3. fix_orientation 四例全部回正 ----------
    originals = {"0°": sample, "90°": r90, "180°": r180, "270°": r270}
    for label, im in originals.items():
        fixed, ang = vr.fix_orientation(im)
        shape_ok = fixed.shape[:2] == sample.shape[:2]
        corr = _corr(fixed, sample)
        check(f"fix_orientation({label}) 回正", shape_ok and corr > 0.95,
              f"angle={ang} corr={corr:.3f} shape={fixed.shape}")

    # ---------- 3b. 真实实拍样本硬断言（方向已逐张目检标定） ----------
    # 注：real_live_frame 原始像素即为倒置 180°（标题在底部、文字倒置），
    # 需顺时针 180° 回正。
    real_samples = [
        ("real_live_frame_20261227.jpg", 180, "实拍倒置 180° 卷面"),
        ("real_crop_upside_20261227.jpg", 180, "整页倒置 180°"),
        ("real_crop_wrongrot_20261227.jpg", 90, "被误顺时针转 90° 的横躺图"),
        ("real_crop_upside2_20261227.jpg", 180, "整页倒置 180°（手机/笔记本/手写干扰）"),
        ("real_live_frame_upside2_20261227.jpg", 180, "实拍倒置 180° 卷面"),
    ]
    real_fixed: dict[str, np.ndarray] = {}
    for fname, want, desc in real_samples:
        im = _load(fname)
        got = vr.detect_angle(im)
        check(f"[真实] {fname} detect_angle == {want}（{desc}）", got == want, f"got={got}")
        fixed, ang = vr.fix_orientation(im)
        real_fixed[fname] = fixed
        check(f"[真实] {fname} fix_orientation 角度 == {want}", ang == want, f"angle={ang}")
        recheck = vr.detect_angle(fixed)
        check(f"[真实] {fname} 回正后复检 detect_angle == 0", recheck == 0, f"recheck={recheck}")

    # 倒置样本回正后形状不变；横躺样本回正后宽高互换
    up = _load("real_crop_upside_20261227.jpg")
    up_fixed = real_fixed["real_crop_upside_20261227.jpg"]
    check("[真实] 倒置样本回正后形状不变", up_fixed.shape[:2] == up.shape[:2],
          f"orig={up.shape[:2]} fixed={up_fixed.shape[:2]}")
    wr = _load("real_crop_wrongrot_20261227.jpg")
    wr_fixed = real_fixed["real_crop_wrongrot_20261227.jpg"]
    check("[真实] 横躺样本回正后宽高互换",
          wr_fixed.shape[0] == wr.shape[1] and wr_fixed.shape[1] == wr.shape[0],
          f"orig={wr.shape[:2]} fixed={wr_fixed.shape[:2]}")

    # ---------- 3c. detect_angle_info 契约：角度合法 + 置信度区间 ----------
    info = vr.detect_angle_info(sample)
    check("detect_angle_info 返回 angle/confidence/basis/scores",
          set(info) >= {"angle", "confidence", "basis", "scores"},
          f"keys={sorted(info)}")
    check("info.angle ∈ {0,90,180,270}", info["angle"] in (0, 90, 180, 270), f"angle={info['angle']}")
    check("info.confidence ∈ [0,1]", 0.0 <= info["confidence"] <= 1.0, f"conf={info['confidence']}")
    check("info.detect_angle 与 detect_angle 一致",
          info["angle"] == vr.detect_angle(sample))

    # ---------- 3d. fuse_orientation 融合规则 ----------
    # 模型高置信 -> 优先模型
    f1 = vr.fuse_orientation(local_angle=0, local_conf=0.20, model_angle=180, model_conf=0.90)
    check("融合：模型高置信优先模型", f1["angle"] == 180 and f1["source"] == "model",
          f"{f1}")
    # 本地置信更高 -> 采用本地
    f2 = vr.fuse_orientation(local_angle=90, local_conf=0.80, model_angle=0, model_conf=0.30)
    check("融合：本地置信更高采用本地", f2["angle"] == 90 and f2["source"] == "local",
          f"{f2}")
    # 模型角度非法 -> 忽略模型，采用本地
    f3 = vr.fuse_orientation(local_angle=180, local_conf=0.5, model_angle=45, model_conf=0.9)
    check("融合：模型非法角度回退本地", f3["angle"] == 180 and f3["model_angle"] is None,
          f"{f3}")
    # 模型缺省 -> 本地
    f4 = vr.fuse_orientation(local_angle=270, local_conf=0.6)
    check("融合：无模型方向采用本地", f4["angle"] == 270 and f4["source"] == "local",
          f"{f4}")

    # ---------- 4. 合成一页三道题：auto_region 命中其中一题（非正方形） ----------
    page, bands = _make_three_question_page()
    region = vr.auto_region(page)
    check("auto_region 合成三题页 返回 bbox", region is not None)
    if region is not None:
        x1, y1, x2, y2 = region
        rw, rh = x2 - x1, y2 - y1
        ph, pw = page.shape[:2]
        cy = (y1 + y2) / 2 * ph
        in_one = any(y0 <= cy <= y1 for y0, y1 in bands)
        check("区域宽高明显小于整页（≤0.85）", rw <= 0.85 and rh <= 0.85,
              f"w={rw:.3f} h={rh:.3f}")
        check("区域中心落在某一题文本块内", in_one, f"cy={cy:.0f} bands={bands}")
        check("区域只覆盖单题（未跨题）", rh <= 0.40, f"h={rh:.3f}")
        aspect = rw / rh
        check("兜底题块不是近 1:1 正方形", not (0.85 <= aspect <= 1.18),
              f"aspect={aspect:.2f}")

    # ---------- 4b. image5 验收样例：竖躺题块转正为横向、非正方形 ----------
    strip_name = "question_strip_image5_20261227.jpg"
    strip_path = ASSETS / strip_name
    if strip_path.exists():
        strip = _load(strip_name)
        strip_info = vr.detect_angle_info(strip)
        check("[image5] 竖躺题块 detect_angle == 90", strip_info["angle"] == 90,
              f"got={strip_info['angle']}")
        strip_fixed, strip_ang = vr.fix_orientation(strip)
        sh, sw = strip_fixed.shape[:2]
        # 转正后应为横向文字行（行骨架清晰度 > 0）；窄高裁列只影响宽高比，不影响阅读方向。
        fixed_g = vr._to_gray(strip_fixed)
        fixed_bw = vr._text_mask(vr._paper_roi(fixed_g))
        horiz = vr._line_direction_score(fixed_bw) > 0
        check("[image5] 转正后文字行为横向（正向阅读）", horiz,
              f"fixed={strip_fixed.shape[:2]} angle={strip_ang} line={horiz}")
        strip_recheck = vr.detect_angle(strip_fixed)
        check("[image5] 转正后复检 == 0", strip_recheck == 0, f"recheck={strip_recheck}")
        strip_region = vr.auto_region(strip_fixed)
        if strip_region is not None:
            sx1, sy1, sx2, sy2 = strip_region
            s_aspect = (sx2 - sx1) / max(1e-6, (sy2 - sy1))
            check("[image5] 兜底题块非正方形", not (0.85 <= s_aspect <= 1.18),
                  f"aspect={s_aspect:.2f}")
    else:
        check("[image5] 派生素材存在", False, f"缺少 {strip_name}")

    # ---------- 4c. 近正方形/整页/过小块应被拒绝 ----------
    square_page = np.full((600, 600), 255, dtype=np.uint8)
    cv2.rectangle(square_page, (150, 150), (450, 450), 0, -1)
    sq_region = vr.auto_region(square_page)
    check("近 1:1 正方形块 auto_region 返回 None", sq_region is None, f"region={sq_region}")

    # ---------- 5. 空白/全黑帧：方向 0、区域 None ----------
    white = np.full((300, 400), 255, dtype=np.uint8)
    black = np.zeros((300, 400), dtype=np.uint8)
    check("空白白纸 detect_angle == 0", vr.detect_angle(white) == 0)
    check("全黑帧 detect_angle == 0", vr.detect_angle(black) == 0)
    check("空白白纸 auto_region is None", vr.auto_region(white) is None)
    check("全黑帧 auto_region is None", vr.auto_region(black) is None)

    # ---------- 6. crop_and_zoom：可解码 JPEG、过小区域拒绝 ----------
    if region is not None:
        buf = vr.crop_and_zoom(sample, region)
        check("crop_and_zoom 返回可解码 JPEG", buf is not None and len(buf) > 0)
        if buf is not None:
            arr = cv2.imdecode(np.frombuffer(buf, dtype=np.uint8), cv2.IMREAD_COLOR)
            check("裁剪图宽度放大到 ≥560", arr is not None and arr.shape[1] >= 560,
                  f"decoded={None if arr is None else arr.shape}")
    tiny = vr.crop_and_zoom(sample, (0.0, 0.0, 0.001, 0.001))
    check("过小区域 crop_and_zoom 返回 None", tiny is None)
    check("region=None 时 crop_and_zoom 返回 None",
          vr.crop_and_zoom(sample, None) is None)

    # ---------- 7. 真实摄像头/截图软校验（不硬断言角度） ----------
    cam = Path(os.path.expanduser("~/Library/Application Support/SkydiveTutor/camera/latest.jpg"))
    if cam.exists():
        cam_im = cv2.imread(str(cam))
        if cam_im is not None:
            soft = vr.detect_angle(cam_im)
            print(f"INFO  真实摄像头 latest.jpg detect_angle={soft}（空白/杂帧不参与断言）")
    shot = ASSETS / "image4.png"
    if shot.exists():
        shot_im = cv2.imread(str(shot))
        if shot_im is not None:
            photo = shot_im[40:200, 45:345]  # 内嵌桌面纸面照片
            soft = vr.detect_angle(photo)
            print(f"INFO  截图内嵌纸面照片 detect_angle={soft}（倾斜/手写，仅做不崩溃校验）")

    # ---------- 汇总 ----------
    failed = [n for n, ok, _ in results if not ok]
    print("-" * 60)
    if failed:
        print(f"RESULT: FAIL  失败 {len(failed)} 项: {failed}")
        return 1
    print(f"RESULT: PASS  共 {len(results)} 项全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
