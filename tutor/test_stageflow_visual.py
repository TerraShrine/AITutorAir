#!/usr/bin/env python3
"""AITutorAir 五阶段状态机视觉/交互回归：定制 SVG 图标、状态色、耗时、失败、减弱动效。"""
from __future__ import annotations

import hashlib
import os
import time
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

# 2) 尺寸约束：够高露出清晰连接线与 24px 行距，但仍适配 196px 中缝
top, row_h, x_node = flow._row_geometry(178, 168)
r_node = flow._node_radius(row_h)
check(flow.height() == 168 and flow.sizeHint().height() == 168,
      f"StageFlow 168px 竖向时间线：h={flow.height()} hint={flow.sizeHint().height()}")
check(row_h >= 24.0 and 8.6 <= r_node <= 9.4,
      f"行高≥24、节点半径≈9：row_h={row_h:.2f} r={r_node:.2f} 图标≈{r_node*1.4:.1f}px")

# 3) 各状态像素差异 + 状态契约
digests = {}
for st in ["idle", "receive", "convert", "process", "downlink", "execute"]:
    flow.set_stage(st, "测试事件")
    check(flow.current == st, f"set_stage({st}) 当前阶段正确")
    pm = flow.grab()
    check(not pm.isNull() and pm.width() >= 150, f"{st} 离屏绘制成功 {pm.width()}x{pm.height()}")
    digests[st] = _digest(flow)
check(len(set(digests.values())) == len(digests), "idle 与五个阶段的画面两两不同")


def _gap_colors(img, i: int) -> list[tuple[int, int, int]]:
    """相邻两行节点之间、节点 x 中心列附近非背景像素（像素级连线证据）。"""
    top, rh, xn = flow._row_geometry(flow.width(), flow.height())
    y1 = top + rh * (i + 0.5)
    y2 = top + rh * (i + 1.5)
    mid = int(round((y1 + y2) / 2.0))
    out: list[tuple[int, int, int]] = []
    for yy in range(mid - 4, mid + 5):
        for xx in range(int(round(xn)) - 3, int(round(xn)) + 4):
            c = img.pixelColor(xx, yy)
            r, g, b = c.red(), c.green(), c.blue()
            if not (r > 232 and g > 236 and b > 242):  # 排除卡片底 #f7f9fc / 行高亮 #eaf3ff
                out.append((r, g, b))
    return out


def _has_gray(cs):
    return any(abs(r - g) < 22 and abs(g - b) < 34 and 130 < r < 232 for r, g, b in cs)


def _has_green(cs):
    return any(g > r + 35 and g > b + 20 for r, g, b in cs)


def _has_blue(cs):
    return any(b > r + 45 and b >= g - 25 and b > 150 for r, g, b in cs)


def _has_red(cs):
    return any(r > 190 and r > g + 45 and r > b + 55 for r, g, b in cs)


# 3b) 连线像素级回归：节点间隙中心列必须出现对应连接色（不是只断言方法存在）
flow.resize(178, 168)
flow.set_stage("idle")
gaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(all(len(cs) > 0 and _has_gray(cs) for cs in gaps), f"idle 四段连线为灰色可见：{[(len(c), _has_gray(c)) for c in gaps]}")

flow.set_stage("receive")
gaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(_has_blue(gaps[0]) and all(_has_gray(gaps[i]) for i in (1, 2, 3)),
      f"receive：当前→下一段蓝线，其余灰线：{[(_has_blue(c), _has_gray(c)) for c in gaps]}")

flow.set_stage("process")
gaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(_has_green(gaps[0]), "process：已完成段（接收→转换）绿色连线像素")
check(_has_blue(gaps[1]) or _has_green(gaps[1]), "process：绿→蓝渐变段（转换→处理）可见非灰连线像素")
check(_has_blue(gaps[2]), "process：当前段（处理→下发）蓝色连线像素")
check(_has_gray(gaps[3]), "process：未开始段（下发→执行）灰色连线像素")

flow.set_stage("downlink")
gaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(_has_green(gaps[0]) and _has_green(gaps[1]), "downlink：前两段已完成绿色连线")
check(_has_blue(gaps[2]) or _has_green(gaps[2]), "downlink：转换→下发渐变连线可见")
check(_has_blue(gaps[3]), "downlink：下发→执行蓝色连线像素")

flow.set_stage("execute")
for s_name, sec in [("receive", 0.4), ("convert", 0.3), ("process", 1.8), ("downlink", 0.2)]:
    flow.elapsed[s_name] = sec
gaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(_has_green(gaps[0]) and _has_green(gaps[1]) and _has_green(gaps[2]), "execute：接收/转换/处理三完成段绿色连线")
check(_has_blue(gaps[3]) or _has_green(gaps[3]), "execute：下发→执行（当前段）蓝绿渐变连线可见")

# 3c) 双上行指示 + 本机/云端/模型/白板 拓扑
check(flow._silent_view()[0] == "关", "静默上行默认显示“关”（卡片内直接可见）")
flow.set_silent_upload(True, "idle", 0.0, 60)
check(flow._silent_view()[0] == "60s", f"静默上行开启显示间隔 60s：{flow._silent_view()[0]}")
flow.set_silent_upload(True, "ok", time.time(), 60)
check(flow._silent_view()[0] == "就绪", "静默上行成功后显示就绪")
flow.set_silent_upload(False, "off", 0.0, 60)
flow.set_stage("process")
marks = flow._topology_marks()
check(marks["本机"] == "done" and marks["云端"] == "on" and marks["模型"] == "on" and marks["白板"] == "off",
      f"拓扑高亮（处理）：{marks}")
flow.set_stage("execute")
marks = flow._topology_marks()
check(marks["本机"] == marks["云端"] == marks["模型"] == "done" and marks["白板"] == "on",
      f"拓扑高亮（执行）：{marks}")
check("↑ 指令式上行" in flow.toolTip() or "两条上行" in flow.toolTip(), "tooltip 说明双上行路径")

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
flow.resize(178, 168)
fgaps = [_gap_colors(flow.grab().toImage(), i) for i in range(4)]
check(_has_green(fgaps[0]), "失败态：失败前的完成段仍为绿色连线")
check(_has_red(fgaps[1]), f"失败态：指向失败阶段的连线为红色像素：{fgaps[1][:4]}")
check(flow._topology_marks().get("云端") == "fail", "失败态：拓扑条云端/模型标红")
flow.set_stage("execute", "执行")
check(flow.failed_stage is None and flow.current == "execute", "下一次真实事件清除失败红态")

# 6) prefers-reduced-motion
flow2 = ui_stageflow.StageFlow()
flow2.resize(178, 168)
flow2.set_reduced_motion(True)
flow2.set_stage("process")
check(flow2.reduced_motion and not flow2._anim.isActive(), "reduced-motion：不启动脉冲动画计时器")
pm_rm = flow2.grab()
check(not pm_rm.isNull(), "reduced-motion 下仍正常渲染静止状态")
flow2.set_reduced_motion(False)
check(flow2._anim.isActive(), "恢复正常动效后重新启用脉冲动画")

# 7) 悬停命中阶段
flow.set_stage("convert")
top, row_h, _ = flow._row_geometry(flow.width(), flow.height())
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
