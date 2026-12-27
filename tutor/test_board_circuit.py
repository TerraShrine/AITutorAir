#!/usr/bin/env python3
"""QWebEngine 离线自检：电路互动组件 circuit（电池/电阻/变阻器/灯泡/开关/电流表/电压表）。
验算闭合电路欧姆定律、串联/并联、灯泡非线性工作点、滑片拖动与开关点击实时读数。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# offscreen 下关闭 GPU 合成，保证 canvas 内容能进 getImageData / PDF
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QMarginsF, QSizeF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
OUT_PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/test_board_circuit.pdf")

MEASURE_R = {
    "type": "circuit", "title": "伏安法测电阻", "preset": "measure_R",
    "emf": 3, "r": 0.5, "Rx": 5, "Rmax": 20, "ratio": 0.5,
    "note": "电流表外接，电压表并联在 Rx 两端",
}
MEASURE_EMF = {
    "type": "circuit", "title": "测电源电动势和内阻", "preset": "measure_emf_r",
    "emf": 3, "r": 0.5, "Rmax": 20, "ratio": 0.5,
    "note": "U = E − I·r",
}
SAMPLE = """### 题目
用伏安法测定值电阻，并观察电源路端电压随电流的变化。

### 思路
1. 闭合开关，读出电流表 I 与电压表 U，由 R=U/I 算出电阻。
2. 拖动滑动变阻器滑片，观察电流、电压如何随之改变。
3. 断开开关，看两表读数是否归零。

