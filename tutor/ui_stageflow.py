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
- 两条上行路径在卡片内直接呈现：
  · 指令式上行 ↑：接收/转换（本机）→ 处理（云端 LLM）→ 下发 → 白板执行；
  · 静默式上行 ↻：后台按间隔（默认 60s，可关闭）预读卷面摘要，不主动回答。
- 底部微型拓扑条：本机 → 云端 → 模型 → 白板，随阶段高亮。

紧凑竖向时间线（适配 196px 中缝）：建议 180×168，固定高 168，连接线中心到中心绘制，
节点绘制在上层自然遮住两端；连接线像素级可验证（灰/绿/蓝渐层/红）。
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPen, QPixmap, QRadialGradient)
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
    """五阶段“上传下达”状态流（Apple 风竖向时间线 + 定制 SVG 图标 + 双上行指示）。"""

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
    CONN_GRAY = "#c3c9d4"

    # 布局常量（竖向，窄列）
    HEADER_H = 12.0
    UPLINK_H = 18.0
    FOOTER_H = 12.0
    TOPOLOGY = ["本机", "云端", "模型", "白板"]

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
        # 静默式上行状态（由 board.py 的真实调度事件刷新）
        self.silent_enabled = False
        self.silent_status = "off"
        self.silent_at = 0.0
        self.silent_interval_s = 60
        self.reduced_motion = _detect_reduce_motion()
        self._anim = QTimer(self)
        self._anim.setInterval(70)
        self._anim.timeout.connect(self._on_anim)
        self.setMinimumWidth(150)
        self.setFixedHeight(168)
        self.setMouseTracking(True)
        self._base_tip = (
            "上传下达状态流（真实事件驱动）：接收（麦克风声波收音）→ 转换（本地 ASR 语音转文字，"
            "未听到「加特林」不上行）→ 处理（云端 LLM 解读）→ 下发（结论云端回传）→ 执行（渲染交互白板并给出提示）。\n"
            "两条上行：↑ 指令式上行（本机→云端→模型→白板）；↻ 静默式上行（后台定时把卷面摘要作上下文准备，默认 60s，可关闭，不主动回答）。"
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

    def set_silent_upload(self, enabled: bool, status: str = "off", at: float = 0.0,
                          interval_s: int = 60) -> None:
        """更新静默式上行指示（真实调度器状态；卡片内直接可见）。"""
        self.silent_enabled = bool(enabled)
        self.silent_status = str(status or ("off" if not enabled else "idle"))
        self.silent_at = float(at or 0.0)
        try:
            self.silent_interval_s = max(1, int(interval_s))
        except Exception:
            self.silent_interval_s = 60
        self.update()

    def _silent_view(self) -> tuple[str, QColor, bool, str]:
        """返回 (右侧小字, 颜色, 是否激活, tooltip 状态)。"""
        if not self.silent_enabled:
            return "关", QColor("#9a9fa8"), False, "未开启"
        iv = f"{self.silent_interval_s}s"
        if not self.silent_at:
            return iv, QColor("#0a7a3f"), True, "待命"
        age = max(0.0, time.time() - self.silent_at)
        if self.silent_status == "ok":
            if age <= max(5.0, self.silent_interval_s * 2.0):
                return "就绪", QColor("#0a7a3f"), True, f"{int(age)}s 前成功"
            return iv, QColor("#0a7a3f"), True, f"上次成功 {int(age)}s 前"
        if self.silent_status in ("fail", "error"):
            return "失败", QColor(self.RED_DARK), True, f"{int(age)}s 前失败"
        return iv, QColor("#0a7a3f"), True, "运行中"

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
        pm = self.icon_pixmap(kind, color, int(round(size)))
        p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size), pm,
                     QRectF(0, 0, pm.width(), pm.height()))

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
        """竖向布局：返回 (首行顶部 y, 行高, 节点中心 x)。

        行高 ≥24，节点半径约 9，图标约 13.5px，保证四段连接线清晰可见。
        """
        top = self.HEADER_H + self.UPLINK_H + 2.0
        bottom = self.FOOTER_H + 2.0
        row_h = max(24.0, (h - top - bottom) / 5.0)
        x_node = 17.0
        return top, row_h, x_node

    def _node_radius(self, row_h: float) -> float:
        return min(9.4, max(8.6, row_h * 0.37))

    def _connector_style(self, k1: str, k2: str) -> tuple[Any, float]:
        """返回 (颜色/渐变标记, 线宽)。"""
        if self.failed_stage == k2:
            return QColor("#ff6b61"), 2.4
        if self.failed_stage == k1:
            return QColor(self.CONN_GRAY), 2.2
        if k1 in self.done and k2 in self.done:
            return QColor(self.GREEN), 2.4
        if k1 in self.done and k2 == self.current:
            return "grad_green_blue", 2.4
        if k1 == self.current and self.failed_stage is None:
            return "grad_blue", 2.4
        return QColor(self.CONN_GRAY), 2.2

    def _paint_vertical(self, p: QPainter, w: int, h: int) -> None:
        # 0) 卡片底
        p.setPen(QPen(QColor("#e4e8ef"), 1.0))
        p.setBrush(QColor("#f7f9fc"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)

        # 1) 头部：小圆点 + 处理链路 + 右侧状态
        _, status_txt, status_col = self._headers()
        p.setPen(Qt.NoPen)
        p.setBrush(status_col)
        p.drawEllipse(QPointF(10.0, 7.0), 2.2, 2.2)
        p.setPen(QColor("#6e6e73"))
        p.setFont(self._font(8.0, True))
        p.drawText(QRectF(15.0, 0.5, 90.0, 12.0), Qt.AlignLeft | Qt.AlignVCenter, "处理链路")
        f_status = self._font(7.8, True)
        p.setFont(f_status)
        p.setPen(status_col)
        fm_s = QFontMetrics(f_status)
        tw = fm_s.horizontalAdvance(status_txt)
        p.drawText(QRectF(w - 8.0 - tw - 4.0, 0.5, tw + 4.0, 12.0),
                   Qt.AlignRight | Qt.AlignVCenter, status_txt)

        # 2) 双上行指示条（卡片内直接可见）：↑ 指令式上行 / ↻ 静默上行
        self._paint_uplinks(p, w)

        top, row_h, x_node = self._row_geometry(w, h)
        r = self._node_radius(row_h)
        cy_list = [top + row_h * (i + 0.5) for i in range(5)]
        idle = self.current == "idle"

        # 3) 行高亮（先画，避免盖住连接线）
        for i, key in enumerate(self.ORDER):
            cy = cy_list[i]
            if key == self.current and self.failed_stage is None:
                p.setPen(QPen(QColor("#bfd9ff"), 1.0))
                p.setBrush(QColor("#eaf3ff"))
                p.drawRoundedRect(QRectF(3.0, cy - row_h / 2 + 1.0, w - 6.0, row_h - 2.0), 6, 6)
            elif self.failed_stage == key:
                p.setPen(QPen(QColor("#ffd0cb"), 1.0))
                p.setBrush(QColor("#fff0ef"))
                p.drawRoundedRect(QRectF(3.0, cy - row_h / 2 + 1.0, w - 6.0, row_h - 2.0), 6, 6)

        # 4) 连接线：节点中心到中心整段绘制，节点在上层自然遮住两端
        for i in range(4):
            k1, k2 = self.ORDER[i], self.ORDER[i + 1]
            y1, y2 = cy_list[i], cy_list[i + 1]
            style, lw = self._connector_style(k1, k2)
            if isinstance(style, str):
                g = QLinearGradient(0.0, y1, 0.0, y2)
                if style == "grad_green_blue":
                    g.setColorAt(0.0, QColor(self.GREEN))
                    g.setColorAt(1.0, QColor(self.BLUE))
                else:
                    g.setColorAt(0.0, QColor(0, 113, 227, 215))
                    g.setColorAt(1.0, QColor(0, 113, 227, 95))
                pen = QPen(g, lw, Qt.SolidLine, Qt.RoundCap)
            else:
                pen = QPen(style, lw, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(x_node, y1), QPointF(x_node, y2))
            # 小箭头（放在两节点间隙中点，沿着线方向）
            mid_y = (y1 + y2) / 2.0
            if self.failed_stage == k2:
                arrow_col = QColor("#ff6b61")
            elif k1 in self.done and k2 in self.done:
                arrow_col = QColor(self.GREEN)
            elif k1 == self.current or (k1 in self.done and k2 == self.current):
                arrow_col = QColor(self.BLUE)
            else:
                arrow_col = QColor("#aeb5c2")
            if self.failed_stage != k1:
                apen = QPen(arrow_col, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                p.setPen(apen)
                p.setBrush(Qt.NoBrush)
                p.drawLine(QPointF(x_node - 2.6, mid_y - 1.8), QPointF(x_node, mid_y + 1.2))
                p.drawLine(QPointF(x_node + 2.6, mid_y - 1.8), QPointF(x_node, mid_y + 1.2))
            # 流动小点（真实当前阶段；prefers-reduced-motion 时静止）
            flow_seg = ((k1 == self.current and self.failed_stage is None) or
                        (k1 in self.done and k2 == self.current and self.failed_stage is None))
            if flow_seg and not idle and not self.reduced_motion:
                fy = y1 + (y2 - y1) * self._phase
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(self.BLUE) if k2 == self.current else QColor(0, 113, 227, 200))
                p.drawEllipse(QPointF(x_node, fy), 2.1, 2.1)
            elif flow_seg and self.reduced_motion:
                fy = y2 - r - 1.0
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(self.BLUE))
                p.drawEllipse(QPointF(x_node, fy), 1.8, 1.8)

        # 5) 节点、图标、文字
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
                    p.drawEllipse(QPointF(x_node, cy), r + 2.6, r + 2.6)
                else:
                    for j in range(2):
                        ph = (self._phase + j * 0.5) % 1.0
                        alpha = int(80 * (1.0 - ph))
                        p.setPen(Qt.NoPen)
                        p.setBrush(QColor(0, 113, 227, alpha))
                        rr = r + 1.4 + ph * 3.4
                        p.drawEllipse(QPointF(x_node, cy), rr, rr)

            # 节点底座（覆盖连接线两端）
            if is_cur:
                p.setPen(QPen(QColor("#ffffff"), 1.4))
                grad = QRadialGradient(QPointF(x_node - 2.4, cy - 2.6), r * 2.0)
                grad.setColorAt(0.0, QColor("#5aabff"))
                grad.setColorAt(0.55, QColor("#0071e3"))
                grad.setColorAt(1.0, QColor("#0060c7"))
                p.setBrush(grad)
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.48
            elif is_fail:
                p.setPen(QPen(QColor("#ffb3ae"), 1.3))
                p.setBrush(QColor(self.RED))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.44
            elif is_done:
                p.setPen(QPen(QColor("#7ed99b"), 1.2))
                p.setBrush(QColor("#e7f8ed"))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#1fa846", r * 1.42
            else:
                p.setPen(QPen(QColor("#cfd5de"), 1.2))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(x_node, cy), r, r)
                icon_col, icon_s = "#9a9fa8", r * 1.40

            # 定制 SVG 图标（约 13.5px）
            self._draw_icon(p, key, icon_col, x_node, cy, icon_s)

            # 已完成小绿勾徽标
            if is_done:
                bx, by, br = x_node + r * 0.62, cy + r * 0.62, max(3.2, r * 0.47)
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

            # 文本（两行叠放：阶段名 + 简短说明），右侧状态/耗时
            name = self.STAGES[i][1]
            if is_cur:
                name_col = QColor(self.BLUE_DARK)
            elif is_fail:
                name_col = QColor(self.RED_DARK)
            elif is_done:
                name_col = QColor(self.GREEN_DARK)
            else:
                name_col = QColor("#6e6e73")
            nx = x_node + r + 5.0

            # 右侧状态/耗时
            if is_fail:
                status, status_col = "失败", QColor(self.RED_DARK)
            elif is_cur:
                status, status_col = "进行中", QColor(self.BLUE)
            elif is_done:
                v = float(self.elapsed.get(key, 0.0))
                status = f"{max(0.1, v):.1f}s" if v > 0 else "完成"
                status_col = QColor("#2f9e55")
            else:
                status = "待处理" if idle else ""
                status_col = QColor("#a3a8b0")
            f_status = self._font(7.6, bold=is_cur or is_fail)
            p.setFont(f_status)
            fm_st = QFontMetrics(f_status)
            st_w = max(fm_st.horizontalAdvance(status), fm_st.horizontalAdvance("待处理")) if status else 0
            st_x = w - 8.0 - st_w

            f_name = self._font(9.2, bold=(is_cur or is_fail))
            p.setFont(f_name)
            p.setPen(name_col)
            p.drawText(QRectF(nx, cy - 11.0, max(20.0, st_x - nx - 3.0), 12.5),
                       Qt.AlignLeft | Qt.AlignVCenter, name)
            if status:
                p.setFont(f_status)
                p.setPen(status_col)
                p.drawText(QRectF(st_x, cy - 11.0, st_w + 2.0, 12.5),
                           Qt.AlignRight | Qt.AlignVCenter, status)

            desc = self.SHORT[key]
            f_desc = self._font(7.2)
            p.setFont(f_desc)
            fm_d = QFontMetrics(f_desc)
            desc_w = max(0.0, w - 8.0 - nx)
            if is_cur:
                dcol = QColor("#3d7fcf")
            elif is_fail:
                dcol = QColor("#d0584e")
            elif is_done:
                dcol = QColor("#5b9e71")
            else:
                dcol = QColor("#999ea7")
            p.setPen(dcol)
            p.drawText(QRectF(nx, cy + 0.5, desc_w, 10.5), Qt.AlignLeft | Qt.AlignVCenter,
                       fm_d.elidedText(desc, Qt.ElideRight, int(desc_w)))

        # 6) 底部拓扑条：本机 → 云端 → 模型 → 白板
        self._paint_topology(p, w, h, r)

    def _paint_uplinks(self, p: QPainter, w: int) -> None:
        """两条上行指示条：左 ↑ 指令式上行（当前是否激活），右 ↻ 静默上行（60s/关）。"""
        y = self.HEADER_H + 1.0
        hh = self.UPLINK_H - 2.0  # 16
        half = (w - 16.0) / 2.0
        boxes = [(6.0, y, half, hh), (10.0 + half, y, half, hh)]
        # 指令式上行
        cur_active = self.current in self.ORDER and self.failed_stage is None
        fail_active = bool(self.failed_stage)
        if fail_active:
            bcol, fcol, tcol, dcol = QColor("#ffd0cb"), QColor("#fff0ef"), QColor(self.RED_DARK), QColor("#d0584e")
        elif cur_active:
            bcol, fcol, tcol, dcol = QColor("#bfd9ff"), QColor("#eaf3ff"), QColor(self.BLUE_DARK), QColor(self.BLUE)
        else:
            bcol, fcol, tcol, dcol = QColor("#e4e8ef"), QColor("#f2f4f8"), QColor("#7d828b"), QColor("#9a9fa8")
        x, yy, ww, hh2 = boxes[0]
        p.setPen(QPen(bcol, 1.0))
        p.setBrush(fcol)
        p.drawRoundedRect(QRectF(x, yy, ww, hh2), 7.5, 7.5)
        p.setFont(self._font(7.2, bold=cur_active or fail_active))
        p.setPen(tcol)
        p.drawText(QRectF(x + 6.0, yy, ww - 18.0, hh2), Qt.AlignLeft | Qt.AlignVCenter, "↑ 指令式上行")
        cx = x + ww - 7.5
        cy = yy + hh2 / 2.0
        if cur_active and not self.reduced_motion:
            ph = self._phase
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 113, 227, int(90 * (1.0 - ph))))
            p.drawEllipse(QPointF(cx, cy), 2.2 + ph * 2.4, 2.2 + ph * 2.4)
        p.setPen(Qt.NoPen)
        p.setBrush(dcol)
        p.drawEllipse(QPointF(cx, cy), 2.2, 2.2)

        # 静默式上行
        sval, scol, sactive, stip = self._silent_view()
        if not self.silent_enabled:
            bcol2, fcol2, tcol2 = QColor("#e4e8ef"), QColor("#f2f4f8"), QColor("#7d828b")
        else:
            bcol2, fcol2, tcol2 = QColor("#b7e7cc"), QColor("#ecfaf2"), QColor("#0a7a3f")
        x2, yy2, ww2, hh3 = boxes[1]
        p.setPen(QPen(bcol2, 1.0))
        p.setBrush(fcol2)
        p.drawRoundedRect(QRectF(x2, yy2, ww2, hh3), 7.5, 7.5)
        p.setFont(self._font(7.2, bold=sactive))
        p.setPen(tcol2)
        p.drawText(QRectF(x2 + 6.0, yy2, ww2 - 6.0, hh3), Qt.AlignLeft | Qt.AlignVCenter, "↻ 静默上行")
        f_val = self._font(7.0, bold=sactive)
        p.setFont(f_val)
        p.setPen(scol)
        fmv = QFontMetrics(f_val)
        vw = fmv.horizontalAdvance(sval)
        p.drawText(QRectF(x2 + ww2 - vw - 5.0, yy2, vw + 2.0, hh3), Qt.AlignRight | Qt.AlignVCenter, sval)

    def _topology_marks(self) -> dict[str, str]:
        """返回 本机/云端/模型/白板 的显示态：off / on / done / fail。"""
        st = {k: "off" for k in self.TOPOLOGY}
        if self.failed_stage:
            f = self.failed_stage
            if f in ("receive", "convert"):
                st["本机"] = "fail"
            elif f == "process":
                st["本机"] = "done"
                st["云端"] = "fail"
                st["模型"] = "fail"
            elif f == "downlink":
                st["本机"] = "done"
                st["云端"] = "fail"
                st["模型"] = "done"
            else:
                st["本机"] = st["云端"] = st["模型"] = "done"
                st["白板"] = "fail"
            return st
        cur = self.current
        if cur == "idle":
            return st
        if cur in ("receive", "convert"):
            st["本机"] = "on"
        elif cur == "process":
            st["本机"] = "done"
            st["云端"] = "on"
            st["模型"] = "on"
        elif cur == "downlink":
            st["本机"] = "done"
            st["云端"] = "done"
            st["模型"] = "done"
            st["白板"] = "on"
        elif cur == "execute":
            st["本机"] = st["云端"] = st["模型"] = "done"
            st["白板"] = "on"
        return st

    def _paint_topology(self, p: QPainter, w: int, h: int, r: float) -> None:
        marks = self._topology_marks()
        f = self._font(6.7, bold=False)
        p.setFont(f)
        fm = QFontMetrics(f)
        pad = 4.0
        widths = [max(22.0, fm.horizontalAdvance(t) + pad * 2) for t in self.TOPOLOGY]
        arrow_w = 6.0
        total = sum(widths) + arrow_w * 3 + 6.0
        x = max(6.0, (w - total) / 2.0)
        y = h - self.FOOTER_H - 0.5
        hh = self.FOOTER_H - 1.0
        cols = {
            "off": (QColor("#eef1f5"), QColor("#cfd5de"), QColor("#9a9fa8")),
            "on": (QColor("#eaf3ff"), QColor("#9fc6ff"), QColor(self.BLUE_DARK)),
            "done": (QColor("#e9f8ee"), QColor("#a9e2bc"), QColor(self.GREEN_DARK)),
            "fail": (QColor("#fff0ef"), QColor("#ffb9b3"), QColor(self.RED_DARK)),
        }
        for i, tag in enumerate(self.TOPOLOGY):
            tw_ = widths[i]
            bgc, bdc, fgc = cols.get(marks.get(tag, "off"), cols["off"])
            p.setPen(QPen(bdc, 0.8))
            p.setBrush(bgc)
            p.drawRoundedRect(QRectF(x, y, tw_, hh), 4.5, 4.5)
            p.setFont(f)
            p.setPen(fgc)
            p.drawText(QRectF(x, y, tw_, hh), Qt.AlignCenter, tag)
            x += tw_
            if i < 3:
                p.setPen(QPen(QColor("#b8bec9"), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                ax = x + arrow_w / 2.0
                ay = y + hh / 2.0
                p.drawLine(QPointF(ax - 1.6, ay), QPointF(ax + 1.6, ay))
                p.drawLine(QPointF(ax + 0.5, ay - 1.6), QPointF(ax + 1.9, ay))
                p.drawLine(QPointF(ax + 0.5, ay + 1.6), QPointF(ax + 1.9, ay))
                x += arrow_w

    def _paint_horizontal(self, p: QPainter, w: int, h: int) -> None:
        # 宽屏：横向流程条（保持兼容），同样使用 SVG 图标与连接线
        cy = 18.0
        n = 5
        pad = 30.0
        step = (w - pad * 2) / (n - 1)
        r = 13.0
        xs = [pad + i * step for i in range(n)]
        for i in range(n - 1):
            x1, x2 = xs[i], xs[i + 1]
            k1, k2 = self.ORDER[i], self.ORDER[i + 1]
            style, lw = self._connector_style(k1, k2)
            if self.failed_stage == k2:
                col = QColor("#ff6b61")
            elif isinstance(style, str):
                col = QColor(self.BLUE)
            else:
                col = style
            p.setPen(QPen(col, lw, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x1, cy), QPointF(x2, cy))
            if (k1 in self.done and k2 == self.current and not self.reduced_motion):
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
            y = event.position().y()
            if self.HEADER_H <= y < self.HEADER_H + self.UPLINK_H:
                sval, _, sactive, stip = self._silent_view()
                self.setToolTip(
                    "两条上行路径：\n"
                    "↑ 指令式上行：本机收音/ASR → 云端 → 模型 → 白板（当前 "
                    + ("激活" if self.current in self.ORDER else "待命") + "）\n"
                    f"↻ 静默式上行：后台每 {self.silent_interval_s}s 预读卷面摘要（{stip}），不主动回答，可在“模型 / 语言…”里开关。")
                super().mouseMoveEvent(event)
                return
            if y >= self.height() - self.FOOTER_H - 2.0:
                self.setToolTip("流转拓扑：本机（摄像头/麦克风/ASR/白板）→ 云端（API 接入）→ 模型（LLM 解读）→ 白板（执行互动）。")
                super().mouseMoveEvent(event)
                return
            st = self.stage_at(y)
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
            return QSize(180, 168)
        return QSize(420, 54)