#!/usr/bin/env python3
"""QWebEngine 离线自检：geometry3d 3D 组件 + geometry 平面组件辅助线/中点能力。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/test_board_geometry3d.pdf")

G3D = {
    "type": "geometry3d", "title": "正方体 ABCD-A1B1C1D1",
    "points": [
        {"id": "A", "x": 0, "y": 0, "z": 0}, {"id": "B", "x": 1, "y": 0, "z": 0},
        {"id": "C", "x": 1, "y": 1, "z": 0}, {"id": "D", "x": 0, "y": 1, "z": 0},
        {"id": "A1", "x": 0, "y": 0, "z": 1}, {"id": "B1", "x": 1, "y": 0, "z": 1},
        {"id": "C1", "x": 1, "y": 1, "z": 1}, {"id": "D1", "x": 0, "y": 1, "z": 1},
    ],
    "edges": [
        ["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"],
        ["A1", "B1"], ["B1", "C1"], ["C1", "D1"], ["D1", "A1"],
        ["A", "A1"], ["B", "B1"], ["C", "C1"], ["D", "D1"],
        {"a": "D", "b": "A1", "dashed": True},
    ],
    "faces": [["A", "B", "C", "D"], ["A1", "B1", "C1", "D1"],
              ["A", "B", "B1", "A1"], ["B", "C", "C1", "B1"]],
    "measures": ["distance:AB", "angle:A-B-C", "coord:A", "angle:A1-B-A", "distance:A1B", "angle:X-Y-Z"],
    "view": {"yaw": 0.65, "pitch": 0.35, "zoom": 1},
    "note": "拖动旋转 · 滚轮缩放",
}
GEO = {
    "type": "geometry", "title": "拖动 P 观察辅助线与中点",
    "points": [{"id": "A", "x": -2, "y": 0}, {"id": "B", "x": 2, "y": 0},
               {"id": "P", "x": 1, "y": 1, "drag": True}],
    "segments": [["A", "P"], ["B", "P"], ["A", "B"]],
    "aux": [["A", "P"]],
    "measures": ["distance:AP", "angle:APB", "coord:P"],
    "xrange": [-4, 4], "yrange": [-3, 5],
}
SAMPLE = """### 题目
观察正方体中棱 $AB$ 与底面角 $\\angle ABC$，并拖动下方平面图形的点 $P$ 检验辅助线与中点。

