#!/usr/bin/env python3
"""QWebEngine 离线自检：化学实验台（chemistry_lab）+ 元素周期表（periodic_table）互动组件。"""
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
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/test_board_chemistry.pdf")

LAB = {
    "type": "chemistry_lab", "title": "浓硫酸稀释实验", "preset": "conc_h2so4",
    "note": "酸入水、沿器壁、缓慢倒、不断搅拌",
}
TABLE = {
    "type": "periodic_table", "title": "元素周期表", "highlight": ["Na", "Cl", "Fe"],
    "note": "点击元素看详情",
}
LAB_FREE = {
    "type": "chemistry_lab", "title": "自由实验台", "preset": "free",
    "note": "从试剂架选试剂加入烧杯",
}
SAMPLE = """### 题目
观察化学实验台与元素周期表互动组件。

### 说明
1. 实验台可滴加试剂、加热、投入金属钠，观察沉淀、气泡、放热等现象。
2. 周期表共 118 种元素，点击任意元素查看中文名、原子量、类别与性质。
"""

STATE = {"ok": True, "step": 0}


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()

    def fail(msg: str) -> None:
        print(f"[chemistry-test] FAIL: {msg}", flush=True)
        STATE["ok"] = False
        app.exit(2)

    def wait_ready(tries: int = 0) -> None:
        """Wait until setBoard has synchronously rendered widgets (avoid fixed-delay races under high load)."""
        def cb(res):
            try:
                n = int(res or 0)
            except Exception:
                n = 0
            if n >= 2 or tries > 500:
                QTimer.singleShot(150, stage1)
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
            "text": SAMPLE + "\n```widget\n" + json.dumps(LAB, ensure_ascii=False) + "\n```\n"
                    + "```widget\n" + json.dumps(TABLE, ensure_ascii=False) + "\n```",
            "question": "化学实验台 + 元素周期表离线自检",
            "status": "化学自检", "loading": False, "final": True,
            "note": "chemistry_lab + periodic_table 离线自检", "timestamp": "2026-12-27 00:20",
        }
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        wait_ready()

    def stage1() -> None:
        js = r"""
        (function(){
          var out = {};
          out.widgets = document.querySelectorAll('.widget').length;
          out.errors = document.querySelectorAll('.katex-error').length;
          out.rawFenceVisible = (document.body.innerText || '').indexOf('"type"') >= 0;
          out.widgetErrors = window.__widgetErrors || [];
          var labs = [], tables = [];
          document.querySelectorAll('.widget').forEach(function(b){
            if (b.__chem) labs.push(b);
            if (b.__ptable) tables.push(b);
          });
          out.labCount = labs.length; out.tableCount = tables.length;
          var lab = labs[0], pt = tables[0];
          if (lab) {
            var ch = lab.__chem;
            out.t0 = ch.temp();
            ch.addReagent("浓硫酸");
            out.t1 = ch.temp();
            // CuSO4 + NaOH 沉淀 + 重置按钮
            ch.setPreset("cu_naoh");
            ch.drop();
            out.cu = ch.state();
            var btns = lab.querySelectorAll('.wreset');
            out.resetText = btns[btns.length - 1].textContent;
            btns[btns.length - 1].click();
            out.afterReset = ch.state();
            // 中和滴定 pH + 滴定管活塞按住连续滴加（保留 neutralization 到 stage1b）
            ch.setPreset("neutralization");
            out.ph = {}; out.col = {};
            [0, 10, 20, 25].forEach(function(v){
              ch.setVolume(v); out.ph[v] = ch.ph(); out.col[v] = ch.color();
            });
            ch.setVolume(0);
            var sc = ch.stopcock();
            var labCv = lab.querySelector('canvas.wcanvas');
            var rr = labCv.getBoundingClientRect();
            var cx = rr.left + sc.cx * rr.width / labCv.clientWidth;
            var cy = rr.top + sc.cy * rr.height / labCv.clientHeight;
            labCv.dispatchEvent(new PointerEvent('pointerdown',
              {clientX: cx, clientY: cy, bubbles: true, pointerId: 1, isPrimary: true}));
            out.stopcockV0 = ch.state().volume;
          }
          if (pt) {
            out.ptElements = pt.__ptable.elements;
            var ptCv = pt.querySelector('canvas.wcanvas');
            out.ptSize = [ptCv.clientWidth, ptCv.clientHeight];
            ["Lr", "Lu", "Og"].forEach(function(sym){
              var r = pt.__ptable.rect(sym);
              out["rect_" + sym] = r;
              out["inBounds_" + sym] = !!(r && r.x >= 0 && r.y >= 0 &&
                r.x + r.w <= ptCv.clientWidth && r.y + r.h <= ptCv.clientHeight);
            });
            pt.__ptable.click("Na");
            out.naDetail = pt.__ptable.detail();
            pt.__ptable.click("Cl");
            out.clSelected = pt.__ptable.selected();
            pt.__ptable.click("Lr");
            out.lrSelected = pt.__ptable.selected();
            out.hl = pt.__ptable.highlighted();
          }
          return JSON.stringify(out);
        })()
        """
        view.page().runJavaScript(js, got_stage1)

    def got_stage1(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果: {res}")
            return
        print("[chemistry-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)

        def check(cond: bool, msg: str) -> None:
            if not cond:
                print(f"[chemistry-test] FAIL: {msg}", flush=True)
                STATE["ok"] = False

        check(int(info.get("widgets", 0)) == 2, f"组件数量 {info.get('widgets')} != 2")
        check(not info.get("widgetErrors"), f"widget 错误: {info.get('widgetErrors')}")
        check(int(info.get("errors", 0)) == 0, "KaTeX 错误 > 0")
        check(not info.get("rawFenceVisible"), "widget JSON 泄漏正文")
        check(int(info.get("labCount", 0)) == 1, "实验台组件数量 != 1")
        check(int(info.get("tableCount", 0)) == 1, "周期表组件数量 != 1")

        # 浓硫酸稀释放热
        check(abs(float(info.get("t0", 20)) - 20) < 1.0, f"初始温度 {info.get('t0')} 不是 20℃")
        check(float(info.get("t1", 0)) > 55, f"加浓硫酸后温度 {info.get('t1')} 未升到 >55℃")

        # 中和滴定 pH
        ph = info.get("ph", {})
        col = info.get("col", {})
        check(abs(float(ph.get("0", -9)) - 1.0) < 0.15, f"V=0 pH={ph.get('0')} 近似 1.0")
        check(abs(float(ph.get("10", -9)) - 1.48) < 0.35, f"V=10 pH={ph.get('10')} 近似 1.3~1.5")
        check(abs(float(ph.get("20", -9)) - 7.0) < 0.1, f"V=20 pH={ph.get('20')} 近似 7")
        check(abs(float(ph.get("25", -9)) - 12.05) < 0.3, f"V=25 pH={ph.get('25')} 近似 12.3")
        check(col.get("0") == "无色", f"V=0 颜色={col.get('0')} 应为无色")
        check(col.get("20") == "浅粉红", f"V=20 颜色={col.get('20')} 应为浅粉红")
        check(col.get("25") == "红色", f"V=25 颜色={col.get('25')} 应为红色")

        # CuSO4 + NaOH 蓝色沉淀
        cu = info.get("cu", {})
        precip = cu.get("precip")
        check(precip is not None and str(precip.get("color", "")).lower() == "#3f8efc",
              f"cu_naoh 未出现蓝色沉淀: {precip}")

        # 重置按钮复位
        ar = info.get("afterReset", {})
        check(float(ar.get("volume", -1)) == 0, f"重置后体积 {ar.get('volume')} 未归零")
        check(ar.get("precip") is None, "重置后沉淀未清空")

        # 周期表
        check(int(info.get("ptElements", 0)) == 118, f"周期表元素数 {info.get('ptElements')} != 118")
        na = info.get("naDetail") or {}
        check(na.get("name") == "钠" and str(na.get("mass")) == "22.99" and int(na.get("z", 0)) == 11,
              f"Na 详情不符: {na}")
        check(info.get("clSelected") == "Cl", f"点击 Cl 后选中 {info.get('clSelected')}")
        check("Na" in (info.get("hl") or []), "highlight 未包含 Na")

        # 周期表镧系/锕系完整可见、Lr 可点选
        for sym in ("Lr", "Lu", "Og"):
            check(bool(info.get(f"inBounds_{sym}")), f"元素 {sym} 格子被裁出画布: {info.get(f'rect_{sym}')}")
        check(info.get("lrSelected") == "Lr", f"点击 Lr 后选中 {info.get('lrSelected')}")

        STATE["stopcockV0"] = float(info.get("stopcockV0", 0))
        QTimer.singleShot(700, stage1b)

    def stage1b() -> None:
        js = r"""
        (function(){
          var labs = [];
          document.querySelectorAll('.widget').forEach(function(b){ if (b.__chem) labs.push(b); });
          var ch = labs[0].__chem;
          var out = { heldVolume: ch.state().volume };
          ch.hold(false);
          return JSON.stringify(out);
        })()
        """
        view.page().runJavaScript(js, got_stage1b)

    def got_stage1b(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果: {res}")
            return
        held = float(info.get("heldVolume", 0))
        check(held > STATE.get("stopcockV0", 0) + 0.05,
              f"按住滴定管活塞后体积未增加: V0={STATE.get('stopcockV0')} held={held}")

        # 第二阶段：free 自由台
        payload = {
            "text": SAMPLE + "\n```widget\n" + json.dumps(LAB_FREE, ensure_ascii=False) + "\n```\n"
                    + "```widget\n" + json.dumps(TABLE, ensure_ascii=False) + "\n```",
            "question": "自由实验台离线自检", "status": "化学自检", "loading": False, "final": True,
            "note": "free 台试剂反应自检", "timestamp": "2026-12-27 00:21",
        }
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        QTimer.singleShot(1800, stage2)

    def stage2() -> None:
        js = r"""
        (function(){
          var out = {};
          var labs = [];
          document.querySelectorAll('.widget').forEach(function(b){ if (b.__chem) labs.push(b); });
          var lab = labs[0];
          if (!lab) return JSON.stringify({labMissing: true});
          var ch = lab.__chem;
          ch.addReagent("CuSO4");
          ch.addReagent("NaOH");
          out.free = ch.state();
          return JSON.stringify(out);
        })()
        """
        view.page().runJavaScript(js, got_stage2)

    def got_stage2(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果: {res}")
            return
        print("[chemistry-test] free=" + json.dumps(info, ensure_ascii=False), flush=True)
        free = info.get("free", {})
        precip = free.get("precip")
        check(precip is not None and str(precip.get("color", "")).lower() == "#3f8efc",
              f"free 台 CuSO4+NaOH 未出现蓝色沉淀: {precip}")
        check("CuSO4" in free.get("added", []) and "NaOH" in free.get("added", []),
              f"free 台试剂未记录: {free.get('added')}")
        check(free.get("solName") and free.get("solName") != "蒸馏水",
              f"free 台溶液标签未随试剂更新: {free.get('solName')}")

        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait,
                             QMarginsF(0, 0, 0, 0))
        view.page().printToPdf(str(OUT_PDF), layout)
        try:
            view.grab().save(str(OUT_PDF.with_suffix(".png")))
        except Exception as e:
            print("[chemistry-test] grab png failed:", e, flush=True)

    def check(cond: bool, msg: str) -> None:
        if not cond:
            print(f"[chemistry-test] FAIL: {msg}", flush=True)
            STATE["ok"] = False

    def pdf_done(path: str, ok: bool) -> None:
        size = OUT_PDF.stat().st_size if OUT_PDF.exists() else 0
        print(f"[chemistry-test] pdf={path} ok={ok} bytes={size}", flush=True)
        if STATE["ok"] and ok:
            print("[chemistry-test] OK", flush=True)
            app.exit(0)
        else:
            print("[chemistry-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
