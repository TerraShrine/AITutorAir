#!/usr/bin/env python3
"""第四轮整改自检：矮顶栏 + 中缝内联设置篮 + 五阶段状态流 + 静默上行 + AITutorAir 品牌。

覆盖：
- 语音输出默认彻底关闭（TTS 不加载、不合成、不播报；麦克风/ASR/唤醒保留）；
- 五阶段状态流只按真实事件推进，不假动画；
- 离线 GUI 冒烟：AITutorAir 标题、顶栏 ≤40px、无“设置”按钮/菜单、4 个内联 checkbox、
  默认不置顶、白板高度占比 ≥50%、五阶段顺序/名称、快捷键、静默上行与语言/模型可读；
- 配置写入不落真实 Key；互动图开关过滤。
"""
from __future__ import annotations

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

board.log = lambda *a, **k: None
ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# ---------- 1) 音频输出默认彻底关闭（TTS 不加载、不合成、不播报；输入/ASR 保留） ----------
check(board.DEFAULT_CONFIG.get("voice_reply") is False, "DEFAULT_CONFIG 默认 voice_reply=False（无语音回复）")
check(str(board.DEFAULT_CONFIG.get("tts_engine", "")).lower() == "off", "DEFAULT_CONFIG 默认 tts_engine=off（不加载本地 TTS、不调 say）")
check(board.DEFAULT_CONFIG.get("always_on_top") is False, "DEFAULT 默认 always_on_top=False（默认不窗口置顶）")
bcfg = board.load_config()
check(bcfg.get("voice_reply") is False and str(bcfg.get("tts_engine", "")).lower() == "off",
      f"board_config.json 落盘也是关闭：voice_reply={bcfg.get('voice_reply')} tts_engine={bcfg.get('tts_engine')}")
check(bcfg.get("always_on_top") is False, f"board_config.json 默认不置顶：always_on_top={bcfg.get('always_on_top')}")
check(bcfg.get("silent_upload_enabled") is False, "board_config.json 默认静默上行关闭")
check(bcfg.get("app_name") == "AITutorAir", f"品牌名 AITutorAir：{bcfg.get('app_name')}")

cfg = dict(board.DEFAULT_CONFIG)
cfg.update({"session_enabled": False, "api_key": "test", "api_base_url": "https://api.deepseek.com/v1",
            "voice_reply": False, "tts_engine": "off"})
eng = board.BoardEngine(cfg, enable_idle=False)


class _CountSolver:
    def __init__(self):
        self.calls = []

    def submit(self, fn, *a, **k):
        self.calls.append((fn, a, k))


cs = _CountSolver()
eng.solver = cs
check(eng._voice_reply_enabled() is False, "默认配置下 _voice_reply_enabled() 为 False（总开关关闭）")
check(eng._local_tts_wanted() is False, "默认配置下 _local_tts_wanted() 为 False（不加载/不用本地 TTS）")
eng._speak_text("这是一段不该被播报的讲解")
eng._voice_reply_job("第18题", "先设切点再写斜率")
check(len(cs.calls) == 0, f"关闭时 _speak_text/_voice_reply_job 直接短路，不排队合成/播报（submits={len(cs.calls)}）")
cfg_on = dict(cfg); cfg_on["voice_reply"] = True; cfg_on["tts_engine"] = "off"
eng2 = board.BoardEngine(cfg_on, enable_idle=False)
check(eng2._voice_reply_enabled() is False, "voice_reply=True 但 tts_engine=off 仍视为关闭（双保险）")
cfg_on2 = dict(cfg); cfg_on2["voice_reply"] = True; cfg_on2["tts_engine"] = "say"
eng3 = board.BoardEngine(cfg_on2, enable_idle=False)
check(eng3._voice_reply_enabled() is True, "只有显式 voice_reply=True 且 tts_engine!=off 才恢复语音输出开关（可逆配置）")
eng.shutdown(); eng2.shutdown(); eng3.shutdown()

