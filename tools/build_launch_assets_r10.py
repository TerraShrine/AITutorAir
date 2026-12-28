#!/usr/bin/env python3
"""r10 对外展示素材生成器（Pillow + OpenCV 确定性绘制，不用任何生成式图像模型）。

输入全部是仓库内真实离线截图（r9 / r10）与自写合成作业纸，无学生信息：
  docs/screenshots/aitutorair_r9_widget_unit_circle_20261228.png
  docs/screenshots/aitutorair_r9_widget_projectile_20261228.png
  docs/screenshots/aitutorair_r9_widget_titration_curve_20261228.png
  docs/screenshots/aitutorair_r10_teach_ask_peer_20261228.png
  docs/screenshots/aitutorair_r10_grade_spot_20261228.png
  docs/screenshots/aitutorair_r10_quiz_card_before_20261228.png
  docs/screenshots/aitutorair_r10_quiz_card_marked_20261228.png

输出（刷新旧 r7/r8 版展示素材）：
  docs/launch/social_preview_1280x640.png
  docs/launch/social_cards/card_wide_1600x900.png
  docs/launch/social_cards/card_square_1080.png
  docs/launch/social_cards/card_vertical_1242x1660_zh.png
  docs/launch/demo_aitutorair_r10.gif
  docs/launch/demo_aitutorair_r10.mp4
  docs/launch/evidence/launch_assets_r10_build.json

运行：.venv/bin/python tools/build_launch_assets_r10.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_launch_assets as base  # noqa: E402

ROOT = base.ROOT
OUT = base.OUT
SS = base.SS
BRAND = base.BRAND
font = base.font
vertical_gradient = base.vertical_gradient
rounded_paste = base.rounded_paste
pill = base.pill
fit = base.fit

GREEN = (110, 231, 183)
LAV = (196, 181, 253)
SKY = (96, 165, 250)
TXT = (226, 232, 240)
MUT = (148, 163, 184)


def need_zh(s: str) -> bool:
    return ("→" in s) or ("【" in s) or any("\u4e00" <= ch <= "\u9fff" for ch in s)


def fnt(size: int, bold: bool = False, text: str = ""):
    """Helvetica for pure Latin; Hiragino when the string carries CJK or arrows (→)."""
    return font(size, bold, zh=need_zh(text))


def crop(im: Image.Image, box) -> Image.Image:
    return im.crop(box)


def icon_card(size: int) -> Image.Image:
    icon = Image.open(BRAND / "aitutorair_icon_512.png").convert("RGBA")
    ic = icon.resize((size, size), Image.LANCZOS)
    card = Image.new("RGB", (size, size), (255, 255, 255))
    card.paste(ic, (0, 0), ic)
    return card


def slide10(title: str, subtitle: str, image: Image.Image | None, step: str, accent=(124, 58, 237)):
    W, H = 1280, 720
    img = vertical_gradient(W, H, (8, 11, 24), (30, 18, 64)).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=accent + (255,))
    d.text((64, 622 if image is None else 46), step, font=fnt(24, True, step), fill=LAV + (255,))
    d.text((64, 86), title, font=fnt(44, True, title), fill=(255, 255, 255, 255))
    d.text((64, 150), subtitle, font=fnt(24, False, subtitle), fill=(203, 213, 225, 255))
    if image is not None:
        rounded_paste(img, image, (64, 210, W - 64, H - 64), radius=20, shadow=True)
    return img.convert("RGB")


# ---------------------------------------------------------------------------
# Compact dual-line state-flow diagram (drawn deterministically; same node set
# as tutor/ui_stageflow.py — 6 foreground + 2 background + 2 global nodes)
# ---------------------------------------------------------------------------
def draw_stateflow(w: int = 520, h: int = 600) -> Image.Image:
    img = Image.new("RGB", (w, h), (247, 249, 252))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=(247, 249, 252), outline=(228, 232, 239), width=2)
    d.text((22, 14), "Dual-line state flow · 10 nodes", font=fnt(19, True), fill=(40, 46, 58))
    h1, h2 = "前台线 · foreground", "后台线 · background"
    d.text((22, 42), h1, font=fnt(15, True, h1), fill=(110, 116, 128))
    d.text((w - 22, 42), h2, font=fnt(15, True, h2), fill=(110, 116, 128), anchor="ra")

    front = [
        ("待命", "standby", "会话内等待提问"),
        ("收音", "listening", "唤醒后等待"),
        ("转写", "recognising", "final ASR"),
        ("解答", "solving", "命中预思考 · 核对"),
        ("白板", "whiteboard", "已渲染"),
        ("完成", "done", "回到待命"),
    ]
    edges = ["上次 400 ms", "上次 300 ms", "上次 800 ms", "上次 1.1 s", "上次 400 ms"]
    fx = 64
    top, row = 96, 74
    ys = [top + row * i for i in range(6)]
    for i in range(5):
        d.line([(fx, ys[i] + 18), (fx, ys[i + 1] - 18)], fill=(159, 195, 236), width=3)
    for i, ms in enumerate(edges):
        yy = (ys[i] + ys[i + 1]) // 2
        d.rounded_rectangle([fx + 12, yy - 11, fx + 104, yy + 11], radius=8, fill=(236, 244, 253), outline=(196, 217, 240))
        d.text((fx + 58, yy), ms, font=fnt(13, True, ms), fill=(0, 105, 200), anchor="mm")
    for i, (cn, en, sub) in enumerate(front):
        cur = (i == 3)
        fill = (0, 113, 227) if cur else (255, 255, 255)
        outline = (0, 96, 199) if cur else (207, 213, 222)
        d.ellipse([fx - 18, ys[i] - 18, fx + 18, ys[i] + 18], fill=fill, outline=outline, width=2)
        d.ellipse([fx - 6, ys[i] - 6, fx + 6, ys[i] + 6], fill=(255, 255, 255) if cur else (200, 207, 216))
        d.text((fx + 28, ys[i] - 10), cn, font=fnt(19, True, cn), fill=(7, 87, 194) if cur else (60, 66, 78))
        d.text((fx + 28 + (58 if len(cn) == 2 else 62), ys[i] - 8), en, font=fnt(13), fill=(120, 126, 138))
        d.text((fx + 28, ys[i] + 12), sub, font=fnt(12, True, sub), fill=(150, 156, 168))

    # background line (right column, labels to the left)
    bx = w - 44
    bys = [top, top + row]
    d.line([(bx, bys[0] + 18), (bx, bys[1] - 18)], fill=(159, 195, 236), width=3)
    d.rounded_rectangle([bx - 122, (bys[0] + bys[1]) // 2 - 11, bx - 30, (bys[0] + bys[1]) // 2 + 11], radius=8,
                        fill=(236, 244, 253), outline=(196, 217, 240))
    d.text((bx - 76, (bys[0] + bys[1]) // 2), "上次 400 ms", font=fnt(13, True, "上次 400 ms"), fill=(0, 105, 200), anchor="mm")
    back = [("静默准备", "watching", False), ("已备思路", "idea prepared", True)]
    for i, (cn, en, cur) in enumerate(back):
        fill = (0, 113, 227) if cur else (236, 250, 247)
        outline = (0, 96, 199) if cur else (159, 216, 209)
        d.ellipse([bx - 18, bys[i] - 18, bx + 18, bys[i] + 18], fill=fill, outline=outline, width=2)
        d.ellipse([bx - 6, bys[i] - 6, bx + 6, bys[i] + 6], fill=(255, 255, 255) if cur else (200, 224, 220))
        d.text((bx - 28, bys[i] - 10), cn, font=fnt(19, True, cn), fill=(7, 87, 194) if cur else (10, 106, 96), anchor="ra")
        d.text((bx - 28, bys[i] + 12), en, font=fnt(12), fill=(120, 126, 138), anchor="ra")

    # cross links: standby <-> watching ; idea prepared -> solving
    d.line([(fx + 18, ys[0] - 26), (bx - 18, bys[0] - 26)], fill=(190, 198, 212), width=2)
    d.line([(bx - 18, bys[1] + 26), (fx + 18, ys[3] + 26)], fill=(159, 195, 236), width=2)
    yy = (bys[1] + 26 + ys[3] + 26) // 2
    d.rounded_rectangle([(fx + bx) // 2 - 70, yy - 11, (fx + bx) // 2 + 70, yy + 11], radius=8, fill=(236, 244, 253), outline=(196, 217, 240))
    d.text(((fx + bx) // 2, yy), "命中预思考", font=fnt(13, True, "命中预思考"), fill=(0, 105, 200), anchor="mm")

    # global nodes
    gy = h - 96
    for cx, cn, en, col in [(w * 0.36, "暂停", "paused", (110, 116, 128)), (w * 0.66, "错误", "error", (255, 59, 48))]:
        d.ellipse([cx - 18, gy - 18, cx + 18, gy + 18], fill=(236, 239, 243) if col == (110, 116, 128) else (255, 59, 48), outline=col, width=2)
        d.text((cx, gy + 32), f"{cn} {en}", font=fnt(14, True, cn), fill=col, anchor="mm")
    d.text((22, h - 22), "节点与 10 个矢量图标见 tutor/ui_stageflow.py · 边耗时为示意读数（合成时间戳）", font=fnt(12, True, "节点"), fill=(150, 156, 168))
    return img


# ---------------------------------------------------------------------------
# Social preview 1280x640
# ---------------------------------------------------------------------------
def make_social_preview():
    W, H = 1280, 640
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(520, 16), (420, 14), (310, 12)]:
        d.ellipse([60 - r, 320 - r, 60 + r, 320 + r], outline=(147, 197, 253, a), width=2)
    for i in range(30):
        ang = i * math.pi / 15
        d.ellipse([60 + 470 * math.cos(ang) - 2, 320 + 470 * math.sin(ang) - 2,
                   60 + 470 * math.cos(ang) + 2, 320 + 470 * math.sin(ang) + 2], fill=(196, 181, 253, 55))
    rounded_paste(img, icon_card(320), (58, 150, 378, 470), radius=64, shadow=True)
    x = 432
    d.text((x, 56), "AITutorAir", font=fnt(88, True), fill=(255, 255, 255, 255))
    d.text((x + 4, 156), "ATA  ·  AI 巡光伴学  ·  v0.1.0-r10", font=fnt(29, True, "巡光"), fill=LAV + (255,))
    d.text((x, 212), "An always-on, local-first AI companion tutor", font=fnt(33, True), fill=(255, 255, 255, 255))
    d.text((x, 258), "Classroom loop · on-the-spot grading · learner memory", font=fnt(24), fill=(203, 213, 225, 255))
    d.text((x, 290), "33 offline widgets · 4K deskew · Socratic whiteboard · BYOK", font=fnt(24), fill=(203, 213, 225, 255))
    pill(d, (x, 340), "Local first response  < 500 ms", (6, 40, 26), GREEN, font(23, True))
    d.text((x, 404), "324.9 ms median · 60 ms energy gate · 4K prefetch · status", font=fnt(20), fill=(167, 243, 208, 255))
    d.text((x, 432), "Cloud model first token is additional (2.5–6.4 s observed)", font=fnt(19), fill=(203, 213, 225, 255))
    line = "Teach → ask → practise → grade · AI classmate · L1/L2/L3 memory"
    d.text((x, 510), line, font=fnt(22, True, line), fill=LAV + (255,))
    d.text((x, 556), "Open source · Apache-2.0 · github.com/TerraShrine/AITutorAir", font=fnt(22, True), fill=TXT + (255,))
    d.text((x, 590), "Founded at Fudan Affiliated High School, Shanghai", font=fnt(19), fill=MUT + (255,))
    out = OUT / "social_preview_1280x640.png"
    img.convert("RGB").save(out, optimize=True)
    return out, (W, H)


# ---------------------------------------------------------------------------
# Social cards
# ---------------------------------------------------------------------------
def make_social_cards():
    cards_dir = OUT / "social_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    grade = crop(Image.open(SS / "aitutorair_r10_grade_spot_20261228.png").convert("RGB"), (0, 0, 1280, 400))
    quiz = crop(Image.open(SS / "aitutorair_r10_quiz_card_marked_20261228.png").convert("RGB"), (0, 0, 1280, 590))
    out = []

    # Wide 1600x900
    W, H = 1600, 900
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(640, 16), (520, 14), (400, 12)]:
        d.ellipse([20 - r, 170 - r, 20 + r, 170 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(170), (64, 54, 234, 224), radius=40, shadow=True)
    d.text((268, 60), "AITutorAir", font=fnt(90, True), fill=(255, 255, 255, 255))
    t = "AI 巡光伴学 · always-on, local-first AI tutor · v0.1.0-r10"
    d.text((272, 164), t, font=fnt(29, True, t), fill=LAV + (255,))
    rounded_paste(img, grade, (64, 268, 980, 700), radius=22, shadow=True)
    rounded_paste(img, quiz, (64, 716, 980, 836), radius=18, shadow=True)
    d.rounded_rectangle([1010, 276, 1536, 830], radius=28, fill=(15, 23, 42, 225), outline=(71, 85, 105, 200), width=2)
    d.text((1040, 300), "324.9 ms", font=fnt(66, True), fill=GREEN + (255,))
    d.text((1040, 384), "local first response (median)", font=fnt(24, True), fill=(255, 255, 255, 255))
    d.line([(1040, 428), (1500, 428)], fill=(51, 65, 85), width=2)
    for i, line in enumerate([
        "Classroom loop: 教 → 问 → 练 → 批",
        "On-the-spot grading + error cause",
        "AI classmate · quiz_card (33 widgets)",
        "Learner memory L1/L2/L3 + spaced review",
        "4K deskew · hotkey · early-stop ASR",
        "Lighter upload: bytes −48 %, tokens −36 %",
    ]):
        d.text((1040, 448 + i * 50), "· " + line, font=fnt(21, False, line), fill=(203, 213, 225, 255))
    d.text((64, 858), "github.com/TerraShrine/AITutorAir · Apache-2.0", font=fnt(25, True), fill=TXT + (255,))
    d.text((1536, 860), "Founded at Fudan Affiliated High School, Shanghai", font=fnt(21), fill=MUT + (255,), anchor="ra")
    p = cards_dir / "card_wide_1600x900.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Square 1080x1080
    W, H = 1080, 1080
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(470, 16), (360, 14)]:
        d.ellipse([900 - r, 180 - r, 900 + r, 180 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(124), (62, 50, 186, 174), radius=30, shadow=True)
    d.text((210, 46), "AITutorAir", font=fnt(74, True), fill=(255, 255, 255, 255))
    t = "AI 巡光伴学 · always-on AI tutor · v0.1.0-r10"
    d.text((214, 126), t, font=fnt(25, True, t), fill=LAV + (255,))
    rounded_paste(img, grade, (62, 196, 1018, 494), radius=20, shadow=True)
    rounded_paste(img, quiz, (62, 516, 1018, 750), radius=20, shadow=True)
    d.text((64, 770), "324.9 ms", font=fnt(74, True), fill=GREEN + (255,))
    d.text((66, 856), "local first response (median, < 500 ms)", font=fnt(25, True), fill=(255, 255, 255, 255))
    t2 = "Classroom loop · on-the-spot grading · quiz_card · learner memory · 33 widgets"
    d.text((66, 892), t2, font=fnt(21, False, t2), fill=(203, 213, 225, 255))
    d.text((66, 936), "Cloud first token is additional. Open source · Apache-2.0", font=fnt(21), fill=MUT + (255,))
    d.text((64, 1000), "github.com/TerraShrine/AITutorAir", font=fnt(25, True), fill=LAV + (255,))
    p = cards_dir / "card_square_1080.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Vertical 1242x1660 zh
    W, H = 1242, 1660
    img = vertical_gradient(W, H, (8, 11, 24), (58, 24, 110)).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(500, 16), (380, 14)]:
        d.ellipse([1040 - r, 210 - r, 1040 + r, 210 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(150), (70, 56, 220, 206), radius=38, shadow=True)
    d.text((246, 62), "AITutorAir", font=fnt(72, True), fill=(255, 255, 255, 255))
    t = "AI 巡光伴学 · v0.1.0-r10"
    d.text((250, 150), t, font=fnt(38, True, t), fill=LAV + (255,))
    t = "教 → 问 → 练 → 批"
    d.text((70, 246), t, font=fnt(74, True, t), fill=(255, 255, 255, 255))
    t = "当场批改，给错因，不塞答案"
    d.text((70, 344), t, font=fnt(56, True, t), fill=GREEN + (255,))
    rounded_paste(img, grade, (70, 446, 1172, 742), radius=24, shadow=True)
    rounded_paste(img, quiz, (70, 766, 1172, 1174), radius=24, shadow=True)
    d.rounded_rectangle([70, 1206, 1172, 1474], radius=30, fill=(15, 23, 42, 230), outline=(71, 85, 105, 210), width=2)
    d.text((106, 1226), "324.9 ms", font=fnt(72, True), fill=GREEN + (255,))
    t = "本地首响中位（< 500 ms）· 云端回答另计"
    d.text((108, 1316), t, font=fnt(27, True, t), fill=(255, 255, 255, 255))
    for i, line in enumerate([
        "课堂环路：教 → 问 → 练 → 批；AI 同学一句；学习者记忆本地三层",
        "33 种离线互动组件 · 4K 任意角度摆正 · 热键 / 早停 ASR",
    ]):
        d.text((108, 1372 + i * 44), "· " + line, font=fnt(25, False, line), fill=(203, 213, 225, 255))
    t = "开源免费 · Apache-2.0 · 自备模型密钥 · github.com/TerraShrine/AITutorAir"
    d.text((70, 1512), t, font=fnt(27, True, t), fill=(255, 255, 255, 255))
    t = "由上海复旦大学附属中学（复旦附中）一位热爱数学的学生发起"
    d.text((70, 1574), t, font=fnt(25, False, t), fill=MUT + (255,))
    p = cards_dir / "card_vertical_1242x1660_zh.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))
    return out


# ---------------------------------------------------------------------------
# Demo GIF / MP4
# ---------------------------------------------------------------------------
def make_demo():
    W, H = 1280, 720
    teach = crop(Image.open(SS / "aitutorair_r10_teach_ask_peer_20261228.png").convert("RGB"), (0, 0, 1280, 580))
    grade = crop(Image.open(SS / "aitutorair_r10_grade_spot_20261228.png").convert("RGB"), (0, 0, 1280, 420))
    quiz_before = crop(Image.open(SS / "aitutorair_r10_quiz_card_before_20261228.png").convert("RGB"), (0, 0, 1280, 600))
    quiz_marked = crop(Image.open(SS / "aitutorair_r10_quiz_card_marked_20261228.png").convert("RGB"), (0, 0, 1280, 600))
    w_unit = crop(Image.open(SS / "aitutorair_r9_widget_unit_circle_20261228.png").convert("RGB"), (0, 0, 1280, 620))
    w_proj = crop(Image.open(SS / "aitutorair_r9_widget_projectile_20261228.png").convert("RGB"), (0, 0, 1280, 620))
    w_titr = crop(Image.open(SS / "aitutorair_r9_widget_titration_curve_20261228.png").convert("RGB"), (0, 0, 1280, 620))

    slides: list[tuple[Image.Image, float]] = []

    def T(d, xy, s, size, bold=False, fill=(255, 255, 255, 255), anchor=None):
        d.text(xy, s, font=fnt(size, bold, s), fill=fill, anchor=anchor)

    # 1 · title
    s = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGBA")
    for cx, cy, rr, col in [(210, 170, 160, (124, 58, 237, 70)), (1080, 520, 220, (14, 165, 233, 50))]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(30))
        s = Image.alpha_composite(s, layer)
    d = ImageDraw.Draw(s, "RGBA")
    ic = icon_card(220)
    s.paste(ic, (W // 2 - 110, 42))
    T(d, (W // 2, 316), "AITutorAir", 78, True, anchor="mm")
    T(d, (W // 2, 382), "AI 巡光伴学 · always-on, local-first AI companion tutor · v0.1.0-r10", 27, False, LAV + (255,), "mm")
    T(d, (W // 2, 438), "Classroom loop:  teach → ask → practise → grade", 34, True, GREEN + (255,), "mm")
    T(d, (W // 2, 488), "On-the-spot grading · AI classmate · learner memory · 33 offline widgets", 25, False, (203, 213, 225, 255), "mm")
    T(d, (W // 2, 532), "Local first response 324.9 ms median (< 500 ms) · 4K any-angle deskew · hotkey ASR", 23, False, (167, 243, 208, 255), "mm")
    T(d, (W // 2, 676), "Self-written synthetic worksheet · real AITutorAir r9–r10 screens · no pupil data", 18, False, MUT + (255,), "mm")
    slides.append((s.convert("RGB"), 3.4))

    # 2 · always-on standby + dual-line state flow diagram
    s = vertical_gradient(W, H, (8, 11, 24), (30, 18, 64)).convert("RGBA")
    d = ImageDraw.Draw(s, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=SKY + (255,))
    T(d, (64, 42), "1 · Always-on standby, with a real-time state flow", 42, True)
    T(d, (64, 102), "Silent standby: local energy gate → VAD → wake word only; nothing leaves the machine until called.", 23, False, (203, 213, 225, 255))
    diagram = draw_stateflow(520, 600)
    diag_fit = fit(diagram, 520, 545)
    rounded_paste(s, diag_fit, (64, 146, 584, 691), radius=16, shadow=True)
    lines = [
        ("Dual-line state machine", "10 vector-icon nodes, engine-event driven"),
        ("Real per-edge latency", "latest + mean ms · 1.5 s highlight → afterglow"),
        ("Foreground line", "standby → listening → recognising → solving → whiteboard → done"),
        ("Background line", "watching silently → idea prepared (pre-think)"),
        ("Configurable hotkey", "8 keys · hold to listen, release to sleep"),
        ("Early-stop ASR", "first snapshot after 350 ms pause · hangover 1400 → 600 ms"),
    ]
    y = 164
    for head, sub in lines:   # measure with the *rendered* face (Hiragino if it carries arrows)
        f_sub = fnt(20, False, sub)
        T(d, (620, y), head, 27, True, GREEN + (255,))
        cur, wrapped = "", []
        for wd in sub.split():
            cand = (cur + " " + wd).strip()
            if d.textlength(cand, font=f_sub) <= 620 or not cur:
                cur = cand
            else:
                wrapped.append(cur)
                cur = wd
        if cur:
            wrapped.append(cur)
        for j, ln in enumerate(wrapped):
            T(d, (620, y + 34 + j * 26), ln, 20, False, (203, 213, 225, 255))
        y += 42 + 26 * len(wrapped)
    slides.append((s.convert("RGB"), 5.4))

    # 3 · classroom loop diagram
    s = vertical_gradient(W, H, (8, 11, 24), (30, 18, 64)).convert("RGBA")
    d = ImageDraw.Draw(s, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=(124, 58, 237, 255))
    T(d, (64, 42), "2 · Classroom loop: teach → ask → practise → grade", 42, True)
    T(d, (64, 102), "A local, deterministic state machine reads the pupil's sentence and sets the role of the turn.", 23, False, (203, 213, 225, 255))
    cards = [
        ("教 · Teach", ["one small hint, closed by a", "short answerable question"], (124, 58, 237)),
        ("问 · Ask", ["the pupil answers; the board", "adapts the next turn"], (14, 165, 233)),
        ("练 · Practise", ["same-topic variant as a", "quiz_card, marked locally"], (16, 185, 129)),
        ("批 · Grade", ["批改 / 错因 / 下一步 —", "no final answer"], (245, 158, 11)),
    ]
    x0, y0, cw, ch, gap = 64, 172, 270, 190, 24
    for i, (name, desc, col) in enumerate(cards):
        x = x0 + i * (cw + gap)
        d.rounded_rectangle([x, y0, x + cw, y0 + ch], radius=24, fill=(15, 23, 42, 235), outline=col + (255,), width=3)
        T(d, (x + 22, y0 + 22), name, 30, True, col + (255,))
        for j, ln in enumerate(desc):
            T(d, (x + 22, y0 + 84 + j * 30), ln, 20, False, (203, 213, 225, 255))
        if i < 3:
            T(d, (x + cw + gap // 2, y0 + ch // 2), "→", 22, True, LAV + (255,), "mm")
    T(d, (64, 392), "AI classmate: one optional line  【同学·小π】  — a peer misconception for the pupil to judge.", 24, False, LAV + (255,))
    T(d, (64, 436), "Learner memory: L1 episode log → L2 mastery facts → L3 profile · spaced review 1/2/4/7/15/30 d", 21, False, TXT + (255,))
    T(d, (64, 474), "Grade turn re-derives the key step independently, then gives 批改 · 错因 · 下一步 — never the final answer.", 21, False, TXT + (255,))
    T(d, (64, 516), "All local plain files: classroom_state.json · learner_l1.jsonl · learner_l2.json · learner_l3.json", 20, False, MUT + (255,))
    slides.append((s.convert("RGB"), 5.0))

    # 4 · teach + ask with AI classmate screenshot
    slides.append((slide10("3 · Teach + ask, with an AI classmate line",
                           "Hint first, a question to close — 小π voices a plausible peer misconception to judge",
                           fit(teach, 1152, 440), "SCREEN · TEACH + ASK", (124, 58, 237)), 4.0))

    # 5 · on-the-spot grading screenshot
    slides.append((slide10("4 · On-the-spot grading: 批改 · 错因 · 下一步",
                           "Right / wrong / partly right / one step short · error cause · one next move — no final answer",
                           fit(grade, 1152, 440), "SCREEN · GRADE", (245, 158, 11)), 5.0))

    # 6a/6b · quiz_card before → marked
    slides.append((slide10("5 · Practise: quiz_card — tap an option…",
                           "One same-topic variant · pure DOM, zero CDN · 33rd offline widget",
                           fit(quiz_before, 1152, 440), "SCREEN · PRACTISE (BEFORE)", (14, 165, 233)), 2.6))
    slides.append((slide10("…marked locally, on the spot",
                           "Red / green colouring · explanation · next question · summary · retry — no network call",
                           fit(quiz_marked, 1152, 440), "SCREEN · PRACTISE (MARKED)", (16, 185, 129)), 4.6))

    # 7 · 33 offline widgets
    s = vertical_gradient(W, H, (8, 11, 24), (30, 18, 64)).convert("RGBA")
    d = ImageDraw.Draw(s, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=(14, 165, 233, 255))
    T(d, (64, 42), "6 · 33 offline interactive widgets, five subjects", 42, True)
    T(d, (64, 102), "Pure Canvas 2D / DOM · zero CDN · fully offline · each with an offline test and a proof screenshot", 23, False, (203, 213, 225, 255))
    for i, (im, cap) in enumerate([(w_unit, "Mathematics · unit circle"), (w_proj, "Physics · projectile motion"), (w_titr, "Chemistry · titration curve")]):
        x = 64 + i * 392
        rounded_paste(s, fit(im, 368, 236), (x, 170, x + 368, 406), radius=16, shadow=True)
        T(d, (x + 184, 430), cap, 22, True, GREEN + (255,), "mm")
    T(d, (64, 486), "r9 added 23 new widgets (32 kinds); r10 adds quiz_card as the 33rd.", 24, False, TXT + (255,))
    T(d, (64, 526), "Selectable on the board: slopes, optics, waves, collision, atom, equilibrium, electrochemistry, poem timeline,", 21, False, (203, 213, 225, 255))
    T(d, (64, 556), "classical words, literary tags, tense switch, word roots, role-play dialogue, 3D geometry, circuits and more.", 21, False, (203, 213, 225, 255))
    slides.append((s.convert("RGB"), 4.2))

    # 8 · local fast response + lighter upload + hotkey/ASR
    s = vertical_gradient(W, H, (8, 11, 24), (16, 34, 48)).convert("RGB")
    d = ImageDraw.Draw(s, "RGB")
    d.rounded_rectangle([0, 0, W, 12], fill=(16, 185, 129))
    T(d, (64, 44), "7 · Local reflex, lighter upload, hotkey + early-stop ASR", 42, True, (255, 255, 255))
    T(d, (64, 102), "Measured on a four-core Intel i7 Mac (macOS 15.7.9) · local chain only", 23, False, (203, 213, 225))
    bars = [("Speech energy gate (60 ms + 0.2)", 60.2, 0.0), ("4K capture prefetch (overlaps ASR)", 264.6, 0.0),
            ("Stage-status update", 0.1, 0.0), ("Local first-response total", 324.9, 1.0)]
    y = 160
    maxv = 500
    for label, val, hl in bars:
        col = (110, 231, 183) if hl else (96, 165, 250)
        T(d, (64, y), label, 24, bool(hl), (226, 232, 240))
        T(d, (430, y), f"{val:.1f} ms", 24, bool(hl), (255, 255, 255))
        bx0, bx1 = 600, 1130
        d.rounded_rectangle([bx0, y + 4, bx1, y + 26], radius=11, fill=(30, 41, 59))
        w = max(4, int((val / maxv) * (bx1 - bx0)))
        d.rounded_rectangle([bx0, y + 4, bx0 + w, y + 26], radius=11, fill=col)
        y += 54
    T(d, (64, y + 10), "Cloud model first token is additional: ~1–2 s typical with DeepSeek; 2.5–6.4 s observed on a low-cost flash tier.", 21, False, (203, 213, 225))
    d.rounded_rectangle([64, y + 62, W - 64, y + 242], radius=20, fill=(15, 23, 42), outline=(51, 65, 85), width=2)
    T(d, (88, y + 78), "Lighter vision upload: 1440 px / JPEG q82 (baseline 1800 / q88)", 25, True, (110, 231, 183))
    T(d, (88, y + 118), "bytes  −48 %   ·   vision tokens  −36 % (3442 → 2192)   ·   SSIM 0.984   ·   ink recall 0.995", 23, False, (255, 255, 255))
    T(d, (88, y + 154), "Hotkey: 8 keys, hold to listen, release to sleep (real CGEvent verified)   ·   Early-stop ASR: warm median ≈ 1.2 s", 21, False, (203, 213, 225))
    T(d, (88, y + 190), "Early snapshot begins after a 350 ms pause → saves ≈ 1.0 s per utterance", 21, False, (203, 213, 225))
    slides.append((s, 5.2))

    # 9 · CTA
    s = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGB")
    d = ImageDraw.Draw(s, "RGB")
    ic180 = icon_card(180)
    s.paste(ic180, (W // 2 - 90, 80))
    T(d, (W // 2, 306), "AITutorAir  v0.1.0-r10", 58, True, (255, 255, 255), "mm")
    T(d, (W // 2, 368), "Open source · Apache-2.0 · BYOK (DeepSeek / OpenAI-compatible)", 27, False, (196, 181, 253), "mm")
    T(d, (W // 2, 422), "github.com/TerraShrine/AITutorAir", 34, True, (110, 231, 183), "mm")
    T(d, (W // 2, 486), "Independent implementation · ideas compared with OpenMAIC (THU-MAIC) & DeepTutor (HKUDS)", 22, False, (203, 213, 225), "mm")
    T(d, (W // 2, 518), "no upstream code · not affiliated or endorsed", 22, False, (148, 163, 184), "mm")
    T(d, (W // 2, 566), "Founded at Fudan Affiliated High School (复旦附中), Shanghai", 24, False, (203, 213, 225), "mm")
    T(d, (W // 2, 664), "Real r9–r10 screens · synthetic worksheet · benchmark: docs/launch/local_500ms_benchmark.json", 18, False, (148, 163, 184), "mm")
    slides.append((s, 3.4))

    # MP4 (10 fps, gentle zoom on screenshot slides)
    fps = 10
    frames = []
    zoom_idx = {3, 4, 5, 6}
    for idx, (im, dur) in enumerate(slides):
        n = int(dur * fps)
        for k in range(n):
            if idx in zoom_idx:
                z = 1.0 + 0.015 * (k / max(1, n - 1))
                w2, h2 = int(W * z), int(H * z)
                fr = im.resize((w2, h2), Image.BILINEAR).crop(((w2 - W) // 2, (h2 - H) // 2, (w2 - W) // 2 + W, (h2 - H) // 2 + H))
            else:
                fr = im
            frames.append(np.array(fr)[:, :, ::-1])
    mp4 = OUT / "demo_aitutorair_r10.mp4"
    vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for fr in frames:
        vw.write(fr)
    vw.release()

    # GIF 960x540, held slides
    gif_frames = []
    for im, dur in slides:
        sm = im.resize((960, 540), Image.LANCZOS)
        gif_frames.extend([sm] * max(1, int(dur * 0.8)))
    gif = OUT / "demo_aitutorair_r10.gif"
    gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=900, loop=0, optimize=True)
    return mp4, gif, sum(d for _, d in slides)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evidence").mkdir(exist_ok=True)
    social, size = make_social_preview()
    cards = make_social_cards()
    mp4, gif, dur = make_demo()
    info = {
        "generated_by": "tools/build_launch_assets_r10.py (Pillow + OpenCV deterministic drawing, no generative image models)",
        "social_preview": str(social.relative_to(ROOT)),
        "social_preview_size": list(size),
        "social_cards": [{"path": str(p.relative_to(ROOT)), "size": list(sz)} for p, sz in cards],
        "demo_mp4": str(mp4.relative_to(ROOT)),
        "demo_gif": str(gif.relative_to(ROOT)),
        "demo_duration_s": round(dur, 1),
        "demo_sources": [
            "docs/screenshots/aitutorair_r10_teach_ask_peer_20261228.png",
            "docs/screenshots/aitutorair_r10_grade_spot_20261228.png",
            "docs/screenshots/aitutorair_r10_quiz_card_before_20261228.png",
            "docs/screenshots/aitutorair_r10_quiz_card_marked_20261228.png",
            "docs/screenshots/aitutorair_r9_widget_unit_circle_20261228.png",
            "docs/screenshots/aitutorair_r9_widget_projectile_20261228.png",
            "docs/screenshots/aitutorair_r9_widget_titration_curve_20261228.png",
            "diagram: draw_stateflow() mirrors tutor/ui_stageflow.py (10 nodes; edge labels illustrative synthetic timestamps)",
        ],
        "notes": "Real r9/r10 screens, self-written synthetic worksheet, no pupil data. 324.9 ms is the local first response; cloud model first token is additional.",
    }
    (OUT / "evidence" / "launch_assets_r10_build.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    print(json.dumps(info, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()