#!/usr/bin/env python3
"""离线自检：providers 多服务商预设、配置校验、客户端构造；不发起网络请求。"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import providers

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# A) 预设 ≥5 家，每家都有 base_url / 示例 model / 备注
check(len(providers.PRESET_PROVIDERS) >= 5, f"预设 ≥5 家（实际 {len(providers.PRESET_PROVIDERS)}）")
for name, p in providers.PRESET_PROVIDERS.items():
    check(p["base_url"].startswith("http"), f"{name} 有合法 base_url")
    check(bool(p["model"]), f"{name} 有示例 model")
    check("api_key" not in p and "key" not in p, f"{name} 预设不内置密钥")

check("deepseek" in providers.PRESET_PROVIDERS, "含 DeepSeek 预设")
check(providers.PRESET_PROVIDERS["deepseek"]["model"] == "deepseek-flash", "DeepSeek 默认 deepseek-flash")

# B) 缺 key / 未知 provider / 缺 base_url 抛清晰错误
try:
    providers.resolve_provider({"provider": "deepseek"})
    check(False, "缺 api_key 应抛 ProviderConfigError")
except providers.ProviderConfigError as e:
    check("API Key" in str(e), "缺 key 错误信息清晰（含 API Key 提示）")

try:
    providers.resolve_provider({"provider": "no_such", "api_key": "x"})
    check(False, "未知 provider 应抛 ProviderConfigError")
except providers.ProviderConfigError as e:
    check("未知 provider" in str(e), "未知 provider 错误信息清晰")

# C) 显式覆盖：model / api_base_url / api_key 优先于预设
cfg = providers.resolve_provider({
    "provider": "qwen",
    "model": "qwen-max",
    "api_base_url": "https://example.test/v1",
    "api_key": "sk-test",
})
check(cfg["model"] == "qwen-max", "显式 model 覆盖预设")
check(cfg["base_url"] == "https://example.test/v1", "显式 api_base_url 覆盖预设")
check(cfg["api_key"] == "sk-test", "api_key 透传")

# D) load_provider_config 别名与 resolve_provider 等价
cfg2 = providers.load_provider_config({"provider": "openai", "api_key": "sk-test"})
check(cfg2["provider"] == "openai", "load_provider_config 正常解析")

# E) make_client 构造成功；不发起网络请求
client = providers.make_client({"provider": "deepseek", "api_key": "sk-test"})
check(client.model == "deepseek-flash", "客户端默认模型 deepseek-flash")
check(client.base_url.endswith("api.deepseek.com/v1"), "客户端 base_url 正确")
client.close()

# F) 配置键兼容 board.py 现有键名（model / api_base_url / api_key）
cfg3 = providers.resolve_provider({"model": "glm-4-flash", "api_base_url": "https://open.bigmodel.cn/api/paas/v4", "api_key": "k"})
check(cfg3["model"] == "glm-4-flash", "board.py 键名 model 兼容")

# G) 预设中不得出现形似真实密钥的字符串（防误提交）
import re
secret_like = re.compile(r"sk-[A-Za-z0-9]{16,}")
for name, p in providers.PRESET_PROVIDERS.items():
    blob = " ".join(str(v) for v in p.values())
    check(not secret_like.search(blob), f"{name} 无硬编码密钥串")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
