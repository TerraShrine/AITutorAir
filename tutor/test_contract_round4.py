#!/usr/bin/env python3
"""离线自检（第 4 轮）：多语言教学契约、旧 API 兼容、静默上行调度器。"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import socratic
from context_keeper import ContextKeeper, DEFAULT_INTERVAL_S, SUGGESTED_INTERVALS_S

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# A) zh 契约逐字不变：现有 OUTPUT_CONTRACT / SYNTHESIS_CONTRACT 保留
check(socratic.build_output_contract("zh") == socratic.OUTPUT_CONTRACT, "zh 输出契约保持现有原文")
check(socratic.build_synthesis_contract("zh") == socratic.SYNTHESIS_CONTRACT, "zh 回顾契约保持现有原文")
for marker in ["【题干】", "【区域】", "【之前的辅导记录】"]:
    check(marker in socratic.OUTPUT_CONTRACT, f"zh 契约保留 {marker}")

# B) 多语言契约：每种语言都有题干/区域标记，且含“方法通用 / 冲突取中国体制”要求
for lang in ("zh", "en", "es", "fr", "ar", "ru", "de", "ja"):
    c = socratic.build_output_contract(lang)
    check("【题干】" in c, f"{lang} 输出契约含【题干】")
    check("【区域】" in c, f"{lang} 输出契约含【区域】")
    check(c.strip(), f"{lang} 契约非空")
    syn = socratic.build_synthesis_contract(lang)
    check(syn.strip(), f"{lang} 回顾契约非空")

# 非中文契约：教育方法通用 + 冲突采用中国体制（英文规则主体保留这两句）
en = socratic.build_output_contract("en")
check("universal" in en, "英文契约写明教育方法通用")
check("Chinese" in en, "英文契约写明冲突时采用中国体制")
# 各语言 meta 引导句都到位（非空且不同于英文规则主体首段）
for lang in ("es", "fr", "ar", "ru"):
    c = socratic.build_output_contract(lang)
    check(c.split("\n\n")[0].strip(), f"{lang} 本地化引导句非空")

# C) 契约按语言入表
check("zh" in socratic.OUTPUT_CONTRACT_BY_LANG and "en" in socratic.OUTPUT_CONTRACT_BY_LANG,
      "OUTPUT_CONTRACT_BY_LANG 含 zh/en")
check("zh" in socratic.SYNTHESIS_CONTRACT_BY_LANG, "SYNTHESIS_CONTRACT_BY_LANG 含 zh")

# D) 旧 API 兼容：既有公开函数仍在、签名可调用
legacy = ["strip_frontmatter", "enabled", "detect_subject", "resolve_subject", "prompt_block",
          "dialogue_context", "build_user_text", "parse_region", "strip_region", "clean_history",
          "clean_for_board", "to_spoken", "voice_text", "stats", "is_socratic_answer"]
for fn in legacy:
    check(hasattr(socratic, fn), f"旧 API 保留 socratic.{fn}")

# 旧清洗行为不回归：题干标签保留、区域行被剥离
cleaned = socratic.clean_for_board("【题干】「第17题」\n【区域】10,20,30,40\n提示：先读题。")
check("【题干】" in cleaned, "clean_for_board 保留题干段")
check("【区域】" not in cleaned, "clean_for_board 剥离区域行")

# E) 静默上行调度器：纯逻辑、时间可注入
calls = []
keeper = ContextKeeper(interval_seconds=60, now_func=lambda: t_now)
t_now = 0.0
check(keeper.should_upload(t_now), "首次到点应上行")
check(keeper.recommended_interval_seconds() == DEFAULT_INTERVAL_S, "默认间隔 60s")
check(SUGGESTED_INTERVALS_S == [30.0, 60.0, 120.0], "建议间隔 30/60/120")

keeper.bind_upload(lambda payload: calls.append(payload))
check(keeper.tick(t_now, payload="shot1"), "首次 tick 触发上行")
check(calls == ["shot1"], "上传函数被调用一次")
check(not keeper.should_upload(t_now + 30), "30s 内不重复上行")
check(keeper.should_upload(t_now + 60), "满 60s 再次到点")
check(keeper.tick(t_now + 60, payload="shot2"), "60s 后再次触发")
check(calls == ["shot1", "shot2"], "第二次 tick 再次上传")

keeper.set_interval(120)
check(keeper.recommended_interval_seconds() == 120, "set_interval 生效")

# 上传函数抛异常不卡死、仍记录时间
def boom(_):
    raise RuntimeError("net down")
keeper2 = ContextKeeper(interval_seconds=30, now_func=lambda: 0.0)
keeper2.bind_upload(boom)
check(keeper2.tick(0.0), "异常被吞掉且 tick 正常返回")
check(not keeper2.should_upload(10.0), "异常后仍记录时间、不立即重试")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
