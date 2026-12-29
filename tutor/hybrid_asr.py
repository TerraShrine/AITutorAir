#!/usr/bin/env python3
"""Mixed on-device wake gate + cloud ASR streaming controller.

Pipeline (strictly gated):
  1. Energy gate (in board audio loop) drops silence before any model or network work.
  2. During a candidate utterance a lightweight local SenseVoice probe checks a
     short trailing window for the wake word anywhere in the sentence.  Nothing
     is uploaded before the local wake check succeeds.
  3. Voiced blocks are kept in a rolling local buffer (silence skipped, bounded
     by the cloud API's max duration/size).  When the wake word is finally
     detected -- even mid-sentence after a long preamble -- the whole buffered
     voiced audio is retroactively queued to the provider's ASR endpoint.
  4. While a session is active, only voiced speech segments are uploaded; pure
     silence creates zero uploads even if the user never says "结束".
  5. If the active LLM provider has no compatible ASR capability, or cloud ASR
     fails, the same controller/board falls back to the local SenseVoice model.
"""
from __future__ import annotations

import io
import os
import re
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import httpx

SAMPLE_RATE = 16000
BYTES_PER_SEC = SAMPLE_RATE * 2  # 16-bit mono PCM
WAKE_RE = re.compile(r"加特林(?:机枪)?")

ROOT = Path(__file__).resolve().parent.parent


class CloudASRError(RuntimeError):
    """Cloud ASR request failed or returned an unreadable response."""


@dataclass
class CloudASRPlan:
    provider: str
    protocol: str  # "deepseek_asr" | "openai_audio"
    endpoint: str
    model: str
    api_key: str
    label: str
    timeout_s: float = 20.0
    chunk_s: float = 12.0
    prewake_max_s: float = 110.0
    probe_window_s: float = 1.6
    probe_interval_s: float = 0.45
    end_pause_ms: int = 350

    def summary(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "protocol": self.protocol,
            "endpoint": self.endpoint,
            "model": self.model,
            "label": self.label,
        }


# 内置服务商预设的 ASR 能力表。只有明确提供兼容接口的服务商才走云端；
# 其余（Moonshot / Qwen 兼容通道 / Zhipu 等）自动回退本地 SenseVoice。
PROVIDER_ASR_CAPS: dict[str, dict[str, str]] = {
    "deepseek": {
        "protocol": "deepseek_asr",
        "path": "/tools/asr",
        "model": "",
        "label": "DeepSeek ASR",
    },
    "openai": {
        "protocol": "openai_audio",
        "path": "/audio/transcriptions",
        "model": "gpt-4o-mini-transcribe",
        "label": "OpenAI Audio Transcriptions",
    },
    "siliconflow": {
        "protocol": "openai_audio",
        "path": "/audio/transcriptions",
        "model": "FunAudioLLM/SenseVoiceSmall",
        "label": "SiliconFlow SenseVoice",
    },
}

PROVIDER_NO_ASR: dict[str, str] = {
    "moonshot": "Moonshot/Kimi 暂无公开语音转文字接口",
    "qwen": "Qwen/DashScope 兼容通道不提供 /audio/transcriptions（且未单独配置 ASR）",
    "zhipu": "Zhipu GLM 暂无公开语音转文字接口",
}


