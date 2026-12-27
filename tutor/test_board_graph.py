#!/usr/bin/env python3
"""QWebEngine 离线自检：函数图像组件 function_graph（任意函数曲线/拖点/缩放/复位/一屏）。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# offscreen 模式下 WebEngine 的 GPU 合成会让 canvas.getImageData 在首帧读到旧缓冲（曲线像素=0，属读回时序问题，
# 实际绘制与 PDF 正常）。测试进程在导入 Qt 前默认关掉 GPU，保证像素断言稳定可复现。
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/board_graph_test.pdf")

GRAPH = {
    "type": "function_graph",
    "title": "函数图像 y=1+2^(x-1)",
    "functions": [{"expr": "1+2^(x-1)", "label": "y=1+2^(x-1)", "color": "#2f6bff"}],
    "points": [{"x": 1, "label": "(1,2)", "drag": True}],
    "lines": [{"y": 1, "label": "渐近线 y=1"}],
    "xrange": [-2, 5],
    "yrange": [-1, 8],
    "note": "指数曲线越往右越陡",
}
SAMPLE = """### 题目
已知函数 $f(x)=1+2^{x-1}$，画出它的图像并观察变化趋势。

### 思路
这是把 $y=2^x$ 向右平移 $1$ 个单位、再向上平移 $1$ 个单位得到的指数型曲线：过点 $(1,2)$，水平渐近线为 $y=1$，越往右越陡。

