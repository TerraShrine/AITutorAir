#!/usr/bin/env python3
"""第七轮真实 API 验收：4K 整张上传探测 + 超限自动回退分块 OCR + 去重拼接。

流程：
1. 自编 3840×2160 横排长题图（题号 + 3 行题干 + 2 个小问，纯合成，不含真实作业信息）；
2. 通过 ``vision_upload.extract_whole_or_tiles`` 先尝试整张；疑似尺寸 / 字节超限时
   自动回退分块 OCR 并 ``merge_tile_texts`` 拼接；
3. 记录整张 HTTP 状态 / 是否被拒 / 延迟、逐块原文、合并文本、关键词召回与顺序检查、
   整张与分块文本相似度；结果落盘 ``docs/验收记录_第7轮_分块OCR.json``（不含密钥 / 真实作业信息）。

成本控制：最多 1 次整张 + 4 个分块请求（tile_w=2400, tile_h=1400）。

运行（项目根目录）：
    .venv/bin/python tools/api_acceptance_round7_tiles.py

退出码：0 验收通过；1 断言失败 / 网络失败；2 未配置 API Key。
"""

from __future__ import annotations

import base64
import difflib
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TUTOR = ROOT / "tutor"
sys.path.insert(0, str(TUTOR))

import httpx  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import vision_upload as vu  # noqa: E402

REPORT_JSON = ROOT / "docs" / "验收记录_第7轮_分块OCR.json"
FONT_PATH = "/System/Library/Fonts/STHeiti Medium.ttc"

SYNTH_LINES = [
    "12. 已知二次函数 f(x)=x^2-2ax+3（a 为常数）。",
    "题干第二行：函数定义域为全体实数，图像过定点 (0, 3)。",
    "题干第三行：当 x 取区间端点时，函数值可比较大小。",
    "(1) 若 a=1，求 f(x) 在区间 [0,3] 上的最小值。",
    "(2) 若 f(x)>=0 恒成立，求实数 a 的取值范围。",
]
EXPECTED_KEYWORDS = ["12.", "x^2-2ax+3", "(1)", "最小值", "(2)", "取值范围"]

# 分块尺寸偏大以控制请求数：3840×2160 → 2×2 = 4 块
TILE_W = 2400
TILE_H = 1400
MAX_TOKENS = 800


# ---------------------------------------------------------------------------
# 配置与密钥（不打印、不落盘）
# ---------------------------------------------------------------------------


def load_api_key() -> str:
    key = os.environ.get("SKYDIVE_API_TOKEN") or os.environ.get("DEEPSEEK_API_KEY") or ""
    if key.strip():
        return key.strip()
    for name in (".env.local", ".env"):
        p = ROOT / name
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"\s*(?:export\s+)?(?:SKYDIVE_API_TOKEN|DEEPSEEK_API_KEY)\s*=\s*[\"']?([^\"'#\s]+)", line)
            if m:
                return m.group(1).strip()
    return ""


def load_config() -> tuple[str, str]:
    cfg = json.loads((ROOT / "tutor" / "board_config.json").read_text(encoding="utf-8"))
    model = os.environ.get("SKYDIVE_MODEL") or cfg.get("model") or "deepseek-flash"
    base = (os.environ.get("SKYDIVE_API_BASE_URL") or cfg.get("api_base_url")
            or "https://api.deepseek.com/v1").rstrip("/")
    return model, base


class ApiError(Exception):
    def __init__(self, status_code: int, body: str):
        super().__init__(f"HTTP {status_code}: {body[:160]}")
        self.status_code = status_code


# ---------------------------------------------------------------------------
# 合成题图
# ---------------------------------------------------------------------------


def make_synthetic() -> Image.Image:
    img = Image.new("RGB", (3840, 2160), "white")
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_PATH, 72) if os.path.exists(FONT_PATH) else ImageFont.load_default()
    y = 220
    for line in SYNTH_LINES:
        d.text((180, y), line, fill="black", font=font)
        y += 160
    return img


def image_to_b64(jpeg: bytes) -> str:
    return base64.b64encode(jpeg).decode("ascii")


# ---------------------------------------------------------------------------
# 文本检查
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    # 仅去空白并转小写；保留括号 / 等号等，避免 “(1)” 被压成数字 “1” 后错位匹配
    return re.sub(r"\s+", "", text or "").lower()


