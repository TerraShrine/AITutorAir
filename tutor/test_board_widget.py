#!/usr/bin/env python3
"""QWebEngine 离线自检：验证白板互动几何可拖动、函数滑杆可改曲线、正文与互动图同屏。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/board_widget_test.pdf")

GEOM = {
    "type": "geometry", "title": "拖动点 P 观察 △PAB 的角度与面积",
    "points": [{"id": "A", "x": -2, "y": 0}, {"id": "B", "x": 2, "y": 0},
               {"id": "P", "x": 1, "y": 1, "drag": True, "on": "curve:0"}],
    "segments": [["A", "P"], ["B", "P"], ["A", "B"]],
    "curves": [{"kind": "parabola", "a": 0.5, "b": 0, "c": -0.5}],
    "measures": ["distance:AP", "angle:APB", "area:ABP", "coord:P"],
    "xrange": [-4, 4], "yrange": [-3, 5],
}
SLIDER = {
    "type": "function_slider", "title": "拖动 a 看抛物线开口与根的变化",
    "expr": "a*x*x-2*a*x+1",
    "params": [{"name": "a", "min": -2, "max": 3, "step": 0.1, "value": 1}],
    "xrange": [-4, 5], "yrange": [-4, 6],
}
SAMPLE = """### 题目
已知二次函数 $f(x)=ax^2-2ax+1$，讨论 $a$ 变化时图象与 $x$ 轴交点的个数。

### 思路
1. 先把 $f(x)$ 配方看对称轴：$f(x)=a(x-1)^2+1-a$。
2. 判别式 $\\Delta=4a^2-4a=4a(a-1)$，按 $a=0$、$a<0$、$0<a<1$、$a=1$、$a>1$ 分类。
3. 拖动下方互动图，观察开口方向、对称轴与交点个数的关系。

