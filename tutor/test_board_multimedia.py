#!/usr/bin/env python3
"""QWebEngine 离线自检：新增数轴拖点（不等式解集）+ 步骤图（可点选高亮）多媒体组件。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/board_multimedia_test.pdf")

NUMBER_LINE = {
    "type": "number_line", "title": "拖动 x 检验不等式解集",
    "min": -3, "max": 5, "tick": 1,
    "intervals": [[-1, 2], [4, 5]],
    "points": [{"x": 1, "label": "x", "drag": True}],
    "note": "端点实心=可取到",
}
FLOW = {
    "type": "flowchart", "title": "分类讨论三步走",
    "steps": [
        {"title": "第一步：确定开口", "detail": "看二次项系数符号", "formula": "a>0 \\Rightarrow 开口向上"},
        {"title": "第二步：看判别式", "detail": "判断实根个数", "formula": "\\Delta=b^2-4ac"},
        {"title": "第三步：比较端点", "detail": "把区间条件转成函数值", "formula": "f(1)>0"},
    ],
    "highlight": 0,
}
SAMPLE = """### 题目
解不等式 $(x+1)(x-2)\\ge 0$，并结合下方数轴检验点 $x$ 是否在解集内。

### 思路
1. 先找零点 $x=-1,\\ x=2$。
2. 开口向上，所以解集是两根之外：$x\\le -1$ 或 $x\\ge 2$。
3. 拖动数轴上的橙点 $x$，观察读数里的“在/不在解集内”如何随位置变化。

### 方法步骤
- 第一步：因式分解找零点；
- 第二步：画数轴、标区间；
- 第三步：取一个数代回检验。
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"ok": False}

    def fail(msg: str) -> None:
        print(f"[multimedia-test] FAIL: {msg}", flush=True)
        app.exit(1)

    def wait_ready(tries: int = 0) -> None:
        """Wait until setBoard has synchronously rendered widgets (avoid fixed-delay races under high load)."""
        def cb(res):
            try:
                n = int(res or 0)
            except Exception:
                n = 0
            if n >= 2 or tries > 500:
                QTimer.singleShot(150, step1)
            else:
                QTimer.singleShot(100, lambda: wait_ready(tries + 1))
        view.page().runJavaScript(
            "(function(){var b=document.querySelectorAll('.widget');"
            "var k=document.querySelectorAll('.katex').length;"
            "return (b.length>=2 && k>0) ? b.length : 0;})()", cb)

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            return
        payload = {
            "text": SAMPLE + "\n```widget\n" + json.dumps(NUMBER_LINE, ensure_ascii=False) + "\n```\n"
                            + "```widget\n" + json.dumps(FLOW, ensure_ascii=False) + "\n```",
            "question": "解不等式 (x+1)(x-2)≥0 并拖点检验解集",
            "status": "多媒体自检", "loading": False, "final": True,
            "note": "数轴 + 步骤图离线自检", "timestamp": "2026-12-26 23:10",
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
            var cv = canvases[0], box = cv.closest('.widget'), nl = box && box.__numberLine;
            if (nl) {
              var r = cv.getBoundingClientRect();
              function fire(type, x, y){
                cv.dispatchEvent(new PointerEvent(type, {clientX:x, clientY:y, pointerId:1, bubbles:true, isPrimary:true, buttons: type==='pointerup'?0:1}));
              }
              var p = nl.points[0];
              var px = r.left + nl.X(p.x), py = r.top + nl.y();
              out.readout0 = box.querySelector('.wreadout').innerText;
              fire('pointerdown', px, py);
              fire('pointermove', r.left + nl.X(4.5), py);
              fire('pointerup', r.left + nl.X(4.5), py);
              out.pointAfter = p.x;
              out.readout1 = box.querySelector('.wreadout').innerText;
              fire('pointerdown', r.left + nl.X(4.5), py);
              fire('pointermove', r.left + nl.X(3), py);
              fire('pointerup', r.left + nl.X(3), py);
              out.readout2 = box.querySelector('.wreadout').innerText;
            }
          }
          var steps = document.querySelectorAll('.fstep');
          out.stepCount = steps.length;
          if (steps.length > 1) {
            steps[1].click();
            out.activeStep = (document.querySelector('.fstep.active') || {dataset:{}}).dataset.step || '';
            out.flowReadout = document.querySelectorAll('.wreadout')[1] ? document.querySelectorAll('.wreadout')[1].innerText : '';
            out.stepFormulaKatex = steps[1].querySelectorAll('.katex').length;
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
        print("[multimedia-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)
        ok = True
        if int(info.get("widgets", 0)) != 2:
            print(f"[multimedia-test] FAIL: 组件数量 {info.get('widgets')} != 2", flush=True); ok = False
        if int(info.get("errors", 0)) > 0 or info.get("widgetErrors"):
            print("[multimedia-test] FAIL: KaTeX/widget 错误", flush=True); ok = False
        if info.get("rawFenceVisible"):
            print("[multimedia-test] FAIL: widget JSON 泄漏正文", flush=True); ok = False
        if not info.get("readout0") or "在解集内 ✓" not in info.get("readout0", ""):
            print("[multimedia-test] FAIL: 数轴初始读数未判定在解集内", flush=True); ok = False
        if float(info.get("pointAfter", 0)) < 4.4 or "在解集内 ✓" not in info.get("readout1", ""):
            print("[multimedia-test] FAIL: 数轴拖动到 4.5 后未更新为在解集内", flush=True); ok = False
        if "不在解集内 ✗" not in info.get("readout2", ""):
            print("[multimedia-test] FAIL: 数轴拖动到 3 后未更新为不在解集内", flush=True); ok = False
        if info.get("stepCount") != 3 or str(info.get("activeStep")) != "1":
            print("[multimedia-test] FAIL: 步骤图点击未高亮第2步", flush=True); ok = False
        if "第 2 步" not in str(info.get("flowReadout", "")) or int(info.get("stepFormulaKatex", 0)) < 1:
            print("[multimedia-test] FAIL: 步骤图读数或公式渲染不正确", flush=True); ok = False
        if float(info.get("bodyH", 9999)) > float(info.get("innerH", 0)) + 4:
            print(f"[multimedia-test] WARN: 内容超出窗口 bodyH={info.get('bodyH')} innerH={info.get('innerH')}", flush=True)
        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        view.page().printToPdf(str(OUT_PDF), layout)
        state["ok"] = ok
        try:
            view.grab().save(str(OUT_PDF.with_suffix(".png")))
        except Exception as e:
            print("[multimedia-test] grab png failed:", e, flush=True)

    def pdf_done(path: str, ok: bool) -> None:
        print(f"[multimedia-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}", flush=True)
        if state.get("ok") and ok:
            print("[multimedia-test] OK", flush=True)
            app.exit(0)
        else:
            print("[multimedia-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
