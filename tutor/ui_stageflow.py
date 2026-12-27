#!/usr/bin/env python3
"""第四轮整改 UI 组件：可点击标签 + 五阶段“上传下达”状态流（Apple 风卡片 / 定制 SVG 图标）。

阶段：接收（耳朵+声波）→ 转换（ASR 芯片）→ 处理（AI 芯片）→ 下发（云端→屏幕）
      → 执行（白板/几何板书）。全部图标为本地 SVG 资产（tutor/assets/stage_icons），
      离线渲染，不依赖网络/emoji/系统字符。

状态语义（真实事件驱动，不做定时假动画）：
- 待命：全部灰色，右侧 “待命中”。
- 当前阶段：蓝色实心节点 + 脉冲光环（prefers-reduced-motion 时静止）+ 行高亮。
- 已完成：绿色柔和节点 + 绿色勾徽标 + 绿色阶段图标 + 真实耗时（秒）。
- 未开始：灰色节点。
- 失败：红色节点/红底行 + “失败”，由 mark_failed() 标记。

紧凑竖向时间线（适配 196px 中缝）：卡片高度约 108px，不改变中缝 290/226 限高，
不挤占下方白板；同时兼容宽度 ≥220px 的横向流程条。
"""
from __future__ import annotations

import math
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QWidget

ICON_DIR = Path(__file__).resolve().parent / "assets" / "stage_icons"


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        try:
            if event.button() == Qt.LeftButton:
                self.clicked.emit()
        finally:
            super().mousePressEvent(event)


def _detect_reduce_motion() -> bool:
    """尊重系统 prefers-reduced-motion（macOS reduceMotion / 环境变量）。"""
    env = (os.environ.get("AITUTORAIR_REDUCE_MOTION")
           or os.environ.get("AITUTOR_AIR_REDUCE_MOTION") or "").strip().lower()
    if env:
        return env not in ("0", "false", "no", "off")
    try:
        out = subprocess.run(["defaults", "read", "-g", "reduceMotion"],
                             capture_output=True, text=True, timeout=0.3).stdout.strip().lower()
        return out in ("1", "true", "yes")
    except Exception:
        return False


