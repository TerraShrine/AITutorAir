#!/usr/bin/env python3
"""AITutorAir 五阶段状态机视觉/交互回归：定制 SVG 图标、状态色、耗时、失败、减弱动效。"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv[:1])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_stageflow

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


def _digest(flow) -> str:
    img = flow.grab().toImage().convertToFormat(QImage.Format_RGBA8888)
    return hashlib.sha1(bytes(img.constBits())).hexdigest()


flow = ui_stageflow.StageFlow()
flow.resize(180, 110)

# 1) 五个本地 SVG 资产存在、合法、互不相同
paths = flow.icon_paths()
check(set(paths) == set(flow.ORDER), f"五阶段都有对应 SVG：{sorted(paths)}")
renderers = {}
for k, p in paths.items():
    ok_file = Path(p).is_file() and Path(p).stat().st_size > 120
    r = QSvgRenderer(p)
    renderers[k] = (ok_file, r.isValid())
    check(ok_file and r.isValid(), f"本地 SVG 合法可离线渲染：{k}.svg")
check(len({Path(p).read_bytes() for p in paths.values()}) == 5, "五个 SVG 图标内容互不相同")
check(all("stroke" in Path(p).read_text() for p in paths.values()), "SVG 为矢量描边图形，不是文字/emoji")
for k in flow.ORDER:
    pm = flow.icon_pixmap(k, "#0071e3", 14)
    check(not pm.isNull() and pm.width() > 0, f"SVG 着色渲染为非空 pixmap：{k}")

# 2) 紧凑尺寸约束（不撑大中缝）
check(flow.minimumHeight() <= 90 and flow.sizeHint().height() <= 92,
      f"StageFlow 紧凑高度 min={flow.minimumHeight()} hint={flow.sizeHint().height()}")

# 3) 各状态像素差异 + 状态契约
digests = {}
for st in ["idle", "receive", "convert", "process", "downlink", "execute"]:
    flow.set_stage(st, "测试事件")
    check(flow.current == st, f"set_stage({st}) 当前阶段正确")
    pm = flow.grab()
    check(not pm.isNull() and pm.width() == 180, f"{st} 离屏绘制成功 {pm.width()}x{pm.height()}")
    digests[st] = _digest(flow)
check(len(set(digests.values())) == len(digests), "idle 与五个阶段的画面两两不同")

# 4) 已完成阶段有真实耗时（按事件时间记录）
flow.set_stage("process", "AI 解读")
flow._stage_t = flow._now() - 0.42  # 模拟上一阶段耗时，仅测试计算
flow.set_stage("downlink", "下发")
check("process" in flow.elapsed and abs(flow.elapsed["process"] - 0.42) < 0.15,
      f"阶段耗时按真实事件差值记录：{flow.elapsed}")
dig_ok = _digest(flow)

# 5) 失败红态
flow.set_stage("process", "调用云端 LLM 失败")
flow.mark_failed()
check(flow.failed_stage == "process" and flow.current == "process", "mark_failed 标出失败阶段")
img = flow.grab().toImage()
red = 0
for y in range(0, img.height(), 2):
    for x in range(0, img.width(), 2):
        c = img.pixelColor(x, y)
        if c.red() > 220 and c.green() < 90 and c.blue() < 85:
            red += 1
check(red > 12, f"失败态渲染出红色节点/行（红色像素 {red}）")
check(_digest(flow) != dig_ok, "失败态画面与正常态不同")
flow.set_stage("execute", "执行")
check(flow.failed_stage is None and flow.current == "execute", "下一次真实事件清除失败红态")

# 6) prefers-reduced-motion
flow2 = ui_stageflow.StageFlow()
flow2.resize(180, 110)
flow2.set_reduced_motion(True)
flow2.set_stage("process")
check(flow2.reduced_motion and not flow2._anim.isActive(), "reduced-motion：不启动脉冲动画计时器")
pm_rm = flow2.grab()
check(not pm_rm.isNull(), "reduced-motion 下仍正常渲染静止状态")
flow2.set_reduced_motion(False)
check(flow2._anim.isActive(), "恢复正常动效后重新启用脉冲动画")

# 7) 悬停命中阶段
flow.set_stage("convert")
top, row_h, _ = flow._row_geometry(180, 110)
check(flow.stage_at(top + row_h * 1.5) == "convert", "按 y 坐标命中对应阶段（tooltip）")
check(flow.stage_at(top + row_h * 4.5) == "execute", "末行命中 execute")

# 8) 真实事件来源仍在 board.py（五阶段顺序 + _on_error 失败接线）
board_src = (Path(__file__).resolve().parent / "board.py").read_text()
check('self._stage("receive"' in board_src or '_stage("receive"' in board_src, "board.py 有 receive 真实事件")
check('self.stage_flow.set_stage("execute"' in board_src, "board.py 白板绘制后进入 execute")
check("self.stage_flow.mark_failed(detail=message)" in board_src, "board.py 错误事件进入失败红态")

passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)
