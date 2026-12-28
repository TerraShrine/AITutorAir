#!/usr/bin/env python3
"""r10 对外展示截图生成器（离线、离屏 Qt WebEngine，只用自写合成题干，无学生信息）。

生成：
  docs/screenshots/aitutorair_r10_teach_ask_peer_20261228.png   —— 教 + 问，带可选【同学·小π】一句
  docs/screenshots/aitutorair_r10_grade_spot_20261228.png        —— 当场批改：批改 / 错因 / 下一步
  docs/screenshots/aitutorair_r10_quiz_card_before_20261228.png  —— 练习轮 quiz_card 未作答
  docs/screenshots/aitutorair_r10_quiz_card_marked_20261228.png  —— 点选项后当场本地判分（红/绿 + 解析）

运行：QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tools/make_r10_screens.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tutor"
SS = ROOT / "docs" / "screenshots"
SS.mkdir(parents=True, exist_ok=True)

TEACH = """【题干】已知函数 $f(x)=x^2-2x$，求 $f(x)$ 在区间 $[0,3]$ 上的最小值。

先配方看看：$f(x)=(x-1)^2-1$，对称轴是 $x=1$。

【同学·小π】我把 $x=0$ 代进去得 $0$，这应该就是最小值吧？

那请你验证一下：当 $x=3$ 时 $f(x)$ 等于多少？把它和 $0$ 比一比，你会怎么修正小π 的想法？"""

GRADE = """【题干】已知 $2x-1>5$，小明解得 $x>2$。请检查他的步骤。

【批改】错——还差最后一步：$2x>6$ 两边同除以 $2$，不等号方向不变，应得 $x>3$。

【错因】计算：$6\\div 2$ 算成了 $2$，不是移项方向的问题。

【下一步】把 $6\\div 2$ 重算一遍，写出 $x>3$，再代入 $x=3$ 检验原式是否成立。"""

QUIZ_SPEC = {
    "type": "quiz_card",
    "title": "练一练 · 一元一次不等式",
    "questions": [
        {"stem": "解不等式 $2x-1>5$，正确的结果是（ ）",
         "options": ["$x>2$", "$x>3$", "$x<3$", "$x<2$"], "answer": 1,
         "explain": "移项得 $2x>6$，两边同除以 2 得 $x>3$。"},
        {"stem": "不等式 $-3x>6$ 的解集是（ ）",
         "options": ["$x>-2$", "$x<-2$", "$x>2$", "$x<2$"], "answer": 1,
         "explain": "两边同除以 $-3$，不等号方向改变：$x<-2$。"},
    ],
}
QUIZ = ("【题干】练一练 · 一元一次不等式\n\n先自己算一遍，再点选项——点一下马上看批改。\n\n```widget\n"
        + json.dumps(QUIZ_SPEC, ensure_ascii=False) + "\n```\n\n点一下你的选项，马上看批改。")


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    st = {"errors": [], "loaded": False}
    view.page().javaScriptConsoleMessage = lambda level, msg, line, src: (  # type: ignore[method-assign]
        st["errors"].append(f"{msg}@{src}:{line}") if int(level) >= 2 and msg else None)

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def js(code: str, timeout_ms: int = 8000):
        box = {"done": False, "val": None}
        loop = QEventLoop()

        def cb(res):
            box["val"] = res
            box["done"] = True
            loop.quit()

        view.page().runJavaScript(code, cb)
        QTimer.singleShot(timeout_ms, loop.quit)
        loop.exec()
        return box["val"]

    def set_text(text: str, question: str, note: str) -> None:
        payload = {"text": text, "question": question, "status": "r10 demo", "loading": False,
                   "final": True, "note": note, "timestamp": "2026-12-28 17:00"}
        js("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        wait(1500)
        js("void document.body.scrollHeight")
        wait(350)

    def save(name: str) -> None:
        p = SS / name
        view.grab().save(str(p))
        print("saved", p.name, p.stat().st_size, flush=True)

    def run() -> None:
        try:
            view.resize(1280, 580)
            set_text(TEACH, "课堂环路 · 教 → 问", "AITutorAir r10 · 课堂环路 · 教 → 问")
            save("aitutorair_r10_teach_ask_peer_20261228.png")

            set_text(GRADE, "课堂环路 · 当场批改", "AITutorAir r10 · 课堂环路 · 教 → 问 → 练 → 批")
            save("aitutorair_r10_grade_spot_20261228.png")

            view.resize(1280, 780)
            set_text(QUIZ, "课堂环路 · 练（quiz_card）", "AITutorAir r10 · 课堂环路 · 练（quiz_card）")
            n = js("document.querySelectorAll('.widget').length")
            print("quiz widgets:", n, flush=True)
            save("aitutorair_r10_quiz_card_before_20261228.png")

            js("(function(){var b=document.querySelector('.widget'); if(b&&b.__quiz_card){b.__quiz_card.pick(0); return 'picked';} return 'missing';})()")
            wait(700)
            js("void document.body.scrollHeight")
            wait(250)
            save("aitutorair_r10_quiz_card_marked_20261228.png")
            info = js("JSON.stringify((document.querySelector('.widget')||{}).__quiz_card ? document.querySelector('.widget').__quiz_card.state() : {})")
            print("state:", info, flush=True)
        finally:
            print("js_errors:", st["errors"][:5], flush=True)
            app.exit(0)

    def on_load(ok: bool) -> None:
        st["loaded"] = ok
        QTimer.singleShot(900, run)

    view.loadFinished.connect(on_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(120_000, app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())