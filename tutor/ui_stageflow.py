#!/usr/bin/env python3
"""第四轮整改 UI 组件：可点击题图标签 + 五阶段“上传下达”状态流（矢量绘制）。

状态语义（按用户指示）：
-  receive  接收：麦克风正在收音（耳朵/声波）。
-  convert  转换：本地 ASR 语音转文字；未听到“加特林”不上行。
-  process  处理：调用云端 LLM（LLM 图标）解读当前题目。
-  downlink 下发：LLM 结论回来。
-  execute  执行：渲染交互页面 / 给出提示。

只由引擎真实事件驱动（set_stage），不做定时假动画：当前阶段高亮 + 流动小点只表示
“这个阶段正在进行中”，阶段切换全部来自 ASR/请求/答案/白板渲染事件。

布局自适应：宽度 < 220px 时画成窄列纵向流（嵌入中缝设置篮）；否则画成横向流程条。
独立成模块便于单元测试（test_round3_ui.py 直接实例化 StageFlow 验证真实事件驱动的阶段推进）。
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QLabel, QWidget


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        try:
            if event.button() == Qt.LeftButton:
                self.clicked.emit()
        finally:
            super().mousePressEvent(event)


class StageFlow(QWidget):
    """五阶段“上传下达”状态流（矢量绘制）：接收 → 转换 → 处理 → 下发 → 执行。"""

    STAGES = [("receive", "接收"), ("convert", "转换"), ("process", "处理"),
              ("downlink", "下发"), ("execute", "执行")]
    ORDER = ["receive", "convert", "process", "downlink", "execute"]
    # 各阶段一句话说明（tooltip / 紧凑模式详情）
    DETAIL = {
        "receive": "麦克风正在收音",
        "convert": "本地语音转文字（未听到唤醒词不上行）",
        "process": "调用云端 LLM 解读",
        "downlink": "LLM 结论下发回来",
        "execute": "渲染交互页面并给出提示",
    }

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("stageFlow")
        self.current = "idle"
        self.done: set[str] = set()
        self._detail = ""
        self._phase = 0.0
        self._anim = QTimer(self)
        self._anim.setInterval(105)
        self._anim.timeout.connect(self._on_anim)
        self.setMinimumWidth(150)
        self.setMinimumHeight(88)
        self.setToolTip("上传下达状态流（真实事件驱动）：接收（麦克风收音）→ 转换（本地 ASR，未听到“加特林”不上行）"
                        "→ 处理（云端 LLM）→ 下发（结论回来）→ 执行（渲染交互页面/提示）。"
                        "另有一条静默式上行：后台定时把卷面截图作上下文准备，不主动回答。")

    def _on_anim(self) -> None:
        self._phase = (self._phase + 0.085) % 1.0
        self.update()

    def set_stage(self, stage: str, detail: str = "") -> None:
        stage = stage if stage in self.ORDER else "idle"
        self._detail = detail or ""
        if stage == "idle":
            self.current = "idle"
            self.done = set()
            self._anim.stop()
        else:
            idx = self.ORDER.index(stage)
            self.done = set(self.ORDER[:idx])
            self.current = stage
            if not self._anim.isActive():
                self._anim.start()
        self.setAccessibleName("状态流：" + self.current)
        self.update()

    # ---------- 矢量图标 ----------
    def _icon(self, p: QPainter, kind: str, cx: int, cy: int, color: QColor, s: float = 1.0) -> None:
        pen = QPen(color, 1.7 * s)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if kind == "receive":  # 耳朵 + 声波
            p.drawArc(cx - 11 * s, cy - 5 * s, 12 * s, 10 * s, 300 * 16, 140 * 16)
            p.drawArc(cx - 11 * s, cy - 10 * s, 19 * s, 19 * s, 300 * 16, 140 * 16)
            p.setBrush(color)
            p.drawEllipse(cx - 3 * s, cy - 2 * s, 4 * s, 4 * s)
        elif kind == "convert":  # 声波 → 文字行（ASR）
            p.drawLine(cx - 9 * s, cy - 5 * s, cx - 4 * s, cy - 5 * s)
            p.drawLine(cx - 9 * s, cy, cx - 2 * s, cy)
            p.drawLine(cx - 9 * s, cy + 5 * s, cx - 4 * s, cy + 5 * s)
            for dx in (1, 5, 9):
                p.drawLine(cx + dx * s, cy - 6 * s, cx + dx * s, cy + 6 * s)
        elif kind == "process":  # LLM：云 + 内部芯片小块
            p.drawArc(cx - 9 * s, cy - 9 * s, 10 * s, 10 * s, 90 * 16, 180 * 16)
            p.drawArc(cx - 3 * s, cy - 11 * s, 12 * s, 12 * s, 0, 180 * 16)
            p.drawLine(cx - 6 * s, cy - 2 * s, cx + 6 * s, cy - 2 * s)
            p.drawRoundedRect(cx - 4 * s, cy + 1 * s, 8 * s, 5 * s, 1.5, 1.5)
            f = QFont("PingFang SC", max(6, int(6 * s)))
            f.setBold(True)
            p.setFont(f)
            p.drawText(int(cx - 4 * s), int(cy + 1 * s), int(8 * s), int(5 * s),
                       Qt.AlignCenter, "LLM")
        elif kind == "downlink":  # 云 + 下箭头
            p.drawArc(cx - 9 * s, cy - 9 * s, 10 * s, 10 * s, 90 * 16, 180 * 16)
            p.drawArc(cx - 3 * s, cy - 11 * s, 12 * s, 12 * s, 0, 180 * 16)
            p.drawLine(cx - 4 * s, cy - 4 * s, cx + 4 * s, cy - 4 * s)
            p.drawLine(cx, cy - 5 * s, cx, cy + 8 * s)
            p.drawLine(cx - 4 * s, cy + 4 * s, cx, cy + 8 * s)
            p.drawLine(cx + 4 * s, cy + 4 * s, cx, cy + 8 * s)
        else:  # execute：白板 + 笔
            p.drawRoundedRect(cx - 10 * s, cy - 8 * s, 20 * s, 16 * s, 3, 3)
            p.drawLine(cx - 6 * s, cy + 4 * s, cx - 1 * s, cy - 2 * s)
            p.drawLine(cx - 1 * s, cy - 2 * s, cx + 2 * s, cy - 2 * s)
            p.setBrush(color)
            p.drawEllipse(cx - 7 * s, cy + 2 * s, 3 * s, 3 * s)

    def _node(self, p: QPainter, key: str, x: int, cy: int, r: int, s: float) -> None:
        is_cur = (key == self.current)
        is_done = key in self.done
        if is_cur:
            p.setPen(QPen(QColor("#b3d4ff"), 3))
            p.setBrush(QColor("#0071e3"))
            p.drawEllipse(x - r - 2, cy - r - 2, 2 * r + 4, 2 * r + 4)
            p.setPen(QPen(QColor("#0071e3"), 2))
            p.setBrush(QColor("#0071e3"))
            p.drawEllipse(x - r, cy - r, 2 * r, 2 * r)
            self._icon(p, key, x, cy, QColor("#ffffff"), s)
        elif is_done:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#e8f7ee"))
            p.drawEllipse(x - r, cy - r, 2 * r, 2 * r)
            pen = QPen(QColor("#34c759"), 2.0)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(x - 5, cy, x - 1, cy + 4)
            p.drawLine(x - 1, cy + 4, x + 5, cy - 3)
        else:
            p.setPen(QPen(QColor("#c7c7cc"), 1.5))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(x - r, cy - r, 2 * r, 2 * r)
            self._icon(p, key, x, cy, QColor("#9a9aa0"), s)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        if w < 220:
            self._paint_vertical(p)
        else:
            self._paint_horizontal(p)
        p.end()

    def _paint_horizontal(self, p: QPainter) -> None:
        w = self.width()
        n = 5
        pad = 26
        step = (w - pad * 2) / (n - 1)
        cy = 17
        r = 12
        xs = [int(pad + i * step) for i in range(n)]
        for i in range(n - 1):
            x1, x2 = xs[i] + r + 4, xs[i + 1] - r - 4
            done_conn = (self.current != "idle" and self.ORDER[i] in self.done)
            flowing = (done_conn and self.ORDER[i + 1] == self.current)
            p.setPen(QPen(QColor("#0071e3") if done_conn else QColor("#d2d2d7"), 1.6))
            p.drawLine(x1, cy, x2, cy)
            p.drawLine(x2 - 4, cy - 3, x2, cy)
            p.drawLine(x2 - 4, cy + 3, x2, cy)
            if flowing:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#0071e3"))
                fx = int(x1 + (x2 - x1) * self._phase)
                p.drawEllipse(fx - 2, cy - 2, 4, 4)
        for i, key in enumerate(self.ORDER):
            x = xs[i]
            self._node(p, key, x, cy, r, 1.0)
            f = QFont("PingFang SC", 10)
            f.setBold(key == self.current)
            p.setFont(f)
            p.setPen(QColor("#1d1d1f") if key == self.current else
                     (QColor("#34a853") if key in self.done else QColor("#86868b")))
            p.drawText(x - 32, 33, 64, 14, Qt.AlignHCenter | Qt.AlignVCenter, self.STAGES[i][1])

    def _paint_vertical(self, p: QPainter) -> None:
        n = 5
        row_h = 16
        top = 4
        left = 14
        r = 8
        cy0 = top + r
        for i, key in enumerate(self.ORDER):
            cy = cy0 + i * row_h
            # 竖向连接线
            if i < n - 1:
                y1 = cy + r + 2
                y2 = cy + row_h - r - 2
                done_conn = (self.current != "idle" and self.ORDER[i] in self.done)
                flowing = (done_conn and self.ORDER[i + 1] == self.current)
                p.setPen(QPen(QColor("#0071e3") if done_conn else QColor("#e5e5ea"), 1.6))
                p.drawLine(left, y1, left, y2)
                if flowing:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor("#0071e3"))
                    fy = int(y1 + (y2 - y1) * self._phase)
                    p.drawEllipse(left - 2, fy - 2, 4, 4)
            self._node(p, key, left, cy, r, 0.85)
            f = QFont("PingFang SC", 10)
            f.setBold(key == self.current)
            p.setFont(f)
            fg = QColor("#1d1d1f") if key == self.current else (
                QColor("#34a853") if key in self.done else QColor("#86868b"))
            p.setPen(fg)
            p.drawText(left + r + 6, cy - 8, self.width() - left - r - 10, 16,
                       Qt.AlignVCenter | Qt.AlignLeft, self.STAGES[i][1])
            # 详情放在 tooltip，不在窄列里叠字（避免与下一阶段重叠）

    def sizeHint(self) -> QSize:  # type: ignore[override]
        if self.width() < 220:
            return QSize(160, 5 * 17)
        return QSize(380, 50)
