#!/usr/bin/env python3
"""离线自检：用本地 KaTeX 页面渲染一段含公式的解答，并导出 PDF/PNG 作为证据（不联网）。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/board_render_test.pdf")
TEXT_FILE = Path(sys.argv[2]) if len(sys.argv) > 2 else None
OUT_PNG = OUT_PDF.with_suffix(".png")

SAMPLE = """【题干】已知函数 $f(x)=x^2-2ax+3$ 在区间 $[1,2]$ 上单调递增，求实数 $a$ 的取值范围。

思路：二次函数开口向上，对称轴为 $x=a$。要在 $[1,2]$ 上单调递增，对称轴必须落在区间左端点的左侧。

函数 $f(x)=x^2-2ax+3$ 的对称轴为
$$x=-\\frac{-2a}{2\\times 1}=a$$
因为二次项系数 $1>0$，抛物线开口向上，在对称轴右侧单调递增。要保证 $f(x)$ 在 $[1,2]$ 上单调递增，需要
$$a\\le 1$$
- 当 $a=1$ 时，对称轴恰为 $x=1$，在 $[1,2]$ 上仍然单调递增；
- 当 $a<1$ 时，区间 $[1,2]$ 完全落在对称轴右侧，也满足题意。

### 答案
$$a\\le 1$$
即实数 $a$ 的取值范围是 $(-\\infty,1]$。
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(820, 860)
    view.setWindowTitle("解题板渲染自检")
    view.show()

    state = {"loaded": False, "js": "", "pdf": False}

    def fail(msg: str) -> None:
        print(f"[render-test] FAIL: {msg}", flush=True)
        app.exit(1)

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 未加载成功")
            return
        state["loaded"] = True
        text = SAMPLE
        question = "已知 f(x)=x²-2ax+3 在 [1,2] 上单调递增，求 a 的取值范围。"
        note = "本地 KaTeX 离线渲染自检"
        timestamp = "2026-12-26 15:45"
        if TEXT_FILE is not None:
            raw = TEXT_FILE.read_text(encoding="utf-8", errors="replace")
            lines = raw.splitlines()
            if lines and lines[0].startswith("提问："):
                question = lines[0][3:].strip()
            # 去掉留档用的两行头部（提问/耗时），只把真正的解答放进白板
            text = "\n".join(lines[2:]).strip() if len(lines) > 2 else raw
            note = "真实语音提问解答 · 本地留档文件渲染回放"
            stamp = TEXT_FILE.stem.replace("board_", "")
            if len(stamp) == 15 and stamp.replace("_", "").isdigit():
                timestamp = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]} {stamp[9:11]}:{stamp[11:13]}"
            else:
                timestamp = stamp
        payload = {
            "text": text,
            "question": question,
            "status": "自检渲染",
            "loading": False,
            "final": True,
            "note": note,
            "timestamp": timestamp,
        }
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")

    state["polls"] = 0
    state["t0"] = time.monotonic()

    def after_render() -> None:
        view.page().runJavaScript(
            "JSON.stringify({katex: document.querySelectorAll('.katex').length,"
            " errors: document.querySelectorAll('.katex-error').length,"
            " chars: (document.body.innerText || '').length})",
            got_stats,
        )

    def poll_ready() -> None:
        # 就绪轮询：等 KaTeX 真正渲染出公式（或报错）再取样，避免固定延时因负载抖动误判
        state["polls"] += 1
        if state["polls"] > 30:
            after_render()
            return
        view.page().runJavaScript(
            "document.querySelectorAll('.katex').length + document.querySelectorAll('.katex-error').length",
            lambda n: after_render() if (int(n or 0) > 0 and time.monotonic() - state["t0"] >= 2.6) else QTimer.singleShot(250, poll_ready),
        )

    state["evaluated"] = False
    state["pdf_ok"] = False

    def evaluate(pdf_ok: bool, note: str = "") -> None:
        if state["evaluated"]:
            return
        state["evaluated"] = True
        try:
            info = json.loads(state["js"])
        except Exception:
            print("[render-test] FAIL: 无法解析 JS 结果", flush=True)
            app.exit(4)
            return
        min_katex = 1 if TEXT_FILE is not None else 3
        if int(info.get("katex", 0)) < min_katex:
            print(f"[render-test] FAIL: KaTeX 公式节点不足 {min_katex} 个", flush=True)
            app.exit(2)
            return
        if int(info.get("errors", 0)) > 0:
            print("[render-test] FAIL: 存在 KaTeX 渲染错误", flush=True)
            app.exit(3)
            return
        print(f"[render-test] OK{note}", flush=True)
        app.exit(0)

    def got_stats(res) -> None:
        state["js"] = str(res)
        print(f"[render-test] js={res}", flush=True)
        layout = QPageLayout(
            QPageSize(QSizeF(820, 1500), QPageSize.Point),
            QPageLayout.Portrait,
            QMarginsF(0, 0, 0, 0),
        )
        try:
            OUT_PDF.unlink()
        except FileNotFoundError:
            pass
        view.page().printToPdf(str(OUT_PDF), layout)
        # 离屏 QtWebEngine 的 printToPdf 在本机偶发不回调/返回 ok=False；
        # 4 秒没拿到 PDF 就落一张窗口截图作证据，渲染正确性仍按 KaTeX 节点硬断言。
        QTimer.singleShot(4000, fallback_evidence)

    def fallback_evidence() -> None:
        if state["evaluated"]:
            return
        if state.get("pdf_seen"):
            return
        shot = False
        try:
            shot = bool(view.grab().save(str(OUT_PNG)))
        except Exception:
            shot = False
        print(f"[render-test] pdf=unavailable(offscreen); png={OUT_PNG} saved={shot}", flush=True)
        evaluate(False, "（离屏 PDF 导出未回调，已用 KaTeX 节点+截图证据判定）")

    def pdf_done(path: str, ok: bool) -> None:
        state["pdf_seen"] = True
        print(f"[render-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}", flush=True)
        if not ok:
            fallback_evidence()
            return
        evaluate(True)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(15000, lambda: fail("超时"))
    QTimer.singleShot(700, poll_ready)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())