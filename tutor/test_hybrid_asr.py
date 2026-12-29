#!/usr/bin/env python3
"""离线自检：本地唤醒门控 + 云端 ASR 追溯上传 + 首选服务商 ASR 能力回退。"""
from __future__ import annotations
import struct, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import hybrid_asr as H

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


def wait_for(cond, timeout: float = 3.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.02)
    return False


def block(val: int, sec: float = 0.03) -> bytes:
    return struct.pack("<h", val) * max(1, int(16000 * sec))


class FakeLocal:
    def __init__(self):
        self.calls: list[int] = []
        self.lock = threading.Lock()

    def _transcribe_sync(self, pcm: bytes, sr: int) -> str:
        with self.lock:
            self.calls.append(len(pcm))
        try:
            vals = memoryview(pcm).cast("h")
            if any(abs(int(v)) >= 9000 for v in vals):
                return "前面有一段铺垫，加特林，第21题怎么做"
        except Exception:
            pass
        return "别的内容"


class FakeCloud:
    def __init__(self, fail: bool = False):
        self.calls: list[bytes] = []
        self.fail = fail
        self.lock = threading.Lock()

    def transcribe(self, pcm: bytes, sr: int = 16000) -> str:
        with self.lock:
            self.calls.append(bytes(pcm))
            idx = len(self.calls)
        if self.fail:
            raise H.CloudASRError("boom")
        return f"文本{idx}"

    def close(self):
        pass


# 1) 服务商能力解析：DeepSeek/OpenAI/硅基流动可云端，其余自动本地
cfg = {"provider": "deepseek", "api_base_url": "https://api.deepseek.com/v1", "asr_mode": "hybrid"}
p = H.resolve_cloud_asr(cfg, "sk-test")
check(p is not None and p.protocol == "deepseek_asr" and p.endpoint.endswith("/tools/asr"), "DeepSeek 解析到 /tools/asr")
for prov in ("openai", "siliconflow"):
    p = H.resolve_cloud_asr({**cfg, "provider": prov, "api_base_url": "https://example.test/v1"}, "sk-test")
    check(p is not None and p.protocol == "openai_audio" and bool(p.model), f"{prov} 解析到 OpenAI 兼容转写")
for prov in ("qwen", "moonshot", "zhipu"):
    p = H.resolve_cloud_asr({**cfg, "provider": prov, "api_base_url": "https://example.test/v1"}, "sk-test")
    st = H.cloud_asr_status({**cfg, "provider": prov}, "sk-test")
    check(p is None and "回退本地" in st["reason"], f"{prov} 无兼容 ASR 自动回退本地")
check(H.resolve_cloud_asr({**cfg, "asr_mode": "local"}, "sk-test") is None, "local 模式强制本地")

plan = H.CloudASRPlan("deepseek", "deepseek_asr", "https://x", "", "k", "test",
                      chunk_s=0.5, probe_window_s=1.0, probe_interval_s=0.3, end_pause_ms=150)

# 2) 未出现“加特林”：云端零上传、本地零丢唤醒
local, cloud, finals, wakes = FakeLocal(), FakeCloud(), [], []
ctrl = H.HybridASRController(plan, local, on_final=lambda t, m: finals.append((t, m)),
                             on_wake=lambda m: wakes.append(m), client=cloud)
for _ in range(45):
    ctrl.feed_voiced(block(100))
for _ in range(8):
    ctrl.feed_silence(30)
time.sleep(0.5)
check(len(cloud.calls) == 0 and len(finals) == 0 and not wakes, "未命中唤醒词：云端零上传")
check(len(local.calls) >= 1, "未命中唤醒词：本地模型确实做过滑动检测")

# 3) 句中才说“加特林”：追溯上传前面 4 秒铺垫 + 唤醒词
local, cloud, finals, wakes = FakeLocal(), FakeCloud(), [], []
ctrl = H.HybridASRController(plan, local, on_final=lambda t, m: finals.append((t, m)),
                             on_wake=lambda m: wakes.append(m), client=cloud)
for _ in range(133):  # ~4.0s preamble
    ctrl.feed_voiced(block(100))
