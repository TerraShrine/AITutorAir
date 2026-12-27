#!/usr/bin/env python3
"""QWebEngine 离线自检：统一滚动对话框 + 内嵌互动图 + 第二题立即刷新 + 长内容无限滚动。"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
HTML = HERE / "board.html"
GRAPH = {"type": "function_graph", "title": "内嵌函数图 y=x^2", "functions": [{"expr": "x^2", "label": "y=x^2"}],
         "points": [{"x": 1, "label": "(1,1)"}], "xrange": [-3, 3], "yrange": [-1, 8]}


def widget_block(spec):
    return "\n```widget\n" + json.dumps(spec, ensure_ascii=False) + "\n```\n"


def make_long(prefix, n=30):
    lines = [f"### 题目\n{prefix}题干：已知函数 $f(x)=x^2$，讨论它的性质。", "### 思路"]
    for i in range(1, n + 1):
        lines.append(f"第{i}步推导：由条件得到 $x_{{{i}}}$ 的关系，注意这里的关键变形与检验。")
    return "\n".join(lines) + "\n"


def main():
    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.resize(1280, 820)
    view.show()
    ctx = {"phase": 0, "ok": True}
    answers = {}

    def check(cond, msg):
        print(("PASS " if cond else "FAIL ") + msg, flush=True)
        if not cond:
            ctx["ok"] = False

    def js(code, cb):
        def _wrapped(res):
            if isinstance(res, str):
                try:
                    res = json.loads(res)
                except Exception:
                    pass
            cb(res)
        view.page().runJavaScript(code, _wrapped)

    def send(payload):
        view.page().runJavaScript("window.setBoard(" + json.dumps(payload, ensure_ascii=False) + ");")

    def fail(msg):
        print("[dialog-test] FAIL:", msg, flush=True)
        app.exit(1)

    def phase1_info(info):
        if not isinstance(info, dict):
            fail("JS 返回异常: " + repr(info)); return
        print("[dialog-test] phase1:", json.dumps(info, ensure_ascii=False), flush=True)
        check(info.get("overflowY") in ("auto", "scroll"), "对话框有独立纵向滚动容器（overflow-y:auto/scroll）")
        check(info.get("scrollH", 0) > info.get("clientH", 0) + 300, f"长内容自然延长可滚动 scrollH={info.get('scrollH')} clientH={info.get('clientH')}")
        check(info.get("scrollTopAfter", 0) > 100, f"滚动条可滚到下方 scrollTop={info.get('scrollTopAfter')}")
        check(abs(info.get("bodyH", 0) - info.get("innerH", 0)) <= 4, "整页不再撑破窗口（滚动只发生在对话框内）")
        check(info.get("fontSize", 0) >= 16.4, f"长内容保持可读字号 {info.get('fontSize')}px（不再压成小字）")
        check(info.get("widgets") == 1 and info.get("widgetInAnswer") and info.get("widgetInHost"), "互动函数图嵌在同一对话框的讲解正文里（#answer 内的 .widget-host）")
        check(info.get("hostBeforeAfter"), "互动图按模型输出顺序嵌在对应段落之间，而不是单独摆在外面")
        check(info.get("widgetErrors") == [], f"内嵌互动图无脚本错误 {info.get('widgetErrors')}")
        check(info.get("scrollW", 0) <= info.get("clientW", 0) + 2, "无横向滚动条")
        # phase 2: 第二题 loading 立即刷新
        ctx["phase"] = 2
        send({"question": "第二题：求函数的最小值", "loading": True, "timestamp": "23:45:01", "text": "", "final": True, "note": ""})
        QTimer.singleShot(450, lambda: js(JS_PHASE2, phase2_info))

    def phase2_info(info):
        if not isinstance(info, dict):
            fail("phase2 JS 返回异常: " + repr(info)); return
        print("[dialog-test] phase2:", json.dumps(info, ensure_ascii=False), flush=True)
        check(info.get("answerText", "") == "", "提出第二题时旧题讲解与图形立即清空（对话框刷新）")
        check(info.get("thinkingVisible") == "block", "刷新后显示“正在看题、列思路…”")
        check(info.get("widgets") == 0, "旧互动图也被刷新掉")
        check(info.get("scrollTop", 99) <= 1, "刷新后滚动条回到顶部")
        # phase 3: 第二题答案
        ctx["phase"] = 3
        text2 = "### 题目\n第二题题干\n### 思路\n第二题专属标记-ONLY-SECOND\n" + widget_block(GRAPH) + "### 启发\n图后说明：拖动点看最小值。"
        send({"question": "第二题：求函数的最小值", "text": text2, "final": True, "timestamp": "23:45:03", "note": "第二题"})
        QTimer.singleShot(650, lambda: js(JS_PHASE3, phase3_info))

    def phase3_info(info):
        if not isinstance(info, dict):
            fail("phase3 JS 返回异常: " + repr(info)); return
        print("[dialog-test] phase3:", json.dumps(info, ensure_ascii=False), flush=True)
        check(info.get("hasSecond") and not info.get("hasFirst"), "第二题答案替换了第一题内容")
        check(info.get("widgets") == 1 and info.get("widgetInAnswer"), "第二题的内嵌图形正常显示")
        check(abs(info.get("scrollTop", 99)) <= 1, "第二题显示完成后滚动条在顶部")
        # phase 4: 超长内容（200 段）可无限延长滚动
        ctx["phase"] = 4
        huge = "### 题目\n超长题\n" + "\n".join(f"步骤 {i}：这是一段很长的讲解说明，用来验证对话框可以无限向下延长。$x^{{{i}}}$" for i in range(1, 200))
        send({"question": "超长题", "text": huge, "final": True, "timestamp": "23:45:10", "note": "超长"})
        QTimer.singleShot(650, lambda: js(JS_PHASE4, phase4_info))

    def phase4_info(info):
        if not isinstance(info, dict):
            fail("phase4 JS 返回异常: " + repr(info)); return
        print("[dialog-test] phase4:", json.dumps(info, ensure_ascii=False), flush=True)
        check(info.get("scrollH", 0) > info.get("clientH", 0) * 4, f"超长内容页面持续延长 scrollH={info.get('scrollH')}")
        check(info.get("scrollTopAfter", 0) > info.get("clientH", 0) * 2, "滚动条可以一直滚到超长内容底部")
        check(info.get("bodyH", 0) <= info.get("innerH", 0) + 4, "超长内容仍只在对话框内滚动，不撑破应用窗口")
        view.grab().save("/tmp/dialog_scroll_test.png")
        print("[dialog-test] RESULT:", "PASS" if ctx["ok"] else "FAIL", flush=True)
        app.exit(0 if ctx["ok"] else 1)

    JS_PHASE1 = r"""
    (function(){
      var sc=document.getElementById('scroll'), ans=document.getElementById('answer');
      var hosts=ans.querySelectorAll('.widget-host');
      var host=hosts[0];
      var afterP=null; ans.querySelectorAll('p').forEach(function(p){ if(p.textContent.indexOf('图后说明')>=0) afterP=p; });
      var beforeP=null; ans.querySelectorAll('p').forEach(function(p){ if(p.textContent.indexOf('第一题专属标记')>=0) beforeP=p; });
      var hostBeforeAfter = !!(host && afterP && beforeP && (beforeP.compareDocumentPosition(host) & Node.DOCUMENT_POSITION_FOLLOWING) && (host.compareDocumentPosition(afterP) & Node.DOCUMENT_POSITION_FOLLOWING));
      var before=sc.scrollTop; sc.scrollTop=sc.scrollHeight;
      var out={
        overflowY:getComputedStyle(sc).overflowY, scrollH:sc.scrollHeight, clientH:sc.clientHeight,
        scrollTopAfter:sc.scrollTop, scrollW:sc.scrollWidth, clientW:sc.clientWidth,
        bodyH:document.body.scrollHeight, innerH:window.innerHeight,
        fontSize:parseFloat(getComputedStyle(ans).fontSize),
        widgets:document.querySelectorAll('.widget').length,
        widgetInAnswer:!!ans.querySelector('.widget'),
        widgetInHost:!!ans.querySelector('.widget-host .widget'),
        hostBeforeAfter:hostBeforeAfter, widgetErrors:window.__widgetErrors||[]
      };
      return JSON.stringify(out);
    })()
    """
    JS_PHASE2 = r"""
    (function(){
      var sc=document.getElementById('scroll'), ans=document.getElementById('answer'), th=document.getElementById('thinking');
      return JSON.stringify({answerText:ans.innerText.trim(),
              thinkingVisible:getComputedStyle(th).display, widgets:document.querySelectorAll('.widget').length,
              scrollTop:sc.scrollTop});
    })()
    """
    JS_PHASE3 = r"""
    (function(){
      var sc=document.getElementById('scroll'), ans=document.getElementById('answer');
      var txt=ans.innerText || '';
      return JSON.stringify({hasSecond:txt.indexOf('ONLY-SECOND')>=0, hasFirst:txt.indexOf('第一题专属标记')>=0,
              widgets:document.querySelectorAll('.widget').length, widgetInAnswer:!!ans.querySelector('.widget-host .widget'),
              scrollTop:sc.scrollTop, fontSize:getComputedStyle(ans).fontSize});
    })()
    """
    JS_PHASE4 = r"""
    (function(){
      var sc=document.getElementById('scroll'); sc.scrollTop=sc.scrollHeight;
      return JSON.stringify({scrollH:sc.scrollHeight, clientH:sc.clientHeight, scrollTopAfter:sc.scrollTop,
              bodyH:document.body.scrollHeight, innerH:window.innerHeight});
    })()
    """

    def loaded(ok):
        if not ok:
            fail("board.html 加载失败"); return
        text1 = ("### 题目\n第一题题干\n### 思路\n第一题专属标记-FIRST\n" + make_long("第一题", 26)
                 + widget_block(GRAPH) + "### 启发\n图后说明：这一句应该出现在互动图之后。\n")
        send({"question": "第一题：已知函数 f(x)=x^2", "text": text1, "final": True, "timestamp": "23:45:00", "note": "第一题"})
        QTimer.singleShot(900, lambda: js(JS_PHASE1, phase1_info))

    view.loadFinished.connect(loaded)
    view.load(QUrl.fromLocalFile(str(HTML)))
    rc = app.exec()
    sys.exit(rc)


if __name__ == "__main__":
    main()
