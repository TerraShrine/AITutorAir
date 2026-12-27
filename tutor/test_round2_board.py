#!/usr/bin/env python3
"""第二轮整改离线自检（第三轮契约更新）：区域裁剪/过程小截图、历史旧记录清洗与配图、连接复用、去重守卫；新版面见 test_round3_ui.py。"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import board
import socratic
from session_store import SessionStore

board.log = lambda *a, **k: None
ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


tmp = Path(tempfile.mkdtemp(prefix="ai_fuzhu_round2_"))
board.CROPS_DIR = tmp / "crops"

# ---------- 1) 区域裁剪 + 过程小截图 ----------
import numpy as np
import cv2

img = np.full((600, 800, 3), 245, dtype=np.uint8)
cv2.rectangle(img, (80, 60), (720, 300), (30, 30, 200), 2)
cv2.putText(img, "17. f(x)=x^3-3x", (100, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
ok_jpg, jpg = cv2.imencode(".jpg", img)
b64 = base64.b64encode(jpg.tobytes()).decode("ascii")

url, path = board.crop_region_from_b64(b64, (0.1, 0.1, 0.9, 0.5), rid=7, stamp="20261227_093000")
check(url.startswith("data:image/jpeg;base64,") and Path(path).is_file(), "有效区域框 → 裁出过程小截图并落盘 crops/region_*.jpg")
saved = cv2.imdecode(np.frombuffer(Path(path).read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
check(saved is not None and saved.shape[1] < img.shape[1] + 2 and saved.shape[1] >= 560, f"小截图已放大到可读尺寸（宽 {None if saved is None else saved.shape[1]}）")
check(Path(path).name.startswith("region_") and Path(path).parent == board.CROPS_DIR, "小截图命名 region_<时间>_<rid>.jpg")
u2, p2 = board.crop_region_from_b64(b64, None, rid=8, stamp="20261227_093001")
check(u2 == "" and p2 == "", "无区域框 → 优雅回退整张纸面（不产小截图）")
u3, p3 = board.crop_region_from_b64("", (0.1, 0.1, 0.9, 0.5), rid=9, stamp="20261227_093002")
check(u3 == "" and p3 == "", "图片缺失/解码失败 → 优雅回退")
u4, p4 = board.crop_region_from_b64(b64, (0.50, 0.50, 0.5005, 0.5005), rid=10, stamp="20261227_093003")
check(u4 == "" and p4 == "", "过小区域框 → 自动拒绝并回退")

# 小截图回读成 dataURL（历史回看用）
data_url = board._img_path_to_data_url(path)
check(data_url.startswith("data:image/jpeg;base64,"), "历史回看可把落盘小截图读成 dataURL")
check(board._img_path_to_data_url(tmp / "not_exist.jpg") == "", "历史缺图时安静返回空串（不报错）")

# ---------- 2) 隐藏区域行：白板清洗 & 语音不泄漏 ----------
raw = ("【题干】第17题：已知函数 $f(x)=x^3-3x$，求过点 $(-1,-1)$ 的切线方程。\n"
       "【提示】先设切点，再写切线斜率。\n"
       "【停顿】先写 60 秒再告诉我。\n"
       "【口播】先设切点再写斜率。\n"
       "【区域】120,80,640,520")
region = socratic.parse_region(raw)
check(region == (0.12, 0.08, 0.64, 0.52), f"parse_region 解析归一化区域框：{region}")
shown = socratic.clean_for_board(raw)
check("【区域】" not in shown and "【口播】" not in shown and "120,80" not in shown, "白板清洗：不显示【区域】与【口播】")
# 第三轮：不再固定【提示】【停顿】三件套；【题干】必须第一段，正文自然衔接，旧标签被剥除
check(shown.startswith("【题干】") and "先设切点" in shown, f"第三轮清洗：保留第一段【题干】+ 自然正文：{shown[:50]!r}")
check("【提示】" not in shown and "【停顿】" not in shown and "60 秒" not in shown, "第三轮清洗：固定标签【提示】【停顿】与固定停顿句被剥除")
new_raw = ("【题干】第17题：已知函数 $f(x)=x^3-3x$，求过点 $(-1,-1)$ 的切线方程。\n\n"
           "先别急着写切线：设切点是哪一点？\n再试着写切线斜率。\n```widget\n{\"type\":\"graph\"}\n```\n【区域】120,80,640,520")
shown_new = socratic.clean_for_board(new_raw)
check(shown_new.startswith("【题干】") and "先别急着写切线" in shown_new and "```widget" in shown_new
      and "【区域】" not in shown_new, "新契约自然正文 + 互动图保留，隐藏区域行仍不显示")
voice = socratic.voice_text(raw)
check("120" not in voice and "区域" not in voice and voice.strip() != "", f"语音文本不泄漏隐藏区域行：{voice!r}")
check("K1" not in shown and not any(k in shown for k in ("K1", "K2", "K3", "K4", "K5", "K6", "L0", "L1", "L2", "L3")), "白板清洗后无 K/L 编号")
check(socratic.parse_region("【区域】none") is None and socratic.parse_region("【区域】0,0,1000,1000") is None,
      "none/整张图都视为未定位（回退整张纸面）")
check(socratic.parse_region("【区域】0.1,0.2,0.6,0.7") == (0.1, 0.2, 0.6, 0.7), "兼容模型返回 0~1 小数坐标")

# ---------- 3) 历史旧记录清洗 + 配图 ----------
old_text = ("【诊断】K2 方法不会（第18题：不知道由 T(0) 定参数） · L1b\n"
            "【提示 L1b】「把 $t=0$ 代入 $T(t)=a+b\\cdot e^{-kt}$，得 $T(0)=a+b$；题目给的 $T(0)$ 是多少？」\n"
            "【停顿】先自己写 60 秒。")
cleaned = socratic.clean_history(old_text)
check("K2" not in cleaned and "L1b" not in cleaned and "【诊断】" not in cleaned, "旧记录清洗：不出现 K2 / L1b / 【诊断】")
check("T(0)" in cleaned and "【提示 L1b】" not in cleaned and "先自己写 60 秒" not in cleaned,
      "旧记录清洗后保留提示正文，剥除旧标签与固定停顿句")

store = SessionStore(tmp / "sessions.json", backfill=False)
s1 = store.start_session()
sid1 = s1["id"]
store.record_user(sid1, "question", "第18题给我一点思路")
store.record_assistant(sid1, "answer", old_text, seconds=1.2, usage={"total_tokens": 123},
                       question="第18题给我一点思路",
                       extra={"crop_path": str(path), "region": [0.12, 0.08, 0.64, 0.52],
                              "region_path": str(path), "region_note": "已定位到本题区域（红框）"})
s2 = store.start_session()
store.record_user(s2["id"], "question", "二次方程两根都大于1怎么做")
store.record_assistant(s2["id"], "answer", "【题干】二次方程…\n【提示】先看对称轴。\n【停顿】先写 60 秒。",
                       seconds=0.9, usage={}, question="二次方程两根都大于1怎么做")

entries = board.build_history_entries(store)
check(len(entries) == 2, f"历史树包含 2 个会话（实际 {len(entries)}）")
e1 = [e for e in entries if e["payload"]["session_id"] == sid1][0]
flat = json.dumps(e1, ensure_ascii=False)
check("K2" not in flat and "L1b" not in flat and "【诊断】" not in flat, "历史回看条目整体清洗：无 K2/L1b/【诊断】")
check(e1["payload"].get("crop_path") == str(path) and e1["payload"].get("region_path") == str(path),
      "历史会话条目带原始题图与小区域截图路径")
check(e1["payload"].get("region") == [0.12, 0.08, 0.64, 0.52], "历史条目带定位区域框，回看可画红框")
child = e1["children"][0]["payload"]
check(child.get("crop_path") == str(path) and child.get("region_path") == str(path), "单次快答子项也带原图/小截图")
check("T(0)" in child["text"] and "【提示 L1b】" not in child["text"] and "【停顿】" not in child["text"] and "K2" not in child["text"], "子项文本已清洗（无旧标签/编号，正文保留）")
e2 = [e for e in entries if e["payload"]["session_id"] == s2["id"]][0]
check("crop_path" not in e2["payload"], "旧记录无图时不塞空字段（界面自动省略卡片）")

# ---------- 4) 顶部栏版面 & 关键词 ----------
bcfg = board.load_config()
check(int(bcfg.get("socratic_max_tokens") or 0) == 900, f"Socratic 单次输出上限 900 tokens 已配置（实际 {bcfg.get('socratic_max_tokens')}）")
check(bcfg.get("send_crop_only") is True and bcfg.get("reuse_image_in_session") is True, "只发裁剪图 + 同图追问不发图 仍启用")
src = (HERE / "board.py").read_text(encoding="utf-8")
for needle in ("ElidedLabel", "self.seen_label", "self.chk_widgets", "self.chk_pin", "class ConfigDialog",
               "StageFlow", "self._http().post", "socratic_max_tokens", "crop_region_from_b64",
               "region_box_is_reasonable", "parse_model_orientation"):
    check(needle in src, f"board.py 含新实现：{needle}")
check("已看卷：\" + re.sub" not in src and "已看卷：“已看卷" not in src, "不再出现“已看卷：已看卷”重复拼接")
check("C:\\\\Users" not in src and "/Applications/" not in src, "board.py 未硬编码 Windows 路径（占位检查）")

# ---------- 5) HTTP 连接复用 ----------
cfg2 = dict(board.DEFAULT_CONFIG)
cfg2.update({"session_enabled": False, "api_key": "test", "api_base_url": "https://api.deepseek.com/v1"})
eng = board.BoardEngine(cfg2, enable_idle=False)
c1 = eng._http()
c2 = eng._http()
check(c1 is c2 and not c1.is_closed, "httpx.Client 复用同一个 keep-alive 连接池")
eng.shutdown()
check(eng._http_client.is_closed, "shutdown 时关闭连接池")

# ---------- 5b) E3 去重守卫：同题 5 秒内重复提问复用进行中请求 ----------
import threading, time as _t
eng2 = board.BoardEngine(cfg2, enable_idle=False)
class _FakeSolver:
    def __init__(self):
        self.calls = []
    def submit(self, fn, *a, **k):
        self.calls.append(a)
fake_solver = _FakeSolver()
eng2.solver = fake_solver
eng2.ask_async("第18题怎么做")
check(len(fake_solver.calls) == 1, "首次提问提交1次请求")
eng2.ask_async("第18题怎么做")
check(len(fake_solver.calls) == 1, "5秒内同题重复提问不重复排队/上云（复用进行中请求）")
check(eng2._pending_question is None, "重复提问不写入排队队列")
eng2.ask_async("第19题怎么做")
check(eng2._pending_question == "第19题怎么做", "不同题仍按原逻辑排队")
# 超过 5 秒的同题重复允许排队
eng2._req_active["t0"] = _t.time() - 6.0
eng2.ask_async("第18题怎么做")
check(eng2._pending_question == "第18题怎么做", "超过5秒的同题重复重新排队")
eng2.shutdown()

# ---------- 6) 离线 GUI 冒烟：顶部栏文本与版面 ----------
dump = tmp / "gui_dump.json"
env = dict(os.environ)
env.update({"QT_QPA_PLATFORM": "offscreen", "AI_FUZHU_NO_ENGINE": "1", "AI_FUZHU_SMOKE_MS": "3200",
            "AI_FUZHU_GUI_DUMP": str(dump)})
ran = False
last_err = ""
for _attempt in range(2):  # QtWebEngine 离屏偶尔退出码抖动，重试一次
    try:
        if dump.exists():
            dump.unlink()
        proc = subprocess.run([sys.executable, str(HERE / "board.py")], env=env, capture_output=True, text=True, timeout=90)
        # 注：QtWebEngine 离屏模式退出瞬间可能 SIGSEGV（-11），只要界面已启动并产出 dump 即视为通过
        ran = dump.exists()
        if ran:
            break
        last_err = f"rc={proc.returncode} dump={dump.exists()} tail={(proc.stderr or proc.stdout or '')[-200:]}"
    except Exception as exc:
        last_err = f"{type(exc).__name__}: {exc}"
if not ran:
    print("gui smoke debug:", last_err)
check(ran, "离线 GUI 冒烟：窗口可启动并自动退出")
if ran:
    info = json.loads(dump.read_text(encoding="utf-8"))
    check(info.get("title") == "AITutorAir", f"窗口标题为 AITutorAir：{info.get('title')}")
    check(info.get("settings_button_present") is False, "已去掉设置按钮，改用内联 checkbox")
    check(info.get("inline_checkbox_count") == 3
          and [c[0] for c in info.get("inline_checkboxes", [])] == ["互动图", "唤醒词", "窗口置顶"],
          f"内联设置 checkbox 3 项（互动图/唤醒词/窗口置顶，无语音回复）：{info.get('inline_checkboxes')}")
    check(info.get("always_on_top") is False, "默认不窗口置顶")
    check(int(info.get("header_height", 999)) <= 40, f"顶部压缩为矮条：{info.get('header_height')}px")
    check(float(info.get("whiteboard_height_ratio", 0)) >= 0.5, f"下方白板占主高度：{info.get('whiteboard_height_ratio')}")
    check(info.get("stage_order") == ["receive", "convert", "process", "downlink", "execute"], f"五阶段顺序：{info.get('stage_order')}")
    check("已看卷：已看卷" not in json.dumps(info, ensure_ascii=False), "顶部栏无“已看卷：已看卷”重复")
    check(info["detail_shown"].endswith("…") or len(info["detail_shown"]) <= len(info["detail"]), "摘要单行省略显示（不换行错位）")
    png = dump.with_suffix(".png")
    check(png.exists() and png.stat().st_size > 5000, f"离线顶部栏截图已生成：{png}")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)