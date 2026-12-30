#!/usr/bin/env python3
"""LiveBook 活页课本内置集成自检（r13）。

覆盖：
1. 资源完整性：33 册 / 240 张可见活页 / kit 基础组件 / 上游许可与 NOTICE；
2. 本地静态服务：白板、LiveBook 首页、/assets 资源、SPA 路由与路径穿越防护；
3. 题面匹配与提示注入：物理（newtoncart）/化学（titration）/数学（fanbili）命中正确 lesson；
4. 白板 UI：HTTP 模式下挂载 livebook 组件，卡片显示、内嵌 iframe URL 正确、全屏书架覆盖层可开合。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import interaction_skills as isk  # noqa: E402
import livebook_server as lbs  # noqa: E402
import board  # noqa: E402

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


# ---------- 1. 资源完整性 ----------
lb = HERE / "livebook"
catalog = json.loads((lb / "catalog.json").read_text(encoding="utf-8"))
entries = catalog.get("entries") or []
check(catalog.get("books") == 33, f"目录覆盖 33 册教材（{catalog.get('books')}）")
check(len(entries) == 240, f"可见活页 240 张（{len(entries)}）")
by_subj: dict[str, int] = {}
for e in entries:
    by_subj[e["subject"]] = by_subj.get(e["subject"], 0) + 1
check(by_subj == {"物理": 101, "化学": 75, "数学": 12, "地理": 32, "英语": 20},
      f"分科数量：{by_subj}")
required = {"id", "title", "subject", "book", "book_title", "fig", "summary", "keywords"}
check(all(required.issubset(e.keys()) for e in entries), "目录每条含 id/title/subject/book/fig/summary/keywords")
check((lb / "dist" / "index.html").exists(), "LiveBook 构建产物 index.html 存在")
check((lb / "dist" / "assets").is_dir() and len(list((lb / "dist" / "assets").glob("*.js"))) >= 5,
      "LiveBook/assets 构建脚本存在")
kit = lb / "upstream" / "src" / "lessons" / "kit"
check(kit.is_dir() and len(list(kit.rglob("*"))) >= 200,
      f"LiveBook kit 基础组件源码在仓库内（{len(list(kit.rglob('*')))} 个文件）")
lessons_src = lb / "upstream" / "src" / "lessons"
check(lessons_src.is_dir() and len(list(lessons_src.glob("*.js"))) >= 240,
      f"LiveBook 课例源码快照存在（{len(list(lessons_src.glob('*.js')))} 个）")
lic = (lb / "LICENSE").read_text(encoding="utf-8")
check("CC BY-NC-SA 4.0" in lic and "derekfuture" in lic, "LiveBook LICENSE 保留署名与 CC BY-NC-SA 4.0")
notice = (lb / "NOTICE.md").read_text(encoding="utf-8")
check("非商业" in notice and "相同方式共享" in notice and "derekfuture" in notice,
      "NOTICE 说明署名、非商业、相同方式共享与上游来源")
root_notice = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
check("tutor/livebook/" in root_notice and "CC BY-NC-SA 4.0" in root_notice,
      "根 THIRD_PARTY_NOTICES 声明内置 LiveBook 的非商业许可")
check("livebook" in board.WIDGET_TYPES, "board.py WIDGET_TYPES 含 livebook")
html = (HERE / "board.html").read_text(encoding="utf-8")
check('"livebook"' in html and 'widgets/livebook.js' in html and 'livebook/catalog.js' in html,
      "board.html 注册 livebook 组件并加载 catalog/脚本")
check("livebook_server.ensure_server()" in (HERE / "board.py").read_text(encoding="utf-8"),
      "board.py 启动时调用 livebook_server.ensure_server()")
check("interaction_skills.livebook_block(" in (HERE / "board.py").read_text(encoding="utf-8"),
      "board.py 提示词拼装处调用 interaction_skills.livebook_block()")

# ---------- 2. 本地静态服务 ----------
port = lbs.ensure_server()
check(bool(port), f"LiveBook 本地服务启动（port={port}）")
if port:
    base = f"http://127.0.0.1:{port}"

    def get(path: str) -> tuple[int, bytes, str]:
        try:
            with urllib.request.urlopen(base + path, timeout=8) as r:
                return r.status, r.read(), str(r.headers.get("Content-Type") or "")
        except urllib.error.HTTPError as e:
            return e.code, b"", ""

    code, data, ctype = get("/__board/board.html")
    check(code == 200 and "WIDGET_TYPES" in data.decode("utf-8", "ignore") and "text/html" in ctype,
          "服务 /__board/board.html 返回白板 HTML")
    code, data, ctype = get("/__board/widgets/livebook.js")
    check(code == 200 and b"register(\"livebook\"" in data and "javascript" in ctype,
          "服务 /__board/widgets/livebook.js 返回组件 JS")
    code, data, _ = get("/__board/livebook/catalog.js")
    check(code == 200 and b"LIVEBOOK_CATALOG" in data, "服务 /__board/livebook/catalog.js 返回课例索引")
    code, data, ctype = get("/livebook/index.html")
    check(code == 200 and b"id=\"loader\"" in data and "text/html" in ctype,
          "服务 /livebook/index.html 返回 LiveBook 首页")
    js_files = sorted((lb / "dist" / "assets").glob("*.js"))
    if js_files:
        code, data, ctype = get("/assets/" + js_files[0].name)
        check(code == 200 and len(data) > 1000 and "javascript" in ctype,
              f"服务 /assets/{js_files[0].name} 返回构建脚本")
    code, data, _ = get("/physics/pep/compulsory-1")
    check(code == 200 and b"id=\"loader\"" in data, "SPA 路由 /physics/... 回退 index.html")
    code, _, _ = get("/__board/widgets/../board.py")
    check(code == 404, "路径穿越 /__board/widgets/../board.py 返回 404")

# ---------- 3. 题面匹配与提示注入 ----------
cases = [
    ("探究加速度与力、质量的关系，小车纸带实验", "newtoncart", "wuli-hs1"),
    ("强酸与强碱的中和滴定实验，锥形瓶和滴定管怎么用", "titration", "huaxue-hsx1"),
    ("反比例函数的图象为什么是双曲线", "fanbili", "shuxue-9s"),
]
for q, want_id, want_book in cases:
    ms = isk.livebook_matches(q)
    got = ms[0][1] if ms else {}
    check(got.get("id") == want_id and got.get("book") == want_book,
          f"livebook_matches({q[:12]}…) → {want_id}/{want_book}（实际 {got.get('id')}/{got.get('book')}）")
blk = isk.livebook_block("探究加速度与力、质量的关系，小车纸带实验")
check("newtoncart" in blk and '"type":"livebook"' in blk and "240" in blk,
      "livebook_block 注入匹配课例与 livebook JSON 契约")
check(len(blk) <= 680, f"livebook_block 长度 ≤680（{len(blk)}）")
check(isk.livebook_block("你好") == "", "无学科线索时 livebook_block 返回空串")

# ---------- 4. 白板 UI（HTTP 模式） ----------
if port:
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtWidgets import QApplication
    from PySide6.QtWebEngineWidgets import QWebEngineView

    app = QApplication.instance() or QApplication(sys.argv[:1])
    view = QWebEngineView()
    view.resize(1200, 900)
    js_errors: list[str] = []
    view.page().javaScriptConsoleMessage = lambda level, msg, line, src: (  # type: ignore[method-assign]
        js_errors.append(f"{msg} @{src}:{line}") if int(level) >= 2 and msg else None)
    st: dict = {"loaded": False, "probe": None}
    view.loadFinished.connect(lambda ok: (st.__setitem__("loaded", bool(ok)), QTimer.singleShot(700, lambda: _mount())))  # type: ignore[assignment]

    def _js(code: str, cb) -> None:  # noqa: ANN001
        view.page().runJavaScript(code, cb)

    def _mount() -> None:
        payload = {"text": "```widget\n" + json.dumps({
            "type": "livebook", "title": "探究加速度与力、质量的关系",
            "lesson": "newtoncart", "book": "wuli-hs1", "subject": "物理",
            "note": "拖垫块平衡阻力→只改拉力→只改质量→纸带打点"
        }, ensure_ascii=False) + "\n```", "final": True, "timestamp": "", "question": ""}
        _js("window.setBoard(" + json.dumps(payload, ensure_ascii=True) + ");", lambda *_: None)
        QTimer.singleShot(500, _inspect)

    def _inspect() -> None:
        code = ("(function(){var b=document.querySelector('.lbx-wrap');var l=b&&b.__livebook;"
                "if(l){l.open();}"
                "var m=window.openLivebookLab && (window.openLivebookLab('ohm','wuli-9'),document.getElementById('lb-modal'));"
                "return JSON.stringify({count:document.querySelectorAll('.lbx-wrap').length,"
                "lesson:l&&l.lesson,book:l&&l.book,url:l&&l.url,open:l&&l.isOpen(),"
                "ifr:l&&l.iframe&&l.iframe.getAttribute('src'),"
                "modalOpen:m&&m.style.display,modalSrc:m&&m.querySelector('#lb-modal-frame')&&m.querySelector('#lb-modal-frame').getAttribute('src'),"
                "errs:(window.__widgetErrors||[]).slice()});})()")
        def _cb(res) -> None:  # noqa: ANN001
            try:
                st["probe"] = json.loads(res) if isinstance(res, str) else {}
            except Exception:
                st["probe"] = {}
            QTimer.singleShot(250, app.quit)
        _js(code, _cb)

    view.load(QUrl(lbs.board_url(port)))
    t0 = time.time()
    while not (st.get("probe") is not None) and time.time() - t0 < 25:
        app.processEvents()
        time.sleep(0.02)
    pr = st.get("probe") or {}
    check(st.get("loaded") is True, "HTTP 模式下 board.html 加载成功")
    check(pr.get("count") == 1 and pr.get("lesson") == "newtoncart" and pr.get("book") == "wuli-hs1",
          f"livebook 组件渲染并识别课例（{pr.get('lesson')}/{pr.get('book')}）")
    check(str(pr.get("url") or "").endswith("/livebook/index.html?book=wuli-hs1#live=newtoncart"),
          f"内嵌实验 URL 指向 LiveBook 课例（{pr.get('url')}）")
    check(pr.get("open") is True and "live=newtoncart" in str(pr.get("ifr") or ""),
          "点击「打开互动实验」后 iframe src 正确")
    check(pr.get("modalOpen") == "flex" and "book=wuli-9" in str(pr.get("modalSrc") or "")
          and "live=ohm" in str(pr.get("modalSrc") or ""),
          f"全屏书架覆盖层打开正确课例（{pr.get('modalSrc')}）")
    check(not (pr.get("errs") or []), f"livebook 组件无 __widgetErrors（{pr.get('errs')}）")
    check(not js_errors, f"HTTP 白板无 JS 错误（{js_errors[:2]}）")

lbs.stop_server()
passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)