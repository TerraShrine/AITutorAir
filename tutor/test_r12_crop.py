#!/usr/bin/env python3
"""r11 问题 1 离线自检：右侧题干 ROI 单题裁剪稳定化 + 兜底状态机。

合成 A4 多题卷面（6–8 道，带清晰题号，绝不使用真实学生作业照片），端到端验证：
- 多题卷面只框当前一道题（不把 7–13 题并成一块、不退回整页）；
- 倾斜 / 手指遮挡 / 空白 / 失败重试时的降级链：沿用 last_good，徽标如实标注，不空白、不假报整页；
- 量化：单题裁图成功率、整页误判次数；证据图写入 /tmp/r11_evidence/。

运行：
    QT_QPA_PLATFORM=offscreen .venv/bin/python tutor/test_r11_crop.py
"""
from __future__ import annotations

import base64
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import region_tracker as rt  # noqa: E402

EVID = Path("/tmp/r11_evidence")
EVID.mkdir(parents=True, exist_ok=True)

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


FONT_CANDIDATES = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
]


def _font(size: int):
    p = next((x for x in FONT_CANDIDATES if os.path.exists(x)), None)
    return ImageFont.truetype(p, size) if p else ImageFont.load_default()


def make_page(n: int = 7, seed: int = 0) -> tuple[np.ndarray, list[tuple[int, int]], list[str]]:
    """合成一页 n 道左对齐题目；返回 BGR 图、各题纵向 (y0,y1) 带、题号文本。"""
    rng = np.random.default_rng(seed)
    w, h = 900, 1273
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    f_num = _font(30)
    f_line = _font(26)
    bands: list[tuple[int, int]] = []
    labels: list[str] = []
    top = 50
    gap = 26
    band_h = 148
    for i in range(n):
        qno = 7 + i
        y0 = top + i * (band_h + gap)
        lines = [
            f"{qno}. 已知条件如图，求第 {qno} 题对应的结果与取值范围。",
            f"(1) 写出主要步骤与关键中间量；",
            f"(2) 结合条件讨论特殊情形并给出结论。",
        ]
        labels.append(f"第{qno}题")
        d.text((70, y0), lines[0], fill="black", font=f_num)
        d.text((90, y0 + 44), lines[1], fill="black", font=f_line)
        d.text((90, y0 + 88), lines[2], fill="black", font=f_line)
        bands.append((y0, y0 + band_h))
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    return arr, bands, labels


def _band_of(y0: float, y1: float, bands: list[tuple[int, int]]) -> int:
    cy = (y0 + y1) / 2.0
    for i, (b0, b1) in enumerate(bands):
        if b0 <= cy <= b1:
            return i
    return -1