class StageFlow(QWidget):
    """五阶段“上传下达”状态流（Apple 风竖向时间线 + 定制 SVG 图标）。"""

    STAGES = [("receive", "接收"), ("convert", "转换"), ("process", "处理"),
              ("downlink", "下发"), ("execute", "执行")]
    ORDER = ["receive", "convert", "process", "downlink", "execute"]
    SHORT = {
        "receive": "声波收音",
        "convert": "语音转文字",
        "process": "AI 解读",
        "downlink": "云端回传",
        "execute": "白板互动",
    }
    DETAIL = {
        "receive": "麦克风正在收音（本地监听，未唤醒不上行）",
        "convert": "本地 ASR 语音转文字（未听到「加特林」不上行）",
        "process": "调用云端 LLM 解读当前题目",
        "downlink": "LLM 结论下传回来",
        "execute": "渲染交互白板并给出苏格拉底式提示",
    }
    # 颜色（Apple 系统色）
    BLUE = "#0071e3"
    BLUE_DARK = "#0757c2"
    GREEN = "#34c759"
    GREEN_DARK = "#167c39"
    RED = "#ff3b30"
    RED_DARK = "#c40012"
    GRAY = "#8e8e93"
    GRAY_LIGHT = "#c7c7cc"

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("stageFlow")
        self.current = "idle"
        self.done: set[str] = set()
        self.failed_stage: str | None = None
        self._detail = ""
        self._phase = 0.0
        self.elapsed: dict[str, float] = {}
        self._stage_t: float | None = None
        self._icon_cache: dict[tuple[str, str, int], QPixmap] = {}
        self.reduced_motion = _detect_reduce_motion()
        self._anim = QTimer(self)
        self._anim.setInterval(70)
        self._anim.timeout.connect(self._on_anim)
        self.setMinimumWidth(150)
        self.setMinimumHeight(86)
        self.setMouseTracking(True)
        self._base_tip = (
            "上传下达状态流（真实事件驱动）：接收（麦克风声波收音）→ 转换（本地 ASR 语音转文字，"
            "未听到「加特林」不上行）→ 处理（云端 LLM 解读）→ 下发（结论云端回传）→ 执行（渲染交互白板并给出提示）。"
            "另有静默式上行：后台定时把卷面摘要作上下文准备，不主动回答。"
        )
        self.setToolTip(self._base_tip)
        self.setAccessibleName("状态流：idle")

    # ---------- 事件 API ----------
    def _on_anim(self) -> None:
        self._phase = (self._phase + 0.085) % 1.0
        self.update()

    def set_reduced_motion(self, enabled: bool = True) -> None:
        self.reduced_motion = bool(enabled)
        if self.reduced_motion:
            self._anim.stop()
            self._phase = 0.0
        elif self.current in self.ORDER:
            self._anim.start()
        self.update()

    def _now(self) -> float:
        return time.monotonic()

    def set_stage(self, stage: str, detail: str = "") -> None:
        stage = stage if stage in self.ORDER else "idle"
        self._detail = detail or ""
        self.failed_stage = None
        if stage == "idle":
            self.current = "idle"
            self.done = set()
            self.elapsed = {}
            self._stage_t = None
            self._anim.stop()
            self._phase = 0.0
        else:
            now = self._now()
            if self.current in self.ORDER and self.current != stage and self._stage_t is not None:
                self.elapsed[self.current] = max(0.0, now - self._stage_t)
            idx = self.ORDER.index(stage)
            self.done = set(self.ORDER[:idx])
            self.current = stage
            if stage not in self.done:
                self.elapsed.pop(stage, None)
            self._stage_t = now
            if not self.reduced_motion and not self._anim.isActive():
                self._anim.start()
            if self.reduced_motion:
                self._anim.stop()
        self.setAccessibleName("状态流：" + self.current)
        self.update()

    def mark_failed(self, stage: str | None = None, detail: str = "") -> None:
        """把当前阶段（或指定阶段）标为失败红态，用于真实错误事件。"""
        st = stage if stage in self.ORDER else (self.current if self.current in self.ORDER else None)
        if st is None:
            return
        now = self._now()
        if self.current in self.ORDER and self.current != st and self._stage_t is not None:
            self.elapsed[self.current] = max(0.0, now - self._stage_t)
        self.failed_stage = st
        self.current = st
        self.done = set(self.ORDER[:self.ORDER.index(st)])
        if detail:
            self._detail = detail
        self._stage_t = now
        self._anim.stop()
        self.setAccessibleName("状态流：failed:" + st)
        self.update()

    # ---------- SVG 资产 ----------
    def _icon_renderer(self, kind: str) -> QSvgRenderer | None:
        path = ICON_DIR / f"{kind}.svg"
        try:
            data = path.read_bytes()
            r = QSvgRenderer(data)
            return r if r.isValid() else None
        except Exception:
            return None

    def icon_pixmap(self, kind: str, color: str, px: int) -> QPixmap:
        key = (kind, color, px)
        pm = self._icon_cache.get(key)
        if pm is not None:
            return pm
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        side = max(4, int(round(px * dpr)))
        pm = QPixmap(side, side)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        r = self._icon_renderer(kind)
        if r is not None:
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            r.render(p, QRectF(0, 0, side, side))
            p.setCompositionMode(QPainter.CompositionMode_SourceIn)
            p.fillRect(QRectF(0, 0, side, side), QColor(color))
            p.end()
        self._icon_cache[key] = pm
        return pm

    def icon_paths(self) -> dict[str, str]:
        """供测试/核验：返回五个阶段对应的本地 SVG 文件路径。"""
        return {k: str(ICON_DIR / f"{k}.svg") for k in self.ORDER}

    def _draw_icon(self, p: QPainter, kind: str, color: str, cx: float, cy: float, size: float) -> None:
        pm = self.icon_pixmap(kind, color, int(size))
        w = size
        p.drawPixmap(QRectF(cx - w / 2, cy - w / 2, w, w), pm, QRectF(0, 0, pm.width(), pm.height()))

    # ---------- 绘制 ----------
    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        if w < 220:
            self._paint_vertical(p, w, h)
        else:
            self._paint_horizontal(p, w, h)
        p.end()

    def _font(self, pt: float, bold: bool = False) -> QFont:
        f = QFont("PingFang SC", int(round(pt)))
        if pt < int(pt) + 0.5 and pt < 10:
            # Qt 6 支持 setPointSizeF
            try:
                f.setPointSizeF(pt)
            except Exception:
                pass
        f.setBold(bold)
        return f

    def _headers(self) -> tuple[str, str, QColor]:
        if self.failed_stage:
            return "处理链路", "异常", QColor(self.RED)
        if self.current == "idle":
            return "处理链路", "待命中", QColor(self.GRAY)
        return "处理链路", "进行中", QColor(self.BLUE)

    def _row_geometry(self, w: int, h: int) -> tuple[float, float, float]:
        header_h = 13.0
        top = header_h + 1.0
        bottom = 2.0
        row_h = max(14.0, (h - top - bottom) / 5.0)
        x_node = 15.5
        return top, row_h, x_node

    def _paint_vertical(self, p: QPainter, w: int, h: int) -> None:
        # 卡片底
        p.setPen(QPen(QColor("#e4e8ef"), 1.0))
        p.setBrush(QColor("#f7f9fc"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)

        # 头部：小圆点 + 处理链路 + 右侧状态
        _, status_txt, status_col = self._headers()
        p.setPen(Qt.NoPen)
        p.setBrush(status_col)
        p.drawEllipse(QPointF(10.5, 8.0), 2.3, 2.3)
        p.setPen(QColor("#6e6e73"))
        p.setFont(self._font(8.2, True))
        p.drawText(QRectF(16.0, 1.5, 90.0, 13.0), Qt.AlignLeft | Qt.AlignVCenter, "处理链路")
        f_status = self._font(8.0, True)
        p.setFont(f_status)
        p.setPen(status_col)
        fm_s = QFontMetrics(f_status)
        tw = fm_s.horizontalAdvance(status_txt)
        p.drawText(QRectF(w - 8.0 - tw - 4.0, 1.5, tw + 4.0, 13.0),
                   Qt.AlignRight | Qt.AlignVCenter, status_txt)

        top, row_h, x_node = self._row_geometry(w, h)
        r = min(8.0, row_h * 0.44)
        cy_list = [top + row_h * (i + 0.5) for i in range(5)]
        idle = self.current == "idle"

        # 1) 连接线 + 进度流
        for i in range(4):
            k1, k2 = self.ORDER[i], self.ORDER[i + 1]
            y1 = cy_list[i] + r + 1.2
            y2 = cy_list[i + 1] - r - 1.2
            if y2 <= y1 + 1:
                continue
            base = QPen(QColor("#dde2ea"), 1.7)
            base.setCapStyle(Qt.RoundCap)
            p.setPen(base)
            p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))
            # 已完成的连接段绿色；当前到下一阶段的连接线渐变蓝
            if self.failed_stage == k2:
                col = QColor("#ffc2bd")
                p.setPen(QPen(col, 1.7, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))
            elif self.failed_stage == k1:
                pass
            elif k1 in self.done and k2 in self.done:
                p.setPen(QPen(QColor(self.GREEN), 1.9, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))
            elif k1 in self.done and k2 == self.current:
                g = QLinearGradient(0, y1, 0, y2)
                g.setColorAt(0.0, QColor(self.GREEN))
                g.setColorAt(1.0, QColor(self.BLUE))
                p.setPen(QPen(g, 1.9, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))
                if not self.reduced_motion:
                    fy = y1 + (y2 - y1) * self._phase
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(self.BLUE))
                    p.drawEllipse(QPointF(x_node, fy), 2.1, 2.1)
            elif k1 == self.current:
                g = QLinearGradient(0, y1, 0, y2)
                g.setColorAt(0.0, QColor(0, 113, 227, 150))
                g.setColorAt(1.0, QColor(0, 113, 227, 20))
                p.setPen(QPen(g, 1.7, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))

        # 2) 行高亮
        for i, key in enumerate(self.ORDER):
            cy = cy_list[i]
            if key == self.current and self.failed_stage is None:
                p.setPen(QPen(QColor("#bfd9ff"), 1.0))
                p.setBrush(QColor("#eaf3ff"))
                p.drawRoundedRect(QRectF(3.0, cy - row_h / 2 + 0.8, w - 6.0, row_h - 1.6), 6, 6)
            elif self.failed_stage == key:
                p.setPen(QPen(QColor("#ffd0cb"), 1.0))
                p.setBrush(QColor("#fff0ef"))
                p.drawRoundedRect(QRectF(3.0, cy - row_h / 2 + 0.8, w - 6.0, row_h - 1.6), 6, 6)

        # 3) 节点、图标、文字
        for i, key in enumerate(self.ORDER):
            cy = cy_list[i]
            is_cur = (key == self.current and self.failed_stage is None)
            is_fail = (self.failed_stage == key)
            is_done = (key in self.done) and not idle and not is_fail

            # 当前阶段脉动光环（reduced motion 时静止单环）
            if is_cur:
                if self.reduced_motion:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(0, 113, 227, 45))
                    p.drawEllipse(QPointF(x_node, cy), r + 2.8, r + 2.8)
                else:
                    for j in range(2):
                        ph = (self._phase + j * 0.5) % 1.0
                        alpha = int(70 * (1.0 - ph))
                        p.setPen(Qt.NoPen)
                        p.setBrush(QColor(0, 113, 227, alpha))
                        rr = r + 1.6 + ph * 3.6
                        p.drawEllipse(QPointF(x_node, cy), rr, rr)

            # 节点底座
            if is_cur:
                p.setPen(QPen(QColor("#ffffff"), 1.3))
                grad = QRadialGradient(QPointF(x_node - 2.2, cy - 2.4), r * 2.0)
                grad.setColorAt(0.0, QColor("#58a9ff"))
                grad.setColorAt(0.55, QColor("#0071e3"))
                grad.setColorAt(1.0, QColor("#0060c7"))
                p.setBrush(grad)
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.42
            elif is_fail:
                p.setPen(QPen(QColor("#ffb3ae"), 1.2))
                p.setBrush(QColor(self.RED))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.38
            elif is_done:
                p.setPen(QPen(QColor("#7ed99b"), 1.1))
                p.setBrush(QColor("#e7f8ed"))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#1fa846", r * 1.35
            else:
                p.setPen(QPen(QColor("#d0d5dd"), 1.1))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#9a9fa8", r * 1.32

            # 定制 SVG 图标
            self._draw_icon(p, key, icon_col, x_node, cy, icon_s)

            # 已完成小绿勾徽标
            if is_done:
                bx, by, br = x_node + r * 0.62, cy + r * 0.62, max(3.0, r * 0.46)
                p.setPen(QPen(QColor("#f7f9fc"), 1.2))
                p.setBrush(QColor(self.GREEN))
                p.drawEllipse(QPointF(bx, by), br, br)
                pen = QPen(QColor("#ffffff"), max(1.1, br * 0.34))
                pen.setCapStyle(Qt.RoundCap)
                pen.setJoinStyle(Qt.RoundJoin)
                p.setPen(pen)
                p.drawLine(QPointF(bx - br * 0.45, by + br * 0.02),
                           QPointF(bx - br * 0.08, by + br * 0.38))
                p.drawLine(QPointF(bx - br * 0.08, by + br * 0.38),
                           QPointF(bx + br * 0.48, by - br * 0.36))

            # 文本：阶段名 + 简短说明 + 耗时/状态
            name = self.STAGES[i][1]
            if is_cur:
                name_col = QColor(self.BLUE_DARK)
            elif is_fail:
                name_col = QColor(self.RED_DARK)
            elif is_done:
                name_col = QColor(self.GREEN_DARK)
            else:
                name_col = QColor("#6e6e73")
            f_name = self._font(9.4, bold=(is_cur or is_fail))
            p.setFont(f_name)
            p.setPen(name_col)
            nx = x_node + r + 5.0
            fm_name = QFontMetrics(f_name)
            p.drawText(QRectF(nx, cy - row_h / 2, w - nx - 6.0, row_h),
                       Qt.AlignLeft | Qt.AlignVCenter, name)
            name_w = fm_name.horizontalAdvance(name)

            # 右侧状态/耗时
            if is_fail:
                status = "失败"
                status_col = QColor(self.RED_DARK)
            elif is_cur:
                if self.reduced_motion:
                    status = "进行中"
                else:
                    dots = "·" * (1 + int(self._phase * 4.0) % 3)
                    status = dots
                status_col = QColor(self.BLUE)
            elif is_done:
                v = float(self.elapsed.get(key, 0.0))
                status = f"{max(0.1, v):.1f}s" if v > 0 else "完成"
                status_col = QColor("#2f9e55")
            else:
                status = "待处理" if idle else ""
                status_col = QColor("#a3a8b0")
            f_status = self._font(7.8, bold=False)
            p.setFont(f_status)
            fm_st = QFontMetrics(f_status)
            st_w = max(fm_st.horizontalAdvance(status), fm_st.horizontalAdvance("0.0s")) if status else 0
            st_x = w - 8.0 - st_w
            if status:
                p.setPen(status_col)
                p.drawText(QRectF(st_x, cy - row_h / 2, st_w + 2.0, row_h),
                           Qt.AlignRight | Qt.AlignVCenter, status)

            # 简短说明（在阶段名与右侧状态之间，自动省略）
            desc = self.SHORT[key]
            desc_x = nx + name_w + 5.0
            desc_w = max(0.0, st_x - desc_x - 4.0)
            if desc_w >= 18:
                f_desc = self._font(7.7, bold=False)
                p.setFont(f_desc)
                fm_d = QFontMetrics(f_desc)
                if is_cur:
                    dcol = QColor("#3d7fcf")
                elif is_fail:
                    dcol = QColor("#d0584e")
                elif is_done:
                    dcol = QColor("#5b9e71")
                else:
                    dcol = QColor("#999ea7")
                p.setPen(dcol)
                p.drawText(QRectF(desc_x, cy - row_h / 2, desc_w, row_h),
                           Qt.AlignLeft | Qt.AlignVCenter,
                           fm_d.elidedText(desc, Qt.ElideRight, int(desc_w)))

    def _paint_horizontal(self, p: QPainter, w: int, h: int) -> None:
        # 宽屏：横向流程条（保持兼容），同样使用 SVG 图标
        cy = 18.0
        n = 5
        pad = 30.0
        step = (w - pad * 2) / (n - 1)
        r = 13.0
        xs = [pad + i * step for i in range(n)]
        for i in range(n - 1):
            x1, x2 = xs[i] + r + 4, xs[i + 1] - r - 4
            done_conn = (self.current != "idle" and self.ORDER[i] in self.done)
            p.setPen(QPen(QColor(self.GREEN) if done_conn else QColor("#d2d2d7"), 1.8, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x1, cy), QPointF(x2, cy))
            if done_conn and self.ORDER[i + 1] == self.current and not self.reduced_motion:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(self.BLUE))
                fx = x1 + (x2 - x1) * self._phase
                p.drawEllipse(QPointF(fx, cy), 2.2, 2.2)
        for i, key in enumerate(self.ORDER):
            x = xs[i]
            is_cur = (key == self.current and self.failed_stage is None)
            is_fail = (self.failed_stage == key)
            is_done = (key in self.done) and not is_fail
            if is_cur:
                if not self.reduced_motion:
                    ph = self._phase
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(0, 113, 227, int(55 * (1 - ph))))
                    p.drawEllipse(QPointF(x, cy), r + 2 + ph * 4, r + 2 + ph * 4)
                p.setPen(QPen(QColor("#ffffff"), 1.2))
                p.setBrush(QColor(self.BLUE))
                p.drawEllipse(QPointF(x, cy), r, r)
                ic, isz = "#ffffff", 17.0
            elif is_fail:
                p.setPen(QPen(QColor("#ffb3ae"), 1.2))
                p.setBrush(QColor(self.RED))
                p.drawEllipse(QPointF(x, cy), r, r)
                ic, isz = "#ffffff", 17.0
            elif is_done:
                p.setPen(QPen(QColor("#7ed99b"), 1.1))
                p.setBrush(QColor("#e7f8ed"))
                p.drawEllipse(QPointF(x, cy), r, r)
                ic, isz = "#1fa846", 16.0
            else:
                p.setPen(QPen(QColor("#d0d5dd"), 1.1))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(x, cy), r, r)
                ic, isz = "#9a9fa8", 15.0
            self._draw_icon(p, key, ic, x, cy, isz)
            f = self._font(9.5, bold=(is_cur or is_fail))
            p.setFont(f)
            p.setPen(QColor(self.BLUE_DARK) if is_cur else
                     (QColor(self.RED_DARK) if is_fail else
                      (QColor(self.GREEN_DARK) if is_done else QColor("#6e6e73"))))
            p.drawText(QRectF(x - 40, 34, 80, 15), Qt.AlignHCenter | Qt.AlignVCenter, self.STAGES[i][1])

    # ---------- tooltip / 尺寸 ----------
    def stage_at(self, y: float) -> str | None:
        if self.width() >= 220:
            return None
        top, row_h, _ = self._row_geometry(self.width(), self.height())
        idx = int((y - top) // row_h)
        return self.ORDER[idx] if 0 <= idx < 5 else None

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        try:
            st = self.stage_at(event.position().y())
            if st:
                label = dict(self.STAGES)[st]
                status = ("失败" if self.failed_stage == st else
                          ("进行中" if self.current == st else
                           ("已完成" if st in self.done else "待命")))
                extra = self._detail if (self.current == st and self._detail) else self.DETAIL[st]
                self.setToolTip(f"{label} · {status}\n{extra}\n（真实事件驱动；图标为本地矢量 SVG，离线可用）")
            else:
                self.setToolTip(self._base_tip)
        except Exception:
            pass
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self.setToolTip(self._base_tip)
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:  # type: ignore[override]
        if self.width() < 220:
            return QSize(180, 88)
        return QSize(420, 54)