### 思路
1. 3D 图按住拖动旋转视角，滚轮缩放，双击或点复位回到初始视角。
2. 平面图先点「连辅助线」再依次点两个点，可画橙色虚线；「中点」自动生成两点中点。
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"ok": False}

    def fail(msg: str) -> None:
        print(f"[geometry3d-test] FAIL: {msg}", flush=True)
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
            "text": SAMPLE + "\n```widget\n" + json.dumps(G3D, ensure_ascii=False) + "\n```\n"
                    + "```widget\n" + json.dumps(GEO, ensure_ascii=False) + "\n```",
            "question": "正方体棱与角 + 平面辅助线中点自检",
            "status": "geometry3d 自检", "loading": False, "final": True,
            "note": "3D 组件 + 平面辅助线离线自检", "timestamp": "2026-12-27 00:30",
        }
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        wait_ready()

    def step1() -> None:
        js = r"""
        (function(){
          var out = {};
          out.widgets = document.querySelectorAll('.widget').length;
          out.errors = document.querySelectorAll('.katex-error').length;
          out.rawFenceVisible = (document.body.innerText || '').indexOf('"type"') >= 0;
          out.widgetErrors = window.__widgetErrors || [];
          var canvases = document.querySelectorAll('canvas.wcanvas');
          out.canvasCount = canvases.length;

          // ---------- 3D geometry3d ----------
          var cv3 = canvases[0], box3 = cv3 && cv3.closest('.widget'), g3 = box3 && box3.__geo3d;
          out.hasGeo3d = !!g3;
          if (g3) {
            out.view0 = { yaw: g3.state.yaw, pitch: g3.state.pitch, zoom: g3.state.zoom };
            function fire3(type, x, y, extra) {
              var opts = Object.assign({ clientX: x, clientY: y, pointerId: 1, bubbles: true,
                isPrimary: true, buttons: type === 'pointerup' ? 0 : 1 }, extra || {});
              cv3.dispatchEvent(new PointerEvent(type, opts));
            }
            var r = cv3.getBoundingClientRect();
            var cx = r.left + r.width / 2, cy = r.top + r.height / 2;
            fire3('pointerdown', cx, cy);
            fire3('pointermove', cx + 80, cy + 40);
            fire3('pointerup', cx + 80, cy + 40);
            out.view1 = { yaw: g3.state.yaw, pitch: g3.state.pitch, zoom: g3.state.zoom };
            cv3.dispatchEvent(new WheelEvent('wheel', { clientX: cx, clientY: cy, deltaY: -120, bubbles: true }));
            out.view2 = { yaw: g3.state.yaw, pitch: g3.state.pitch, zoom: g3.state.zoom };
            var btns = box3.querySelectorAll('.wrow .wreset');
            out.btns3d = Array.prototype.map.call(btns, function(b){return b.textContent;});
            if (btns.length) btns[0].click();
            out.view3 = { yaw: g3.state.yaw, pitch: g3.state.pitch, zoom: g3.state.zoom };
            out.readout3d = box3.querySelector('.wreadout').innerText;
            out.projB = g3.project('B');
            out.posA = g3.pointPos('A');
          }

          // ---------- 2D geometry 辅助线 ----------
          var cv2 = canvases[1], box2 = cv2 && cv2.closest('.widget'), g2 = box2 && box2.__geometry;
          out.hasGeo2d = !!g2;
          if (g2) {
            out.aux0 = g2.auxLines.length;
            out.mid0 = g2.midpoints.length;
            var r2 = cv2.getBoundingClientRect();
            function fire2(type, x, y) {
              cv2.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerId: 1,
                bubbles: true, isPrimary: true, buttons: type === 'pointerup' ? 0 : 1 }));
            }
            var buttons = Array.prototype.slice.call(box2.querySelectorAll('.wrow .wreset'));
            out.buttons = buttons.map(function(b){return b.textContent;});
            function byId(id){ return g2.points.filter(function(p){return p.id===id;})[0]; }
            var A = byId('A'), B = byId('B'), P = byId('P');
            function pt(p){ return { x: r2.left + g2.X(p.x), y: r2.top + g2.Y(p.y) }; }
            var pa = pt(A), pb = pt(B), pp = pt(P);

            var btnAux = buttons.find(function(b){return b.textContent==='连辅助线';});
            var btnMid = buttons.find(function(b){return b.textContent==='中点';});
            var btnClear = buttons.find(function(b){return b.textContent==='清除辅助线';});
            btnAux.click();
            fire2('pointerdown', pa.x, pa.y); fire2('pointerup', pa.x, pa.y);
            fire2('pointerdown', pb.x, pb.y); fire2('pointerup', pb.x, pb.y);
            out.aux1 = g2.auxLines.length;
            out.readoutAux = box2.querySelector('.wreadout').innerText;

            btnMid.click();
            fire2('pointerdown', pa.x, pa.y); fire2('pointerup', pa.x, pa.y);
            fire2('pointerdown', pp.x, pp.y); fire2('pointerup', pp.x, pp.y);
            out.mid1 = g2.midpoints.length;
            out.readoutMid = box2.querySelector('.wreadout').innerText;
            btnMid.click(); // 退出选点模式，再拖动原点

            var Pbefore = [P.x, P.y];
            fire2('pointerdown', pp.x, pp.y);
            fire2('pointermove', r2.left + g2.X(P.x) + 60, r2.top + g2.Y(P.y));
            fire2('pointerup', r2.left + g2.X(P.x) + 60, r2.top + g2.Y(P.y));
            out.Pafter = [P.x, P.y];
            out.Pbefore = Pbefore;
            out.auxAfter = g2.auxLines.map(function(l){return {a:l.a, b:l.b};});
            out.readout2 = box2.querySelector('.wreadout').innerText;

            btnClear.click();
            out.aux2 = g2.auxLines.length;
            out.mid2 = g2.midpoints.length;
          }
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
        print("[geometry3d-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)
        ok = True

        def check(cond: bool, msg: str) -> None:
            nonlocal ok
            if not cond:
                print(f"[geometry3d-test] FAIL: {msg}", flush=True)
                ok = False

        check(int(info.get("widgets", 0)) == 2, f"组件数量 {info.get('widgets')} != 2")
        check(int(info.get("canvasCount", 0)) == 2, f"画布数量 {info.get('canvasCount')} != 2")
        check(int(info.get("errors", 0)) == 0, "KaTeX 错误")
        check(not info.get("widgetErrors"), f"widget JS 错误: {info.get('widgetErrors')}")
        check(not info.get("rawFenceVisible"), "widget JSON 泄漏到正文")

        check(bool(info.get("hasGeo3d")), "缺少 __geo3d 测试钩子")
        check(bool(info.get("hasGeo2d")), "缺少 __geometry 测试钩子")

        v0, v1, v2, v3 = info.get("view0"), info.get("view1"), info.get("view2"), info.get("view3")
        if v0 and v1:
            check(abs(v1["yaw"] - v0["yaw"]) > 1e-6 or abs(v1["pitch"] - v0["pitch"]) > 1e-6,
                  "拖动后 yaw/pitch 未变化")
        if v0 and v2:
            check(abs(v2["zoom"] - v0["zoom"]) > 1e-6, "滚轮后 zoom 未变化")
        if v0 and v3:
            check(abs(v3["yaw"] - v0["yaw"]) < 1e-6 and abs(v3["pitch"] - v0["pitch"]) < 1e-6
                  and abs(v3["zoom"] - v0["zoom"]) < 1e-6, "复位后视角未恢复")
        ro3 = info.get("readout3d", "")
        check("|AB|" in ro3, "3D 读数缺少距离 |AB|")
        check("∠" in ro3, "3D 读数缺少角度 ∠")
        check("坐标" in ro3, "3D 读数缺少坐标")
        check("∠A1BA = 45.0°" in ro3, f"3D 角度 A1-B-A 解析/计算不正确: {ro3!r}")
        check("|A1B| = 1.41" in ro3, f"3D 距离 A1B 解析/计算不正确: {ro3!r}")
        check("∠XYZ" not in ro3, f"解析不出的点不应输出角度: {ro3!r}")
        pa = info.get("projB")
        check(pa and isinstance(pa.get("x"), (int, float)), "project(B) 未返回屏幕坐标")
        posA = info.get("posA")
        check(posA and abs(posA["x"]) < 1e-9 and abs(posA["y"]) < 1e-9 and abs(posA["z"]) < 1e-9,
              "pointPos(A) 坐标不正确")

        check(info.get("aux1", 0) == info.get("aux0", 0) + 1, "连辅助线后 auxLines 未增加 1")
        check("辅助线" in info.get("readoutAux", ""), "辅助线读数未出现“辅助线”")
        check(info.get("mid1", 0) == 1, "中点生成失败（midpoints != 1）")
        check("M1" in info.get("readoutMid", ""), "中点读数未出现 M1")
        pb, pa2 = info.get("Pbefore"), info.get("Pafter")
        check(pb and pa2 and (abs(pb[0] - pa2[0]) > 1e-6 or abs(pb[1] - pa2[1]) > 1e-6),
              "拖动 P 后坐标未变化")
        check(len(info.get("auxAfter", [])) == info.get("aux1", 0), "拖动后辅助线丢失")
        check(info.get("aux2") == 0 and info.get("mid2") == 0, "清除辅助线后未清空")

        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait,
                             QMarginsF(0, 0, 0, 0))
        view.page().printToPdf(str(OUT_PDF), layout)
        state["ok"] = ok
        try:
            view.grab().save(str(OUT_PDF.with_suffix(".png")))
        except Exception as e:
            print("[geometry3d-test] grab png failed:", e, flush=True)

    def pdf_done(path: str, ok: bool) -> None:
        print(f"[geometry3d-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}",
              flush=True)
        if state.get("ok") and ok:
            print("[geometry3d-test] OK", flush=True)
            app.exit(0)
        else:
            print("[geometry3d-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