def main() -> int:
    # ---------- 场景 1：多题卷面干净帧，逐帧跑跟踪器 ----------
    tracker = rt.RegionTracker(ttl_s=30.0)
    page, bands, labels = make_page(7, seed=1)
    h, w = page.shape[:2]

    successes = 0
    whole_page_misjudge = 0
    single_block = 0
    n_frames = 0
    last_ok_crop: bytes | None = None
    last_ok_box = None

    for seed in range(4):
        fr, fb, _ = make_page(7, seed=seed)
        res = tracker.update(fr, focus_qid="")
        n_frames += 1
        reg = res["region"]
        jpeg = res["jpeg"]
        detail = f"status={res['status']} src={res['source']} region={reg}"
        if reg and jpeg:
            x1, y1, x2, y2 = reg
            bw, bh = x2 - x1, y2 - y1
            whole = bw > 0.92 or bh > 0.92
            merged = bh > rt._MAX_BLOCK_H
            if whole:
                whole_page_misjudge += 1
            bi = _band_of(y1 * h, y2 * h, fb)
            if not whole and not merged and bi >= 0:
                single_block += 1
            if not whole and bi >= 0:
                successes += 1
                last_ok_crop = jpeg
                last_ok_box = reg
        print(f"  frame#{seed} {detail}")

    check("多题卷面：每帧都产出非空单题裁图", successes == n_frames,
          f"success={successes}/{n_frames}")
    check("整页误判次数 = 0", whole_page_misjudge == 0, f"misjudge={whole_page_misjudge}")
    check("裁出的块落在单一题目带内（未把多题并成一块）", single_block == n_frames,
          f"single_block={single_block}/{n_frames}")

    # 证据图 1：原始多题卷面 + 选中框
    overlay = page.copy()
    if last_ok_box:
        x1, y1, x2, y2 = last_ok_box
        cv2.rectangle(overlay, (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h)),
                      (0, 128, 0), 4)
    cv2.imwrite(str(EVID / "multi_question_page.png"), overlay)

    # 证据图 2：成功裁出的题块
    if last_ok_crop:
        (EVID / "crop_ok.jpg").write_bytes(last_ok_crop)

    # ---------- 场景 2：倾斜帧 ----------
    tilted = rt.vr.rotate_bound(page, 12.0) if rt.vr else page
    res_t = tracker.update(tilted, focus_qid="")
    check("倾斜帧：不崩溃，仍产出裁图或沿用", res_t["jpeg"] is not None or res_t["source"] == "last_good",
          f"status={res_t['status']} badge={res_t['badge']}")
    # 证据：倾斜原始帧（12° 旋转）；兜底裁图即上一帧有效题块，不另存避免与成功裁图混淆
    cv2.imwrite(str(EVID / "tilted_frame.png"), tilted)

    # ---------- 场景 3：手指遮挡（大块深色遮挡纸面） ----------
    good_before = tracker.last_good
    occl = page.copy()
    cv2.rectangle(occl, (120, 300), (620, 720), (40, 40, 40), -1)
    res_o = tracker.update(occl, focus_qid="")
    check("遮挡帧：状态标注遮挡/降级，不假报完整题块",
          res_o["status"] in ("occluded", "fallback_last"), f"status={res_o['status']} badge={res_o['badge']}")
    check("遮挡帧：沿用最后一帧有效裁图（不空白、不留无图旧状态）",
          res_o["jpeg"] == (good_before or {}).get("jpeg"), f"src={res_o['source']}")
    cv2.imwrite(str(EVID / "occlusion_frame.png"), occl)

    # ---------- 场景 4：空白/全暗帧 ----------
    good_before2 = tracker.last_good
    blank = np.full_like(page, 255)
    res_b = tracker.update(blank, focus_qid="")
    check("空白帧：不产出假题块，沿用 last_good 或占位",
          res_b["status"] in ("blank", "fallback_last"), f"status={res_b['status']}")
    check("空白帧：沿用最后有效裁图", res_b["jpeg"] == (good_before2 or {}).get("jpeg"),
          f"src={res_b['source']}")

    dark = np.full_like(page, 10)
    res_d = tracker.update(dark, focus_qid="")
    check("全暗帧：判空白/降级，不崩", res_d["status"] in ("blank", "fallback_last", "retry"),
          f"status={res_d['status']}")

    # ---------- 场景 5：新帧失败 → 重试/沿用；再恢复 ----------
    tracker2 = rt.RegionTracker(ttl_s=30.0)
    r1 = tracker2.update(page, focus_qid="")
    r2 = tracker2.update(blank, focus_qid="")
    check("首帧成功后失败帧：沿用首帧裁图并标注沿用",
          r2["source"] == "last_good" and r2["jpeg"] == r1["jpeg"],
          f"status={r2['status']} badge={r2['badge']}")
    r3 = tracker2.update(page, focus_qid="")
    check("恢复帧：重新定位成功并刷新 last_good", r3["status"] == "ok", f"status={r3['status']}")

    # ---------- 场景 6：focus 题号变化 → 跟踪器状态记录题号 ----------
    r_focus = tracker.update(page, focus_qid="9")
    check("题号变化：结果携带 focus 题号", r_focus["qid"] == "9", f"qid={r_focus['qid']}")

    # ---------- 汇总量化 ----------
    print("\n=== 量化汇总 ===")
    print(f"单题裁图成功率: {successes}/{n_frames} = {successes / n_frames:.0%}")
    print(f"整页误判次数: {whole_page_misjudge}")
    print(f"证据目录: {EVID}")

    fails = [n for n, ok, _ in results if not ok]
    print("RESULT:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