### 启发
点击开关图形可通断电路；拖动滑片（或下方滑杆）改变 R₀。
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"ok": False}

    def fail(msg: str) -> None:
        print(f"[circuit-test] FAIL: {msg}", flush=True)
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
            "text": SAMPLE + "\n```widget\n" + json.dumps(MEASURE_R, ensure_ascii=False) + "\n```\n"
                            + "```widget\n" + json.dumps(MEASURE_EMF, ensure_ascii=False) + "\n```",
            "question": "画一个伏安法测电阻的电路并可拖动滑片",
            "status": "电路组件自检", "loading": False, "final": True,
            "note": "circuit 离线自检", "timestamp": "2026-12-27 00:30",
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
          var boxes = Array.prototype.slice.call(document.querySelectorAll('.widget'));
          out.boxes = boxes.length;
          var hooks = boxes.map(function(b){ return b.__circuit || null; });
          out.hookCount = hooks.filter(Boolean).length;

          function rd(h){ return h ? h.readings() : null; }
          function st(h){ return h ? h.state() : null; }

          // ---- box0: measure_R ----
          var h0 = hooks[0], h1 = hooks[1];
          out.r0_init = rd(h0); out.s0_init = st(h0);
          h0.setRatio(0); out.r0_ratio0 = rd(h0);
          h0.setRatio(1); out.r0_ratio1 = rd(h0);
          h0.setRatio(0.5); out.r0_back = rd(h0);

          // ---- box1: measure_emf_r ----
          out.r1_init = rd(h1); out.s1_init = st(h1);
          h1.setRatio(1); out.r1_ratio1 = rd(h1);
          h1.setRatio(0.5); out.r1_back = rd(h1);

          // ---- 模拟指针：点击 box0 开关图形（150,58）----
          var cv0 = boxes[0].querySelector('canvas.wcanvas');
          var r = cv0.getBoundingClientRect();
          function fire(cv, type, x, y){
            cv.dispatchEvent(new PointerEvent(type, {clientX:x, clientY:y, pointerId:1, bubbles:true, isPrimary:true, buttons: type==='pointerup'?0:1}));
          }
          fire(cv0, 'pointerdown', r.left+150, r.top+58);
          fire(cv0, 'pointerup',   r.left+150, r.top+58);
          out.s0_afterClick = st(h0);
          out.r0_open = rd(h0);
          fire(cv0, 'pointerdown', r.left+150, r.top+58);
          fire(cv0, 'pointerup',   r.left+150, r.top+58);
          out.s0_afterClick2 = st(h0);
          out.r0_closed = rd(h0);

          // ---- 模拟指针：拖动滑片到最右端（ratio→1）----
          fire(cv0, 'pointerdown', r.left+360, r.top+58);
          fire(cv0, 'pointermove', r.left+385, r.top+58);
          fire(cv0, 'pointerup',   r.left+385, r.top+58);
          out.s0_drag = st(h0);
          out.r0_drag = rd(h0);

          // ---- 复位按钮 ----
          var resetBtn = Array.prototype.slice.call(boxes[0].querySelectorAll('.wreset'))
            .find(function(b){ return b.textContent.trim() === '复位'; });
          resetBtn.click();
          out.s0_reset = st(h0);
          out.r0_reset = rd(h0);

          // ---- box0 切到 lamp_vi：P=U·I，亮度随 ratio 单调 ----
          h0.setPreset('lamp_vi', {});
          out.r_lamp_05 = rd(h0);
          h0.setRatio(0); out.r_lamp_0 = rd(h0);

          // ---- box1 轮询五个 preset，确认可切换且读数有限 ----
          out.presets = {};
          ['measure_R','measure_emf_r','lamp_vi','series','parallel'].forEach(function(p){
            h1.setPreset(p, {});
            var x = rd(h1);
            out.presets[p] = { I: x.I, U: x.U, finite: isFinite(x.I) && isFinite(x.U) };
          });

          var paper = document.getElementById('paper');
          out.innerH = window.innerHeight; out.bodyH = document.body.scrollHeight; out.paperH = paper.scrollHeight;
          out.readout0 = boxes[0].querySelector('.wreadout').innerText;
          out.readout1 = boxes[1].querySelector('.wreadout').innerText;
          return JSON.stringify(out);
        })()
        """
        view.page().runJavaScript(js, got_info)

    def approx(a, b, tol=0.01) -> bool:
        return abs(a - b) <= tol * max(1.0, abs(b))

    def got_info(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果: {res}")
            return
        print("[circuit-test] info=" + json.dumps(info, ensure_ascii=False), flush=True)
        ok = True

        if int(info.get("widgets", 0)) != 2:
            print(f"[circuit-test] FAIL: 组件数量 {info.get('widgets')} != 2", flush=True); ok = False
        if int(info.get("errors", 0)) > 0 or info.get("widgetErrors"):
            print("[circuit-test] FAIL: KaTeX/widget 错误", flush=True); ok = False
        if info.get("rawFenceVisible"):
            print("[circuit-test] FAIL: widget JSON 泄漏正文", flush=True); ok = False
        if int(info.get("hookCount", 0)) != 2:
            print(f"[circuit-test] FAIL: __circuit 钩子数量 {info.get('hookCount')} != 2", flush=True); ok = False

        # measure_R 理论值：E=3, r=0.5, Rx=5, Rmax=20, Rmin=0
        r0 = info["r0_init"]
        if not (approx(r0["I"], 3 / 15.5) and approx(r0["U"], 3 / 15.5 * 5)):
            print(f"[circuit-test] FAIL: measure_R@0.5 I={r0['I']:.4f} U={r0['U']:.4f}", flush=True); ok = False
        if not approx(r0["R"], 5.0, 0.01):
            print(f"[circuit-test] FAIL: R测={r0['R']:.4f} != 5", flush=True); ok = False
        if not approx(info["r0_ratio0"]["I"], 3 / 5.5):
            print(f"[circuit-test] FAIL: measure_R@0 I={info['r0_ratio0']['I']:.4f}", flush=True); ok = False
        if not approx(info["r0_ratio1"]["I"], 3 / 25.5):
            print(f"[circuit-test] FAIL: measure_R@1 I={info['r0_ratio1']['I']:.4f}", flush=True); ok = False
        if not (info["r0_ratio0"]["I"] > r0["I"] > info["r0_ratio1"]["I"]):
            print("[circuit-test] FAIL: measure_R 电流未随 R₀ 单调递减", flush=True); ok = False

        # measure_emf_r：E=3, r=0.5, Rmin=1, Rmax=20；U=E−I·r
        r1 = info["r1_init"]
        if not approx(r1["U"], 3 - r1["I"] * 0.5):
            print(f"[circuit-test] FAIL: emf_r U={r1['U']:.4f} != E−Ir={3 - r1['I']*0.5:.4f}", flush=True); ok = False
        r1b = info["r1_ratio1"]
        if not approx(r1b["U"], 3 - r1b["I"] * 0.5):
            print(f"[circuit-test] FAIL: emf_r@1 U={r1b['U']:.4f} != E−Ir", flush=True); ok = False
        if not (r1["I"] > r1b["I"] and r1["U"] < r1b["U"]):
            print("[circuit-test] FAIL: emf_r I/U 单调性错误", flush=True); ok = False

        # 开关断开 → I≈0、电压表 U≈0（measure_R 电压表并在 Rx 两端）
        if info["s0_afterClick"]["closed"] is not False:
            print("[circuit-test] FAIL: 点击开关后未断开", flush=True); ok = False
        if not approx(info["r0_open"]["I"], 0, 1e-6) or not approx(info["r0_open"]["U"], 0, 1e-6):
            print(f"[circuit-test] FAIL: 断开后 I={info['r0_open']['I']:.3e} U={info['r0_open']['U']:.3e}", flush=True); ok = False
        if info["s0_afterClick2"]["closed"] is not True:
            print("[circuit-test] FAIL: 再次点击后未闭合", flush=True); ok = False

        # 拖动滑片 → ratio 与电流更新
        if not approx(info["s0_drag"]["ratio"], 1.0, 0.02):
            print(f"[circuit-test] FAIL: 拖动后 ratio={info['s0_drag']['ratio']}", flush=True); ok = False
        if not approx(info["r0_drag"]["I"], info["r0_ratio1"]["I"]):
            print("[circuit-test] FAIL: 拖动后电流未与 setRatio(1) 一致", flush=True); ok = False

        # 复位 → ratio 回 0.5、开关闭合
        if not approx(info["s0_reset"]["ratio"], 0.5, 1e-6) or info["s0_reset"]["closed"] is not True:
            print(f"[circuit-test] FAIL: 复位未恢复 ratio/开关: {info['s0_reset']}", flush=True); ok = False

        # 灯泡：P=U·I；ratio 减小 → 变亮（亮度单调）
        lamp5 = info["r_lamp_05"]; lamp0 = info["r_lamp_0"]
        if not approx(lamp5["P"], lamp5["U"] * lamp5["I"], 1e-6):
            print(f"[circuit-test] FAIL: 灯泡 P={lamp5['P']:.4f} != U·I", flush=True); ok = False
        if not approx(lamp0["P"], lamp0["U"] * lamp0["I"], 1e-6):
            print(f"[circuit-test] FAIL: 灯泡 P@0={lamp0['P']:.4f} != U·I", flush=True); ok = False
        if not (lamp0["brightness"] >= lamp5["brightness"] - 1e-6):
            print(f"[circuit-test] FAIL: 亮度未随 ratio 减小而增大 {lamp0['brightness']} vs {lamp5['brightness']}", flush=True); ok = False

        # 五个 preset 均可切换且读数有限
        for p, v in info["presets"].items():
            if not v["finite"]:
                print(f"[circuit-test] FAIL: preset {p} 读数非有限: {v}", flush=True); ok = False

        if float(info.get("bodyH", 9999)) > float(info.get("innerH", 0)) + 4:
            print(f"[circuit-test] WARN: 内容超出窗口 bodyH={info.get('bodyH')} innerH={info.get('innerH')}", flush=True)

        layout = QPageLayout(QPageSize(QSizeF(1280, 1500), QPageSize.Point), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        view.page().printToPdf(str(OUT_PDF), layout)
        state["ok"] = ok
        try:
            view.grab().save(str(OUT_PDF.with_suffix(".png")))
        except Exception as e:
            print("[circuit-test] grab png failed:", e, flush=True)

    def pdf_done(path: str, ok: bool) -> None:
        print(f"[circuit-test] pdf={path} ok={ok} bytes={OUT_PDF.stat().st_size if OUT_PDF.exists() else 0}", flush=True)
        if state.get("ok") and ok:
            print("[circuit-test] OK", flush=True)
            app.exit(0)
        else:
            print("[circuit-test] FAIL", flush=True)
            app.exit(2)

    view.page().pdfPrintingFinished.connect(pdf_done)
    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
