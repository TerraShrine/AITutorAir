#!/usr/bin/env python3
"""多模型 / 多服务商（OpenAI 兼容协议）接入层。

- 只走 OpenAI 兼容的 ``/chat/completions`` 协议；不绑定 openai 包（本机 .venv 未装），
  用 httpx 手写兼容 HTTP 调用，离线可改可验。
- 内置 ≥5 家预设：DeepSeek（默认推荐 deepseek-flash）、OpenAI、Moonshot/Kimi、
  Qwen/DashScope、Zhipu GLM、SiliconFlow；每家给默认 base_url + 示例 model，
  **Key 一律用户自备，模块内不硬编码任何 key**。
- 配置键对齐 board.py 现有约定：``model`` / ``api_base_url`` / 运行时注入的 ``api_key``，
  另可选 ``provider``（预设名）。

给 UI / board.py 的接口：
    from providers import resolve_provider, load_provider_config, make_client, PRESET_PROVIDERS

    cfg = resolve_provider({"provider": "deepseek", "api_key": "<user key>"})
    client = make_client(cfg)
    resp = client.chat(messages, max_tokens=4096, temperature=0.1)
"""
from __future__ import annotations

import httpx

# 预设服务商：默认 base_url + 示例 model；key 由用户在配置里填，这里不存任何密钥。
PRESET_PROVIDERS: dict[str, dict[str, str]] = {
    "deepseek": {
        "label": "DeepSeek（推荐）",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-flash",
        "note": "默认推荐模型 deepseek-flash；需自备 Key。",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "note": "需自备 Key；示例模型 gpt-4o-mini。",
    },
    "moonshot": {
        "label": "Moonshot / Kimi",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
        "note": "需自备 Key；示例模型 moonshot-v1-8k。",
    },
    "qwen": {
        "label": "Qwen / DashScope（阿里）",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
        "note": "兼容模式；需自备 Key；示例模型 qwen-turbo。",
    },
    "zhipu": {
        "label": "Zhipu GLM（智谱）",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "note": "需自备 Key；示例模型 glm-4-flash。",
    },
    "siliconflow": {
        "label": "SiliconFlow（硅基流动）",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "note": "需自备 Key；示例为托管开源模型。",
    },
}

DEFAULT_PROVIDER = "deepseek"


class ProviderConfigError(ValueError):
    """配置缺失 / 非法（缺 key、缺 base_url、未知 provider 等）。"""


class ProviderAPIError(RuntimeError):
    """服务商返回非 2xx 或响应解析失败。"""


def preset_names() -> list[str]:
    return list(PRESET_PROVIDERS.keys())


def _normalize(cfg: dict[str, Any] | None) -> dict[str, Any]:
    return dict(cfg or {})


def resolve_provider(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """把用户配置解析成最终生效的服务商配置。

    优先级：显式 ``api_base_url`` / ``model`` / ``api_key`` > 预设值；
    ``provider`` 选预设打底。返回字典键：
    ``provider`` / ``label`` / ``base_url`` / ``model`` / ``api_key`` / ``note``。
    """
    raw = _normalize(cfg)
    provider_name = str(raw.get("provider") or DEFAULT_PROVIDER).strip().lower()
    preset = PRESET_PROVIDERS.get(provider_name)
    if preset is None:
        known = ", ".join(preset_names())
        raise ProviderConfigError(
            f"未知 provider: {provider_name!r}；可选：{known}"
        )

    base_url = str(raw.get("api_base_url") or raw.get("base_url") or preset["base_url"]).strip()
    model = str(raw.get("model") or preset["model"]).strip()
    api_key = str(raw.get("api_key") or raw.get("key") or "").strip()

    if not base_url:
        raise ProviderConfigError(f"provider {provider_name} 缺少 base_url。")
    if not model:
        raise ProviderConfigError(f"provider {provider_name} 缺少 model。")
    if not api_key:
        raise ProviderConfigError(
            f"provider {provider_name} 未配置 API Key；请在设置中填入你自己的 Key（本程序不内置密钥）。"
        )

    return {
        "provider": provider_name,
        "label": preset["label"],
        "base_url": base_url.rstrip("/"),
        "model": model,
        "api_key": api_key,
        "note": preset["note"],
    }


def load_provider_config(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """配置加载 / 校验（resolve_provider 的别名，便于 UI 按习惯命名调用）。"""
    return resolve_provider(cfg)


class OpenAICompatClient:
    """httpx 实现的 OpenAI 兼容客户端；messages 由调用方按协议构造（支持多模态 content 数组）。"""

    def __init__(self, cfg: dict[str, Any] | None = None, timeout: float | None = None):
        self.cfg = resolve_provider(cfg)
        self._timeout = timeout or float(self.cfg.get("request_timeout_s") or 75)
        self._http = httpx.Client(timeout=self._timeout)

    @property
    def model(self) -> str:
        return self.cfg["model"]

    @property
    def base_url(self) -> str:
        return self.cfg["base_url"]

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.cfg['api_key']}",
            "Content-Type": "application/json",
        }

    def chat(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int | None = None,
        temperature: float | None = None,
        timeout: float | None = None,
        extra_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """非流式调用 ``/chat/completions``，返回解析后的 JSON 响应。

        返回结构透传；``choices[0].message.content`` 为模型回复。
        """
        url = f"{self.cfg['base_url']}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.cfg["model"],
            "messages": messages,
            "stream": False,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if extra_payload:
            payload.update(extra_payload)

        resp = self._http.post(url, headers=self._headers(), json=payload,
                               timeout=timeout or self._timeout)
        if resp.status_code in (401, 403):
            raise ProviderConfigError(
                "API Key 无效或无权限（401/403）；请检查填入的 Key。"
            )
        if resp.status_code == 404:
            raise ProviderAPIError(f"接口不存在（404）：{url}，请核对 base_url / model。")
        if resp.status_code >= 400:
            raise ProviderAPIError(f"服务商返回 {resp.status_code}: {resp.text[:300]}")
        try:
            return resp.json()
        except ValueError as exc:
            raise ProviderAPIError(f"响应不是合法 JSON：{exc}") from exc

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "OpenAICompatClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


def make_client(cfg: dict[str, Any] | None = None, timeout: float | None = None) -> OpenAICompatClient:
    """根据配置构造客户端；配置非法时抛 ProviderConfigError。"""
    return OpenAICompatClient(cfg, timeout=timeout)


def chat_once(
    cfg: dict[str, Any] | None,
    messages: list[dict[str, Any]],
    max_tokens: int | None = None,
    temperature: float | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """一次性便捷调用：构造客户端 → 请求 → 关闭。"""
    with make_client(cfg, timeout=timeout) as client:
        return client.chat(messages, max_tokens=max_tokens, temperature=temperature, timeout=timeout)