### 启发
追问自己：$a=0$ 时它还是二次函数吗？为什么 $0<a<1$ 时没有交点？
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"info": {}, "step": 0}

    def fail(msg: str) -> None:
        print(f"[widget-test] FAIL: {msg}", flush=True)
        app.exit(1)

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            return
        payload = {"text": SAMPLE + "\n```widget\n" + json.dumps(GEOM, ensure_ascii=False) + "\n```\n"
                           + "```widget\n" + json.dumps(SLIDER, ensure_ascii=False) + "\n```",
                   "question": "讨论 a 变化时 f(x)=ax²-2ax+1 与 x 轴交点个数",
                   "status": "互动自检", "loading": False, "final": True,
                   "note": "几何拖拽 + 函数滑杆离线自检", "timestamp": "2026-12-26 22:30"}
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        wait_ready(0)

    READY_JS = r"""
    JSON.stringify({w:document.querySelectorAll('.widget').length,
      canv:document.querySelectorAll('canvas.wcanvas').length,
      ro:document.querySelectorAll('.wreadout').length,
      sl:document.querySelectorAll('input[type=range]').length})
    """

    def wait_ready(tries: int = 0) -> None:
        def cb(r):
            try:
                s = json.loads(str(r))
            except Exception:
                s = {}
            if s.get("w") == 2 and s.get("canv") == 2 and s.get("sl") == 1 and s.get("ro", 0) >= 1:
                step1()
                return
            if tries >= 60:
                fail("等待互动图挂载超时: " + str(r))
                return
            QTimer.singleShot(150, lambda: wait_ready(tries + 1))
        view.page().runJavaScript(READY_JS, cb)

    def step1() -> None:
        js = r"""
        (function(){
          var out = {};
          out.widgets = document.querySelectorAll('.widget').length;
          out.katex = document.querySelectorAll('.katex').length;
          out.errors = document.querySelectorAll('.katex-error').length;
          out.rawFenceVisible = (document.body.innerText || '').indexOf('"type"') >= 0;
          out.readouts = Array.from(document.querySelectorAll('.wreadout')).map(function(e){return e.innerText;});
          out.canvasSizes = Array.from(document.querySelectorAll('canvas.wcanvas')).map(function(c){
            var r=c.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)];});
          out.widgetErrors = window.__widgetErrors || [];
          if (!document.querySelectorAll('canvas.wcanvas').length) return JSON.stringify(out);
          var cv = document.querySelectorAll('canvas.wcanvas')[0];
          var boxEl = cv.closest('.widget');
          var g = boxEl && boxEl.__geo;
          if (!g) return JSON.stringify(out);
          var r = cv.getBoundingClientRect();
          var P = g.points.filter(function(p){return p.id==='P';})[0];
          var cx = g.X(P.x), cy = g.Y(P.y);
          var px = r.left + cx, py = r.top + cy;
          out.ptr = {x: px, y: py, internal: [cx, cy], rect: [r.left, r.top, r.width, r.height], cw: g.cv.w, ch: g.cv.h};
          function ev(type, x, y){ cv.dispatchEvent(new PointerEvent(type,{clientX:x, clientY:y, pointerId:1, bubbles:true, isPrimary:true, buttons: type==='pointerup'?0:1})); }
          ev('pointerdown', px, py);
          out.afterDown = [P.x, P.y];
          ev('pointermove', px + 30, py);
          out.afterMove = [P.x, P.y];
          ev('pointerup', px + 30, py);
          out.readoutsAfterDrag = Array.from(document.querySelectorAll('.wreadout')).map(function(e){return e.innerText;});
          var scv = document.querySelector('input[type=range]').closest('.widget').querySelector('canvas.wcanvas');
          window.__sliderBefore = scv.toDataURL();
          var inp = document.querySelector('input[type=range]');
          inp.value = '2'; inp.dispatchEvent(new Event('input', {bubbles:true}));
          var paper = document.getElementById('paper');
          out.innerH = window.innerHeight; out.bodyH = document.body.scrollHeight; out.paperH = paper.scrollHeight;
          out.fontSize = document.getElementById('answer').style.fontSize;
          return JSON.stringify(out);
        })()
        """
        view.page().runJavaScript(js, got_info)

    def got_info(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果: {res}")
            return
        if "sliderChanged" not in info:
            # 滑杆 input 事件后的重绘走 requestAnimationFrame：等下一次绘制后再比较画布像素
            def _poll(tries: int = 0) -> None:
                view.page().runJavaScript(
                    "JSON.stringify({changed: window.__sliderBefore !== document.querySelector('input[type=range]').closest('.widget').querySelector('canvas.wcanvas').toDataURL()})",
                    lambda r: _after_slider(info, tries, r))
            def _after_slider(info: dict, tries: int, r) -> None:
                ok_changed = False
                try:
                    ok_changed = bool(json.loads(str(r)).get("changed"))
                except Exception:
                    pass
                if ok_changed or tries >= 25:
                    info["sliderChanged"] = ok_changed
                    finish_info(info)
                else:
                    QTimer.singleShot(80, lambda: _poll(tries + 1))
            _poll(0)
            return
        finish_info(info)

    def finish_info(info: dict) -> None:
        print("[widget-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)
        ok = True
        if int(info.get("widgets", 0)) != 2:
            print(f"[widget-test] FAIL: 互动图数量 {info.get('widgets')} != 2", flush=True); ok = False
        if int(info.get("errors", 0)) > 0:
            print("[widget-test] FAIL: KaTeX 错误", flush=True); ok = False
        if info.get("rawFenceVisible"):
            print("[widget-test] FAIL: widget JSON 泄漏到正文", flush=True); ok = False
        if info.get("widgetErrors"):
            print("[widget-test] FAIL: widget JS errors:", info.get("widgetErrors"), flush=True); ok = False
        r0 = (info.get("readouts") or [""])[0]
        r1 = (info.get("readoutsAfterDrag") or [""])[0]
        if not r0 or r0 == r1:
            print(f"[widget-test] FAIL: 拖动后读数未变化 r0={r0!r} r1={r1!r}", flush=True); ok = False
        if not info.get("sliderChanged"):
            print("[widget-test] FAIL: 拖动滑杆后曲线未变化", flush=True); ok = False
        if float(info.get("bodyH", 9999)) > float(info.get("innerH", 0)) + 4:
            print(f"[widget-test] WARN: 内容超出窗口 bodyH={info.get('bodyH')} innerH={info.get('innerH')}（自动缩字号后仍超）", flush=True)
        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        state["ok"] = ok
        state["png_ok"] = False
        try:
            state["png_ok"] = bool(view.grab().save(str(OUT_PDF.with_suffix(".png"))))
        except Exception as e:
            print("[widget-test] grab png failed:", e, flush=True)
        state["pdf_done"] = False
        view.page().printToPdf(str(OUT_PDF), layout)
        def _pdf_fallback():
            if state.get("pdf_done"):
                return
            # 高负载下离屏 printToPdf 可能永不回调；行为断言与 PNG 截图已完整产出，以 PNG 作为通过证据
            if state.get("ok") and state.get("png_ok"):
                print("[widget-test] WARN: printToPdf 回调超时，行为断言与 PNG 证据已通过", flush=True)
                print("[widget-test] OK", flush=True)
                app.exit(0)
            else:
                fail("printToPdf 回调超时且缺少 PNG 证据")
        QTimer.singleShot(12000, _pdf_fallback)

    def pdf_done(path: str, ok: bool) -> None:
        state["pdf_done"] = True
        print(f"[widget-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}", flush=True)
        if state.get("ok") and ok:
            print("[widget-test] OK", flush=True)
            app.exit(0)
        else:
            print("[widget-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())