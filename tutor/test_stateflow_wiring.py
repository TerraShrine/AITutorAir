#!/usr/bin/env python3
"""G4/G5 双线状态机接线自检（r9）：真实 GUI 进程内按真实事件处理函数回放，导出状态机快照校验。

做法：以 AI_FUZHU_GUI_DEMO_JSON={"mode":"flow"} 启动 board.py（AI_FUZHU_NO_ENGINE=1，离线无摄像头/麦克风），
run_gui 会按真实引擎事件顺序延时调用 _on_stage(receive/convert/process/downlink)/_on_prethink/_on_done，
到点 AI_FUZHU_GUI_DUMP 导出界面 JSON（含 stageflow_node 与 export_state()）。

断言：
- 事件链结束后节点 = board（白板），子态 prethink_hit=True / prethink_id=21 / prethink_angles=3；
- 边耗时样本来自真实时间戳差值：e2(listening→recognizing) e3(recognizing→solving)
  e4(solving→board) 均有 last_ms，且与回放延时同量级（e2≈90、e3≈90、e4≈120ms）；首次迁移 e1 无上一次时间戳不记样本；
- export_state 字段齐全：nodes_count=10、max_nodes=10、vector_only=True、icons 10 个、edges 15 条。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY = str(ROOT / ".venv" / "bin" / "python")
if not Path(PY).exists():
    PY = sys.executable

results: list[tuple[bool, str]] = []


def check(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg, flush=True)


with tempfile.TemporaryDirectory() as td:
    demo = Path(td) / "demo.json"
    dump = Path(td) / "ui.json"
    demo.write_text(json.dumps({"mode": "flow"}, ensure_ascii=False), encoding="utf-8")
    env = dict(os.environ)
    env.update({
        "QT_QPA_PLATFORM": "offscreen",
        "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu",
        "AI_FUZHU_NO_ENGINE": "1",
        "AI_FUZHU_GUI_DEMO_JSON": str(demo),
        "AI_FUZHU_SMOKE_MS": "2600",
        "AI_FUZHU_GUI_DUMP": str(dump),
    })
    proc = subprocess.Popen([PY, str(HERE / "board.py")], env=env, cwd=str(ROOT),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    t0 = time.time()
    while time.time() - t0 < 180 and not dump.is_file():
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    check(dump.is_file(), f"GUI 自检进程产出 dump（{time.time() - t0:.1f}s）")
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    if not dump.is_file():
        sys.exit(1)
    info = json.loads(dump.read_text(encoding="utf-8"))

check(info.get("stageflow_node") == "board", f"事件链结束节点 = board（实际 {info.get('stageflow_node')}）")
fs = info.get("stageflow_state") or {}
sub = fs.get("sub") or {}
check(bool(sub.get("prethink_hit")) is True, f"子态 prethink_hit=True（{sub.get('prethink_hit')}）")
check(str(sub.get("prethink_id")) == "21", f"子态 prethink_id=21（{sub.get('prethink_id')}）")
check(int(sub.get("prethink_angles") or 0) == 3, f"子态 prethink_angles=3（{sub.get('prethink_angles')}）")
check(int(fs.get("nodes_count") or 0) == 10 and int(fs.get("max_nodes") or 0) == 10,
      f"节点数 10 / 上限 10（{fs.get('nodes_count')}/{fs.get('max_nodes')}）")
check(bool(fs.get("vector_only")) is True, "vector_only=True（全部矢量 SVG 图标）")
check(len(fs.get("icons") or {}) == 10, f"icons 10 个（{len(fs.get('icons') or {})}）")
edges = {e["edge_id"]: e for e in (fs.get("edges") or [])}
check(len(edges) >= 15, f"edges ≥15 条（{len(edges)}）")


def _last(eid: str):
    e = edges.get(eid) or {}
    return e.get("last_ms")


# 启动后首次事件没有“上一次事件时间戳”，e1 不记样本（不造假：宁可空也不填 0）
check(_last("e1_standby_listening") is None, "首次迁移 e1 无上一次时间戳 → 不记样本（不造假）")
for eid, lo, hi, label in (
    ("e2_listening_recognizing", 40.0, 260.0, "收音→转写（回放延时 90ms）"),
    ("e3_recognizing_solving", 40.0, 260.0, "转写→解答（回放延时 90ms）"),
    ("e4_solving_board", 60.0, 320.0, "解答→白板（最后一次真实事件 downlink→board 延时 120ms）"),
):
    ms = _last(eid)
    ok = ms is not None and lo <= float(ms) <= hi
    check(ok, f"{eid} 真实 ms 在 [{lo:.0f},{hi:.0f}]：{ms}（{label}）")

check(not (edges.get("e5_board_idle_done") or {}).get("last_ms"), "未发生的边 e5 无样本（不造假数据）")

passed = sum(1 for ok, _ in results if ok)
print(f"\nRESULT: {'PASS' if passed == len(results) else 'FAIL'} {passed}/{len(results)}")
sys.exit(0 if passed == len(results) else 1)