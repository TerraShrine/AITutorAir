#!/usr/bin/env python3
"""AITutorAir 双线状态机视觉/交互回归（r9，替代旧五阶段视觉测试）。

保留旧测试的核心断言意图：
- 图标为本地矢量 SVG，离线可渲染、非空、互不相同；
- 状态由真实事件驱动（set_node / set_stage），不做定时假动画；
- 离屏可渲染；reduced-motion 下静止；旧五阶段 API 兼容映射；
- 静默上行指示保留；board.py 真实事件接线仍在源码中。
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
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
flow.resize(180, ui_stageflow.StageFlow.CARD_H)

# 1) 10 个本地 SVG 资产存在、合法、互不相同、纯矢量
paths = flow.icon_paths()
check(set(paths) == set(ui_stageflow.NODE_IDS), f"十个节点都有对应 SVG：{sorted(paths)}")
for nid, p in paths.items():
    ok_file = Path(p).is_file() and Path(p).stat().st_size > 80
    r = QSvgRenderer(p)
    check(ok_file and r.isValid(), f"本地 SVG 合法可离线渲染：{nid}.svg")
    pm = flow.icon_pixmap(nid, "#0071e3", 14)
    check(not pm.isNull() and pm.width() > 0, f"{nid} 着色渲染为非空 pixmap")
check(len({Path(p).read_bytes() for p in paths.values()}) == 10, "十个 SVG 图标内容互不相同")
check(flow.assert_vector_icons() is True, "SVG 纯矢量校验通过（无 image/base64/位图）")

# 2) 初始待机；真实事件驱动切换节点
check(flow.current == "idle" and flow.node == "standby" and flow.done == set(),
      "初始 standby/idle，不高亮任何节点")
digests = {}
for nid in ["standby", "listening", "recognizing", "solving", "board", "idle_done",
            "bg_watch", "prethink_ready", "paused", "error"]:
    flow.set_node(nid, "测试事件")
    check(flow.node == nid, f"set_node({nid}) 当前节点正确")
    pm = flow.grab()
    check(not pm.isNull() and pm.width() >= 150, f"{nid} 离屏绘制成功 {pm.width()}x{pm.height()}")
    digests[nid] = _digest(flow)
check(len(set(digests.values())) == len(digests), "各节点画面两两不同")

# 3) 旧五阶段 API 兼容映射（board.py 既有接线）
flow.set_stage("receive")
check(flow.node == "listening" and flow.current == "receive", "旧 set_stage(receive) → listening")
flow.set_stage("convert")
check(flow.node == "recognizing" and flow.current == "convert", "旧 set_stage(convert) → recognizing")
flow.set_stage("process")
check(flow.node == "solving" and flow.current == "process", "旧 set_stage(process) → solving")
flow.set_stage("downlink")
check(flow.node == "solving", "旧 set_stage(downlink) → solving（下传子态）")
flow.set_stage("execute")
check(flow.node == "board" and flow.current == "execute", "旧 set_stage(execute) → board")
flow.mark_failed(detail="求解异常")
check(flow.node == "error" and flow.failed_stage == "execute", "mark_failed → error 红态")
flow.set_stage("idle")
check(flow.node == "standby" and flow.done == set() and not flow._anim.isActive(),
      "idle 清空完成态并停止动画")

# 4) 静默上行指示兼容旧接口
check(flow._silent_view()[0] == "关", "静默上行默认显示“关”")
flow.set_silent_upload(True, "idle", 0.0, 60)
check(flow._silent_view()[0] == "60s", f"静默上行开启显示间隔 60s：{flow._silent_view()[0]}")
flow.set_silent_upload(True, "ok", __import__("time").time(), 60)
check(flow._silent_view()[0] == "就绪", "静默上行成功后显示就绪")
flow.set_silent_upload(False, "off", 0.0, 60)
check("真实事件驱动" in flow.toolTip() and "静默" in flow.toolTip(),
      "tooltip 说明双线状态机、真实事件驱动与静默上行")

# 5) reduced-motion：不启动脉冲动画计时器，仍正常渲染静止状态
flow2 = ui_stageflow.StageFlow()
flow2.set_reduced_motion(True)
flow2.set_node("solving")
check(flow2.reduced_motion and not flow2._anim.isActive(), "reduced-motion：不启动脉冲动画计时器")
pm_rm = flow2.grab()
check(not pm_rm.isNull(), "reduced-motion 下仍正常渲染静止状态")
flow2.set_reduced_motion(False)
check(flow2._anim.isActive(), "恢复正常动效后重新启用脉冲动画")

# 6) 悬停命中节点
flow.set_node("recognizing")
geom = flow._node_geom()
cx, cy = geom["recognizing"]
check(flow.node_at(cx, cy) == "recognizing", "按坐标命中对应节点（tooltip）")

# 7) board.py 真实事件源接线仍在源码（未改主控）
board_src = (Path(__file__).resolve().parent / "board.py").read_text(encoding="utf-8")
check('self._stage("receive"' in board_src or '_stage("receive"' in board_src, "board.py 有 receive 真实事件")
check('self._flow_node("board"' in board_src, "board.py 白板绘制后进入 board 节点（真实事件）")
check('self._flow_node("paused"' in board_src, "board.py 暂停走 paused 节点")
check('"study_progress":' in board_src and '"hotkey_state":' in board_src and '"prethink_hit":' in board_src,
      "board.py 桥接 study_progress / hotkey_state / prethink_hit 三类真实事件")
check("self.stage_flow.mark_failed(detail=message)" in board_src, "board.py 错误事件进入失败红态")

passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)
