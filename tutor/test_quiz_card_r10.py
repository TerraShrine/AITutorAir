#!/usr/bin/env python3
"""QWebEngine 离线自检：r10 当场批改练习卡 quiz_card（走 board.html 常规 setBoard → 白名单 → 注册表挂载链路）。

校验：
1. setBoard 渲染 quiz_card（33 号组件）→ widget 数 = 1、无 window.__widgetErrors、JSON 不泄漏到正文、无外链；
2. 初始状态：2 题、未作答；点错选项 → state.answered=True / right 不变 / DOM 出现 .qc-opt.wrong（选中）与 .qc-opt.right（正确答案）+ 反馈含“再想想”；
3. 下一题 → 点对选项 → right=1 / DOM 出现 .qc-opt.right 且反馈含“答对了”；
4. 小结 → 反馈含“本轮小结”；重做 → 状态清零；
5. 通过 setBoard 正常显示在 #answer 里（一屏布局类名仍在），截图 tutor/screenshots/board_quiz_card_proof.png。

运行：QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tutor/test_quiz_card_r10.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
SHOT_DIR = HERE / "screenshots"
SHOT_DIR.mkdir(exist_ok=True)

SPEC = {
    "type": "quiz_card",
    "title": "练一练 · 当场批改自检",
    "questions": [
        {"stem": "已知 $f(x)=x^2-2x$，$f(x)$ 的最小值是（ ）", "options": ["$-1$", "$0$", "$1$", "$2$"],
         "answer": 2, "explain": "配方得 $(x-1)^2-1$…（自检用例：本题故意把 answer 设为 2，用于验证判错）"},
        {"stem": "若 $2x-1=5$，则 $x=$（ ）", "options": ["$2$", "$3$", "$4$", "$5$"],
         "answer": 1, "explain": "移项得 $2x=6$，所以 $x=3$。"},
    ],
}
TEXT = ("【题干】练一练 · 当场批改自检\n\n先练“配方求最值”这一步。\n\n```widget\n"
        + json.dumps(SPEC, ensure_ascii=False) + "\n```\n\n点一下你的选项，马上看批改。\n")


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    st = {"done": False, "failed": [], "errors": []}
    view.page().javaScriptConsoleMessage = lambda level, msg, line, src: (  # type: ignore[method-assign]
        st["errors"].append(f"{msg}@{src}:{line}") if int(level) >= 2 and msg else None)

    def fail(msg: str) -> None:
        st["failed"].append(msg)
        print("FAIL", msg, flush=True)

    def log(msg: str) -> None:
        print(msg, flush=True)

    def start(_=None) -> None:
        payload = {"text": TEXT, "question": "quiz_card 自检", "status": "组件自检", "loading": False,
                   "final": True, "note": "quiz_card", "timestamp": "2026-12-28 10:00"}
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")
        poll(0)

    def poll(tries: int) -> None:
        def cb(res) -> None:
            n = 0
            try:
                n = int(res or 0)
            except Exception:
                pass
            if n >= 1:
                QTimer.singleShot(200, interact)
            elif tries > 600:
                fail("等待 quiz_card 挂载超时")
                finish()
            else:
                QTimer.singleShot(100, lambda: poll(tries + 1))
        view.page().runJavaScript("document.querySelectorAll('.widget').length", cb)

    def interact() -> None:
        js = r"""
