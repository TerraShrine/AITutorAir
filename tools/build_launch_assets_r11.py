#!/usr/bin/env python3
"""r11 对外展示素材生成器（Pillow + OpenCV 确定性绘制；禁任何生成式像素图像模型）。

输入全部是 r11 真实离屏窗口截图（打包 App + 合成卷面，无学生信息）：
  docs/screenshots/aitutorair_r11_standby_silent.png
  docs/screenshots/aitutorair_r11_classroom_teach_ask.png
  docs/screenshots/aitutorair_r11_classroom_grade_quiz.png
  docs/screenshots/aitutorair_r11_stateflow_big.png
  docs/screenshots/aitutorair_r11_stateflow_rail.png

输出（新文件名，旧 r10 素材保留不动）：
  docs/launch/social_preview_r11_1280x640.png
  docs/launch/social_cards_r11/card_wide_1600x900.png
  docs/launch/social_cards_r11/card_square_1080.png
  docs/launch/social_cards_r11/card_vertical_1242x1660_zh.png
  docs/launch/demo_aitutorair_r11.gif / .mp4
  docs/launch/evidence/launch_assets_r11_build.json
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
AMBER = (245, 158, 11)
TXT = (226, 232, 240)
MUT = (148, 163, 184)

VER = "v0.1.0-r11"
CL_PNG = SS / "aitutorair_r11_classroom_teach_ask.png"
GR_PNG = SS / "aitutorair_r11_classroom_grade_quiz.png"
SB_PNG = SS / "aitutorair_r11_standby_silent.png"
FLOW_PNG = SS / "aitutorair_r11_stateflow_big.png"


def need_zh(s: str) -> bool:
    return ("→" in s) or ("【" in s) or any("\u4e00" <= ch <= "\u9fff" for ch in s)


def fnt(size: int, bold: bool = False, text: str = ""):
    return font(size, bold, zh=need_zh(text))


def icon_card(size: int) -> Image.Image:
    icon = Image.open(BRAND / "aitutorair_icon_512.png").convert("RGBA")
    ic = icon.resize((size, size), Image.LANCZOS)
    card = Image.new("RGB", (size, size), (255, 255, 255))
    card.paste(ic, (0, 0), ic)
    return card


# crops from the 1000x1068 full-window screenshots
def crop_scene(path: Path, box) -> Image.Image:
    return Image.open(path).convert("RGB").crop(box)


def clip_widget() -> Image.Image:
    return crop_scene(CL_PNG, (12, 452, 988, 1000))


def clip_triple() -> Image.Image:
    """Top three columns: live frame, camera + state machine, single-question region."""
    return crop_scene(CL_PNG, (12, 38, 988, 442))


def clip_grade() -> Image.Image:
    return crop_scene(GR_PNG, (12, 452, 988, 1000))


def wrap(d, text: str, f, width: int) -> list[str]:
    cur, out = "", []
    for wd in text.split(" "):
        cand = (cur + " " + wd).strip()
        if d.textlength(cand, font=f) <= width or not cur:
            cur = cand
        else:
            out.append(cur)
            cur = wd
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------------------
# social preview 1280x640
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
    rounded_paste(img, icon_card(300), (44, 160, 344, 460), radius=60, shadow=True)
    x = 396
    d.text((x, 40), "AITutorAir", font=fnt(84, True), fill=(255, 255, 255, 255))
    d.text((x + 4, 134), f"ATA  ·  AI 巡光伴学  ·  {VER}", font=fnt(28, True, "巡光"), fill=LAV + (255,))
    d.text((x, 186), "An always-on, local-first AI companion tutor", font=fnt(32, True), fill=(255, 255, 255, 255))
    d.text((x, 232), "Classroom loop · on-the-spot grading · single-question crop", font=fnt(23), fill=(203, 213, 225, 255))
    d.text((x, 264), "Pre-think cache · session never blanks · 33 offline widgets", font=fnt(23), fill=(203, 213, 225, 255))
    pill(d, (x, 306), "Pre-think hit: hint in 2.2 ms", (6, 40, 26), GREEN, font(22, True))
    d.text((x, 362), "First token 457 ms earlier (warm 968 ms vs cold 1425 ms, offline harness)", font=fnt(19), fill=(167, 243, 208, 255))
    d.text((x, 390), "Single-question crop 4/4 · full-page misreads 0 · UI gate 9 window sizes PASS", font=fnt(19), fill=(167, 243, 208, 255))
    line = "Teach → ask → practise → grade · AI classmate · L1/L2/L3 memory"
    d.text((x, 464), line, font=fnt(22, True, line), fill=LAV + (255,))
    d.text((x, 512), "Open source · Apache-2.0 · github.com/TerraShrine/AITutorAir", font=fnt(22, True), fill=TXT + (255,))
    d.text((x, 546), "Founded at Fudan Affiliated High School, Shanghai", font=fnt(19), fill=MUT + (255,))
    out = OUT / "social_preview_r11_1280x640.png"
    img.convert("RGB").save(out, optimize=True)
    return out, (W, H)


# ---------------------------------------------------------------------------
# social cards
# ---------------------------------------------------------------------------
def make_social_cards():
    cards_dir = OUT / "social_cards_r11"
    cards_dir.mkdir(parents=True, exist_ok=True)
    cl_t = clip_triple()
    cl_w = clip_widget()
    gr = clip_grade()
    out = []

    # Wide 1600x900
    W, H = 1600, 900
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(640, 16), (520, 14), (400, 12)]:
        d.ellipse([20 - r, 170 - r, 20 + r, 170 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(160), (56, 46, 216, 206), radius=38, shadow=True)
    d.text((248, 48), "AITutorAir", font=fnt(84, True), fill=(255, 255, 255, 255))
    t = f"AI 巡光伴学 · always-on, local-first AI tutor · {VER}"
    d.text((252, 148), t, font=fnt(28, True, t), fill=LAV + (255,))
    rounded_paste(img, fit(cl_t, 936, 386), (56, 236, 992, 622), radius=20, shadow=True)
    rounded_paste(img, fit(gr, 406, 228), (56, 638, 462, 866), radius=18, shadow=True)
    d.text((488, 654), "批改 · 错因 · 下一步", font=fnt(26, True, "批改"), fill=AMBER + (255,))
    d.text((488, 700), "marked locally, no final answer", font=fnt(21, False, "marked"), fill=(203, 213, 225, 255))
    d.text((488, 740), "quiz_card: tap → red / green, explanation, retry", font=fnt(21, False, "quiz_card: tap → red / green, explanation, retry"), fill=(203, 213, 225, 255))
    d.text((488, 780), "zero CDN · pure DOM · fully offline", font=fnt(21), fill=(203, 213, 225, 255))
    d.text((488, 820), "board keeps every earlier turn", font=fnt(21, False, "board"), fill=GREEN + (255,))
    d.rounded_rectangle([1024, 246, 1544, 862], radius=28, fill=(15, 23, 42, 228), outline=(71, 85, 105, 200), width=2)
    d.text((1052, 268), "2.2 ms", font=fnt(64, True), fill=GREEN + (255,))
    d.text((1052, 350), "pre-think hit → hint on board", font=fnt(22, True, "pre-think hit → hint on board"), fill=(255, 255, 255, 255))
    d.line([(1052, 392), (1516, 392)], fill=(51, 65, 85), width=2)
    rows = [
        "Hint in 2.2 ms; first token 457 ms earlier",
        "Single-question crop 4/4 = 100 %, misreads 0",
        "Board appends all turns — never blanks",
        "State machine: 10 nodes, 15 edges, all visible",
        "UI gate: 9 window sizes · geometry + pixel PASS",
        "33 offline widgets · 4K deskew · BYOK",
    ]
    for i, line in enumerate(rows):
        d.text((1052, 414 + i * 54), "· " + line, font=fnt(21, False, line), fill=(203, 213, 225, 255))
    d.text((56, 862), "github.com/TerraShrine/AITutorAir · Apache-2.0", font=fnt(24, True), fill=TXT + (255,))
    p = cards_dir / "card_wide_1600x900.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Square 1080x1080
    W, H = 1080, 1080
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(470, 16), (360, 14)]:
        d.ellipse([900 - r, 180 - r, 900 + r, 180 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(120), (56, 44, 176, 164), radius=30, shadow=True)
    d.text((200, 40), "AITutorAir", font=fnt(72, True), fill=(255, 255, 255, 255))
    t = f"AI 巡光伴学 · always-on AI tutor · {VER}"
    d.text((204, 120), t, font=fnt(24, True, t), fill=LAV + (255,))
    rounded_paste(img, fit(cl_t, 952, 330), (64, 188, 1016, 518), radius=20, shadow=True)
    rounded_paste(img, fit(crop_scene(GR_PNG, (12, 452, 988, 686)), 952, 210), (64, 534, 1016, 744), radius=20, shadow=True)
    d.text((64, 762), "2.2 ms", font=fnt(72, True), fill=GREEN + (255,))
    d.text((66, 850), "pre-think hit → hint · first token 457 ms earlier", font=fnt(26, True, "pre-think hit → hint"), fill=(255, 255, 255, 255))
    t2 = "Single-question crop · session never blanks · 10-node state flow · UI gate on 9 sizes"
    d.text((66, 894), t2, font=fnt(20, False, t2), fill=(203, 213, 225, 255))
    d.text((66, 932), "33 offline widgets · 4K deskew · Open source · Apache-2.0", font=fnt(20), fill=MUT + (255,))
    d.text((64, 994), "github.com/TerraShrine/AITutorAir", font=fnt(25, True), fill=LAV + (255,))
    p = cards_dir / "card_square_1080.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Vertical 1242x1660 zh
    W, H = 1242, 1660
    img = vertical_gradient(W, H, (8, 11, 24), (58, 24, 110)).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(500, 16), (380, 14)]:
        d.ellipse([1040 - r, 210 - r, 1040 + r, 210 + r], outline=(147, 197, 253, a), width=2)
    rounded_paste(img, icon_card(146), (66, 52, 212, 198), radius=36, shadow=True)
    d.text((238, 58), "AITutorAir", font=fnt(70, True), fill=(255, 255, 255, 255))
    t = f"AI 巡光伴学 · {VER}"
    d.text((242, 144), t, font=fnt(36, True, t), fill=LAV + (255,))
    t = "教 → 问 → 练 → 批"
    d.text((66, 236), t, font=fnt(72, True, t), fill=(255, 255, 255, 255))
    t = "预思考秒回，白板不清空"
    d.text((66, 332), t, font=fnt(54, True, t), fill=GREEN + (255,))
    rounded_paste(img, fit(cl_t, 1100, 430), (70, 430, 1170, 860), radius=24, shadow=True)
    rounded_paste(img, fit(crop_scene(GR_PNG, (12, 452, 988, 892)), 580, 250), (70, 878, 650, 1128), radius=24, shadow=True)
    d.text((676, 896), "批改 · 错因 · 下一步", font=fnt(30, True, "批改"), fill=AMBER + (255,))
    d.text((676, 948), "quiz_card 当场判红绿", font=fnt(26, True, "quiz_card 当场判红绿"), fill=(255, 255, 255, 255))
    d.text((676, 1000), "不给最终答案，只给下一步", font=fnt(24, False, "不给最终答案，只给下一步"), fill=(203, 213, 225, 255))
    d.text((676, 1048), "单题裁图 · 10 节点状态机", font=fnt(24, False, "单题裁图 · 10 节点状态机"), fill=(203, 213, 225, 255))
    d.rounded_rectangle([70, 1156, 1170, 1468], radius=30, fill=(15, 23, 42, 230), outline=(71, 85, 105, 210), width=2)
    d.text((106, 1176), "2.2 ms", font=fnt(70, True), fill=GREEN + (255,))
    t = "预思考命中 → 首提示上屏；首 token 比冷路径早 457 ms"
    d.text((108, 1264), t, font=fnt(26, True, t), fill=(255, 255, 255, 255))
    for i, line in enumerate([
        "单题裁图 4/4 命中；整页误判 0；遮挡/倾斜如实降级",
        "会话未结束前白板只追加不清空；状态机 10 节点 15 边全可见",
        "发布门禁：9 种窗口尺寸几何 + 像素自检；33 种离线互动组件",
    ]):
        d.text((108, 1316 + i * 44), "· " + line, font=fnt(24, False, line), fill=(203, 213, 225, 255))
    t = "开源免费 · Apache-2.0 · 自备模型密钥 · github.com/TerraShrine/AITutorAir"
    d.text((70, 1510), t, font=fnt(26, True, t), fill=(255, 255, 255, 255))
    t = "由上海复旦大学附属中学（复旦附中）一位热爱数学的学生发起"
    d.text((70, 1572), t, font=fnt(24, False, t), fill=MUT + (255,))
    p = cards_dir / "card_vertical_1242x1660_zh.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))
    return out


# ---------------------------------------------------------------------------
# demo slides
# ---------------------------------------------------------------------------
def _canvas(bg_top=(8, 11, 24), bg_bot=(30, 18, 64)):
    W, H = 1280, 720
    return W, H, vertical_gradient(W, H, bg_top, bg_bot).convert("RGBA")


def slide_split(title, subtitle, image, bullets, step, accent=(124, 58, 237), img_box=(64, 168, 700, 656)):
    """Screenshot on the left, bullet list on the right."""
    W, H, s = _canvas()
    d = ImageDraw.Draw(s, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=accent + (255,))
    d.text((64, 34), step, font=fnt(22, True, step), fill=LAV + (255,))
    d.text((64, 66), title, font=fnt(40, True, title), fill=(255, 255, 255, 255))
    d.text((64, 122), subtitle, font=fnt(21, False, subtitle), fill=(203, 213, 225, 255))
    x0, y0, x1, y1 = img_box
    rounded_paste(s, fit(image, x1 - x0, y1 - y0), img_box, radius=16, shadow=True)
    x = x1 + 28
    width = W - x - 40
    y = 186
    for head, sub in bullets:
        d.text((x, y), head, font=fnt(24, True, head), fill=GREEN + (255,))
        fs = fnt(19, False, sub)
        lines = wrap(d, sub, fs, width)
        for j, ln in enumerate(lines):
            d.text((x, y + 32 + j * 25), ln, font=fnt(19, False, ln), fill=(203, 213, 225, 255))
        y += 40 + 25 * len(lines) + 8
    return s.convert("RGB")


def slide_full(title, subtitle, image, step, accent=(14, 165, 233), img_box=(64, 176, 1216, 660)):
    W, H, s = _canvas()
    d = ImageDraw.Draw(s, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=accent + (255,))
    d.text((64, 34), step, font=fnt(22, True, step), fill=LAV + (255,))
    d.text((64, 66), title, font=fnt(40, True, title), fill=(255, 255, 255, 255))
    d.text((64, 122), subtitle, font=fnt(21, False, subtitle), fill=(203, 213, 225, 255))
    x0, y0, x1, y1 = img_box
    rounded_paste(s, fit(image, x1 - x0, y1 - y0), img_box, radius=16, shadow=True)
    return s.convert("RGB")


def make_demo():
    W, H = 1280, 720
    sb = Image.open(SB_PNG).convert("RGB")
    cl = Image.open(CL_PNG).convert("RGB")
    gr = Image.open(GR_PNG).convert("RGB")
    flow = Image.open(FLOW_PNG).convert("RGB")
    triple = clip_triple()
    widget = clip_widget()
    gboard = clip_grade()

    slides: list[tuple[Image.Image, float, bool]] = []

    # 1 · title
    s = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGBA")
    for cx, cy, rr, col in [(210, 170, 160, (124, 58, 237, 70)), (1080, 520, 220, (14, 165, 233, 50))]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(30))
        s = Image.alpha_composite(s, layer)
    d = ImageDraw.Draw(s, "RGBA")
    s.paste(icon_card(200), (W // 2 - 100, 40))
    T = lambda xy, txt, size, bold=False, fill=(255, 255, 255, 255), anchor="mm": d.text(
        xy, txt, font=fnt(size, bold, txt), fill=fill, anchor=anchor)
    T((W // 2, 302), "AITutorAir", 76, True)
    T((W // 2, 366), f"AI 巡光伴学 · always-on, local-first AI companion tutor · {VER}", 26, False, LAV + (255,))
    T((W // 2, 420), "Pre-think hit → hint in 2.2 ms · board never blanks · single-question crop", 29, True, GREEN + (255,))
    T((W // 2, 470), "State flow 10 nodes / 15 edges · release UI gate on 9 window sizes · 33 offline widgets", 23, False, (203, 213, 225, 255))
    T((W // 2, 512), "Local first response 324.9 ms median · 4K any-angle deskew · hotkey ASR", 22, False, (167, 243, 208, 255))
    T((W // 2, 676), "Self-written synthetic worksheet · real AITutorAir r11 screens · no pupil data", 18, False, MUT + (255,))
    slides.append((s.convert("RGB"), 3.4, False))

    # 2 · standby: silent prepare, board kept
    slides.append((slide_split(
        "1 · Silent standby never blanks the board",
        "Wake word / hotkey only · silent watch prepares ideas before the question is asked",
        sb,
        [("Board kept", "The last explain block stays; standby only appends a status line."),
         ("静默准备 · silent watch", "While standby runs, the frame loop feeds the pre-think cache."),
         ("已备思路 (3) · ideas ready", "Pre-generated ideas, hints and drafts are keyed by question number."),
         ("Honest badge", "When tracking cannot hold, the badge says fallback / occluded.")],
        "SCREEN · STANDBY + SILENT PREPARE", (16, 185, 129)), 5.2, False))

    # 3 · state flow big
    slides.append((slide_split(
        "2 · Dual-line state flow — all 10 nodes, 15 edges visible",
        "Redrawn 284×296 card in a 300 px rail with zero scroll; edge labels carry measured ms",
        flow,
        [("Foreground line", "待命 → 收音 → 转写 → 解答 → 白板 → 完成"),
         ("Background line", "静默准备 → 已备思路 (pre-think ready)"),
         ("Cross links", "跨线 · 并行静默 (e7) and 预思考汇入 (e9) drawn as separate corridors"),
         ("Global states", "暂停 / 错误 with a dotted 任意状态 bridge"),
         ("Measured ms", "上次 420 / 310 / 180 / 210 / 240 / 95 ms (synthetic timestamps)")],
        "COMPONENT · STAGE FLOW 2×", (124, 58, 237), img_box=(64, 168, 640, 660)), 5.4, False))

    # 4 · classroom loop
    slides.append((slide_split(
        "3 · Classroom loop: 教 → 问 → 练 → 批",
        "Hint first, a question to close, a same-topic variant — AI classmate 小π voices a peer mistake",
        cl,
        [("教 · Teach", "One small hint, closed by a short answerable question."),
         ("问 · Ask", "Pupil replies out loud; the board adapts the next turn."),
         ("同学·小π", "One optional peer misconception for the pupil to judge."),
         ("互动 · widget", "Unit circle + sine curve: drag θ and watch both move.")],
        "SCREEN · TEACH + ASK", (124, 58, 237)), 4.4, False))

    # 5 · widget zoom
    slides.append((slide_full(
        "4 · Interactive widget fits the viewport — controls included",
        "All sliders and the reset button sit inside the widget box; no clipping by ancestor containers",
        widget, "SCREEN · WIDGET (CROPPED FROM FULL WINDOW)", (14, 165, 233)), 3.4, False))

    # 6 · grade + quiz
    slides.append((slide_split(
        "5 · On-the-spot grading and a locally marked quiz_card",
        "批改 · 错因 · 下一步 — never the final answer; quiz_card colours right/wrong in pure DOM",
        gr,
        [("批改 · Grade", "Right / wrong / one step short with the cause of the slip."),
         ("下一步 · Next move", "One concrete next question the pupil can act on."),
         ("quiz_card", "Tap an option → red / green, explanation, next, retry. Zero network."),
         ("Single-question crop", "Right pane holds only question 7, tightly cropped.")],
        "SCREEN · GRADE + QUIZ_CARD", (245, 158, 11)), 4.6, False))

    # 7 · single question crop
    slides.append((slide_full(
        "6 · Single-question crop, verified — not the whole page",
        "4/4 correct single-question crops · 0 full-page misreads · occluded / tilted frames fall back honestly",
        triple, "SCREEN · LIVE FRAME · STATE FLOW · QUESTION REGION", (16, 185, 129)), 4.2, False))

    # 8 · numbers slide
    s = vertical_gradient(W, H, (8, 11, 24), (16, 34, 48)).convert("RGB")
    d = ImageDraw.Draw(s, "RGB")
    d.rounded_rectangle([0, 0, W, 12], fill=(16, 185, 129))
    T2 = lambda xy, txt, size, bold=False, fill=(255, 255, 255), anchor=None: d.text(xy, txt, font=fnt(size, bold, txt), fill=fill, anchor=anchor)
    T2((64, 38), "7 · Pre-think cache: what the warm path saves", 42, True)
    T2((64, 98), "Deterministic offline harness (fake model sleep 120 ms, cold capture 350 ms, median of 3)", 22, False, (203, 213, 225))
    rows = [("First hint on board (pre-think hit)", "2.2 ms", None),
            ("Cold-frame wait", "0 ms warm  /  763 ms cold", None),
            ("select_frame calls", "0 warm  /  1 cold", None),
            ("First token", "968 ms warm  /  1425 ms cold", None),
            ("First-token lead", "457 ms earlier", True)]
    y = 168
    for label, val, hl in rows:
        T2((64, y), label, 25, bool(hl), (226, 232, 240))
        T2((650, y), val, 25, bool(hl), GREEN if hl else (255, 255, 255))
        y += 54
    d.rounded_rectangle([64, y + 18, W - 64, y + 196], radius=20, fill=(15, 23, 42), outline=(51, 65, 85), width=2)
    T2((88, y + 36), "Single-question crop & session continuity (tutor/test_r11_crop.py · test_r11_session.py)", 24, True, GREEN)
    T2((88, y + 76), "crop hit 4/4 = 100 %  ·  full-page misreads 0  ·  tilted / occluded → fallback_last with honest badge", 21, False, (255, 255, 255))
    T2((88, y + 116), "Board keeps every earlier turn: append only, clear on end / manual clear; cross-question context kept", 21, False, (203, 213, 225, 255))
    T2((88, y + 152), "16 offline test files PASS (13 existing + 3 new r11 suites)", 21, False, (203, 213, 225, 255))
    slides.append((s, 5.4, False))

    # 9 · UI gate slide
    s = vertical_gradient(W, H, (8, 11, 24), (34, 20, 30)).convert("RGB")
    d = ImageDraw.Draw(s, "RGB")
    d.rounded_rectangle([0, 0, W, 12], fill=AMBER)
    T2((64, 38), "8 · Release gate: the app checks its own UI before shipping", 42, True)
    T2((64, 98), "Packed app launched offscreen · real geometry + pixel probes · failure blocks the release", 22, False, (203, 213, 225))
    checks = [
        "Rail controls and cards stay inside their containers; rail scroll height is 0",
        "Checkbox / button / label text never truncated; no unexpected ellipsis",
        "State flow: 10 nodes, all 15 edge labels, front + back columns, bottom band, right edge clean",
        "Widget boxes: no inner scroll, no clipping ancestor, every control inside the widget",
        "Whiteboard body non-empty in standby too; no JS widget errors",
        "Pixel probes: back-column ink, bottom band ink, right boundary not cut",
    ]
    y = 168
    for c in checks:
        T2((64, y), "·  " + c, 23, False, (226, 232, 240))
        y += 46
    T2((64, y + 14), "Window sizes gated: 1000×820 · 1000×902 · 1000×920 · 1000×1000 · 1000×1068", 22, True, GREEN)
    T2((64, y + 52), "1440×900 · 1512×982 · 1600×1000 · 2400×1080 (all four scenes on four key sizes)", 22, True, GREEN)
    T2((64, y + 100), "Report: docs/launch/evidence/r11_ui_gate_report.json", 20, False, MUT)
    slides.append((s, 4.8, False))

    # 10 · CTA
    s = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGB")
    d = ImageDraw.Draw(s, "RGB")
    s.paste(icon_card(180), (W // 2 - 90, 74))
    T2((W // 2, 300), f"AITutorAir  {VER}", 56, True, anchor="mm")
    T2((W // 2, 362), "Open source · Apache-2.0 · BYOK (DeepSeek / OpenAI-compatible)", 23, False, (196, 181, 253), anchor="mm")
    T2((W // 2, 416), "github.com/TerraShrine/AITutorAir", 32, True, (110, 231, 183), anchor="mm")
    T2((W // 2, 480), "Independent implementation · ideas compared with OpenMAIC (THU-MAIC) & DeepTutor (HKUDS)", 19, False, (203, 213, 225), anchor="mm")
    T2((W // 2, 512), "no upstream code · not affiliated or endorsed", 21, False, (148, 163, 184), anchor="mm")
    T2((W // 2, 560), "Founded at Fudan Affiliated High School (复旦附中), Shanghai", 22, False, (203, 213, 225), anchor="mm")
    T2((W // 2, 666), "Real r11 screens · synthetic worksheet · gate report in docs/launch/evidence/", 17, False, (148, 163, 184), anchor="mm")
    slides.append((s, 3.4, False))

    # MP4 10 fps, gentle zoom on screenshot slides
    fps = 10
    frames = []
    zoom_idx = {1, 2, 3, 4, 5, 6}
    for idx, (im, dur, _) in enumerate(slides):
        n = int(dur * fps)
        for k in range(n):
            if idx in zoom_idx:
                z = 1.0 + 0.012 * (k / max(1, n - 1))
                w2, h2 = int(W * z), int(H * z)
                fr = im.resize((w2, h2), Image.BILINEAR).crop(((w2 - W) // 2, (h2 - H) // 2, (w2 - W) // 2 + W, (h2 - H) // 2 + H))
            else:
                fr = im
            frames.append(np.array(fr)[:, :, ::-1])
    mp4 = OUT / "demo_aitutorair_r11.mp4"
    vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for fr in frames:
        vw.write(fr)
    vw.release()

    # 每页一帧 + 每页真实时长（毫秒），GIF 与 MP4 总时长一致（约 44 s），避免重复帧被优化后时长缩水
    gif_frames = []
    gif_durations = []
    for im, dur, _ in slides:
        gif_frames.append(im.resize((960, 540), Image.LANCZOS))
        gif_durations.append(max(100, int(round(dur * 1000))))
    gif = OUT / "demo_aitutorair_r11.gif"
    gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=gif_durations, loop=0, optimize=False)
    return mp4, gif, sum(d for _, d, _ in slides)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evidence").mkdir(exist_ok=True)
    social, size = make_social_preview()
    cards = make_social_cards()
    mp4, gif, dur = make_demo()
    info = {
        "generated_by": "tools/build_launch_assets_r11.py (Pillow + OpenCV deterministic drawing, no generative image models)",
        "version": "v0.1.0-r11",
        "social_preview": str(social.relative_to(ROOT)),
        "social_preview_size": list(size),
        "social_cards": [{"path": str(p.relative_to(ROOT)), "size": list(sz)} for p, sz in cards],
        "demo_mp4": str(mp4.relative_to(ROOT)),
        "demo_gif": str(gif.relative_to(ROOT)),
        "demo_duration_s": round(dur, 1),
        "demo_sources": [str(p.relative_to(ROOT)) for p in (SB_PNG, CL_PNG, GR_PNG, FLOW_PNG)],
        "notes": ("Real r11 full-window screens offscreen-rendered from the packed app with a self-written synthetic worksheet; "
                  "no pupil data. Numbers: pre-think harness (hint 2.2 ms, first token 968 vs 1425 ms, lead 457 ms), "
                  "crop 4/4, UI gate 9 sizes."),
    }
    (OUT / "evidence" / "launch_assets_r11_build.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    print(json.dumps(info, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()