#!/usr/bin/env python3
"""QWebEngine 离线自检：6 个语文 / 英语互动组件（poetry_timeline / classical_word /
literary_tags / tense_switch / word_root / roleplay_dialog）。

每个组件：注入注册 JS → setBoard 铺上下文 → 经注册表直接挂载（board.html 白名单尚未收录
新类型，与现有 circuit 等内置组件走同一 factory / shell / 钩子路径）→ 断言 widget 数=1、
无 widgetErrors、测试钩子存在 → 模拟交互（hook 方法 + DOM 点击）→ 断言状态变化 →
截图 tutor/screenshots/board_<type>_proof.png。

运行：
  QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu \
    .venv/bin/python tutor/test_widgets_lang_ext.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
WIDGETS_DIR = HERE / "widgets"
SHOT_DIR = HERE / "screenshots"
SHOT_DIR.mkdir(exist_ok=True)

SAMPLE = """### 题目
结合语文 / 英语课堂内容，观察下方互动组件并完成选择。

### 思路
1. 点击顶部标签 / 词条 / 选项，观察面板内容如何随交互更新。
2. 读数与高亮始终跟随当前选择，不依赖网络或外部资源。
"""

# 每个组件：type / JS 文件 / 钩子名 / 交互 JS（页面闭包内执行，hook 已注入）
WIDGETS = [
    {
        "type": "poetry_timeline",
        "hook": "__poetry_timeline",
        "interact": """
          out.before = { era: hook.era(), work: hook.work() };
          hook.pickEra(1); hook.pickWork(0);
          var chips = box.querySelectorAll('.lw-chip');
          if (chips[2]) chips[2].click();
          out.after = { era: hook.era(), work: hook.work(),
                        images: hook.images(), mood: hook.mood() };
        """,
        "check": lambda o: o["before"]["era"] != o["after"]["era"]
                          and len(o["after"]["images"]) > 0 and o["after"]["mood"],
    },
    {
        "type": "classical_word",
        "hook": "__classical_word",
        "interact": """
          out.before = { tab: hook.tab(), word: hook.word() };
          hook.pickTab(1); hook.pickWord(0); hook.pickSense(1);
          out.after = { tab: hook.tab(), word: hook.word(),
                        sense: hook.sense(), items: hook.items() };
        """,
        "check": lambda o: o["before"]["tab"] != o["after"]["tab"]
                          and o["after"]["items"] > 0 and o["after"]["sense"] == 1,
    },
    {
        "type": "literary_tags",
        "hook": "__literary_tags",
        "interact": """
          out.before = { tag: hook.tag(), segment: hook.segment() };
          hook.pickTag(1);
          out.afterTag = { tag: hook.tag(), segment: hook.segment() };
          hook.pickSegment(0);
          out.after = { tag: hook.tag(), segment: hook.segment() };
        """,
        "check": lambda o: o["after"]["tag"] is not None
                          and o["after"]["segment"] is not None
                          and o["afterTag"]["tag"] is not None,
    },
    {
        "type": "tense_switch",
        "hook": "__tense_switch",
        "interact": """
          out.before = { tense: hook.tense(), sentence: hook.sentence() };
          hook.pick(2);
          out.after = { tense: hook.tense(), sentence: hook.sentence(),
                        markers: hook.markers(), parts: hook.parts() };
        """,
        "check": lambda o: o["before"]["tense"] != o["after"]["tense"]
                          and "tomorrow" in o["after"]["markers"]
                          and len(o["after"]["parts"]) >= 3,
    },
    {
        "type": "word_root",
        "hook": "__word_root",
        "interact": """
          out.before = { word: hook.word() };
          hook.pickWord(1); hook.pickPart(0); hook.pickDerivative(0);
          out.after = { word: hook.word(), part: hook.part(),
                        derivatives: hook.derivatives(), words: hook.words() };
        """,
        "check": lambda o: o["before"]["word"] != o["after"]["word"]
                          and len(o["after"]["derivatives"]) >= 3
                          and o["after"]["words"] >= 6,
    },
    {
        "type": "roleplay_dialog",
        "hook": "__roleplay_dialog",
        "interact": """
          out.before = { history: hook.history(), feedback: hook.feedback() };
          hook.pickOption(0);
          out.after = { history: hook.history(), feedback: hook.feedback(),
                        options: hook.options(), scene: hook.scene() };
        """,
        "check": lambda o: len(o["after"]["history"]) == 2
                          and o["after"]["feedback"] is not None
                          and o["after"]["feedback"]["level"] == "good",
    },
]


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()

    state = {"passed": [], "failed": []}

    def fail(msg: str) -> None:
        print(f"[lang-ext] FAIL: {msg}", flush=True)
        state["failed"].append(msg)

    def build_payload(wtype: str) -> dict:
        spec = {"type": wtype, "title": wtype + " 离线自检"}
        text = SAMPLE + "\n```widget\n" + json.dumps(spec, ensure_ascii=False) + "\n```\n"
        return {"text": text, "question": "语文 / 英语互动组件离线自检",
                "status": "组件自检", "loading": False, "final": True,
                "note": wtype, "timestamp": "2026-12-28 10:00"}

    def run_step(widget: dict, after_load: list) -> None:
        wtype = widget["type"]
        js_file = WIDGETS_DIR / (wtype + ".js")
        js_text = js_file.read_text(encoding="utf-8")
        spec = {"type": wtype, "title": wtype + " 离线自检"}

        def injected(_=None) -> None:
            # setBoard 铺题干 / 上下文（白名单尚未收录新类型，spec 由注册表直接挂载）
            view.page().runJavaScript("window.setBoard(" +
                                      json.dumps(build_payload(wtype), ensure_ascii=False) + ");")
            # r9 起 6 个组件已进 WIDGET_TYPES 白名单，走 setBoard 常规挂载链路即可（不再手动 defs 挂载）
            poll_ready(0)

        def poll_ready(tries: int) -> None:
            def cb(res) -> None:
                try:
                    n = int(res or 0)
                except Exception:
                    n = 0
                if n >= 1:
                    QTimer.singleShot(120, lambda: interact(widget))
                elif tries > 500:
                    fail(f"{wtype}: 等待挂载超时")
                    after_load.append(None)
                else:
                    QTimer.singleShot(100, lambda: poll_ready(tries + 1))
            view.page().runJavaScript(
                "document.querySelectorAll('.widget').length", cb)

        def interact(w: dict) -> None:
            hook = w["hook"]
            js = (
                "(function(){"
                "var out={};var boxes=document.querySelectorAll('.widget');"
                "out.widgets=boxes.length;out.widgetErrors=window.__widgetErrors||[];"
                "var box=boxes[0];var hook=box?box." + hook + ":null;"
                "out.hook=!!hook;"
                "if(hook){" + w["interact"] + "}"
                "out.rawFenceVisible=(document.body.innerText||'').indexOf('\"type\"')>=0;"
                "return JSON.stringify(out);})()"
            )
            view.page().runJavaScript(js, lambda res: after_interact(w, res))

        def after_interact(w: dict, res) -> None:
            try:
                info = json.loads(str(res))
            except Exception:
                fail(f"{w['type']}: 无法解析 JS 结果: {res}")
                after_load.append(None)
                return
            print(f"[lang-ext] {w['type']} info=" + json.dumps(info, ensure_ascii=False), flush=True)

            ok = True
            if int(info.get("widgets", 0)) != 1:
                fail(f"{w['type']}: widget 数 {info.get('widgets')} != 1"); ok = False
            if info.get("widgetErrors"):
                fail(f"{w['type']}: widget JS 错误 {info['widgetErrors']}"); ok = False
            if not info.get("hook"):
                fail(f"{w['type']}: 测试钩子 {w['hook']} 不存在"); ok = False
            if info.get("rawFenceVisible"):
                fail(f"{w['type']}: widget JSON 泄漏到正文"); ok = False
            if ok and not w["check"](info):
                fail(f"{w['type']}: 交互后状态未按预期变化"); ok = False

            def shoot() -> None:
                shot = SHOT_DIR / f"board_{w['type']}_proof.png"
                shot_ok = ok
                try:
                    # 强制一次布局并等待合成器重绘，避免抓到交互前的旧帧
                    view.page().runJavaScript("void document.body.scrollHeight")
                    view.grab().save(str(shot))
                    print(f"[lang-ext] screenshot={shot.name} bytes={shot.stat().st_size}", flush=True)
                except Exception as e:
                    fail(f"{w['type']}: 截图失败 {e}"); shot_ok = False
                # 对话组件截图后复位，便于下一轮复看
                if w["type"] == "roleplay_dialog":
                    view.page().runJavaScript(
                        "var b=document.querySelector('.widget'); b && b.__roleplay_dialog && b.__roleplay_dialog.restart();")
                (state["passed"] if shot_ok else state["failed"]).append(w["type"])
                after_load.append(shot_ok)
            QTimer.singleShot(350, shoot)

        # r9 起 board.html 已自带这些组件的 script 标签：已注册则直接复用，未注册才注入（避免重复注册挂出 2 个）
        probe = ("Boolean(window.SkydiveWidgets && window.SkydiveWidgets.defs && "
                 "window.SkydiveWidgets.defs[" + json.dumps(wtype) + "])")
        view.page().runJavaScript(
            probe, lambda ok: injected() if ok else view.page().runJavaScript(js_text, injected))

    def finished() -> None:
        total = len(WIDGETS)
        print(f"[lang-ext] passed={len(state['passed'])}/{total} failed={state['failed']}", flush=True)
        if state["failed"]:
            app.exit(2)
        else:
            print("[lang-ext] OK", flush=True)
            app.exit(0)

    results: list = []

    def chain(idx: int) -> None:
        if idx >= len(WIDGETS):
            QTimer.singleShot(300, finished)
            return
        run_step(WIDGETS[idx], results)

        def wait_next(tries: int) -> None:
            if len(results) > idx:
                QTimer.singleShot(150, lambda: chain(idx + 1))
            elif tries > 500:
                fail(f"组件 {WIDGETS[idx]['type']} 流程超时")
                chain(idx + 1)
            else:
                QTimer.singleShot(100, lambda: wait_next(tries + 1))
        wait_next(0)

    def after_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            app.exit(1)
            return
        chain(0)

    view.page().loadFinished.connect(after_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(120000, lambda: fail("整体超时"))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
