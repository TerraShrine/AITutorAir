#!/usr/bin/env python3
"""Build social preview and short demo clip from real AITutorAir screenshots.

Uses Pillow + OpenCV only (no generative image models).
Outputs:
  docs/launch/social_preview_1280x640.png
  docs/launch/social_cards/card_wide_1600x900.png
  docs/launch/social_cards/card_square_1080.png
  docs/launch/social_cards/card_vertical_1242x1660_zh.png
  docs/launch/demo_aitutorair_r7.gif
  docs/launch/demo_aitutorair_r7.mp4
  docs/launch/evidence/launch_assets_build.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "launch"
SS = ROOT / "docs" / "screenshots"
BRAND = ROOT / "assets" / "branding"

EN_BOLD = "/System/Library/Fonts/HelveticaNeue.ttc"
EN_REG = "/System/Library/Fonts/Helvetica.ttc"
ZH_FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def font(size: int, bold: bool = False, zh: bool = False) -> ImageFont.FreeTypeFont:
    if zh:
        try:
            return ImageFont.truetype(ZH_FONT, size)
        except Exception:
            pass
    path = EN_BOLD if bold else EN_REG
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def vertical_gradient(w: int, h: int, top=(10, 14, 32), bottom=(43, 23, 96)) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return img


def rounded_paste(base: Image.Image, im: Image.Image, box, radius=24, shadow=True):
    """Fit im inside box (x0,y0,x1,y1), rounded corners, optional shadow."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    im = im.convert("RGB")
    scale = min(bw / im.width, bh / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    mask = Image.new("L", (nw, nh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, nw - 1, nh - 1], radius=radius, fill=255)
    px, py = x0 + (bw - nw) // 2, y0 + (bh - nh) // 2
    if shadow:
        sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([px + 6, py + 10, px + nw + 6, py + nh + 10], radius=radius, fill=(0, 0, 0, 120))
        sh = sh.filter(ImageFilter.GaussianBlur(12))
        base.paste(sh, (0, 0), sh)
    base.paste(im, (px, py), mask)
    return px, py, nw, nh


def pill(draw: ImageDraw.ImageDraw, xy, text, fg, bg, fnt):
    x, y = xy
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    padx, pady = 18, 10
    draw.rounded_rectangle([x, y, x + tw + padx * 2, y + th + pady * 2 + 4], radius=(th + pady * 2) // 2, fill=bg)
    draw.text((x + padx, y + pady - 2), text, font=fnt, fill=fg)
    return tw + padx * 2


def make_social_preview():
    W, H = 1280, 640
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    # subtle orbit rings
    for r, a in [(520, 28), (420, 24), (310, 22)]:
        d.ellipse([80 - r, 320 - r, 80 + r, 320 + r], outline=(147, 197, 253, a), width=2)
    for i in range(36):
        ang = i * math.pi / 18
        d.ellipse([80 + 470 * math.cos(ang) - 3, 320 + 470 * math.sin(ang) - 3,
                   80 + 470 * math.cos(ang) + 3, 320 + 470 * math.sin(ang) + 3], fill=(196, 181, 253, 90))
    # turtle icon card
    icon = Image.open(BRAND / "icon_ar_turtle_512.png").convert("RGBA")
    card = Image.new("RGB", (330, 330), (255, 255, 255))
    ic = icon.resize((330, 330), Image.LANCZOS)
    card.paste(ic, (0, 0), ic)
    rounded_paste(img, card, (58, 135, 388, 465), radius=66, shadow=True)
    # small author avatar badge
    av = Image.open(BRAND / "avatar_tudiwen_512.png").convert("RGBA").resize((64, 64), Image.LANCZOS)
    d.ellipse([338, 430, 414, 506], fill=(255, 255, 255, 255))
    img.paste(av, (346, 438), av)
    # text block
    x = 440
    d.text((x, 92), "AITutorAir", font=font(92, True), fill=(255, 255, 255, 255))
    d.text((x + 4, 196), "ATA  ·  AI 巡光伴学", font=font(30, zh=True), fill=(196, 181, 253, 255))
    d.text((x, 252), "A local-first AI tutor that reads your notebook", font=font(32, True), fill=(255, 255, 255, 255))
    d.text((x, 296), "4K capture · any-angle deskew · Socratic whiteboard", font=font(25), fill=(203, 213, 225, 255))
    w1 = pill(d, (x, 355), "Local first response  < 500 ms", (6, 40, 26), (110, 231, 183), font(24, True))
    d.text((x, 424), "324.9 ms median · 60 ms energy gate · 4K prefetch · status", font=font(20), fill=(167, 243, 208, 255))
    d.text((x, 452), "Cloud model first token is additional (2.5–6.4 s observed)", font=font(19), fill=(203, 213, 225, 255))
    d.text((x, 548), "Open source · Apache-2.0 · github.com/TerraShrine/AITutorAir", font=font(22, True), fill=(226, 232, 240, 255))
    d.text((x, 584), "Founded at Fudan Affiliated High School, Shanghai", font=font(19), fill=(148, 163, 184, 255))
    out = OUT / "social_preview_1280x640.png"
    img.convert("RGB").save(out, optimize=True)
    return out, (W, H)


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    im = im.convert("RGB")
    s = min(w / im.width, h / im.height)
    nw, nh = int(im.width * s), int(im.height * s)
    im = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), (8, 11, 24))
    canvas.paste(im, ((w - nw) // 2, (h - nh) // 2))
    return canvas


def slide(title: str, subtitle: str, image: Image.Image | None, step: str, accent=(124, 58, 237)):
    W, H = 1280, 720
    img = vertical_gradient(W, H, (8, 11, 24), (30, 18, 64)).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([0, 0, W, 12], fill=accent + (255,))
    d.text((64, 46), step, font=font(24, True), fill=(196, 181, 253, 255))
    d.text((64, 86), title, font=font(46, True), fill=(255, 255, 255, 255))
    d.text((64, 150), subtitle, font=font(25), fill=(203, 213, 225, 255))
    if image is not None:
        rounded_paste(img, image, (64, 210, W - 64, H - 64), radius=20, shadow=True)
    return img.convert("RGB")


def make_demo():
    W, H = 1280, 720
    icon = Image.open(BRAND / "icon_ar_turtle_512.png").convert("RGBA")
    icon_bg = Image.new("RGB", (280, 280), (255, 255, 255))
    ic280 = icon.resize((280, 280), Image.LANCZOS)
    icon_bg.paste(ic280, (0, 0), ic280)
    paper = Image.open(SS / "demo_question_paper_20261227.png").convert("RGB")
    # tilted illustration from synthetic paper
    tilted = paper.rotate(15, resample=Image.BICUBIC, expand=True, fillcolor=(230, 232, 238))
    region = Image.open(SS / "r7_region_deskew15_synthetic_20261227.jpg").convert("RGB")
    wide = Image.open(SS / "aitutorair_r7_wide_2400x1080_20261227.png").convert("RGB")
    states = Image.open(SS / "aitutorair_r5_stageflow_states_20261227.png").convert("RGB")

    slides = []
    # 1 title
    s1 = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGBA")
    d = ImageDraw.Draw(s1, "RGBA")
    ic260 = icon.resize((260, 260), Image.LANCZOS)
    s1.paste(ic260, (W // 2 - 130, 60), ic260)
    for cx, cy, rr, col in [(210, 170, 160, (124, 58, 237, 70)), (1080, 520, 220, (14, 165, 233, 50))]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(30))
        s1 = Image.alpha_composite(s1, layer)
        d = ImageDraw.Draw(s1, "RGBA")
    d.text((W // 2, 360), "AITutorAir", font=font(84, True), fill=(255, 255, 255, 255), anchor="mm")
    d.text((W // 2, 430), "AI 巡光伴学 · local-first AI tutor", font=font(30, zh=True), fill=(196, 181, 253, 255), anchor="mm")
    d.text((W // 2, 488), "4K capture · any-angle deskew · Socratic whiteboard", font=font(25), fill=(203, 213, 225, 255), anchor="mm")
    d.text((W // 2, 540), "Local first response: 324.9 ms median (< 500 ms)", font=font(25, True), fill=(110, 231, 183, 255), anchor="mm")
    d.text((W // 2, 676), "Self-written synthetic demo paper · real AITutorAir r7 screens", font=font(18), fill=(148, 163, 184, 255), anchor="mm")
    s1r = s1.convert("RGB")
    slides.append((s1r, 3.2))

    # 2 point camera
    s2 = slide("1 · Put a worksheet under a 4K camera", "UGREEN FineCam 4K CM973 · 3840×2160 · synthetic demo paper", fit(paper, 760, 430), "STEP 1 / 4")
    slides.append((s2, 3.4))

    # 3 angle
    combo = Image.new("RGB", (1100, 440), (8, 11, 24))
    t = fit(tilted, 480, 410)
    r = fit(region, 560, 330)
    combo.paste(t, (0, 15))
    combo.paste(r, (520, 55))
    combo = combo.resize((1100, 440), Image.LANCZOS)
    s3 = slide("2 · The model returns the rotation angle", "【角度】θ + local projection refinement · complete upright question block", combo, "STEP 2 / 4", (14, 165, 233))
    slides.append((s3, 4.0))

    # 4 whiteboard
    s4 = slide("3 · Full-width Socratic whiteboard", "Guides with hints — not a finished answer · graph, geometry, circuits, chemistry", fit(wide, 1100, 440), "STEP 3 / 4")
    slides.append((s4, 4.0))

    # 5 local response
    s5 = vertical_gradient(W, H, (8, 11, 24), (16, 34, 48)).convert("RGB")
    d = ImageDraw.Draw(s5)
    d.rounded_rectangle([0, 0, W, 12], fill=(16, 185, 129))
    d.text((64, 60), "4 · Local first response under 500 ms", font=font(48, True), fill=(255, 255, 255))
    d.text((64, 128), "Measured median on a four-core Intel i7 Mac (macOS 15.7.9)", font=font(25), fill=(203, 213, 225))
    bars = [("Speech energy gate (60 ms + 0.2)", 60.2, 0.0), ("4K capture prefetch (overlaps ASR)", 264.6, 0.0), ("Stage-status update", 0.1, 0.0), ("Local first-response total", 324.9, 1.0)]
    y = 215
    maxv = 500
    for label, val, hl in bars:
        col = (110, 231, 183) if hl else (96, 165, 250)
        d.text((64, y), label, font=font(25, hl), fill=(226, 232, 240))
        d.text((430, y), f"{val:.1f} ms", font=font(25, hl), fill=(255, 255, 255))
        bx0, bx1 = 620, 1170
        d.rounded_rectangle([bx0, y + 4, bx1, y + 28], radius=12, fill=(30, 41, 59))
        w = max(4, int((val / maxv) * (bx1 - bx0)))
        d.rounded_rectangle([bx0, y + 4, bx0 + w, y + 28], radius=12, fill=col)
        y += 64
    d.line([(64, y + 4), (W - 64, y + 4)], fill=(51, 65, 85), width=2)
    d.text((64, y + 22), "Cloud model first token is additional: ~2.5–6.4 s observed with a low-cost DeepSeek tier.", font=font(22), fill=(203, 213, 225))
    d.text((64, y + 58), "The camera, stage indicator and local image pipeline never wait on a remote server.", font=font(22), fill=(148, 163, 184))
    s5h = fit(states, 1100, 160)
    s5.paste(s5h, (90, 565))
    slides.append((s5, 4.2))

    # 6 CTA
    s6 = vertical_gradient(W, H, (8, 11, 24), (43, 23, 96)).convert("RGB")
    d = ImageDraw.Draw(s6)
    ic180 = icon.resize((180, 180), Image.LANCZOS)
    s6.paste(ic180, (W // 2 - 90, 110), ic180)
    d.text((W // 2, 350), "AITutorAir", font=font(64, True), fill=(255, 255, 255), anchor="mm")
    d.text((W // 2, 420), "Open source · Apache-2.0", font=font(30), fill=(196, 181, 253), anchor="mm")
    d.text((W // 2, 476), "github.com/TerraShrine/AITutorAir", font=font(32, True), fill=(110, 231, 183), anchor="mm")
    d.text((W // 2, 548), "Founded at Fudan Affiliated High School (复旦附中), Shanghai", font=font(24, zh=True), fill=(203, 213, 225), anchor="mm")
    d.text((W // 2, 660), "Real r7 screenshots · synthetic demo paper · benchmark: docs/launch/local_500ms_benchmark.json", font=font(18), fill=(148, 163, 184), anchor="mm")
    slides.append((s6, 3.2))

    # MP4 with cross-fades (10 fps)
    fps = 10
    tmp = OUT / "_frames"
    tmp.mkdir(exist_ok=True)
    frames = []
    for idx, (im, dur) in enumerate(slides):
        n = int(dur * fps)
        for k in range(n):
            # gentle zoom for screenshot slides
            if idx in (1, 2, 3):
                z = 1.0 + 0.015 * (k / max(1, n - 1))
                w2, h2 = int(W * z), int(H * z)
                fr = im.resize((w2, h2), Image.BILINEAR).crop(((w2 - W) // 2, (h2 - H) // 2, (w2 - W) // 2 + W, (h2 - H) // 2 + H))
            else:
                fr = im
            frames.append(np.array(fr)[:, :, ::-1])
    mp4 = OUT / "demo_aitutorair_r7.mp4"
    vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for fr in frames:
        vw.write(fr)
    vw.release()

    # GIF: 960x540, 1.25 fps, held slides
    gif_frames = []
    for idx, (im, dur) in enumerate(slides):
        sm = im.resize((960, 540), Image.LANCZOS)
        gif_frames.extend([sm] * max(1, int(dur * 0.8)))
    gif = OUT / "demo_aitutorair_r7.gif"
    gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=900, loop=0, optimize=True)
    # cleanup tmp if empty
    try:
        tmp.rmdir()
    except OSError:
        pass
    return mp4, gif, sum(d for _, d in slides)


def make_social_cards():
    """Extra share cards for X/LinkedIn, square posts and vertical Chinese posts."""
    cards_dir = OUT / "social_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    icon = Image.open(BRAND / "icon_ar_turtle_512.png").convert("RGBA")
    wide = Image.open(SS / "aitutorair_r7_wide_2400x1080_20261227.png").convert("RGB")
    out = []

    # Wide 1600x900 (X / LinkedIn / blog OG)
    W, H = 1600, 900
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(640, 26), (520, 22), (400, 20)]:
        d.ellipse([20 - r, 170 - r, 20 + r, 170 + r], outline=(147, 197, 253, a), width=2)
    ic = icon.resize((170, 170), Image.LANCZOS)
    card = Image.new("RGB", (170, 170), (255, 255, 255))
    card.paste(ic, (0, 0), ic)
    rounded_paste(img, card, (64, 64, 234, 234), radius=40, shadow=True)
    d.text((268, 72), "AITutorAir", font=font(94, True), fill=(255, 255, 255, 255))
    d.text((272, 180), "AI 巡光伴学 · local-first AI tutor for Mac", font=font(31, zh=True), fill=(196, 181, 253, 255))
    rounded_paste(img, wide, (64, 288, 1080, 792), radius=22, shadow=True)
    d.rounded_rectangle([1110, 296, 1536, 786], radius=28, fill=(15, 23, 42, 225), outline=(71, 85, 105, 200), width=2)
    d.text((1142, 330), "324.9 ms", font=font(72, True), fill=(110, 231, 183, 255))
    d.text((1144, 425), "local first response", font=font(29, True), fill=(255, 255, 255, 255))
    d.text((1144, 468), "median, four-core Intel i7", font=font(23), fill=(203, 213, 225, 255))
    d.line([(1144, 518), (1500, 518)], fill=(51, 65, 85), width=2)
    for i, line in enumerate(["4K capture · any-angle deskew", "Socratic interactive whiteboard", "On-device wake-word ASR", "BYOK · Apache-2.0"]):
        d.text((1144, 546 + i * 48), line, font=font(23), fill=(203, 213, 225, 255))
    d.text((64, 830), "github.com/TerraShrine/AITutorAir", font=font(28, True), fill=(226, 232, 240, 255))
    d.text((1536, 834), "Founded at Fudan Affiliated High School, Shanghai", font=font(22), fill=(148, 163, 184, 255), anchor="ra")
    p = cards_dir / "card_wide_1600x900.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Square 1080x1080
    W, H = 1080, 1080
    img = vertical_gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(470, 26), (360, 22)]:
        d.ellipse([900 - r, 180 - r, 900 + r, 180 + r], outline=(147, 197, 253, a), width=2)
    ic = icon.resize((124, 124), Image.LANCZOS)
    card = Image.new("RGB", (124, 124), (255, 255, 255))
    card.paste(ic, (0, 0), ic)
    rounded_paste(img, card, (62, 54, 186, 178), radius=30, shadow=True)
    d.text((210, 58), "AITutorAir", font=font(78, True), fill=(255, 255, 255, 255))
    d.text((214, 140), "AI 巡光伴学 · local-first AI tutor", font=font(27, zh=True), fill=(196, 181, 253, 255))
    rounded_paste(img, wide, (62, 214, 1018, 664), radius=20, shadow=True)
    d.text((64, 700), "324.9 ms", font=font(92, True), fill=(110, 231, 183, 255))
    d.text((66, 808), "local first response (median, < 500 ms)", font=font(27, True), fill=(255, 255, 255, 255))
    d.text((66, 848), "Cloud model first token is additional (2.5–6.4 s observed).", font=font(21), fill=(203, 213, 225, 255))
    w = pill(d, (64, 904), "4K capture · any-angle deskew · Socratic whiteboard", (6, 40, 26), (110, 231, 183), font(23, True))
    d.text((64, 982), "Open source · Apache-2.0", font=font(23, True), fill=(226, 232, 240, 255))
    d.text((64, 1020), "github.com/TerraShrine/AITutorAir", font=font(24, True), fill=(196, 181, 253, 255))
    p = cards_dir / "card_square_1080.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))

    # Vertical 1242x1660 (Xiaohongshu / WeChat Moments)
    W, H = 1242, 1660
    img = vertical_gradient(W, H, (8, 11, 24), (58, 24, 110)).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for r, a in [(500, 24), (380, 20)]:
        d.ellipse([1040 - r, 210 - r, 1040 + r, 210 + r], outline=(147, 197, 253, a), width=2)
    ic = icon.resize((150, 150), Image.LANCZOS)
    card = Image.new("RGB", (150, 150), (255, 255, 255))
    card.paste(ic, (0, 0), ic)
    rounded_paste(img, card, (70, 64, 220, 214), radius=38, shadow=True)
    d.text((246, 68), "AITutorAir", font=font(72, True), fill=(255, 255, 255, 255))
    d.text((250, 156), "AI 巡光伴学", font=font(42, zh=True), fill=(196, 181, 253, 255))
    d.text((70, 258), "把作业本放到 4K 摄像头下", font=font(68, True, zh=True), fill=(255, 255, 255, 255))
    d.text((70, 348), "只给提示，不直接塞答案", font=font(68, True, zh=True), fill=(110, 231, 183, 255))
    rounded_paste(img, wide, (70, 462, 1172, 956), radius=24, shadow=True)
    d.rounded_rectangle([70, 1000, 1172, 1418], radius=30, fill=(15, 23, 42, 230), outline=(71, 85, 105, 210), width=2)
    d.text((112, 1032), "324.9 ms", font=font(94, True), fill=(110, 231, 183, 255))
    d.text((114, 1142), "本地首响中位（< 500 ms）· 云端回答另计", font=font(29, True, zh=True), fill=(255, 255, 255, 255))
    lines = [
        "任意角度自动摆正，完整题干不切字",
        "全宽互动白板，苏格拉底式分步引导",
        "本地唤醒、抓拍、状态显示，先于云端响应",
    ]
    for i, line in enumerate(lines):
        d.text((112, 1202 + i * 54), "· " + line, font=font(29, zh=True), fill=(203, 213, 225, 255))
    d.text((70, 1468), "开源免费 · Apache-2.0 · 自备模型密钥", font=font(31, True, zh=True), fill=(255, 255, 255, 255))
    d.text((70, 1522), "github.com/TerraShrine/AITutorAir", font=font(33, True), fill=(196, 181, 253, 255))
    d.text((70, 1580), "由上海复旦大学附属中学（复旦附中）一位热爱数学的学生发起", font=font(25, zh=True), fill=(148, 163, 184, 255))
    p = cards_dir / "card_vertical_1242x1660_zh.png"
    img.convert("RGB").save(p, optimize=True)
    out.append((p, (W, H)))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evidence").mkdir(exist_ok=True)
    social, size = make_social_preview()
    cards = make_social_cards()
    mp4, gif, dur = make_demo()
    info = {
        "generated_by": "tools/build_launch_assets.py (Pillow + OpenCV, no generative models)",
        "social_preview": str(social.relative_to(ROOT)),
        "social_preview_size": list(size),
        "social_cards": [
            {"path": str(p.relative_to(ROOT)), "size": list(sz)} for p, sz in cards
        ],
        "demo_mp4": str(mp4.relative_to(ROOT)),
        "demo_gif": str(gif.relative_to(ROOT)),
        "demo_duration_s": round(dur, 1),
        "demo_sources": [
            "docs/screenshots/demo_question_paper_20261227.png",
            "docs/screenshots/r7_region_deskew15_synthetic_20261227.jpg",
            "docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png",
            "docs/screenshots/aitutorair_r5_stageflow_states_20261227.png",
        ],
        "notes": "Uses self-written synthetic demo paper and real r7 screenshots; 324.9 ms is the local first response, cloud model first token is additional.",
    }
    (OUT / "evidence" / "launch_assets_build.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    print(json.dumps(info, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()