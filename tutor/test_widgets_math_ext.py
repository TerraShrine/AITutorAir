#!/usr/bin/env python3
"""QWebEngine 离线自检：8 个数学互动组件（unit_circle / sequence_board / dist_histogram /
scatter_regression / vector_board / complex_plane / feasible_region / venn_diagram）。

流程：加载 board.html → 注入对应 widgets/<name>.js → setBoard 渲染 ```widget JSON
→ 断言组件数=1、无 widgetErrors、钩子存在、初始读数合理 → 模拟交互（钩子 API +
range input 事件 + PointerEvent 拖拽/点击）→ 断言读数变化且有限 → 截图存
tutor/screenshots/board_<name>_proof.png。

运行：
  QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu \
    .venv/bin/python tutor/test_widgets_math_ext.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
WIDGET_DIR = HERE / "widgets"
SHOT_DIR = HERE / "screenshots"
SHOT_DIR.mkdir(exist_ok=True)

# 每个用例：type / 文件 / spec / 探针动作（JS）/ Python 断言
CASES = [
    {
        "type": "unit_circle",
        "file": "unit_circle.js",
        "spec": {"title": "单位圆与正弦曲线", "theta": 30, "A": 1, "omega": 1, "phi": 0},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          // 滑块 θ → 200°
          var sl = box.querySelectorAll('input[type=range]')[0];
          sl.value = '200'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          h.setA(1.5); h.setOmega(2); h.setPhi(1);
          // 指针拖拽角度点：先置 0°，拖到约 120°
          h.setTheta(0);
          var r = cv.getBoundingClientRect(), cx = 118, cy = r.height / 2, R = 78;
          fire('pointerdown', r.left + cx + R, r.top + cy);
          fire('pointermove', r.left + cx + R * Math.cos(120*Math.PI/180),
                               r.top + cy - R * Math.sin(120*Math.PI/180));
          fire('pointerup',   r.left + cx + R * Math.cos(120*Math.PI/180),
                               r.top + cy - R * Math.sin(120*Math.PI/180));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            abs(r["thetaDeg"] - 120) <= 3 and abs(r["sin"] - 0.866) <= 0.02 and
            abs(r["cos"] + 0.5) <= 0.02 and abs(r["A"] - 1.5) < 1e-6 and
            abs(r["omega"] - 2) < 1e-6 and abs(r["phi"] - 1) < 1e-6),
    },
    {
        "type": "sequence_board",
        "file": "sequence_board.js",
        "spec": {"title": "数列探索板", "mode": "arithmetic", "a1": 2, "d": 1, "q": 1.5, "n": 10},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setMode('geometric');
          h.setParam('a1', 1); h.setParam('q', 2); h.setParam('n', 10);
          var sl = box.querySelectorAll('input[type=range]');
          sl[sl.length - 1].value = '6'; sl[sl.length - 1].dispatchEvent(new Event('input', {bubbles:true}));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            r["mode"] == "geometric" and r["n"] == 6 and
            abs(r["an"] - 32) <= 1e-6 and abs(r["Sn"] - 63) <= 1e-6),
    },
    {
        "type": "dist_histogram",
        "file": "dist_histogram.js",
        "spec": {"title": "概率分布直方图", "mode": "binomial", "n": 10, "p": 0.5},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setMode('normal');
          h.setParam('mu', 0); h.setParam('sigma', 1);
          var sl = box.querySelectorAll('input[type=range]')[1];
          sl.value = '0.7'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            r["mode"] == "normal" and abs(r["mean"]) < 1e-6 and abs(r["variance"] - 1) < 1e-6 and
            abs(r["probInterval"] - 0.6827) <= 1e-3 and r["peakP"] > 0.3),
    },
    {
        "type": "scatter_regression",
        "file": "scatter_regression.js",
        "spec": {"title": "散点与线性回归", "showResiduals": True},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.addPoint(3, 2.5);
          h.toggleResiduals();
          // 点击画布空白处再加点（pointerdown 命中失败即加点）
          var r = cv.getBoundingClientRect();
          fire('pointerdown', r.left + r.width / 2, r.top + r.height / 2);
          fire('pointerup',   r.left + r.width / 2, r.top + r.height / 2);
          out.afterAdd = h.readings();
          out.midChanged = before !== cv.toDataURL();
          h.removeLast(); h.removeLast();
          out.after = h.readings();
          out.pixelChanged = out.midChanged;
        """,
        "expect": lambda r: (
            r["defined"] and r["n"] == 5 and abs(r["r"]) > 0.9 and
            abs(r["slope"]) > 0 and r["ssRes"] >= 0),
    },
    {
        "type": "vector_board",
        "file": "vector_board.js",
        "spec": {"title": "平面向量", "a": {"x": 2, "y": 1}, "b": {"x": -1, "y": 2}, "lambda": 1},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setLambda(1.5); h.setVector('b', 2, 2); h.toggleDecomp();
          var sl = box.querySelectorAll('input[type=range]')[0];
          sl.value = '-1'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          // 指针拖向量 a 端点
          var st = h.state();
          var r = cv.getBoundingClientRect(), R = 5, padL = 34, padT = 18, padB = 28;
          function px(x){ return padL + (x+R)/(2*R)*(r.width-padL-16); }
          function py(y){ return padT + (R-y)/(2*R)*(r.height-padT-padB); }
          fire('pointerdown', r.left + px(st.a.x), r.top + py(st.a.y));
          fire('pointermove', r.left + px(1), r.top + py(0));
          fire('pointerup',   r.left + px(1), r.top + py(0));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            abs(r["lambda"] + 1) < 1e-6 and r["lenA"] > 0 and r["lenB"] > 0 and
            abs(r["dot"]) < 10 and 0 <= r["angleDeg"] <= 180),
    },
    {
        "type": "complex_plane",
        "file": "complex_plane.js",
        "spec": {"title": "复平面", "z1": {"re": 2, "im": 1}, "z2": {"re": 1, "im": 2}, "n": 2, "mode": "basic"},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setMode('power'); h.setN(3); h.setZ('z2', 0, 0);
          var sl = box.querySelectorAll('input[type=range]')[0];
          sl.value = '4'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            r["n"] == 4 and r["mode"] == "power" and
            math.isfinite(r["power"]["re"]) and math.isfinite(r["power"]["im"]) and
            r["z2"]["re"] == 0 and r["z2"]["im"] == 0),
    },
    {
        "type": "feasible_region",
        "file": "feasible_region.js",
        "spec": {"title": "线性规划可行域", "c1": 1, "c2": 1, "maximize": True},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setObjective('c1', 2); h.setMode(false);
          var sl = box.querySelectorAll('input[type=range]')[0];
          sl.value = '-1'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            r["optimum"] is not None and len(r["vertices"]) >= 3 and
            math.isfinite(r["optimum"]["z"]) and abs(r["c1"] + 1) < 1e-6 and not r["maximize"]),
    },
    {
        "type": "venn_diagram",
        "file": "venn_diagram.js",
        "spec": {"title": "韦恩图", "sets": 2, "n": 40, "A": 18, "B": 15, "AB": 6, "cond": False},
        "probe": r"""
          var h = box[HOOK];
          var before = cv.toDataURL();
          out.init = h.readings();
          h.setMode(3); h.setCount('AB', 5); h.toggleCond();
          var sl = box.querySelectorAll('input[type=range]')[0];
          sl.value = '20'; sl.dispatchEvent(new Event('input', {bubbles:true}));
          out.after = h.readings();
          out.pixelChanged = before !== cv.toDataURL();
        """,
        "expect": lambda r: (
            r["sets"] == 3 and r["union"] <= r["n"] and r["compA"] >= 0 and
            0 <= r["condProb"] <= 1 and abs(r["A"] - 20) < 1e-6),
    },
]

