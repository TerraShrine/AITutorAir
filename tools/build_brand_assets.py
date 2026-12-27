#!/usr/bin/env python3
"""Build AITutorAir project icon and TerraShrine author avatar (pure vector SVG + raster previews).

No pixel-generation model is used: every asset is assembled from vector shapes
in this script and rendered locally through QtSvg.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "branding"
OUT.mkdir(parents=True, exist_ok=True)


def polar(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def spark(cx: float, cy: float, s: float, fill: str = "url(#gold)") -> str:
    return (f'<path d="M {cx} {cy - s} Q {cx + s * 0.22} {cy - s * 0.22} {cx + s} {cy} '
            f'Q {cx + s * 0.22} {cy + s * 0.22} {cx} {cy + s} '
            f'Q {cx - s * 0.22} {cy + s * 0.22} {cx - s} {cy} '
            f'Q {cx - s * 0.22} {cy - s * 0.22} {cx} {cy - s} Z" fill="{fill}"/>')


def make_terrashrine_avatar() -> str:
    random.seed(1729)
    parts: list[str] = []
    parts.append("""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
<defs>
  <radialGradient id="bg" cx="50%" cy="42%" r="75%">
    <stop offset="0" stop-color="#1D4B57"/><stop offset="0.55" stop-color="#11283C"/><stop offset="1" stop-color="#0A1428"/>
  </radialGradient>
  <linearGradient id="sun" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFE29A"/><stop offset="0.55" stop-color="#FFB35C"/><stop offset="1" stop-color="#F16A4B"/>
  </linearGradient>
  <linearGradient id="roof" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2F6C78"/><stop offset="0.55" stop-color="#184554"/><stop offset="1" stop-color="#0F2F42"/>
  </linearGradient>
  <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#F06B5A"/><stop offset="0.6" stop-color="#D64942"/><stop offset="1" stop-color="#A62E3E"/>
  </linearGradient>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#FFF2B6"/><stop offset="0.5" stop-color="#F7C65A"/><stop offset="1" stop-color="#D08B2C"/>
  </linearGradient>
  <linearGradient id="tail" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0" stop-color="#FFD573"/><stop offset="0.55" stop-color="#F49B3C"/><stop offset="1" stop-color="#F06B5A"/>
  </linearGradient>
  <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#7EF2E1"/><stop offset="0.45" stop-color="#F7C65A"/><stop offset="1" stop-color="#FF7A6C"/>
  </linearGradient>
  <linearGradient id="cloud" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#CFF7F1"/><stop offset="1" stop-color="#6CB9C3"/>
  </linearGradient>
  <linearGradient id="door" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#4A1B2C"/><stop offset="1" stop-color="#24101F"/>
  </linearGradient>
