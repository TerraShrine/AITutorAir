#!/usr/bin/env python3
"""离线自检：热键唤醒模式、后台陪学观察与预思考注入（不联网、不写真实配置/记录）。"""
from __future__ import annotations
import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
import board
board.log = lambda *a, **k: None
import background_observer as bgo

ok = True


def check(cond: bool, msg: str) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        ok = False


# 1) 模型 JSON 容错解析
obj = bgo.parse_analysis('''```json
{"page_visible": true, "page_title": "数学卷", "focus_question": "第18题",
 "progress_note": "正在做18题", "questions": [
  {"id": "第18题", "status": "thinking", "scratch": "写了一半坐标", "thought": "想用余弦定理",
   "stuck": "角找不到", "quick_hint": "先标出已知边角", "angles": ["余弦定理", "建系向量"], "confidence": 0.8},
  {"id": "19.", "status": "no_idea", "scratch": "", "thought": "", "stuck": "没思路",
   "quick_hint": "", "angles": ["先画图"], "confidence": 0.5}]}
```''')
check(obj is not None and obj.get("page_visible") is True, "后台 JSON 解析：忽略代码块围栏")
check(len(obj["questions"]) == 2 and obj["questions"][0]["id"] == "18" and obj["questions"][1]["id"] == "19",
      "后台 JSON 解析：统一题号（第18题→18、19.→19）")
check(obj["questions"][0]["angles"] == ["余弦定理", "建系向量"], "后台 JSON 解析：保留多条预备思路")
bad = bgo.parse_analysis("不是JSON")
check(isinstance(bad, dict) and bad.get("parse_error") is True and bad.get("questions") == [],
      "后台 JSON 解析：坏输出安全返回空结果并标记 parse_error")

# 2) 学习进度追踪、停留、草稿变化、匹配/过期
with tempfile.TemporaryDirectory(prefix="skydive_bgo_") as td:
    tr = bgo.StudyTracker(Path(td) / "study.json", ttl_s=300, reset_absent_s=120)
    tr.observe(obj, now=1000.0)
    st = tr.status_text(now=1120.0)
    check("第18题" in st and "停留" in st and "草稿" in st and "已备2条思路" in st,
          "学习进度：状态摘要含题号/停留/草稿/思路数：" + st)
    hit = tr.match("第18题怎么做", now=1120.0)
    check(hit is not None and hit["id"] == "18" and abs(hit["dwell_s"] - 120.0) < 0.1,
          "预思考命中：按题号匹配且停留 120 秒")
    hit2 = tr.match("这题我卡住了，给点提示", now=1121.0)
    check(hit2 is not None and hit2["id"] == "18", "预思考命中：指代词「这题」命中当前 focus 题")
    hit3 = tr.match("第19题呢", now=1122.0)
    check(hit3 is not None and hit3["id"] == "19", "预思考命中：可命中同页其他题")
    block = tr.prompt_block("第18题怎么做", now=1123.0) or ""
    check("后台预思考" in block and "余弦定理" in block and "写了一半坐标" in block and "先标出已知边角" in block,
          "预思考注入块包含草稿/推测思路/卡点/首步提示/备用方法")
    check(tr.match("第18题怎么做", now=1000.0 + 301.0) is None, "预思考 TTL 到期后不再命中")

    # 草稿进展 → 行为预测
    tr2 = bgo.StudyTracker(Path(td) / "study2.json")
    tr2.observe({"page_visible": True, "focus_question": "18", "questions": [
        {"id": "18", "status": "no_idea", "scratch": "", "angles": ["画图"]}]}, now=2000.0)
    r = tr2.match("18", now=2030.0)
    check(r is not None and r["behavior"] == "no_idea", "行为预测：无草稿停留 30s → 可能完全没思路")
    tr2.observe({"page_visible": True, "focus_question": "18", "questions": [
        {"id": "18", "status": "writing", "scratch": "设了坐标", "angles": ["建系"]}]}, now=2040.0)
    r = tr2.match("18", now=2040.0)
    check(r is not None and r["behavior"] == "writing" and r["scratch_changes"] == 1,
          "行为预测：出现草稿变化 → writing，记录草稿变化次数")
    tr2.observe({"page_visible": True, "focus_question": "18", "questions": [
        {"id": "18", "status": "thinking", "scratch": "设了坐标", "angles": ["建系"]}]}, now=2090.0)
    r = tr2.match("18", now=2090.0)
    check(r is not None and r["behavior"] == "stuck", "行为预测：有草稿但 50s 无变化 → 可能卡住")

    # 页面移除与长间隔重置
    tr2.mark_page_absent(now=2100.0)
    check(tr2.status_text(now=2100.0) == "后台陪学：卷面暂离，等待回到镜头前", "页面移除：状态提示暂离")
    tr2.observe({"page_visible": True, "focus_question": "18", "questions": [
        {"id": "18", "status": "thinking", "scratch": "设了坐标", "angles": ["建系"]}]}, now=2400.0)
    r = tr2.match("18", now=2401.0)
    check(r is not None and r["dwell_s"] < 5.0, "长间隔后停留计时重置，不把离开时间算作做题时间")

    # 持久化：新实例能读回
    tr3 = bgo.StudyTracker(Path(td) / "study.json")
    r3 = tr3.match("第18题", now=1124.0)
    check(r3 is not None and r3["id"] == "18", "后台学习记录可持久化并跨实例读回")