# 麦克风/ASR/唤醒输入链路保留（不随音频输出一起删）
src = (HERE / "board.py").read_text(encoding="utf-8")
for needle in ("def _final_asr_job", "def _maybe_partial_asr", "wake_words", "end_words", '"audio": True'):
    check(needle in src, f"语音输入/ASR/唤醒链路保留：{needle}")
check("def _voice_reply_enabled" in src and 'if not self._voice_reply_enabled():\n            return' in src,
      "音频输出总开关在每个播报入口都有短路")

# ---------- 2) 五阶段状态流：只按真实事件推进，不假动画 ----------
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv[:1])
import ui_stageflow

flow = ui_stageflow.StageFlow()
flow.resize(160, 100)  # 中缝窄列（纵向）
check([s[1] for s in flow.STAGES] == ["接收", "转换", "处理", "下发", "执行"],
      f"五阶段固定顺序：{[s[1] for s in flow.STAGES]}")
check(flow.current == "idle" and flow.done == set(), "初始 idle，不高亮任何阶段")
seq = [("receive", set()), ("convert", {"receive"}), ("process", {"receive", "convert"}),
       ("downlink", {"receive", "convert", "process"}),
       ("execute", {"receive", "convert", "process", "downlink"})]
for st, want_done in seq:
    flow.set_stage(st, "测试")
    check(flow.current == st and flow.done == want_done, f"set_stage({st}) → current={flow.current}, done={sorted(flow.done)}")
    check(flow._anim.isActive(), f"阶段 {st} 期间仅驱动当前阶段流动小点（计时器运行）")
    pm = flow.grab()
    check(not pm.isNull() and pm.width() >= 150, f"StageFlow {st} 矢量绘制成功（{pm.width()}x{pm.height()}）")
flow.set_stage("idle")
check(flow.current == "idle" and flow.done == set() and not flow._anim.isActive(), "idle 清空完成态并停止动画")
check("真实事件驱动" in flow.toolTip() and "静默" in flow.toolTip(), "状态流 tooltip 说明五阶段、真实事件驱动与静默上行")

# 引擎 _stage() 只做事件发射（真实事件源）
events = []
cfg_stage = dict(cfg)
eng4 = board.BoardEngine(cfg_stage, callbacks={"stage": lambda stage, detail="": events.append((stage, detail))}, enable_idle=False)
eng4._stage("receive", "麦克风正在收音")
eng4._stage("convert", "本地语音转文字")
eng4._stage("process", "调用云端 LLM")
eng4._stage("downlink", "LLM 结论下发")
eng4._emit("stage", stage="execute", detail="渲染交互页面")
check([e[0] for e in events] == ["receive", "convert", "process", "downlink", "execute"],
      f"引擎 stage 回调按五阶段顺序发出：{[e[0] for e in events]}")
eng4.shutdown()

# 真实事件源挂钩：源码中五个阶段分别由 ASR/请求/答案/白板事件触发
order_markers = [
    ('_stage("receive"', "收到声音/加特林唤醒 → 接收"),
    ('_stage("convert"', "语音转文字 → 转换"),
    ('_stage("process"', "ask_async 上传云端 LLM → 处理"),
    ('_stage("downlink"', "answer_done 下传 → 下发"),
    ('if st == "execute"', "白板收到最终解答开始绘制 → 执行（r11 起由 _on_stage 统一分派）"),
]
for marker, desc in order_markers:
    check(marker in src, f"事件挂钩：{desc}（{marker}）")

# ---------- 3) 离线 GUI 冒烟：矮顶栏 + 中缝设置篮 + 白板占比 ----------
tmp = Path(tempfile.mkdtemp(prefix="ai_toura_r3_"))
dump = tmp / "gui_dump.json"
env = dict(os.environ)
env.update({"QT_QPA_PLATFORM": "offscreen", "AI_FUZHU_NO_ENGINE": "1", "AI_FUZHU_SMOKE_MS": "3200",
            "AI_FUZHU_GUI_DUMP": str(dump), "AI_FUZHU_WIN_SIZE": "1000x1068"})
