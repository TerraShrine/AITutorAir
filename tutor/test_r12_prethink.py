#!/usr/bin/env python3
"""r11 问题 3 离线自检：静默抓图 + 预思考缓存真命中、真复用、真加速（确定性延迟基准）。

不联网、不调真实 LLM：
- 纯逻辑：PrethinkCache 命中/未命中/TTL 过期/帧缓存/命中率统计；
- 引擎链路：待机期预抓帧 + 预思考入缓存 → 提问到来时命中缓存、复用待机帧、
  跳过冷抓图；未命中走冷路径；
- 延迟基准确定性：fake solver 固定耗时；时间用 time.monotonic() 记录；
  冷暖各跑 3 次取中位数，分解为：
    暖路径 t_ask→首提示（复用预思考思路）、t_ask→首 token；
    冷路径 t_ask→抓图完成、t_ask→首 token。

运行：
    QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tutor/test_r11_prethink.py
"""
from __future__ import annotations

import base64
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import board  # noqa: E402
import prethink_cache  # noqa: E402

results: list[tuple[str, bool, str]] = []

SOLVER_SLEEP_S = 0.120   # fake solver 固定耗时（冷暖一致，保证差异只来自抓图）
COLD_FRAME_SLEEP_S = 0.350  # 冷路径“等收音结束再抓图”的固定等待


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def _synthetic_jpeg_b64() -> str:
    img = np.full((240, 320, 3), 255, np.uint8)
    cv2.putText(img, "Q7 synthetic paper", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return base64.b64encode(buf.tobytes()).decode("ascii")


def test_cache_unit() -> None:
    pc = prethink_cache.PrethinkCache(ttl_s=60.0)
    pc.record_frame(_synthetic_jpeg_b64(), qid="7", sharp=0.9)
    fr = pc.latest_frame()
    check("待机帧缓存：最新帧已记录", fr is not None and fr["qid"] == "7", f"frame={fr is not None}")

    pc.prepare("第7题 求最小值", ideas=["配方讨论对称轴", "分区间讨论"], quick_hint="先配方",
               thought="对称轴", stuck="端点判断", frame_b64=_synthetic_jpeg_b64())
    hit = pc.match("第7题 接着讲")
    check("预思考命中：同题号复用已备思路", hit is not None and len(hit["ideas"]) == 2,
          f"ideas={hit and len(hit['ideas'])}")
    if hit:
        check("命中条目携带待机帧", bool(hit["frame_b64"]), "")

    miss = pc.match("第8题 另求位移")
    check("预思考未命中：新题号返回 None", miss is None, "")

    pc.mark_hit("第7题")
    st = pc.stats()
    check("命中率统计：命中计数正确", st["hits"] == 1 and st["hit_rate"] == 1.0, f"stats={st}")

    # TTL 过期
    old = prethink_cache.PrethinkCache(ttl_s=1.0)
    old.prepare("第9题", ideas=["x"])
    check("TTL 过期：超期条目不再命中", old.match("第9题", now=time.time() + 5.0) is None, "")

    # 帧缓存过期
    stale = prethink_cache.PrethinkCache()
    stale.record_frame(_synthetic_jpeg_b64())
    check("帧缓存：有效期内可取回", stale.latest_frame(max_age_s=30) is not None, "")
    check("帧缓存：超期返回 None", stale.latest_frame(now=time.time() + 60.0, max_age_s=30) is None, "")


def _median(values: list[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def test_engine_warm_cold() -> None:
    with tempfile.TemporaryDirectory(prefix="skydive_r11_prethink_") as td:
        base = Path(td)
        cfg = dict(board.DEFAULT_CONFIG)
        cfg.update({"session_enabled": True, "wake_mode": True, "voice_reply": False,
                    "session_synthesis_delay_s": 60.0, "background_tutor_enabled": False})
        eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
        eng.api_key = "test-key-offline"

        request_logs: list[dict] = []
        eng._write_request_log = lambda rec: request_logs.append(rec)  # type: ignore
        eng._submit_session_synthesis = lambda *a, **k: None  # type: ignore

        events: list[dict] = []

        def _emit(name: str, **kw) -> None:
            events.append({"ev": name, "t": time.monotonic(), **kw})

        eng.cb = {"answer_done": lambda **kw: _emit("answer_done", **kw),
                  "question": lambda **kw: _emit("question", **kw),
                  "prethink_cache": lambda **kw: _emit("prethink_cache", **kw)}

        synth = _synthetic_jpeg_b64()
        small = np.zeros((36, 64), np.uint8)

        # 冷抓图计数器（每轮清零）
        select_calls = {"n": 0, "frame_wait_ms": 0.0}

        def fake_select_frame():
            select_calls["n"] += 1
            w0 = time.monotonic()
            time.sleep(COLD_FRAME_SLEEP_S)
            select_calls["frame_wait_ms"] += (time.monotonic() - w0) * 1000.0
            return board.Frame(ts=time.time(), data=base64.b64decode(synth), sharp=0.9,
                               small=small, im=np.zeros((240, 320, 3), np.uint8))

        eng._request_fresh_frame = lambda timeout=1.4: True  # type: ignore
        eng._select_frame = fake_select_frame  # type: ignore

        def fake_fast(messages, question, meta=None):
            time.sleep(SOLVER_SLEEP_S)  # 固定模型耗时，冷暖一致
            return ("【题干】" + question + "\n\n### 思路\n离线自检假答案。",
                    {"prompt_tokens": 1, "completion_tokens": 1}, "")

        def fake_stream(messages, ag, t0):
            return ("【题干】" + messages[1]["content"][0]["text"] + "\n思路。",
                    {"prompt_tokens": 1, "completion_tokens": 1}, None, False, "")

        eng._solve_fast = fake_fast  # type: ignore
        eng._solve_streaming = fake_stream  # type: ignore

        def _arm_standby() -> None:
            eng.prethink.record_frame(synth, qid="7", sharp=0.9)
            eng.prethink.prepare("第7题", ideas=["配方讨论对称轴"], quick_hint="先配方",
                                 frame_b64=synth)

        def _run_case(question: str) -> dict:
            select_calls["n"] = 0
            select_calls["frame_wait_ms"] = 0.0
            events.clear()
            request_logs.clear()
            t_ask = time.monotonic()
            eng.ask_async(question)
            # 等待 answer_done
            for _ in range(300):
                if any(e["ev"] == "answer_done" for e in events):
                    break
                time.sleep(0.01)
            # 取最终结果日志（含 timing / frame_source）
            rec = next((r for r in request_logs if r.get("event") == "result"), {})
            pre = next((e for e in events if e["ev"] == "prethink_cache"), None)
            hint_ms = (pre["t"] - t_ask) * 1000.0 if pre else None
            timing = rec.get("timing") or {}
            return {
                "question": question,
                "hit": bool(pre and pre.get("hit")),
                "hint_ms": hint_ms,
                "frame_ms": float(timing.get("frame_s") or 0.0) * 1000.0,
                "first_ms": float(timing.get("first_s") or 0.0) * 1000.0,
                "frame_source": str(rec.get("frame_source") or ""),
                "select_calls": select_calls["n"],
                "frame_wait_ms": select_calls["frame_wait_ms"],
                "rec": rec,
            }

        # 热身：跑一次冷路径，把引擎线程/桥接初始化掉，避免首轮启动开销污染中位数
        _arm_standby()
        _run_case("热身题")

        # ---- 暖路径 3 次：命中缓存，复用待机帧 ----
        warm: list[dict] = []
        for _ in range(3):
            _arm_standby()
            warm.append(_run_case("第7题 求 f(x) 最小值"))

        # ---- 冷路径 3 次：新题号未命中，走冷抓图 ----
        cold: list[dict] = []
        for _ in range(3):
            cold.append(_run_case("第8题 物体匀速直线运动求位移"))

        # ---- 逐轮断言 ----
        for i, w in enumerate(warm):
            check(f"暖路径#{i}：prethink_cache hit=True 事件上屏", w["hit"],
                  f"hit={w['hit']} source={w['frame_source']}")
            check(f"暖路径#{i}：复用待机帧，select_frame 0 次", w["select_calls"] == 0,
                  f"select_calls={w['select_calls']}")
            check(f"暖路径#{i}：frame_source=standby_cache", w["frame_source"] == "standby_cache",
                  f"source={w['frame_source']}")
            check(f"暖路径#{i}：抓图等待 0ms", w["frame_wait_ms"] == 0.0,
                  f"wait={w['frame_wait_ms']:.1f}ms")

        for i, c in enumerate(cold):
            check(f"冷路径#{i}：未命中缓存", not c["hit"], f"hit={c['hit']}")
            check(f"冷路径#{i}：走冷抓图 select_frame", c["select_calls"] >= 1,
                  f"select_calls={c['select_calls']}")
            check(f"冷路径#{i}：frame_source=fresh_select", c["frame_source"] == "fresh_select",
                  f"source={c['frame_source']}")
            check(f"冷路径#{i}：承担固定 0.35s 抓图等待", c["frame_wait_ms"] >= 300.0,
                  f"wait={c['frame_wait_ms']:.1f}ms")

        # ---- 中位数汇总 ----
        warm_hint = _median([w["hint_ms"] for w in warm if w["hint_ms"] is not None])
        warm_first = _median([w["first_ms"] for w in warm])
        cold_frame = _median([c["frame_ms"] for c in cold])
        cold_first = _median([c["first_ms"] for c in cold])

        print("\n=== 确定性首响应延迟（中位数，离线假模型，monotonic，ms）===")
        print(f"暖路径  t_ask→首提示（复用预思考思路）: {warm_hint:.1f} ms")
        print(f"暖路径  t_ask→首 token:                {warm_first:.1f} ms")
        print(f"冷路径  t_ask→抓图完成:                {cold_frame:.1f} ms")
        print(f"冷路径  t_ask→首 token:                {cold_first:.1f} ms")
        print(f"首 token 提前量（冷 - 暖，中位数）:     {cold_first - warm_first:.1f} ms")

        check("暖路径首 token 明显早于冷路径首 token（≥200ms）",
              cold_first - warm_first >= 200.0,
              f"warm_first={warm_first:.1f}ms cold_first={cold_first:.1f}ms 提前={cold_first - warm_first:.1f}ms")
        # r11：把本次原始时序落盘，便于对外数据可追溯（不同负载下中位数会浮动）
        try:
            import json as _json, time as _time
            _ev = {
                "generated_at": _time.strftime("%Y-%m-%d %H:%M:%S"),
                "harness": "tutor/test_r11_prethink.py (offline, fake solver sleep 120 ms, cold capture 350 ms, median of 3)",
                "medians_ms": {
                    "warm_hint": round(warm_hint, 2), "warm_first_token": round(warm_first, 2),
                    "cold_capture_done": round(cold_frame, 2), "cold_first_token": round(cold_first, 2),
                    "first_token_lead": round(cold_first - warm_first, 2),
                },
                "warm_runs": [{"hint_ms": (round(w["hint_ms"], 2) if w["hint_ms"] is not None else None), "first_ms": round(w["first_ms"], 2),
                               "select_calls": w.get("select_calls")} for w in warm],
                "cold_runs": [{"frame_ms": round(c["frame_ms"], 2), "frame_wait_ms": round(c["frame_wait_ms"], 2),
                               "first_ms": round(c["first_ms"], 2), "select_calls": c.get("select_calls")} for c in cold],
                "note": "绝对首 token 含 worker 线程启动固定常数；机器负载不同，中位数会浮动（复跑常见 暖 0.3–1.0 s / 冷 0.66–1.43 s / 领先 0.28–0.46 s）。",
            }
            _out = Path(__file__).resolve().parents[1] / "docs" / "launch" / "evidence" / (Path(__file__).stem.split("_", 2)[1] + "_prethink_harness.json")
            _out.parent.mkdir(parents=True, exist_ok=True)
            _out.write_text(_json.dumps(_ev, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as _e:
            print("warn: evidence dump failed", _e)

        st = eng.prethink.stats()
        check("命中率统计：有命中且至少 1 未中", st["hits"] >= 1 and st["misses"] >= 1, f"stats={st}")

        # 日志/可观察字段：结果记录里带 frame_source 与 timing 分解
        warm_rec = next((w["rec"] for w in warm if w["rec"]), {})
        check("结果日志：暖路径记录 frame_source=standby_cache 与 timing 分解",
              warm_rec.get("frame_source") == "standby_cache" and "timing" in warm_rec,
              f"rec={ {k: warm_rec.get(k) for k in ('frame_source','timing')} }")


def main() -> int:
    test_cache_unit()
    test_engine_warm_cold()
    fails = [n for n, ok, _ in results if not ok]
    print("RESULT:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
