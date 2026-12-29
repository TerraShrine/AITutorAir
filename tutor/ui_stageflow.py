#!/usr/bin/env python3
"""StageFlow 双线状态机组件（r9，AITutorAir 离线本地组件）。

把旧五阶段“上传下达”小区域重做为 **双线状态机**：

- 前台交互线（左列，竖向）：待命 → 收音 → 转写 → 解答 → 白板 → 完成；
- 静默后台线（右列，竖向）：静默准备 → 已备思路；
- 全局节点（底部一行）：暂停、错误；
- 跨线虚线：待命 ↔ 静默准备（并行）、已备思路 → 解答（命中预思考汇入）、待命 → 解答（未命中直接上传）。

节点总数硬上限 10（``MAX_NODES = 10``）；每个节点一个本地矢量 SVG 图标
（``tutor/assets/state_icons/<state_id>.svg``，仅含 path/circle/rect/line 等矢量元素，
无 image/位图/base64，离线渲染，不依赖网络/emoji/像素生成模型）。

耗时口径（真实事件驱动，不造假数据）：
- 每条边只记录传入 ``at``（或 ``time.monotonic()``）的真实时间戳差值；
- 最近一次到达的边高亮 1.5s（``FLASH_S``），随后进入余辉态，保留“上次 xx ms”；
- 均值优先近 5 分钟窗口（窗口内 ≥3 个样本）；样本不足时退化为最近 5 次均值；
- 滚动保留最近 200 条 ``(t, ms)``，可经 ``stats_path`` 持久化为 JSON。

兼容旧 API（board.py 仍接线）：``set_stage(stage, detail)``、``mark_failed``、
``set_silent_upload``、``current / done / elapsed / failed_stage / ORDER / STAGES``、
``icon_pixmap``、``_row_geometry``、``_silent_view``、``_anim``。

新组件 API（供 board.py 主控接线，见 docs/状态机与双线模型说明.md §8）：
- ``set_node(node_id, detail="", *, at=None, **sub)``
- ``set_sub(**sub)``
- ``edge_stats(edge_id) -> dict``
- ``icon_paths() -> {state_id: abs_path}``
- ``assert_vector_icons() -> bool``
- ``export_state() -> dict``
- ``reset_stats()`` / ``flush()``
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QPainter, QPen, QPainterPath, QPixmap,
                           QRadialGradient)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

STATE_ICON_DIR = Path(__file__).resolve().parent / "assets" / "state_icons"
LEGACY_ICON_DIR = Path(__file__).resolve().parent / "assets" / "stage_icons"

# ---------------------------------------------------------------------------
# 节点 / 边 常量
# ---------------------------------------------------------------------------

MAX_NODES = 10
FLASH_S = 1.5            # 新到达边高亮时长（秒），之后进入余辉态
WINDOW_S = 300.0         # 均值窗口：近 5 分钟
RECENT_N = 5             # 窗口样本不足时：最近 5 次均值
ROLLING_CAP = 200        # 每条边滚动样本上限

NODES: list[dict[str, str]] = [
    {"id": "standby",         "label": "待命",     "line": "front", "desc": "待命 / 监听（热键、会话内等待提问）"},
    {"id": "listening",       "label": "收音",     "line": "front", "desc": "起音收音 / 唤醒后等待"},
    {"id": "recognizing",     "label": "转写",     "line": "front", "desc": "final ASR / partial 转写"},
    {"id": "solving",         "label": "解答",     "line": "front", "desc": "线上解答·核对纠偏 / 流式重试 / 逐字下传"},
    {"id": "board",           "label": "白板",     "line": "front", "desc": "白板渲染中 / 已渲染"},
    {"id": "idle_done",       "label": "完成",     "line": "global", "desc": "刚完成 / 空闲"},
    {"id": "bg_watch",        "label": "静默准备", "line": "back",   "desc": "运动观察 / 停稳 / 心跳 / 静默上行 / 卷面暂离"},
    {"id": "prethink_ready",  "label": "已备思路", "line": "back",   "desc": "后台已备 N 条新鲜思路（角标数字）"},
    {"id": "paused",          "label": "暂停",     "line": "global", "desc": "语音 / 后台 / 静默上行一并挂起"},
    {"id": "error",           "label": "错误",     "line": "global", "desc": "摄像头 / 麦克风 / Key / ASR / 求解异常"},
]
NODE_IDS: list[str] = [n["id"] for n in NODES]
NODE_BY_ID: dict[str, dict[str, str]] = {n["id"]: n for n in NODES}

# 前台线竖向顺序（左列）
FRONT_ORDER = ["standby", "listening", "recognizing", "solving", "board", "idle_done"]
# 后台线（右列）：bg_watch 对齐前台第 0 行，prethink_ready 对齐 solving 行
BACK_ROW = {"bg_watch": 0, "prethink_ready": 3}

# 有向边（edge_id, from, to, 类型）。`*` 为通配（任意节点 → 暂停 / 错误）。
EDGES: list[dict[str, str]] = [
    {"edge_id": "e1_standby_listening",       "fr": "standby",        "to": "listening",      "kind": "front"},
    {"edge_id": "e2_listening_recognizing",    "fr": "listening",      "to": "recognizing",    "kind": "front"},
    {"edge_id": "e3_recognizing_solving",     "fr": "recognizing",    "to": "solving",        "kind": "front"},
    {"edge_id": "e4_solving_board",           "fr": "solving",        "to": "board",           "kind": "front"},
    {"edge_id": "e5_board_idle_done",         "fr": "board",          "to": "idle_done",       "kind": "front"},
    {"edge_id": "e6_idle_done_standby",       "fr": "idle_done",      "to": "standby",         "kind": "front"},
    {"edge_id": "e7a_standby_bg_watch",       "fr": "standby",        "to": "bg_watch",        "kind": "cross"},
    {"edge_id": "e7b_bg_watch_standby",       "fr": "bg_watch",       "to": "standby",         "kind": "cross"},
    {"edge_id": "e8_bg_watch_prethink",       "fr": "bg_watch",       "to": "prethink_ready",  "kind": "back"},
    {"edge_id": "e9_prethink_solving",        "fr": "prethink_ready", "to": "solving",         "kind": "cross"},
    {"edge_id": "e10_standby_solving",        "fr": "standby",        "to": "solving",         "kind": "cross"},
    {"edge_id": "e11_solving_retry",          "fr": "solving",        "to": "solving",         "kind": "self"},
    {"edge_id": "e12_any_paused",             "fr": "*",              "to": "paused",          "kind": "global"},
    {"edge_id": "e13_paused_resume",          "fr": "paused",         "to": "*",               "kind": "global"},
    {"edge_id": "e14_any_error",              "fr": "*",              "to": "error",           "kind": "global"},
    {"edge_id": "e15_error_standby",          "fr": "error",          "to": "standby",         "kind": "global"},
]
EDGE_BY_ID: dict[str, dict[str, str]] = {e["edge_id"]: e for e in EDGES}

# 旧五阶段 → 新节点（兼容 board.py 既有 set_stage 接线）
LEGACY_NODE: dict[str, str] = {
    "receive": "listening", "convert": "recognizing", "process": "solving",
    "downlink": "solving", "execute": "board", "idle": "standby",
}
NODE_TO_LEGACY: dict[str, str] = {
    "listening": "receive", "recognizing": "convert", "solving": "process",
    "board": "execute", "standby": "idle", "idle_done": "idle",
    "bg_watch": "idle", "prethink_ready": "idle", "paused": "idle", "error": "idle",
}


def resolve_edge(fr: str, to: str) -> str:
    """按 (from, to) 解析有向边 id；通配边优先；未登记的迁移退化为派生边 id。"""
    for e in EDGES:
        if e["fr"] == fr and e["to"] == to:
            return e["edge_id"]
    if to == "paused":
        return "e12_any_paused"
    if to == "error":
        return "e14_any_error"
    if fr == "paused":
        return "e13_paused_resume"
    if fr == "error" and to == "standby":
        return "e15_error_standby"
    return f"edge_{fr}_{to}"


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


def _fmt_ms(ms: float | None) -> str:
    if ms is None:
        return "—"
    return f"{ms:,.0f} ms"


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        try:
            if event.button() == Qt.LeftButton:
                self.clicked.emit()
        finally:
            super().mousePressEvent(event)


class _EdgeStat:
    """单条边的滚动样本与均值口径（窗口均值优先，样本不足退化最近 N 次）。"""

    __slots__ = ("samples",)

    def __init__(self, samples: list[list[float]] | None = None) -> None:
        self.samples: list[list[float]] = list(samples or [])

    def add(self, t: float, ms: float) -> None:
        self.samples.append([float(t), float(ms)])
        if len(self.samples) > ROLLING_CAP:
            self.samples = self.samples[-ROLLING_CAP:]

    def snapshot(self, now: float) -> dict[str, Any]:
        if not self.samples:
            return {"last_ms": None, "avg_ms": None, "avg_basis": "",
                    "n_window": 0, "n_samples": 0, "avg_recent": None, "n_recent": 0}
        last_ms = self.samples[-1][1]
        window = [ms for t, ms in self.samples if t >= now - WINDOW_S]
        recent = [ms for _, ms in self.samples[-RECENT_N:]]
        avg_recent = sum(recent) / len(recent)
        if len(window) >= 3:
            avg_ms = sum(window) / len(window)
            basis = "近5分钟"
            n_win = len(window)
        else:
            avg_ms = avg_recent
            basis = "近5次"
            n_win = len(window)
        return {
            "last_ms": round(last_ms, 1),
            "avg_ms": round(avg_ms, 1),
            "avg_basis": basis,
            "n_window": n_win,
            "n_samples": len(self.samples),
            "avg_recent": round(avg_recent, 1),
            "n_recent": len(recent),
        }


class StageFlow(QWidget):
    """双线状态机组件（前台线 / 后台线 / 全局节点，本地矢量 SVG，离线渲染）。"""

    # 兼容旧接线：旧五阶段元数据（board.py 导出/兜底映射仍读取）
    STAGES = [("receive", "接收"), ("convert", "转换"), ("process", "处理"),
              ("downlink", "下发"), ("execute", "执行")]
    ORDER = ["receive", "convert", "process", "downlink", "execute"]

    BLUE = "#0071e3"
    BLUE_DARK = "#0757c2"
    GREEN = "#34c759"
    GREEN_DARK = "#167c39"
    RED = "#ff3b30"
    RED_DARK = "#c40012"
    TEAL = "#0a7a6f"
    GRAY = "#8e8e93"
    CONN_GRAY = "#c3c9d4"

    # r11: 卡片按“两列节点 + 各自标签列 + 中间走线/耗时通道”设计（默认 284×316，最小 236）。
    # 旧值 180×284 会把后台线标签与耗时胶囊裁到卡片外，r11 起不再使用。
    CARD_W = 284
    CARD_H = 296
    X_FRONT = 34.0          # 前台节点中心 x（左侧留 24px 走 e6 回环 / e10 直传两条边）
    X_BACK_PAD = 24.0       # 后台节点中心距右边缘
    R_NODE = 10.5

    def __init__(self, parent: Any = None, stats_path: str | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("stageFlow")
        assert len(NODES) <= MAX_NODES, f"节点数 {len(NODES)} 超过硬上限 {MAX_NODES}"

        # ---- 新组件状态 ----
        self.node: str = "standby"
        self.sub: dict[str, Any] = {}
        self._detail = ""
        self._last_node_at: float | None = None
        self._stats: dict[str, _EdgeStat] = {}
        self._flash_until: dict[str, float] = {}
        self._stats_path = str(stats_path) if stats_path else None
        self._phase = 0.0
        self.reduced_motion = _detect_reduce_motion()
        self._icon_cache: dict[tuple[str, str, int], QPixmap] = {}

        # ---- 旧 API 影子状态（兼容 board.py）----
        self.current: str = "idle"
        self.done: set[str] = set()
        self.failed_stage: str | None = None
        self.elapsed: dict[str, float] = {}
        self._stage_t: float | None = None
        self.silent_enabled = False
        self.silent_status = "off"
        self.silent_at = 0.0
        self.silent_interval_s = 60

        self._anim = QTimer(self)
        self._anim.setInterval(70)
        self._anim.timeout.connect(self._on_anim)

        self._load_stats()
        self.setMinimumWidth(236)
        self.setFixedHeight(self.CARD_H)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self._base_tip = (
            "双线状态机（真实事件驱动）：前台线 待命→收音→转写→解答→白板→完成；"
            "后台线 静默准备→已备思路（并行，不打扰前台）；暂停 / 错误为全局节点。\n"
            "边耗时来自真实事件时间戳；高亮 1.5s 后保留上次耗时余辉；均值口径：近 5 分钟窗口，样本不足时退化最近 5 次。"
        )
        self.setToolTip(self._base_tip)
        self.setAccessibleName("状态机：standby")

    # ===================================================================
    # 时钟 / 动画
    # ===================================================================

    def _now(self) -> float:
        return time.monotonic()

    def _on_anim(self) -> None:
        self._phase = (self._phase + 0.085) % 1.0
        self.update()

    def set_reduced_motion(self, enabled: bool = True) -> None:
        self.reduced_motion = bool(enabled)
        if self.reduced_motion:
            self._anim.stop()
            self._phase = 0.0
        elif self.node not in ("standby",) and self.failed_stage is None:
            self._anim.start()
        self.update()

    def _ensure_anim(self) -> None:
        if self.reduced_motion:
            self._anim.stop()
            return
        if self.node not in ("standby",) and not self._anim.isActive():
            self._anim.start()

    # ===================================================================
    # 新事件 API
    # ===================================================================

    def set_node(self, node_id: str, detail: str = "", *, at: float | None = None,
                 **sub: Any) -> None:
        """引擎真实事件到达时调用。

        - ``at``：事件单调时间戳（缺省取 ``time.monotonic()``）；边耗时 = 两次事件真实差值。
        - ``**sub``：子态字段，如 ``hotkey_mode / hotkey_down / session_active``、
          ``scan_reason / silent_status / page_visible``、``prethink_hit / prethink_id /
          prethink_angles / streaming / delta / prethink_count``。
        """
        now = at if at is not None else self._now()
        if node_id not in NODE_BY_ID:
            node_id = "standby"
        self.set_sub(**sub)
        if detail:
            self._detail = detail

        if self.node != node_id and self._last_node_at is not None:
            edge_id = resolve_edge(self.node, node_id)
            ms = max(0.0, (now - self._last_node_at) * 1000.0)
            self._record_edge(edge_id, now, ms)
            self._flash_until[edge_id] = now + FLASH_S
        elif self.node == node_id and sub.get("retry"):
            # 自环：解答内 fast → streaming 重试
            edge_id = resolve_edge(self.node, node_id)
            ms = max(0.0, (now - self._last_node_at) * 1000.0) if self._last_node_at is not None else 0.0
            self._record_edge(edge_id, now, ms)
            self._flash_until[edge_id] = now + FLASH_S

        self.node = node_id
        self._last_node_at = now
        self._sync_legacy()
        self._ensure_anim()
        self.setAccessibleName("状态机：" + self.node)
        self.update()

    def set_sub(self, **sub: Any) -> None:
        """仅更新子态（不迁移节点、不产生边耗时）。"""
        self.sub.update({k: v for k, v in sub.items() if v is not None})
        self.update()

    def edge_stats(self, edge_id: str, now: float | None = None) -> dict[str, Any]:
        """返回某条边的最近一次 / 均值 / 口径 / 样本数；无样本时数值为 None。"""
        stat = self._stats.get(edge_id)
        t0 = self._now() if now is None else now
        return stat.snapshot(t0) if stat else _EdgeStat().snapshot(t0)

    def _edge_tooltip_line(self, eid: str) -> str:
        s = self.edge_stats(eid)
        if s["last_ms"] is None:
            return ""
        return (f"{eid}: 最近 {_fmt_ms(s['last_ms'])}，"
                f"{s['avg_basis']}均值 {_fmt_ms(s['avg_ms'])}（窗口 n={s['n_window']} / 总 n={s['n_samples']}）")

    def reset_stats(self) -> None:
        """清空全部边样本并落盘。"""
        self._stats = {}
        self._flash_until = {}
        self.flush()

    def flush(self) -> None:
        """把样本持久化到 stats_path（文件损坏/无路径时静默容错）。"""
        if not self._stats_path:
            return
        try:
            payload = {"edges": {eid: s.samples for eid, s in self._stats.items()}}
            Path(self._stats_path).write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    # ===================================================================
    # 统计 / 持久化内部
    # ===================================================================

    def _record_edge(self, edge_id: str, now: float, ms: float) -> None:
        stat = self._stats.setdefault(edge_id, _EdgeStat())
        stat.add(now, ms)
        self.flush()

    def _load_stats(self) -> None:
        if not self._stats_path:
            return
        try:
            p = Path(self._stats_path)
            if not p.is_file():
                return
            data = json.loads(p.read_text(encoding="utf-8"))
            edges = data.get("edges", {})
            for eid, samples in edges.items():
                if isinstance(samples, list):
                    self._stats[eid] = _EdgeStat([list(s) for s in samples])
        except Exception:
            self._stats = {}

    # ===================================================================
    # 旧 API 兼容（board.py 既有接线）
    # ===================================================================

    def set_stage(self, stage: str, detail: str = "") -> None:
        """旧五阶段入口：映射到新节点，保留旧 current/done/elapsed 语义。"""
        stage = stage if stage in self.ORDER else "idle"
        self._detail = detail or ""
        self.failed_stage = None
        now = self._now()
        if stage == "idle":
            self._apply_node("standby", detail, at=now)
            self.current = "idle"
            self.done = set()
            self.elapsed = {}
            self._stage_t = None
            self._anim.stop()
            self._phase = 0.0
        else:
            if self.current in self.ORDER and self.current != stage and self._stage_t is not None:
                self.elapsed[self.current] = max(0.0, now - self._stage_t)
            idx = self.ORDER.index(stage)
            self.done = set(self.ORDER[:idx])
            self._apply_node(LEGACY_NODE[stage], detail, at=now)
            self.current = stage
            self._stage_t = now
            if self.reduced_motion:
                self._anim.stop()
            elif not self._anim.isActive():
                self._anim.start()
        self.setAccessibleName("状态流：" + self.current)
        self.update()

    def mark_failed(self, stage: str | None = None, detail: str = "") -> None:
        """把当前阶段（或指定阶段）标为失败红态，落到全局 error 节点。"""
        st = stage if stage in self.ORDER else (self.current if self.current in self.ORDER else None)
        now = self._now()
        if self.current in self.ORDER and self.current != st and self._stage_t is not None:
            self.elapsed[self.current] = max(0.0, now - self._stage_t)
        self.failed_stage = st
        self._apply_node("error", detail, at=now)
        if detail:
            self._detail = detail
        self._stage_t = now
        self._anim.stop()
        self.setAccessibleName("状态流：failed")
        self.update()

    def set_silent_upload(self, enabled: bool, status: str = "off", at: float = 0.0,
                          interval_s: int = 60) -> None:
        """静默式上行指示（真实调度器状态；并入后台线子态）。"""
        self.silent_enabled = bool(enabled)
        self.silent_status = str(status or ("off" if not enabled else "idle"))
        self.silent_at = float(at or 0.0)
        try:
            self.silent_interval_s = max(1, int(interval_s))
        except Exception:
            self.silent_interval_s = 60
        self.sub["silent_status"] = self.silent_status
        self.sub["silent_interval_s"] = self.silent_interval_s
        self.update()

    def _apply_node(self, node_id: str, detail: str = "", at: float | None = None) -> None:
        now = at if at is not None else self._now()
        if self.node != node_id and self._last_node_at is not None:
            edge_id = resolve_edge(self.node, node_id)
            ms = max(0.0, (now - self._last_node_at) * 1000.0)
            self._record_edge(edge_id, now, ms)
            self._flash_until[edge_id] = now + FLASH_S
        self.node = node_id
        self._last_node_at = now
        if detail:
            self._detail = detail

    def _sync_legacy(self) -> None:
        """新节点 → 旧影子状态（失败红态期间不覆盖 current）。"""
        if self.failed_stage is None:
            self.current = NODE_TO_LEGACY.get(self.node, "idle")
        idx = self.ORDER.index(self.current) if self.current in self.ORDER else -1
        self.done = set(self.ORDER[:idx]) if idx >= 0 else set()

    def _silent_view(self) -> tuple[str, QColor, bool, str]:
        """返回 (右侧小字, 颜色, 是否激活, tooltip 状态)。"""
        if not self.silent_enabled:
            return "关", QColor("#9a9fa8"), False, "未开启"
        iv = f"{self.silent_interval_s}s"
        if not self.silent_at:
            return iv, QColor(self.TEAL), True, "待命"
        age = max(0.0, time.time() - self.silent_at)
        if self.silent_status == "ok":
            if age <= max(5.0, self.silent_interval_s * 2.0):
                return "就绪", QColor(self.TEAL), True, f"{int(age)}s 前成功"
            return iv, QColor(self.TEAL), True, f"上次成功 {int(age)}s 前"
        if self.silent_status in ("fail", "error"):
            return "失败", QColor(self.RED_DARK), True, f"{int(age)}s 前失败"
        return iv, QColor(self.TEAL), True, "运行中"

    # ===================================================================
    # SVG 资产
    # ===================================================================

    def _icon_file(self, kind: str) -> Path:
        if kind in NODE_BY_ID:
            return STATE_ICON_DIR / f"{kind}.svg"
        return LEGACY_ICON_DIR / f"{kind}.svg"

    def _icon_renderer(self, kind: str) -> QSvgRenderer | None:
        path = self._icon_file(kind)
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
        """返回 {state_id: 本地 SVG 绝对路径}（供测试/核验/导出）。"""
        return {nid: str(STATE_ICON_DIR / f"{nid}.svg") for nid in NODE_IDS}

    def assert_vector_icons(self) -> bool:
        """扫描全部节点图标：必须存在、含矢量元素、无 image/位图/base64。"""
        vector_tags = ("<path", "<circle", "<ellipse", "<rect", "<line", "<polyline", "<polygon")
        for nid in NODE_IDS:
            p = STATE_ICON_DIR / f"{nid}.svg"
            if not p.is_file():
                raise AssertionError(f"图标缺失：{p}")
            txt = p.read_text(encoding="utf-8").lower()
            for bad in ("<image", "base64", "data:image"):
                if bad in txt:
                    raise AssertionError(f"图标含位图/内嵌数据：{p} ({bad})")
            if not any(tag in txt for tag in vector_tags):
                raise AssertionError(f"图标缺矢量元素：{p}")
        return True

    # ===================================================================
    # 导出
    # ===================================================================

    def export_state(self) -> dict[str, Any]:
        now = self._now()
        edges: list[dict[str, Any]] = []
        for e in EDGES:
            snap = self.edge_stats(e["edge_id"])
            edges.append({"edge_id": e["edge_id"], "fr": e["fr"], "to": e["to"],
                          "kind": e["kind"], **snap})
        for eid in self._stats:  # 未登记的派生边也一并导出
            if eid not in EDGE_BY_ID:
                snap = self.edge_stats(eid)
                edges.append({"edge_id": eid, "fr": "?", "to": "?", "kind": "dynamic", **snap})
        return {
            "nodes_count": len(NODES),
            "max_nodes": MAX_NODES,
            "current": self.node,
            "sub": dict(self.sub),
            "edges": edges,
            "icons": self.icon_paths(),
            "vector_only": self.assert_vector_icons(),
        }

    # ===================================================================
    # 布局几何
    # ===================================================================

    def _row_geometry(self, w: int, h: int) -> tuple[float, float, float]:
        """返回 (首行顶部 y, 前台行高, 前台节点中心 x)。

        r11：行高按 6 行 + 顶部标题/跨线带(32) + 底部全局节点带(46) 均分，保证 6 个前台节点、
        2 个后台节点与底部暂停/错误两行都在卡片内，不再被中缝裁掉。
        """
        top = 32.0
        row_h = max(24.0, (h - top - 46.0) / 6.0)
        return top, row_h, 22.0

    def _node_geom(self) -> dict[str, tuple[float, float]]:
        w, h = float(self.width()), float(self.height())
        top, row_h, _ = self._row_geometry(int(w), int(h))
        x_front = self.X_FRONT
        x_back = w - self.X_BACK_PAD
        geom: dict[str, tuple[float, float]] = {}
        for i, nid in enumerate(FRONT_ORDER):
            geom[nid] = (x_front, top + row_h * (i + 0.5))
        for nid, row in BACK_ROW.items():
            geom[nid] = (x_back, top + row_h * (row + 0.5))
        gy = h - 20.0
        geom["paused"] = (w * 0.22, gy)
        geom["error"] = (w * 0.60, gy)
        return geom

    # ===================================================================
    # 绘制
    # ===================================================================

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        self._paint_card(p, w, h)
        geom = self._node_geom()
        self._paint_edges(p, geom, w, h)
        self._paint_nodes(p, geom)
        p.end()

    def _font(self, pt: float, bold: bool = False) -> QFont:
        f = QFont("PingFang SC", int(round(pt)))
        try:
            f.setPointSizeF(pt)
        except Exception:
            pass
        f.setBold(bold)
        return f

    def _paint_card(self, p: QPainter, w: int, h: int) -> None:
        top, row_h, _ = self._row_geometry(w, h)
        y0 = top + row_h * 0.5
        p.setPen(QPen(QColor("#e4e8ef"), 1.0))
        p.setBrush(QColor("#f7f9fc"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)
        p.setPen(QColor("#6e6e73"))
        p.setFont(self._font(8.6, True))
        p.drawText(QRectF(10.0, 2.0, w - 20.0, 13.0), Qt.AlignLeft | Qt.AlignVCenter, "状态机 · 双线")
        p.setFont(self._font(7.0))
        p.setPen(QColor("#9a9fa8"))
        # 两列小标题放在各自节点列正上方（r11：旧版压着 e7 虚线且偏左）
        p.drawText(QRectF(self.X_FRONT - 30.0, 16.0, 60.0, 10.0), Qt.AlignHCenter | Qt.AlignVCenter, "前台线")
        p.drawText(QRectF(w - self.X_BACK_PAD - 30.0, 16.0, 60.0, 10.0), Qt.AlignHCenter | Qt.AlignVCenter, "后台线")
        # 独占色带上的图例：蓝色＝当前节点，小胶囊＝真实 ms（1.5 s 亮起后留“上次 xx ms”余辉）
        p.setPen(QColor("#a0a5ae"))
        p.setFont(self._font(6.6))
        p.drawText(QRectF(w - 108.0, 3.0, 98.0, 11.0), Qt.AlignRight | Qt.AlignVCenter, "边标签＝实测 ms")
        _ = y0

    def _edge_visual(self, edge_id: str, now: float) -> tuple[QColor, float, str]:
        """返回 (线色, 线宽, 标签)。"""
        stat = self._stats.get(edge_id)
        snap = stat.snapshot(now) if stat else None
        flashing = now < self._flash_until.get(edge_id, 0.0)
        if flashing:
            return QColor(self.BLUE), 2.4, _fmt_ms(snap["last_ms"]) if snap else ""
        if snap and snap["last_ms"] is not None:
            return QColor("#9fc3ec"), 1.6, f"上次 {_fmt_ms(snap['last_ms'])}"
        return QColor(self.CONN_GRAY), 1.4, ""

    def _paint_edges(self, p: QPainter, geom: dict[str, tuple[float, float]], w: int, h: int) -> None:
        """r11：15 条可见边全部走各自的通道，不穿字、不压节点。

        - e1–e5 前台竖链：ms 胶囊贴在节点左标签列（x = 节点右缘 + 4，左对齐）
        - e8 后台竖线：ms 胶囊右对齐到后台节点左缘 - 4（旧版画在 x1-8 会压到前台文字）
        - e7a/e7b 跨线虚线：走“前台线/后台线”小标题下方的独立空带（旧版 y1-8 压标题）
        - e9 预思考汇入：从已备思路底部下探到第 4 行下方走廊，再横到左边距上钩进解答节点
        - e6 完成→待命 回环：左侧 x=8 虚线；e10 待命→解答 直传：左侧 x=17 虚线（未命中时走）
        - e12–e15 任意→暂停/错误：底部全局带一条点线统括，当前态再画短虚线
        """
        now = self._now()
        top, row_h, _ = self._row_geometry(w, h)
        r = self.R_NODE
        x_front = geom["standby"][0]
        x_back = geom["bg_watch"][0]
        gy = h - 20.0
        # ---- e6 完成→待命（左侧外圈回环） + e10 待命→解答（左侧内圈直传）----
        (fx0, fy0), (_, fy5) = geom["standby"], geom["idle_done"]
        p.setPen(QPen(QColor("#b9c3d0"), 1.1, Qt.DashLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        loop_x = 8.0
        path = QPainterPath()
        path.moveTo(fx0 - r - 0.5, fy5)
        path.lineTo(loop_x + 3.0, fy5)
        path.quadTo(loop_x, fy5, loop_x, fy5 - 3.0)
        path.lineTo(loop_x, fy0 + 3.0)
        path.quadTo(loop_x, fy0, loop_x + 3.0, fy0)
        path.lineTo(fx0 - r - 0.5, fy0)
        p.drawPath(path)
        bypass_x = 17.0
        _, fy3 = geom["solving"]
        path = QPainterPath()
        path.moveTo(fx0 - r - 0.5, fy0 + 3.0)
        path.lineTo(bypass_x, fy0 + 3.0)
        path.lineTo(bypass_x, fy3 - 3.0)
        path.quadTo(bypass_x, fy3, bypass_x + 3.0, fy3)
        path.lineTo(fx0 - r - 0.5, fy3)
        p.setPen(QPen(QColor("#c9d2de"), 1.0, Qt.DotLine, Qt.RoundCap))
        p.drawPath(path)
        # ---- e9 已备思路 → 解答（走廊走线，避免横穿两列标签）----
        (bx, by), (sx, sy) = geom["prethink_ready"], geom["solving"]
        color, lw, label = self._edge_visual("e9_prethink_solving", now)
        yb = by + row_h * 0.62
        xL = fx0 - r + 1.0
        path = QPainterPath()
        path.moveTo(bx, by + r)
        path.lineTo(bx, yb - 3.0)
        path.quadTo(bx, yb, bx - 3.0, yb)
        path.lineTo(xL + 3.0, yb)
        path.quadTo(xL, yb, xL, yb - 3.0)
        path.lineTo(xL, sy)
        path.lineTo(sx - r, sy)
        p.setPen(QPen(color, lw, Qt.DashLine, Qt.RoundCap))
        p.drawPath(path)
        self._draw_edge_label(p, (bx + xL) / 2.0 + 14.0, yb, label or "预思考汇入", color)
        # ---- 前台竖链 e1–e5 ----
        for eid in ("e1_standby_listening", "e2_listening_recognizing",
                    "e3_recognizing_solving", "e4_solving_board", "e5_board_idle_done"):
            e = EDGE_BY_ID[eid]
            (x1, y1), (x2, y2) = geom[e["fr"]], geom[e["to"]]
            color, lw, label = self._edge_visual(eid, now)
            pen = QPen(color, lw, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(x1, y1 + r), QPointF(x2, y2 - r))
            self._draw_edge_label(p, x1 + r + 4.0, (y1 + y2) / 2.0, label, color, align_right=False)
        # ---- 后台竖线 e8 ----
        e = EDGE_BY_ID["e8_bg_watch_prethink"]
        (x1, y1), (x2, y2) = geom[e["fr"]], geom[e["to"]]
        color, lw, label = self._edge_visual("e8_bg_watch_prethink", now)
        p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x1, y1 + r), QPointF(x2, y2 - r))
        self._draw_edge_label(p, x1 - r - 4.0, (y1 + y2) / 2.0, label, color, align_right=True)
        # ---- e7a/e7b 跨线虚线：走小标题下方、第一行节点上方的空带（r11：带白底胶囊，不压标题也不压节点）----
        y_cross = top - 5.0
        for eid in ("e7a_standby_bg_watch", "e7b_bg_watch_standby"):
            color, _, _ = self._edge_visual(eid, now)
            p.setPen(QPen(color, 1.3, Qt.DashLine, Qt.RoundCap))
            p.drawLine(QPointF(x_front, y_cross), QPointF(x_back, y_cross))
        self._draw_edge_label_center(p, w / 2.0, y_cross, "跨线 · 并行静默", QColor("#7d8794"))
        # ---- e12–e15 任意 → 暂停 / 错误：底部全局带 ----
        y_any = gy - 22.0
        p.setPen(QPen(QColor("#cdd4de"), 1.0, Qt.DotLine, Qt.RoundCap))
        p.drawLine(QPointF(fx0, y_any), QPointF(x_back, y_any))
        p.setFont(self._font(6.4))
        p.setPen(QColor("#8a94a3"))
        p.drawText(QRectF(w / 2.0 - 62.0, y_any - 14.0, 124.0, 13.0), Qt.AlignCenter,
                   "任意状态 → 暂停 / 错误")
        for eid, target in (("e12_any_paused", "paused"), ("e14_any_error", "error")):
            xg, yg = geom[target]
            cur = (self.node == target)
            p.setPen(QPen(QColor(self.BLUE) if cur else QColor("#d6dbe3"),
                          1.4 if cur else 1.0, Qt.DashLine, Qt.RoundCap))
            p.drawLine(QPointF(xg, yg - r), QPointF(xg, y_any))

    def _draw_edge_label(self, p: QPainter, x: float, y: float, label: str,
                         color: QColor, align_right: bool = False) -> None:
        if not label:
            return
        f = self._font(7.0)
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(label)
        bx = x - tw - 8.0 if align_right else x
        rect = QRectF(bx, y - 6.5, tw + 8.0, 13.0)
        p.setPen(QPen(QColor(0, 0, 0, 28), 0.8))
        p.setBrush(QColor(255, 255, 255, 229))
        p.drawRoundedRect(rect, 4.0, 4.0)
        p.setPen(color)
        p.drawText(rect, Qt.AlignCenter, label)

    def _draw_edge_label_center(self, p: QPainter, cx: float, y: float, label: str, color: QColor) -> None:
        f = self._font(7.0)
        tw = QFontMetrics(f).horizontalAdvance(label)
        self._draw_edge_label(p, cx - tw / 2.0 - 4.0, y, label, color, align_right=False)

    def _node_state(self, nid: str) -> str:
        if nid == self.node:
            if nid == "error":
                return "fail"
            if nid == "paused":
                return "paused"
            return "current"
        return "idle"

    def _paint_nodes(self, p: QPainter, geom: dict[str, tuple[float, float]]) -> None:
        w = float(self.width())
        for nid in NODE_IDS:
            cx, cy = geom[nid]
            state = self._node_state(nid)
            line = NODE_BY_ID[nid]["line"]
            r = 10.5

            # 当前节点脉冲光环（reduced motion 时静止单环）
            if state == "current" and not self.reduced_motion:
                for j in range(2):
                    ph = (self._phase + j * 0.5) % 1.0
                    alpha = int(70 * (1.0 - ph))
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(0, 113, 227, alpha))
                    rr = r + 1.4 + ph * 3.2
                    p.drawEllipse(QPointF(cx, cy), rr, rr)
            elif state == "current" and self.reduced_motion:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 113, 227, 45))
                p.drawEllipse(QPointF(cx, cy), r + 2.6, r + 2.6)

            # 节点底座
            if state == "current":
                p.setPen(QPen(QColor("#ffffff"), 1.4))
                grad = QRadialGradient(QPointF(cx - 2.4, cy - 2.6), r * 2.0)
                grad.setColorAt(0.0, QColor("#5aabff"))
                grad.setColorAt(0.55, QColor(self.BLUE))
                grad.setColorAt(1.0, QColor("#0060c7"))
                p.setBrush(grad)
                p.drawEllipse(QPointF(cx, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.42
            elif state == "fail":
                p.setPen(QPen(QColor("#ffb3ae"), 1.3))
                p.setBrush(QColor(self.RED))
                p.drawEllipse(QPointF(cx, cy), r, r)
                icon_col, icon_s = "#ffffff", r * 1.38
            elif state == "paused":
                p.setPen(QPen(QColor("#b9bfc9"), 1.3))
                p.setBrush(QColor("#eceff3"))
                p.drawEllipse(QPointF(cx, cy), r, r)
                icon_col, icon_s = "#6e6e73", r * 1.38
            elif line == "back":
                p.setPen(QPen(QColor("#9fd8d1"), 1.2))
                p.setBrush(QColor("#ecfaf7"))
                p.drawEllipse(QPointF(cx, cy), r, r)
                icon_col, icon_s = self.TEAL, r * 1.36
            else:
                p.setPen(QPen(QColor("#cfd5de"), 1.2))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(cx, cy), r, r)
                icon_col, icon_s = "#9a9fa8", r * 1.34

            pm = self.icon_pixmap(nid, icon_col, int(round(icon_s)))
            p.drawPixmap(QRectF(cx - icon_s / 2, cy - icon_s / 2, icon_s, icon_s), pm,
                         QRectF(0, 0, pm.width(), pm.height()))

            # 角标：已备思路条数 / 命中预思考
            badge = self._badge_text(nid)
            if badge:
                bx, by, br = cx + r * 0.66, cy - r * 0.66, 5.0
                p.setPen(QPen(QColor("#ffffff"), 1.1))
                p.setBrush(QColor(self.GREEN))
                p.drawEllipse(QPointF(bx, by), br, br)
                p.setFont(self._font(6.4, True))
                p.setPen(QColor("#ffffff"))
                p.drawText(QRectF(bx - br, by - br, br * 2, br * 2), Qt.AlignCenter, badge)

            # 短中文名：前台线标签在节点右列（左对齐），后台线标签在节点左列（右对齐，宽度足够放 4 个字）
            label = NODE_BY_ID[nid]["label"]
            name_col = (QColor(self.BLUE_DARK) if state == "current" else
                        (QColor(self.RED_DARK) if state == "fail" else
                         (QColor("#6e6e73") if line != "back" else QColor("#0a6a60"))))
            f_name = self._font(8.6, bold=(state == "current"))
            p.setFont(f_name)
            p.setPen(name_col)
            if line == "back":
                bw = max(72.0, float(QFontMetrics(f_name).horizontalAdvance(label)) + 10.0)
                name_rect = QRectF(cx - r - 6.0 - bw, cy - 8.5, bw, 12.0)
                align = Qt.AlignRight | Qt.AlignVCenter
            elif line == "global":
                # 底部全局节点（暂停 / 错误）：标签向右余下整行都可用，不再为后台列预留宽度，
                # 否则 x=0.60w 的“错误”文字会被 elide 成空（r12 修复）
                name_rect = QRectF(cx + r + 5.0, cy - 8.5, max(40.0, w - 8.0 - (cx + r + 5.0)), 12.0)
                align = Qt.AlignLeft | Qt.AlignVCenter
            else:
                name_rect = QRectF(cx + r + 5.0, cy - 8.5, w - self.X_BACK_PAD - (cx + r + 5.0) - 78.0, 12.0)
                align = Qt.AlignLeft | Qt.AlignVCenter
            fm = QFontMetrics(f_name)
            label = fm.elidedText(label, Qt.ElideRight, int(name_rect.width()))
            p.drawText(name_rect, align, label)
            # 子态小字（后台线不再叠子态，避免与前台列文字/边标签重叠）
            sub_txt = "" if line == "back" else self._sub_text(nid)
            if sub_txt:
                f_sub = self._font(6.8)
                p.setFont(f_sub)
                p.setPen(QColor("#999ea7"))
                if line == "global":
                    sub_rect = QRectF(cx + r + 5.0, cy + 2.0, max(40.0, w - 8.0 - (cx + r + 5.0)), 9.5)
                else:
                    sub_rect = QRectF(cx + r + 5.0, cy + 2.0, w - self.X_BACK_PAD - (cx + r + 5.0) - 78.0, 9.5)
                sub_txt = QFontMetrics(f_sub).elidedText(sub_txt, Qt.ElideRight, int(sub_rect.width()))
                p.drawText(sub_rect, Qt.AlignLeft | Qt.AlignVCenter, sub_txt)

    def _badge_text(self, nid: str) -> str:
        if nid == "prethink_ready":
            n = self.sub.get("prethink_count") or self.sub.get("prethink_angles")
            if n:
                return str(n)
        if nid == "solving" and self.sub.get("prethink_hit"):
            return "预"
        return ""

    def _sub_text(self, nid: str) -> str:
        if nid == "standby":
            if self.sub.get("hotkey_down"):
                return "热键按住监听"
            if self.sub.get("hotkey_mode") == "hotkey":
                return "热键待命"
            if self.sub.get("session_active"):
                return "会话内等待提问"
            return "待命"
        if nid == "listening":
            return "唤醒后等待" if self.sub.get("session_active") else "起音收音"
        if nid == "recognizing":
            return "partial" if self.sub.get("partial") else "final ASR"
        if nid == "solving":
            if self.sub.get("prethink_hit"):
                return "命中预思考·核对"
            if self.sub.get("streaming") == "retry":
                return "流式重试"
            if self.sub.get("delta"):
                return "逐字下传"
            return "上传模型解读"
        if nid == "board":
            return "已渲染" if self.sub.get("rendered") else "渲染中"
        if nid == "bg_watch":
            reason = self.sub.get("scan_reason")
            mp = {"motion": "运动观察", "settled": "停稳补稿", "heartbeat": "心跳",
                  "static": "静止待命", "absent": "卷面暂离"}
            if reason in mp:
                return mp[reason]
            if self.sub.get("silent_status") == "ok":
                return "静默上行就绪"
            return "后台并行观察"
        if nid == "prethink_ready":
            return "已备新鲜思路"
        if nid == "paused":
            return "已挂起"
        if nid == "error":
            # 只有当前状态确实处于 error 时才显示具体异常信息，其余时候给固定说明，避免把普通进度文字挂在“错误”下面
            return str(self._detail or "异常提示")[:10] if self.node == "error" else "异常提示"
        return ""

    # ===================================================================
    # 悬停 / 尺寸
    # ===================================================================

    def node_at(self, x: float, y: float) -> str | None:
        geom = self._node_geom()
        for nid, (cx, cy) in geom.items():
            if abs(x - cx) <= 14.0 and abs(y - cy) <= 12.0:
                return nid
        return None

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        try:
            pos = event.position()
            nid = self.node_at(pos.x(), pos.y())
            if nid:
                snap_lines = []
                for e in EDGES:
                    if e["fr"] == nid or e["to"] == nid:
                        line = self._edge_tooltip_line(e["edge_id"])
                        if line:
                            snap_lines.append(line)
                extra = self._detail if self.node == nid else NODE_BY_ID[nid]["desc"]
                tip = f"{NODE_BY_ID[nid]['label']} · {extra}"
                if snap_lines:
                    tip += "\n" + "\n".join(snap_lines)
                self.setToolTip(tip)
            else:
                self.setToolTip(self._base_tip)
        except Exception:
            pass
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self.setToolTip(self._base_tip)
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:  # type: ignore[override]
        return QSize(self.CARD_W, self.CARD_H)
