#!/usr/bin/env python3
"""r11 合成卷面素材（自写题目，纯 PIL 确定性绘制；绝不含任何真实学生作业）。

输出到 tools/r11_assets/：
  sheet_multi.png      合成 A4 多题卷面（第 1–8 题，150dpi 1240×1754）
  sheet_q7_crop.png    第 7 题单题紧贴裁图（合成“识别出的题干区域”演示用）
  sheet_q7_thumb.png   第 7 题在图上的框选示意（用于 README 说明裁剪位置）
生成后打印各题 bbox（供 gate/裁剪回归对照）。
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tools" / "r11_assets"
OUT.mkdir(parents=True, exist_ok=True)
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"

W, H = 1240, 1754
MARGIN_X = 92
TOP = 150

QUESTIONS = [
    ("第 1 题", ["已知集合 A = {x | -1 < x < 3}，B = {x | x >= 2}，求 A∪B 与 A∩B。"], 2),
    ("第 2 题", ["函数 f(x) = sqrt(x - 2) 的定义域是 ______。"], 1),
    ("第 3 题", ["计算：log2(8) + log3(9) = ______。"], 1),
    ("第 4 题", ["已知 sin a = 3/5，且 a 在第二象限，求 cos a 与 tan a。"], 2),
    ("第 5 题", ["等差数列 {a_n} 中，首项 a_1 = 2，公差 d = 3，求 a_10 与前 10 项和 S_10。"], 2),
    ("第 6 题", ["若实数 x、y 满足 x + y = 4，求 xy 的最大值，并指出取得最大值时 x、y 的值。"], 2),
    ("第 7 题", ["已知函数 f(x) = x^2 - 2x + 3。",
                "(1) 求 f(x) 的对称轴与顶点坐标；",
                "(2) 求 f(x) 在区间 [0, 3] 上的最大值与最小值。"], 3),
    ("第 8 题", ["在 △ABC 中，a = 3，b = 4，C = 60°，求边 c 及 △ABC 的面积。"], 2),
]


def main() -> int:
    img = Image.new("RGB", (W, H), "#fbfaf6")
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT, 40)
    f_sub = ImageFont.truetype(FONT, 22)
    f_q = ImageFont.truetype(FONT, 30)
    f_txt = ImageFont.truetype(FONT, 26)

    d.text((MARGIN_X, 66), "高一数学 · 课堂练习（合成示例卷）", font=f_title, fill="#1c1c1e")
    d.text((MARGIN_X, 122), "姓名：合成样例　　班级：合成样例　　本卷完全由脚本生成，非真实作业", font=f_sub, fill="#8e8e93")
    d.line([(MARGIN_X, 158), (W - MARGIN_X, 158)], fill="#c7c7cc", width=2)

    y = TOP + 10
    boxes: dict[str, list[int]] = {}
    for idx, (no, lines, n_lines) in enumerate(QUESTIONS, start=1):
        y0 = y
        d.text((MARGIN_X, y), no, font=f_q, fill="#0a3d91")
        y += 44
        for ln in lines:
            d.text((MARGIN_X + 18, y), ln, font=f_txt, fill="#1c1c1e")
            y += 40
        content_end = y - 2
        y += 18
        # 答题空位虚线
        for _ in range(max(1, n_lines - 1)):
            d.line([(MARGIN_X + 18, y), (W - MARGIN_X, y)], fill="#e5e5ea", width=1)
            y += 30
        y += 26
        boxes[f"q{idx}"] = [MARGIN_X - 8, y0 - 10, W - MARGIN_X + 8, content_end + 14]

    img.save(OUT / "sheet_multi.png")
    q7 = boxes["q7"]
    crop = img.crop(tuple(q7))
    crop.save(OUT / "sheet_q7_crop.png")

    # 框选示意（第7题绿框）
    mark = img.copy()
    md = ImageDraw.Draw(mark)
    md.rounded_rectangle(tuple(q7), radius=10, outline="#34c759", width=6)
    mark.save(OUT / "sheet_q7_thumb.png")

    (OUT / "sheet_boxes.json").write_text(json.dumps(boxes, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", OUT / "sheet_multi.png", img.size, "q7 bbox", q7)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())