ran = False
last_err = ""
for _attempt in range(2):
    try:
        if dump.exists():
            dump.unlink()
        proc = subprocess.run([sys.executable, str(HERE / "board.py")], env=env, capture_output=True, text=True, timeout=90)
        ran = dump.exists()
        if ran:
            break
        last_err = f"rc={proc.returncode} dump={dump.exists()} tail={(proc.stderr or proc.stdout or '')[-300:]}"
    except Exception as exc:
        last_err = f"{type(exc).__name__}: {exc}"
if not ran:
    print("gui smoke debug:", last_err)
check(ran, "离线 GUI 冒烟：新版窗口可启动并自动退出")
if ran:
    info = json.loads(dump.read_text(encoding="utf-8"))
    check(info.get("title") == "AITutorAir" and info.get("app_name") == "AITutorAir",
          f"窗口/品牌名 AITutorAir：title={info.get('title')} app_name={info.get('app_name')}")
    check(info.get("stages") == ["接收", "转换", "处理", "下发", "执行"], f"五阶段状态流：{info.get('stages')}")
    check(info.get("stage_order") == ["receive", "convert", "process", "downlink", "execute"],
          f"阶段顺序：{info.get('stage_order')}")
    check(info.get("stage") == "idle" and info.get("stage_done") == [], "初始状态流 idle")
    hdr = info.get("header_height", -1)
    check(isinstance(hdr, int) and 0 < hdr <= 40, f"顶部矮栏高度 ≤40px：{hdr}")
    check(info.get("settings_button_present") is False, "不再有“设置”按钮/下拉菜单（btn_more/settings_menu 已移除）")
    checks = info.get("inline_checkboxes", [])
    check(info.get("inline_checkbox_count") == 3, f"中缝内联 checkbox 共 3 个（无语音回复）：{len(checks)}")
    check([c[0] for c in checks] == ["互动图", "唤醒词", "窗口置顶"],
          f"三个内联 checkbox 顺序/文案：{[c[0] for c in checks]}")
    by_name = {c[0]: c[1] for c in checks}
    check(by_name.get("窗口置顶") is False, "默认不勾选“窗口置顶”")
    check(all(c[0] != "语音回复" for c in checks), "主界面不再出现“语音回复”选项（按 Word 38/56/73/80–81 段）")
    check(info.get("always_on_top") is False and info.get("always_on_top_flag") is False,
          f"运行时也不置顶：cfg={info.get('always_on_top')} flag={info.get('always_on_top_flag')}")
    check(info.get("header_status_visible") is False, "顶栏只留极简品牌/必要信息，不再重复“待命中（未唤醒）”（Word 第 90 段）")
    rv_vis = info.get("rail_visibility", {})
    check(info.get("rail_scroll_max") == 0 and bool(rv_vis) and all(rv_vis.values()),
          f"默认 1000×1068 中缝无需滚动即可见：scroll_max={info.get('rail_scroll_max')} vis={rv_vis}")
    check(info.get("rail_inner_size", [999, 999])[0] <= info.get("rail_viewport", [0, 0])[0] + 1,
          f"中缝无横向裁切：inner={info.get('rail_inner_size')} viewport={info.get('rail_viewport')}")
    check(info.get("stageflow_height", 0) >= 160 and info.get("stageflow_row_h", 0) >= 24.0,
          f"状态机行高/尺寸足够显露连线：h={info.get('stageflow_height')} row_h={info.get('stageflow_row_h')}")
    check(info.get("stage_silent", {}).get("view") == "关",
          f"状态机卡片内直接显示静默上行 60s/关：{info.get('stage_silent')}")
    ratio = info.get("whiteboard_height_ratio", 0)
    check(isinstance(ratio, float) and ratio >= 0.5, f"白板高度占比 ≥50%：{ratio}")
    sh = info.get("shortcuts", [])
    check("Space" in sh and "H" in sh and "Ctrl+," in sh and "Ctrl+M" in sh, f"快捷键齐全：{sh}")
    check(info.get("audio_reply_enabled") is False and info.get("tts_engine") == "off" and info.get("voice_reply") is False,
          f"GUI 引擎音频输出关闭：enabled={info.get('audio_reply_enabled')} tts={info.get('tts_engine')} voice={info.get('voice_reply')}")
    silent = info.get("silent_upload", {})
    check(silent.get("enabled") is False and silent.get("interval_s") == 60,
          f"静默上行默认关闭、间隔 60s：{silent}")
    check(info.get("language") == "zh" and info.get("model") == "deepseek-flash",
          f"语言/模型可读：language={info.get('language')} model={info.get('model')}")
    check(info.get("region_badge") == "等待识别" and info.get("region_has_pixmap") is False, "右侧题图初始占位“等待识别”")
    check(info.get("caption_left") == "摄像头" and info.get("caption_right") == "识别出的题干区域", "左视频（摄像头）+ 右题干区域 双栏标题")
    check(info.get("panel_title") == "解题思路", "下方为解题思路白板区")
    check(info.get("video_size", [0, 0])[0] > 200 and info.get("region_size", [0, 0])[0] >= 280,
          f"左视频/右题图尺寸合理：video={info.get('video_size')} region={info.get('region_size')}")
    png = dump.with_suffix(".png")
    check(png.exists() and png.stat().st_size > 5000, f"新版离线截图已生成：{png}")
    # 旧“待机中”白板不再推送
    check("待机中" not in json.dumps(info, ensure_ascii=False), "新版白板不推旧“待机中”")
    # 右栏只放大显示“题目区域”：_update_region 优先 region_crop，缺 region_crop 才退回 crop
    usrc = src[src.find("def _update_region"):src.find("def _refresh_region_view")]
    check("rc = str(info.get(\"region_crop\")" in usrc and "src = rc or cp" in usrc, "_update_region 优先用只含本题的 region_crop 放大显示")