for _ in range(23):   # ~0.7s with wake marker
    ctrl.feed_voiced(block(10000))
for _ in range(8):
    ctrl.feed_silence(30)
check(wait_for(lambda: len(finals) >= 1), "句中唤醒：云端返回最终文本")
uploaded = sum(len(c) for c in cloud.calls)
expected = int(4.7 * 32000)
check(wakes and abs(uploaded - expected) < 32000 * 0.3, f"追溯上传完整前置有声段（{uploaded}/{expected} bytes）")
first_vals = list(memoryview(cloud.calls[0][:200]).cast("h"))
check(first_vals and all(v == 100 for v in first_vals), "上传内容从最前面的铺垫音频开始，而非从唤醒词开始")
check(finals and finals[0][0].startswith("文本"), "分块云端结果按顺序拼接")

# 4) 会话激活后：静音不上传；说话才上传
state = {"active": True}
local, cloud, finals = FakeLocal(), FakeCloud(), []
ctrl = H.HybridASRController(plan, local, on_final=lambda t, m: finals.append((t, m)),
                             is_session_active=lambda: state["active"], client=cloud)
for _ in range(100):
    ctrl.feed_silence(30)
time.sleep(0.3)
check(len(cloud.calls) == 0, "激活会话后长时间静音：零上传（无需说结束）")
for _ in range(20):
    ctrl.feed_voiced(block(100))
for _ in range(8):
    ctrl.feed_silence(30)
check(wait_for(lambda: len(finals) >= 1), "激活会话后说话：上传并识别")
check(len(cloud.calls) >= 1, "激活会话后只上传说话片段")

# 5) 云端报错：自动回退本地 SenseVoice 全段转写
local, cloud, finals = FakeLocal(), FakeCloud(fail=True), []
ctrl = H.HybridASRController(plan, local, on_final=lambda t, m: finals.append((t, m)),
                             is_session_active=lambda: True, client=cloud)
for _ in range(30):
    ctrl.feed_voiced(block(100))
for _ in range(8):
    ctrl.feed_silence(30)
check(wait_for(lambda: len(finals) >= 1), "云端失败：仍产出最终文本")
check(finals and finals[0][1]["source"] == "local_fallback" and ctrl.stats["fallback_local"] >= 1,
      "云端失败：回退本地 SenseVoice")

# 6) 长语音分块顺序与完整覆盖
class SeqCloud:
    def __init__(self):
        self.calls = []

    def transcribe(self, pcm, sr=16000):
        self.calls.append(len(pcm))
        time.sleep(0.02)
        return f"第{len(self.calls)}段"

    def close(self):
        pass

cloud, finals = SeqCloud(), []
ctrl = H.HybridASRController(plan, FakeLocal(), on_final=lambda t, m: finals.append((t, m)),
                             is_session_active=lambda: True, client=cloud)
for _ in range(54):  # ~1.6s
    ctrl.feed_voiced(block(100))
for _ in range(8):
    ctrl.feed_silence(30)
check(wait_for(lambda: len(finals) >= 1), "长语音：分块上传完成")
text = finals[0][0] if finals else ""
check(len(cloud.calls) >= 3 and text == "".join(f"第{i}段" for i in range(1, len(cloud.calls) + 1)),
      f"长语音：分块结果按逻辑顺序拼接（{text}）")
check(abs(sum(cloud.calls) - 54 * 960) < 3000, "长语音：有声字节全部上传且无静音")

# 7) 唤醒前滚动缓冲上限（跳过静音且不超限）
plan_cap = H.CloudASRPlan("deepseek", "deepseek_asr", "https://x", "", "k", "test",
                          chunk_s=1.0, prewake_max_s=1.0, probe_window_s=0.6, probe_interval_s=0.25)
ctrl = H.HybridASRController(plan_cap, FakeLocal(), client=FakeCloud())
for _ in range(100):  # 3s
    ctrl.feed_voiced(block(100))
check(len(ctrl._prewake) <= int(1.0 * 32000) + 2 and ctrl.stats["prewake_dropped_bytes"] > 0,
      "唤醒前本地缓冲有上限，超出自动裁剪")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