</defs>
<rect width="1024" height="1024" rx="236" fill="#0A1428"/>
<rect x="16" y="16" width="992" height="992" rx="224" fill="url(#bg)"/>
""")
    # Background decorative dots / stars / rings
    for i in range(44):
        ang = random.uniform(0, 360)
        rr = random.uniform(290, 450)
        x, y = polar(512, 512, rr, ang)
        s = random.uniform(1.2, 3.4)
        op = random.uniform(0.18, 0.55)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s:.1f}" fill="#D9FBF6" opacity="{op:.2f}"/>')
    for r in (408, 440, 470):
        parts.append(f'<circle cx="512" cy="512" r="{r}" fill="none" stroke="#86D9D2" stroke-width="1.4" opacity="0.22" stroke-dasharray="2 12"/>')
    # Halftone corner arcs
    for i in range(16):
        rr = 200 + i * 13
        parts.append(f'<path d="M {120 - i * 2} {930 - i * 4} A {rr} {rr} 0 0 1 {830 + i * 3} {940 - i * 2}" fill="none" stroke="#69B8C0" stroke-width="1" opacity="0.12"/>')
    # Big sun disc and halo
    parts.append('<circle cx="512" cy="432" r="318" fill="none" stroke="#FFD98B" stroke-width="2" opacity="0.28" stroke-dasharray="3 14"/>')
    parts.append('<circle cx="512" cy="432" r="284" fill="url(#sun)" opacity="0.96"/>')
    parts.append('<circle cx="512" cy="432" r="246" fill="none" stroke="#FFF4CB" stroke-width="5" opacity="0.5"/>')
    parts.append('<circle cx="512" cy="432" r="212" fill="#FFF0C7" opacity="0.16"/>')
    # Modern contour hills behind temple
    parts.append('<path d="M 150 790 C 270 660 390 690 512 730 C 640 772 760 640 892 720 L 880 900 L 144 900 Z" fill="#143D4A" opacity="0.86"/>')
    parts.append('<path d="M 130 835 C 280 740 400 800 540 790 C 690 780 790 720 905 780 L 890 930 L 120 930 Z" fill="#0E2A3A" opacity="0.9"/>')

    # Wukong tail-as-flagpole behind the temple, curling at top right
    parts.append('<path d="M 650 710 C 760 660 800 540 792 430 C 786 330 840 244 770 184 C 725 146 662 174 674 226 C 683 264 724 260 732 230" fill="none" stroke="url(#tail)" stroke-width="34" stroke-linecap="round"/>')
    parts.append('<path d="M 650 710 C 760 660 800 540 792 430 C 786 330 840 244 770 184 C 725 146 662 174 674 226 C 683 264 724 260 732 230" fill="none" stroke="#FFF0B8" stroke-width="8" stroke-linecap="round" opacity="0.65"/>')
    # tail tuft / little flag
    parts.append('<path d="M 760 196 C 810 178 852 188 892 160 C 870 204 878 232 900 268 C 846 258 808 270 770 244 Z" fill="#F7C65A"/>')
    parts.append('<path d="M 777 212 C 814 200 844 206 870 192 C 856 220 858 238 870 252 C 834 246 806 254 784 238 Z" fill="#DF4549" opacity="0.92"/>')
    # little gold sparkles around tail
    for (sx, sy, ss) in [(692, 300, 16), (808, 330, 12), (842, 420, 10), (744, 128, 11)]:
        parts.append(spark(sx, sy, ss).replace("{fill}", "url(#gold)"))

    # Stylized clouds left/right (vector shapes)
    def cloud(x: float, y: float, s: float = 1.0, flip: int = 1) -> None:
        tr = f'translate({x} {y}) scale({s * flip} {s})'
        parts.append(f'<g transform="{tr}" opacity="0.95">')
        parts.append('<path d="M -116 22 C -170 22 -166 -38 -112 -42 C -108 -88 -44 -102 -18 -70 C 2 -114 76 -110 90 -62 C 144 -68 162 -6 116 18 C 102 34 82 36 62 36 L -82 36 C -98 36 -108 32 -116 22 Z" fill="url(#cloud)" opacity="0.9"/>')
        parts.append('<path d="M -98 12 C -128 8 -118 -18 -90 -20 C -76 -20 -68 -8 -72 0 C -56 -8 -42 2 -50 14" fill="none" stroke="#1A4F61" stroke-width="5" stroke-linecap="round" opacity="0.58"/>')
        parts.append('<path d="M 8 -20 C 24 -48 62 -44 70 -16 C 98 -20 110 6 90 16" fill="none" stroke="#1A4F61" stroke-width="5" stroke-linecap="round" opacity="0.5"/>')
        parts.append('</g>')

    cloud(232, 640, 0.62, 1)
    cloud(792, 608, 0.55, -1)

    # Temple platform / steps
    parts.append('<ellipse cx="512" cy="842" rx="315" ry="34" fill="#06121F" opacity="0.55"/>')
    parts.append('<path d="M 286 792 L 738 792 L 772 834 L 252 834 Z" fill="#F3C96A"/>')
    parts.append('<path d="M 262 832 L 762 832 L 784 860 L 240 860 Z" fill="#D99B3F"/>')
    parts.append('<path d="M 286 792 L 738 792" stroke="#FFF3C4" stroke-width="5" opacity="0.8"/>')
    parts.append('<path d="M 240 860 L 784 860 L 794 882 L 230 882 Z" fill="#A86A2C"/>')
    for sx in range(280, 760, 64):
        parts.append(f'<path d="M {sx} 834 L {sx + 12} 834 L {sx + 6} 860 L {sx - 8} 860 Z" fill="#FFF0B9" opacity="0.36"/>')

    # Temple body: pillars + red wall + doorway
    parts.append('<rect x="312" y="474" width="400" height="318" rx="6" fill="url(#wall)"/>')
    parts.append('<rect x="312" y="474" width="400" height="30" fill="#7B2433" opacity="0.65"/>')
    # wall panel vertical seams
    for wx in (386, 484, 540, 638):
        parts.append(f'<line x1="{wx}" y1="508" x2="{wx}" y2="792" stroke="#7D2636" stroke-width="3" opacity="0.5"/>')
    # roof shadow under eaves
    parts.append('<path d="M 290 472 C 390 512 634 512 734 472 L 714 520 C 610 552 414 552 310 520 Z" fill="#5C1C2B" opacity="0.55"/>')

    # main roof (deep teal with upturned eaves)
    parts.append('<path d="M 176 456 C 278 460 370 400 420 330 L 604 330 C 654 400 746 460 848 456 C 812 500 724 520 512 520 C 300 520 212 500 176 456 Z" fill="url(#roof)"/>')
    # golden roof ridge & eaves
    parts.append('<path d="M 168 456 C 276 464 372 398 420 328 L 604 328 C 652 398 748 464 856 456" fill="none" stroke="url(#gold)" stroke-width="18" stroke-linecap="round"/>')
    parts.append('<path d="M 420 328 L 604 328 L 622 358 L 402 358 Z" fill="#F7C65A"/>')
    parts.append('<path d="M 445 296 C 480 278 544 278 579 296 L 604 332 L 420 332 Z" fill="#2A6270"/>')
    parts.append('<path d="M 445 296 C 480 278 544 278 579 296" fill="none" stroke="#FFE7A1" stroke-width="12" stroke-linecap="round"/>')
    # roof tiles: rows of stylized arcs
    for row in range(4):
        y = 372 + row * 34
        half = 122 + row * 22
        for k in range(-8, 9):
            x = 512 + k * 31
            if abs(x - 512) < half:
                parts.append(f'<path d="M {x - 12} {y} Q {x} {y + 20} {x + 12} {y}" fill="none" stroke="#6CC1C7" stroke-width="4" opacity="{0.55 - row * 0.07:.2f}"/>')
    # roof edge ornaments
    parts.append('<circle cx="420" cy="334" r="15" fill="#FFE39A"/>')
    parts.append('<circle cx="604" cy="334" r="15" fill="#FFE39A"/>')
    parts.append('<path d="M 176 456 C 132 452 120 412 144 388 C 154 424 178 432 204 436 Z" fill="#F7C65A"/>')
    parts.append('<path d="M 848 456 C 892 452 904 412 880 388 C 870 424 846 432 820 436 Z" fill="#F7C65A"/>')

    # pillars (left/right)
    for px in (332, 652):
        parts.append(f'<rect x="{px}" y="512" width="40" height="280" rx="8" fill="#FFD28A"/>')
        parts.append(f'<rect x="{px + 7}" y="512" width="10" height="280" fill="#FFF3C7" opacity="0.65"/>')
        parts.append(f'<rect x="{px - 6}" y="518" width="52" height="20" rx="5" fill="#B86B2C"/>')
        parts.append(f'<rect x="{px - 6}" y="752" width="52" height="26" rx="5" fill="#B86B2C"/>')

    # plaque above door: stylized "文" glyph built from vector strokes
    parts.append('<rect x="446" y="516" width="132" height="64" rx="8" fill="#321325" stroke="#F7C65A" stroke-width="5"/>')
    parts.append('<path d="M 512 527 L 512 533" stroke="#FFE7A1" stroke-width="7" stroke-linecap="round"/>')
    parts.append('<path d="M 479 544 L 545 544" stroke="#FFE7A1" stroke-width="7" stroke-linecap="round"/>')
    parts.append('<path d="M 512 536 C 506 551 490 560 473 565" stroke="#FFE7A1" stroke-width="7" stroke-linecap="round" fill="none"/>')
    parts.append('<path d="M 512 536 C 520 552 537 561 552 565" stroke="#FFE7A1" stroke-width="7" stroke-linecap="round" fill="none"/>')
    parts.append('<path d="M 486 566 C 500 562 526 562 540 567" stroke="#FFE7A1" stroke-width="6" stroke-linecap="round" fill="none"/>')

    # doorway arch / double doors
    parts.append('<path d="M 430 792 L 430 636 C 430 582 594 582 594 636 L 594 792 Z" fill="url(#door)" stroke="#F7C65A" stroke-width="8"/>')
    parts.append('<path d="M 512 596 L 512 792" stroke="#E6A64D" stroke-width="5" opacity="0.9"/>')
    parts.append('<path d="M 445 792 L 445 640 C 445 606 512 592 512 592" fill="none" stroke="#FFD573" stroke-width="3" opacity="0.45"/>')
    parts.append('<path d="M 579 792 L 579 640 C 579 606 512 592 512 592" fill="none" stroke="#FFD573" stroke-width="3" opacity="0.45"/>')
    # door studs
    for side in (-1, 1):
        for ry in (638, 680, 722, 764):
            for rx in (28, 58):
                parts.append(f'<circle cx="{512 + side * rx}" cy="{ry}" r="6" fill="#F7C65A"/>')
    # door rings
    parts.append('<circle cx="478" cy="700" r="14" fill="none" stroke="#FFE7A1" stroke-width="5"/>')
    parts.append('<circle cx="546" cy="700" r="14" fill="none" stroke="#FFE7A1" stroke-width="5"/>')

    # lanterns hanging at both sides
    for lx in (258, 766):
        parts.append(f'<line x1="{lx}" y1="458" x2="{lx}" y2="522" stroke="#F7C65A" stroke-width="5"/>')
        parts.append(f'<ellipse cx="{lx}" cy="554" rx="24" ry="32" fill="#FF6B58" stroke="#FFE39A" stroke-width="5"/>')
        parts.append(f'<rect x="{lx - 17}" y="520" width="34" height="10" rx="3" fill="#F7C65A"/>')
        parts.append(f'<rect x="{lx - 17}" y="580" width="34" height="10" rx="3" fill="#F7C65A"/>')
        parts.append(f'<line x1="{lx - 10}" y1="580" x2="{lx - 10}" y2="608" stroke="#FFE39A" stroke-width="4" stroke-linecap="round"/>')
        parts.append(f'<line x1="{lx}" y1="580" x2="{lx}" y2="616" stroke="#FFE39A" stroke-width="4" stroke-linecap="round"/>')
        parts.append(f'<line x1="{lx + 10}" y1="580" x2="{lx + 10}" y2="608" stroke="#FFE39A" stroke-width="4" stroke-linecap="round"/>')

    # plum blossom branch foreground lower-left / lower-right (modern accent)
    parts.append('<path d="M 138 900 C 218 828 250 754 306 726" fill="none" stroke="#2A6F71" stroke-width="9" stroke-linecap="round"/>')
    for (bx, by) in [(194, 846), (238, 788), (286, 740), (214, 800), (258, 760)]:
        parts.append(f'<circle cx="{bx}" cy="{by}" r="13" fill="#FFE9B5"/>')
        for a in range(5):
            px, py = polar(bx, by, 16, a * 72 - 90)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="9" fill="#FF9B86" opacity="0.95"/>')
        parts.append(f'<circle cx="{bx}" cy="{by}" r="6" fill="#F7C65A"/>')
    parts.append('<path d="M 888 896 C 822 842 804 778 770 742" fill="none" stroke="#2A6F71" stroke-width="8" stroke-linecap="round"/>')
    for (bx, by) in [(848, 852), (820, 806), (790, 764)]:
        parts.append(f'<circle cx="{bx}" cy="{by}" r="11" fill="#FFE9B5"/>')
        for a in range(5):
            px, py = polar(bx, by, 13, a * 72 - 90)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7.5" fill="#FF9B86"/>')
        parts.append(f'<circle cx="{bx}" cy="{by}" r="5" fill="#F7C65A"/>')

    # outer ring & corner sparkles
    parts.append('<rect x="28" y="28" width="968" height="968" rx="214" fill="none" stroke="url(#ring)" stroke-width="10" opacity="0.95"/>')
    parts.append('<rect x="48" y="48" width="928" height="928" rx="198" fill="none" stroke="#FFF0BF" stroke-width="2" opacity="0.4" stroke-dasharray="2 14"/>')
    for (sx, sy, ss) in [(180, 236, 17), (842, 720, 15), (868, 260, 10), (156, 706, 12)]:
        parts.append(spark(sx, sy, ss).replace("{fill}", "url(#gold)"))
    parts.append('</svg>')
    return "\n".join(parts)


def make_aitutorair_icon() -> str:
    random.seed(20261227)
    parts: list[str] = []
    parts.append("""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#051526"/><stop offset="0.48" stop-color="#0A2B44"/><stop offset="1" stop-color="#160E3D"/>
  </linearGradient>
  <radialGradient id="glow" cx="50%" cy="46%" r="52%">
    <stop offset="0" stop-color="#25C9CE" stop-opacity="0.46"/><stop offset="0.6" stop-color="#4D5DFF" stop-opacity="0.16"/><stop offset="1" stop-color="#06121E" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="neon" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#6EF7E4"/><stop offset="0.5" stop-color="#3FA8FF"/><stop offset="1" stop-color="#9A6BFF"/>
  </linearGradient>
  <linearGradient id="neon2" x1="1" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#9A6BFF"/><stop offset="0.6" stop-color="#3FA8FF"/><stop offset="1" stop-color="#59FFD4"/>
  </linearGradient>
  <linearGradient id="shell" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#164766"/><stop offset="0.52" stop-color="#0D2E4F"/><stop offset="1" stop-color="#081A34"/>
  </linearGradient>
  <linearGradient id="shellInner" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#2E7D9E" stop-opacity="0.65"/><stop offset="1" stop-color="#22316F" stop-opacity="0.82"/>
  </linearGradient>
  <linearGradient id="skin" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#3BC7C2"/><stop offset="0.55" stop-color="#1A7F9E"/><stop offset="1" stop-color="#154B78"/>
  </linearGradient>
  <linearGradient id="visor" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0A1322"/><stop offset="0.5" stop-color="#172A4A"/><stop offset="1" stop-color="#0B1930"/>
  </linearGradient>
  <linearGradient id="visorGlow" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#59FFD4"/><stop offset="0.5" stop-color="#56C7FF"/><stop offset="1" stop-color="#9B7BFF"/>
  </linearGradient>
  <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#8BFAE8"/><stop offset="1" stop-color="#7253FF"/>
  </linearGradient>
