#!/usr/bin/env python3
"""静默上行（上下文预读）调度器 —— 纯逻辑，不依赖 Qt / 摄像头。

背景：除“指令式”上行（指令 + 最新题目内容一起发）外，另一条线是“静默式”：
按固定间隔把当前卷面截图（或其缩略文字摘要）预上行给模型，让模型提前持有上下文，
再观察之后学生提问时的响应速度与质量。本模块只负责“该不该现在发 / 记下已发时间”，
真正的上传动作由 board.py 注入一个可调用对象。

给 UI / board.py 的接口：
    from context_keeper import ContextKeeper, DEFAULT_INTERVAL_S, SUGGESTED_INTERVALS_S

    keeper = ContextKeeper(interval_seconds=60)
    keeper.bind_upload(lambda payload: client.chat(preview_messages(payload)))
    if keeper.tick():  # 到点才上传，返回是否本轮触发了上传
        ...

    # 也可手动：
    if keeper.should_upload(now):
        keeper.mark_uploaded(now)
"""
from __future__ import annotations

import time
from typing import Any, Callable, Optional

DEFAULT_INTERVAL_S: float = 60.0
SUGGESTED_INTERVALS_S: list[float] = [30.0, 60.0, 120.0]


class ContextKeeper:
    """按固定间隔判定是否静默上行；时间源可注入（便于测试）。"""

    def __init__(
        self,
        interval_seconds: float = DEFAULT_INTERVAL_S,
        now_func: Optional[Callable[[], float]] = None,
        last_uploaded_at: Optional[float] = None,
    ):
        self._now_func = now_func or time.time
        self.interval_seconds = max(1.0, float(interval_seconds))
        self._last_uploaded: Optional[float] = last_uploaded_at
        self._upload_fn: Optional[Callable[[Any], Any]] = None

    # ---- 配置 -------------------------------------------------------------
    def recommended_interval_seconds(self) -> float:
        """当前建议 / 生效的静默上行间隔（秒）。"""
        return self.interval_seconds

    def set_interval(self, interval_seconds: float) -> None:
        self.interval_seconds = max(1.0, float(interval_seconds))

    def bind_upload(self, fn: Optional[Callable[[Any], Any]]) -> None:
        """注入真正的上传函数（board.py 接线）；入参为可选 payload，返回值忽略。"""
        self._upload_fn = fn

    # ---- 判定 -------------------------------------------------------------
    def should_upload(self, now: Optional[float] = None) -> bool:
        """到点是否应静默上行；首次（从未上传）返回 True。"""
        t = self._now_func() if now is None else now
        if self._last_uploaded is None:
            return True
        return t - self._last_uploaded >= self.interval_seconds

    def mark_uploaded(self, now: Optional[float] = None) -> None:
        """记录一次静默上行完成时间。"""
        self._last_uploaded = self._now_func() if now is None else now

    # ---- 调度 -------------------------------------------------------------
    def tick(self, now: Optional[float] = None, payload: Any = None) -> bool:
        """到点则调用注入的上传函数并记录时间；返回本轮是否触发了上传。

        上传函数抛异常被吞掉（不影响主流程），但仍记录时间，避免卡死重试。
        """
        t = self._now_func() if now is None else now
        if not self.should_upload(t):
            return False
        if self._upload_fn is not None:
            try:
                self._upload_fn(payload)
            except Exception:
                pass
        self.mark_uploaded(t)
        return True