# 3) 引擎：热键待命 / 按住状态 / 配置保存 / 预思考注入
with tempfile.TemporaryDirectory(prefix="skydive_hotkey_") as td:
    base = Path(td)
    old_study_path = board.BACKGROUND_STUDY_PATH
    old_config_path = board.BOARD_CONFIG_PATH
    board.BACKGROUND_STUDY_PATH = base / "background_study.json"
    cfg = dict(board.DEFAULT_CONFIG)
    cfg.update({
        "session_enabled": False, "voice_reply": False, "wake_mode": True,
        "kb_enabled": False, "qtypes_enabled": False, "edu_skills_enabled": False,
        "socratic_enabled": False, "memory_auto_learn": False, "background_tutor_enabled": False,
    })
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    check(eng._wake_listen_mode() == "standby" and not eng._hotkey_gate_enabled(),
          "默认唤醒模式：长时间 standby（不启热键门控）")
    check("说「加特林」" in eng._idle_wait_detail(), "默认待命提示：说「加特林」唤醒")
    check(eng._hotkey_label() == "左 Ctrl", "默认热键：左 Ctrl")

    started: list[str] = []
    stopped: list[str] = []
    eng._start_hotkey_monitor = lambda: started.append("start")  # type: ignore
    eng._stop_hotkey_monitor = lambda: stopped.append("stop")  # type: ignore

    # 切到热键模式（左 Ctrl）
    eng.cfg["wake_listen_mode"] = "hotkey"
    eng.cfg["wake_hotkey"] = "left_ctrl"
    eng._sync_hotkey_settings()
    check(eng._hotkey_mode_evt.is_set() and started == ["start"], "切到热键模式：启动热键门控监听")
    eng._on_hotkey_state_changed(True)
    check(eng._hotkey_down.is_set() and "已按住 左 Ctrl" in eng._idle_wait_detail(),
          "热键按下：门控打开，状态提示已按住左 Ctrl 可说「加特林」")
    eng._on_hotkey_state_changed(False)
    check(not eng._hotkey_down.is_set() and "按住 左 Ctrl" in eng._idle_wait_detail(),
          "热键松开：门控关闭，音频链路休眠；提示按住左 Ctrl 才监听")

    # 改热键为左 Shift：应重启监听并使用新键
    eng.cfg["wake_hotkey"] = "left_shift"
    eng._sync_hotkey_settings()
    check(eng._hotkey_label() == "左 Shift" and started == ["start", "start"] and stopped == ["stop"],
          "热键可配置：改左 Shift 后重启监听并切换标签")
    check("已按住 左 Shift" not in eng._idle_wait_detail() and "按住 左 Shift" in eng._idle_wait_detail(),
          "热键切换后提示文案同步为左 Shift")

    # 保存配置字段（写临时 config 文件，不动真实用户配置）
    board.BOARD_CONFIG_PATH = base / "board_config.json"
    eng._persist_settings()
    saved = json.loads(Path(board.BOARD_CONFIG_PATH).read_text())
    check(saved.get("wake_listen_mode") == "hotkey" and saved.get("wake_hotkey") == "left_shift"
          and "background_tutor_enabled" in saved,
          "配置文件保存 wake_listen_mode / wake_hotkey / background_tutor_enabled")

    # 切回 standby：停止热键监听
    eng.cfg["wake_listen_mode"] = "standby"
    eng._sync_hotkey_settings()
    check(not eng._hotkey_mode_evt.is_set() and stopped[-1:] == ["stop"], "切回 standby：停止热键门控")
    eng.cfg["wake_mode"] = False
    eng.set_wake_mode(False)
    check(not eng._hotkey_gate_enabled(), "关闭唤醒词时热键门控不生效")

    # 预思考注入：构造含后台记录的引擎
    board_config_path = board.BOARD_CONFIG_PATH
    bg_cfg = dict(board.DEFAULT_CONFIG)
    bg_cfg.update({
        "session_enabled": False, "voice_reply": False, "wake_mode": True,
        "kb_enabled": False, "qtypes_enabled": False, "edu_skills_enabled": False,
        "socratic_enabled": False, "memory_auto_learn": False, "background_tutor_enabled": True,
    })
    states: list[tuple[str, str]] = []
    eng2 = board.BoardEngine(bg_cfg, callbacks={"state": lambda state="", detail="": states.append((state, detail))}, enable_idle=False)
    check(eng2.study_tracker is not None, "后台陪学开启时创建 StudyTracker")
    eng2.study_tracker.observe(obj, now=time.time() - 65.0)
    meta: dict = {}
    msgs = eng2._build_messages("第18题怎么做", "", None, meta_out=meta, send_images=False)
    sys_msg = str((msgs[0] if msgs else {}).get("content") or "")
    check("后台预思考" in sys_msg and "余弦定理" in sys_msg and "建系向量" in sys_msg,
          "解题提示已注入后台预思考（多条思路/草稿/卡点）")
    check(meta.get("study_prethink") == "18", "解题元数据记录预思考命中题号")
    submitted: list = []
    eng2.solver.submit = lambda *a, **k: submitted.append((a, k))  # type: ignore
    eng2._write_request_log = lambda rec: None  # type: ignore
    eng2.ask_async("第18题怎么做")
    check(any("后台已备第18题思路" in d for _s, d in states),
          "命中后台预思考：状态立即提示「后台已备第18题思路，正在核对最新题面…」")
    check(bool(submitted), "命中预思考后仍提交一次最新题面核对请求（不直接拿旧题面冒充解答）")
    try:
        eng2.stop_evt.set()
        eng2.solver.shutdown(wait=False)
    except Exception:
        pass

    board.BACKGROUND_STUDY_PATH = old_study_path
    board.BOARD_CONFIG_PATH = old_config_path

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
