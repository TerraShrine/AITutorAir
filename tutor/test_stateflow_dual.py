#!/usr/bin/env python3
"""AITutorAir 双线状态机组件离线自检（r9）。

覆盖验收清单：
1) 节点总数 = 10 ≤ 10（代码常量 + 测试双重断言），id 唯一；
2) 每个节点一个纯矢量 SVG（path/circle/rect/line/…），无 image/位图/base64/data:image；
3) 边耗时来自注入时间戳的真实差值；高亮 1.5s 后余辉保留“上次 xx ms”；均值口径
   （近 5 分钟窗口 ≥3 样本；不足退化最近 5 次），tooltip 含窗口与样本数；
4) 持久化 reload 样本仍在；export_state 字段齐全、类型正确；
5) 旧 API（set_stage / mark_failed / set_silent_upload）兼容不报错；
6) offscreen 渲染 PNG 截图（合成时间戳，不含学生信息）。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv[:1])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_stageflow as u

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


HERE = Path(__file__).resolve().parent
SHOT = HERE / "screenshots" / "stateflow_dual_demo.png"

# ---------------------------------------------------------------------------
# 1) 节点常量：10 个、唯一、不超上限
# ---------------------------------------------------------------------------
check(len(u.NODES) == 10, f"节点总数 == 10（实际 {len(u.NODES)}）")
check(len(u.NODES) <= u.MAX_NODES, f"节点数 ≤ MAX_NODES={u.MAX_NODES}")
ids = [n["id"] for n in u.NODES]
check(len(set(ids)) == 10, f"节点 id 唯一：{ids}")
flow = u.StageFlow()
check(len(flow.icon_paths()) == 10, "icon_paths() 返回 10 个节点图标")

# ---------------------------------------------------------------------------
# 2) 矢量图标：存在、可渲染、纯矢量、无位图/base64
# ---------------------------------------------------------------------------
VECTOR_TAGS = ("<path", "<circle", "<ellipse", "<rect", "<line", "<polyline", "<polygon")
for nid, p in flow.icon_paths().items():
    pp = Path(p)
    check(pp.is_file() and pp.stat().st_size > 80, f"图标文件存在且非空：{nid}.svg")
    txt = pp.read_text(encoding="utf-8").lower()
    check("<image" not in txt, f"{nid}.svg 不含 <image>")
    check("base64" not in txt, f"{nid}.svg 不含 base64")
    check("data:image" not in txt, f"{nid}.svg 不含 data:image")
    check(any(t in txt for t in VECTOR_TAGS), f"{nid}.svg 含矢量元素")
    r = QSvgRenderer(p)
    check(r.isValid(), f"{nid}.svg 可被 QSvgRenderer 离线渲染")
    pm = flow.icon_pixmap(nid, "#0071e3", 14)
    check(not pm.isNull() and pm.width() > 0, f"{nid} 着色渲染为非空 pixmap")
check(flow.assert_vector_icons() is True, "assert_vector_icons() 校验通过")

# ---------------------------------------------------------------------------
# 3) 边耗时：注入假时间戳，断言 last_ms = (后戳 − 前戳) × 1000（容差 0.5ms）
# ---------------------------------------------------------------------------
f = u.StageFlow()
seq = [("standby", 0.0), ("listening", 0.32), ("recognizing", 0.61),
       ("solving", 1.24), ("board", 2.10), ("idle_done", 2.40)]
for nid, t in seq:
    f.set_node(nid, at=t)

expect = {
    "e1_standby_listening": 320.0,
    "e2_listening_recognizing": 290.0,
    "e3_recognizing_solving": 630.0,
    "e4_solving_board": 860.0,
    "e5_board_idle_done": 300.0,
}
for eid, ms in expect.items():
    s = f.edge_stats(eid)
    check(s["last_ms"] is not None and abs(s["last_ms"] - ms) <= 0.5,
          f"{eid} last_ms={s['last_ms']}（期望 {ms}）")

# 高亮窗口：新到达边的 _flash_until 在 1.5s 内（注入时间验证）
check(0.32 <= f._flash_until["e1_standby_listening"] <= 0.32 + u.FLASH_S + 1e-6,
      f"e1 高亮截止在 1.5s 内：{f._flash_until['e1_standby_listening']}")
check(1.24 <= f._flash_until["e3_recognizing_solving"] <= 1.24 + u.FLASH_S + 1e-6,
      "e3 高亮截止在 1.5s 内")

# 余辉态：高亮结束后 last_ms 仍保留
check(f.edge_stats("e1_standby_listening")["last_ms"] == 320.0, "余辉保留上次耗时 320 ms")

# 无样本的边数值为 None，界面不造假
s_none = f.edge_stats("e9_prethink_solving")
check(s_none["last_ms"] is None and s_none["avg_ms"] is None and s_none["n_samples"] == 0,
      "无样本边 last_ms/avg_ms 为 None")

# ---------------------------------------------------------------------------
# 4) 均值口径：5 分钟窗口 ≥3 样本 → 窗口均值；样本不足 → 最近 5 次
# ---------------------------------------------------------------------------
# 4a) 6 个样本都在 5 分钟内 → 近 5 分钟
f2 = u.StageFlow()
for i in range(6):
    f2._record_edge("e1_standby_listening", 1000.0 + i * 10, 100.0 + i)
s2 = f2.edge_stats("e1_standby_listening", now=1000.0 + 50)
check(s2["n_window"] == 6 and "5分钟" in s2["avg_basis"],
      f"窗口内 6 样本 → 近5分钟均值：{s2['avg_basis']} n={s2['n_window']}")
check(abs(s2["avg_ms"] - (100.0 + 2.5)) <= 0.1, f"窗口均值正确：{s2['avg_ms']}")

# 4b) 样本全在 30 分钟前 → 退化最近 5 次
f3 = u.StageFlow()
for i in range(6):
    f3._record_edge("e1_standby_listening", 1000.0 - 1800.0 + i * 10, 100.0 + i)
s3 = f3.edge_stats("e1_standby_listening", now=1000.0)
check(s3["n_window"] == 0 and "近5次" in s3["avg_basis"],
      f"窗口为空 → 退化最近5次：{s3['avg_basis']} 总 n={s3['n_samples']}")
check(abs(s3["avg_recent"] - s3["avg_ms"]) <= 0.1, "退化口径均值 = 最近 5 次均值")

# 4c) 窗口内只有 2 个样本（其余很旧）→ 退化最近 5 次
f4 = u.StageFlow()
for i in range(5):
    f4._record_edge("e1_standby_listening", 1000.0 - 1800.0 + i * 10, 200.0 + i)
f4._record_edge("e1_standby_listening", 999.0, 300.0)
f4._record_edge("e1_standby_listening", 1000.0, 310.0)
s4 = f4.edge_stats("e1_standby_listening", now=1000.0)
check(s4["n_window"] == 2 and "近5次" in s4["avg_basis"],
      f"窗口 n=2 不足 3 → 最近5次：{s4['avg_basis']}")

# 4d) tooltip 行含窗口口径与样本数
tip_line = f._edge_tooltip_line("e1_standby_listening")
check("n=" in tip_line and "近5分钟" in tip_line or "近5次" in tip_line,
      f"tooltip 含口径与样本数：{tip_line}")

# ---------------------------------------------------------------------------
# 5) 持久化：写临时 stats_path → 新实例 reload，样本仍在
# ---------------------------------------------------------------------------
tmp = Path(tempfile.mkdtemp(prefix="stageflow_stats_"))
sp = tmp / "stats.json"
f5 = u.StageFlow(stats_path=str(sp))
f5.set_node("standby", at=0.0)
f5.set_node("listening", at=0.5)
check(sp.is_file(), "stats_path 已落盘 JSON")
f6 = u.StageFlow(stats_path=str(sp))
s6 = f6.edge_stats("e1_standby_listening", now=10.0)
check(s6["n_samples"] == 1 and abs(s6["last_ms"] - 500.0) <= 0.5,
      f"reload 后样本仍在：n={s6['n_samples']} last={s6['last_ms']}")
# 损坏文件容错
sp.write_text("{not json", encoding="utf-8")
f7 = u.StageFlow(stats_path=str(sp))
check(f7.edge_stats("e1_standby_listening")["n_samples"] == 0, "损坏 stats JSON 容错为空")

# ---------------------------------------------------------------------------
# 6) export_state 字段齐全、类型正确
# ---------------------------------------------------------------------------
es = f.export_state()
check(es["nodes_count"] == 10 and es["max_nodes"] == 10, "export_state 节点数/上限")
check(es["current"] == "idle_done", f"导出当前节点：{es['current']}")
check(es["vector_only"] is True, "导出 vector_only=True")
check(set(es["icons"]) == set(ids), "导出图标路径覆盖全部节点")
edge_keys = {"edge_id", "fr", "to", "last_ms", "avg_ms", "avg_basis", "n_window", "n_samples"}
for e in es["edges"]:
    check(edge_keys <= set(e.keys()), f"边字段齐全：{e['edge_id']}")
    check(e["last_ms"] is None or isinstance(e["last_ms"], (int, float)), "last_ms 类型正确")
    check(e["avg_ms"] is None or isinstance(e["avg_ms"], (int, float)), "avg_ms 类型正确")
check(len(es["edges"]) == len(u.EDGES), f"导出边数 == EDGES（{len(es['edges'])}）")

# ---------------------------------------------------------------------------
# 7) 旧 API 兼容：set_stage 映射 / mark_failed → error / set_silent_upload
# ---------------------------------------------------------------------------
f8 = u.StageFlow()
for st in ["receive", "convert", "process", "downlink", "execute"]:
    f8.set_stage(st, "旧接线事件")
check(f8.node == "board", f"旧 set_stage(execute) → board 节点：{f8.node}")
check(f8.current == "execute" and f8.done == set(u.StageFlow.ORDER[:4]), "旧影子 current/done 语义保留")
f8.mark_failed(detail="求解异常")
check(f8.node == "error" and f8.failed_stage == "execute", "mark_failed → error 红态节点")
f9 = u.StageFlow()
f9.set_stage("idle")
check(f9.node == "standby" and f9.done == set(), "旧 set_stage(idle) → standby 清空完成态")
f9.set_silent_upload(True, "ok", 0.0, 60)
check(f9.silent_enabled and f9.silent_interval_s == 60 and f9.sub.get("silent_status") == "ok",
      "set_silent_upload 字段并入后台线子态")

# ---------------------------------------------------------------------------
# 8) reduced-motion：不启动动画计时器，仍可离线渲染
# ---------------------------------------------------------------------------
f10 = u.StageFlow()
f10.set_reduced_motion(True)
f10.set_node("solving", at=1.0)
check(f10.reduced_motion and not f10._anim.isActive(), "reduced-motion 下不启动脉冲动画")
pm_rm = f10.grab()
check(not pm_rm.isNull() and pm_rm.width() >= 150, "reduced-motion 下静止状态正常渲染")
f10.set_reduced_motion(False)
check(f10._anim.isActive(), "恢复动效后动画计时器重新启用")

# ---------------------------------------------------------------------------
# 9) 截图：模拟一段真实事件序列（合成时间戳，无学生信息）
# ---------------------------------------------------------------------------
demo = u.StageFlow()
demo.set_node("standby", at=0.0, session_active=True)
demo.set_node("listening", at=0.4, session_active=True)
demo.set_node("recognizing", at=0.7, partial=False)
demo.set_node("solving", at=1.5, prethink_hit=True, prethink_id="21", prethink_angles=3)
demo.set_node("board", at=2.6, rendered=True)
demo.set_node("idle_done", at=3.0)
demo.set_node("bg_watch", at=3.2, scan_reason="motion")
demo.set_node("prethink_ready", at=3.6, prethink_count=3)
demo.resize(180, u.StageFlow.CARD_H)
shot = demo.grab()
check(not shot.isNull() and shot.width() >= 150, f"demo 离屏绘制成功 {shot.width()}x{shot.height()}")
SHOT.parent.mkdir(parents=True, exist_ok=True)
shot.save(str(SHOT))
check(SHOT.is_file() and SHOT.stat().st_size > 1000, f"截图已保存：{SHOT}")

passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)
