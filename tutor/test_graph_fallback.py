#!/usr/bin/env python3
"""离线自检：画图意图识别、函数式提取、模型漏画/说无法画时的本地兜底补画。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import board
board.log = lambda *a, **k: None

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


def widgets(ans: str) -> list[dict]:
    out = []
    for m in re.finditer(r"```widget[ \t]*\n([\s\S]*?)```", ans):
        try:
            out.append(json.loads(m.group(1).strip()))
        except Exception:
            pass
    return out


for q in ["我要你画一个长呃函数图给我看", "把 y=1+2^{x-1} 的函数图画出来", "画出这个函数的图像",
          "函数图像长什么样", "你帮我画一下 f(x)=x^2 的图像", "画图", "作图", "给我画个函数草图"]:
    check(board.is_graph_request(q), f"识别为画图请求：{q}")
for q in ["这道题怎么做", "给我讲讲思路", "看看第3题", "这个函数的图像是什么", "帮我讲讲这个函数"]:
    check(not board.is_graph_request(q), f"不误判为画图请求：{q}")

expr_cases = [
    ("第11题 已知 $f(x)=1+2^{x-1}$，...", ["1+2^(x-1)"]),
    ("函数 $y=\\frac{1}{x}+2$ 的图像", ["((1)/(x))+2"]),
    ("y = x^2 - 2x - 3 开口向上", ["x^2-2x-3"]),
    ("y=2^{x+1}", ["2^(x+1)"]),
    ("y=1+2^(x-1) is increasing", []),
]
for text, want in expr_cases:
    got = board.extract_function_exprs(text)
    check(got == want, f"提取函数式：{text[:26]} -> {got}")

# 1) 模型说无法画图且没给 widget（复现 21:30 的真实失败）
ans1 = """### 题目
第11题：已知 $f(x)=1+2^{x-1}$，画它的图像。

### 思路
这是指数型曲线，过点 $(1,2)$，渐近线为 $y=1$。

### 启发
你可以自己画图感受变化。

（关于画图：我无法直接生成图片，但你可以按上面描述在草稿纸上画出这条曲线，标出 $(1,2)$ 和渐近线 $y=1$。）"""
out1 = board.ensure_graph_visual(ans1, "我要你画一个函数图给我看，画 f(x)=1+2^{x-1} 的图像")
w1 = widgets(out1)
check(len(w1) == 1 and w1[0]["type"] == "function_graph", "模型拒画时本地补出 1 个 function_graph")
check(w1 and w1[0]["functions"][0]["expr"] == "1+2^(x-1)", "补画的表达式正确")
check("我无法" not in out1 and "草稿纸" not in out1, "清除了“无法画图/草稿纸自己画”的矛盾话术")
check(w1 and any(abs(float(p.get("y", 0)) - 2.0) < 1e-6 and abs(float(p.get("x", -1)) - 1.0) < 1e-6 for p in w1[0].get("points", [])),
      "自动标出曲线上的关键点 (1,2)")
check(w1 and any(abs(float(l.get("y", -9)) - 1.0) < 1e-6 for l in w1[0].get("lines", [])), "自动画出渐近线 y=1")
check("### 题目" in out1 and "### 启发" in out1, "正文三段完整保留")

# 2) 模型已正确输出 function_graph → 原样保留，不重复补
good = {"type": "function_graph", "title": "指数曲线", "functions": [{"expr": "1+2^(x-1)", "label": "y=1+2^(x-1)"}], "points": [{"x": 1, "y": 2}]}
ans2 = "### 题目\n已知 f(x)=1+2^{x-1}\n### 思路\n指数曲线\n### 启发\n拖动橙点看变化\n\n```widget\n" + json.dumps(good, ensure_ascii=False) + "\n```"
out2 = board.ensure_graph_visual(ans2, "画出这个函数的图像")
w2 = widgets(out2)
check(len(w2) == 1 and w2[0].get("title") == "指数曲线", "模型已画图时不重复补画")

# 3) 模型只给了 flowchart + 拒画话术 → 保留 flowchart 并追加 function_graph（最多 2 个）
flow = {"type": "flowchart", "title": "思路", "steps": [{"title": "看条件"}, {"title": "画图"}]}
ans3 = "### 题目\n$f(x)=x^2-2x-3$\n### 思路\n开口向上\n我无法直接生成图片。\n\n```widget\n" + json.dumps(flow, ensure_ascii=False) + "\n```"
out3 = board.ensure_graph_visual(ans3, "把这个函数的图像画出来")
w3 = widgets(out3)
check(len(w3) == 2 and w3[0]["type"] == "flowchart" and w3[1]["type"] == "function_graph", "非曲线互动图保留且追加函数图（共 2 个）")
check(w3 and w3[-1]["functions"][0]["expr"] == "x^2-2x-3", "从纯文本表达式补画成功")
check("我无法" not in out3, "追加图后清除了拒画话术")

# 4) 函数式只在提问里出现
ans4 = "### 题目\n求这个函数的图像\n### 思路\n过原点\n### 启发\n画出来看"
out4 = board.ensure_graph_visual(ans4, "把 y=2^x 画出来")
w4 = widgets(out4)
check(len(w4) == 1 and w4[0]["functions"][0]["expr"] == "2^x", "函数式只在提问中也能补画")

# 5) 非画图请求完全不动
ans5 = "### 题目\n第3题\n### 思路\n配方"
check(board.ensure_graph_visual(ans5, "第3题怎么做") == ans5, "非画图请求不改动")

# 6) clean_answer 保留 function_graph 代码块（```json 围栏自动规范为 ```widget）
raw6 = "正文\n```json\n" + json.dumps(good, ensure_ascii=False) + "\n```"
c6 = board.clean_answer(raw6)
check("```widget" in c6 and "function_graph" in c6, "clean_answer 保留 function_graph 互动 JSON")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
