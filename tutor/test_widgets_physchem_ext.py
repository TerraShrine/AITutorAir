#!/usr/bin/env python3
"""QWebEngine 离线自检：9 个物理/化学互动扩展组件（纯 Canvas2D/DOM，零外链）。
mechanics_slope / projectile / optics_ray / wave / collision /
atom_structure / equilibrium / electrochem / titration_curve。

流程：加载 board.html → runJavaScript 注入各 widgets/*.js 注册到 SkydiveWidgets
→ setBoard 渲染普通正文 → 直接以与 mountWidgets 相同的 dispatch 方式调用工厂挂载组件
→ 断言 widget 数=1、无 widgetErrors、__<name> 钩子存在 → 模拟交互后读数变化 → 截图。
注意：不改 board.html / board.py；新组件的 script 标签与白名单由主控统一接入。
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
SHOT_DIR = HERE / "screenshots"
SHOT_DIR.mkdir(exist_ok=True)

WIDGET_DIR = HERE / "widgets"

SAMPLE = """### 题目
观察下列物理/化学互动组件，拖动滑块与按钮，读数随交互实时更新。

### 思路
1. 每个组件包含至少两种交互：滑块调参、点击切换模式、播放/暂停、拖动图形。
2. 读数条实时给出关键物理量/化学量；数值均由组件内解析公式计算。
"""

# ---- 每个组件的初始 spec ----
SPECS = {
    "mechanics_slope": {"type": "mechanics_slope", "title": "斜面受力分析", "theta": 30, "mu": 0.2, "m": 2, "F": 0},
    "projectile": {"type": "projectile", "title": "抛体运动", "v0": 12, "theta": 45, "h": 2},
    "optics_ray": {"type": "optics_ray", "title": "几何光学", "mode": "refraction"},
    "wave": {"type": "wave", "title": "机械波", "f": 2, "A": 18, "lambda": 3},
    "collision": {"type": "collision", "title": "一维碰撞", "m1": 2, "m2": 1, "v1": 3, "v2": -2, "e": 0.8},
    "atom_structure": {"type": "atom_structure", "title": "原子结构", "element": "Na"},
    "equilibrium": {"type": "equilibrium", "title": "化学平衡", "A0": 1.0, "temp": 25, "volume": 1},
    "electrochem": {"type": "electrochem", "title": "电化学", "mode": "galvanic", "pair": "zn_cu"},
    "titration_curve": {"type": "titration_curve", "title": "酸碱滴定", "type": "strong_strong", "V": 0},
}

ORDER = list(SPECS.keys())


def approx(a, b, tol=0.02) -> bool:
    return a is not None and math.isfinite(float(a)) and abs(float(a) - b) <= tol * max(1.0, abs(b))


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    state = {"ok": True, "stage": 0, "results": {}}

    def fail(msg: str) -> None:
        print(f"[physchem-test] FAIL: {msg}", flush=True)
        state["ok"] = False
        app.exit(1)

    def load_widget_js() -> str:
        parts = []
        for name in ORDER:
            parts.append((WIDGET_DIR / f"{name}.js").read_text(encoding="utf-8"))
        return "\n".join(parts)

    def mount_js(name: str, spec: dict) -> str:
        return (
            "(function(){\n"
            "  var name = %s, spec = %s;\n"
            "  var host = document.getElementById('widgets');\n"
            "  host.innerHTML = '';\n"
            "  var factory = window.SkydiveWidgets.defs[name];\n"
            "  if (!factory) return JSON.stringify({error:'missing factory '+name});\n"
            "  var inst = factory(spec, host, window.SkydiveWidget);\n"
            "  var box = host.querySelector('.widget');\n"
            "  var hook = box ? box['__'+name] : null;\n"
            "  return JSON.stringify({\n"
            "    widgets: document.querySelectorAll('.widget').length,\n"
            "    errors: window.__widgetErrors || [],\n"
            "    hook: !!hook,\n"
            "    readings: hook ? hook.readings() : null,\n"
            "    state: hook ? hook.state() : null\n"
            "  });\n"
            "})()" % (json.dumps(name), json.dumps(spec, ensure_ascii=False))
        )

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            return
        view.page().runJavaScript(load_widget_js(), lambda _: set_board())

    def set_board() -> None:
        payload = {
            "text": SAMPLE,
            "question": "物理/化学互动组件离线自检",
            "status": "physchem ext", "loading": False, "final": True,
            "note": "9 组件自检", "timestamp": "2026-12-28",
        }
        view.page().runJavaScript(
            "window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");",
            lambda _: QTimer.singleShot(150, run_stage),
        )

    def run_stage() -> None:
        i = state["stage"]
        if i >= len(ORDER):
            finish()
            return
        name = ORDER[i]
        view.page().runJavaScript(mount_js(name, SPECS[name]), lambda res: mounted(name, res))

    def mounted(name: str, res: str) -> None:
        try:
            info = json.loads(str(res))
        except Exception as e:
            import traceback; traceback.print_exc()
            fail(f"{name}: 无法解析挂载结果 {res} ({e})")
            return
        print(f"[physchem-test] mount {name}: widgets={info.get('widgets')} hook={info.get('hook')} errors={info.get('errors')}", flush=True)
        if info.get("error"):
            fail(f"{name}: {info['error']}")
            return
        if int(info.get("widgets", 0)) != 1:
            fail(f"{name}: widget 数 {info.get('widgets')} != 1")
            return
        if info.get("errors"):
            fail(f"{name}: widgetErrors={info['errors']}")
            return
        if not info.get("hook"):
            fail(f"{name}: __{name} 钩子不存在")
            return
        state["results"][name] = {"init": info.get("readings"), "state": info.get("state")}
        run_interaction(name)

    def interaction_js(name: str) -> str:
        if name == "mechanics_slope":
            body = """
              hook.setMu(0); hook.setPull(0);
              var r1 = hook.readings();
              hook.setMu(0.8);
              var r2 = hook.readings();
              return JSON.stringify({a0:r1.a, moving0:r1.moving, N0:r1.N, G0:r1.G, a1:r2.a, f1:r2.f, N1:r2.N});"""
        elif name == "projectile":
            body = """
              hook.setV0(10); hook.setAngle(45); hook.setHeight(0);
              var r = hook.readings();
              return JSON.stringify({T:r.T, range:r.range, yMax:r.yMax, vx:r.vx});"""
        elif name == "optics_ray":
            body = """
              hook.setMode('refraction'); hook.setN1(1.5); hook.setN2(1); hook.setAngle1(45);
              var r1 = hook.readings();
              hook.setMode('lens'); hook.setU(30); hook.setF(10);
              var r2 = hook.readings();
              return JSON.stringify({tir:r1.tir, thetaC:r1.thetaC, theta2:r1.theta2, v:r2.v, m:r2.m, imageType:r2.imageType, upright:r2.upright});"""
        elif name == "wave":
            body = """
              hook.setF(2); hook.setLambda(3); hook.setA(18);
              var r = hook.readings();
              hook.setShape('square');
              return JSON.stringify({v:r.v, T:r.T, f:r.f, lambda:r.lambda});"""
        elif name == "collision":
            body = """
              hook.setM1(1); hook.setM2(1); hook.setV1(2); hook.setV2(-2); hook.setE(1);
              var r1 = hook.readings();
              hook.setE(0);
              var r2 = hook.readings();
              return JSON.stringify({v1p:r1.v1p, v2p:r1.v2p, P0:r1.P0, P1:r1.P1, K0:r1.K0, K1:r1.K1,
                                     v1p_e0:r2.v1p, v2p_e0:r2.v2p, Kloss:r2.Kloss});"""
        elif name == "atom_structure":
            body = """
              hook.setElement('Na');
              var r1 = hook.readings();
              hook.setElement('Fe');
              var r2 = hook.readings();
              return JSON.stringify({Z1:r1.Z, config:r1.config, outer:r1.outer, total1:r1.total,
                                     Z2:r2.Z, total2:r2.total});"""
        elif name == "equilibrium":
            body = """
              hook.setTemp(25); var k25 = hook.readings().K;
              hook.setTemp(80); var r = hook.readings();
              return JSON.stringify({K25:k25, K80:r.K, Q:r.Q, A:r.A, B:r.B, rf:r.rf, rr:r.rr, dir:r.dir});"""
        elif name == "electrochem":
            body = """
              hook.setMode('galvanic'); hook.setPair('zn_cu');
              var r1 = hook.readings();
              hook.setMode('electrolysis'); hook.setPair('nacl');
              var r2 = hook.readings();
              return JSON.stringify({l1:r1.left.sign, r1s:r1.right.sign, l2:r2.left.sign, r2s:r2.right.sign,
                                     halfL:r1.left.half, halfR:r1.right.half});"""
        elif name == "titration_curve":
            body = """
              hook.setType('strong_strong'); hook.setIndicator('phenolphthalein');
              hook.setVolume(0);  var p0 = hook.readings();
              hook.setVolume(25); var p1 = hook.readings();
              hook.setVolume(50); var p2 = hook.readings();
              hook.setIndicator('methyl_orange'); hook.setVolume(50); var po = hook.readings();
              return JSON.stringify({pH0:p0.pH, pH25:p1.pH, pH50:p2.pH, color50:p2.color, colorMO:po.color});"""
        else:
            body = "return JSON.stringify(hook.readings());"
        return (
            "(function(){\n"
            "  var box = document.querySelector('#widgets .widget');\n"
            "  var hook = box['__" + name + "'];\n"
            + body + "\n})()"
        )

    def run_interaction(name: str) -> None:
        view.page().runJavaScript(interaction_js(name), lambda res: interacted(name, res))

    def interacted(name: str, res: str) -> None:
        try:
            info = json.loads(str(res))
        except Exception as e:
            import traceback; traceback.print_exc()
            fail(f"{name}: 交互结果解析失败 {res} ({e})")
            return
        state["results"][name]["after"] = info
        check_widget(name, info)
        # 等待新一帧绘制完成后再截图，避免 grab 抓到上一个组件的旧帧
        QTimer.singleShot(180, lambda: grab_next(name))

    def grab_next(name: str) -> None:
        shot = SHOT_DIR / f"board_{name}_proof.png"
        try:
            view.grab().save(str(shot))
            print(f"[physchem-test] screenshot {shot.name} bytes={shot.stat().st_size}", flush=True)
        except Exception as e:
            fail(f"{name}: 截图失败 {e}")
            return
        state["stage"] += 1
        QTimer.singleShot(80, run_stage)

    def check_widget(name: str, r: dict) -> None:
        errs = []
        if name == "mechanics_slope":
            if not approx(r["G0"], 2 * 9.8, 1e-6):
                errs.append(f"G={r['G0']} != 19.6")
            if not approx(r["N0"], 2 * 9.8 * math.cos(math.radians(30)), 0.01):
                errs.append(f"N={r['N0']}")
            if not r["moving0"]:
                errs.append("μ=0 时应下滑")
            if not approx(r["a0"], -9.8 * math.sin(math.radians(30)), 0.01):
                errs.append(f"a={r['a0']} != -4.90")
            if not approx(r["N1"], r["N0"], 1e-6):
                errs.append("摩擦改变 N 不应变")
        elif name == "projectile":
            if not approx(r["T"], 2 * 10 * math.sin(math.pi / 4) / 9.8, 0.01):
                errs.append(f"T={r['T']}")
            if not approx(r["range"], 100 * math.sin(math.pi / 2) / 9.8, 0.02):
                errs.append(f"R={r['range']}")
            if not approx(r["yMax"], (10 * math.sin(math.pi / 4)) ** 2 / (2 * 9.8), 0.01):
                errs.append(f"yMax={r['yMax']}")
            if not approx(r["vx"], 10 * math.cos(math.pi / 4), 0.01):
                errs.append(f"vx={r['vx']}")
        elif name == "optics_ray":
            if not r["tir"]:
                errs.append("n1=1.5>n2=1, θ1=45 应全反射")
            if not approx(r["thetaC"], math.degrees(math.asin(1 / 1.5)), 0.05):
                errs.append(f"θc={r['thetaC']}")
            if not approx(r["v"], 15, 0.01):
                errs.append(f"v={r['v']} != 15")
            if not approx(r["m"], -0.5, 0.01):
                errs.append(f"m={r['m']}")
            if r["imageType"] != "实像":
                errs.append(f"imageType={r['imageType']}")
        elif name == "wave":
            if not approx(r["v"], 6, 1e-6):
                errs.append(f"v={r['v']} != λf=6")
            if not approx(r["T"], 0.5, 1e-6):
                errs.append(f"T={r['T']}")
        elif name == "collision":
            if not approx(r["v1p"], -2, 0.01):
                errs.append(f"v1'={r['v1p']}")
            if not approx(r["v2p"], 2, 0.01):
                errs.append(f"v2'={r['v2p']}")
            if not approx(r["P0"], r["P1"], 0.01):
                errs.append("动量不守恒")
            if not approx(r["K0"], r["K1"], 0.01):
                errs.append("弹性碰撞动能应守恒")
            if not approx(r["v1p_e0"], 0, 0.01) or not approx(r["v2p_e0"], 0, 0.01):
                errs.append("e=0 应共速")
            if not approx(r["Kloss"], r["K0"], 0.01):
                errs.append(f"ΔK={r['Kloss']}")
        elif name == "atom_structure":
            if r["Z1"] != 11 or r["config"] != "2,8,1" or r["outer"] != 1:
                errs.append(f"Na={r}")
            if r["total1"] != 11:
                errs.append("Na 电子总数=11")
            if r["Z2"] != 26 or r["total2"] != 26:
                errs.append(f"Fe={r}")
        elif name == "equilibrium":
            if not (r["K80"] > r["K25"]):
                errs.append("升温 K 应增大（吸热正向）")
            for k in ("Q", "A", "B", "rf", "rr"):
                if not isinstance(r[k], (int, float)) or not math.isfinite(r[k]):
                    errs.append(f"{k} 非有限值")
            if not isinstance(r["dir"], str):
                errs.append("缺少平衡移动方向")
        elif name == "electrochem":
            if "负" not in r["l1"] or "正" not in r["r1s"]:
                errs.append(f"Zn-Cu 电极判定 {r}")
            if "阴" not in r["l2"] or "阳" not in r["r2s"]:
                errs.append(f"电解 NaCl 电极判定 {r}")
        elif name == "titration_curve":
            if not (r["pH0"] < r["pH25"] < r["pH50"]):
                errs.append(f"pH 未单调上升 {r}")
            if not approx(r["pH25"], 7, 0.05):
                errs.append(f"当量点 pH={r['pH25']}")
            if r["color50"] != "粉红":
                errs.append(f"酚酞过量碱应粉红 {r['color50']}")
            if r["colorMO"] != "黄色":
                errs.append(f"甲基橙过量碱应黄 {r['colorMO']}")
        if errs:
            fail(f"{name}: " + "; ".join(errs))

    def finish() -> None:
        print("[physchem-test] OK: 9 组件全部通过", flush=True)
        state["ok"] = True
        app.exit(0)

    view.loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(90000, lambda: fail("超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
