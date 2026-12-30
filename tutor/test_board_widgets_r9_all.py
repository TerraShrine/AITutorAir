#!/usr/bin/env python3
"""r9 白板全量 widget 注册/挂载自检（离线 QWebEngine）。

校验：
- board.html 里 29 个 widgets/*.js 全部加载，SkydiveWidgets.order == 29 个可注册类型（4 原有扩展 + 23 r9 新增 + quiz_card + livebook）；
  另有 5 个内置类型（geometry/function_slider/function_graph/number_line/flowchart）内联在 board.html；
  合计 34 种（r10 增加 quiz_card，r13 增加 livebook），与 board.html 的 WIDGET_TYPES 白名单、board.py 的 WIDGET_TYPES 三方一致；
- 23 个新类型逐个通过常规 ```widget 代码块链路（extractWidgets → 白名单 → 工厂挂载）渲染成 1 个 widget，
  无 window.__widgetErrors、无控制台 JS 错误；
- 页面内无外部 http(s) script/link / CDN（离线审计）。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent

BUILTIN = ["geometry", "function_slider", "function_graph", "number_line", "flowchart"]
NEW_WIDGETS = [
    "unit_circle", "sequence_board", "dist_histogram", "scatter_regression",
    "vector_board", "complex_plane", "feasible_region", "venn_diagram",
    "mechanics_slope", "projectile", "optics_ray", "wave", "collision",
    "atom_structure", "equilibrium", "electrochem", "titration_curve",
    "poetry_timeline", "classical_word", "literary_tags", "tense_switch",
    "word_root", "roleplay_dialog", "quiz_card", "livebook",
]
EXT_OLD = ["geometry3d", "circuit", "chemistry_lab", "periodic_table"]

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])

    # ---- 静态：三方白名单一致 + 离线审计 ----
    html = (HERE / "board.html").read_text(encoding="utf-8")
    m = re.search(r"var WIDGET_TYPES = \[(.*?)\];", html, re.S)
    html_types = re.findall(r'"([a-z_0-9]+)"', m.group(1)) if m else []
    check(len(html_types) == 34, f"board.html WIDGET_TYPES = 34（实际 {len(html_types)}）")
    src_py = (HERE / "board.py").read_text(encoding="utf-8")
    m2 = re.search(r"WIDGET_TYPES: tuple\[str, \.\.\.\] = \((.*?)\n\)", src_py, re.S)
    py_types = re.findall(r'"([a-z_0-9]+)"', m2.group(1)) if m2 else []
    check(len(py_types) == 34 and set(py_types) == set(html_types), f"board.py 与 board.html 白名单一致（{len(py_types)}）")
    check(all(t in html_types for t in BUILTIN + EXT_OLD + NEW_WIDGETS), "34 种类型 = 5 内置 + 4 原有扩展 + 25 新增（含 quiz_card / livebook）")
    head = html.split("<style>")[0].replace("http://www.w3.org", "")
    check("http://" not in head and "https://" not in head, "头部脚本区无外部 http(s) 地址")
    check("cdn." not in html.lower() and "unpkg" not in html.lower() and "jsdelivr" not in html.lower(), "board.html 无 CDN 引用")

    view = QWebEngineView()
    view.resize(980, 900)
    js_errors: list[str] = []
    view.page().javaScriptConsoleMessage = lambda level, msg, line, src: (  # type: ignore[method-assign]
        js_errors.append(f"{msg} @{src}:{line}") if int(level) >= 2 and msg else None)

    st: dict = {"ready": False, "order": [], "mount_idx": -1, "mount_res": [], "loaded": False}

    def _js(code: str, cb) -> None:  # noqa: ANN001
        view.page().runJavaScript(code, cb)

    def _on_load(ok: bool) -> None:
        if not ok:
            check(False, "board.html 加载成功")
            app.quit()
            return
        st["loaded"] = True
        QTimer.singleShot(600, _probe)

    def _probe() -> None:
        def _cb(res) -> None:  # noqa: ANN001
            try:
                st["order"] = (json.loads(res) if isinstance(res, str) else {}).get("order") or []
            except Exception:
                st["order"] = []
            st["ready"] = True
        _js("JSON.stringify({order: (window.SkydiveWidgets && window.SkydiveWidgets.order) || []})", _cb)

    def _mount_next() -> None:
        i = st["mount_idx"] + 1
        st["mount_idx"] = i
        if i >= len(NEW_WIDGETS):
            app.quit()
            return
        t = NEW_WIDGETS[i]
        payload = {"text": "```widget\n" + json.dumps({"type": t}) + "\n```", "final": True, "timestamp": "", "question": ""}
        _js("window.setBoard(" + json.dumps(payload, ensure_ascii=True) + ");", lambda *_: None)
        QTimer.singleShot(350, _check_cur)

    def _check_cur() -> None:
        i = st["mount_idx"]
        t = NEW_WIDGETS[i]
        js = ("(function(){var a=document.getElementById('answer')||{};"
              "return JSON.stringify({w:document.querySelectorAll('.widget').length,"
              "e:(window.__widgetErrors||[]).slice()});})()")
        def _cb(res) -> None:  # noqa: ANN001
            try:
                out = json.loads(res) if isinstance(res, str) else {}
            except Exception:
                out = {}
            errs = out.get("e") or []
            ok = int(out.get("w") or 0) >= 1 and not errs
            st["mount_res"].append((t, ok, int(out.get("w") or 0), errs[:1]))
            QTimer.singleShot(30, _mount_next)
        _js(js, _cb)

    view.loadFinished.connect(_on_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    view.show()

    t0 = time.time()

    def _poll() -> None:
        if st["ready"]:
            order = st["order"]
            check(len(order) == 29, f"SkydiveWidgets.order == 29 个扩展类型（实际 {len(order)}）")
            check(all(t in order for t in EXT_OLD + NEW_WIDGETS), "4 原有扩展 + 25 新增全部注册成功")
            check(len(set(order)) == len(order), "注册类型无重复")
            QTimer.singleShot(200, _mount_next)
            return
        if time.time() - t0 > 150:
            check(False, "board.html 探测超时")
            app.quit()
            return
        QTimer.singleShot(100, _poll)

    QTimer.singleShot(300, _poll)
    app.exec()

    res = st["mount_res"]
    bad = [(t, w, e) for (t, ok, w, e) in res if not ok]
    check(len(res) == len(NEW_WIDGETS), f"逐个挂载完成 {len(res)}/{len(NEW_WIDGETS)}")
    check(not bad, f"25 个新 widget 全部经 setBoard 常规链路渲染成功（失败 {bad[:3]}）")
    check(not js_errors, f"无 JS 控制台错误（{js_errors[:2]}）")

    passed = sum(1 for ok, _ in results if ok)
    print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())