def _as_bool(value: Any, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in ("0", "false", "no", "off", "disabled", "local")


def _env_file_value(name: str) -> str:
    """Read a key from os.environ, then project .env.local / .env (no shell needed)."""
    v = os.environ.get(name)
    if v is not None and str(v).strip():
        return str(v).strip()
    for fname in (".env.local", ".env"):
        p = ROOT / fname
        if not p.exists():
            continue
        try:
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                m = re.match(
                    r"\s*(?:export\s+)?" + re.escape(name) + r"\s*=\s*[\"']?([^\"'#\s]+)",
                    line,
                )
                if m:
                    return m.group(1).strip()
        except Exception:
            continue
    return ""


def _infer_provider(cfg: dict[str, Any]) -> str:
    provider = str(cfg.get("provider") or "").strip().lower()
    base = str(cfg.get("api_base_url") or cfg.get("base_url") or "").lower()
    if not provider:
        if "api.deepseek.com" in base:
            return "deepseek"
        if "api.openai.com" in base:
            return "openai"
        if "siliconflow" in base:
            return "siliconflow"
        if "dashscope" in base:
            return "qwen"
        if "moonshot" in base:
            return "moonshot"
        if "bigmodel.cn" in base:
            return "zhipu"
    return provider or "deepseek"


def provider_asr_capability(provider: str) -> dict[str, str] | None:
    """Return the provider's built-in cloud ASR capability, or None if unsupported."""
    return PROVIDER_ASR_CAPS.get(str(provider or "").strip().lower())


def cloud_asr_status(cfg: dict[str, Any], api_key: str = "") -> dict[str, Any]:
    """Human-readable/diagnostic resolution used by board/UI/tests."""
    mode = str(cfg.get("asr_mode") or _env_file_value("SKYDIVE_ASR_MODE") or "auto").strip().lower()
    provider = _infer_provider(cfg)
    explicit_url = str(cfg.get("asr_url") or _env_file_value("SKYDIVE_ASR_URL") or "").strip()
    if mode in ("local", "off", "disabled", "false", "0"):
        return {"enabled": False, "provider": provider, "supported": False,
                "reason": "asr_mode=local，使用本地 SenseVoice"}
    if explicit_url:
        key = str(cfg.get("asr_token") or _env_file_value("SKYDIVE_ASR_TOKEN") or api_key or "").strip()
        if not key:
            return {"enabled": False, "provider": provider, "supported": False,
                    "reason": "已配置云端 ASR 地址但缺少 Key，回退本地 SenseVoice"}
        model = str(cfg.get("asr_model") or _env_file_value("SKYDIVE_ASR_MODEL") or
                    "FunAudioLLM/SenseVoiceSmall").strip()
        return {"enabled": True, "provider": provider, "supported": True,
                "reason": "使用显式配置的云端 ASR 接口", "protocol": "openai_audio",
                "endpoint": explicit_url, "model": model, "label": "自定义云端 ASR"}
    cap = provider_asr_capability(provider)
    if cap is None:
        reason = PROVIDER_NO_ASR.get(provider, f"服务商 {provider} 未声明兼容的云端 ASR 能力")
        return {"enabled": False, "provider": provider, "supported": False,
                "reason": reason + "，自动回退本地 SenseVoice"}
    key = str(api_key or cfg.get("api_key") or "").strip()
    if not key:
        return {"enabled": False, "provider": provider, "supported": False,
                "reason": "缺少当前服务商 API Key，回退本地 SenseVoice"}
    base = str(cfg.get("api_base_url") or cfg.get("base_url") or "").rstrip("/")
    if not base:
        base = {
            "deepseek": "https://api.deepseek.com/v1",
            "openai": "https://api.openai.com/v1",
            "siliconflow": "https://api.siliconflow.cn/v1",
        }.get(provider, "")
    if not base:
        return {"enabled": False, "provider": provider, "supported": False,
                "reason": "缺少服务商 Base URL，回退本地 SenseVoice"}
    endpoint = base + cap["path"]
    model = str(cfg.get("asr_model") or cap["model"]).strip()
    return {
        "enabled": True,
        "provider": provider,
        "supported": True,
        "reason": f"{cap['label']} 可用，采用本地唤醒 + 云端转写",
        "protocol": cap["protocol"],
        "endpoint": endpoint,
        "model": model,
        "label": cap["label"],
    }


def resolve_cloud_asr(cfg: dict[str, Any], api_key: str = "") -> CloudASRPlan | None:
    st = cloud_asr_status(cfg, api_key)
    if not st.get("enabled"):
        return None
    base = str(cfg.get("api_base_url") or cfg.get("base_url") or "").rstrip("/")
    if st.get("endpoint"):
        endpoint = str(st["endpoint"])
        protocol = str(st.get("protocol") or "openai_audio")
        model = str(st.get("model") or "")
        label = str(st.get("label") or "Cloud ASR")
    elif base:
        cap = provider_asr_capability(st["provider"]) or {}
        endpoint = base + cap.get("path", "")
        protocol = str(st.get("protocol") or cap.get("protocol") or "openai_audio")
        model = str(st.get("model") or cap.get("model") or "")
        label = str(st.get("label") or cap.get("label") or "Cloud ASR")
    else:
        return None
    key = str(api_key or cfg.get("api_key") or _env_file_value("SKYDIVE_ASR_TOKEN") or "").strip()
    if not key:
        return None
    return CloudASRPlan(
        provider=str(st.get("provider") or _infer_provider(cfg)),
        protocol=protocol,
        endpoint=endpoint,
        model=model,
        api_key=key,
        label=label,
        timeout_s=float(cfg.get("cloud_asr_timeout_s", 20.0)),
        chunk_s=float(cfg.get("cloud_asr_chunk_s", 12.0)),
        prewake_max_s=float(cfg.get("cloud_asr_prewake_max_s", 110.0)),
        probe_window_s=float(cfg.get("cloud_asr_probe_window_s", 1.6)),
        probe_interval_s=float(cfg.get("cloud_asr_probe_interval_s", 0.45)),
        end_pause_ms=int(cfg.get("cloud_asr_end_pause_ms", 350)),
    )


def pcm16_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def _extract_text(data: Any) -> str:
    if isinstance(data, str):
        return data.strip()
    if not isinstance(data, dict):
        return ""
    for key in ("text", "transcript", "result", "content"):
        v = data.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            nested = _extract_text(v)
            if nested:
                return nested
    # Some OpenAI-compatible gateways return {"data": {"text": ...}}
    inner = data.get("data")
    if isinstance(inner, (dict, list, str)):
        return _extract_text(inner)
    if isinstance(data.get("segments"), list):
        return "".join(str(seg.get("text") or "") for seg in data["segments"] if isinstance(seg, dict)).strip()
    return ""


class CloudASRClient:
    """Minimal HTTP client for DeepSeek ASR and OpenAI-compatible transcription."""

    def __init__(self, plan: CloudASRPlan, *, transport: httpx.BaseTransport | None = None):
        self.plan = plan
        self.calls: list[dict[str, Any]] = []
        self._http = httpx.Client(timeout=plan.timeout_s, transport=transport)

    def transcribe(self, pcm: bytes, sample_rate: int = SAMPLE_RATE) -> str:
        if not pcm:
            return ""
        wav = pcm16_wav(pcm, sample_rate)
        headers = {"Authorization": f"Bearer {self.plan.api_key}"}
        files = {"file": ("speech.wav", wav, "audio/wav")}
        data: dict[str, str] = {}
        if self.plan.protocol == "openai_audio":
            if self.plan.model:
                data["model"] = self.plan.model
        self.calls.append({"bytes": len(pcm), "ts": time.time(), "protocol": self.plan.protocol})
        try:
            if data:
                resp = self._http.post(self.plan.endpoint, headers=headers, files=files, data=data)
            else:
                resp = self._http.post(self.plan.endpoint, headers=headers, files=files)
        except httpx.HTTPError as exc:
            raise CloudASRError(f"云端 ASR 网络错误：{exc}") from exc
        if resp.status_code in (401, 403):
            raise CloudASRError(f"云端 ASR 鉴权失败（HTTP {resp.status_code}）")
        if resp.status_code == 404:
            raise CloudASRError(f"云端 ASR 接口不存在（HTTP 404）：{self.plan.endpoint}")
        if resp.status_code >= 400:
            body = resp.text[:240].replace("\n", " ")
            raise CloudASRError(f"云端 ASR 返回 HTTP {resp.status_code}: {body}")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise CloudASRError(f"云端 ASR 响应不是合法 JSON：{exc}") from exc
        text = _extract_text(payload)
        if not text:
            raise CloudASRError("云端 ASR 返回空文本或无法解析的结果")
        return text

    def close(self) -> None:
        try:
            self._http.close()
        except Exception:
            pass


class _Job:
    def __init__(self, jid: int, meta: dict[str, Any], raw_pcm: bytes):
        self.jid = jid
        self.meta = dict(meta)
        self.raw_pcm = bytearray(raw_pcm)
        self.parts: list[tuple[int, str]] = []
        self.next_seq = 0
        self.pending = 0
        self.finished = False
        self.error = ""
        self.upload_chunks = 0
        self.upload_bytes = 0
        self.t0 = time.time()
        self.finalized = False


class HybridASRController:
    """Strictly wake-gated cloud ASR with local rolling buffer and fallback."""

    def __init__(
        self,
        plan: CloudASRPlan,
        local_asr: Any,
        local_lock: threading.Lock | None = None,
        *,
        on_final: Callable[[str, dict[str, Any]], None] | None = None,
        on_partial: Callable[[str], None] | None = None,
        on_log: Callable[[str], None] | None = None,
        on_wake: Callable[[dict[str, Any]], None] | None = None,
        on_upload: Callable[[dict[str, Any]], None] | None = None,
        is_session_active: Callable[[], bool] | None = None,
        client: CloudASRClient | None = None,
    ):
        self.plan = plan
        self.local_asr = local_asr
        self.local_lock = local_lock or threading.Lock()
        self.on_final = on_final
        self.on_partial = on_partial
        self.on_log = on_log
        self.on_wake = on_wake
        self.on_upload = on_upload
        self.is_session_active = is_session_active or (lambda: False)
        self.client = client or CloudASRClient(plan)
        self._owns_client = client is None

        self._lock = threading.RLock()
        self._gen = 0
        self._prewake = bytearray()
        self._active = bytearray()
        self._wake_pending = False
        self._probe_busy = False
        self._last_probe_total = -1
        self._quiet_ms = 0
        self._in_speech = False
        self._flushed_since_speech = True
        self._pause_probe_pending = False
        self._job_seq = 0
        self._current_job: _Job | None = None
        self.stats = {
            "cloud_uploads": 0,
            "cloud_bytes": 0,
            "cloud_chunks": 0,
            "wake_hits": 0,
            "fallback_local": 0,
            "prewake_dropped_bytes": 0,
            "probe_calls": 0,
            "skipped_silence_ms": 0,
        }
        self._max_prewake_bytes = max(1, int(plan.prewake_max_s * BYTES_PER_SEC))
        self._chunk_bytes = max(1600, int(plan.chunk_s * BYTES_PER_SEC))
        self._window_bytes = max(1600, int(plan.probe_window_s * BYTES_PER_SEC))
        self._min_probe_bytes = int(0.30 * BYTES_PER_SEC)
        self._probe_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hybrid-wake")
        self._cloud_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hybrid-cloud")

    # ---- helpers ---------------------------------------------------------
    def _log(self, msg: str) -> None:
        if self.on_log:
            try:
                self.on_log(msg)
            except Exception:
                pass

    def _active_session_locked(self) -> bool:
        try:
            return bool(self.is_session_active())
        except Exception:
            return False

    @staticmethod
    def _low_energy_cut_index(pcm: bytes, target_bytes: int, search_bytes: int = 9600) -> int:
        """Choose a cut near target where the 30 ms frame RMS is lowest (avoid splitting a syllable)."""
        n = len(pcm)
        if n <= target_bytes:
            return n
        frame = 960  # 30 ms
        lo = max(frame, target_bytes - min(search_bytes, max(frame, target_bytes // 4)))
        hi = min(n - frame, target_bytes + min(search_bytes, max(frame, target_bytes // 4)))
        lo = (lo // frame) * frame
        hi = max(lo + frame, (hi // frame) * frame)
        best_i = min(target_bytes, n)
        best_e = None
        for i in range(lo, hi + 1, frame):
            chunk = pcm[i:i + frame]
            if len(chunk) < frame:
                break
            # int16 RMS approximated by bytes sum of squared samples without numpy
            try:
                vals = memoryview(chunk).cast("h")
                e = sum(int(v) * int(v) for v in vals)
            except Exception:
                e = sum(abs(b - 128) for b in chunk)
            if best_e is None or e < best_e:
                best_e = e
                best_i = i
        # keep sample alignment
        best_i -= best_i % 2
        return max(2, min(n, best_i))

    def _trim_prewake_locked(self) -> None:
        if len(self._prewake) > self._max_prewake_bytes:
            drop = len(self._prewake) - self._max_prewake_bytes
            drop -= drop % 2
            if drop > 0:
                del self._prewake[:drop]
                self.stats["prewake_dropped_bytes"] += drop
                self._last_probe_total = -1

    def _new_job_locked(self, meta: dict[str, Any], raw_pcm: bytes) -> _Job:
        self._job_seq += 1
        job = _Job(self._job_seq, meta, raw_pcm)
        self._current_job = job
        return job

    def _pop_chunks_locked(self, max_n: int = 3) -> list[tuple[_Job, bytes, int, bool]]:
        """Pop up to max_n ready chunks for the current active buffer (chunks only, no finish yet)."""
        out: list[tuple[_Job, bytes, int, bool]] = []
        while len(out) < max_n and len(self._active) >= self._chunk_bytes + 2400:
            job = self._current_job
            if job is None:
                return out
            cut = self._low_energy_cut_index(bytes(self._active), self._chunk_bytes)
            chunk = bytes(self._active[:cut])
            del self._active[:cut]
            seq = job.next_seq
            job.next_seq += 1
            out.append((job, chunk, seq, False))
        return out

    def _take_final_seq_locked(self, job: _Job) -> int:
        seq = job.next_seq
        job.next_seq += 1
        return seq

    def _schedule_chunk(self, job: _Job, chunk: bytes, seq: int, is_last: bool, gen: int) -> None:
        if chunk:
            with self._lock:
                job.pending += 1
                job.upload_chunks += 1
                job.upload_bytes += len(chunk)
                self.stats["cloud_chunks"] += 1
        else:
            with self._lock:
                job.pending += 1
        try:
            self._cloud_exec.submit(self._run_chunk, job, chunk, seq, is_last, gen)
        except Exception as exc:
            with self._lock:
                job.pending -= 1
                job.error = f"云端 ASR 线程提交失败：{exc}"
                if job.finished and job.pending <= 0:
                    pass
            self._maybe_finalize(job, gen)

    def _run_chunk(self, job: _Job, chunk: bytes, seq: int, is_last: bool, gen: int) -> None:
        if chunk:
            with self._lock:
                if gen != self._gen:
                    job.pending -= 1
                    return
                already_failed = bool(job.error)
            t0 = time.time()
            try:
                if already_failed:
                    raise CloudASRError(job.error)
                text = self.client.transcribe(chunk)
                with self._lock:
                    job.parts.append((seq, text or ""))
                    self.stats["cloud_uploads"] += 1
                    self.stats["cloud_bytes"] += len(chunk)
                    job.pending -= 1
                    if is_last:
                        job.finished = True
                if self.on_upload:
                    try:
                        self.on_upload({"job_id": job.jid, "chunks": job.upload_chunks,
                                        "bytes": job.upload_bytes, "ms": (time.time() - t0) * 1000})
                    except Exception:
                        pass
                if self.on_partial and not is_last:
                    try:
                        self.on_partial("".join(t for _, t in sorted(job.parts)))
                    except Exception:
                        pass
            except CloudASRError as exc:
                with self._lock:
                    job.error = str(exc)
                    job.pending -= 1
                    if is_last:
                        job.finished = True
            except Exception as exc:  # defensive: never kill executor thread
                with self._lock:
                    job.error = f"云端 ASR 异常：{exc}"
                    job.pending -= 1
                    if is_last:
                        job.finished = True
        else:
            with self._lock:
                job.pending -= 1
                if is_last:
                    job.finished = True
        self._maybe_finalize(job, gen)

    def _maybe_finalize(self, job: _Job, gen: int) -> None:
        with self._lock:
            if job is self._current_job:
                return
            if not job.finished or job.pending > 0 or job.finalized:
                return
            job.finalized = True
            if gen != self._gen:
                return
        self._finalize_job(job, gen)

    def _finalize_job(self, job: _Job, gen: int) -> None:
        with self._lock:
            text = "".join(t for _, t in sorted(job.parts) if t).strip()
            err = job.error
        source = "cloud"
        if err or not text:
            # Local fallback: the local model is already loaded for the wake gate.
            try:
                with self.local_lock:
                    local_text = str(self.local_asr._transcribe_sync(bytes(job.raw_pcm), SAMPLE_RATE) or "").strip()
                with self._lock:
                    self.stats["fallback_local"] += 1
                if local_text:
                    text = local_text
                source = "local_fallback"
                self._log(f"云端 ASR 失败，已自动回退本地 SenseVoice（{err or '空结果'}）")
            except Exception as exc:
                self._log(f"云端 ASR 与本地回退均失败：{err or '空结果'}；本地：{exc}")
                with self._lock:
                    self.stats["fallback_local"] += 1
                if self.on_final:
                    try:
                        self.on_final("", {**job.meta, "source": "failed",
                                           "error": err, "latency_ms": (time.time() - job.t0) * 1000})
                    except Exception:
                        pass
                return
        latency_ms = (time.time() - job.t0) * 1000
        meta = {**job.meta, "source": source, "chunks": job.upload_chunks,
                "bytes": job.upload_bytes, "latency_ms": latency_ms, "error": err}
        wake_triggered = bool(job.meta.get("wake_triggered"))
        self._log(
            f"ASR完成：source={source} 文本={text[:60]!r} 云端块={job.upload_chunks} "
            f"有声={job.upload_bytes / BYTES_PER_SEC:.2f}s 端到端={latency_ms:.0f}ms"
        )
        if self.on_final:
            try:
                self.on_final(text, meta)
            except Exception as exc:
                self._log(f"路由 ASR 结果失败：{exc}")
        # After routing: wake-triggered job normally opens a session.  If it
        # closed (or routing ignored it), clear pending flags so the next
        # silence/standby cycle starts clean.
        with self._lock:
            if gen == self._gen:
                if wake_triggered:
                    self._wake_pending = False
                if not self._active_session_locked():
                    self._active.clear()
                    self._wake_pending = False
                    self._flushed_since_speech = True

    # ---- local wake probe ------------------------------------------------
    def _should_probe_locked(self) -> bool:
        if self._probe_busy or self._wake_pending or self._active_session_locked():
            return False
        if len(self._prewake) < self._min_probe_bytes:
            return False
        if self._last_probe_total >= 0:
            need_new = int(max(0.12, self.plan.probe_interval_s - 0.05) * BYTES_PER_SEC)
            if len(self._prewake) - self._last_probe_total < need_new:
                return False
        return True

    def _submit_probe_locked(self, gen: int, force: bool = False) -> None:
        if self._probe_busy or self._wake_pending or self._active_session_locked():
            return
        if len(self._prewake) < (self._min_probe_bytes if not force else int(0.18 * BYTES_PER_SEC)):
            return
        self._probe_busy = True
        total = len(self._prewake)
        start = max(0, total - self._window_bytes)
        snapshot = bytes(self._prewake[start:total])
        self._last_probe_total = total
        self.stats["probe_calls"] += 1
        try:
            self._probe_exec.submit(self._run_probe, snapshot, gen)
        except Exception:
            self._probe_busy = False

    def _run_probe(self, snapshot: bytes, gen: int) -> None:
        matched = False
        probe_text = ""
        try:
            with self.local_lock:
                probe_text = str(self.local_asr._transcribe_sync(snapshot, SAMPLE_RATE) or "").strip()
            matched = bool(WAKE_RE.search(probe_text))
        except Exception as exc:
            self._log(f"本地唤醒检测失败（忽略）：{exc}")
        chunks: list[tuple[_Job, bytes, int, bool]] = []
        final_chunk = b""
        final_seq = -1
        job_to_final: _Job | None = None
        wake_actions = False
        while True:
            with self._lock:
                if gen != self._gen:
                    self._probe_busy = False
                    return
                self._probe_busy = False
                now_active = self._active_session_locked()
                if matched and not self._wake_pending and not now_active:
                    # Retroactive wake: move the entire local rolling voiced buffer
                    # (including the preamble before the wake word) into the active upload buffer.
                    self._active = bytearray(self._prewake)
                    self._prewake.clear()
                    self._last_probe_total = -1
                    self._pause_probe_pending = False
                    self._wake_pending = True
                    self.stats["wake_hits"] += 1
                    job = self._new_job_locked({
                        "wake_triggered": True,
                        "wake_probe_text": probe_text,
                        "started_at": time.time(),
                    }, bytes(self._active))
                    chunk_plan = self._pop_chunks_locked(max_n=8)
                    chunks = chunk_plan
                    paused = (not self._in_speech) or self._quiet_ms >= self.plan.end_pause_ms
                    if paused:
                        final_chunk = bytes(self._active)
                        self._active.clear()
                        job_to_final = job
                        final_seq = self._take_final_seq_locked(job)
                        self._current_job = None
                        self._flushed_since_speech = True
                    wake_actions = True
                    break
                if not matched and not self._wake_pending and not now_active:
                    # If feed_silence asked for a final probe while this one was busy,
                    # check the newest tail now so a word at the end is never missed.
                    if self._pause_probe_pending:
                        self._pause_probe_pending = False
                        if len(self._prewake) > self._last_probe_total:
                            self._submit_probe_locked(gen, force=True)
                break
        if wake_actions:
            total_buffered = sum(len(c) for _, c, _, _ in chunks) + len(final_chunk)
            self._log(f"本地唤醒命中（「{probe_text[:40]}」）→ 追溯上传本地缓冲 {total_buffered} 字节")
            if self.on_wake:
                try:
                    self.on_wake({"probe_text": probe_text, "quiet_ms": self._quiet_ms})
                except Exception:
                    pass
        for job, chunk, seq, _ in chunks:
            self._schedule_chunk(job, chunk, seq, False, gen)
        if job_to_final is not None:
            with self._lock:
                job_to_final.finished = True
            self._schedule_chunk(job_to_final, final_chunk, final_seq, True, gen)

    # ---- public feed API --------------------------------------------------
    def feed_voiced(self, pcm: bytes) -> None:
        if not pcm:
            return
        chunks: list[tuple[_Job, bytes, int, bool]] = []
        probe_gen = None
        with self._lock:
            gen = self._gen
            active_session = self._active_session_locked()
            self._in_speech = True
            self._quiet_ms = 0
            if active_session and self._wake_pending and self._current_job is None:
                self._wake_pending = False
            if active_session or self._wake_pending:
                self._flushed_since_speech = False
                if not active_session and self._wake_pending and not self._active:
                    # Should be rare (cleared after wake job); keep wake armed.
                    pass
                if self._current_job is None:
                    self._new_job_locked({"wake_triggered": False, "started_at": time.time()}, b"")
                job = self._current_job
                if job is not None:
                    job.raw_pcm.extend(pcm)
                self._active.extend(pcm)
                chunks = self._pop_chunks_locked(max_n=1)
            else:
                self._flushed_since_speech = False
                self._prewake.extend(pcm)
                self._trim_prewake_locked()
                if self._should_probe_locked():
                    self._submit_probe_locked(gen)
                    probe_gen = gen
        for job, chunk, seq, _ in chunks:
            self._schedule_chunk(job, chunk, seq, False, gen)
        _ = probe_gen

    def feed_silence(self, ms: int = 30) -> None:
        """Must be called only while the energy gate is active, for non-loud blocks."""
        chunks: list[tuple[_Job, bytes, int, bool]] = []
        job_to_final: _Job | None = None
        final_seq = -1
        final_chunk = b""
        probe_pending = False
        with self._lock:
            gen = self._gen
            self._quiet_ms += int(ms)
            self.stats["skipped_silence_ms"] += int(ms)
            if self._quiet_ms < self.plan.end_pause_ms or self._flushed_since_speech:
                return
            active_session = self._active_session_locked()
            if active_session or self._wake_pending:
                job = self._current_job
                if job is not None:
                    chunks = self._pop_chunks_locked(max_n=2)
                    final_chunk = bytes(self._active)
                    self._active.clear()
                    self._flushed_since_speech = True
                    self._in_speech = False
                    self._current_job = None
                    job_to_final = job
                    final_seq = self._take_final_seq_locked(job)
            else:
                self._in_speech = False
                if not self._probe_busy and len(self._prewake) > self._last_probe_total:
                    self._submit_probe_locked(gen, force=True)
                    self._flushed_since_speech = True
                elif self._probe_busy:
                    self._pause_probe_pending = True
                    self._flushed_since_speech = True
                else:
                    self._flushed_since_speech = True
                    probe_pending = True
        for job, chunk, seq, _ in chunks:
            self._schedule_chunk(job, chunk, seq, False, gen)
        if job_to_final is not None:
            with self._lock:
                job_to_final.finished = True
            self._schedule_chunk(job_to_final, final_chunk, final_seq, True, gen)
        _ = probe_pending

    def flush(self) -> None:
        """Force-finish any in-flight active segment (e.g. app pause/stop)."""
        self.feed_silence(ms=self.plan.end_pause_ms + 1000)

    def reset(self) -> None:
        """Drop all local buffers and ignore in-flight results (hotkey off / pause / device switch)."""
        with self._lock:
            self._gen += 1
            self._prewake.clear()
            self._active.clear()
            self._wake_pending = False
            self._probe_busy = False
            self._last_probe_total = -1
            self._quiet_ms = 0
            self._in_speech = False
            self._flushed_since_speech = True
            self._pause_probe_pending = False
            self._current_job = None

    def close(self) -> None:
        try:
            self.reset()
        except Exception:
            pass
        try:
            self._probe_exec.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        try:
            self._cloud_exec.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        if self._owns_client:
            try:
                self.client.close()
            except Exception:
                pass
