#!/usr/bin/env python3
"""离线自检（第二轮整改）：输出契约关键字、区域解析、历史/白板清洗、看不到题与知识库不污染规则。

风格同 test_socratic.py：直接 `python tutor/test_contract_round2.py` 运行，逐项打印 PASS/FAIL，
末尾输出 RESULT: PASS / FAIL。不联网、不调用 API、不读取任何 API Key。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import board  # noqa: E402
import socratic  # noqa: E402

board.log = lambda *a, **k: None

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# ---------- A) 区域解析 parse_region ----------
# 合法 0~1000 整数坐标
reg = socratic.parse_region("【区域】120,340,560,780")
check(reg is not None and abs(reg[0] - 0.12) < 1e-3 and abs(reg[1] - 0.34) < 1e-3
      and abs(reg[2] - 0.56) < 1e-3 and abs(reg[3] - 0.78) < 1e-3,
      f"合法 0~1000 区域归一化到 0~1（实际 {reg}）")

# 合法 0~1 小数坐标（模型写成比例时兼容）
reg_f = socratic.parse_region("【区域】0.12,0.34,0.56,0.78")
check(reg_f is not None and abs(reg_f[0] - 0.12) < 1e-3 and abs(reg_f[2] - 0.56) < 1e-3,
      f"0~1 小数区域同样解析（实际 {reg_f}）")

# 乱序坐标自动排序
reg_o = socratic.parse_region("【区域】560,780,120,340")
check(reg_o is not None and abs(reg_o[0] - 0.12) < 1e-3 and abs(reg_o[3] - 0.78) < 1e-3,
      f"乱序坐标自动排序（实际 {reg_o}）")

# 非法文本
check(socratic.parse_region("【区域】abc,def,gh,ij") is None, "非法文本区域返回 None")
# none / null / 无 / -
check(socratic.parse_region("【区域】none") is None, "none 区域返回 None（看不到题）")
check(socratic.parse_region("【区域】null") is None, "null 区域返回 None")
check(socratic.parse_region("【区域】无") is None, "中文“无”区域返回 None")
# 过小区域（<4% 宽/高）回退整张
check(socratic.parse_region("【区域】10,10,11,11") is None, "过小区域回退 None")
# 整张图（框不准兜底）回退
check(socratic.parse_region("【区域】0,0,1000,1000") is None, "整张图区域回退 None")
# 坐标被裁剪到 0~1 范围
reg_c = socratic.parse_region("【区域】-50,200,1100,900")
check(reg_c is not None and reg_c[0] == 0.0 and reg_c[2] == 1.0, "越界坐标裁剪到 0~1")

# ---------- B) 历史清洗 clean_history ----------
old = (
    "【诊断】K2 方法不会 · L1b\n"
    "【提示 L1b】「把 $a=0$ 代进题面那个二次式，它还是二次方程吗？」\n"
    "【区域】120,340,560,780\n"
    "【口播】把 a 等于零代进去，它还是二次方程吗？\n"
    "【停顿】先自己写一分钟。"
)
hist = socratic.clean_history(old)
check("【诊断】" not in hist and "K2" not in hist and "L1b" not in hist,
      "历史清洗去掉 K/L 编号与诊断行")
check("【区域】" not in hist and "120,340,560,780" not in hist, "历史清洗去掉隐藏区域行")
check("【口播】" not in hist and "把 a 等于零" not in hist, "历史清洗去掉口播行")
check("二次方程" in hist and "【提示】" not in hist and "【停顿】" not in hist,
      "历史清洗保留旧提示正文、剥掉标签与停顿固定句")

# ---------- C) 白板清洗 clean_for_board ----------
raw = (
    "【诊断】K3 计算卡住 · L3\n"
    "【提示 L3】「先看题目给的二次项系数。」\n"
    "【区域】200,100,800,600\n"
    "【口播】先看二次项系数是不是零。\n"
    "【停顿】先自己想一分钟。\n"
    "```widget\n{\"type\":\"geometry\",\"title\":\"示意\"}\n```"
)
board_txt = socratic.clean_for_board(raw)
check("【区域】" not in board_txt and "200,100,800,600" not in board_txt, "白板清洗去掉区域行")
check("【口播】" not in board_txt and "【诊断】" not in board_txt, "白板清洗隐藏口播与诊断")
check("K3" not in board_txt and "L3" not in board_txt, "白板清洗去掉 K/L 编号")
check("先看题目给的二次项系数" in board_txt and "【提示】" not in board_txt and "【停顿】" not in board_txt,
      "白板保留自然正文、剥掉提示/停顿标签")
check("```widget" in board_txt and "geometry" in board_txt, "白板保留互动图 widget 块")

# ---------- D) 输出契约关键字（新口径：题干段 + 自然正文 + 隐藏区域，无固定标签） ----------
contract = socratic.OUTPUT_CONTRACT
for kw in ["【题干】", "【区域】", "画面中看不到第 X 题", "none", "不附任何互动图", "题库/相似题"]:
    check(kw in contract, f"契约包含关键规则：{kw}")

# 契约明确禁止旧固定标签与编号
for banned in ["【提示】", "【停顿】", "【口播】", "【诊断】", "K1~K6", "L0~L3"]:
    check(banned in contract, f"契约明确禁止旧标签/编号：{banned}")

# 顺序：题干段在前，隐藏区域在整个输出最后
check(contract.index("【题干】") < contract.index("【区域】"), "题干段在隐藏区域之前")

# 看不到题分支：none + 不附图 + 不改答别题
miss_rule = [ln for ln in contract.splitlines() if "画面中看不到第 X 题" in ln][0]
check("【区域】写 none" in miss_rule and "不附任何互动图" in miss_rule and "绝不能改答另一道题" in miss_rule,
      "看不到题分支明确：区域 none、不附图、不改答别题")

# 知识库例题数值不得进入题干
kb_rule = [ln for ln in contract.splitlines() if "知识库片段只是方法" in ln][0]
check("例题、题号、已知数值一律不得写进【题干】" in kb_rule, "契约禁止把 KB 例题/数值抄进题干")

# ---------- E) 用户消息正文携带区域/看不到题提醒 ----------
ut = socratic.build_user_text("第17题我不会", "", "第17题给我一些思路")
check("【区域】none" in ut and "看不到第 X 题" in ut and "不附互动图" in ut,
      "用户正文提醒：看不到题写区域 none、不附图")
check("不要套固定格式" in ut and "【口播】" in ut, "用户正文提醒按意图回应、不套固定格式")

# ---------- F) 契约仍可被识别为 Socratic 回答 ----------
check(socratic.is_socratic_answer("【题干】……\n先想一想这一步。"),
      "含【题干】的新口径回答被识别为 Socratic 输出")
check(socratic.is_socratic_answer("【诊断】K2 · L1b\n【提示 L1b】……"),
      "旧记录标签仍被识别为 Socratic（兼容历史）")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
