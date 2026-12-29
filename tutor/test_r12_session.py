#!/usr/bin/env python3
"""r11 问题 2 离线自检：同一会话内白板追加延续，不清空旧题/旧讲解。

A. 离屏 QWebEngine 跑 board.html：
   - 第一条问答 append 渲染；
   - 追问 loading 占位阶段：旧题块仍在 DOM，占位不遮/不清旧内容；
   - 第二条问答 append：旧题目与旧讲解保留，新块挂到末尾；
   - 只有 mode=clear（结束/手动清场）才整体清空。
B. 引擎上下文：同一 session 连续两题 + 跨题引用（“上面第二题”），历史题干仍进消息上下文。

运行：
    QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tutor/test_r11_session.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402

import board  # noqa: E402
from session_store import SessionStore  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


P1_Q = "第7题 · 已知 f(x)=x²−2ax+3（a 为常数）"
P1_T = "【题干】第7题 · 已知 f(x)=x²−2ax+3（a 为常数）\n\n### 思路\n配方得 f(x)=(x−a)²+3−a²，先看对称轴位置。\n"
P2_Q = "上面第二题 · 接着讨论特殊情形"
P2_T = "【题干】上面第二题 · 接着讨论特殊情形\n\n### 思路\n承接上一题，分 a≥1 与 a<1 两种情况讨论边界。\n"

SNAP_JS = (
    "JSON.stringify({q: document.querySelectorAll('#answer .qblock').length,"
    "blocks: document.querySelectorAll('#answer .answer-block').length,"
    "old: document.getElementById('answer').innerText.indexOf('第7题') >= 0,"
    "new: document.getElementById('answer').innerText.indexOf('承接上一题') >= 0,"
    "thinking: getComputedStyle(document.getElementById('thinking')).display !== 'none',"
    "stream: document.querySelectorAll('#answer .stream-live').length,"
    "stext: (document.querySelector('#answer .stream-live')||{innerText:''}).innerText})"
)


def main() -> int:
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()

    state = {"done": False}

    def finish(*_):
        if state["done"]:
            return
        state["done"] = True
        app.quit()

    def read_snap(cb, tries: int = 40):
        def res(got):
            if got is None:
                if tries > 0:
                    QTimer.singleShot(100, lambda: read_snap(cb, tries - 1))
                else:
                    cb(None)
                return
            try:
                cb(json.loads(got))
            except Exception:
                cb(None)
        view.page().runJavaScript(SNAP_JS, res)

    def push(payload: dict) -> None:
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")

    def wait_until(cond: str, cb, tries: int = 60):
        def res(got):
            ok = False
            try:
                ok = bool(json.loads(got))
            except Exception:
                ok = False
            if ok:
                cb()
            elif tries > 0:
                QTimer.singleShot(100, lambda: wait_until(cond, cb, tries - 1))
            else:
                finish()
        view.page().runJavaScript("JSON.stringify(" + cond + ")", res)

    # ---- A. DOM 追加链路 ----
    def after_ready():
        # 1) 第一条问答（append）
        push({"question": P1_Q, "text": P1_T, "final": True, "mode": "append",
              "loading": False, "timestamp": "2026-12-28 10:00", "note": "r11 自检①"})
        wait_until("document.querySelectorAll('#answer .qblock').length === 1", step2)

    def step2():
        read_snap(lambda r: check("首条问答：第7题题干已渲染", bool(r and r.get("old")),
                                  f"snap={r}"))
        # 2) 追问 loading 占位：旧块必须保留，占位出现在末尾
        push({"question": P2_Q, "loading": True, "mode": "append",
              "text": "", "final": True, "timestamp": "", "note": "r11 自检②"})
        QTimer.singleShot(200, step3)

    def step3():
        read_snap(lambda r: _step3(r))

    def _step3(r):
        r = r or {}
        check("loading 阶段：旧题块未被清空（第7题仍在）", bool(r.get("old")), f"qblocks={r.get('q')}")
        check("loading 阶段：旧 qblock 数量不变（占位不顶替旧内容）", int(r.get("q") or 0) == 1,
              f"qblocks={r.get('q')}")
        check("loading 阶段：显示轻量思考占位", bool(r.get("thinking")), f"thinking={r.get('thinking')}")

        # 3) 第二条问答 append：旧内容保留，新块追加末尾
        push({"question": P2_Q, "text": P2_T, "final": True, "mode": "append",
              "loading": False, "timestamp": "2026-12-28 10:01", "note": "r11 自检③"})
        wait_until("document.querySelectorAll('#answer .qblock').length === 2", step4)

    def step4():
        read_snap(lambda r: _step4(r))

    def _step4(r):
        r = r or {}
        check("第二条问答追加：旧第7题题干/讲解仍保留", bool(r.get("old")), f"qblocks={r.get('q')}")
        check("第二条问答追加：新讲解已挂到末尾", bool(r.get("new")), "")
        check("白板内存在两个问答块（旧+新）", int(r.get("q") or 0) == 2,
              f"qblocks={r.get('q')} answer-blocks={r.get('blocks')}")

        # 3b) 流式兜底分片（非 final，mode=append）：只写末尾临时块，旧块保持不动
        push({"question": "流式题", "text": "【题干】流式题\n\n### 思路\n流式分片一", "final": False,
              "mode": "append", "timestamp": "", "note": "正在生成…"})
        wait_until("document.querySelectorAll('#answer .stream-live').length === 1", step4b)

    def step4b():
        read_snap(lambda r: _step4b(r))

    def _step4b(r):
        r = r or {}
        check("流式分片：旧第7题与新第2题块都未被清空", bool(r.get("old")) and bool(r.get("new")), f"qblocks={r.get('q')}")
        check("流式分片：只在末尾出现 1 个临时块", int(r.get("stream") or 0) == 1,
              f"stream={r.get('stream')} qblocks={r.get('q')}")
        check("流式分片：临时块显示分片内容", "流式分片一" in str(r.get("stext") or ""), "")
        push({"question": "流式题", "text": "【题干】流式题\n\n### 思路\n流式分片一 流式分片二", "final": False,
              "mode": "append", "timestamp": "", "note": "正在生成…"})
        QTimer.singleShot(250, step4c)

    def step4c():
        read_snap(lambda r: _step4c(r))

    def _step4c(r):
        r = r or {}
        check("流式分片递增：仍只有 1 个临时块，不重复追加", int(r.get("stream") or 0) == 1 and int(r.get("q") or 0) == 3,
              f"stream={r.get('stream')} qblocks={r.get('q')}")
        check("流式分片递增：临时块内容已更新", "流式分片二" in str(r.get("stext") or ""), "")
        push({"question": "流式题", "text": "【题干】流式题\n\n### 思路\n流式完成", "final": True,
              "mode": "append", "loading": False, "timestamp": "", "note": "r11 自检·流式收官"})
        wait_until("document.querySelectorAll('#answer .stream-live').length === 0 && document.querySelectorAll('#answer .qblock').length === 3", step4d)

    def step4d():
        read_snap(lambda r: _step4d(r))

    def _step4d(r):
        r = r or {}
        check("流式 final 落地：临时块被最终块替换（无重复）", int(r.get("stream") or 0) == 0 and int(r.get("q") or 0) == 3,
              f"stream={r.get('stream')} qblocks={r.get('q')}")
        check("流式 final 落地：旧内容仍在", bool(r.get("old")) and bool(r.get("new")), "")

        # 4) 只有 clear 才整体清空
        push({"status": "", "text": "", "final": True, "mode": "clear",
              "timestamp": "", "question": ""})
        wait_until("document.querySelectorAll('#answer .qblock').length === 0", step5)

    def step5():
        read_snap(lambda r: _step5(r))

    def _step5(r):
        r = r or {}
        check("结束/清场后：白板整体清空", int(r.get("q") or 0) == 0 and not r.get("old"),
              f"qblocks={r.get('q')}")
        part_b()
        finish()

    # ---- B. 引擎上下文：跨题引用历史不丢 ----
    def part_b():
        with tempfile.TemporaryDirectory(prefix="skydive_r11_session_") as td:
            base = Path(td)
            cfg = dict(board.DEFAULT_CONFIG)
            cfg.update({"session_enabled": True, "wake_mode": True, "voice_reply": False,
                        "session_synthesis_delay_s": 60.0})
            eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
            eng.api_key = ""
            eng._write_request_log = lambda rec: None  # type: ignore
            eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore
            eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)

            sid = eng.store.start_session()["id"]
            eng.store.record_user(sid, "question", "第7题 求 f(x) 在 [0,3] 上的最小值")
            eng.store.record_assistant(sid, "answer", "配方得 f(x)=(x-a)²+3-a²，讨论对称轴。")
            eng.store.record_user(sid, "question", "第8题 物体匀速直线运动，求 10 秒内位移")
            eng.store.record_assistant(sid, "answer", "位移 x=v0t+½at²，代入数值即可。")

            msgs = eng._build_messages("刚才上面第二题接着往下讲", "", None,
                                       session_id=sid, send_images=False)

            def _msg_text(m: dict) -> str:
                c = m.get("content")
                if isinstance(c, list):
                    return " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                return str(c or "")

            blob = "\n".join(_msg_text(m) for m in msgs)
            check("跨题引用：第7题历史题干仍在上下文", "第7题" in blob, "")
            check("跨题引用：第8题历史题干仍在上下文", "第8题" in blob, "")
            check("追问本身进入上下文", "上面第二题" in blob, "")

    view.loadFinished.connect(lambda ok: QTimer.singleShot(300, after_ready if ok else finish))
    view.load(QUrl.fromLocalFile(str(HERE / "board.html")))
    QTimer.singleShot(15000, finish)
    app.exec()

    fails = [n for n, ok, _ in results if not ok]
    print("RESULT:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