</defs>
<rect width="1024" height="1024" rx="228" fill="url(#bg)"/>
<rect x="22" y="22" width="980" height="980" rx="210" fill="url(#glow)"/>
""")
    # Background grid & hex atmosphere
    for x in range(80, 960, 80):
        parts.append(f'<line x1="{x}" y1="70" x2="{x}" y2="954" stroke="#4BC7DB" stroke-width="1" opacity="0.08"/>')
    for y in range(80, 960, 80):
        parts.append(f'<line x1="70" y1="{y}" x2="954" y2="{y}" stroke="#4BC7DB" stroke-width="1" opacity="0.08"/>')
    for i in range(42):
        x = random.uniform(90, 934)
        y = random.uniform(90, 934)
        s = random.uniform(1.0, 3.0)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s:.1f}" fill="#D5F8FF" opacity="{random.uniform(0.25, 0.8):.2f}"/>')
    # faint hexes
    def hexagon(cx: float, cy: float, r: float, stroke: str = "url(#neon)", sw: float = 4, opacity: float = 1.0, fill: str = "none") -> str:
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (polar(cx, cy, r, 30 + i * 60) for i in range(6)))
        return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" opacity="{opacity}" stroke-linejoin="round"/>'

    # Holographic orbit rings & HUD arcs
    parts.append('<circle cx="512" cy="528" r="386" fill="none" stroke="url(#neon)" stroke-width="3" opacity="0.38" stroke-dasharray="110 26 12 26"/>')
    parts.append('<circle cx="512" cy="528" r="352" fill="none" stroke="url(#neon2)" stroke-width="2" opacity="0.28" stroke-dasharray="4 16"/>')
    parts.append('<path d="M 154 528 A 358 358 0 0 1 330 206" fill="none" stroke="url(#neon)" stroke-width="8" stroke-linecap="round" opacity="0.84"/>')
    parts.append('<path d="M 870 528 A 358 358 0 0 1 694 850" fill="none" stroke="url(#neon2)" stroke-width="8" stroke-linecap="round" opacity="0.84"/>')
    # floating holo cubes / particles
    for (hx, hy, hs, hop) in [(188, 302, 18, 0.8), (842, 300, 14, 0.7), (214, 766, 12, 0.55), (822, 742, 20, 0.75), (260, 502, 8, 0.55), (774, 500, 9, 0.6)]:
        parts.append(hexagon(hx, hy, hs, "url(#neon)", 2.4, hop, "#2CBBCA"))
        parts.append(hexagon(hx, hy, hs * 1.9, "url(#neon2)", 1.2, hop * 0.6, "none"))
    # Data glyph bars top-left/top-right (HUD feel)
    for i, yy in enumerate((132, 150, 168)):
        parts.append(f'<rect x="{104 + i * 6}" y="{yy}" width="{112 - i * 18}" height="6" rx="3" fill="url(#neon)" opacity="{0.7 - i * 0.15:.2f}"/>')
        parts.append(f'<rect x="{790 + i * 8}" y="{yy}" width="{130 - i * 22}" height="6" rx="3" fill="url(#neon2)" opacity="{0.7 - i * 0.15:.2f}"/>')

    # Projection beam from visor upward to a floating AR target
    parts.append('<path d="M 690 436 L 778 336 L 864 392 L 758 506 Z" fill="url(#neon)" opacity="0.10"/>')
    parts.append('<path d="M 704 416 L 778 352 L 842 396 L 754 478 Z" fill="none" stroke="url(#neon)" stroke-width="2" opacity="0.38" stroke-dasharray="5 8"/>')

    # Turtle silhouette group
    parts.append('<g>')
    # back & front flippers (behind shell)
    parts.append('<path d="M 292 636 C 210 646 130 708 118 794 C 176 808 248 790 318 744 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="5"/>')
    parts.append('<path d="M 330 728 C 262 762 222 814 214 868 C 278 874 340 848 392 792 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="5"/>')
    parts.append('<path d="M 706 620 C 796 628 868 678 900 752 C 838 782 760 760 694 724 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="5"/>')
    parts.append('<path d="M 664 738 C 730 758 782 806 800 858 C 734 872 668 842 622 792 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="5"/>')
    # flipper glowing accents
    parts.append('<path d="M 214 686 C 176 714 154 748 146 778" fill="none" stroke="#8DFFE9" stroke-width="4" opacity="0.5" stroke-linecap="round"/>')
    parts.append('<path d="M 736 676 C 790 686 834 712 858 746" fill="none" stroke="#A9B6FF" stroke-width="4" opacity="0.48" stroke-linecap="round"/>')
    # small tail
    parts.append('<path d="M 278 602 C 226 590 184 562 158 526 C 196 528 234 540 270 558 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="4"/>')

    # head + neck (facing right, slightly up)
    parts.append('<path d="M 628 454 C 676 410 732 402 786 432 C 838 460 864 516 842 570 C 822 618 768 630 716 610 C 674 594 646 552 628 512 Z" fill="url(#skin)" stroke="url(#neon)" stroke-width="6"/>')
    parts.append('<path d="M 650 452 C 686 430 722 426 758 444" fill="none" stroke="#B3FFF2" stroke-width="4" opacity="0.55" stroke-linecap="round"/>')
    # head ridges / scale details
    for (px, py) in [(698, 444), (734, 450), (770, 468)]:
        parts.append(f'<circle cx="{px}" cy="{py}" r="5" fill="#8DFFE9" opacity="0.55"/>')
    # AR visor band on head
    parts.append('<path d="M 682 470 C 742 456 808 472 848 508 L 836 566 C 796 544 734 538 676 552 Z" fill="url(#visor)" stroke="url(#neon)" stroke-width="5"/>')
    parts.append('<path d="M 700 492 C 748 482 798 494 828 516" fill="none" stroke="url(#visorGlow)" stroke-width="10" stroke-linecap="round" opacity="0.95"/>')
    parts.append('<path d="M 702 522 C 746 512 792 520 820 536" fill="none" stroke="#59FFD4" stroke-width="3" stroke-linecap="round" opacity="0.7"/>')
    # eye reticle in visor
    parts.append('<circle cx="782" cy="518" r="18" fill="none" stroke="#C7FFF6" stroke-width="3" opacity="0.9"/>')
    parts.append('<circle cx="782" cy="518" r="5" fill="#C7FFF6"/>')
    parts.append('<path d="M 782 490 L 782 500 M 782 536 L 782 546 M 754 518 L 764 518 M 800 518 L 810 518" stroke="#C7FFF6" stroke-width="3" stroke-linecap="round"/>')
    # mouth
    parts.append('<path d="M 774 596 C 802 594 826 584 844 568" fill="none" stroke="#082035" stroke-width="6" stroke-linecap="round" opacity="0.85"/>')
    parts.append('<circle cx="854" cy="550" r="4" fill="#0A1C33" opacity="0.8"/>')

    # shell: large glowing hexagon dome (turtle shell as cyber hex-core)
    parts.append(hexagon(470, 590, 286, "url(#neon)", 10, 1.0, "url(#shell)"))
    parts.append(hexagon(470, 590, 264, "url(#neon2)", 3, 0.55, "none"))
    parts.append(hexagon(470, 590, 226, "url(#neon)", 4, 0.65, "url(#shellInner)"))
    parts.append(hexagon(470, 590, 184, "url(#neon2)", 3, 0.8, "none"))
    parts.append(hexagon(470, 590, 138, "url(#neon)", 4, 0.9, "#0D2745"))
    parts.append(hexagon(470, 590, 92, "url(#neon2)", 5, 0.95, "#143A5A"))
    parts.append(hexagon(470, 590, 46, "url(#neon)", 4, 1.0, "#1C6480"))
    # shell segment lines radiating
    for i in range(6):
        x1, y1 = polar(470, 590, 46, 30 + i * 60)
        x2, y2 = polar(470, 590, 184, 30 + i * 60)
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="url(#neon)" stroke-width="4" opacity="0.72"/>')
    # circuit nodes in shell rings
    for ring_r, count in ((112, 6), (158, 6), (200, 12)):
        for i in range(count):
            px, py = polar(470, 590, ring_r, i * (360 / count) + 30)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{5.5 if ring_r < 150 else 4}" fill="#9AFFF0" stroke="#081A34" stroke-width="2"/>')
    # inner core mark: stylized "T" / turtle shield vector
    parts.append('<path d="M 434 572 L 506 572" stroke="#D2FFF8" stroke-width="10" stroke-linecap="round"/>')
    parts.append('<path d="M 470 572 L 470 630" stroke="#D2FFF8" stroke-width="10" stroke-linecap="round"/>')
    parts.append('<circle cx="470" cy="622" r="8" fill="#FFE27A"/>')
    # shell rim highlight / underlight
    parts.append('<path d="M 246 484 C 330 422 442 400 552 422" fill="none" stroke="#9BFFF4" stroke-width="5" opacity="0.38" stroke-linecap="round"/>')
    parts.append('<path d="M 262 748 C 344 792 430 812 512 810" fill="none" stroke="#9B8CFF" stroke-width="4" opacity="0.4" stroke-linecap="round"/>')
    # shell top crest / fins
    parts.append('<path d="M 388 346 L 430 292 L 470 336 L 512 276 L 554 338 L 586 308 L 594 376 Z" fill="url(#neon)" opacity="0.24"/>')
    parts.append('<path d="M 430 292 L 470 336 L 512 276 L 554 338" fill="none" stroke="url(#neon)" stroke-width="4" opacity="0.8"/>')
    parts.append('</g>')

    # Floating AR target hologram (top right) with reticle + label bars
    parts.append('<g opacity="0.96">')
    parts.append('<circle cx="770" cy="300" r="76" fill="#0B2440" opacity="0.72" stroke="url(#neon)" stroke-width="4"/>')
    parts.append('<circle cx="770" cy="300" r="54" fill="none" stroke="url(#neon2)" stroke-width="3" stroke-dasharray="10 8"/>')
    parts.append('<circle cx="770" cy="300" r="14" fill="none" stroke="#B7FFF4" stroke-width="3"/>')
    parts.append('<circle cx="770" cy="300" r="4" fill="#FFE27A"/>')
    for ang in range(0, 360, 90):
        x1, y1 = polar(770, 300, 60, ang)
        x2, y2 = polar(770, 300, 88, ang)
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#9AFFF0" stroke-width="4" stroke-linecap="round"/>')
    # corner brackets
    parts.append('<path d="M 690 236 L 690 220 L 706 220 M 850 236 L 850 220 L 834 220 M 690 364 L 690 380 L 706 380 M 850 364 L 850 380 L 834 380" fill="none" stroke="url(#neon)" stroke-width="4" stroke-linecap="round"/>')
    parts.append('</g>')
    # orbit dot & HUD marks
    parts.append('<circle cx="860" cy="470" r="7" fill="#FFE27A"/>')
    parts.append('<circle cx="188" cy="536" r="5" fill="#6EF7E4" opacity="0.9"/>')
    parts.append('<path d="M 150 860 L 150 882 L 174 882" fill="none" stroke="url(#neon)" stroke-width="5" stroke-linecap="round"/>')
    parts.append('<path d="M 874 860 L 874 882 L 850 882" fill="none" stroke="url(#neon)" stroke-width="5" stroke-linecap="round"/>')
    # outer badge border
    parts.append('<rect x="28" y="28" width="968" height="968" rx="206" fill="none" stroke="url(#ring)" stroke-width="10" opacity="0.95"/>')
    parts.append('<rect x="48" y="48" width="928" height="928" rx="188" fill="none" stroke="#A7F4FF" stroke-width="2" opacity="0.25" stroke-dasharray="2 16"/>')
    parts.append('</svg>')
    return "\n".join(parts)


def render_svg(svg_path: Path, png_path: Path, size: int = 1024) -> None:
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication
    import sys

    app = QApplication.instance() or QApplication(sys.argv[:1])
    renderer = QSvgRenderer(str(svg_path))
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    renderer.render(painter)
    painter.end()
    if not image.save(str(png_path)):
        raise RuntimeError(f"failed to save {png_path}")


def main() -> None:
    avatar_text = make_terrashrine_avatar()
    icon_text = make_aitutorair_icon()
    (OUT / "terrashrine_avatar.svg").write_text(avatar_text, encoding="utf-8")
    (OUT / "aitutorair_icon.svg").write_text(icon_text, encoding="utf-8")
    render_svg(OUT / "terrashrine_avatar.svg", OUT / "terrashrine_avatar_preview.png", 1024)
    render_svg(OUT / "terrashrine_avatar.svg", OUT / "terrashrine_avatar_512.png", 512)
    render_svg(OUT / "aitutorair_icon.svg", OUT / "aitutorair_icon_preview.png", 1024)
    render_svg(OUT / "aitutorair_icon.svg", OUT / "aitutorair_icon_512.png", 512)
    for name in ("terrashrine_avatar.svg", "aitutorair_icon.svg"):
        text = (OUT / name).read_text(encoding="utf-8")
        shape_count = sum(text.count(tag) for tag in ("<path", "<circle", "<rect", "<polygon", "<ellipse", "<line"))
        print(f"{name}: {len(text)} bytes, approx {shape_count} vector primitives")


if __name__ == "__main__":
    main()