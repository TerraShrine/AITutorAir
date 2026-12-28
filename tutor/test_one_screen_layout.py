#!/usr/bin/env python3
"""r9 I1「一面显示」布局离线自检。

验证：短内容保持 normal；长内容在 2400×1080 与 1920×1000 下自动进入 compact/tight（宽屏再加两栏 cols2），
使 scrollHeight 明显收敛、尽量一屏看完核心思路与互动区；内容少时不会误压缩。
运行：QT_QPA_PLATFORM=offscreen .venv/bin/python tutor/test_one_screen_layout.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
HTML = HERE / "board.html"

_LONG_BLOCK = """### 题目
已知函数 f(x)=2sin(2x+π/3)，求它的振幅、周期、相位与单调递增区间。

### 思路
1. 先把题面拆成三个参数：由 f(x)=A sin(ωx+φ) 读得 A=2、ω=2、φ=π/3。
2. 周期 T=2π/ω=π；振幅 A=2；初相为 π/3。
3. 求单调递增区间：令 -π/2+2kπ ≤ 2x+π/3 ≤ π/2+2kπ，解得 -5π/12+kπ ≤ x ≤ π/12+kπ。
4. 验证端点：代入 x=-5π/12，得 sin=-1，为最小值点，说明区间开闭正确。
5. 换一个方法检查：先写出 g(x)=2sin(2x)，再左移 π/6，与 φ=π/3 一致。
6. 最后把结果代回原式检查 x=π/12 处取最大值 2，符合预期。

"""
LONG_TEXT = ("【题干】已知函数 f(x)=2sin(2x+π/3)，求它的振幅、周期、相位与单调递增区间。\n\n"
             + "".join(_LONG_BLOCK for _ in range(4))
             + "### 下一步\n拖动下方单位圆，观察角度变化时 sin 值如何对应到图像上的点；再调相位滑块看整体左右平移。\n\n"
             + "```widget\n" + json.dumps({"type": "unit_circle", "title": "单位圆与正弦曲线联动"}, ensure_ascii=False) + "\n```\n")

SHORT_TEXT = "### 提示\n先看振幅和周期，再算相位。"


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(2400, 1080)
    view.show()

    out: dict = {}

    def after_load(ok: bool) -> None:
        out["loaded"] = bool(ok)
        # 1) 短内容：不应被压缩，正常放大字号
        view.page().runJavaScript(
            "window.setBoard(" + json.dumps({"text": SHORT_TEXT, "final": True,
                                             "note": "短内容自检"}, ensure_ascii=False) + ");")
        QTimer.singleShot(900, check_short)

    def check_short() -> None:
        js = ("JSON.stringify({s: window.__oneScreen || null, cls: document.getElementById('answer').className,"
              "fs: document.getElementById('answer').style.fontSize})")
        view.page().runJavaScript(js, lambda r: on_short(json.loads(r)))

    def on_short(info: dict) -> None:
        out["short"] = info
        # 2) 长内容：先看 2400×1080，再改 1920×1000
        view.page().runJavaScript(
            "window.setBoard(" + json.dumps({"text": LONG_TEXT, "final": True,
                                             "note": "长内容一面显示自检"}, ensure_ascii=False) + ");")
        QTimer.singleShot(1600, lambda: read_long("wide_2400x1080", lambda: resize_mid()))

    def resize_mid() -> None:
        view.resize(1920, 1000)
        QTimer.singleShot(1300, lambda: read_long("mid_1920x1000", finish))

    def read_long(name: str, nxt) -> None:
        js = ("JSON.stringify({s: window.__oneScreen || null, cls: document.getElementById('answer').className,"
              "fs: document.getElementById('answer').style.fontSize,"
              "widgets: document.querySelectorAll('.widget').length,"
              "qblockW: (document.querySelector('.qblock')||{getBoundingClientRect:function(){return {width:0}}}).getBoundingClientRect().width,"
              "scrollW: document.getElementById('scroll').clientWidth,"
              "errs: window.__widgetErrors || []})")
        view.page().runJavaScript(js, lambda r: (out.__setitem__(name, json.loads(r)), nxt()))

    def finish() -> None:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        fails = []
        if not out.get("loaded"):
            fails.append("board.html 未加载")
        sh = out.get("short") or {}
        s_short = sh.get("s") or {}
        if s_short.get("level") != "normal" or not s_short.get("fits"):
            fails.append(f"短内容应为 normal 且 fits，实际 {s_short}")
        if "compact" in str(sh.get("cls")) or "tight" in str(sh.get("cls")):
            fails.append(f"短内容不应被压缩：{sh.get('cls')}")
        for name in ("wide_2400x1080", "mid_1920x1000"):
            info = out.get(name) or {}
            s = info.get("s") or {}
            if s.get("level") not in ("compact", "tight", "tight+cols2"):
                fails.append(f"{name}: 长内容未触发压缩，level={s.get('level')}")
            qw, sw = info.get("qblockW") or 0, info.get("scrollW") or 1
            if qw and qw < sw * 0.75:
                fails.append(f"{name}: 两栏时题干块未通栏（qblock {qw:.0f} < 75% scroll {sw}），会被切栏")
            if name == "wide_2400x1080" and s.get("cols") != 2:
                fails.append(f"{name}: 宽屏应进入两栏，实际 cols={s.get('cols')} level={s.get('level')}")
            over_ratio = (s.get("scrollHeight") or 0) / max(1, s.get("clientHeight") or 1)
            if over_ratio > 1.35:
                fails.append(f"{name}: 压缩后仍远超一屏（scroll/client={over_ratio:.2f}）")
            if info.get("widgets") != 1:
                fails.append(f"{name}: 互动图未正常挂载 widgets={info.get('widgets')}")
            if info.get("errs"):
                fails.append(f"{name}: JS 错误 {info.get('errs')}")
            if info.get("cls", "").find("tight") < 0:
                fails.append(f"{name}: 长内容 class 未含 tight：{info.get('cls')}")
        if fails:
            print("FAIL\n- " + "\n- ".join(fails))
            app.exit(1)
        else:
            print("PASS 一面显示布局：短内容 normal，长内容 compact→tight→两栏，全程无 JS 错误")
            app.exit(0)

    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HTML)))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())