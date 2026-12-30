#!/usr/bin/env python3
"""离线自检：新互动组件（geometry3d / circuit / chemistry_lab / periodic_table）的后端接线。

覆盖：
1. WIDGET_TYPES 白名单与 clean_answer 保留/规范 9 种 widget；
2. 题型库匹配（3D 立体几何 / 电路电表 / 化学实验 / 元素周期表 / 平面几何辅助线）+ widget_guide；
3. Socratic 输出契约允许“题目相关互动图”（三行提示之后最多 1 个 widget，不得泄漏结论）；
4. 引擎 _build_messages：Socratic 模式的 system/user 文案放行互动图；非 Socratic 模式命中 visual=circuit 等；
5. _solve_fast 真正发出去的 tail：Socratic 模式不再误带“默认启发模式”，且提示可选互动图；
   明确要求画图时仍强制 function_graph。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import board
import qtypes
import socratic
from session_store import SessionStore

FAILED: list[str] = []


def check(cond: bool, msg: str) -> None:
    if cond:
        print("PASS " + msg)
    else:
        print("FAIL " + msg)
        FAILED.append(msg)


# ---------- 1. 白名单与 clean_answer ----------
_OLD9 = {
    "geometry", "function_slider", "function_graph", "number_line", "flowchart",
    "geometry3d", "circuit", "chemistry_lab", "periodic_table",
}
check(_OLD9.issubset(set(board.WIDGET_TYPES)) and len(board.WIDGET_TYPES) == 34 and "quiz_card" in board.WIDGET_TYPES and "livebook" in board.WIDGET_TYPES,
      f"WIDGET_TYPES 含原 9 种 + r9 新增 23 种 + r10 quiz_card + r13 livebook = 34（实际 {len(board.WIDGET_TYPES)}）")

samples = {
    "geometry3d": {"type": "geometry3d", "preset": "cube", "title": "正方体"},
    "circuit": {"type": "circuit", "preset": "measure_R", "emf": 3.0},
    "chemistry_lab": {"type": "chemistry_lab", "preset": "neutralization"},
    "periodic_table": {"type": "periodic_table", "highlight": ["Na", "Cl"]},
}
for wtype, spec in samples.items():
    raw = "### 思路\n先看条件。\n```json\n" + json.dumps(spec, ensure_ascii=False) + "\n```\n"
    out = board.clean_answer(raw)
    check(("```widget\n" in out and wtype in out and "@@SKYDIVE_WIDGET" not in out),
          f"clean_answer 保留 {wtype} 并规范成 ```widget")
    check('"type"' in out and "```json" not in out, f"{wtype}: json 围栏被改成 widget 围栏、未丢弃")

raw_junk = "正文\n```python\nprint(1)\n```\n后文"
check("print(1)" not in board.clean_answer(raw_junk), "无关代码块仍会被清理")

# ---------- 2. 题型库匹配 ----------
cases = [
    ("正方体 ABCD-A1B1C1D1 中求二面角 A-BD-C 的大小", "math_solid", "geometry3d"),
    ("伏安法测电阻实验，滑动变阻器怎么接，电流表电压表读数", "phys_circuit", "circuit"),
    ("浓硫酸稀释实验为什么放热，胶头滴管怎么加", "chem_experiment", "chemistry_lab"),
    ("元素周期表中同周期元素原子半径变化规律", "chem_periodic", "periodic_table"),
    ("平面几何证明题，怎么作辅助线构造全等三角形", "math_plane_geometry", "geometry"),
]
for q, want_id, want_visual in cases:
    hits = qtypes.match(q, limit=1)
    got_id = hits[0]["id"] if hits else ""
    got_visual = hits[0].get("visual") if hits else None
    check(got_id == want_id and got_visual == want_visual,
          f"题型匹配「{q[:14]}…」→ {want_id}/{want_visual}（实际 {got_id}/{got_visual}）")
    block, _ = qtypes.prompt_block(q, include_widget=True)
    check(f'type="{want_visual}"' not in block and want_visual in block and "```widget" in block,
          f"{want_id} 的题型提示里带 {want_visual} 的 widget 说明")

data = json.loads((ROOT / "skills" / "question_types.json").read_text(encoding="utf-8"))
guide = data.get("widget_guide", "")
for wtype in ("function_graph", "geometry", "geometry3d", "function_slider",
              "number_line", "circuit", "chemistry_lab", "periodic_table", "flowchart"):
    check(wtype in guide, f"widget_guide 含 {wtype}")
check(len(data.get("types", [])) >= 25, f"题型库 ≥25 类（实际 {len(data.get('types', []))}）")

# ---------- 3. Socratic 契约允许题目相关互动图 ----------
contract = socratic.OUTPUT_CONTRACT
for kw in ("geometry3d", "circuit", "chemistry_lab", "periodic_table", "aux", "最多 1 个", "绝不标出最终答案"):
    check(kw in contract, f"Socratic 输出契约含「{kw}」")
check("只有在学生明确说" not in contract, "不再限制“只有明确要求画图才可附 widget”")

blk_3d, meta_3d = socratic.prompt_block("立体几何 正方体 求二面角", board.DEFAULT_CONFIG)
check(meta_3d.get("socratic") == "math" and "geometry3d" in blk_3d, "立体几何题 Socratic 提示里有 geometry3d 选项")
blk_c, meta_c = socratic.prompt_block("化学实验 中和滴定 酚酞变色", board.DEFAULT_CONFIG)
check(meta_c.get("socratic") == "chemistry" and "chemistry_lab" in blk_c, "化学实验题 Socratic 提示里有 chemistry_lab 选项")
blk_p, meta_p = socratic.prompt_block("物理 电路 伏安法测电阻 电流表", board.DEFAULT_CONFIG)
check(meta_p.get("socratic") == "physics" and "circuit" in blk_p, "电路题 Socratic 提示里有 circuit 选项")

# clean_for_board 不删 widget；仍会删除偷跑的 ### 答案段
soc_with_widget = (
    "【诊断】K2 方法不会 · L1b\n【提示 L1b】「先看题目里的底面是什么形状」\n【停顿】先想一分钟。\n\n"
    "```widget\n" + json.dumps(samples["geometry3d"], ensure_ascii=False) + "\n```"
)
cleaned = socratic.clean_for_board(soc_with_widget)
check("```widget" in cleaned and "geometry3d" in cleaned and "先看题目里的底面" in cleaned
      and "【提示】" not in cleaned and "K2" not in cleaned and "L1b" not in cleaned,
      "clean_for_board 保留自然正文 + widget，剥掉提示标签并去掉 K/L 编号")
soc_leak = "【诊断】K1 · L0\n【提示 L0】「想想看」\n【停顿】\n### 答案\n最终答案 42"
cleaned_leak = socratic.clean_for_board(soc_leak)
check("最终答案 42" not in cleaned_leak, "clean_for_board 仍兜底删掉偷跑的 ### 答案 段")
spoken = socratic.to_spoken(soc_with_widget)
check("widget" not in spoken and "geometry3d" not in spoken and "先看题目里的底面" in spoken,
      "语音口播会去掉 widget 块，只念提示")

# ---------- 4. 引擎 _build_messages ----------
with tempfile.TemporaryDirectory(prefix="skydive_wroute_") as td:
    base = Path(td)
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({"voice_reply": False, "kb_enabled": False, "qtypes_enabled": True, "socratic_enabled": True})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""
    eng._write_request_log = lambda rec: None  # type: ignore
    eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)

    q = "正方体 ABCD-A1B1C1D1 中，求直线 A1B 与平面 ABCD 所成角"
    sid = eng.store.start_session()["id"]
    eng.store.record_user(sid, "question", q)
    meta = {}
    msgs = eng._build_messages(q, "FULLB64", None, meta_out=meta, session_id=sid)
    syso = msgs[0]["content"]
    usero = "\n".join(x.get("text", "") for x in msgs[1]["content"] if x.get("type") == "text")
    check(meta.get("socratic") == "math" and "geometry3d" in syso, "Socratic system 含 geometry3d 说明")
    check("代码块只允许" in usero and "widget 互动图" in usero and "其余代码块不要输出" in usero,
          "Socratic user 文案从“不要输出任何代码块”改为只允许 1 个相关 widget")
    check("不要写 K1~K6" in syso and "最多 1 个" in syso and "不要写【提示】【停顿】【口播】【诊断】" in syso,
          "最终提醒允许正文后附最多 1 个 widget，禁止旧标签与 K/L 编号")

    # 非 Socratic（关掉 socratic）走旧题型库：电路题 visual=circuit 注入
    cfg2 = dict(cfg); cfg2["socratic_enabled"] = False
    eng2 = board.BoardEngine(cfg2, callbacks=None, enable_idle=False)
    eng2.api_key = ""; eng2._write_request_log = lambda rec: None; eng2.store = None  # type: ignore
    meta2 = {}
    msgs2 = eng2._build_messages("电路实验 伏安法测电阻 滑动变阻器 怎么连", "F", None, meta_out=meta2)
    sys2 = msgs2[0]["content"]
    check(meta2.get("visual") == "circuit" and "circuit" in sys2 and "题型：电路与电表实验" in sys2,
          "非 Socratic 模式电路题命中 phys_circuit → visual=circuit")

    # ---------- 5. _solve_fast 实际发出去的 tail ----------
    captured: dict = {}

    class _FakeResp:
        status_code = 200
        text = ""

        def json(self):
            return {
                "choices": [{
                    "message": {"content": "【诊断】K2 方法不会 · L1b\n【提示 L1b】「先找底面在哪」\n【停顿】先想 30 秒。"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20},
            }

    class _FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, headers=None, json=None, timeout=None, **kw):
            captured["payload"] = json
            return _FakeResp()

    real_client = board.httpx.Client
    board.httpx.Client = _FakeClient  # type: ignore
    try:
        meta3 = {"socratic": "math", "socratic_card": "math-solid-geometry.md"}
        out3, _, err3 = eng._solve_fast(msgs, q, meta3)
        tail3 = captured["payload"]["messages"][1]["content"][-1]["text"]
        check(out3 and not err3 and "先找底面在哪" in out3, "_solve_fast（Socratic）正常返回三行提示")
        check("严格按系统里的「循循善诱」Socratic 输出契约" in tail3 and "默认启发模式" not in tail3,
              "Socratic 的 tail 不再误带“三段启发模式”，改为强调 Socratic 三行契约")
        check("geometry3d" in tail3 and "circuit" in tail3 and "chemistry_lab" in tail3 and "periodic_table" in tail3,
              "Socratic 的 tail 列出可选互动图（geometry3d/circuit/chemistry_lab/periodic_table）")

        captured.clear()
        q_draw = "帮我把 f(x)=2^x 的图像画出来"
        sid2 = eng.store.start_session()["id"]
        eng.store.record_user(sid2, "question", q_draw)
        msgs_d = eng._build_messages(q_draw, "F", None, meta_out={}, session_id=sid2)
        out_d, _, _ = eng._solve_fast(msgs_d, q_draw, {"socratic": "math"})
        tail_d = captured["payload"]["messages"][1]["content"][-1]["text"]
        check('type="function_graph"' in tail_d and "学生明确要求画图" in tail_d,
              "Socratic 模式下学生明确要求画图：tail 仍强制 function_graph")
    finally:
        board.httpx.Client = real_client  # type: ignore

print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})"))
if FAILED:
    for f in FAILED:
        print("  - " + f)
    raise SystemExit(1)