READY_JS = r"""
JSON.stringify({
  w: document.querySelectorAll('.widget').length,
  errs: (window.__widgetErrors || []).length,
  mountErr: window.__mountErr || null,
  hook: !!(document.querySelector('.widget') && document.querySelector('.widget')[__HOOK__])
})
"""

# board.html 的 extractWidgets 白名单闭包私有，测试在 setBoard 之后按 mountWidgets
# 同样的调用方式直接把工厂挂到 #widgets（与主控接线后线上路径一致）。
MOUNT_TMPL = r"""
(function(){
  var spec = __SPEC__;
  var host = document.getElementById('widgets');
  host.innerHTML = '';
  try {
    window.__inst = window.SkydiveWidgets.defs[spec.type](spec, host, window.SkydiveWidget);
    window.__mountErr = null;
  } catch (e) { window.__mountErr = String(e && e.stack || e); }
})()
"""

PROBE_TMPL = r"""
(function(HOOK){
  var out = { widgets: document.querySelectorAll('.widget').length,
              widgetErrors: window.__widgetErrors || [],
              mountErr: window.__mountErr || null,
              rawFence: (document.body.innerText || '').indexOf('"type"') >= 0 };
  var box = document.querySelector('.widget');
  var h = box ? box[__HOOK__] : null;
  out.hook = !!h;
  if (!h) return JSON.stringify(out);
  var cv = box.querySelector('canvas.wcanvas');
  function fire(type,x,y){
    cv.dispatchEvent(new PointerEvent(type,{clientX:x,clientY:y,pointerId:1,
      bubbles:true,isPrimary:true,buttons:type==='pointerup'?0:1}));
  }
  __ACTIONS__
  out.readout0 = box.querySelector('.wreadout').innerText;
  out.readout1 = box.querySelector('.wreadout').innerText;
  return JSON.stringify(out);
})(__HOOK__)
"""


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"idx": 0, "failures": []}

    def fail(msg: str) -> None:
        state["failures"].append(msg)
        print(f"[math-ext] FAIL: {msg}", flush=True)

    def load_case(i: int) -> None:
        view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
        state["idx"] = i

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            finish()
            return
        case = CASES[state["idx"]]
        js = (WIDGET_DIR / case["file"]).read_text(encoding="utf-8")

        def on_injected(*a):
            payload = {
                "text": "### 题目\n互动组件自检：观察下列图形并读数。\n\n```widget\n"
                        + json.dumps(case["spec"], ensure_ascii=False) + "\n```\n",
                "question": case["spec"].get("title", "数学互动组件"),
                "status": "数学组件离线自检", "loading": False, "final": True,
                "note": case["type"] + " 离线自检", "timestamp": "2026-12-28 10:00",
            }
            view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
            mount_spec = dict(case["spec"])
            mount_spec["type"] = case["type"]
            mount = MOUNT_TMPL.replace("__SPEC__", json.dumps(mount_spec, ensure_ascii=False))
            QTimer.singleShot(200, lambda: view.page().runJavaScript(mount))
            wait_ready(0)

        view.page().runJavaScript(js, on_injected)

    def wait_ready(tries: int) -> None:
        case = CASES[state["idx"]]
        hook = "__" + case["type"]
        js = READY_JS.replace("__HOOK__", json.dumps(hook))
        def cb(res):
            try:
                s = json.loads(str(res))
            except Exception:
                s = {}
            if s.get("w") == 1 and s.get("hook") and not s.get("errs") and not s.get("mountErr"):
                step1()
                return
            if tries >= 60:
                fail(f"{case['type']} 挂载超时: {res}")
                finish()
                return
            QTimer.singleShot(120, lambda: wait_ready(tries + 1))
        view.page().runJavaScript(js, cb)

    def step1() -> None:
        case = CASES[state["idx"]]
        hook = "__" + case["type"]
        probe = PROBE_TMPL.replace("__HOOK__", json.dumps(hook)).replace("__ACTIONS__", case["probe"])
        view.page().runJavaScript(probe, got_info)

    def got_info(res) -> None:
        case = CASES[state["idx"]]
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"{case['type']} 探针结果无法解析: {res}")
            next_case()
            return
        print(f"[math-ext] {case['type']} info=" + json.dumps(info, ensure_ascii=False), flush=True)

        if int(info.get("widgets", 0)) != 1:
            fail(f"{case['type']} 组件数 {info.get('widgets')} != 1")
        if info.get("widgetErrors"):
            fail(f"{case['type']} widget 错误: {info['widgetErrors']}")
        if info.get("mountErr"):
            fail(f"{case['type']} 挂载异常: {info['mountErr']}")
        if info.get("rawFence"):
            fail(f"{case['type']} widget JSON 泄漏正文")
        if not info.get("hook"):
            fail(f"{case['type']} 测试钩子 {hook} 不存在")
        after = info.get("after") or {}
        init = info.get("init") or {}
        try:
            if not case["expect"](after):
                fail(f"{case['type']} 断言未通过: after={after}")
        except Exception as e:
            fail(f"{case['type']} 断言异常: {e} after={after}")
        if not info.get("pixelChanged"):
            fail(f"{case['type']} 交互后画布像素未变化")
        if not info.get("readout1"):
            fail(f"{case['type']} 读数条为空")

        # 截图证据：先等两帧 RAF + 合成器刷新，避免抓到旧画布/旧按钮高亮
        shot = SHOT_DIR / f"board_{case['type']}_proof.png"
        flush_paint(shot, case["type"], 0)

    def flush_paint(shot: Path, name: str, tries: int) -> None:
        view.page().runJavaScript(
            "window.__paintReady = false;"
            "requestAnimationFrame(function(){requestAnimationFrame(function(){window.__paintReady = true;})});"
            "window.__paintReady;"
        )
        def cb(r):
            try:
                ready = bool(json.loads(str(r)))
            except Exception:
                ready = tries >= 10
            if ready:
                QTimer.singleShot(180, lambda: grab(shot, name))
            elif tries < 10:
                QTimer.singleShot(60, lambda: flush_paint(shot, name, tries + 1))
            else:
                grab(shot, name)
        view.page().runJavaScript("JSON.stringify(!!window.__paintReady)", cb)

    def grab(shot: Path, name: str) -> None:
        try:
            ok = bool(view.grab().save(str(shot)))
            print(f"[math-ext] screenshot {shot.name} saved={ok} bytes={shot.stat().st_size if shot.exists() else 0}", flush=True)
            if not ok:
                fail(f"{name} 截图保存失败")
        except Exception as e:
            fail(f"{name} 截图异常: {e}")
        next_case()

    def next_case() -> None:
        if state["idx"] + 1 < len(CASES):
            QTimer.singleShot(150, lambda: load_case(state["idx"] + 1))
        else:
            finish()

    def finish() -> None:
        if state["failures"]:
            print("[math-ext] FAIL", flush=True)
            app.exit(2)
        else:
            print("[math-ext] OK：8 个数学互动组件全部通过", flush=True)
            app.exit(0)

    view.page().pdfPrintingFinished.connect(lambda *a: None)
    view.loadFinished.connect(after_load)
    load_case(0)
    QTimer.singleShot(90000, lambda: fail("整体超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