### 启发
拖动曲线上的橙点，看横坐标每增加 $1$，纵坐标怎样变化；再想一想：如果把 $2^{x-1}$ 换成 $2^{x+1}$，图像会往哪边移？
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"ok": False}

    def fail(msg: str) -> None:
        print(f"[graph-test] FAIL: {msg}", flush=True)
        app.exit(1)

    def wait_ready(tries: int = 0) -> None:
        """Wait until setBoard has synchronously rendered widgets (avoid fixed-delay races under high load)."""
        def cb(res):
            try:
                n = int(res or 0)
            except Exception:
                n = 0
            if n >= 1 or tries > 500:
                QTimer.singleShot(150, step1)
            else:
                QTimer.singleShot(100, lambda: wait_ready(tries + 1))
        view.page().runJavaScript(
            "(function(){var b=document.querySelectorAll('.widget');"
            "var k=document.querySelectorAll('.katex').length;"
            "return (b.length>=1 && k>0) ? b.length : 0;})()", cb)

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            return
        payload = {
            "text": SAMPLE + "\n```widget\n" + json.dumps(GRAPH, ensure_ascii=False) + "\n```\n",
            "question": "我要你画一个函数图给我看 y=1+2^(x-1)",
            "status": "函数图自检", "loading": False, "final": True,
            "note": "function_graph 离线自检", "timestamp": "2026-12-26 23:20",
        }
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        wait_ready()

    def step1() -> None:
        js = r"""
        (function(){
          var out = {};
          out.widgets = document.querySelectorAll('.widget').length;
          out.katex = document.querySelectorAll('.katex').length;
          out.errors = document.querySelectorAll('.katex-error').length;
          out.rawFenceVisible = (document.body.innerText || '').indexOf('"type"') >= 0;
          out.widgetErrors = window.__widgetErrors || [];
          var canvases = document.querySelectorAll('canvas.wcanvas');
          out.canvasCount = canvases.length;
          if (canvases.length) {
            var cv = canvases[0], box = cv.closest('.widget'), g = box && box.__graph;
            if (g) {
              out.fns = g.fns.length;
              out.f0_0 = g.evalAt(0, 0);
              out.f0_1 = g.evalAt(0, 1);
              out.f0_2 = g.evalAt(0, 2);
              out.f0_3 = g.evalAt(0, 3);
              function coloredPixels() {
                var c = cv.getContext('2d');
                var d = c.getImageData(0, 0, cv.width, cv.height).data;
                var blue = 0, orange = 0, dark = 0;
                for (var i = 0; i < d.length; i += 16) {
                  var r = d[i], gg = d[i+1], b = d[i+2];
                  if (b > 150 && r < 110 && gg < 150) blue++;
                  if (r > 200 && gg > 100 && gg < 190 && b < 90) orange++;
                  if (r < 130 && gg < 140 && b < 190) dark++;
                }
                return {blue: blue, orange: orange, dark: dark};
              }
              out.pix0 = coloredPixels();
              var r = cv.getBoundingClientRect();
              var p = g.pts[0];
              out.readout0 = box.querySelector('.wreadout').innerText;
              function fire(type, x, y){
                cv.dispatchEvent(new PointerEvent(type, {clientX:x, clientY:y, pointerId:1, bubbles:true, isPrimary:true, buttons: type==='pointerup'?0:1}));
              }
              var px = r.left + g.X(p.x), py = r.top + g.Y(p.y);
              fire('pointerdown', px, py);
              fire('pointermove', r.left + g.X(3), r.top + g.Y(g.evalAt(0, 3)));
              fire('pointerup', r.left + g.X(3), r.top + g.Y(g.evalAt(0, 3)));
              out.pointAfterX = p.x; out.pointAfterY = p.y;
              out.readout1 = box.querySelector('.wreadout').innerText;
              var v0 = g.view(); out.span0 = v0.xmax - v0.xmin;
              var cxp = r.left + g.X(1), cyp = r.top + g.Y(2);
              cv.dispatchEvent(new WheelEvent('wheel', {clientX:cxp, clientY:cyp, deltaY:-100, bubbles:true, cancelable:true}));
              var v1 = g.view(); out.span1 = v1.xmax - v1.xmin;
              cv.dispatchEvent(new WheelEvent('wheel', {clientX:cxp, clientY:cyp, deltaY:-100, bubbles:true, cancelable:true}));
              var v2 = g.view(); out.span2 = v2.xmax - v2.xmin;
              var btn = box.querySelector('.wreset'); btn.click();
              var v3 = g.view(); out.spanAfterReset = v3.xmax - v3.xmin;
              out.pointResetX = p.x; out.pointResetY = p.y;
              out.pixAfter = coloredPixels();
            }
          }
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
        print("[graph-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)
        ok = True
        if int(info.get("widgets", 0)) != 1:
            print(f"[graph-test] FAIL: 组件数量 {info.get('widgets')} != 1", flush=True); ok = False
        if int(info.get("errors", 0)) > 0 or info.get("widgetErrors"):
            print("[graph-test] FAIL: KaTeX/widget 错误", flush=True); ok = False
        if info.get("rawFenceVisible"):
            print("[graph-test] FAIL: widget JSON 泄漏正文", flush=True); ok = False
        if int(info.get("fns", 0)) != 1:
            print("[graph-test] FAIL: 曲线未解析", flush=True); ok = False
        for k, want in (("f0_0", 1.5), ("f0_1", 2.0), ("f0_2", 3.0), ("f0_3", 5.0)):
            if abs(float(info.get(k, -999)) - want) > 1e-6:
                print(f"[graph-test] FAIL: {k}={info.get(k)} != {want}", flush=True); ok = False
        pix0 = info.get("pix0") or {}
        if int(pix0.get("blue", 0)) < 100 or int(pix0.get("orange", 0)) < 15:
            print(f"[graph-test] FAIL: 画布上曲线/坐标轴像素过少 {pix0}", flush=True); ok = False
        if "可拖动" not in str(info.get("readout0", "")):
            print("[graph-test] FAIL: 读数未显示可拖动点坐标", flush=True); ok = False
        if abs(float(info.get("pointAfterX", 0)) - 3.0) > 0.35 or abs(float(info.get("pointAfterY", 0)) - 5.0) > 0.6:
            print(f"[graph-test] FAIL: 拖点未沿曲线移动 ({info.get('pointAfterX')},{info.get('pointAfterY')})", flush=True); ok = False
        if "(3, 5)" not in str(info.get("readout1", "")):
            print(f"[graph-test] FAIL: 拖点后读数应显示 (3, 5)，实际: {info.get('readout1')}", flush=True); ok = False
        if not (float(info.get("span1", 99)) < float(info.get("span0", 0)) and float(info.get("span2", 99)) < float(info.get("span1", 0))):
            print("[graph-test] FAIL: 滚轮放大未生效", flush=True); ok = False
        if abs(float(info.get("spanAfterReset", 0)) - float(info.get("span0", 0))) > 1e-6 or abs(float(info.get("pointResetX", 0)) - 1.0) > 1e-6:
            print("[graph-test] FAIL: 复位未恢复视图/点", flush=True); ok = False
        if float(info.get("bodyH", 9999)) > float(info.get("innerH", 0)) + 4:
            print(f"[graph-test] WARN: 内容超出窗口 bodyH={info.get('bodyH')} innerH={info.get('innerH')}", flush=True)
        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        view.page().printToPdf(str(OUT_PDF), layout)
        state["ok"] = ok
        try:
            view.grab().save(str(OUT_PDF.with_suffix(".png")))
        except Exception as e:
            print("[graph-test] grab png failed:", e, flush=True)

    def pdf_done(path: str, ok: bool) -> None:
        print(f"[graph-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}", flush=True)
        if state.get("ok") and ok:
            print("[graph-test] OK", flush=True)
            app.exit(0)
        else:
            print("[graph-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