def check_text(text: str, keywords: list[str]) -> dict[str, Any]:
    flat = normalize(text)
    indices: list[int] = []
    missing: list[str] = []
    for kw in keywords:
        idx = flat.find(normalize(kw))
        if idx < 0:
            missing.append(kw)
        else:
            indices.append(idx)
    ordered = len(indices) == len(keywords) and indices == sorted(indices)
    recall = (len(keywords) - len(missing)) / len(keywords)
    return {"recall": round(recall, 3), "ordered": ordered, "missing": missing,
            "matched": len(keywords) - len(missing), "total": len(keywords)}


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return round(difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio(), 3)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def main() -> int:
    key = load_api_key()
    if not key:
        print("未找到 API Key（.env.local / 环境变量 SKYDIVE_API_TOKEN），跳过真实调用。")
        return 2
    model, base_url = load_config()
    api_url = base_url + "/chat/completions"

    pil_img = make_synthetic()
    arr = np.array(pil_img)
    bgr = arr[:, :, ::-1].copy()  # PIL RGB -> BGR

    call_log: list[dict[str, Any]] = []

    def client(jpeg: bytes, prompt: str) -> str:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": [
                {"type": "image_url",
                 "image_url": {"url": "data:image/jpeg;base64," + image_to_b64(jpeg)}},
                {"type": "text", "text": prompt},
            ]}],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        t0 = time.time()
        try:
            with httpx.Client(timeout=httpx.Timeout(40.0, connect=10.0)) as http:
                r = http.post(api_url, headers=headers, json=payload)
            latency = time.time() - t0
            if r.status_code != 200:
                raise ApiError(r.status_code, r.text[:200])
            data = r.json()
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            call_log.append({"status": r.status_code, "latency_s": round(latency, 3),
                             "ok": True, "error": None})
            return text
        except ApiError as exc:
            call_log.append({"status": exc.status_code, "latency_s": round(time.time() - t0, 3),
                             "ok": False, "error": str(exc)[:200]})
            raise
        except httpx.HTTPError as exc:
            call_log.append({"status": 0, "latency_s": round(time.time() - t0, 3),
                             "ok": False, "error": f"network: {str(exc)[:160]}"})
            raise

    ask = "请完整抄录图片中所有文字（题号、题干、小问），逐行输出，不要解释，不要给答案。"

    report: dict[str, Any] = {
        "round": 7,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": model,
        "api_base_url": base_url,
        "image": {"width": 3840, "height": 2160, "source": "synthetic",
                  "expected_keywords": EXPECTED_KEYWORDS},
        "plan": {},
        "whole_attempt": {},
        "tiled": {"triggered": None, "tile_count": 0, "tiles": [], "merged_text": ""},
        "checks": {},
        "request_count": 0,
        "network_error": None,
    }

    try:
        res = vu.extract_whole_or_tiles(
            bgr, ask, client,
            tile_w=TILE_W, tile_h=TILE_H, overlap=0.2,
        )
    except httpx.HTTPError as exc:
        report["network_error"] = f"网络失败：{str(exc)[:200]}"
        REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
        REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"网络失败，未伪造成功：{exc}")
        return 1
    except Exception as exc:  # 鉴权 / 业务错误等，原样记录
        report["network_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
        REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"调用失败：{report['network_error']}")
        return 1

    # 整张尝试 = 第 1 次请求
    whole_log = call_log[0] if call_log else {"status": None, "ok": False, "error": "未发起"}
    whole_accepted = bool(whole_log.get("ok"))
    err = whole_log.get("error") or ""
    if whole_log.get("status") == 413 or "size" in err.lower() or "dimension" in err.lower() or "413" in err:
        error_kind = "size_limit"
    elif whole_log.get("status") == 0:
        error_kind = "network"
    else:
        error_kind = "other" if err else None

    report["plan"] = {"mode": res["mode"], "reason": res["reason"]}
    report["whole_attempt"] = {
        "attempted": True,
        "accepted": whole_accepted,
        "http_status": whole_log.get("status"),
        "latency_s": whole_log.get("latency_s"),
        "error_kind": error_kind,
        "error": err or None,
        "text": res["text"] if res["mode"] == "whole" else "",
    }

    whole_text = res["text"] if res["mode"] == "whole" else ""

    # 分块结果：extract_whole_or_tiles 已在回退时跑过；整张成功时再跑一组分块做相似度对照
    if res["mode"] == "tiles":
        tiled_plan = {"tile_count": len(res["tiles"]), "overlap": res["meta"].get("overlap")}
        tile_texts = res["tile_texts"]
        merged = res["text"]
        report["tiled"]["triggered"] = "whole_rejected_or_threshold"
    else:
        tiled_plan = vu.plan_uploads(bgr, force_tiles=True, tile_w=TILE_W, tile_h=TILE_H, overlap=0.2)
        tile_texts = vu.ocr_tiles_with(client, tiled_plan["tiles"], ask)
        merged = vu.merge_tile_texts([t["text"] for t in tile_texts])
        report["tiled"]["triggered"] = "comparison_only"

    report["tiled"]["tile_count"] = len(tile_texts)
    report["tiled"]["tiles"] = [
        {"index": t["index"], "text": t["text"], "error": t["error"],
         "latency_s": call_log[i + 1].get("latency_s") if len(call_log) > i + 1 else None,
         "http_status": call_log[i + 1].get("status") if len(call_log) > i + 1 else None}
        for i, t in enumerate(tile_texts)
    ]
    report["tiled"]["merged_text"] = merged

    whole_check = check_text(whole_text, EXPECTED_KEYWORDS)
    tiled_check = check_text(merged, EXPECTED_KEYWORDS)
    report["checks"] = {
        "whole": whole_check,
        "tiled": tiled_check,
        "whole_vs_tiled_similarity": similarity(whole_text, merged),
    }
    report["request_count"] = len(call_log)

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"整张 accepted={whole_accepted} http={whole_log.get('status')} "
          f"latency={whole_log.get('latency_s')}s error_kind={error_kind}")
    print(f"分块 tile_count={report['tiled']['tile_count']} 触发={report['tiled']['triggered']}")
    print(f"整张检查: {whole_check}")
    print(f"分块检查: {tiled_check}")
    print(f"整张/分块相似度: {report['checks']['whole_vs_tiled_similarity']}")
    print(f"请求次数: {report['request_count']}；记录: {REPORT_JSON.relative_to(ROOT)}")

    passed = tiled_check["ordered"] and tiled_check["recall"] >= 0.8
    if whole_accepted:
        passed = passed and whole_check["ordered"] and whole_check["recall"] >= 0.8
    print("RESULT:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
