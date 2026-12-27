#!/usr/bin/env python3
"""历史回看对话框（log 回滚）：只做展示与选择，数据由 SessionStore / build_history_entries 提供。

本轮整改：
- 旧记录统一清洗（不再显示 K2 / L1b / 【诊断】等旧编号），与主窗口视觉一致；
- 选中“单次快答”时，右侧同时回看当时看到的原始题图（红框定位）和过程小区域放大图（若已落盘）。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QImage, QTextDocument
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QSplitter, QTextBrowser,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

try:
    import socratic
except Exception:  # pragma: no cover - 独立导入时兜底
    socratic = None  # type: ignore[assignment]


class HistoryDialog(QDialog):
    """按 session 列出曾经问过的问题与解答；选中即可回看并推到白板。"""

    @staticmethod
    def _readable(text: str) -> str:
        raw = re.sub(r"```widget[ \t]*\n[\s\S]*?```", "\n[互动图形：显示到白板可动手操作]\n", str(text or ""))
        if socratic is not None:
            raw = socratic.clean_history(raw)
        return raw.replace("\r\n", "\n").strip()

    @staticmethod
    def _short(text: str, n: int = 46) -> str:
        s = re.sub(r"\s+", " ", str(text or "")).strip()
        return s if len(s) <= n else s[: n - 1] + "…"

    def __init__(self, store, parent=None, on_show: Callable[[dict[str, Any]], None] | None = None,
                 entries_fn: Callable[[Any], list[dict[str, Any]]] | None = None,
                 on_continue: Callable[[dict[str, Any]], None] | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.on_show = on_show
        self.on_continue = on_continue
        self.entries_fn = entries_fn
        self._payload: dict[str, Any] | None = None
        self._img_cache: dict[str, QImage] = {}
        self.setWindowTitle("历史回看 · AITutorAir")
        self.resize(940, 620)
        self.setStyleSheet("""
            QDialog { background:#f4f6fb; }
            QLabel { color:#4b5563; font-family:"PingFang SC"; font-size:12px; }
            QTreeWidget { background:#ffffff; border:1px solid #e2e8f3; border-radius:10px;
                          font-family:"PingFang SC"; font-size:12px; alternate-background-color:#f8faff; outline:none; }
            QTreeWidget::item { padding:3px 2px; }
            QTreeWidget::item:selected { background:#e6edff; color:#1f3fb8; }
            QTextBrowser { background:#ffffff; border:1px solid #e2e8f3; border-radius:10px; padding:8px;
                           font-family:"PingFang SC"; font-size:13px; color:#1f2937; }
            QPushButton { border:none; border-radius:8px; padding:6px 12px; font-family:"PingFang SC";
                          font-size:12px; font-weight:600; background:#eef2ff; color:#2848c7; }
            QPushButton:hover { background:#dfe5ff; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        tip = QLabel("左边选一条历史记录，右边回看当时的问题与解答；“显示到白板”=只回看；“继续讨论此题”=回到这道题继续讨论。")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        split = QSplitter(Qt.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["时间", "会话 / 问题"])
        self.tree.setAlternatingRowColors(True)
        self.tree.setColumnWidth(0, 112)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Fixed)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(False)
        split.addWidget(self.tree)
        split.addWidget(self.preview)
        split.setSizes([370, 540])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_continue = QPushButton("继续讨论此题")
        self.btn_continue.setToolTip("回到这道历史问题；关掉历史窗后，说「加特林 + 你的新要求」就会带着原问题与原解答继续讨论")
        self.btn_show = QPushButton("显示到白板")
        self.btn_close = QPushButton("关闭")
        row.addWidget(self.btn_continue)
        row.addWidget(self.btn_show)
        row.addWidget(self.btn_close)
        lay.addLayout(row)
        self.tree.currentItemChanged.connect(self._on_select)
        self.tree.itemDoubleClicked.connect(lambda *a: self._show())
        self.btn_continue.clicked.connect(self._continue)
        self.btn_show.clicked.connect(self._show)
        self.btn_close.clicked.connect(self.accept)
        self.reload()

    def reload(self) -> None:
        self.tree.clear()
        self._payload = None
        self.preview.setPlainText("")
        entries = self.entries_fn(self.store) if callable(self.entries_fn) else []
        for idx, entry in enumerate(entries):
            top = QTreeWidgetItem([entry["when"], f"【{entry['tag']}】{self._short(entry['title'], 42)}"])
            top.setData(0, Qt.UserRole, dict(entry["payload"]))
            top.setToolTip(1, str(entry["title"]))
            self.tree.addTopLevelItem(top)
            first_child = None
            for ch in entry["children"]:
                child = QTreeWidgetItem([ch["ts"], ch["label"]])
                child.setData(0, Qt.UserRole, dict(ch["payload"]))
                child.setToolTip(1, str(ch["payload"].get("question") or ""))
                top.addChild(child)
                if first_child is None or "整段打通" in ch["label"]:
                    first_child = child
            top.setExpanded(bool(top.childCount()) and idx < 2)
            if idx == 0 and first_child is not None:
                self.tree.setCurrentItem(first_child)
                first_child.setSelected(True)
        if not entries:
            self.preview.setPlainText("暂无历史记录。")

    def _img_html(self, path: str, label: str, max_w: int = 320) -> str:
        """把落盘的题图/过程小截图作为资源嵌入预览（读不到返回空串）。"""
        p = Path(str(path or ""))
        if not str(path or "") or not p.is_file():
            return ""
        key = str(p)
        img = self._img_cache.get(key)
        if img is None:
            img = QImage(key)
            if img.isNull():
                return ""
            self._img_cache[key] = img
        w = min(max_w, max(120, img.width()))
        self.preview.document().addResource(QTextDocument.ImageResource, QUrl("hist-img://" + key), img)
        esc = (label or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return (f'<div style="color:#5c6a82;font-size:11px;margin:6px 0 2px 0;">{esc}</div>'
                f'<img src="hist-img://{key}" width="{w}" /><br/>')

    def _on_select(self, cur, prev) -> None:
        if cur is None:
            return
        payload = cur.data(0, Qt.UserRole)
        if not isinstance(payload, dict):
            return
        self._payload = payload
        q = self._readable(str(payload.get("question") or ""))
        a = self._readable(str(payload.get("text") or ""))
        when = str(payload.get("timestamp") or "")

        def esc(t: str) -> str:
            return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")

        body = [
            f'<div style="color:#8a96ab;font-size:11px;">时间：{esc(when)}</div>',
            '<div style="color:#254fc7;font-weight:700;margin:8px 0 2px 0;">【问题】</div>',
            f'<div>{esc(q) or "（无）"}</div>',
        ]
        crop_html = self._img_html(str(payload.get("crop_path") or ""), "原始题图（红框=当时定位的小区域）", 300)
        reg_html = self._img_html(str(payload.get("region_path") or ""), "解题过程小区域", 300)
        if crop_html or reg_html:
            body.append('<div style="color:#254fc7;font-weight:700;margin:10px 0 2px 0;">【当时看到的原图】</div>')
            body.append(crop_html + reg_html)
        body.append('<div style="color:#254fc7;font-weight:700;margin:10px 0 2px 0;">【解答】</div>')
        body.append(f'<div>{esc(a)}</div>')
        self.preview.setHtml("".join(body))

    def _show(self) -> None:
        if self._payload and callable(self.on_show):
            self.on_show(self._payload)
            self.accept()

    def _continue(self) -> None:
        if not self._payload:
            return
        cb = self.on_continue or self.on_show
        if callable(cb):
            cb(self._payload)
            self.accept()