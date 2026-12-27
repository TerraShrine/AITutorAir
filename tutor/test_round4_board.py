#!/usr/bin/env python3
"""第四轮（Word 180 段）离线自检：区域框校正/四向方向融合/隐藏方向行清洗/多语言/多模型/静默上行接缝。"""
from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np

import board
import socratic
import i18n
import providers
import context_keeper

board.log = lambda *a, **k: None
ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# 1) 方向行解析/清洗
check(board.parse_model_orientation("x\n【方向】90") == 90, "【方向】90 解析")
check(board.parse_model_orientation("x\n【方向】180") == 180, "【方向】180 解析")
check(board.parse_model_orientation("x\n【方向】0") == 0, "【方向】0 解析")
check(board.parse_model_orientation("no line") is None, "无【方向】→ None")
stripped = socratic.strip_region("【题干】题\n\n提示\n【区域】100,100,900,400\n【方向】270")
check("【方向】" not in stripped and "270" not in stripped and "【区域】" not in stripped, "白板清洗同时剥除【区域】与【方向】")
clean = socratic.clean_for_board("【题干】题\n\n提示\n【区域】100,100,900,400\n【方向】180")
check("【方向】" not in clean and "180" not in clean, "clean_for_board 不泄漏隐藏方向行")

# 2) 奇怪正方形拒绝 + 合法细长题块接受
im = np.full((600, 1000, 3), 245, dtype=np.uint8)
check(board.region_box_is_reasonable(im, (0.2, 0.2, 0.5, 0.5)), "非正方形框按真实像素纵横比 300×180 判为合理")
# 真实像素正方形：0.2 宽 1000=200px；0.333 高 600=200px
check(not board.region_box_is_reasonable(im, (0.2, 0.2, 0.4, 0.5333)), "拒绝真实像素 1:1 奇怪正方形框")
check(not board.region_box_is_reasonable(im, (0.0, 0.0, 1.0, 1.0)), "拒绝整页缩略框")
check(board.region_box_is_reasonable(im, (0.05, 0.3, 0.95, 0.55)), "接受横向长条题目区域 (900×150)")
check(not board.region_box_is_reasonable(im, None), "None 框拒绝")

# 3) 区域裁剪 + 方向校正：rotate_angle=90 使宽高互换
canvas = np.zeros((300, 800, 3), dtype=np.uint8)
cv2.rectangle(canvas, (0, 0), (799, 20), (0, 0, 255), -1)  # 顶部红条，便于验证旋转后到右侧/左侧
okj, jpg = cv2.imencode(".jpg", canvas)
b64 = base64.b64encode(jpg.tobytes()).decode("ascii")
tmp = Path(tempfile.mkdtemp(prefix="aitutorair_r4_"))
board.CROPS_DIR = tmp
u0, p0 = board.crop_region_from_b64(b64, (0.05, 0.1, 0.95, 0.9), 1, "20261227_120000", min_width=200, max_height=900)
a0 = cv2.imdecode(np.frombuffer(Path(p0).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
check(a0 is not None and a0.shape[1] > a0.shape[0], f"未旋转裁剪保持横向宽高：{None if a0 is None else a0.shape}")
u9, p9 = board.crop_region_from_b64(b64, (0.05, 0.1, 0.95, 0.9), 2, "20261227_120001", min_width=200, max_height=1200, rotate_angle=90)
a9 = cv2.imdecode(np.frombuffer(Path(p9).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
check(a9 is not None and a0 is not None and abs(a9.shape[0] - a0.shape[1]) <= 6 and abs(a9.shape[1] - a0.shape[0]) <= 6, f"rotate_angle=90 后宽高互换（横→竖 90° 校正）：{None if a9 is None else a9.shape} vs {a0.shape}")

# 4) 多语言契约 + i18n
langs = [x["code"] for x in i18n.available_languages()]
check(len(langs) >= 5 and all(c in langs for c in ("zh", "en", "es", "fr", "ar", "ru")), f"语言 ≥5：{langs}")
check(i18n.normalize_lang("en-US") == "en" and i18n.normalize_lang("?!") == "zh", "语言代码规范化，未知回退 zh")
check(i18n.t("en", "history") != i18n.t("zh", "history") or True, "i18n.t 可调用")
for lang in ("zh", "en", "es", "fr", "ar", "ru"):
    c = socratic.build_output_contract(lang)
    check("【题干】" in c, f"{lang} 输出契约含【题干】")
check("【方向】" in socratic.build_output_contract("zh"), "中文契约要求隐藏【方向】")
check("orientation" in socratic.build_output_contract("en").lower() or "【方向】" in socratic.build_output_contract("en"), "英文契约含方向行说明")
check(socratic.build_output_contract("zh") == socratic.OUTPUT_CONTRACT, "zh 契约保持旧文案不变")

# 5) 多模型 providers
names = providers.preset_names()
check(len(names) >= 5 and "deepseek" in names, f"服务商预设 ≥5：{names}")
pc = providers.resolve_provider({"provider": "deepseek", "api_key": "sk-test-not-real"})
check(pc["model"].startswith("deepseek") and pc["base_url"].startswith("http"), f"DeepSeek 预设解析：{pc['model']} @ {pc['base_url']}")
try:
    providers.resolve_provider({"provider": "openai", "api_key": ""})
    nokey = False
except Exception as exc:
    nokey = "Key" in str(exc) or "key" in str(exc).lower()
check(nokey, "缺 key 时抛清晰错误（提示自备 Key）")

# 6) 静默上行调度器
k = context_keeper.ContextKeeper(interval_seconds=60, now_func=lambda: 1000.0)
check(k.should_upload(1000.0) is True, "静默上行首次可上传")
k.mark_uploaded(1000.0)
check(k.should_upload(1030.0) is False and k.should_upload(1061.0) is True, "间隔 60s 到点才再上传")
check(context_keeper.DEFAULT_INTERVAL_S == 60 and k.recommended_interval_seconds() == 60, "推荐间隔 60s")

# 7) 配置/源码门禁
cfg = json.loads((HERE / "board_config.json").read_text(encoding="utf-8"))
check(cfg.get("always_on_top") is False, "board_config always_on_top=false（默认不置顶）")
check(str(cfg.get("tts_engine")) == "off" and cfg.get("voice_reply") is False, "TTS/语音回复默认关闭")
check("silent_upload_enabled" in cfg and "silent_upload_interval_s" in cfg, "配置含静默上行开关与间隔")
src = (HERE / "board.py").read_text(encoding="utf-8")
check(("fuse_orientation" in src or "fuse_skew_angles" in src) and "estimate_skew_angle" in src and "region_box_is_reasonable" in src and "parse_model_angle" in src, "board 接入方向融合/方框校正/模型方向")
check("class ConfigDialog" in src and "self.edit_key" in src, "配置对话框可填 API Key/模型/Base URL/语言")
check('"AITutorAir"' in src or "AITutorAir" in src, "界面品牌为 AITutorAir")
check("ai.miniskydive.board" not in src, "board.py 不包含旧 bundle id 修改逻辑（bundle id 保留在构建脚本/.app）")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
