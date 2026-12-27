#!/usr/bin/env python3
"""离线自检：i18n 多语言词典、语言选择、RTL 判定与回退。"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import i18n

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# A) 语言列表 ≥6，覆盖要求的五种
langs = i18n.available_languages()
codes = {item["code"] for item in langs}
check(len(langs) >= 6, f"支持 ≥6 种语言（实际 {len(langs)}）")
for required in ("zh", "en", "es", "fr", "ar", "ru"):
    check(required in codes, f"包含语言 {required}")
check(any(item["code"] == "ar" and item["dir"] == "rtl" for item in langs), "阿拉伯语标记为 RTL")

# B) normalize_lang / is_rtl
check(i18n.normalize_lang("EN-US") == "en", "normalize_lang 处理地区标签")
check(i18n.normalize_lang("unknown") == "zh", "未知语言回退 zh")
check(i18n.is_rtl("ar"), "ar 为 RTL")
check(not i18n.is_rtl("en"), "en 为 LTR")
check(not i18n.is_rtl("zh"), "zh 为 LTR")

# C) 核心 key 在 en/es/fr/ar/ru 都有翻译；缺译回退 en→zh
sample_keys = ["app_title", "status_idle", "status_listening", "status_processing",
               "status_delivering", "status_executing", "camera", "pause", "resume",
               "history", "widgets", "wake_word", "always_on_top", "language",
               "model", "provider", "api_key", "base_url", "settings"]
for key in sample_keys:
    bundle = i18n.UI_STRINGS.get(key)
    check(bundle is not None, f"key {key} 存在")
    if bundle:
        for lang in ("en", "es", "fr", "ar", "ru"):
            check(bool(bundle.get(lang)), f"{key} 有 {lang} 翻译")

# D) t / tr / translate 取值与回退
check(i18n.t("zh", "app_title") != "", "zh 取到标题")
check(i18n.t("en", "status_idle") == "Idle", "en 取到待命文案")
check(i18n.t("ar", "camera") != "", "ar 取到摄像头文案")
check(i18n.t("xx", "app_title"), "未知语言回退到默认")
check(i18n.t("zh", "__no_such_key__") == "__no_such_key__", "未知 key 原样回退")
_hint = i18n.t("zh", "no_question_visible", n=17)
check("17" in _hint and "{n}" not in _hint, "占位符替换 {n} 且不残留")
check(i18n.tr("ru", "model") == i18n.t("ru", "model"), "tr 别名与 t 一致")

# E) set_language / get_language 往返
i18n.set_language("fr")
check(i18n.get_language() == "fr", "set_language 后 get_language 一致")
check(i18n.translate("settings") == i18n.t("fr", "settings"), "translate 跟随当前语言")
i18n.set_language("zh")

# F) 词典规模：UI 基础词典不超过约 80 个 key
check(len(i18n.UI_STRINGS) <= 80, f"UI 词典规模 ≤80 key（实际 {len(i18n.UI_STRINGS)}）")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
