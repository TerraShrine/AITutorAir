#!/usr/bin/env python3
"""离线自检（第三轮 R2-B）：取消固定套路/固定段落/编号，题干段 + 自然引导正文 + 最多 1 widget + 隐藏区域。

风格同 test_socratic.py：直接 `python tutor/test_contract_round3.py` 运行，逐项打印 PASS/FAIL，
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


# ---------- A) 新契约：意图分支 + 禁止固定标签/编号 ----------
contract = socratic.OUTPUT_CONTRACT

for intent in ["给提示", "下一步", "换个方法", "多来点互动", "施压"]:
    check(intent in contract, f"契约覆盖学生意图分支：{intent}")

for banned in ["【提示】", "【停顿】", "【口播】", "【诊断】", "K1~K6", "L0~L3"]:
    check(banned in contract, f"契约显式禁止旧标签/编号：{banned}")

check("1~3 个短段" in contract or "1~3" in contract, "正文允许 1~3 短段")
check("最多 1 个" in contract or "最多 1 个" in contract, "互动图最多 1 个")
check(contract.index("【题干】") < contract.index("【区域】"), "题干段在隐藏区域之前")

# ---------- B) 新口径输出清洗：题干 + 自然正文 + widget ----------
new_out = (
    "【题干】17. 已知角 α 为锐角，β 满足 0<β<π。\n"
    "先想一想终边关于纵轴对称时，这两个角满足什么关系。\n"
    "```widget\n{\"type\":\"geometry3d\",\"title\":\"示意\"}\n```\n"
    "【区域】180,300,760,520"
)
board_txt = socratic.clean_for_board(new_out)
check("【题干】" in board_txt and "先想一想" in board_txt, "白板保留题干段与自然正文")
check("【区域】" not in board_txt and "180,300,760,520" not in board_txt, "白板去掉隐藏区域行")
check("```widget" in board_txt and "geometry3d" in board_txt, "白板保留 widget 块")
check("【提示】" not in board_txt and "【停顿】" not in board_txt and "【口播】" not in board_txt,
      "白板不出现旧固定标签")

# ---------- C) 旧格式残留清洗：提示标签剥成正文，停顿/口播/诊断整行删除 ----------
legacy = (
    "【诊断】K2 方法不会 · L1b\n"
    "【提示 L1b】「先看题目给的对称轴条件。」\n"
    "【停顿】先自己写一分钟。\n"
    "【口播】先看二次项系数是不是零。\n"
    "【区域】120,340,560,780"
)
hist = socratic.clean_history(legacy)
check("先看题目给的对称轴条件" in hist, "旧提示正文保留为可读正文")
check("【提示" not in hist and "【停顿】" not in hist and "【口播】" not in hist and "【诊断】" not in hist,
      "旧标签全部剥离/整行删除，不留标签")
check("K2" not in hist and "L1b" not in hist, "K/L 编号清除")

# ---------- D) 用户消息正文：原样带【学生刚才说】，按意图提醒，不套固定格式 ----------
ut = socratic.build_user_text("第17题我不会", "", "第17题，换个方法试试")
check("【学生刚才说】第17题，换个方法试试" in ut, "【学生刚才说】原样带到用户消息")
check("换一个角度" in ut or "换方法" in ut, "用户正文携带换方法意图提醒")
check("不要套固定格式" in ut, "用户正文提醒不要套固定格式")
check("【停顿】" not in ut.split("【学生刚才说】")[0] or "不要写" in ut, "用户正文不要求固定停顿句")

# ---------- E) 语音抽取：新口径取第一段正文，不依赖【口播】 ----------
voice_new = socratic.voice_text(new_out)
check("先想一想终边" in voice_new and "geometry3d" not in voice_new, "语音抽取题干后第一段正文，不念 widget")
voice_legacy = socratic.voice_text(legacy)
check("对称轴" in voice_legacy and "二次项系数" not in voice_legacy, "旧记录取提示正文，不念口播句")
check(socratic.voice_text("") == "", "空回答语音返回空串")

# ---------- F) 识别：新口径题干 / 旧记录 / 普通讲解 ----------
check(socratic.is_socratic_answer("【题干】……\n先想一想这一步。"), "含【题干】的新回答识别为 Socratic")
check(socratic.is_socratic_answer("【诊断】K2 · L1b\n【提示 L1b】……"), "旧记录仍识别为 Socratic（兼容历史）")
check(not socratic.is_socratic_answer("### 题目\n这是一道英语翻译题：I am tired."), "普通讲解不识别为 Socratic")

# ---------- G) 管道 JSON：转成自然正文，不带停顿/标签 ----------
pipe = '```json\n{"diagnosis":"K1","level":"L1b","say":"题目写的是过点，不是在点，这两句话一样吗？","speak":"题目写的是过点，不是在点，这两句话一样吗？"}\n```'
pipe_clean = socratic.clean_for_board(pipe)
check("题目写的是过点" in pipe_clean and "【提示】" not in pipe_clean and "【停顿】" not in pipe_clean,
      "管道 JSON 转自然正文，无固定标签")
check("K1" not in pipe_clean and "L1b" not in pipe_clean, "管道 JSON 的 K/L 编号清除")

# ---------- H) 区域解析仍正常 ----------
reg = socratic.parse_region("【区域】120,340,560,780")
check(reg is not None and abs(reg[0] - 0.12) < 1e-3 and abs(reg[3] - 0.78) < 1e-3,
      "区域解析 0~1000 归一化正常")
check(socratic.parse_region("【区域】none") is None, "看不到题区域 none")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
