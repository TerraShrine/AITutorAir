#!/usr/bin/env python3
"""r11 合成演示场景（demo JSON，供真实 AITutorAir 窗口 AI_FUZHU_GUI_DEMO_JSON 注入）。

全部题目、会话、读数均为脚本自写合成内容（tools/r11_assets/sheet_multi.png 合成卷面 + 合成课堂会话），
不含任何真实学生作业。输出到 tools/r11_scenes/*.json。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tools" / "r11_scenes"
ASSETS = ROOT / "tools" / "r11_assets"
OUT.mkdir(parents=True, exist_ok=True)

CAM = "tools/r11_assets/sheet_multi.png"  # 仓库相对路径（board.py 按仓库根解析）
REGION = "tools/r11_assets/sheet_q7_crop.png"

Q7 = "第 7 题 · 二次函数最值（合成示例）"

TEACH = """【教】第 7 题：配方得 f(x) = (x - 1)^2 + 2 → 对称轴 x = 1，顶点 (1, 2)。

【问】开口向上，区间 [0, 3] 的最小值一定在顶点取到吗？端点要不要比？

【同学·小π】我只代了 x = 1，得最小值 2，忘了看端点……

```widget
{"type": "unit_circle", "title": "单位圆与正弦曲线联动（拖动 θ 滑块）"}
```"""

GRADE = """【题干】已知 f(x) = x² − 2x + 3，求它在区间 [0, 3] 上的最小值。小明写的是：最小值 2，在 x = 1 处取到；最大值 3，在 x = 0 处取到。

【批改】第二问错——最大值要在两个端点 f(0) = 3 与 f(3) = 6 之间比较，f(3) = 6 更大，最大值为 6。

【错因】只检查了左端点，忘了对称轴右侧的端点 x = 3。

【下一步】重做第 (2) 问：先比较 f(0) 与 f(3)，再点下面的练习卡当场验证。

```widget
{"type": "quiz_card", "title": "练一练 · 当场批改",
 "questions": [
   {"stem": "f(x) = x² − 2x + 3 在 [0, 3] 上的最大值是（ ）", "options": ["3（x = 0）", "6（x = 3）", "2（x = 1）", "5（x = 2）"], "answer": 1,
    "explain": "f(0) = 3，f(3) = 9 − 6 + 3 = 6，所以最大值 6 在 x = 3 处取到。"},
   {"stem": "f(x) = x² − 2x + 3 在 [0, 3] 上的最小值是（ ）", "options": ["2（x = 1）", "3（x = 0）", "6（x = 3）", "1（x = 2）"], "answer": 0,
    "explain": "配方得 (x − 1)² + 2，x = 1 在区间内，最小值 2。"}
 ]}
```"""

WELCOME = "把试卷放到镜头前，直接说。"


def _scene(name: str, payload: dict) -> None:
    (OUT / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("scene", name, "→", OUT / f"{name}.json")


def main() -> int:
    # S1 沉浸式课堂：教 → 问 → 同学小π → 互动组件（完整状态机“解答”态 + 预思考命中 + 边 ms）
    _scene("classroom", {
        "mode": "answered", "question": Q7, "text": TEACH,
        "camera_path": CAM, "region_path": REGION, "region_note": "已定位本题区域 · 点击放大",
        "camera_label": "自动（当前：合成示例摄像头）",
        "detail": "已唤醒 · 命中预思考（3 条思路，0.41 s 前备好）",
        "seconds": 1.4,
        "flow_node": "solving", "prethink_hit": True, "prethink_count": 3,
        "edge_ms": {"e1_standby_listening": 420, "e2_listening_recognizing": 310, "e3_recognizing_solving": 180,
                    "e8_bg_watch_prethink": 95, "e9_prethink_solving": 240},
        "scroll_js": "(function(){try{if(window.fitOneScreen){window.fitOneScreen();}var sc=document.getElementById('scroll'); var os=window.__oneScreen||{}; if(sc){sc.scrollTop=(os.fits?0:sc.scrollHeight);} return 1;}catch(e){return 0;}})()",
        "scroll_delay_ms": 2600,
    })
    # S2 当场批改：批改/错因/下一步 + quiz_card 点错选项后红绿对照
    _scene("grade", {
        "mode": "answered", "question": Q7, "text": GRADE,
        "camera_path": CAM, "region_path": REGION, "region_note": "已定位本题区域 · 点击放大",
        "camera_label": "自动（当前：合成示例摄像头）",
        "detail": "批改轮 · 已判错并给出错因与下一步",
        "seconds": 1.1,
        "flow_node": "board", "prethink_hit": True, "prethink_count": 3,
        "edge_ms": {"e1_standby_listening": 420, "e2_listening_recognizing": 310, "e3_recognizing_solving": 160,
                    "e4_solving_board": 210, "e8_bg_watch_prethink": 95, "e9_prethink_solving": 240},
        "pick_quiz": 0,
        "scroll_js": "(function(){try{if(window.fitOneScreen){window.fitOneScreen();}var sc=document.getElementById('scroll'); var os=window.__oneScreen||{}; if(sc){sc.scrollTop=(os.fits?0:sc.scrollHeight);} return 1;}catch(e){return 0;}})()",
        "scroll_delay_ms": 4400,
    })
    # S3 静默陪教 standby：待命 + 静默准备 + 静默上行 60s；白板保留上一题讲解（会话未结束不清空）
    _scene("standby", {
        "mode": "answered", "question": Q7, "text": TEACH,
        "camera_path": CAM, "region_path": REGION, "region_note": "已定位本题区域 · 点击放大",
        "camera_label": "自动（当前：合成示例摄像头）",
        "detail": "待命中 · 静默准备已就绪（每 60 s 静默上行）",
        "seconds": 1.4,
        "flow_node": "standby", "prethink_ready": 3,
        "silent_upload": {"enabled": True, "status": "done", "interval_s": 60},
        "edge_ms": {"e1_standby_listening": 420, "e8_bg_watch_prethink": 95},
        "scroll_js": "(function(){try{if(window.fitOneScreen){window.fitOneScreen();}var sc=document.getElementById('scroll'); var os=window.__oneScreen||{}; if(sc){sc.scrollTop=(os.fits?0:sc.scrollHeight);} return 1;}catch(e){return 0;}})()",
        "scroll_delay_ms": 2600,
    })
    # S4 状态机“解答”态（预思考汇入 e9 高亮 + 边 ms 余辉）
    _scene("solving_ms", {
        "mode": "answered", "question": Q7, "text": TEACH,
        "camera_path": CAM, "region_path": REGION, "region_note": "已定位本题区域 · 点击放大",
        "camera_label": "自动（当前：合成示例摄像头）",
        "detail": "解答中 · 命中预思考，跳过冷抓图",
        "seconds": 1.4,
        "flow_node": "solving", "prethink_hit": True, "prethink_count": 3,
        "edge_ms": {"e1_standby_listening": 420, "e2_listening_recognizing": 310, "e3_recognizing_solving": 180,
                    "e8_bg_watch_prethink": 95, "e9_prethink_solving": 240},
        "js_after": [[1500, "void 0"]],
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())