# ---------- 4) 配置写入：不落真实 Key，普通字段可读写 ----------
tmp_cfg = tmp / "board_config.json"
orig_cfg_path = board.BOARD_CONFIG_PATH
board.BOARD_CONFIG_PATH = tmp_cfg
try:
    eng5 = board.BoardEngine(dict(board.DEFAULT_CONFIG), enable_idle=False)
    eng5.apply_settings({"model": "deepseek-flash", "api_base_url": "https://api.deepseek.com/v1",
                        "language": "en", "silent_upload_enabled": True, "silent_upload_interval_s": 45},
                       api_key="")
    saved = json.loads(tmp_cfg.read_text(encoding="utf-8"))
    check(saved.get("model") == "deepseek-flash" and saved.get("language") == "en", "配置可写：模型/语言落盘")
    check(saved.get("silent_upload_enabled") is True and saved.get("silent_upload_interval_s") == 45,
          "静默上行开关/间隔可写")
    check("api_key" not in saved and "DEEPSEEK_API_KEY" not in json.dumps(saved), "board_config.json 不落真实 Key")
    check(eng5.model == "deepseek-flash" and eng5.api_url.endswith("/chat/completions"), "apply_settings 立即刷新运行时模型/端点")
    eng5.shutdown()
finally:
    board.BOARD_CONFIG_PATH = orig_cfg_path

# ---------- 5) 互动图开关过滤（只去 widget 块，保留提示正文） ----------
sample = "先看看对称轴。\n```widget\n{\"type\":\"graph\"}\n```\n再试一次。"
check(board.filter_widget_blocks(sample, True) == sample, "互动图开：原样保留 widget")
f = board.filter_widget_blocks(sample, False)
check("widget" not in f and "先看看对称轴" in f and "再试一次" in f, f"互动图关：只去 widget 块，正文保留：{f!r}")

# ---------- 6) 无固定模板：提示词不再强制【提示】【停顿】【口播】与 K/L ----------
checks_region = src[src.find("def _solve_fast"):src.find("def _solve_fast") + 30000]
positive = [ln for ln in checks_region.splitlines() if any(k in ln for k in ("【口播】", "【停顿】", "【提示】"))
            and not any(n in ln for n in ("不要", "禁", "不得", "禁止"))]
check(not positive, f"_solve_fast 提示词不再要求固定【口播】【停顿】【提示】标签（正面指令 0 条，实际 {len(positive)}）")
check("不要写【提示】【停顿】【口播】【诊断】" in checks_region, "_solve_fast 明确禁止固定标签")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