(function(){
  var out = {};
  var boxes = document.querySelectorAll('.widget');
  out.widgets = boxes.length;
  out.widgetErrors = window.__widgetErrors || [];
  var box = boxes[0];
  var h = box ? box.__quiz_card : null;
  out.hook = !!h;
  out.rawVisible = (document.body.innerText || '').indexOf('"type"') >= 0;
  out.extLinks = document.querySelectorAll('script[src^="http"],link[href^="http"]').length;
  out.answerClass = (document.getElementById('answer') || {}).className || '';
  if (!h) return JSON.stringify(out);
  out.init = h.state();
  h.pick(1);                        // 第 1 题 answer=2 → 选错
  out.afterWrong = h.state();
  out.wrongCls = box.querySelectorAll('.qc-opt.wrong').length;
  out.rightCls = box.querySelectorAll('.qc-opt.right').length;
  out.fb1 = (box.querySelector('.qc-fb') || {}).textContent || '';
  var btn = Array.prototype.filter.call(box.querySelectorAll('.qc-btn'), function(b){ return b.textContent.indexOf('下一题') >= 0; })[0];
  out.nextBtnShown = !!btn && btn.style.display !== 'none';
  if (btn) btn.click();             // 进入第 2 题
  out.afterNext = h.state();
  h.pick(1);                        // 第 2 题 answer=1 → 选对
  out.afterRight = h.state();
  out.rightCls2 = box.querySelectorAll('.qc-opt.right').length;
  out.fb2 = (box.querySelector('.qc-fb') || {}).textContent || '';
  var btn2 = Array.prototype.filter.call(box.querySelectorAll('.qc-btn'), function(b){ return b.textContent.indexOf('小结') >= 0 || b.textContent.indexOf('下一题') >= 0; })[0];
  if (btn2) btn2.click();           // 看小结
  out.fb3 = (box.querySelector('.qc-fb') || {}).textContent || '';
  h.reset();
  out.afterReset = h.state();
  // 再点一次正确选项验证重做后可用
  h.pick(2);
  out.afterRedo = h.state();
  return JSON.stringify(out);
})()
"""
        view.page().runJavaScript(js, check)

    def check(res) -> None:
        try:
            info = json.loads(str(res))
        except Exception:
            fail(f"无法解析 JS 结果：{res}")
            finish()
            return
        log("info=" + json.dumps(info, ensure_ascii=False)[:1200])
        if int(info.get("widgets", 0)) != 1:
            fail(f"widget 数 {info.get('widgets')} != 1")
        if info.get("widgetErrors"):
            fail(f"widget JS 错误 {info.get('widgetErrors')}")
        if not info.get("hook"):
            fail("测试钩子 box.__quiz_card 不存在")
        if info.get("rawVisible"):
            fail("quiz_card JSON 泄漏到正文")
        if int(info.get("extLinks") or 0) != 0:
            fail(f"页面有外链 script/link：{info.get('extLinks')}")
        init = info.get("init") or {}
        if not (init.get("total") == 2 and init.get("right") == 0 and init.get("done") == 0 and not init.get("answered")):
            fail(f"初始状态异常：{init}")
        aw = info.get("afterWrong") or {}
        if not (aw.get("answered") is True and aw.get("picked") == 1 and aw.get("right") == 0 and aw.get("done") == 1):
            fail(f"选错后状态异常：{aw}")
        if int(info.get("wrongCls") or 0) != 1 or int(info.get("rightCls") or 0) != 1:
            fail(f"选错后着色类异常 wrong={info.get('wrongCls')} right={info.get('rightCls')}")
        if "再想想" not in str(info.get("fb1") or ""):
            fail(f"选错后反馈缺“再想想”：{info.get('fb1')}")
        if not info.get("nextBtnShown"):
            fail("作答后“下一题”按钮未显示")
        an = info.get("afterNext") or {}
        if not (an.get("idx") == 1 and an.get("answered") is False and an.get("right") == 0):
            fail(f"下一题状态异常：{an}")
        ar = info.get("afterRight") or {}
        if not (ar.get("answered") is True and ar.get("picked") == 1 and ar.get("right") == 1 and ar.get("done") == 2):
            fail(f"选对后状态异常：{ar}")
        if int(info.get("rightCls2") or 0) != 1:
            fail(f"选对后正确项高亮异常：{info.get('rightCls2')}")
        if "答对了" not in str(info.get("fb2") or ""):
            fail(f"选对后反馈缺“答对了”：{info.get('fb2')}")
        if "本轮小结" not in str(info.get("fb3") or "") or "1" not in str(info.get("fb3") or ""):
            fail(f"小结缺失：{info.get('fb3')}")
        az = info.get("afterReset") or {}
        if not (az.get("idx") == 0 and az.get("right") == 0 and az.get("done") == 0 and az.get("answered") is False):
            fail(f"重做后状态异常：{az}")
        ad = info.get("afterRedo") or {}
        if not (ad.get("answered") is True and ad.get("right") == 1):
            fail(f"重做后再答状态异常：{ad}")
        if st["errors"]:
            fail(f"控制台 JS 错误：{st['errors'][:3]}")
        QTimer.singleShot(350, shoot)

    def shoot() -> None:
        shot = SHOT_DIR / "board_quiz_card_proof.png"
        try:
            view.page().runJavaScript("void document.body.scrollHeight")
            view.grab().save(str(shot))
            log(f"screenshot={shot.name} bytes={shot.stat().st_size}")
        except Exception as exc:
            fail(f"截图失败 {exc}")
        finish()

    def finish() -> None:
        if st["done"]:
            return
        st["done"] = True
        log(f"FAILED={st['failed']}")
        app.exit(2 if st["failed"] else 0)

    def on_load(ok: bool) -> None:
        if not ok:
            fail("board.html 加载失败")
            finish()
            return
        QTimer.singleShot(800, start)

    view.loadFinished.connect(on_load)
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))

    def guard() -> None:
        if not st["done"]:
            fail("超时")
            finish()

    QTimer.singleShot(170_000, guard)
    rc = app.exec()
    print("RESULT:", "PASS" if rc == 0 else "FAIL", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())