#!/usr/bin/env python3
"""离线自检：历史回看对话框（树形列表、预览、双击/按钮回看 payload）。"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import board
from session_store import combine_session_question, SessionStore
from history_dialog import HistoryDialog

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


app = QApplication(sys.argv)
with tempfile.TemporaryDirectory(prefix="skydive_history_gui_") as td:
    base = Path(td)
    store = SessionStore(base / "sessions.json", base / "empty", backfill=False)
    # 会话 1：有单次快答 + 整段打通
    s1 = store.start_session()["id"]
    store.record_user(s1, "question", "二次方程两根都大于1怎么做")
    store.record_assistant(s1, "answer", "### 题目\n单次快答内容", seconds=2.1, question="二次方程两根都大于1怎么做")
    store.record_user(s1, "supplement", "用步骤图讲清分类讨论")
    comb = combine_session_question("二次方程两根都大于1怎么做", ["用步骤图讲清分类讨论"])
    store.record_assistant(s1, "synthesis", "### 题目\n整段打通内容\n```widget\n{\"type\":\"flowchart\",\"steps\":[{\"title\":\"看条件\"}]}\n```", seconds=5.2, question=comb)
    store.close_session(s1, "end")
    # 会话 2：只有一次快答
    s2 = store.start_session()["id"]
    store.record_user(s2, "question", "几何题第二问怎么添辅助线")
    store.record_assistant(s2, "answer", "### 题目\n第二问快答内容", seconds=2.0, question="几何题第二问怎么添辅助线")

    shown: list[dict] = []
    dlg = HistoryDialog(store, None, lambda payload: shown.append(payload), board.build_history_entries)
    dlg.show()
    app.processEvents()
    check(dlg.tree.topLevelItemCount() == 2, f"历史列表显示 2 个会话（实际 {dlg.tree.topLevelItemCount()}）")
    check("几何题第二问怎么添辅助线" in dlg.tree.topLevelItem(0).text(1),
          "最新会话排在最上面（只有单次快答的会话 2）")
    top_done = None; top_single = None
    for i in range(dlg.tree.topLevelItemCount()):
        it = dlg.tree.topLevelItem(i)
        if "已打通" in it.text(1): top_done = it
        elif "会话" in it.text(1): top_single = it
    check(top_done is not None and top_done.childCount() == 2, "已打通会话含 2 个子项（单次快答+整段打通）")
    labels = [top_done.child(i).text(1) for i in range(top_done.childCount())] if top_done else []
    check(any("整段打通版" in x for x in labels) and any("单次快答" in x for x in labels), f"子项标签正确：{labels}")
    # 选中会话 1 的整段打通版子项 → 右侧预览
    done_child = [top_done.child(i) for i in range(top_done.childCount()) if "整段打通" in top_done.child(i).text(1)][0]
    dlg.tree.setCurrentItem(done_child)
    app.processEvents()
    prev = dlg.preview.toPlainText()
    check("【问题】" in prev and "用步骤图讲清分类讨论" in prev and "整段打通内容" in prev and "[互动图形" in prev,
          "选中整段打通版可预览问题+解答（widget 用提示替代，不泄漏 JSON）")
    # 点选会话 2 的单次快答 → 预览切换并显示到白板
    single_child = top_single.child(0)
    dlg.tree.setCurrentItem(single_child)
    app.processEvents()
    prev2 = dlg.preview.toPlainText()
    check("几何题第二问怎么添辅助线" in prev2 and "第二问快答内容" in prev2, "点选历史问题可回看当时问题+解答")
    dlg._show()
    app.processEvents()
    check(bool(shown) and "第二问快答内容" in shown[-1].get("text", "") and shown[-1].get("question") == "几何题第二问怎么添辅助线",
          "“显示到白板”返回正确 payload（问题+解答+备注）")
    dlg.close()

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
