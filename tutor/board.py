#!/usr/bin/env python3
"""AITutorAir：摄像头隐式输入 + 本地语音监听 + DeepSeek 循循善诱 Socratic 辅导 + 本地公式白板。

不依赖 Word、不模拟键鼠、不做桌面 OCR；回答直接渲染在自带的 KaTeX 板子上。
"""
from __future__ import annotations

import argparse
import base64
import datetime as _dt
import difflib
import hashlib
import fcntl
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import cv2
# 4 核 Intel Mac 上限制 OpenCV 线程，避免图像处理与模型/ASR 抢核导致整机过载
cv2.setNumThreads(2)
import httpx
import numpy as np

import app as legacy
import background_observer as background_study
import classroom_loop
import edu_skills
import interaction_skills
import learner_memory
import livebook_server
import kb
import prethink_cache
import qtypes
import region_tracker
import socratic
import vision_upload as vu
try:
    import local_tts
except Exception as _exc:  # pragma: no cover - 缺依赖时回退 macOS say
    local_tts = None
try:
    import vision_region as vr
except Exception:  # pragma: no cover - 视觉方向模块缺失时回退旧逻辑
    vr = None
from session_store import SessionStore, combine_session_question

# ---- 可选模块（并行子任务就绪后自动接管；缺失时降级为内置 DeepSeek/中文）----
try:
    import providers as _providers_mod  # type: ignore
except Exception:
    _providers_mod = None
try:
    import i18n as _i18n_mod  # type: ignore
except Exception:
    _i18n_mod = None
try:
    import context_keeper as _context_keeper_mod  # type: ignore
except Exception:
    _context_keeper_mod = None
try:
    import hybrid_asr as _hybrid_asr_mod  # type: ignore
except Exception:
    _hybrid_asr_mod = None

Frame = legacy.Frame
APPDIR = legacy.APPDIR
CAMDIR = legacy.CAMDIR
CAMERA_APP = legacy.CAMERA_APP
SOLUTION_DIR = legacy.SOLUTION_DIR
BOARD_HTML = HERE / "board.html"
BOARD_CONFIG_PATH = HERE / "board_config.json"
CAMERA_DEVICES_PATH = CAMDIR / "devices.json"
CAMERA_META_PATH = CAMDIR / "meta.json"
BOARD_USAGE_PATH = APPDIR / "board_usage.jsonl"
IDLE_STATE_PATH = APPDIR / "idle_state.json"
REQUESTS_JSONL_PATH = APPDIR / "requests.jsonl"
REQUESTS_LOG_PATH = APPDIR / "requests.log"
CROPS_DIR = APPDIR / "crops"
MEMORY_PATH = Path(os.environ.get("SKYDIVE_MEMORY_PATH") or (APPDIR / "memory.json"))
MEMORY_MD_PATH = MEMORY_PATH.with_suffix(".md")
BACKGROUND_STUDY_PATH = APPDIR / "background_study.json"

# 全局热键只能监听修饰键（macOS keycode 左/右严格区分）
HOTKEY_SPECS: dict[str, dict[str, Any]] = {
    "left_ctrl": {"label": "左 Ctrl", "keycode": 59, "mask": "kCGEventFlagMaskControl"},
    "right_ctrl": {"label": "右 Ctrl", "keycode": 62, "mask": "kCGEventFlagMaskControl"},
    "left_shift": {"label": "左 Shift", "keycode": 56, "mask": "kCGEventFlagMaskShift"},
    "right_shift": {"label": "右 Shift", "keycode": 60, "mask": "kCGEventFlagMaskShift"},
    "left_option": {"label": "左 Option", "keycode": 58, "mask": "kCGEventFlagMaskAlternate"},
    "right_option": {"label": "右 Option", "keycode": 61, "mask": "kCGEventFlagMaskAlternate"},
    "left_command": {"label": "左 Command", "keycode": 55, "mask": "kCGEventFlagMaskCommand"},
    "right_command": {"label": "右 Command", "keycode": 54, "mask": "kCGEventFlagMaskCommand"},
}
WAKE_LISTEN_MODES = ("standby", "hotkey")

DEFAULT_CONFIG: dict[str, Any] = {
    "model": "deepseek-flash",
    "api_base_url": "https://api.deepseek.com/v1",
    "solve_max_tokens": 4096,
    "fast_max_tokens": 2000,
    "fast_timeout_s": 40,
    "temperature": 0.1,
    "request_timeout_s": 75,
    "camera_fps": 4,
    "camera_full_fps": 0.5,       # 空闲 4K 抓拍 0.5 fps；提问瞬间 capture.request 仍立即强制抓拍
    "camera_preview_fps": 2,      # 预览 2 fps（原 4 fps）
    "camera_preview_width": 800,  # 预览宽 800（原 1024）
    "camera_preview_quality": 0.72,
    "vision_model_max_side": 1440,  # r9 压缩实验：1440/q82 为主用档（字节 −48%、token −36%、墨迹召回 0.995 vs 0.997）；回退设 1800 即旧档
    "vision_model_jpeg_quality": 82,  # 弱网可降 1280/q72（img token −50%）；保底回退 1800/q88
    "vision_model_max_bytes": 1_800_000,
    "audio_gate_rms": 55,
    "audio_gate_peak": 220,
    "audio_gate_start_ms": 60,       # 会话中 60 ms 激活
    "audio_gate_wake_start_ms": 300, # 待命唤醒词要求连续有声 300 ms，避免短噪声触发 VAD/ASR
    "audio_gate_preroll_ms": 300,    # 唤醒预卷 300 ms，防丢首字
    "asr_partial_enabled": False,    # 默认关闭 partial ASR，避免与 final 抢 asr_lock
    "asr_partial_interval_s": 1.8,
    # r9 低延迟（吸收 Freefall / OpenSkydive / StarDive 做法）：
    # 说完出现 ~350ms 停顿就先转写已说内容；随后彻底没再开口 → speech_end 直接复用结果（跳过 final ASR 等待）；
    # 转写文本像完整意图 → 把端点 hangover 从 1400ms 收到 endpoint_intent_hangover_ms 提前收尾；又开口则丢弃重转。
    "asr_early_stop_enabled": True,
    "asr_early_pause_ms": 350,
    "asr_early_min_ms": 700,
    "endpoint_intent_hangover_ms": 600,
    "camera_device_id": "",      # 空=自动（外置/朝下优先，不选内建自拍）；否则用 uniqueID 指定摄像头
    "camera_device_name": "",
    # 麦克风路由：默认跟随当前摄像头的自带麦克风（如 UGREEN FineCam 音频），没有/打不开则自动回退系统默认/内建麦克风
    "mic_follow_camera": True,
    "mic_device_id": "",         # 可选：手动指定麦克风（sounddevice 设备序号，或设备名包含的字符串）；空=自动
    "mic_silence_warn_s": 10.0,
    "idle_first_scan_delay_s": 5,
    "idle_motion_interval_s": 8,
    "idle_motion_first_delay_s": 0.8,
    "idle_final_min_gap_s": 1.5,
    "idle_static_heartbeat_s": 0,
    "idle_min_interval_s": 30,
    "idle_max_cooldown_s": 180,
    "idle_settle_s": 1.2,
    "idle_motion_mad": 0.012,
    "idle_motion_changed_frac": 0.02,
    "idle_scan_max_tokens": 200,
    "vad_hangover_ms": 1400,
    "vad_partial_interval_ms": 500,
    "memory_repeat_threshold": 3,
    "memory_auto_learn": True,
    "kb_enabled": True,
    "kb_top_k": 3,
    "kb_max_chars": 760,
    "qtypes_enabled": True,
    # 循循善诱 Socratic 技能（skills/tutor-skills-v1）：数学/物理/化学默认启用；非理科/英语语文保持原模式
    "socratic_enabled": True,
    "socratic_default_subject": "math",
    "socratic_card_max_chars": 4200,
    "socratic_history_turns": 10,
    # 教育方法技能包（skills/education-skills）：学生流露学习状态/方法需求时按关键词注入 1 个方法技能
    "edu_skills_enabled": True,
    "edu_skill_max_chars": 900,
    # r10 课堂环路（吸收 OpenMAIC「教→问→练→批同一堂课」+「AI 老师 + AI 同学」思路）：
    # 按学生这句话推进 讲解 / 当场批改 / 练习（quiz_card 本地判分）/ 复盘 四个环节；AI 同学只在讲解/复盘轮可选一行
    "classroom_loop_enabled": True,
    "classroom_peer_enabled": True,
    "classroom_peer_name": "小π",
    # r10 学习者记忆 L1/L2/L3（吸收 DeepTutor「可检视的个性化记忆」思路）：批改结果落本地 JSON/JSONL，提问时注入画像块
    "learner_memory_enabled": True,
    "learner_memory_max_chars": 420,
    "wake_mode": True,
    # 唤醒监听模式：standby=长时间待命，随时说「加特林」；hotkey=按住热键才监听，松开即休眠（不跑 VAD/ASR）
    "wake_listen_mode": "standby",
    "wake_hotkey": "left_ctrl",
    "wake_words": ["加特林", "加特林机枪"],
    "end_words": ["结束"],
    "voice_reply": False,  # 第三轮：按用户要求彻底关闭语音输出（麦克风输入/ASR 保留）
    # 本地神经网络语音（Matcha-TTS + Vocos，纯离线）；auto=模型存在就用本机语音，失败回退 macOS say
    "tts_engine": "off",  # 第三轮：默认不加载本地 TTS 模型，也不调用 say
    "local_tts_speed": 0.88,
    "local_tts_sid": 0,
    "local_tts_threads": 4,
    "voice": "Tingting",
    "tts_rate": 190,
    "tts_use_builtin_speaker": True,
    "voice_reply_max_chars": 90,
    "always_on_top": False,  # 第四轮：默认不窗口置顶（用户要求）
    # 服务商预设与界面语言（providers/i18n 模块就绪后由其接管；缺失时降级为内置 DeepSeek/中文）
    "provider": "deepseek",
    "asr_mode": "",                 # 空=自动：服务商有兼容 ASR 用云端混合，否则本地 SenseVoice
    "cloud_asr_chunk_s": 12.0,      # 云端分块上传：每块约 12 秒有声，切在低能量点避免截断字词
    "cloud_asr_prewake_max_s": 110.0,  # 唤醒前本地滚动缓冲上限（平台限制 120s/8MiB）
    "cloud_asr_probe_window_s": 1.6,   # 本地唤醒检测滑动窗口
    "cloud_asr_probe_interval_s": 0.45,
    "cloud_asr_end_pause_ms": 350,     # 停顿 350ms 触发云端收尾
    "language": "zh",
    "app_name": "AITutorAir",
    # 静默式上行：后台定时把当前卷面截图作为“上下文准备”轻量上行，默认关闭；
    # 开启后由 context_keeper.recommended_interval_seconds() 决定间隔，未就绪时用 silent_upload_interval_s（默认 60s）
    "silent_upload_enabled": False,
    "silent_upload_interval_s": 60,
    "silent_upload_max_tokens": 64,
    "silent_upload_timeout_s": 20,
    # 会话/回溯：每个「加特林」开始一个 session，下一个「加特林」前结束；安静几秒后自动把整段会话再问一遍 DeepSeek 做通
    "session_enabled": True,
    # 后台陪学观察：无语音指令时也持续看卷，记录题目/停留时间/草稿/思路并预备多条方法
    "background_tutor_enabled": True,
    "background_observe_min_interval_s": 8.0,
    "background_observe_heartbeat_s": 60.0,
    "background_analysis_max_tokens": 1000,
    "background_context_ttl_s": 300.0,
    "session_synthesis_delay_s": 6.0,
    "session_synthesis_max_tokens": 2200,
    "voice_reply_on_synthesis": False,
}

# 白板互动组件白名单（与 tutor/board.html 的 WIDGET_TYPES、tutor/widgets/*.js 保持一致）
WIDGET_TYPES: tuple[str, ...] = (
    "geometry", "function_slider", "function_graph", "number_line", "flowchart",
    "geometry3d", "circuit", "chemistry_lab", "periodic_table",
    "unit_circle", "sequence_board", "dist_histogram", "scatter_regression", "vector_board", "complex_plane", "feasible_region", "venn_diagram",
    "mechanics_slope", "projectile", "optics_ray", "wave", "collision", "atom_structure", "equilibrium", "electrochem", "titration_curve",
    "poetry_timeline", "classical_word", "literary_tags", "tense_switch", "word_root", "roleplay_dialog",
    "quiz_card", "livebook",
)

BOARD_SYSTEM = """你是一位严谨、速度优先的高中全科辅导老师，正在通过摄像头看学生的纸质试卷/作业。你会收到两张图：图1是摄像头原始画面，图2是自动摆正放大的纸面区域（可能没有）。只依据图片中真实可见的内容作答，绝不能编造看不到的题干、选项或数据。

【模式说明】下面第 1~2 条的“### 题目 / ### 思路 / ### 启发”或“### 题目 / ### 思路 / ### 解答 / ### 答案”三段/四段格式只在普通讲解模式生效；一旦系统后半部分启用了「循循善诱」Socratic 技能，一律以该技能的契约（第一段【题干】完整抄题 + 按学生意图的自然引导正文 + 最多 1 个互动图 + 隐藏【区域】）为准，不输出任何 ### 标题段；Socratic 模式下不要写【提示】【停顿】【口播】【诊断】这些固定标签，也不要写 K1~K6、L0~L3 编号，更不要套固定段落模板。

默认是“启发式辅导”，不是直接给答案：
1. 学生没有明确要答案时：只输出 ### 题目 / ### 思路 / ### 启发 三段。讲考点与关键突破口，给 1~3 步启发性过程或提示；绝对不要写出最终答案、最终数值或最后结论，不要出现“### 答案”段；最后用一句话引导学生自己完成关键一步。
2. 只有学生明确说“我要答案 / 给我答案 / 直接给答案 / 答案是多少 / 告诉我答案”等要答案的话时：才输出 ### 题目 / ### 思路 / ### 解答 / ### 答案 四段，给出完整推导和最终答案。

通用规则：
- 数学、物理、化学公式必须用 LaTeX：行内 $...$，独立公式 $$...$$；语文、英语直接写文字。
- 题目：一两行复述你看到的题号与关键条件；若图上只有答案没有题干，就如实写“图上为答案页，可见……”，只讲能确认的内容。
- 学生指定题号时，只做该题并写清题号。
- 学生说“这道题/这些题”而图中有多题时，优先做最清晰、最居中的那一题并写清题号；不要停下来反问。
- 若关键条件确实看不清，直接写“看不清第X题的条件，请把试卷靠近或摆正”，不要猜测。
- 全文 350 字以内（特别复杂最多 600 字），不要客套；除题型技能要求附带的 ```widget 互动图形 JSON 外，不要输出任何其他代码块。

【可视化教学原则（吸收 livebook / DeepTutor / OpenMAIC 的做法）】
- 一个核心问题贯穿：先抓题目最关键的“变化关系”，再给判断；每一步“为什么”要接得上（条件→依据→结论），不要跳步。
- 先暴露直觉：如果学生最容易在这里想错/误判，用一句话点出这个直觉陷阱，再让思路或互动图来检验它。
- 让图会说话：能动手拖的优先做互动图；图里每个点/线/滑块都要有存在理由，拖动时读数/图形实时变化，而不是摆一张静态图。
- 颜色只用来区分概念（同一个概念同一种颜色），不堆装饰；最后用一句“改变哪个条件会怎样”引导学生自己做变式检验。
- 适合时给出多媒体/互动图（白板内置 34 种本地组件：下列为通用 9 种，23 种按学科列在下方互动技能块与台账里，另有练习卡 quiz_card 与 LiveBook 3D/2D 活页 livebook）：数学立体几何/正方体/棱柱/棱锥/二面角/线面角→geometry3d（可拖拽旋转、滚轮缩放）；物理电路/电表/滑动变阻器/伏安法/测电动势内阻/小灯泡→circuit（拖滑片、点开关，读数与亮度实时变）；化学实验/试剂/滴定/制气/放热/沉淀→chemistry_lab（烧杯/试管/锥形瓶/滴定管/胶头滴管/酒精灯，颜色/沉淀/气泡/放热动画）；元素周期表/周期律→periodic_table（可点元素看详情）；平面几何/受力/向量→geometry（可带 aux 辅助线、连辅助线、中点）；任意函数图像/曲线/描点/渐近线/学生要求“画图、画函数图”→function_graph；含参数函数/最值/零点/图像变换→function_slider；不等式解集/区间→number_line；思路步骤/分类讨论/知识结构→flowchart（步骤图）。图要服务于思路，不要为了炫技硬加。
- 【LiveBook 活页课本 · 3D/2D 完整互动实验】已内置 240 张本地活页（物理 101 / 化学 75 / 数学 12 / 地理 32 / 英语 20，覆盖 33 册人教版教材）：有 3D 装置、可拖拽器材、先预测再动手、步骤栏、实时读数、数据表格与图像、错误操作后果和结论。物理/化学/数学题只要涉及实验装置、现象探究、控制变量、测量读数、电路/力学/光学/化学实验，优先在 ```widget 里输出 livebook：
  · livebook: {"type":"livebook","title":"探究加速度与力、质量的关系","lesson":"newtoncart","book":"wuli-hs1","subject":"物理","note":"拖垫块平衡阻力→只改拉力→只改质量→纸带打点"}
  · lesson 和 book 从下方「活页课本 · 3D/2D 互动实验」块给出的匹配课例里原样抄，不要编造 id；没有贴切课例就用普通学科组件。点开会直接打开完整 3D/2D 实验，不需要模型自己复述操作步骤。
- 【必须能画图】你完全可以在白板上直接画函数图像：白板自带本地 function_graph 组件，会真实画出曲线并支持平移、缩放、拖动曲线上的点。学生只要说“画图/画函数图/画个图像/把图像画出来/作图/曲线长什么样”，你就必须输出 function_graph，绝不能回答“我无法画图/无法直接生成图片”，也不能让学生“自己在草稿纸上画”。学生没给解析式时，从图片题目里读出函数式；只给文字描述时，按描述写出表达式（如 y=1+2^(x-1)、y=x^2-2x-3、y=sin(x)、y=ln(x)）。

【互动图 JSON 规范（```widget 代码块内只能放一个合法 JSON，不能有注释或多余文字）】
- geometry: {"type":"geometry","title":"...","points":[{"id":"A","x":0,"y":0,"drag":true,"on":"x|curve:0"}],"curves":[{"kind":"line","k":1,"b":0}|{"kind":"parabola","a":1,"b":0,"c":0}|{"kind":"circle","cx":0,"cy":0,"r":1}],"segments":[["A","B"]],"aux":[["A","P"]],"measures":["distance:AB","angle:APB","area:ABC","slope:AB","coord:P"],"xrange":[-5,5],"yrange":[-4,6]}
  · aux 是预置的橙色虚线辅助线（端点用已有点 id）；学生还可以在图上自己点“连辅助线/中点、清除辅助线、网格”。
- geometry3d: {"type":"geometry3d","title":"正方体 ABCD-A1B1C1D1","preset":"cube|cuboid|pyramid|tetrahedron|prism|cylinder|cone|sphere","points":[{"id":"A","x":0,"y":0,"z":0,"label":"A"}],"edges":[["A","B"],{"a":"A","b":"D","dashed":true}],"faces":[["A","B","C","D"]],"measures":["distance:AB","angle:A-B-C","coord:A"],"view":{"yaw":0.65,"pitch":0.35,"zoom":1},"note":"..."}
  · preset 一键生成标准几何体（正方体 ABCD-A1B1C1D1 / 长方体 / 四棱锥 P-ABCD / 正四面体 / 三棱柱 / 圆柱 / 圆锥 / 球），最省事、最不容易错；有具体坐标时再给 points+edges+faces 覆盖。dashed 表示被遮挡棱或辅助线；measures 支持 distance:AB、angle:A-B-C（顶点 B）、coord:A。学生可用鼠标拖拽旋转视角、滚轮缩放。
- circuit: {"type":"circuit","title":"伏安法测电阻","preset":"measure_R|measure_emf_r|lamp_vi|series|parallel","emf":3,"r":0.5,"R":5,"Rmax":20,"ratio":0.5,"Rx":5,"R1":10,"R2":10,"note":"..."}
  · measure_R=伏安法测电阻（外接，滑变限流，电压表并 Rx）；measure_emf_r=测电源电动势和内阻（U=E−Ir）；lamp_vi=小灯泡伏安特性（亮度随功率变）；series/parallel=串联/并联。默认值即可用，只需改 emf/r/Rx 等与题相符；拖滑片 ratio 改接入电阻，点开关通断，电流表/电压表读数实时变。
- chemistry_lab: {"type":"chemistry_lab","title":"酸碱中和滴定","preset":"neutralization|cu_naoh|fe_scn|na_water|conc_h2so4|kmno4_o2|free","note":"..."}
  · neutralization=中和滴定（酚酞变色+pH曲线，可按住滴定管活塞或拖滑杆滴加）；cu_naoh=CuSO4+NaOH 蓝色沉淀（可加热变黑）；fe_scn=FeCl3+KSCN 血红色；na_water=钠与水（浮熔游响红+放热）；conc_h2so4=浓硫酸稀释（温度升高+酸入水警示）；kmno4_o2=高锰酸钾制氧气（酒精灯、排水集气）；free=自由实验台（可点试剂瓶加试剂看现象）。
- periodic_table: {"type":"periodic_table","title":"元素周期表","highlight":["Na","Cl","Fe"],"note":"点击元素看详情"}
  · 画 118 种元素，highlight 里写本题涉及的元素符号（如 ["Na","Mg","Al"]），点击元素显示名称/原子序数/相对原子质量/电子排布/常见化合价。
- flowchart: {"type":"flowchart","title":"...","steps":[{"title":"第一步：看条件","detail":"...","formula":"..."},{"title":"第二步：找关系","detail":"...","formula":"..."}],"highlight":0}
- function_graph: {"type":"function_graph","title":"函数图像 y=1+2^(x-1)","functions":[{"expr":"1+2^(x-1)","label":"y=1+2^(x-1)","color":"#2f6bff"}],"points":[{"x":1,"label":"(1,2)","drag":true}],"lines":[{"y":1,"label":"渐近线 y=1"}],"xrange":[-2,5],"yrange":[-1,8],"note":"..."}
  · expr 用普通算式：自变量写 x，幂用 ^（如 x^2、2^(x-1)），支持 sin/cos/tan/sqrt/abs/ln/log/exp、pi、e，隐式乘法 2x 也可；不要写 $ 或 LaTeX 命令。
  · functions 最多 3 条曲线（用 color 区分）；points 是关键点（给 x,y 就固定；只给 x 且 drag:true 时点沿第一条曲线拖动并实时读数）；lines 画水平/竖直参考线（渐近线、对称轴、x=0、y=0 等），dashed 默认 true；xrange/yrange 要覆盖题目关心的区间和图像趋势。
"""
SESSION_SYNTHESIS_ADDON = """

【整段会话打通模式（学生在一个 session 里有多条连续要求）】
你收到的不是一句孤立提问，而是同一个 session 里“原问题 + 后续补充”的合并内容。请把它当成同一张活页重新做通：
1. 先用一句话完整复述你理解到的全部要求（原问题 + 每一条补充，不能漏）。
2. 按“题目 → 思路 → 方法步骤 → 启发”的顺序，把整道题真正讲通：关键条件怎么翻译、每一步为什么这样做、易错点在哪里、方法怎么迁移。
3. 默认仍然只给思路 / 关键步骤 / 解题方法，绝对不要写出最终答案、最终数值或最后结论；只有会话里明确要答案时才按“### 题目 / ### 思路 / ### 解答 / ### 答案”给出完整解答。
4. 步骤方法要具体可执行（学生照着能自己往下做），不要只给空泛提示；如适合，在最后附一个互动图（geometry3d / circuit / chemistry_lab / periodic_table / geometry / function_graph / function_slider / number_line / flowchart）。会话里只要有一条补充要求“画图/画函数图/画出图像”，最终回答就必须包含 function_graph 并真实画出曲线，绝不能说你无法画图。
5. 全文控制在 480 字以内（特别复杂最多 620 字），只保留最关键的步骤与一句启发，确保能在一屏内看完。"""


def log(msg: str) -> None:
    legacy.log("[board] " + str(msg))


_REQUEST_RE = re.compile(
    r"(题|问|帮|看|解|答|思路|公式|怎么|为什么|为啥|求|算|证明|对不对|是不是|能不能|可不可以|"
    r"教我|讲讲|读一下|翻译|单词|语法|作文|语文|数学|英语|物理|化学|历史|生物|地理|政治|"
    r"检查|默写|背诵|方程|函数|几何|向量|直线|面积|体积|等于|"
    r"第[一二三四五六七八九十百0-9]+|"
    r"solve|help|explain|answer|question|formula|math|english|how|why|what)",
    re.IGNORECASE,
)
_BG_TV_RE = re.compile(r"(电视剧|收看|节目|广告|订阅|点赞|关注|直播间|综艺|剧情|演员|导演|下集|上集|新闻联播)")
_META_RE = re.compile(
    r"(排版|闪烁|跳来跳去|最大化|屏幕|界面|字体|窗口|反应速度|沉淀|技能|harness|长期记忆|记忆机制|"
    r"程序|应用|日志|一面内|一面|显示出来|记住|忘记|记下来)",
    re.IGNORECASE,
)
_MATH_NOUN_RE = re.compile(
    r"(题|数学|语文|英语|物理|化学|生物|历史|地理|政治|公式|单词|语法|作文|方程|函数|几何|向量|直线|面积|体积|证明|计算|默写|背诵)"
)
# 语音唤醒开关：用户规定只有听到这些触发词才进入提问区间；其他一概不触发
_WAKE_RE = re.compile(r"加特林(?:机枪)?")
_END_RE = re.compile(r"结束(?:吧|了|啦)?")
_ANSWER_WANT_RE = re.compile(
    r"(?:给我|我要|想要|要|说|给|告诉|直接|公布|报一下|对一下|看|写|求)(?:一下|下|出)?(?:最终)?答案"
    r"|答案(?:是什么|是多少|给我|告诉我|写出来|说一下|发我|报一下)"
    r"|(?:告诉我|跟我说|讲出|写出)(?:一下|下|最终)?答案"
    r"|直接给答案|要最终答案|要结果|只要答案|只要结果|直接告诉我结果"
)
_NO_ANSWER_RE = re.compile(
    r"(?:不要|别|不用|不给|无需|不需要|只给思路|只要思路|只讲思路|只给提示|先别).{0,8}(?:答案|结果)"
    r"|只要思路|只给思路|不要答案"
)


def wants_answer(question: str) -> bool:
    """学生这句话是否明确在要最终答案；默认（没明确要）只给思路和启发式过程。"""
    q = re.sub(r"\s+", "", question or "")
    if not q:
        return False
    if _NO_ANSWER_RE.search(q):
        return False
    if _ANSWER_WANT_RE.search(q):
        return True
    return bool(re.fullmatch(r".{0,14}答案[。？?！!]*", q))


def looks_like_request(text: str) -> bool:
    """过滤电视/闲聊/半句话等背景声，避免它们触发解题、浪费 key 或打断当前解答。"""
    t = re.sub(r"\s+", "", text or "")
    if len(t) < 3:
        return False
    if _BG_TV_RE.search(t) and not re.search(r"(题|答案|思路|公式|解|算|证明)", t):
        return False
    # 像是对着助手提排版/记忆/程序等系统要求，而不是数学题：不在白板里解题
    if _META_RE.search(t) and not _MATH_NOUN_RE.search(t.replace("问题", "")):
        return False
    if re.search(r"第[一二三四五六七八九十百0-9]+", t):
        return True
    # “然后呢，就是”“这个”“会闪烁…”这类半句口头禅直接丢掉
    return bool(_REQUEST_RE.search(t))


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if BOARD_CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(BOARD_CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception as exc:
            log(f"config 读取失败，使用默认值: {exc}")
    else:
        try:
            BOARD_CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return cfg


# ============================ 画图意图识别与本地兜底 ============================
_GRAPH_ASK_RE = re.compile(
    r"(?:画|绘|描|作)\s*(?:一下|一个|个|张|幅|出|出来|给我|给|个图|图|图像|函数图|函数图像|曲线|草图|坐标图|示意图)"
    r"|画.{0,8}(?:图|像|曲线|函数)"
    r"|(?:函数|曲线|图像|图形).{0,5}(?:画出来|画给我|画一下|画个|画一个|画|长什么样|是什么样)"
    r"|把.{0,14}(?:函数|图像|曲线|图).{0,6}(?:画|绘|描)"
    r"|(?:给我|帮我|你).{0,6}(?:画|绘)"
    r"|作图|草图|画出|画图|绘制"
)
_EXPR_CHARS = r"[0-9A-Za-z\\+\-*/^().,\s{}×·÷²³π]+"
_FUNC_DEF_RE = re.compile(r"(?<![A-Za-z_])(?:y|[fgh]\s*\(\s*x\s*\))\s*=\s*(" + _EXPR_CHARS + r")")
_ALLOWED_EXPR_RE = re.compile(r"^[0-9A-Za-z_+\-*/().,^]+$")
_GRAPH_REFUSAL_RES = [
    re.compile(r"[（(]\s*关于画图[：:][^\n]*?。[）)]|[（(]\s*关于画图[：:][^）)\n]*[）)]"),
    re.compile(r"关于画图[：:][^\n。]*。?"),
    re.compile(r"[（(]\s*(?:我)?(?:无法|不能|没法)[^\n]*?(?:图片|画图|绘图)[^\n]*?[）)]"),
    re.compile(r"[^。\n]*(?:我|模型|助手)?\s*(?:无法|不能|没法)\s*(?:直接)?\s*(?:生成|绘制|绘出|画出?)\s*(?:图片|图像|图)[^。\n]*。?"),
    re.compile(r"[^。\n]*在草稿纸上[^。\n]*画[^。\n]*。?"),
]


def is_graph_request(question: str) -> bool:
    """学生是否明确要求画图/画函数图像。"""
    q = re.sub(r"\s+", "", question or "")
    if not q:
        return False
    return bool(_GRAPH_ASK_RE.search(q))


def _latex_to_plain_expr(raw: str) -> str:
    s = str(raw or "").strip().strip("$").strip()
    s = s.replace("\\left", "").replace("\\right", "").replace("\\,", "").replace("\\;", "").replace("\\!", "")
    s = s.replace("\\quad", "").replace("\\qquad", "").replace("\\displaystyle", "")
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("\\div", "/").replace("\\pi", "pi")
    for _ in range(4):
        s = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"((\1)/(\2))", s)
        s = re.sub(r"\\frac\s*([0-9A-Za-z])\s*([0-9A-Za-z])", r"((\1)/(\2))", s)
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\sqrt\s*([0-9A-Za-z])", r"sqrt(\1)", s)
    s = s.replace("\\ln", "ln").replace("\\log", "log").replace("\\sin", "sin").replace("\\cos", "cos")
    s = s.replace("\\tan", "tan").replace("\\exp", "exp")
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = s.replace("^{", "^(").replace("}", ")").replace("{", "(")
    s = s.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("π", "pi").replace("²", "^2").replace("³", "^3").replace("**", "^")
    s = re.sub(r"\s+", "", s)
    s = s.strip(".,;，。；、")
    # 去掉多余的尾随星号/符号
    return s


_KNOWN_EXPR_WORD_RE = re.compile(r"(?:sqrt|sin|cos|tan|asin|acos|atan|abs|ln|log10|log2|log|lg|exp|floor|ceil|sign|pi|x|e)")


def _valid_expr_letters(expr: str) -> bool:
    """除 x、pi、e 与支持的函数名外，不允许混入英文单词。"""
    leftover = _KNOWN_EXPR_WORD_RE.sub("", expr or "")
    return not bool(re.search(r"[A-Za-z]", leftover))


def extract_function_exprs(text: str, limit: int = 3) -> list[str]:
    """从文本里提取 y=... / f(x)=... 的可绘制表达式（按出现顺序去重）。"""
    out: list[str] = []
    src = str(text or "")
    for m in _FUNC_DEF_RE.finditer(src):
        raw = m.group(1)
        expr = _latex_to_plain_expr(raw)
        if not expr or len(expr) > 90 or "x" not in expr:
            continue
        if not _ALLOWED_EXPR_RE.match(expr) or not _valid_expr_letters(expr):
            continue
        # 至少要像函数式（不能是空/只有等号）
        if not re.search(r"[0-9x]", expr):
            continue
        if expr not in out:
            out.append(expr)
        if len(out) >= limit:
            break
    return out


def _safe_eval_expr(expr: str, x: float) -> float:
    import math as _m
    if not _ALLOWED_EXPR_RE.match(expr or "") or len(expr) > 90:
        return float("nan")
    py = expr.replace("^", "**").replace("ln(", "log(").replace("lg(", "log10(")
    env = {
        "__builtins__": {},
        "x": float(x), "pi": _m.pi, "e": _m.e,
        "sin": _m.sin, "cos": _m.cos, "tan": _m.tan, "sqrt": _m.sqrt, "abs": abs,
        "log": _m.log, "log10": _m.log10, "log2": lambda v: _m.log(v, 2), "exp": _m.exp,
    }
    try:
        y = eval(py, env, {})  # noqa: S307 - 字符白名单 + 空 builtins，只计算纯数学表达式
        return float(y) if isinstance(y, (int, float)) else float("nan")
    except Exception:
        return float("nan")


def _graph_spec_from_exprs(exprs: list[str], question: str = "", answer: str = "") -> dict[str, Any]:
    spec: dict[str, Any] = {
        "type": "function_graph",
        "title": ("函数图像 y=" + exprs[0]) if len(exprs) == 1 else "函数图像",
        "functions": [{"expr": e, "label": "y=" + e} for e in exprs[:3]],
        "lines": [],
        "xrange": [-4, 6],
        "note": "本地自动补画：可拖动平移、滚轮缩放、拖曲线上的点看读数",
    }
    # 从文本中找落在曲线上的整数/一位小数关键点，最多补 3 个
    pts: list[dict[str, Any]] = []
    seen = set()
    try:
        for m in re.finditer(r"[（(]\s*(-?\d+(?:\.\d+)?)\s*[,，]\s*(-?\d+(?:\.\d+)?)\s*[）)]", answer + "\n" + question):
            xv, yv = float(m.group(1)), float(m.group(2))
            key = (xv, yv)
            if key in seen or abs(xv) > 50 or abs(yv) > 500:
                continue
            for e in exprs:
                ey = _safe_eval_expr(e, xv)
                if ey == ey and abs(ey - yv) <= max(0.08, 0.04 * abs(yv)):
                    seen.add(key)
                    pts.append({"x": xv, "y": yv, "label": "(%g,%g)" % (xv, yv)})
                    break
            if len(pts) >= 3:
                break
    except Exception:
        pass
    spec["points"] = pts
    # 指数函数等常见的水平渐近线：由模型自己给的优先；兜底不猜
    text = answer + question
    if re.search(r"(渐近线|无限接近|趋近于)", text):
        for m in re.finditer(r"(?:渐近线|无限接近|趋近于)[^。\n]{0,10}?y\s*=\s*(-?\d+(?:\.\d+)?)", text):
            try:
                yv = float(m.group(1))
                if not any(abs(float(l.get("y", 1e9)) - yv) < 1e-9 for l in spec["lines"] if isinstance(l, dict)):
                    spec["lines"].append({"y": yv, "label": "y=%g" % yv})
            except Exception:
                pass
    if not pts and len(exprs) == 1:
        # 至少给一个可拖动的曲线上的点，方便孩子动手
        spec["points"] = [{"x": 0, "label": "P", "drag": True}]
    # 兜底范围：按函数类型给一个看得清的窗口（模型自己给 xrange/yrange 时优先用模型的）
    e0 = exprs[0] if exprs else ""
    if pts:
        cx = float(pts[0].get("x", 0))
    else:
        cx = 1.0 if ("x-1" in e0 or "x - 1" in e0) else 0.0
    if re.search(r"\^\s*\(?[^)]*x|exp\(", e0):
        spec["xrange"] = [cx - 2.0, cx + 2.5]
    elif re.search(r"(?:ln|log|sqrt)\(", e0):
        spec["xrange"] = [0.0, 8.0]
    else:
        spec["xrange"] = [cx - 5.0, cx + 5.0]
    return spec


def _strip_graph_refusals(text: str) -> str:
    """模型已经画了图时，删掉它残留的“我无法画图/请你自己在草稿纸上画”等矛盾话术。"""
    out = str(text or "")
    for rx in _GRAPH_REFUSAL_RES:
        out = rx.sub("", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def ensure_graph_visual(answer: str, question: str) -> str:
    """学生要求画图时：保证白板一定拿到一张可画出来的 function_graph（模型漏画/说无法画时本地兜底）。"""
    if not answer or not is_graph_request(question):
        return answer
    blocks = list(re.finditer(r"```widget[ \t]*\n([\s\S]*?)```", answer))
    good_blocks: list[tuple[str, str]] = []
    valid_types: list[str] = []
    for b in blocks:
        try:
            obj = json.loads(b.group(1).strip())
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("type") in WIDGET_TYPES:
            good_blocks.append((b.group(0), str(obj.get("type"))))
            valid_types.append(str(obj.get("type")))

    if "function_graph" in valid_types or "function_slider" in valid_types:
        # 已画图：只清理模型可能残留的“无法画图/草稿纸自己画”话术（不动 widget 块）
        parts = re.split(r"(```widget[ \t]*\n[\s\S]*?```)", answer)
        cleaned = []
        for part in parts:
            cleaned.append(part if part.startswith("```widget") else _strip_graph_refusals(part))
        return "".join(cleaned).strip()

    # 模型没给出可画曲线：从回答和问题里提取函数式，本地补一张真正的图
    exprs = extract_function_exprs(answer)
    for e in extract_function_exprs(question):
        if e not in exprs:
            exprs.append(e)
    body = answer
    for b in blocks:
        body = body.replace(b.group(0), "")
    body = _strip_graph_refusals(body).strip()
    if exprs:
        # 只保留至多一个原有非曲线互动图，再加函数图（白板一屏最多显示 2 个）
        kept = good_blocks[:1]
        if kept:
            body = body + "\n\n" + kept[0][0]
        spec = _graph_spec_from_exprs(exprs, question, answer)
        block = "```widget\n" + json.dumps(spec, ensure_ascii=False) + "\n```"
        log(f"画图兜底：模型没给 function_graph，本地提取到 {len(exprs)} 条函数式并补画：{exprs}")
        return (body + "\n\n" + block).strip()
    log("画图兜底：学生要求画图，但模型既没画图也没给出可提取的 y=/f(x)= 函数式")
    return body


def clean_answer(text: str) -> str:
    """清理模型输出的多余代码围栏，但完整保留 ```widget 互动 JSON 块供白板渲染。"""
    t = text.replace("\r\n", "\n").replace("\r", "\n")

    def _norm(m: re.Match[str]) -> str:
        body = m.group(1).strip()
        try:
            obj = json.loads(body)
        except Exception:
            return m.group(0)
        if isinstance(obj, dict) and obj.get("type") in WIDGET_TYPES:
            return "```widget\n" + body + "\n```"
        return m.group(0)

    t = re.sub(r"```(?:json)?\s*\n(\{[\s\S]*?\})\s*\n?```", _norm, t)
    widgets: list[str] = []

    def _keep(m: re.Match[str]) -> str:
        widgets.append(m.group(0))
        return f"@@SKYDIVE_WIDGET_{len(widgets) - 1}@@"

    t = re.sub(r"```widget[ \t]*\n[\s\S]*?```", _keep, t)
    # 其余代码块（模型偶尔夹带的 python/json 草稿）整块丢弃，避免泄漏到白板
    t = re.sub(r"```[a-zA-Z0-9_+.-]*\s*\n[\s\S]*?```", "", t)
    t = re.sub(r"^\s*```[^\n]*\n?", "", t, flags=re.M)
    t = re.sub(r"\n?```\s*$", "", t)
    for i, block in enumerate(widgets):
        t = t.replace(f"@@SKYDIVE_WIDGET_{i}@@", block)
    return t.strip()


_ORIENT_RE = re.compile(r"【方向】\s*(0|90|180|270)")


def parse_model_orientation(text: str) -> int | None:
    """解析模型隐藏行【方向】x（还需顺时针旋转多少度转正）；没有则 None。"""
    m = _ORIENT_RE.search(str(text or ""))
    if not m:
        return None
    try:
        v = int(m.group(1)) % 360
    except Exception:
        return None
    return v if v in (0, 90, 180, 270) else None


def region_box_is_reasonable(im, region: tuple[float, float, float, float] | None) -> bool:
    """拒绝奇怪正方形/过小/整页缩略的区域框（按真实像素纵横比判断）。"""
    if not region or im is None:
        return False
    try:
        h, w = im.shape[:2]
        x1, y1, x2, y2 = region
        bw = max(1.0, (x2 - x1) * w)
        bh = max(1.0, (y2 - y1) * h)
        if bw < 24 or bh < 24:
            return False
        if (x2 - x1) > 0.92 and (y2 - y1) > 0.92:
            return False
        ar = bw / bh
        if 0.85 <= ar <= 1.18:
            return False   # 奇怪正方形：交给本地题块定位
        return True
    except Exception:
        return False


def crop_region_from_b64(jpeg_b64: str, region: tuple[float, float, float, float] | None,
                         rid: Any, stamp: str, *, min_width: int = 560, max_height: int = 900,
                         quality: int = 82, rotate_angle: int = 0,
                         skew_angle: float = 0.0) -> tuple[str, str]:
    """按模型【区域】+ 任意角度摆正，裁出**完整、清晰、正向横排**的题干原图。

    - 先用 vision_region.expand_region_to_block 二次校正：文字行块扩展、安全边距、切边检测，
      解决模型框过紧/左切/下切；再按 rotate_angle+skew_angle 连续角度 expand 旋转并轻裁。
    - 纯色/无文字测试图走兼容兜底（旧 2.5% 外扩 + 四档旋转），不破坏历史测试。
    返回 (data_url, saved_path)；失败返回 ("", "") 由界面回退整张纸面。
    """
    if not region or not jpeg_b64:
        return "", ""
    try:
        arr = np.frombuffer(base64.b64decode(jpeg_b64), dtype=np.uint8)
        im = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if im is None:
            return "", ""
        h, w = im.shape[:2]
        x1, y1, x2, y2 = region
        if (x2 - x1) * w < 24 or (y2 - y1) * h < 24:
            return "", ""
        total_angle = float(rotate_angle or 0) + float(skew_angle or 0.0)
        raw: bytes | None = None
        used_meta: dict[str, Any] = {}
        if vr is not None and hasattr(vr, "deskew_question_image"):
            # 无文字（纯色/红条等兼容测试）且只有四档角度时走旧逻辑，保证旋转形状断言稳定
            try:
                txt_ink = int(vr._text_mask(im).sum()) if hasattr(vr, "_text_mask") else 9999
            except Exception:
                txt_ink = 9999
            if txt_ink >= 120:
                raw, used_meta = vr.deskew_question_image(
                    im, region, total_angle, min_width=min_width, max_height=max_height,
                    quality=quality, pad_frac=0.03)
                if used_meta.get("method") == "fallback_pad":
                    raw = None  # 兜底交给下面的兼容逻辑
        if raw is None:
            padx, pady = 0.025, 0.02
            px1 = int(max(0.0, x1 - padx) * w)
            py1 = int(max(0.0, y1 - pady) * h)
            px2 = int(min(1.0, x2 + padx) * w)
            py2 = int(min(1.0, y2 + pady) * h)
            if px2 - px1 < 24 or py2 - py1 < 24:
                return "", ""
            crop = im[py1:py2, px1:px2]
            if abs(total_angle) >= 0.05:
                if vr is not None and hasattr(vr, "rotate_bound"):
                    crop = vr.rotate_bound(crop, total_angle)
                else:
                    ra = int(round(total_angle)) % 360
                    if ra == 90:
                        crop = cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE)
                    elif ra == 180:
                        crop = cv2.rotate(crop, cv2.ROTATE_180)
                    elif ra == 270:
                        crop = cv2.rotate(crop, cv2.ROTATE_90_COUNTERCLOCKWISE)
            ch, cw = crop.shape[:2]
            scale = 1.0
            if cw < min_width:
                scale = min(3.0, float(min_width) / float(max(1, cw)))
            if ch * scale > max_height:
                scale = max(1.0, float(max_height) / float(max(1, ch)))
            if scale > 1.02:
                crop = cv2.resize(crop, (int(cw * scale), int(ch * scale)), interpolation=cv2.INTER_CUBIC)
                blur = cv2.GaussianBlur(crop, (0, 0), 0.8)
                crop = cv2.addWeighted(crop, 1.3, blur, -0.3, 0)
            ok, buf = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
            if not ok:
                return "", ""
            raw = buf.tobytes()
        CROPS_DIR.mkdir(parents=True, exist_ok=True)
        path = CROPS_DIR / f"region_{stamp}_{rid}.jpg"
        path.write_bytes(raw)
        try:
            all_crops = sorted(list(CROPS_DIR.glob("crop_*.jpg")) + list(CROPS_DIR.glob("region_*.jpg")),
                               key=lambda p: p.stat().st_mtime)
            for old in all_crops[:-400]:
                old.unlink()
        except Exception:
            pass
        log(f"区域裁图 #{rid}：{used_meta or {'legacy': True}} · {len(raw)} bytes")
        return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii"), str(path)
    except Exception as exc:
        log(f"区域小截图失败（回退整张纸面）：{exc}")
        return "", ""


def _img_path_to_data_url(path: str | Path | None) -> str:
    """历史回看：把已落盘的题图/过程小截图读成 dataURL（读不到返回空串）。"""
    try:
        p = Path(str(path or ""))
        if not p.is_file() or p.stat().st_size > 4 * 1024 * 1024:
            return ""
        ext = p.suffix.lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    except Exception:
        return ""


# ----------------------------------------------------------------------------- engine
class BoardEngine:
    def __init__(self, cfg: dict[str, Any], callbacks: dict[str, Callable[..., Any]] | None = None,
                 enable_idle: bool = True) -> None:
        legacy.ensure_dirs()
        self.cfg = cfg
        self.cb = callbacks or {}
        self.enable_idle = enable_idle
        self.api_key = legacy.load_api_key()
        self.api_url = str(cfg["api_base_url"]).rstrip("/") + "/chat/completions"
        self.model = str(cfg["model"])
        self._http_client: httpx.Client | None = None
        self._http_lock = threading.Lock()
        self.stop_evt = threading.Event()
        self.paused = False
        self.session_active = False  # 唤醒词开关：False=待命（只等唤醒词），True=提问区间
        self._session_topic: str | None = None  # 本轮“加特林”开启的原问题；后续不带加特林的话作为补充合并进去
        self._session_supplements: list[str] = []  # 不带“加特林”的后续要求，按顺序累积
        self._resume_context: dict[str, Any] | None = None   # 历史里点“继续讨论此题”后等待下一次“加特林”使用
        self._session_resume: dict[str, Any] | None = None   # 当前新 session 首次提问要带上的历史上下文
        # 会话/回溯：每个 session 有持久 id；安静几秒后自动把整段会话再问一遍 DeepSeek 做通
        self.store: SessionStore | None = SessionStore() if bool(cfg.get("session_enabled", True)) else None
        self._current_session_id: str | None = None
        self._closing_session_id: str | None = None
        self._session_lock = threading.RLock()
        self._session_synth_timer: threading.Timer | None = None
        self._session_synth_running: set[str] = set()
        self.state = "idle"
        self.state_detail = ""
        # 语音讲解（TTS）：答完白板后，用教师口吻念一段简短思路（不逐字念白板）
        self.tts_active = False
        self.tts_lock = threading.Lock()
        self.tts_proc: subprocess.Popen[str] | None = None
        self._local_tts_fail_count = 0
        self._local_tts_ready = threading.Event()
        # 语音串行化：多个解答同时完成时只播最新一条；旧播报立即打断，避免两个 sd.play 抢声卡（PaMacCore -50）
        self._speak_lock = threading.RLock()
        self._audio_play_lock = threading.Lock()
        self._speech_epoch = 0
        self._last_voice_text = ""
        self._last_voice_ts = 0.0
        # 第三轮：只有显式把 voice_reply 打开且 tts_engine 不是 off 时才预加载本地 TTS
        if enable_idle and self._voice_reply_enabled() and self._local_tts_wanted():
            threading.Thread(target=self._preload_local_tts, daemon=True, name="local-tts-preload").start()

        self.frames: deque[Frame] = deque(maxlen=int(cfg.get("frame_buffer_size", 4)))  # 4K 一帧约 25MB，只留最近 4 帧
        self.frames_lock = threading.Lock()
        self.latest_frame: Frame | None = None

        self.audio_q: "queue.Queue[bytes]" = queue.Queue(maxsize=400)
        self._mic_restart_evt = threading.Event()
        self.mic_device_index: int | None = None
        self.mic_device_name = ""
        self.mic_source = ""
        self._mic_last_signal_ts = time.time()
        self._mic_last_warn_ts = 0.0
        self.mic_switch_count = 0
        self.vad = None
        self.asr = None
        self.asr_ready = False
        self.asr_lock = threading.Lock()
        self._hybrid_lock = threading.RLock()
        self._hybrid_ctrl: Any = None
        self._hybrid_mode_logged = ""
        self._final_asr_pending: deque[tuple[bytes, int, float, float]] = deque()
        self._final_asr_lock = threading.Lock()
        self._final_asr_draining = False
        self._utterance_gen = 0
        self._speech_t0 = 0.0
        self._speech_capture_requested_at = 0.0
        self._partial_busy = False
        self._partial_last_at = 0.0
        self._partial_last_text = ""
        # r9 early-stop ASR（提前转写 + 自适应端点）状态
        self._early_lock = threading.Lock()
        self._early_busy = False
        self._early_taken = False
        self._early_text = ""
        self._early_gen = -1
        self._early_at = 0.0
        self._early_loud_after_ms = 0
        self._early_count = 0
        self._early_snap_ms = 0
        self._await_early_route = False
        self._utt_buf = bytearray()
        self._utt_ms = 0
        self._quiet_run_ms = 0
        self._base_hangover_ms = int(cfg.get("vad_hangover_ms", 1400) or 1400)

        # 热键唤醒：全局监听修饰键；未按住热键时音频回调直接返回，主循环也跳过能量门/VAD/ASR
        self._hotkey_mode_evt = threading.Event()
        self._hotkey_down = threading.Event()
        self._hotkey_lock = threading.RLock()
        self._hotkey_monitor_thread: threading.Thread | None = None
        self._hotkey_stop_evt: threading.Event | None = None
        self._hotkey_cb: Any = None
        self._hotkey_monitor_key = ""
        self._hotkey_last_error = ""
        self._hotkey_poll_only = False
        if self._hotkey_gate_enabled():
            self._hotkey_mode_evt.set()

        # 后台陪学观察：本地跟踪题目/停留/草稿/预测状态，并把预备思路注入下次提问
        self.study_tracker: background_study.StudyTracker | None = None
        if bool(cfg.get("background_tutor_enabled", True)):
            try:
                self.study_tracker = background_study.StudyTracker(
                    BACKGROUND_STUDY_PATH,
                    ttl_s=float(cfg.get("background_context_ttl_s", 300.0)),
                )
            except Exception as exc:
                log(f"后台陪学观察初始化失败（忽略）：{exc}")

        # r11：待机帧/预思考本地缓存（纯离线，命中即复用最新帧与已备思路，跳过冷启动串行等待）
        self.prethink = prethink_cache.PrethinkCache(
            ttl_s=float(cfg.get("background_context_ttl_s", 300.0)))
        # r11：右侧题干题区跟踪状态机（失败沿用 last_good 并如实标注徽标）
        self.region_tracker = region_tracker.RegionTracker(
            ttl_s=float(cfg.get("region_fallback_ttl_s", 20.0)))
        self._last_region_preview_at = 0.0
        self._focus_qid = ""  # r11：当前跟踪题目标题号，换题/观察刷新后同步给右侧题区预览

        self._ask_gen = 0
        self._last_visual: dict[str, str] = {}   # 会话 -> 上次发给模型的题图指纹（同图追问不再重复发图）
        self._ask_lock = threading.Lock()
        self._solving = False
        self._pending_question: str | None = None
        self._pending_session_id: str | None = None
        self._solve_state_lock = threading.Lock()
        self._req_seq = 0
        self._req_active: dict[str, Any] | None = None
        self.solver = ThreadPoolExecutor(max_workers=4, thread_name_prefix="board-solve")
        self.asr_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="board-asr")
        self.partial_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="board-partial")

        self._last_camera_spawn = 0.0
        self._last_camera_spawn_wait_log = 0.0
        self._camera_lock = threading.Lock()
        self.idle_busy = False
        # 空闲看卷只看“有没有动”：画面静止就不调用 API；只有动过且停下来后才看一次。
        self.page_summary = ""
        self._idle_anchor: np.ndarray | None = self._load_idle_state()
        self._idle_motion_active = False
        self._idle_last_motion_at = 0.0
        self._idle_motion_started_at = 0.0
        self._idle_last_scan_at = 0.0
        self._idle_cooldown_s = float(cfg.get("idle_min_interval_s", 30))
        self._next_idle_due = time.time() + float(cfg.get("idle_first_scan_delay_s", 5))
        self.usage_events: deque[dict[str, Any]] = deque(maxlen=500)
        self._load_recent_usage()
        # 静默式上行状态（后台定时把卷面截图作上下文准备；失败静默，不干扰主流程）
        self.last_silent_upload_at: float = 0.0
        self.last_silent_status: str = "off"
        self._memory_lock = threading.RLock()
        self.memory = self._load_memory()
        if not MEMORY_MD_PATH.exists():
            self._save_memory()
        self._threads: list[threading.Thread] = []
        self._audio_thread_handle: threading.Thread | None = None

    # ---- events
    def _http(self) -> httpx.Client:
        """复用同一个 httpx.Client（keep-alive 连接池），省去每次请求的 TCP/TLS 握手。"""
        c = getattr(self, "_http_client", None)
        if c is None or getattr(c, "is_closed", False):
            lock = getattr(self, "_http_lock", None)
            if lock is None:
                lock = threading.Lock()
                self._http_lock = lock
            with lock:
                c = getattr(self, "_http_client", None)
                if c is None or getattr(c, "is_closed", False):
                    c = httpx.Client(
                        timeout=httpx.Timeout(40.0, connect=10.0),
                        limits=httpx.Limits(max_connections=8, max_keepalive_connections=4, keepalive_expiry=120.0),
                    )
                    self._http_client = c
        return c

    def _emit(self, name: str, **data: Any) -> None:
        fn = self.cb.get(name)
        if fn is None:
            return
        try:
            fn(**data)
        except Exception as exc:
            log(f"callback {name} 异常: {exc}")

    def set_state(self, state: str, detail: str = "") -> None:
        self.state = state
        self.state_detail = detail
        self._emit("state", state=state, detail=detail)

    def _stage(self, stage: str, detail: str = "") -> None:
        """第三轮：五阶段“上传下达”状态流（真实事件驱动，非假动画）。
        stage ∈ receive(接收) / convert(转换) / process(处理) / downlink(下发) / execute(执行) / idle(静止)。"""
        if stage == "idle":
            self._emit("stage", stage="idle", detail=detail)
            return
        log(f"[stage] {stage} {detail}".rstrip())
        self._emit("stage", stage=stage, detail=detail)

    def _load_recent_usage(self) -> None:
        try:
            if not BOARD_USAGE_PATH.exists():
                return
            cutoff = time.time() - 26 * 3600
            for line in BOARD_USAGE_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[-1500:]:
                try:
                    rec = json.loads(line)
                    if float(rec.get("ts", 0)) >= cutoff:
                        self.usage_events.append(rec)
                except Exception:
                    continue
        except Exception:
            pass

    def usage_costs(self) -> tuple[float, float]:
        now = time.time()
        day0 = _dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        last_hour = sum(float(r.get("cost_cny", 0)) for r in self.usage_events if float(r.get("ts", 0)) >= now - 3600)
        today = sum(float(r.get("cost_cny", 0)) for r in self.usage_events if float(r.get("ts", 0)) >= day0)
        return last_hour, today

    def _record_usage(self, kind: str, usage: dict[str, Any], latency: float) -> None:
        prompt = int(usage.get("prompt_tokens") or 0)
        completion = int(usage.get("completion_tokens") or 0)
        # 标准价：输入 ¥1/M、输出 ¥4/M（周末夜间半价、工作日高峰翻倍未计入）
        cost = prompt * 1.0 / 1_000_000 + completion * 4.0 / 1_000_000
        rec = {
            "ts": time.time(), "kind": kind, "model": self.model,
            "prompt_tokens": prompt, "completion_tokens": completion,
            "cost_cny": round(cost, 6), "latency_s": round(latency, 2),
        }
        self.usage_events.append(rec)
        try:
            with BOARD_USAGE_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
        self._emit("usage", record=rec)

    # ---- 每次提问的独立日志（requests.log / requests.jsonl）
    def _write_request_log(self, rec: dict[str, Any]) -> None:
        rec = dict(rec)
        rec.setdefault("ts", time.time())
        rec.setdefault("time", _dt.datetime.fromtimestamp(float(rec["ts"])).strftime("%Y-%m-%d %H:%M:%S"))
        try:
            with REQUESTS_JSONL_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception as exc:
            log(f"写 requests.jsonl 失败: {exc}")
        try:
            rid = rec.get("id", "-")
            ev = rec.get("event", "")
            q = str(rec.get("question") or "").replace("\n", " ")
            if ev == "ask":
                line = f"[{rec['time']}] #{rid} 提问：{q}"
            elif ev == "session":
                line = f"[{rec['time']}] {rec.get('text', '')}"
            elif ev == "queued":
                line = f"[{rec['time']}] #{rid} 排队：{q}（上一个解答还在进行，已保留，稍后自动处理）"
            elif ev == "result":
                line = (f"[{rec['time']}] #{rid} 成功 | {rec.get('mode') or '-'} | "
                        f"{float(rec.get('latency_s') or 0):.2f}s | {int(rec.get('answer_chars') or 0)}字 | "
                        f"¥{float(rec.get('cost_cny') or 0):.4f} | {rec.get('image') or '-'} | 问：{q}")
            elif ev == "synthesis":
                line = (f"[{rec['time']}] {rec.get('session_id') or '-'} 整段打通完成 | "
                        f"{float(rec.get('latency_s') or 0):.2f}s | {int(rec.get('answer_chars') or 0)}字 | "
                        f"¥{float(rec.get('cost_cny') or 0):.4f} | 会话合并：{q}")
            elif ev == "synthesis_failed":
                line = (f"[{rec['time']}] {rec.get('session_id') or '-'} 整段打通失败 | "
                        f"{float(rec.get('latency_s') or 0):.2f}s | 原因：{rec.get('error') or '未知'} | 会话合并：{q}")
            else:
                line = (f"[{rec['time']}] #{rid} 失败 | {float(rec.get('latency_s') or 0):.2f}s | "
                        f"原因：{rec.get('error') or '未知'} | 问：{q}")
            atts = rec.get("attempts") or []
            if atts and ev != "ask":
                line += " | 尝试：" + "；".join(str(a) for a in atts[-4:])
            with REQUESTS_LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception as exc:
            log(f"写 requests.log 失败: {exc}")

    def _note_attempt(self, label: str, target: dict[str, Any] | None = None) -> None:
        req = target if target is not None else self._req_active
        if req is not None:
            req.setdefault("attempts", []).append(str(label)[:260])

    def _finish_request(self, status: str, *, mode: str = "", answer_chars: int = 0,
                        latency_s: float = 0.0, usage: dict[str, Any] | None = None, error: str = "") -> None:
        req = self._req_active
        if not req:
            return
        self._req_active = None
        usage = usage or {}
        prompt = int(usage.get("prompt_tokens") or 0)
        completion = int(usage.get("completion_tokens") or 0)
        rec = {
            "event": "result" if status == "ok" else "failed",
            "status": status,
            "id": req.get("id"),
            "question": req.get("question"),
            "mode": mode,
            "answer_chars": int(answer_chars),
            "latency_s": round(float(latency_s), 2),
            "usage": usage,
            "cost_cny": round(prompt * 1e-6 + completion * 4e-6, 6),
            "image": req.get("image", ""),
            "attempts": req.get("attempts", []),
            "qtype": req.get("qtype", ""),
            "visual": req.get("visual", ""),
            "kb_hits": int(req.get("kb_hits") or 0),
            "prethink_cache_hit": bool(req.get("prethink_cache_hit")),
            "frame_source": str(req.get("frame_source") or ""),
            "timing": {"frame_s": round(float(req.get("t_frame") or 0) - float(req.get("t_ask") or 0), 3),
                       "first_s": round(float(req.get("t_first") or 0) - float(req.get("t_ask") or 0), 3)},
            "error": str(error)[:500],
        }
        self._write_request_log(rec)

    # ---- 长期记忆（本地沉淀；每次提问自动注入 system prompt）
    def _default_memory(self) -> dict[str, Any]:
        return {"version": 1, "next_id": 1, "rules": [], "patterns": {}}

    def _load_memory(self) -> dict[str, Any]:
        try:
            if MEMORY_PATH.exists():
                data = json.loads(MEMORY_PATH.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(data, dict):
                    data.setdefault("rules", [])
                    data.setdefault("patterns", {})
                    data.setdefault("next_id", len(data["rules"]) + 1)
                    return data
        except Exception as exc:
            log(f"读取长期记忆失败（忽略，用空记忆）: {exc}")
        return self._default_memory()

    @staticmethod
    def _norm_mem(text: str) -> str:
        return re.sub(r"[\s，。！？、,.!?：:；;\"'“”‘’（）()\-]+", "", str(text or "")).lower()

    def _memory_rules(self) -> list[str]:
        with self._memory_lock:
            return [str(r.get("text") or "").strip() for r in self.memory.get("rules", [])
                    if r.get("active", True) and str(r.get("text") or "").strip()]

    def memory_count(self) -> int:
        return len(self._memory_rules())

    def _save_memory(self) -> None:
        try:
            MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = MEMORY_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.memory, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, MEMORY_PATH)
            rules = [r for r in self.memory.get("rules", []) if r.get("active", True)]
            stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            lines = [
                "# AITutorAir 长期记忆",
                "",
                f"最后更新：{stamp}　共 {len(rules)} 条",
                "",
                f"每次向 deepseek-flash 提问时，这里的内容会自动加进系统提示词；由 `{MEMORY_PATH.name}` 管理。",
                "语音说“记住：……”新增，说“忘记：关键词”删除；同类要求重复 3 次也会自动沉淀。",
                "",
            ]
            if not rules:
                lines.append("（暂无长期记忆）")
            for r in rules:
                src = {"user": "你指定", "auto": "自动沉淀"}.get(str(r.get("source") or ""), "记录")
                lines.append(f"- [{str(r.get('created') or '')[:16]} · {src}] {r.get('text', '')}")
            MEMORY_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except Exception as exc:
            log(f"保存长期记忆失败: {exc}")

    def _add_memory_rule(self, text: str, source: str, *, save: bool = True) -> tuple[dict[str, Any] | None, bool]:
        text = re.sub(r"\s+", " ", str(text or "")).strip(" ：:，,。")
        if len(text) < 2:
            return None, False
        norm = self._norm_mem(text)
        now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._memory_lock:
            rules = self.memory.setdefault("rules", [])
            for r in rules:
                if not r.get("active", True):
                    continue
                rn = self._norm_mem(r.get("text") or "")
                if norm == rn or (len(norm) >= 5 and len(rn) >= 5 and (norm in rn or rn in norm)) or \
                        difflib.SequenceMatcher(None, norm, rn).ratio() >= 0.9:
                    r["last_seen"] = now
                    r["count"] = int(r.get("count") or 1) + 1
                    if source == "user":
                        r["source"] = "user"
                    if save:
                        self._save_memory()
                    return r, False
            rid = int(self.memory.get("next_id") or 1)
            self.memory["next_id"] = rid + 1
            rule = {"id": rid, "text": text, "source": source, "created": now,
                    "last_seen": now, "count": 1, "active": True}
            rules.append(rule)
            if save:
                self._save_memory()
            return rule, True

    def _forget_memory(self, query: str) -> list[str]:
        q = self._norm_mem(query)
        if not q:
            return []
        removed: list[str] = []
        with self._memory_lock:
            for r in self.memory.get("rules", []):
                if not r.get("active", True):
                    continue
                rn = self._norm_mem(r.get("text") or "")
                if q in rn or rn in q or difflib.SequenceMatcher(None, q, rn).ratio() >= 0.72:
                    r["active"] = False
                    removed.append(str(r.get("text") or ""))
            if removed:
                self._save_memory()
        return removed

    @staticmethod
    def _parse_memory_command(text: str) -> tuple[str, str] | None:
        raw = str(text or "").strip()
        m = re.match(r"^(?:请|帮我)?(?:长期)?(?:记住|记下来|记一下)\s*[：:，,]?\s*(.+)$", raw)
        if m and len(m.group(1).strip()) >= 2:
            return "remember", m.group(1).strip()
        m = re.match(r"^(?:请|帮我)?(?:把|将)(?:这个|这句|这条|这句话)?(?:长期)?(?:记下来|记住|记一下)\s*[：:，,]?\s*(.+)$", raw)
        if m and len(m.group(1).strip()) >= 2:
            return "remember", m.group(1).strip()
        m = re.match(r"^(?:请|帮我)?(?:长期)?(?:忘掉|忘记|删除记忆|删掉记忆)\s*[：:，,]?\s*(.+)$", raw)
        if m and len(m.group(1).strip()) >= 1:
            return "forget", m.group(1).strip()
        if re.match(r"^(?:以后|今后|往后|从今以后)(?!再说)", raw) and len(raw) >= 6:
            return "remember", raw.strip("。！! ")
        return None

    def _handle_memory_command(self, question: str) -> tuple[bool, str]:
        cmd = self._parse_memory_command(question)
        if not cmd:
            return False, ""
        kind, content = cmd
        if kind == "remember":
            rule, created = self._add_memory_rule(content, "user")
            if rule is None:
                return True, "### 已收到\n要记住的内容太短，没听清，请再说一次，例如：“记住：以后解题先给思路再给答案”。"
            log(f"长期记忆+（{'新增' if created else '已存在'}）：{rule['text']}（共 {self.memory_count()} 条）")
            note = "已写入长期记忆，以后每次提问都会自动带上它。" if created else "这条之前已经记过了，已更新记录。"
            return True, f"### 已记住\n**{rule['text']}**\n\n{note}（当前共 {self.memory_count()} 条）"
        removed = self._forget_memory(content)
        if removed:
            log(f"长期记忆-：{removed}（剩 {self.memory_count()} 条）")
            body = "\n".join(f"- 已忘记：{x}" for x in removed)
            return True, f"### 已忘记\n{body}\n\n当前还剩 {self.memory_count()} 条长期记忆。"
        return True, f"### 没找到\n没有找到包含“{content}”的长期记忆，当前共 {self.memory_count()} 条。"

    @staticmethod
    def _looks_like_habit_requirement(question: str) -> bool:
        """只有带“以后/每次/不要/默认…”这类长期要求口吻的句子才值得自动沉淀；
        普通题目、ASR 噪声、累积的补充追问都不能沉淀成长期记忆。"""
        q = str(question or "").strip()
        if len(q) < 4 or len(q) > 90:
            return False
        if "补充要求" in q or "这是学生对上一问的补充" in q:
            return False
        if re.match(r"^[呃嗯啊哦额]+", q):
            return False
        return bool(re.search(
            r"(以后|今后|往后|从今以后|每次|每次都|每次我|记住|记下来|不要|不许|禁止|别再|默认|习惯|总是|一直|每当|下次|请用|改成|统一|都要|必须|只给|只讲|只要|先给)",
            q))

    def _note_question_pattern(self, question: str) -> None:
        """记录提问模式：同一类长期要求 14 天内重复达到阈值（默认 3 次）就自动沉淀为长期规则。"""
        if not bool(self.cfg.get("memory_auto_learn", True)):
            return
        question = re.split(r"[。\n]*补充要求[：:]", str(question or ""))[0].strip()
        if not self._looks_like_habit_requirement(question):
            return
        norm = self._norm_mem(question)
        norm = re.sub(r"\d+", "#", norm)
        if len(norm) < 4:
            return
        now = time.time()
        promoted_text = ""
        with self._memory_lock:
            pats = self.memory.setdefault("patterns", {})
            # 清理超过 30 天没再出现的模式，避免文件无限膨胀
            for k in [k for k, v in pats.items() if now - float(v.get("last", 0)) > 30 * 86400]:
                pats.pop(k, None)
            if len(pats) > 300:
                oldest = sorted(pats.items(), key=lambda kv: float(kv[1].get("last", 0)))[:50]
                for k, _ in oldest:
                    pats.pop(k, None)
            key = norm
            if key not in pats:
                for k in pats:
                    if difflib.SequenceMatcher(None, k, norm).ratio() >= 0.86:
                        key = k
                        break
            ent = pats.setdefault(key, {"text": question.strip(), "count": 0, "first": now, "last": now, "promoted": False})
            if now - float(ent.get("first", now)) > 14 * 86400:
                ent["first"] = now
                ent["count"] = 0
                ent["promoted"] = False
            ent["count"] = int(ent.get("count") or 0) + 1
            ent["last"] = now
            ent["text"] = question.strip()
            threshold = int(self.cfg.get("memory_repeat_threshold", 3))
            if not ent.get("promoted") and ent["count"] >= threshold:
                ent["promoted"] = True
                promoted_text = f"学生经常要求：{question.strip()[:80]}（已重复 {ent['count']} 次，回答时请主动按这个习惯做）"
                _, created = self._add_memory_rule(promoted_text, "auto", save=False)
                if not created:
                    promoted_text = ""
            self._save_memory()
        if promoted_text:
            log(f"长期记忆自动沉淀（同类要求重复 {ent['count']} 次）：{promoted_text}（共 {self.memory_count()} 条）")

    # ---- idle persistence + motion detection（静止不上传）
    def _load_idle_state(self) -> np.ndarray | None:
        try:
            if not IDLE_STATE_PATH.exists():
                return None
            data = json.loads(IDLE_STATE_PATH.read_text(encoding="utf-8", errors="ignore"))
            summary = str(data.get("summary") or "").strip()
            raw = base64.b64decode(str(data.get("small_b64") or ""))
            arr = np.frombuffer(raw, dtype=np.uint8)
            # “未看到试卷”不作为可复用摘要：重启后若画面里有纸，应重新识别一次
            if arr.size == 64 * 36 and summary and summary != "未看到试卷":
                self.page_summary = summary
                return arr.astype(np.float32).reshape(36, 64)
        except Exception as exc:
            log(f"读取空闲状态失败（忽略）: {exc}")
        return None

    def _save_idle_state(self, small: np.ndarray | None) -> None:
        try:
            payload: dict[str, Any] = {"ts": time.time(), "summary": self.page_summary}
            if small is not None:
                payload["small_b64"] = base64.b64encode(
                    np.clip(small, 0, 255).astype(np.uint8).tobytes()
                ).decode("ascii")
            tmp = IDLE_STATE_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, IDLE_STATE_PATH)
        except Exception as exc:
            log(f"保存空闲状态失败: {exc}")

    @staticmethod
    def _page_likely_present(fr: Frame) -> bool:
        """本地粗判镜头里是否可能有纸面：纯黑/被挡/纯色墙返回 False，手写纸（即使偏亮）返回 True。"""
        try:
            g = cv2.cvtColor(fr.im, cv2.COLOR_BGR2GRAY)
            h, w = g.shape[:2]
            roi = g[int(h * 0.08): int(h * 0.96), int(w * 0.10): int(w * 0.90)]
            if roi.size == 0:
                return False
            mean = float(roi.mean())
            std = float(roi.std())
            return mean >= 35.0 and std >= 8.0
        except Exception:
            return True

    def _idle_moved(self, prev: np.ndarray, cur: np.ndarray) -> bool:
        """比较两帧 64x36 小图：只有真正有运动/纸面变化才算 moved，滤掉噪声和整体亮度漂移。"""
        try:
            a = prev.astype(np.float32)
            b = cur.astype(np.float32)
            a = a - float(a.mean())
            b = b - float(b.mean())
            d = np.abs(a - b)
            mad = float(d.mean()) / 255.0
            frac = float((d > 14.0).mean())
            return (mad >= float(self.cfg.get("idle_motion_mad", 0.012))
                    or frac >= float(self.cfg.get("idle_motion_changed_frac", 0.02)))
        except Exception:
            return True

    # ---- lifecycle
    def start(self, camera: bool = True, audio: bool = True) -> None:
        if bool(self.cfg.get("kb_enabled", True)):
            self._spawn(kb.warm_up, "kb-warmup")
        self._spawn(self._preload_asr, "asr-preload")
        if camera:
            self._ensure_camera_inline()
            self._spawn(self._frame_loop, "frame-sampler")
            deadline = time.time() + 6.0
            while time.time() < deadline and self.latest_frame is None and not self.stop_evt.is_set():
                time.sleep(0.1)
        if audio:
            self._spawn(self._audio_loop, "audio-loop")
            try:
                self._sync_hotkey_settings()
            except Exception as exc:
                log(f"启动热键监听失败（忽略）：{exc}")
        if camera and self.enable_idle:
            self._spawn(self._idle_loop, "idle-watch")
        if camera and bool(self.cfg.get("silent_upload_enabled", False)):
            self._spawn(self._silent_loop, "silent-context")
        self.set_state("paused" if self.paused else "idle",
                       "已暂停" if self.paused else self._idle_wait_detail())

    def _spawn(self, fn: Callable[..., Any], name: str) -> None:
        t = threading.Thread(target=fn, name=name, daemon=True)
        t.start()
        self._threads.append(t)
        if name == "audio-loop":
            self._audio_thread_handle = t

    def shutdown(self) -> None:
        self.stop_evt.set()
        try:
            self._stop_hotkey_monitor()
        except Exception:
            pass
        self._cancel_session_timer()
        sid = getattr(self, "_current_session_id", None)
        if sid and self.store:
            try:
                self.store.close_session(sid, "shutdown")
            except Exception:
                pass
        try:
            self.solver.shutdown(wait=False, cancel_futures=True)
            self.asr_exec.shutdown(wait=False, cancel_futures=True)
            self.partial_exec.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        try:
            hc = getattr(self, "_http_client", None)
            if hc is not None and not hc.is_closed:
                hc.close()
        except Exception:
            pass
        # 注意：不结束 CameraBridge。它已获得 macOS 相机授权，常驻后台复用，
        # 这样反复开关解题板不会重新触发“授权访问摄像头”的弹窗。

    @staticmethod
    def _camera_running() -> bool:
        try:
            res = subprocess.run(["/usr/bin/pgrep", "-x", "CameraBridge"], capture_output=True, text=True, timeout=3)
            return res.returncode == 0 and bool(res.stdout.strip())
        except Exception:
            return False

    def _ensure_camera_inline(self) -> bool:
        with self._camera_lock:
            return self._ensure_camera_locked()

    def _ensure_camera_locked(self) -> bool:
        jpg = CAMDIR / "latest.jpg"
        now = time.time()
        try:
            mtime = jpg.stat().st_mtime if jpg.exists() else 0.0
        except Exception:
            mtime = 0.0
        if mtime and (now - mtime) < 3.0:
            return True
        stale_for = (now - mtime) if mtime > 0 else 999.0
        running = self._camera_running()
        # 进程还活着但最新帧已经超过 6 秒没刷新（休眠唤醒/相机被抢后 AVFoundation 会卡死）：
        # 自动结束这个僵死进程再拉一个新的。同一二进制、同一路径，TCC 授权沿用，不会再弹窗。
        if running and stale_for > 6.0 and (now - self._last_camera_spawn) >= 12.0:
            log(f"CameraBridge 画面已 {stale_for:.0f}s 未刷新，自动重启摄像头进程")
            try:
                subprocess.run(["/usr/bin/pkill", "-x", "CameraBridge"], timeout=3, capture_output=True)
            except Exception:
                pass
            time.sleep(0.8)
            running = False
            self._last_camera_spawn = 0.0
        if running:
            if now - self._last_camera_spawn_wait_log >= 10.0:
                self._last_camera_spawn_wait_log = now
                log(f"CameraBridge 在运行但画面 {stale_for:.0f}s 未更新，等待恢复…")
            return False
        if now - self._last_camera_spawn < 12.0:
            return False
        self._last_camera_spawn = now
        if not CAMERA_APP.exists():
            self._emit("error", message="摄像头桥接 App 不存在，请重新构建 tutor/camera")
            return False
        try:
            # 不加 -n：LaunchServices 复用同一个 CameraBridge 身份，TCC 相机授权才不会反复询问
            spawn_args = [
                "/usr/bin/open", "-g", str(CAMERA_APP), "--args",
                "--out", str(CAMDIR),
                "--fps", str(self.cfg.get("camera_full_fps", 0.5)),
                "--preview-fps", str(self.cfg.get("camera_preview_fps", 2)),
                "--preview-width", str(self.cfg.get("camera_preview_width", 800)),
                "--preview-quality", str(self.cfg.get("camera_preview_quality", 0.72)),
                "--width", "auto",
                "--quality", str(self.cfg.get("camera_quality", 0.92)),
            ]
            dev_id = str(self.cfg.get("camera_device_id", "") or "").strip()
            if dev_id:
                spawn_args += ["--device", dev_id]
            subprocess.run(spawn_args, timeout=8, capture_output=True)
            log("已请求启动 CameraBridge" + (f"（指定摄像头 {dev_id}）" if dev_id else "（自动优先外置/朝下）"))
        except Exception as exc:
            log(f"启动 CameraBridge 失败: {exc}")
            return False
        for _ in range(24):
            if self.stop_evt.is_set():
                return False
            time.sleep(0.25)
            try:
                if jpg.exists() and (time.time() - jpg.stat().st_mtime) < 2.0:
                    log("CameraBridge 画面已就绪")
                    return True
            except Exception:
                pass
        return False

    # ---- 摄像头枚举与切换（顶部“摄像头”选择键）
    def list_camera_devices(self) -> dict[str, Any]:
        """读取当前摄像头清单（优先 devices.json；没有时让 CameraBridge --list 枚举一次）。"""
        info: dict[str, Any] = {"devices": [], "selected_id": "", "selected_name": "", "selected_auto": True}
        try:
            if CAMERA_DEVICES_PATH.exists():
                data = json.loads(CAMERA_DEVICES_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("devices"), list):
                    info.update(data)
                    return info
        except Exception:
            pass
        exe = CAMERA_APP / "Contents" / "MacOS" / "CameraBridge"
        try:
            if exe.exists():
                res = subprocess.run([str(exe), "--list", "--out", str(CAMDIR)],
                                     timeout=4, capture_output=True, text=True)
                if res.returncode == 0 and res.stdout.strip():
                    data = json.loads(res.stdout.strip().splitlines()[-1])
                    if isinstance(data, dict) and isinstance(data.get("devices"), list):
                        info.update(data)
        except Exception as exc:
            log(f"枚举摄像头失败（忽略）：{exc}")
        return info

    def set_camera(self, device_id: str, device_name: str = "") -> None:
        """切换摄像头：空字符串=自动（外置/朝下优先，不选内建自拍）；否则保存 uniqueID 并重启桥接。"""
        device_id = (device_id or "").strip()
        self.cfg["camera_device_id"] = device_id
        self.cfg["camera_device_name"] = device_name if device_id else ""
        try:
            cur: dict[str, Any] = {}
            if BOARD_CONFIG_PATH.exists():
                cur = json.loads(BOARD_CONFIG_PATH.read_text(encoding="utf-8"))
            cur["camera_device_id"] = device_id
            cur["camera_device_name"] = self.cfg["camera_device_name"]
            BOARD_CONFIG_PATH.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            log(f"保存摄像头选择失败（忽略）：{exc}")
        # 换了视角：清空旧画面的锚点与纸面摘要，按新画面重新看卷
        try:
            self._idle_anchor = None
            self.page_summary = ""
            self._idle_cooldown_s = float(self.cfg.get("idle_min_interval_s", 30))
            self._next_idle_due = time.time() + 2.0
            self._emit("page_summary", text="")
        except Exception:
            pass
        label = device_name or ("自动（外置/朝下优先）" if not device_id else device_id)
        log(f"切换摄像头：{label}（只切换画面；麦克风自动跟随新摄像头，语音监听不中断）")
        self._write_request_log({"event": "camera", "text": f"切换摄像头：{label}"})
        threading.Thread(target=self._switch_camera_worker, args=(device_id,), daemon=True).start()

    def _switch_camera_worker(self, device_id: str) -> None:
        with self._camera_lock:
            try:
                subprocess.run(["/usr/bin/pkill", "-x", "CameraBridge"], timeout=3, capture_output=True)
            except Exception:
                pass
            time.sleep(0.9)
            for name in ("latest.jpg", "meta.json"):
                try:
                    (CAMDIR / name).unlink(missing_ok=True)
                except Exception:
                    pass
            self._last_camera_spawn = 0.0
            self._last_camera_spawn_wait_log = 0.0
            ok = self._ensure_camera_locked()
            # 自动模式下等新摄像头写出 meta.json，拿到实际设备名，麦克风才能跟着它选
            if not str(self.cfg.get("camera_device_name") or "").strip():
                for _ in range(12):
                    if self.stop_evt.is_set():
                        break
                    try:
                        if CAMERA_META_PATH.exists():
                            data = json.loads(CAMERA_META_PATH.read_text(encoding="utf-8"))
                            nm = str(data.get("device") or "").strip()
                            if nm:
                                self.cfg["camera_device_name"] = nm
                                break
                    except Exception:
                        pass
                    time.sleep(0.2)
            label = self.cfg.get("camera_device_name") or (device_id if device_id else "自动")
            log(f"摄像头切换{'完成' if ok else '已请求，等待首帧'}：{label}")
            if bool(self.cfg.get("mic_follow_camera", True)) and not str(self.cfg.get("mic_device_id", "") or "").strip():
                # 让正在运行的音频监听线程关掉旧麦克风，按新摄像头重新选择（不重载 ASR 模型）
                self._mic_restart_evt.set()
                log(f"请求麦克风跟随摄像头重新选择：{label}")

    # ---- camera frames
    def _frame_loop(self) -> None:
        jpg = CAMDIR / "latest.jpg"
        last_mtime = 0.0
        last_stale_check = time.time()
        while not self.stop_evt.is_set():
            try:
                if jpg.exists():
                    mt = jpg.stat().st_mtime
                    if mt != last_mtime:
                        last_mtime = mt
                        data = jpg.read_bytes()
                        arr = np.frombuffer(data, np.uint8)
                        im = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                        if im is not None and im.shape[0] >= 240 and im.shape[1] >= 320:
                            gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                            small = cv2.resize(gray, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32)
                            mid = cv2.resize(gray, (640, 360), interpolation=cv2.INTER_AREA)
                            sharp = float(cv2.Laplacian(mid, cv2.CV_32F).var())
                            fr = Frame(ts=time.time(), data=data, sharp=sharp, small=small, im=im)
                            with self.frames_lock:
                                self.frames.append(fr)
                                self.latest_frame = fr
                            # r11：待机期持续缓存最新帧（唤醒到来直接复用，跳过再抓图）
                            try:
                                self.prethink.record_frame(
                                    base64.b64encode(data).decode("ascii"), sharp=sharp)
                            except Exception:
                                pass
                            # r11：节流刷新右侧题区预览（本地跟踪状态机，失败走兜底/沿用）
                            now_fr = time.time()
                            if now_fr - self._last_region_preview_at >= 0.6:
                                self._last_region_preview_at = now_fr
                                self._region_preview(im, self._focus_qid)
                if time.time() - last_stale_check > 3.0:
                    last_stale_check = time.time()
                    with self.frames_lock:
                        lf = self.latest_frame
                    if lf is None or time.time() - lf.ts > 4.0:
                        _ = self._ensure_camera_inline()
            except Exception as exc:
                log(f"frame loop: {exc}")
            self.stop_evt.wait(0.09)

    def _fresh_frame(self, max_age: float = 2.5) -> Frame | None:
        with self.frames_lock:
            fr = self.latest_frame
        if fr is not None and time.time() - fr.ts <= max_age:
            return fr
        return None

    def _region_preview(self, im: np.ndarray, focus_qid: str = "") -> None:
        """r11：本地题区跟踪 → region_preview 事件；失败沿用 last_good/降级，不空白、不假报整页。"""
        if im is None or getattr(im, "size", 0) == 0:
            return
        try:
            res = self.region_tracker.update(im, focus_qid=focus_qid)
        except Exception as exc:
            log(f"region preview 跟踪失败（忽略）：{exc}")
            return
        jpeg_b64 = ""
        if res.get("jpeg"):
            try:
                jpeg_b64 = base64.b64encode(res["jpeg"]).decode("ascii")
            except Exception:
                jpeg_b64 = ""
        self._emit("region_preview", status=res["status"], badge=res["badge"],
                   note=res["note"], source=res["source"], qid=res.get("qid", ""),
                   jpeg_b64=jpeg_b64, region=list(res["region"]) if res["region"] else None)

    def _select_frame(self) -> Frame | None:
        now = time.time()
        with self.frames_lock:
            frames = list(self.frames)
        if not frames:
            return None
        if now - frames[-1].ts > 3.5:
            return None
        recent = [f for f in frames if f.ts >= now - 3.5 and f.small.mean() > 12]
        if not recent:
            return None
        return max(recent, key=lambda f: f.sharp)

    def _orient_enhance_crop(self, crop_bytes: bytes) -> tuple[bytes, str]:
        """把裁剪出的纸面图自动摆正（0/90/180/270 四向）+ 放大 + 轻度锐化，让模型能看清小字公式。

        方向检测优先用 vision_region.detect_angle/fix_orientation（支持拍反 180° 与横躺 90°/270°）；
        模块不可用时退回旧的行/列投影逻辑。
        """
        try:
            arr = np.frombuffer(crop_bytes, dtype=np.uint8)
            im = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if im is None:
                return crop_bytes, "原裁剪"
            rot = "不旋转"
            if vr is not None:
                try:
                    im, angle = vr.fix_orientation(im)
                    rot = {0: "不旋转", 90: "顺时针转90°摆正", 180: "旋转180°摆正", 270: "逆时针转90°摆正"}.get(
                        int(angle), f"旋转{int(angle)}°摆正")
                except Exception as exc:
                    log(f"vision_region 方向矫正失败（回退不旋转）：{exc}")
            else:
                h, w = im.shape[:2]
                g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                roi = g[int(h * 0.05): int(h * 0.95), int(w * 0.08): int(w * 0.92)]
                bw = (roi < 150).astype(np.float32)
                row_std = float(bw.sum(axis=1).std())
                col_std = float(bw.sum(axis=0).std())
                if col_std > 1e-3 and row_std / col_std > 2.2:
                    def _margin_score(x: np.ndarray) -> float:
                        gg = cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)
                        hh, ww = gg.shape[:2]
                        r2 = gg[int(hh * 0.05): int(hh * 0.95), int(ww * 0.08): int(ww * 0.92)]
                        b2 = (r2 < 150).astype(np.uint8)
                        rs = b2.sum(axis=1).astype(float)
                        thr = max(3.0, float(rs.max()) * 0.12)
                        lefts: list[int] = []
                        rights: list[int] = []
                        for yy in np.where(rs > thr)[0]:
                            xs = np.where(b2[yy] > 0)[0]
                            if len(xs) > 8:
                                lefts.append(int(xs[0]))
                                rights.append(int(xs[-1]))
                        if len(lefts) < 4:
                            return 0.0
                        return float(np.std(rights) - np.std(lefts))
                    ccw = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
                    cw = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
                    if _margin_score(ccw) >= _margin_score(cw):
                        im, rot = ccw, "逆时针摆正"
                    else:
                        im, rot = cw, "顺时针摆正"
            h, w = im.shape[:2]
            long_side = max(h, w)
            target = int(self.cfg.get("crop_long_side", 1500))
            upscaled = False
            if long_side < target:
                sc = target / float(long_side)
                im = cv2.resize(im, (int(w * sc), int(h * sc)), interpolation=cv2.INTER_LANCZOS4 if hasattr(cv2, "INTER_LANCZOS4") else cv2.INTER_CUBIC)
                upscaled = True
            # 4K 原帧裁出的纸面不再暴力锐化（避免光晕/噪点放大）；仅低清放大时轻锐化
            if upscaled or max(im.shape[:2]) <= 1800:
                blur = cv2.GaussianBlur(im, (0, 0), 1.0)
                im = cv2.addWeighted(im, 1.22, blur, -0.22, 0)
            ok, buf = cv2.imencode(".jpg", im, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            if not ok:
                return crop_bytes, rot
            return buf.tobytes(), rot
        except Exception as exc:
            log(f"裁剪图清晰化失败（用原图）: {exc}")
            return crop_bytes, "原裁剪"

    def _frame_images(self, fr: Frame) -> tuple[str, str | None, str]:
        full_b64 = legacy.image_b64(fr.data)
        # 4K 原帧不再压到 1000px：保留纸面裁剪的原始高分辨率给区域二次裁剪；送模型前再按需缩到 ~2200px
        crop, _ = legacy.crop_page_jpeg(fr, quality=92, max_long_side=None)
        img_info = f"整帧{int(fr.im.shape[1])}x{int(fr.im.shape[0])}"
        if crop:
            crop, rot = self._orient_enhance_crop(crop)
            ci = cv2.imdecode(np.frombuffer(crop, np.uint8), cv2.IMREAD_COLOR)
            dims = f"{int(ci.shape[1])}x{int(ci.shape[0])}" if ci is not None else "?"
            img_info = f"整帧+裁剪({rot}·{dims})"
            crop_b64 = legacy.image_b64(crop)
        else:
            crop_b64 = None
        return full_b64, crop_b64, img_info

    def _fit_model_b64(self, b64: str, max_side: int | None = None, quality: int | None = None) -> str:
        """给模型上传前自适应缩小到合理长边/字节（本地区域裁剪仍用原始 4K 高分辨率）。"""
        if not b64:
            return b64
        try:
            max_side = int(max_side or self.cfg.get("vision_model_max_side", 1440))
            if quality is None:
                quality = int(self.cfg.get("vision_model_jpeg_quality", 82))
            raw = base64.b64decode(b64)
            arr = np.frombuffer(raw, np.uint8)
            im = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if im is None:
                return b64
            h, w = im.shape[:2]
            long_side = max(h, w)
            max_bytes = int(self.cfg.get("vision_model_max_bytes", 1_800_000))
            if long_side <= max_side and len(raw) <= max_bytes:
                return b64
            sc = min(1.0, float(max_side) / float(max(1, long_side)))
            if len(raw) > max_bytes:
                sc = min(sc, (float(max_bytes) / float(max(1, len(raw)))) ** 0.5 * 0.96)
            sc = max(0.2, sc)
            nw, nh = max(64, int(w * sc)), max(64, int(h * sc))
            im2 = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", im2, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
            if ok:
                return base64.b64encode(buf.tobytes()).decode("ascii")
        except Exception as exc:
            log(f"模型上传缩放失败（发送原图）：{exc}")
        return b64

    def _prefetch_frame_for_speech(self) -> bool:
        """语音起音即写 capture.request，让 4K 抓拍与 ASR 并行；只写请求文件，不阻塞音频回调。"""
        jpg = CAMDIR / "latest.jpg"
        trig = CAMDIR / "capture.request"
        self._speech_capture_requested_at = 0.0
        try:
            now = time.time()
            if jpg.exists() and (now - jpg.stat().st_mtime) < 0.25:
                return True
            trig.parent.mkdir(parents=True, exist_ok=True)
            trig.write_text(str(now), encoding="utf-8")
            self._speech_capture_requested_at = now
            log("语音起音抓拍预取：已请求新 4K 帧（与语音识别并行）")
            return True
        except Exception as exc:
            log(f"语音起音抓拍预取失败（忽略）：{exc}")
            return False

    def _begin_listening_reply(self) -> None:
        """有声达到阈值：进入接收态并立刻预取 4K 帧（与 ASR 并行，不阻塞音频回调）。"""
        self._emit("transcript", text="", final=False)
        self.set_state("listening", "正在听…")
        self._stage("receive", "听到声音，正在接收")
        self._prefetch_frame_for_speech()

    def _request_fresh_frame(self, timeout: float = 1.4) -> bool:
        """提问瞬间 touch capture.request，让 CameraBridge 下一帧立刻写一张最新 4K（不等 1fps 节拍）。"""
        jpg = CAMDIR / "latest.jpg"
        trig = CAMDIR / "capture.request"
        try:
            # 语音起音阶段已预取且新帧已落盘：直接复用，不再等第二次抓拍（把 0.4s 藏在 ASR 期间）
            req_at = float(getattr(self, "_speech_capture_requested_at", 0.0) or 0.0)
            if req_at and self._speech_t0 and jpg.exists():
                mt = jpg.stat().st_mtime
                if mt >= req_at - 0.05 and (time.time() - self._speech_t0) <= 15.0:
                    self._speech_capture_requested_at = 0.0  # 只消费一次，避免后续打字/新问题误用旧帧
                    log("复用语音起音阶段预取的 4K 帧（跳过二次等待）")
                    return True
            before = jpg.stat().st_mtime if jpg.exists() else 0.0
            trig.parent.mkdir(parents=True, exist_ok=True)
            trig.write_text(str(time.time()), encoding="utf-8")
        except Exception:
            return False
        deadline = time.time() + max(0.2, timeout)
        while time.time() < deadline:
            try:
                if jpg.exists() and jpg.stat().st_mtime > before:
                    time.sleep(0.12)  # 等 _frame_loop 解码并放入缓存
                    return True
            except Exception:
                pass
            time.sleep(0.04)
        return False

    # ---- idle watching
    def _idle_decide(self, now: float, moved: bool) -> str:
        """运动门控决策（纯状态机，便于离线测试）：
        - 运动中：首次运动约 0.8s 后先传一张，之后每 idle_motion_interval_s(8s) 保持上传；
        - 停稳：安静 idle_settle_s(1.2s) 后补一张清晰的终稿；
        - 静止：默认不再上传（idle_static_heartbeat_s>0 时才按该心跳极慢地上传）。
        """
        motion_iv = max(1.0, float(self.cfg.get("idle_motion_interval_s", 8)))
        settle_s = float(self.cfg.get("idle_settle_s", 1.2))
        first_delay = float(self.cfg.get("idle_motion_first_delay_s", 0.8))
        final_gap = float(self.cfg.get("idle_final_min_gap_s", 1.5))
        static_hb = float(self.cfg.get("idle_static_heartbeat_s", 0))
        # 后台陪学开启后，即使画面静止也按心跳持续观察（默认每 60 秒上传一次；运动时按 min_interval）
        if self.study_tracker is not None:
            static_hb = max(static_hb, float(self.cfg.get("background_observe_heartbeat_s", 60.0)))
        if moved:
            if not self._idle_motion_active:
                self._idle_motion_active = True
                self._idle_motion_started_at = now
            self._idle_last_motion_at = now
            due = self._idle_last_scan_at + motion_iv
            if self._idle_last_scan_at < self._idle_motion_started_at:
                # 从静止进入运动：稍等 first_delay 让画面稳定一点再传；首次运行（last_scan=0）用 first_scan_delay
                delay = float(self.cfg.get("idle_first_scan_delay_s", 5)) if self._idle_last_scan_at <= 0 else first_delay
                due = max(due, self._idle_motion_started_at + delay)
            if now >= due:
                self._idle_last_scan_at = now
                return "scan_motion"
            return "wait"
        if self._idle_motion_active:
            if now - self._idle_last_motion_at < settle_s:
                return "wait"
            if now - self._idle_last_scan_at < final_gap:
                return "wait"
            self._idle_motion_active = False
            self._idle_last_scan_at = now
            return "scan_settled"
        # 静止：默认 0 上传；可选极慢心跳
        if static_hb > 0 and (self._idle_last_scan_at <= 0 or now - self._idle_last_scan_at >= static_hb):
            self._idle_last_scan_at = now
            return "scan_heartbeat"
        return "static"

    def _idle_loop(self) -> None:
        """运动门控的空闲看卷：运动时保持上传（约每8秒一张），静止时不上传，停稳后补一张终稿。"""
        while not self.stop_evt.is_set():
            self.stop_evt.wait(0.4)
            if not self.enable_idle or self.paused or self.state != "idle" or self.idle_busy:
                continue
            now = time.time()
            fr = self._fresh_frame(3.0)
            if fr is None:
                continue
            if not self._page_likely_present(fr):
                self._idle_motion_active = False
                if self.study_tracker is not None:
                    try:
                        self.study_tracker.mark_page_absent(now)
                    except Exception:
                        pass
                if self.page_summary != "未看到试卷":
                    self.page_summary = "未看到试卷"
                    self._idle_anchor = fr.small.copy()
                    self._save_idle_state(fr.small)
                    self._emit("page_summary", text="未看到试卷")
                continue
            # 第一次运行（没有历史锚点）：记下当前画面作为锚点，安静约 1.2 秒后扫描一次
            if self._idle_anchor is None:
                self._idle_anchor = fr.small.copy()
                self._idle_motion_active = True
                self._idle_motion_started_at = now
                self._idle_last_motion_at = now
                continue
            moved = self._idle_moved(self._idle_anchor, fr.small)
            action = self._idle_decide(now, moved)
            if action == "static" or action == "wait":
                continue
            self.idle_busy = True
            try:
                self._idle_scan(fr, reason=action)
            except Exception as exc:
                log(f"idle scan 失败: {exc}")
            finally:
                self.idle_busy = False

    # ---- background study observer --------------------------------------
    def _study_status_text(self) -> str:
        tr = getattr(self, "study_tracker", None)
        if tr is None:
            return ""
        try:
            return tr.status_text()
        except Exception:
            return ""

    def _study_detail_text(self) -> str:
        tr = getattr(self, "study_tracker", None)
        if tr is None:
            return ""
        try:
            return tr.detail_text()
        except Exception:
            return ""

    def _study_prethink_block(self, question: str) -> str:
        tr = getattr(self, "study_tracker", None)
        if tr is None:
            return ""
        try:
            return tr.prompt_block(
                question,
                max_chars=int(self.cfg.get("background_prethink_max_chars", 1400)),
            )
        except Exception:
            return ""

    def _study_analysis_scan(self, fr: Frame, reason: str = "scan_motion") -> None:
        if not self.api_key or self.study_tracker is None:
            return
        full_b64, crop_b64, _img_info = self._frame_images(fr)
        prompt = (
            "你是 AITutorAir 的后台陪学观察器。请观察摄像头里的纸质试卷/书桌画面，"
            "持续记录学生正在做的题目、停留状态、草稿和下一步可用的解题思路。只返回一个合法 JSON 对象，"
            "不要 Markdown 代码围栏，不要额外解释。格式：\n"
            "{\"page_visible\":true,\"page_title\":\"...\",\"focus_question\":\"18\","
            "\"progress_note\":\"...\",\"questions\":[{\"id\":\"18\","
            "\"status\":\"observing|thinking|writing|stuck|no_idea|solved|unknown\","
            "\"scratch\":\"草稿内容简述；没有写无\",\"thought\":\"推测学生当前思路\","
            "\"stuck\":\"可能卡点；没思路写似乎没有思路\",\"quick_hint\":\"若马上提问的第一句苏格拉底式提示，<=60字，不直接给最终答案\","
            "\"angles\":[\"方法一的关键步骤\",\"方法二的关键步骤\"],\"confidence\":0.7}]}\n"
            "要求：\n"
            "1. 把画面里所有可辨认的题目都收进 questions（通常 1–6 道）；题号照抄（如 18 / 第18题 / 三、2）。\n"
            "2. focus_question 是孩子当前最可能正在看/写的那一道（依据笔尖位置、草稿、页面中心或最靠上的未完成题）。\n"
            "3. scratch 描述这道题附近可见的草稿/演算/圈画痕迹；没有草稿写“无”。不要凭空编造。\n"
            "4. thought 推测孩子当前思路（基于草稿与题目）；stuck 判断可能卡在哪一步，若看起来完全没动笔写“似乎没有思路”。\n"
            "5. 每道题给 2–4 条 angles，每条<=50字，是不同解题思路/方法的关键步骤，供稍后快速调用；"
            "quick_hint 只要第一小步提示，不要写最终答案。\n"
            "6. 如果没看到试卷/题目：page_visible=false，questions=[]，不要编题。\n"
            "7. 只写观察到的题目与教学准备，不评价学生人格。"
        )
        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        if full_b64:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + full_b64}})
        if crop_b64:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + crop_b64}})
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": "你负责持续、安静地观察纸质试卷并提前准备教学思路；只输出 JSON。"},
                         {"role": "user", "content": content}],
            "max_tokens": int(self.cfg.get("background_analysis_max_tokens", 1000)),
            "temperature": 0.1,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        t0 = time.time()
        last_err = ""
        for _ in range(2):
            try:
                r = self._http().post(self.api_url, headers={"Authorization": "Bearer " + self.api_key},
                                      json=payload, timeout=httpx.Timeout(45.0, connect=8.0))
                if r.status_code == 200:
                    data = r.json()
                    raw_text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    parsed = background_study.parse_analysis(raw_text)
                    if parsed.get("parse_error"):
                        last_err = f"返回不是合法 JSON：{raw_text[:120]!r}"
                    else:
                        parsed["observed_at"] = time.time()
                        self.study_tracker.observe(parsed, time.time())
                        # r11：待机期把各题已备思路/提示写入本地预思考缓存，提问命中即复用
                        try:
                            for q in (parsed.get("questions") or []):
                                if not isinstance(q, dict):
                                    continue
                                self.prethink.prepare(
                                    str(q.get("id") or focus), ideas=q.get("angles"),
                                    quick_hint=q.get("quick_hint"), thought=q.get("thought"),
                                    stuck=q.get("stuck"), frame_b64=full_b64 or crop_b64 or "")
                        except Exception:
                            pass
                        title = str(parsed.get("page_title") or "").strip()
                        focus = str(parsed.get("focus_question") or "").strip()
                        self._focus_qid = focus
                        summary = ("已看卷：" + (title or (f"第{focus}题" if focus else "已识别题目")))
                        self.page_summary = summary
                        self._idle_anchor = fr.small.copy()
                        self._save_idle_state(fr.small)
                        base_cd = float(self.cfg.get("background_observe_min_interval_s",
                                                       self.cfg.get("idle_min_interval_s", 30)))
                        self._idle_cooldown_s = max(2.0, base_cd)
                        self._next_idle_due = time.time() + self._idle_cooldown_s
                        self._record_usage("study_observe", data.get("usage") or {}, time.time() - t0)
                        self._emit("page_summary", text=title or summary)
                        self._emit("study_progress", status=self._study_status_text(),
                                   detail=self._study_detail_text())
                        log(f"study observe ok [{reason}] ({time.time()-t0:.1f}s): {summary} · "
                            f"{self._study_status_text()}")
                        return
                last_err = f"HTTP {r.status_code}: {r.text[:180]}"
            except Exception as exc:
                last_err = str(exc)[:180]
            payload.pop("thinking", None)
            payload["max_tokens"] = max(int(payload.get("max_tokens", 800)), 1400)
        self._idle_anchor = fr.small.copy()
        self._next_idle_due = time.time() + 60
        log(f"study observe 未成功（稍后重试）: {last_err}")

    def _idle_scan(self, fr: Frame, reason: str = "scan_motion") -> None:
        if not self.api_key:
            self._emit("error", message="未找到 DeepSeek API Key")
            self._next_idle_due = time.time() + 60
            return
        if self.study_tracker is not None:
            try:
                self._study_analysis_scan(fr, reason)
            except Exception as exc:
                log(f"后台陪学观察失败（忽略）：{exc}")
            return
        full_b64, crop_b64, _img_info = self._frame_images(fr)
        content: list[dict[str, Any]] = [
            {"type": "text", "text": "看看现在的纸面：用一句不超过35字的中文回答，格式为“已看卷：<标题或可见题号>”。如果没看到纸面试卷，只答“未看到试卷”。不要解题。"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + full_b64}},
        ]
        if crop_b64:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + crop_b64}})
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": "你负责快速看摄像头里的纸质试卷，只做巡查，不解题，不寒暄。"},
                         {"role": "user", "content": content}],
            "max_tokens": int(self.cfg.get("idle_scan_max_tokens", 200)),
            "temperature": 0.1,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        t0 = time.time()
        last_err = ""
        for _ in range(2):
            try:
                r = self._http().post(self.api_url, headers={"Authorization": "Bearer " + self.api_key}, json=payload,
                                      timeout=httpx.Timeout(35.0, connect=8.0))
                if r.status_code == 200:
                    data = r.json()
                    text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    text = re.sub(r"\s+", " ", text)
                    text = re.sub(r"^已看卷[：:]\s*", "", text).strip()[:80]
                    if text:
                        prev_summary = self.page_summary
                        self.page_summary = text
                        self._idle_anchor = fr.small.copy()
                        self._save_idle_state(fr.small)
                        base_cd = float(self.cfg.get("idle_min_interval_s", 30))
                        max_cd = float(self.cfg.get("idle_max_cooldown_s", 180))
                        if text == prev_summary and text != "未看到试卷":
                            # 内容没变（比如只是手/身体晃了一下）：指数退避，越看越省
                            self._idle_cooldown_s = min(max_cd, max(base_cd, self._idle_cooldown_s * 2))
                        else:
                            self._idle_cooldown_s = base_cd
                        self._next_idle_due = time.time() + self._idle_cooldown_s
                        self._record_usage("idle", data.get("usage") or {}, time.time() - t0)
                        self._emit("page_summary", text=text)
                        log(f"idle scan ok [{reason}] ({time.time()-t0:.1f}s): {text}")
                        return
                last_err = f"HTTP {r.status_code}: {r.text[:160]}"
            except Exception as exc:
                last_err = str(exc)[:160]
            payload.pop("thinking", None)
            payload["max_tokens"] = max(int(payload.get("max_tokens", 200)), 500)
        # 失败也不连环重试：等下一次画面真正变化再扫
        self._idle_anchor = fr.small.copy()
        self._next_idle_due = time.time() + 60
        log(f"idle scan 未成功: {last_err}")

    # ---- 静默式上行（后台上下文准备，不主动回答）----
    def _silent_interval(self) -> float:
        """静默上行间隔：context_keeper 就绪时用其 recommended_interval_seconds()，否则回退配置默认 60s。"""
        try:
            if _context_keeper_mod is not None and hasattr(_context_keeper_mod, "recommended_interval_seconds"):
                return float(_context_keeper_mod.recommended_interval_seconds())
        except Exception:
            pass
        return float(self.cfg.get("silent_upload_interval_s", 60))

    def _resolve_provider(self) -> dict[str, str]:
        """解析当前服务商端点/密钥/模型；providers 模块就绪时由其接管，否则用内置 DeepSeek 配置。"""
        url, key, model = self.api_url, self.api_key, self.model
        try:
            if _providers_mod is not None and hasattr(_providers_mod, "resolve_provider"):
                pr = _providers_mod.resolve_provider(self.cfg)
                if isinstance(pr, dict):
                    url = str(pr.get("api_url") or pr.get("url") or url)
                    key = str(pr.get("api_key") or pr.get("key") or key)
                    model = str(pr.get("model") or model)
        except Exception:
            pass
        return {"url": url, "key": key, "model": model}

    def _silent_loop(self) -> None:
        interval = self._silent_interval()
        while not self.stop_evt.is_set():
            self.stop_evt.wait(max(15.0, interval))
            if self.stop_evt.is_set():
                break
            if not bool(self.cfg.get("silent_upload_enabled", False)) or self.paused:
                continue
            try:
                self._silent_upload_once()
            except Exception:
                # 静默上行失败不能干扰主流程：不抛、不刷屏
                self.last_silent_status = "error"

    def _silent_upload_once(self) -> None:
        fr = self._fresh_frame(3.0)
        if fr is None or not self.api_key:
            return
        full_b64, _, _ = self._frame_images(fr)
        if not full_b64:
            return
        provider = self._resolve_provider()
        payload: dict[str, Any] = {
            "model": provider["model"],
            "messages": [
                {"role": "system", "content": "你是学习助手的后台上下文模块。仅静默记住当前卷面可见内容，不主动回答、不解题、不给学生任何提示，一句话以内。"},
                {"role": "user", "content": [
                    {"type": "text", "text": "后台上下文准备：请静默记录当前纸面可见内容。"},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + full_b64}},
                ]},
            ],
            "max_tokens": int(self.cfg.get("silent_upload_max_tokens", 64)),
            "temperature": 0.1,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        t0 = time.time()
        try:
            r = self._http().post(
                provider["url"],
                headers={"Authorization": "Bearer " + provider["key"], "Content-Type": "application/json"},
                json=payload,
                timeout=httpx.Timeout(float(self.cfg.get("silent_upload_timeout_s", 20)), connect=8.0),
            )
            if r.status_code == 200:
                data = r.json()
                self.last_silent_upload_at = time.time()
                self.last_silent_status = "ok"
                self._record_usage("silent", data.get("usage") or {}, time.time() - t0)
            else:
                self.last_silent_status = "error"
        except Exception:
            self.last_silent_status = "error"
        self._emit("silent", status=self.last_silent_status, at=self.last_silent_upload_at)

    def apply_settings(self, updates: dict[str, Any], api_key: str = "") -> None:
        """应用配置对话框设置：普通配置字段落 board_config.json；API Key 落项目 .env.local（不写进配置文件、不打印）。"""
        for k, v in updates.items():
            self.cfg[k] = v
        self.api_url = str(self.cfg.get("api_base_url", "")).rstrip("/") + "/chat/completions"
        self.model = str(self.cfg.get("model", ""))
        if api_key.strip():
            self.api_key = api_key.strip()
            self._save_api_key(self.api_key)
        self._persist_settings()
        # 云端/本地 ASR 模式随服务商/Key/设置即时重算（下一次音频循环立即生效）
        try:
            self._reset_hybrid_backend()
        except Exception as exc:
            log(f"刷新 ASR 模式失败（忽略）：{exc}")
        # 热键/唤醒监听模式立即生效（无需重启）
        try:
            self._sync_hotkey_settings()
        except Exception as exc:
            log(f"同步热键设置失败（忽略）：{exc}")
        # 后台陪学开关：允许在配置对话框里即时开关
        try:
            if bool(self.cfg.get("background_tutor_enabled", True)):
                if self.study_tracker is None:
                    self.study_tracker = background_study.StudyTracker(
                        BACKGROUND_STUDY_PATH,
                        ttl_s=float(self.cfg.get("background_context_ttl_s", 300.0)),
                    )
                self.study_tracker.ttl_s = float(self.cfg.get("background_context_ttl_s", 300.0))
            else:
                self.study_tracker = None
        except Exception:
            pass

    def _persist_settings(self) -> None:
        try:
            cur: dict[str, Any] = {}
            if BOARD_CONFIG_PATH.exists():
                cur = json.loads(BOARD_CONFIG_PATH.read_text(encoding="utf-8"))
            for k in ("model", "api_base_url", "provider", "language", "wake_mode", "always_on_top", "asr_mode",
                      "wake_listen_mode", "wake_hotkey", "background_tutor_enabled",
                      "background_observe_min_interval_s", "background_observe_heartbeat_s",
                      "background_analysis_max_tokens", "background_context_ttl_s",
                      "voice_reply", "tts_engine", "silent_upload_enabled", "silent_upload_interval_s",
                      "camera_device_id", "camera_device_name"):
                if k in self.cfg:
                    cur[k] = self.cfg[k]
            BOARD_CONFIG_PATH.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            log(f"配置保存失败（忽略）：{exc}")

    @staticmethod
    def _save_api_key(key: str) -> None:
        # 只写项目根 .env.local（load_api_key 已读取）；绝不写入 board_config.json，避免随开源仓库泄露
        try:
            envp = ROOT / ".env.local"
            lines = [ln for ln in envp.read_text(encoding="utf-8", errors="ignore").splitlines()] if envp.exists() else []
            lines = [ln for ln in lines
                     if not re.match(r"\s*(?:export\s+)?(?:DEEPSEEK_API_KEY|SKYDIVE_API_TOKEN)\s*=", ln)]
            lines.append(f"DEEPSEEK_API_KEY={key}")
            envp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except Exception:
            pass

    # ---- ASR
    def _load_asr(self) -> None:
        with self.asr_lock:
            if self.asr is None:
                from skydive_agent.audio.asr import ASRConfig, LocalSenseVoiceASR
                self.asr = LocalSenseVoiceASR(ASRConfig(mode="local"), auto_download=False)
            if not self.asr_ready:
                t0 = time.time()
                self.asr._ensure_loaded_sync()
                self.asr_ready = True
                log(f"ASR ready in {time.time()-t0:.1f}s")
                self._emit("asr_ready", seconds=time.time() - t0)

    def _preload_asr(self) -> None:
        try:
            self._load_asr()
        except Exception as exc:
            log(f"ASR 加载失败: {exc}\n{traceback.format_exc()}")
            self._emit("error", message=f"本地语音模型加载失败：{exc}")

    # ---- 云端混合 ASR（本地能量门 + SenseVoice 唤醒 + 云端正式转写）
    def _hybrid_status(self) -> dict[str, Any]:
        if _hybrid_asr_mod is None:
            return {"enabled": False, "supported": False, "reason": "hybrid_asr 模块缺失，使用本地 SenseVoice"}
        try:
            return _hybrid_asr_mod.cloud_asr_status(self.cfg, getattr(self, "api_key", "") or "")
        except Exception as exc:
            return {"enabled": False, "supported": False, "reason": f"ASR 能力检测失败：{exc}"}

    def _hybrid_plan(self) -> Any:
        if _hybrid_asr_mod is None:
            return None
        try:
            return _hybrid_asr_mod.resolve_cloud_asr(self.cfg, getattr(self, "api_key", "") or "")
        except Exception:
            return None

    def _use_hybrid_asr(self) -> bool:
        return self._hybrid_plan() is not None

    def _ensure_hybrid_controller(self) -> Any:
        """Lazily construct the hybrid controller; local SenseVoice is shared for wake/fallback."""
        with self._hybrid_lock:
            if self._hybrid_ctrl is not None:
                return self._hybrid_ctrl
            plan = self._hybrid_plan()
            if plan is None or _hybrid_asr_mod is None:
                return None
            self._load_asr()
            if self.asr is None:
                return None
            ctrl = _hybrid_asr_mod.HybridASRController(
                plan,
                self.asr,
                self.asr_lock,
                on_final=self._on_hybrid_final,
                on_partial=self._on_hybrid_partial,
                on_log=log,
                on_wake=self._on_hybrid_wake,
                is_session_active=lambda: bool(self.session_active),
            )
            self._hybrid_ctrl = ctrl
            self._hybrid_mode_logged = f"{plan.provider}:{plan.endpoint}:{plan.model}"
            log(f"语音识别：云端混合模式（{plan.label} · {plan.provider} · {plan.endpoint}）；"
                f"本地 SenseVoice 仅做唤醒词守门与失败回退，未命中「加特林」绝不上传")
            return ctrl

    def _reset_hybrid_backend(self) -> None:
        with self._hybrid_lock:
            old = self._hybrid_ctrl
            self._hybrid_ctrl = None
            self._hybrid_mode_logged = ""
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        # 让正在运行的音频循环重新判断走本地还是云端（下次循环/重连立即生效）
        try:
            if getattr(self, "_audio_thread_handle", None) is not None:
                self._mic_restart_evt.set()
        except Exception:
            pass

    def _on_hybrid_wake(self, meta: dict[str, Any]) -> None:
        try:
            log(f"本地唤醒词命中（任意位置）→ 开始追溯上传云端 ASR：{str(meta.get('probe_text') or '')[:40]!r}")
            self._stage("receive", "本地唤醒「加特林」→ 追溯上传前面这段有声内容")
            self._prefetch_frame_for_speech()
            if not self.session_active:
                self.set_state("listening", "已唤醒 · 正在云端识别这句话")
        except Exception as exc:
            log(f"唤醒命中回调异常（忽略）：{exc}")

    def _on_hybrid_partial(self, text: str) -> None:
        if text and text != getattr(self, "_partial_last_text", ""):
            self._partial_last_text = text
            try:
                self._emit("transcript", text=text, final=False)
            except Exception:
                pass

    def _on_hybrid_final(self, text: str, meta: dict[str, Any]) -> None:
        text = (text or "").strip()
        if not text:
            try:
                self._emit("transcript", text="", final=True)
                if self.state in ("listening", "recognizing"):
                    self.set_state("idle", self._idle_wait_detail())
            except Exception:
                pass
            return
        # 本地已经听到“加特林”，但云端文本偶发漏字/数字格式变化时补回触发词，
        # 确保 _route_utterance 正常开启新 session，不把问题当待命闲聊丢掉。
        if meta.get("wake_triggered") and not _WAKE_RE.search(text):
            text = "加特林，" + text
        log(f"云端ASR最终文本（source={meta.get('source')} 块={meta.get('chunks')} "
            f"有声={float(meta.get('bytes') or 0) / 32000:.2f}s 端到端={float(meta.get('latency_ms') or 0):.0f}ms）：{text!r}")
        try:
            self._route_utterance(text)
        except Exception as exc:
            log(f"路由云端 ASR 文本失败：{exc}")

    @staticmethod
    def _norm_dev_name(s: str) -> str:
        s = str(s or "").lower()
        for word in ("camera", "webcam", "audio", "microphone", "摄像头", "麦克风", "音频", "设备"):
            s = s.replace(word, "")
        return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s)

    def _camera_name_for_mic(self) -> str:
        name = str(self.cfg.get("camera_device_name") or "").strip()
        if not name:
            try:
                if CAMERA_META_PATH.exists():
                    data = json.loads(CAMERA_META_PATH.read_text(encoding="utf-8"))
                    name = str(data.get("device") or "").strip()
            except Exception:
                pass
        return name

    def resolve_mic_candidates(self, devices: list[dict[str, Any]] | None = None,
                               default_input: int | None = None) -> list[tuple[int | None, str, str]]:
        """返回候选麦克风列表 [(sounddevice序号|None, 名称, 来源)]，按优先级排序。

        优先级：
        1. 配置里手动指定的 mic_device_id（序号或名称片段）
        2. mic_follow_camera=True 时，匹配当前所选摄像头自带的麦克风（如 UGREEN FineCam 4K CM973 Audio）
        3. 系统默认输入设备
        4. 内建麦克风 / 其他可用输入设备（兜底）
        这样“切换摄像头”不会把麦克风弄丢；摄像头没有麦克风或打开失败时自动退回可用设备。
        """
        try:
            if devices is None:
                import sounddevice as sd
                devices = list(sd.query_devices())
                if default_input is None:
                    d = sd.default.device
                    default_input = int(d[0]) if isinstance(d, (list, tuple)) and d and d[0] is not None and int(d[0]) >= 0 else None
        except Exception:
            devices = devices or []
        inputs: list[tuple[int, str]] = []
        for i, d in enumerate(devices or []):
            try:
                if int(d.get("max_input_channels") or 0) > 0:
                    inputs.append((i, str(d.get("name") or f"device {i}")))
            except Exception:
                continue
        if not inputs:
            return [(None, "系统默认输入", "系统默认")]
        cands: list[tuple[int | None, str, str]] = []
        seen: set[int] = set()

        def _add(idx: int, name: str, source: str) -> None:
            if idx not in seen:
                seen.add(idx)
                cands.append((idx, name, source))

        # 1) 手动指定
        raw = str(self.cfg.get("mic_device_id", "") or "").strip()
        if raw:
            if raw.isdigit():
                for idx, name in inputs:
                    if idx == int(raw):
                        _add(idx, name, "手动指定")
                        break
            else:
                key = self._norm_dev_name(raw)
                for idx, name in inputs:
                    if key and key in self._norm_dev_name(name):
                        _add(idx, name, "手动指定")
                        break
        # 2) 跟随所选摄像头的自带麦克风
        if bool(self.cfg.get("mic_follow_camera", True)) and not raw:
            cam = self._norm_dev_name(self._camera_name_for_mic())
            if cam:
                for idx, name in inputs:
                    dn = self._norm_dev_name(name)
                    if not dn:
                        continue
                    # 摄像头名完全包含在音频设备名里（UGREEN FineCam 4K CM973 ↔ UGREEN FineCam 4K CM973 Audio）
                    if cam in dn or (len(cam) >= 6 and dn in cam):
                        _add(idx, name, "跟随所选摄像头")
                        break
        # 3) 系统默认输入
        if default_input is not None:
            for idx, name in inputs:
                if idx == int(default_input):
                    _add(idx, name, "系统默认输入")
                    break
        # 4) 内建 / 其它兜底
        for idx, name in inputs:
            dn = self._norm_dev_name(name)
            if any(k in dn for k in ("macbook", "builtin", "内建", "内置")):
                _add(idx, name, "内建兜底")
        for idx, name in inputs:
            _add(idx, name, "可用输入兜底")
        return cands

    def resolve_mic_device(self, devices: list[dict[str, Any]] | None = None,
                           default_input: int | None = None) -> tuple[int | None, str, str]:
        cands = self.resolve_mic_candidates(devices, default_input)
        return cands[0] if cands else (None, "系统默认输入", "系统默认")

    # ---- hotkey-gated wake listening -------------------------------------
    def _wake_listen_mode(self) -> str:
        mode = str(self.cfg.get("wake_listen_mode", "standby") or "standby").strip().lower()
        return mode if mode in WAKE_LISTEN_MODES else "standby"

    def _hotkey_spec(self) -> dict[str, Any]:
        key = str(self.cfg.get("wake_hotkey", "left_ctrl") or "left_ctrl").strip()
        return HOTKEY_SPECS.get(key) or HOTKEY_SPECS["left_ctrl"]

    def _hotkey_label(self) -> str:
        return str(self._hotkey_spec().get("label") or "左 Ctrl")

    def _hotkey_gate_enabled(self) -> bool:
        return bool(self.cfg.get("wake_mode", True)) and self._wake_listen_mode() == "hotkey"

    def _idle_wait_detail(self, active: bool | None = None) -> str:
        active = bool(self.session_active) if active is None else bool(active)
        if not bool(self.cfg.get("wake_mode", True)):
            return "待机中 · 纸面变化时自动看卷"
        if self._hotkey_gate_enabled():
            label = self._hotkey_label()
            if active:
                if self._hotkey_down.is_set():
                    return f"已唤醒 · 按住 {label} 正在听，或说「结束」收尾"
                return f"已唤醒 · 按住 {label} 继续说，或说「结束」收尾"
            if self._hotkey_down.is_set():
                return f"已按住 {label} · 说「加特林」唤醒"
            return f"热键待命 · 按住 {label} 后说「加特林」"
        if active:
            return "已唤醒 · 直接说问题，停顿约 1.5 秒自动解答"
        return "待命中 · 说「加特林」唤醒"

    def _sync_hotkey_settings(self) -> None:
        """在模式/热键/唤醒开关变化时同步音频门控与全局热键监听。"""
        want = self._hotkey_gate_enabled()
        if want:
            self._hotkey_mode_evt.set()
            key = str(self.cfg.get("wake_hotkey", "left_ctrl") or "left_ctrl").strip()
            alive = bool(self._hotkey_monitor_thread and self._hotkey_monitor_thread.is_alive())
            if (not alive) or self._hotkey_monitor_key != key:
                if self._hotkey_monitor_key and self._hotkey_monitor_key != key:
                    self._stop_hotkey_monitor()
                self._hotkey_monitor_key = key
                self._start_hotkey_monitor()
        else:
            self._hotkey_mode_evt.clear()
            self._hotkey_down.clear()
            self._stop_hotkey_monitor()

    def _stop_hotkey_monitor(self) -> None:
        ev = getattr(self, "_hotkey_stop_evt", None)
        th = getattr(self, "_hotkey_monitor_thread", None)
        if ev is not None:
            ev.set()
        if th is not None and th.is_alive() and th is not threading.current_thread():
            try:
                th.join(timeout=1.2)
            except Exception:
                pass
        self._hotkey_monitor_thread = None
        self._hotkey_stop_evt = None
        self._hotkey_monitor_key = ""
        self._hotkey_poll_only = False

    def _start_hotkey_monitor(self) -> None:
        self._stop_hotkey_monitor()
        if not self._hotkey_gate_enabled():
            return
        key = str(self.cfg.get("wake_hotkey", "left_ctrl") or "left_ctrl").strip()
        if key not in HOTKEY_SPECS:
            key = "left_ctrl"
        self._hotkey_monitor_key = key
        stop_evt = threading.Event()
        self._hotkey_stop_evt = stop_evt
        self._hotkey_down.clear()
        self._hotkey_last_error = ""
        th = threading.Thread(target=self._hotkey_monitor_run, args=(key, stop_evt),
                              daemon=True, name="hotkey-monitor")
        self._hotkey_monitor_thread = th
        th.start()
        log(f"热键唤醒已启动：按住 {self._hotkey_label()} 才监听（松开休眠，不跑 VAD/ASR）")

    def _hotkey_monitor_run(self, key: str, stop_evt: threading.Event) -> None:
        spec = HOTKEY_SPECS.get(key) or HOTKEY_SPECS["left_ctrl"]
        keycode = int(spec["keycode"])
        if sys.platform != "darwin":
            self._hotkey_last_error = "全局热键目前仅支持 macOS"
            log(self._hotkey_last_error)
            return
        try:
            import Quartz  # type: ignore
        except Exception as exc:
            self._hotkey_last_error = f"缺少 Quartz，无法监听全局热键：{exc}"
            log(self._hotkey_last_error)
            return

        mask = getattr(Quartz, str(spec["mask"]), 0)

        def _callback(proxy, etype, event, refcon):
            try:
                if etype == Quartz.kCGEventFlagsChanged:
                    ev_key = int(Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode))
                    if ev_key == keycode:
                        # 以事件自带 flags 为准（真实按键与 Quartz 投递的 flagsChanged 事件都带正确 flags）；
                        # 不要再用 CGEventSourceKeyState 覆盖：它在事件投递瞬间可能尚未更新，也会让合成事件测不了
                        down = bool(int(Quartz.CGEventGetFlags(event) or 0) & int(mask))
                        self._on_hotkey_state_changed(down, source="event-tap")
            except Exception:
                pass
            return event

        self._hotkey_cb = _callback
        tap = None
        try:
            tap = Quartz.CGEventTapCreate(
                Quartz.kCGSessionEventTap,
                Quartz.kCGHeadInsertEventTap,
                Quartz.kCGEventTapOptionListenOnly,
                Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged),
                _callback,
                None,
            )
        except Exception as exc:
            self._hotkey_last_error = f"创建热键监听失败：{exc}"
            log(self._hotkey_last_error)
            tap = None
        if tap is not None:
            try:
                src = Quartz.CFMachPortCreateRunLoopSource(Quartz.kCFAllocatorDefault, tap, 0)
                loop = Quartz.CFRunLoopGetCurrent()
                Quartz.CFRunLoopAddSource(loop, src, Quartz.kCFRunLoopDefaultMode)
                Quartz.CGEventTapEnable(tap, True)
                log(f"全局热键事件监听已就绪：{self._hotkey_label()}（仅 listen-only）")
                while not stop_evt.is_set() and not self.stop_evt.is_set():
                    Quartz.CFRunLoopRunInMode(Quartz.kCFRunLoopDefaultMode, 0.12, False)
                try:
                    Quartz.CGEventTapEnable(tap, False)
                    Quartz.CFRunLoopRemoveSource(loop, src, Quartz.kCFRunLoopDefaultMode)
                except Exception:
                    pass
                return
            except Exception as exc:
                self._hotkey_last_error = f"热键监听运行异常：{exc}"
                log(self._hotkey_last_error)
        else:
            self._hotkey_last_error = "全局热键监听不可用（请在系统设置→隐私与安全性→输入监控/辅助功能中允许 AITutorAir）"
            log(self._hotkey_last_error)

        # 兜底：事件监听不可用时，用 12Hz 的按键状态轮询（CPU 开销极低，未按热键时仍不进入音频链路）
        self._hotkey_poll_only = True
        log("热键监听回退为低频按键状态轮询（80ms）")
        while not stop_evt.is_set() and not self.stop_evt.is_set():
            try:
                down = bool(Quartz.CGEventSourceKeyState(Quartz.kCGEventSourceStateHIDSystemState, keycode))
            except Exception:
                down = False
            self._on_hotkey_state_changed(down, source="poll")
            stop_evt.wait(0.08)

    def _on_hotkey_state_changed(self, down: bool, source: str = "") -> None:
        if not self._hotkey_gate_enabled():
            return
        down = bool(down)
        was = self._hotkey_down.is_set()
        if down == was:
            return
        if down:
            self._hotkey_down.set()
            self._emit("hotkey_state", down=True, source=source)
            log(f"热键按下：{self._hotkey_label()}（{source}）→ 开始监听")
        else:
            self._hotkey_down.clear()
            self._emit("hotkey_state", down=False, source=source)
            log(f"热键松开：{self._hotkey_label()}（{source}）→ 音频休眠，跳过能量门/VAD/ASR")
            # 若还在“正在听”，松开热键即回到待命；仍在识别/解题中的结果不取消
            if not self.paused and self.state == "listening":
                self.set_state("idle", self._idle_wait_detail())
                return
        if not self.paused and self.state == "idle":
            try:
                self.set_state("idle", self._idle_wait_detail())
            except Exception:
                pass

    def _audio_loop(self) -> None:
        """根据当前服务商 ASR 能力，自动选择云端混合链路或纯本地链路。"""
        if self._use_hybrid_asr():
            return self._audio_loop_hybrid()
        st = self._hybrid_status()
        reason = str(st.get("reason") or "当前服务商无兼容云端 ASR")
        if self._hybrid_mode_logged != reason:
            self._hybrid_mode_logged = reason
            log(f"语音识别：使用本地 SenseVoice（{reason}）")
        return self._audio_loop_local()

    def _audio_loop_hybrid(self) -> None:
        """能量门 → 本地 SenseVoice 任意位置查「加特林」→ 追溯上传云端 ASR（静音零上传）。"""
        try:
            import sounddevice as sd
        except Exception as exc:
            log(f"云端混合 ASR 麦克风初始化失败: {exc}")
            self._emit("error", message=f"麦克风初始化失败：{exc}")
            return
        try:
            self._load_asr()
        except Exception as exc:
            log(f"云端混合 ASR 需要本地唤醒模型，但加载失败：{exc}；回退本地链路")
            self._emit("error", message=f"本地语音模型加载失败：{exc}")
            return
        ctrl = self._ensure_hybrid_controller()
        if ctrl is None:
            log("云端混合 ASR 控制器初始化失败，回退本地 SenseVoice 链路")
            return self._audio_loop_local()

        blocksize = 480  # 30 ms @ 16 kHz

        def _cb(indata, frames, t, status):
            if self.stop_evt.is_set():
                return
            if self._hotkey_mode_evt.is_set() and not self._hotkey_down.is_set():
                return
            try:
                raw = bytes(indata)
                if raw.strip(b"\x00"):
                    self._mic_last_signal_ts = time.time()
                self.audio_q.put_nowait(raw)
            except queue.Full:
                pass

        gate_rms_floor = float(self.cfg.get("audio_gate_rms", 55))
        gate_peak_floor = float(self.cfg.get("audio_gate_peak", 220))
        gate_start_ms = int(self.cfg.get("audio_gate_start_ms", 60))
        gate_wake_start_ms = max(gate_start_ms, int(self.cfg.get("audio_gate_wake_start_ms", 300)))
        gate_preroll_ms = max(int(self.cfg.get("audio_gate_preroll_ms", 300)), gate_wake_start_ms)
        gate_preroll_n = max(1, gate_preroll_ms // 30)
        gate_hang_ms = int(self.cfg.get("vad_hangover_ms", 1400)) + 500
        noise_rms = 18.0
        loud_ms = 0
        quiet_ms = 0
        gate_active = False
        preroll: deque[tuple[bytes, bool]] = deque(maxlen=gate_preroll_n)
        gate_stat = {"blocks": 0, "skipped": 0, "activations": 0, "uploaded": 0}
        hotkey_sleeping = False
        first_open = True

        while not self.stop_evt.is_set():
            if not self._use_hybrid_asr():
                log("当前服务商无兼容 ASR：切换回本地 SenseVoice 音频链路")
                try:
                    ctrl.reset()
                except Exception:
                    pass
                threading.Thread(target=self._audio_loop, daemon=True, name="audio-loop").start()
                return
            self._mic_restart_evt.clear()
            try:
                defaults = sd.default.device
                default_in = int(defaults[0]) if isinstance(defaults, (list, tuple)) and defaults and defaults[0] is not None and int(defaults[0]) >= 0 else None
                cands = self.resolve_mic_candidates(None, default_in)
            except Exception:
                cands = [(None, "系统默认输入", "系统默认")]
            stream = None
            chosen: tuple[int | None, str, str] = (None, "系统默认输入", "系统默认")
            for idx, label, source in cands:
                try:
                    kwargs: dict[str, Any] = {}
                    if idx is not None:
                        kwargs["device"] = idx
                    st_obj = sd.RawInputStream(samplerate=16000, blocksize=blocksize, channels=1,
                                               dtype="int16", callback=_cb, **kwargs)
                    st_obj.start()
                    stream = st_obj
                    chosen = (idx, label, source)
                    break
                except Exception as exc:
                    log(f"打开麦克风失败：{label}（device={idx}，来源={source}）：{exc}；自动尝试下一个候选")
            if stream is None:
                log("麦克风监听异常：所有候选麦克风都无法打开")
                self._emit("error", message="麦克风监听不可用：所有候选麦克风都无法打开")
                return
            self.mic_device_index, self.mic_device_name, self.mic_source = chosen
            self._mic_last_signal_ts = time.time()
            try:
                log(f"麦克风选择：{self.mic_device_name}（device={self.mic_device_index}，来源={self.mic_source}）")
                if first_open:
                    self._emit("mic_ready")
                    log("麦克风监听已启动（云端混合 ASR：静音不跑模型、不上传）")
                    first_open = False
                else:
                    log("麦克风监听已重新连接（摄像头/设备切换后）")
            except Exception:
                pass
            try:
                while not self.stop_evt.is_set() and not self._mic_restart_evt.is_set():
                    try:
                        pcm = self.audio_q.get(timeout=0.2)
                    except queue.Empty:
                        pcm = None
                    if self._hotkey_mode_evt.is_set() and not self._hotkey_down.is_set():
                        self._flush_audio()
                        if not hotkey_sleeping:
                            hotkey_sleeping = True
                            gate_active = False
                            loud_ms = 0
                            quiet_ms = 0
                            preroll.clear()
                            try:
                                ctrl.reset()
                            except Exception:
                                pass
                        continue
                    hotkey_sleeping = False
                    if pcm is not None:
                        if self.paused or self.tts_active:
                            self._flush_audio()
                            ctrl.reset()
                            gate_active = False
                            loud_ms = 0
                            quiet_ms = 0
                            preroll.clear()
                            continue
                        try:
                            _arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
                            _rms = float(np.sqrt(np.mean(_arr * _arr))) if _arr.size else 0.0
                            _peak = float(np.max(np.abs(_arr))) if _arr.size else 0.0
                        except Exception:
                            _rms, _peak = 0.0, 0.0
                        gate_stat["blocks"] += 1
                        if not gate_active and _rms < max(gate_rms_floor, noise_rms * 2.2):
                            noise_rms = noise_rms * 0.96 + _rms * 0.04
                        _thr = max(gate_rms_floor, noise_rms * 2.6)
                        _is_loud = (_rms >= _thr) or (_peak >= gate_peak_floor and _rms >= noise_rms * 1.8)
                        if not gate_active:
                            if _is_loud:
                                loud_ms += 30
                                preroll.append((pcm, True))
                                _need_ms = gate_start_ms if (self.session_active or not bool(self.cfg.get("wake_mode", True))) else gate_wake_start_ms
                                if loud_ms >= _need_ms:
                                    gate_active = True
                                    quiet_ms = 0
                                    gate_stat["activations"] += 1
                                    feed_list = list(preroll)
                                    preroll.clear()
                                    # 只把有声预卷交给混合控制器；静音块永不进入上传缓冲
                                    for _pf, _loud in feed_list:
                                        if _loud:
                                            ctrl.feed_voiced(_pf)
                                    if self.session_active:
                                        try:
                                            self._begin_listening_reply()
                                        except Exception:
                                            pass
                            else:
                                loud_ms = 0
                                preroll.append((pcm, False))
                            gate_stat["skipped"] += 1
                        else:
                            if _is_loud:
                                quiet_ms = 0
                                self._quiet_run_ms = 0
                                ctrl.feed_voiced(pcm)
                            else:
                                quiet_ms += 30
                                self._quiet_run_ms += 30
                                ctrl.feed_silence(30)
                            if quiet_ms >= gate_hang_ms:
                                gate_active = False
                                loud_ms = 0
                                quiet_ms = 0
                                preroll.clear()
                            if gate_stat["blocks"] % 2000 == 0 and gate_active:
                                st = getattr(ctrl, "stats", {}) if ctrl is not None else {}
                                gate_stat["uploaded"] = int(st.get("cloud_uploads", 0))
                                log(f"能量门统计（云端混合）：{gate_stat} / {st}")
                    now = time.time()
                    warn_s = float(self.cfg.get("mic_silence_warn_s", 10.0))
                    if (warn_s > 0 and now - self._mic_last_signal_ts > warn_s
                            and now - self._mic_last_warn_ts > 60):
                        self._mic_last_warn_ts = now
                        log(f"麦克风 {self.mic_device_name} 已 {warn_s:.0f}s 没有任何输入信号：可能被系统静音、授权未生效或设备选错；仍保持监听并等待声音")
            finally:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
            self._flush_audio()
            try:
                ctrl.reset()
            except Exception:
                pass
            if self.stop_evt.is_set():
                break
            if self._mic_restart_evt.is_set():
                self._mic_last_signal_ts = time.time()
                self._mic_last_warn_ts = 0.0
                self.mic_switch_count += 1
                log("摄像头切换/设备变化或 ASR 模式变更：重新选择麦克风并重建监听（ASR 模型不重载）")
                self._mic_restart_evt.clear()
                continue
        log("麦克风监听已停止")

    def _audio_loop_local(self) -> None:
        try:
            import sounddevice as sd
            from skydive_agent.audio.vad import VADConfig, make_vad
            self.vad = make_vad(VADConfig(
                backend="silero", sample_rate=16000, frame_ms=30,
                start_ms=int(self.cfg.get("vad_start_ms", 90)),
                # 关键：等 1.4 秒静音才判定一句话说完，避免把一句完整的话切成几段抢先解题
                hangover_ms=int(self.cfg.get("vad_hangover_ms", 1400)),
                streaming_partial=True, partial_min_ms=350,
                partial_interval_ms=int(self.cfg.get("vad_partial_interval_ms", 500)),
            ))
        except Exception as exc:
            log(f"VAD/麦克风初始化失败: {exc}")
            self._emit("error", message=f"麦克风初始化失败：{exc}")
            return

        blocksize = 480  # 30 ms @ 16 kHz

        def _cb(indata, frames, t, status):
            if self.stop_evt.is_set():
                return
            # 热键模式下未按住热键：音频回调直接返回，连 bytes 转换都不做，不进入能量门/VAD/ASR
            if self._hotkey_mode_evt.is_set() and not self._hotkey_down.is_set():
                return
            try:
                raw = bytes(indata)
                # C 级 bytes.strip 判非零（比 Python 逐样本 any() 快一个数量级），只记“有人声/有声输入”时间戳
                if raw.strip(b"\x00"):
                    self._mic_last_signal_ts = time.time()
                self.audio_q.put_nowait(raw)
            except queue.Full:
                pass

        # ---- CPU 优化：轻量能量门（静音时跳过 Silero VAD 推理 / partial ASR，有声立即激活）----
        gate_rms_floor = float(self.cfg.get("audio_gate_rms", 55))
        gate_peak_floor = float(self.cfg.get("audio_gate_peak", 220))
        gate_start_ms = int(self.cfg.get("audio_gate_start_ms", 60))
        gate_wake_start_ms = max(gate_start_ms, int(self.cfg.get("audio_gate_wake_start_ms", 300)))
        gate_preroll_ms = max(int(self.cfg.get("audio_gate_preroll_ms", 300)), gate_wake_start_ms)
        gate_preroll_n = max(1, gate_preroll_ms // 30)
        gate_hang_ms = int(self.cfg.get("vad_hangover_ms", 1400)) + 500
        noise_rms = 18.0
        loud_ms = 0
        quiet_ms = 0
        gate_active = False
        preroll: deque[bytes] = deque(maxlen=gate_preroll_n)
        gate_stat = {"blocks": 0, "skipped": 0, "fed": 0, "activations": 0}
        hotkey_sleeping = False

        first_open = True
        while not self.stop_evt.is_set():
            if self._use_hybrid_asr():
                log("语音识别模式切换为云端混合：重启音频链路")
                threading.Thread(target=self._audio_loop, daemon=True, name="audio-loop").start()
                return
            self._mic_restart_evt.clear()
            try:
                defaults = sd.default.device
                default_in = int(defaults[0]) if isinstance(defaults, (list, tuple)) and defaults and defaults[0] is not None and int(defaults[0]) >= 0 else None
                cands = self.resolve_mic_candidates(None, default_in)
            except Exception:
                cands = [(None, "系统默认输入", "系统默认")]
            stream = None
            chosen: tuple[int | None, str, str] = (None, "系统默认输入", "系统默认")
            for idx, label, source in cands:
                try:
                    kwargs: dict[str, Any] = {}
                    if idx is not None:
                        kwargs["device"] = idx
                    s = sd.RawInputStream(samplerate=16000, blocksize=blocksize, channels=1,
                                          dtype="int16", callback=_cb, **kwargs)
                    s.start()
                    stream = s
                    chosen = (idx, label, source)
                    break
                except Exception as exc:
                    log(f"打开麦克风失败：{label}（device={idx}，来源={source}）：{exc}；自动尝试下一个候选")
            if stream is None:
                log("麦克风监听异常：所有候选麦克风都无法打开")
                self._emit("error", message="麦克风监听不可用：所有候选麦克风都无法打开")
                return
            self.mic_device_index, self.mic_device_name, self.mic_source = chosen
            self._mic_last_signal_ts = time.time()
            try:
                log(f"麦克风选择：{self.mic_device_name}（device={self.mic_device_index}，来源={self.mic_source}）")
                if first_open:
                    self._emit("mic_ready")
                    log("麦克风监听已启动")
                    first_open = False
                else:
                    log("麦克风监听已重新连接（摄像头/设备切换后）")
            except Exception:
                pass
            try:
                while not self.stop_evt.is_set() and not self._mic_restart_evt.is_set():
                    try:
                        pcm = self.audio_q.get(timeout=0.2)
                    except queue.Empty:
                        pcm = None
                    # 热键模式：没按住热键时整个音频链路休眠（不跑能量门、不喂 VAD、不做 ASR）
                    if self._hotkey_mode_evt.is_set() and not self._hotkey_down.is_set():
                        self._flush_audio()
                        if not hotkey_sleeping:
                            hotkey_sleeping = True
                            gate_active = False
                            loud_ms = 0
                            quiet_ms = 0
                            preroll.clear()
                            try:
                                if self.vad is not None:
                                    self.vad.reset()
                            except Exception:
                                pass
                        continue
                    hotkey_sleeping = False
                    if pcm is not None:
                        if self.paused or self.tts_active:
                            self._flush_audio()
                            try:
                                self.vad.reset()
                            except Exception:
                                pass
                            gate_active = False
                            loud_ms = 0
                            quiet_ms = 0
                            preroll.clear()
                            continue
                        # 能量门：用 numpy 算 RMS/峰值（微秒级），静音帧直接丢弃，不进入 Silero VAD
                        try:
                            _arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
                            _rms = float(np.sqrt(np.mean(_arr * _arr))) if _arr.size else 0.0
                            _peak = float(np.max(np.abs(_arr))) if _arr.size else 0.0
                        except Exception:
                            _rms, _peak = 0.0, 0.0
                        gate_stat["blocks"] += 1
                        # 自适应底噪：只在非活跃时缓慢跟踪
                        if not gate_active:
                            if _rms < max(gate_rms_floor, noise_rms * 2.2):
                                noise_rms = noise_rms * 0.96 + _rms * 0.04
                        _thr = max(gate_rms_floor, noise_rms * 2.6)
                        _is_loud = (_rms >= _thr) or (_peak >= gate_peak_floor and _rms >= noise_rms * 1.8)
                        if not gate_active:
                            if _is_loud:
                                loud_ms += 30
                                preroll.append(pcm)
                                _need_ms = gate_start_ms if (self.session_active or not bool(self.cfg.get("wake_mode", True))) else gate_wake_start_ms
                                if loud_ms >= _need_ms:
                                    # 有声达到 ~60ms：立即激活并补喂预卷（防丢首字）
                                    gate_active = True
                                    quiet_ms = 0
                                    gate_stat["activations"] += 1
                                    feed_list = list(preroll)
                                    preroll.clear()
                                    # r9：本次语音的能量门激活 — 重置提前转写状态并把预卷计入本句音频缓冲
                                    self._quiet_run_ms = 0
                                    self._utt_buf = bytearray()
                                    for _pf in feed_list:
                                        self._utt_buf.extend(_pf)
                                    self._utt_ms = len(feed_list) * 30
                                    with self._early_lock:
                                        self._early_taken = False
                                        self._early_text = ""
                                        self._early_loud_after_ms = 0
                                        self._early_count = 0
                                        self._early_snap_ms = 0
                                        self._await_early_route = False
                                    self._set_hangover(self._base_hangover_ms)
                                    events = []
                                    for fp in feed_list:
                                        try:
                                            events.extend(self.vad.feed(fp))
                                            gate_stat["fed"] += 1
                                        except Exception:
                                            pass
                                    if events:
                                        for ev in events:
                                            if ev.kind == "speech_start":
                                                self._on_speech_start()
                                            elif ev.kind == "speech_partial":
                                                self._maybe_partial_asr(ev.pcm, self._utterance_gen)
                                            elif ev.kind == "speech_end":
                                                self._on_speech_end(ev.pcm, self._utterance_gen, self._speech_t0)
                                    continue
                            else:
                                loud_ms = 0
                                preroll.append(pcm)
                            gate_stat["skipped"] += 1
                            events = []
                        else:
                            if _is_loud:
                                quiet_ms = 0
                                self._quiet_run_ms = 0
                            else:
                                quiet_ms += 30
                                self._quiet_run_ms += 30
                            # r9：累积本句音频（供提前转写快照）；已拍过快照后又开口则记账（≥90ms 即视为「又说了话」，丢弃快照重转）
                            try:
                                self._utt_buf.extend(pcm)
                                self._utt_ms += 30
                                if self._early_taken and _is_loud and len(self._utt_buf) > 0:
                                    self._early_loud_after_ms += 30
                                    if self._early_loud_after_ms == 30:
                                        self._set_hangover(self._base_hangover_ms)
                            except Exception:
                                pass
                            try:
                                events = self.vad.feed(pcm)
                                gate_stat["fed"] += 1
                            except Exception as exc:
                                log(f"vad.feed 异常: {exc}")
                            events = events or []
                            self._maybe_start_early_asr(_is_loud)
                            if quiet_ms >= gate_hang_ms and not any(ev.kind in ("speech_start", "speech_partial") for ev in events):
                                # 持续静音：退出活跃态并 reset VAD（释放内部状态、避免每帧继续推理）
                                gate_active = False
                                loud_ms = 0
                                quiet_ms = 0
                                preroll.clear()
                                self._utt_buf = bytearray()
                                self._utt_ms = 0
                                self._quiet_run_ms = 0
                                self._set_hangover(self._base_hangover_ms)
                                try:
                                    self.vad.reset()
                                except Exception:
                                    pass
                            if gate_stat["blocks"] % 2000 == 0 and events == [] and gate_active:
                                log(f"能量门统计：{gate_stat}（静音跳过 {gate_stat['skipped']}/{gate_stat['blocks']} 块）")
                        for ev in events:
                            if ev.kind == "speech_start":
                                self._on_speech_start()
                            elif ev.kind == "speech_partial":
                                self._maybe_partial_asr(ev.pcm, self._utterance_gen)
                            elif ev.kind == "speech_end":
                                self._on_speech_end(ev.pcm, self._utterance_gen, self._speech_t0)
                    # 输入无声诊断：若连续 N 秒一个非零采样都没有，日志明确提示（而不是让“加特林”静默失效）
                    now = time.time()
                    warn_s = float(self.cfg.get("mic_silence_warn_s", 10.0))
                    if (warn_s > 0 and now - self._mic_last_signal_ts > warn_s
                            and now - self._mic_last_warn_ts > 60):
                        self._mic_last_warn_ts = now
                        log(f"麦克风 {self.mic_device_name} 已 {warn_s:.0f}s 没有任何输入信号：可能被系统静音、授权未生效或设备选错；仍保持监听并等待声音")
            finally:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
            self._flush_audio()
            try:
                self.vad.reset()
            except Exception:
                pass
            if self.stop_evt.is_set():
                break
            if self._mic_restart_evt.is_set():
                self._mic_last_signal_ts = time.time()
                self._mic_last_warn_ts = 0.0
                self.mic_switch_count += 1
                log("摄像头切换/设备变化：重新选择麦克风并重建监听（ASR 模型不重载）")
                self._mic_restart_evt.clear()
                continue
        log("麦克风监听已停止")

    def _flush_audio(self) -> None:
        while not self.audio_q.empty():
            try:
                self.audio_q.get_nowait()
            except queue.Empty:
                break

    def _enqueue_final_asr(self, pcm: bytes, gen: int, speech_t0: float) -> None:
        """final ASR 待处理队列：最多保留 2 段，避免排队积压拖慢，同时不轻易丢掉相邻的追问。"""
        with self._final_asr_lock:
            q = self._final_asr_pending
            while len(q) >= 2:
                old = q.popleft()
                log(f"ASR 队列积压：丢弃最旧待识别段（gen={old[1]}），保留最近 2 段（新 gen={gen}）")
            q.append((pcm, gen, speech_t0, time.time()))
            if self._final_asr_draining:
                return
            self._final_asr_draining = True
        try:
            self.asr_exec.submit(self._drain_final_asr)
        except Exception:
            with self._final_asr_lock:
                self._final_asr_draining = False

    def _drain_final_asr(self) -> None:
        while True:
            with self._final_asr_lock:
                q = self._final_asr_pending
                if not q:
                    self._final_asr_draining = False
                    return
                item = q.popleft()
            try:
                self._final_asr_job(*item)
            except Exception as exc:
                log(f"ASR 队列任务异常（继续处理后续段）：{exc}")

    def _maybe_partial_asr(self, pcm: bytes, gen: int) -> None:
        now = time.time()
        # 默认关闭 partial ASR：避免与 final ASR 争抢 asr_lock 造成识别排队；需要时可在配置打开并放慢到 1.8s
        if not bool(self.cfg.get("asr_partial_enabled", False)):
            return
        # 待命（未唤醒）阶段不做 partial ASR：只等句尾 final 识别出“加特林”，显著省 CPU/GPU
        if not self.session_active and bool(self.cfg.get("wake_mode", True)):
            return
        if (self._final_asr_draining or bool(self._final_asr_pending) or self._partial_busy
                or not self.asr_ready or now - self._partial_last_at < float(self.cfg.get("asr_partial_interval_s", 1.8))
                or len(pcm) < 12000):
            return
        self._partial_busy = True
        self._partial_last_at = now

        def _run() -> None:
            try:
                with self.asr_lock:
                    text = self.asr._transcribe_sync(pcm, 16000).strip()
                if gen == self._utterance_gen and self.state == "listening" and text and text != self._partial_last_text and not legacy.is_filler(text):
                    if self.session_active or not bool(self.cfg.get("wake_mode", True)):
                        self._partial_last_text = text
                        self._emit("transcript", text=text, final=False)
                        self._stage("convert", "语音转文字（实时）")
            except Exception:
                pass
            finally:
                self._partial_busy = False

        self.partial_exec.submit(_run)

    # ---- r9 early-stop ASR（提前转写 + 自适应端点；吸收 Freefall / OpenSkydive / StarDive 做法）----
    _INTENT_RE = re.compile(
        r"(第?\s*[0-9一二三四五六七八九十]+\s*(题|小题|问)|这题|这道|那题|哪一?步|哪[里儿]?|怎么|怎样|为什么|为啥|"
        r"思路|提示|讲讲|讲一下|讲一讲|分析|帮我|看看|求|解一下|等于|多少|是什么|什么意思|不懂|看不懂|不会|不明白|"
        r"步骤|下一步|答案|检查|对不对)"
    )

    def _intent_complete(self, text: str) -> bool:
        """粗判「这句话已经像完整请求」：问号/语气词结尾，或含题号/请求词。纯本地规则（fail-safe 只影响 hangover 长短）。"""
        t = (text or "").strip()
        if len(t) < 4:
            return False
        if t[-1] in "?？":
            return True
        if t[-1] in "吗呢吧啊呀嘛":
            return True
        return bool(self._INTENT_RE.search(t))

    def _set_hangover(self, ms: int) -> None:
        """运行时调整 VAD hangover（SileroVAD 每帧读 cfg.hangover_ms，可直接改）。"""
        try:
            v = self.vad
            if v is not None and abs(int(getattr(v.cfg, "hangover_ms", 0)) - int(ms)) >= 50:
                v.cfg.hangover_ms = int(ms)
                log(f"自适应端点：hangover={int(ms)}ms")
        except Exception:
            pass

    def _maybe_start_early_asr(self, is_loud: bool) -> None:
        """停顿约 asr_early_pause_ms 就先转写已说内容（不阻塞音频回调）。

        - 每次能量门激活最多 2 次快照；上一次快照后须又说了 ≥270ms 才允许第二次；
        - 转写文本像完整意图 → 把 hangover 从 1400ms 降到 endpoint_intent_hangover_ms（默认 600ms）提前收端点；
        - 若之后彻底没再开口（early_loud_after_ms < 90）→ speech_end 直接复用结果（跳过 final ASR 等待）；
          又开口则丢弃快照，等 speech_end 走原来的 final ASR 重转。
        """
        if not bool(self.cfg.get("asr_early_stop_enabled", True)):
            return
        if self.paused or self.tts_active:
            return
        if self.asr is None and not self.asr_ready:
            return
        pause_ms = int(self.cfg.get("asr_early_pause_ms", 350))
        min_ms = int(self.cfg.get("asr_early_min_ms", 700))
        if is_loud or self._quiet_run_ms < pause_ms or self._utt_ms < min_ms:
            return
        if self._early_busy or self._early_count >= 2:
            return
        if self._early_taken and self._early_loud_after_ms < 270:
            return
        if self._early_count > 0 and (self._utt_ms - self._early_snap_ms) < 400:
            return
        pcm = bytes(self._utt_buf)
        if len(pcm) < 16000:  # 至少 0.5s（16k*2B）
            return
        with self._early_lock:
            self._early_taken = True
            self._early_busy = True
            self._early_count += 1
            self._early_snap_ms = self._utt_ms
            self._early_loud_after_ms = 0
            gen = self._utterance_gen
            self._early_gen = gen
        t0 = time.time()

        def _run() -> None:
            text = ""
            try:
                self._load_asr()
                with self.asr_lock:
                    text = self.asr._transcribe_sync(pcm, 16000).strip()
            except Exception as exc:
                log(f"提前转写失败（忽略，等 final 重转）：{exc}")
            dt = time.time() - t0
            route_text = ""
            with self._early_lock:
                self._early_text = text
                self._early_at = time.time()
                self._early_busy = False
                if (self._await_early_route and self._early_gen == gen
                        and self._early_loud_after_ms < 90 and text):
                    self._await_early_route = False
                    route_text = text
                    self._early_text = ""
                    self._early_taken = False
            if text:
                log(f"提前转写 {dt:.2f}s -> {text!r}（未再开口则直接采用）")
                if self._intent_complete(text):
                    self._set_hangover(int(self.cfg.get("endpoint_intent_hangover_ms", 600)))
            if route_text:
                self._route_utterance(route_text)

        try:
            self.partial_exec.submit(_run)
        except Exception:
            with self._early_lock:
                self._early_busy = False

    def _on_speech_start(self) -> None:
        """VAD speech_start：递增代数、重置提前转写状态、恢复基础 hangover。"""
        self._utterance_gen += 1
        self._speech_t0 = time.time()
        self._partial_last_text = ""
        with self._early_lock:
            self._early_text = ""
            self._early_taken = False
            self._early_loud_after_ms = 0
            self._await_early_route = False
            self._early_count = 0
            self._early_snap_ms = 0
        self._set_hangover(self._base_hangover_ms)
        # 待命区间（未唤醒）不闪状态、不显示旁听到的话
        if self.session_active or not bool(self.cfg.get("wake_mode", True)):
            self._begin_listening_reply()

    def _on_speech_end(self, pcm: bytes, gen: int, speech_t0: float) -> None:
        """VAD speech_end：优先复用提前转写结果（没再开口），否则照旧走 final ASR。"""
        info = self.session_active or not bool(self.cfg.get("wake_mode", True))
        early_text = ""
        awaiting = False
        with self._early_lock:
            if self._early_taken and self._early_gen == gen and self._early_loud_after_ms < 90:
                if not self._early_busy and self._early_text:
                    early_text = self._early_text
                    self._early_text = ""
                    self._early_taken = False
                    self._await_early_route = False
                elif self._early_busy:
                    self._await_early_route = True
                    awaiting = True
        self._set_hangover(self._base_hangover_ms)
        if early_text:
            log(f"复用提前转写结果（未再开口，跳过 final ASR）：{early_text!r}")
            if info:
                self.set_state("recognizing", "正在识别语音…")
                self._stage("convert", "语音转文字完成（提前转写）")
            try:
                self.asr_exec.submit(self._route_utterance, early_text)
            except Exception:
                self._route_utterance(early_text)
            return
        if awaiting:
            if info:
                self.set_state("recognizing", "正在识别语音…")
                self._stage("convert", "把声音转成文字（提前转写已起跑）")
            return
        if info:
            self.set_state("recognizing", "正在识别语音…")
            self._stage("convert", "把声音转成文字")
        self._enqueue_final_asr(pcm, gen, speech_t0)

    def _final_asr_job(self, pcm: bytes, gen: int, speech_t0: float, enq_at: float | None = None) -> None:
        t0 = time.time()
        wait_s = max(0.0, t0 - (enq_at or t0))
        try:
            self._load_asr()
            with self.asr_lock:
                text = self.asr._transcribe_sync(pcm, 16000).strip()
        except Exception as exc:
            log(f"ASR 失败: {exc}")
            if gen == self._utterance_gen:
                self._emit("error", message=f"语音识别失败：{exc}")
                if self.state in ("listening", "recognizing"):
                    self.set_state("idle", self._idle_wait_detail())
            return
        log(f"ASR 队列等待 {wait_s:.2f}s + 识别 {time.time()-t0:.2f}s -> {text!r}")
        if self.stop_evt.is_set() or self.paused:
            return
        if text:
            self._stage("convert", "语音转文字完成")
        # 关键：不因为“转写期间又开始说了下一段”就丢弃上一段结果。
        # 长句转写要 5～9 秒，用户停顿 1.4 秒后再补一句时会触发新 speech_start；
        # 若按代数丢弃，上一段里的“加特林”或首个问题就会消失（23:37 实测故障）。
        # asr_exec 是单线程 FIFO，结果会按说话顺序处理；下一段会作为同会话补充合并。
        if gen != self._utterance_gen:
            log("ASR 完成时已有新一段语音开始：仍按顺序处理上一段，避免丢失唤醒词/问题")
        self._route_utterance(text)

    # ---- 会话（session）与回溯
    def _cancel_session_timer(self) -> None:
        with self._session_lock:
            timer = self._session_synth_timer
            self._session_synth_timer = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass

    def _close_session(self, sid: str | None, reason: str = "next_wake", display: bool = False) -> None:
        """结束一个 session；若还有未打通的补充，后台再问一次 DeepSeek 并归档。"""
        self._cancel_session_timer()
        with self._session_lock:
            if self._current_session_id == sid:
                self._current_session_id = None
        if not self.store or not sid:
            return
        try:
            self.store.close_session(sid, reason)
            rec = self.store.get(sid)
        except Exception as exc:
            log(f"关闭会话失败（忽略）：{exc}")
            return
        if not rec or not rec.get("base_question"):
            return
        fresh = bool(rec.get("final_answer")) and rec.get("synthesis_revision") == rec.get("revision")
        if fresh:
            log(f"会话 {sid} 结束（{reason}），已有最新整段打通版")
            return
        self._submit_session_synthesis(sid, display=display, reason=reason)

    def _schedule_session_synthesis(self, sid: str | None, delay: float | None = None) -> None:
        """安静若干秒后自动把整段会话重新问一遍 DeepSeek 做通。"""
        if not self.store or not sid or self.stop_evt.is_set():
            return
        try:
            rec0 = self.store.get(sid)
        except Exception:
            rec0 = None
        if rec0 and socratic.resolve_subject(str(rec0.get("base_question") or ""), self.cfg):
            log(f"会话 {sid} 是循循善诱 Socratic 会话：不自动整段打通，等待学生下一步（说「结束」再做回顾）")
            return
        self._cancel_session_timer()
        if delay is None:
            delay = float(self.cfg.get("session_synthesis_delay_s", 6.0))
        delay = max(0.8, float(delay))

        def _fire() -> None:
            if self.stop_evt.is_set() or self.paused:
                return
            with self._session_lock:
                current = self._current_session_id
            if current != sid:
                return
            self._submit_session_synthesis(sid, display=True, reason="auto")

        timer = threading.Timer(delay, _fire)
        timer.daemon = True
        with self._session_lock:
            self._session_synth_timer = timer
        timer.start()

    def _submit_session_synthesis(self, sid: str | None, display: bool = True, reason: str = "auto") -> None:
        if not self.store or not sid or self.stop_evt.is_set():
            return
        try:
            rec = self.store.get(sid)
        except Exception:
            rec = None
        if not rec or not rec.get("base_question"):
            return
        if rec.get("final_answer") and rec.get("synthesis_revision") == rec.get("revision"):
            return
        with self._session_lock:
            if sid in self._session_synth_running:
                return
            self._session_synth_running.add(sid)
        try:
            self.solver.submit(self._session_synthesis_job, sid, bool(display), reason)
        except Exception as exc:
            with self._session_lock:
                self._session_synth_running.discard(sid)
            log(f"提交整段打通任务失败: {exc}")

    def _on_answer_recorded(self, sid: str | None, question: str, answer: str,
                            elapsed: float, usage: dict[str, Any], mode: str = "",
                            extra: dict[str, Any] | None = None) -> None:
        if not self.store or not sid:
            return
        if self._parse_memory_command(question) is not None:
            return  # “记住/忘记”只写记忆，不进题目会话
        try:
            self.store.record_assistant(sid, "answer", answer, seconds=elapsed, usage=usage,
                                        question=question, extra=extra)
            rec = self.store.get(sid)
        except Exception as exc:
            log(f"写会话快答失败（忽略）：{exc}")
            return
        if not rec:
            return
        if rec.get("ended_at"):
            # 同一句里说了“问题+结束”：快答完后立刻整段打通
            with self._session_lock:
                self._closing_session_id = sid
            self._submit_session_synthesis(sid, display=True, reason="end")
        else:
            self._schedule_session_synthesis(sid)

    def _session_synthesis_job(self, sid: str, display: bool = True, reason: str = "auto") -> None:
        """整段会话打通：把原问题+所有补充合并后重新问 DeepSeek，给出真正完整的思路/方法。"""
        t0 = time.time()
        try:
            if self.stop_evt.is_set() or not self.store or not self.api_key:
                return
            rec = self.store.get(sid)
            if not rec or not rec.get("base_question"):
                return
            combined = combine_session_question(rec.get("base_question", ""), rec.get("supplements", []))
            if not combined:
                return
            rev = int(rec.get("revision") or 0)
            if rec.get("final_answer") and rec.get("synthesis_revision") == rev:
                return
            log(f"会话 {sid} 开始整段打通（原因={reason}，原问+补充 {rec.get('revision', 0)} 条信息）：{combined[:120]!r}")
            fr = self._select_frame()
            if fr is None:
                log("整段打通暂无新鲜画面，尝试自动恢复摄像头…")
                for _ in range(12):
                    if self.stop_evt.is_set():
                        return
                    self._ensure_camera_inline()
                    fr = self._select_frame()
                    if fr is not None:
                        break
                    time.sleep(0.3)
            if fr is None:
                raise RuntimeError("整段打通时摄像头没有画面")
            full_b64, crop_b64, img_info = self._frame_images(fr)
            meta: dict[str, Any] = {"qtype": "", "visual": "", "kb_hits": 0, "synthesis": True}
            messages = self._build_messages(combined, full_b64, crop_b64, meta_out=meta, synthesis=True, session_id=sid, send_images=False)
            answer, usage, err = self._solve_fast(messages, combined, meta=meta)
            elapsed = time.time() - t0
            if not answer:
                raise RuntimeError(err or "模型没有返回整段打通结果")
            if meta.get("socratic"):
                answer = socratic.clean_for_board(answer)
            # 如果期间学生又补充了新要求，旧版本的打通结果丢弃，等新一轮再打通
            rec_now = self.store.get(sid)
            if not rec_now or int(rec_now.get("revision") or 0) != rev:
                log(f"会话 {sid} 在整段打通期间出现新补充，丢弃旧版本结果，等待重新打通")
                if not self.stop_evt.is_set():
                    with self._session_lock:
                        cur = self._current_session_id
                    if cur == sid:
                        # 稍后重试，避免“新补充到达时旧任务正好在跑”导致永远不再打通
                        threading.Timer(1.0, lambda: self._submit_session_synthesis(sid, display=True, reason="retry")).start()
                return
            self.store.record_assistant(sid, "synthesis", answer, seconds=elapsed, usage=usage, question=combined)
            self._record_usage("session_synthesis", usage, elapsed)
            try:
                stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                (SOLUTION_DIR / f"session_{stamp}_{sid}.md").write_text(
                    f"会话：{sid}\n合并要求：{combined}\n耗时：{elapsed:.2f}s\n\n{answer}\n", encoding="utf-8")
            except Exception:
                pass
            prompt_tokens = int((usage or {}).get("prompt_tokens") or 0)
            completion_tokens = int((usage or {}).get("completion_tokens") or 0)
            cost = prompt_tokens * 1e-6 + completion_tokens * 4e-6
            self._write_request_log({
                "event": "synthesis", "session_id": sid, "question": combined, "reason": reason,
                "latency_s": round(elapsed, 2), "answer_chars": len(answer), "usage": usage or {},
                "cost_cny": round(cost, 6), "image": img_info, "qtype": meta.get("qtype", ""),
                "visual": meta.get("visual", ""), "kb_hits": int(meta.get("kb_hits") or 0),
                "socratic": meta.get("socratic", ""),
            })
            log(f"会话 {sid} 整段打通完成 {elapsed:.2f}s，{len(answer)} 字（{reason}）")
            with self._session_lock:
                current = self._current_session_id
            if display and not self.stop_evt.is_set() and not self.paused and current in (sid, None):
                self._stage("downlink", "整段会话打通完成，下传新内容")
                self._emit("answer_done", text=answer, question=combined, seconds=elapsed, usage=usage,
                           kind="session_synthesis", session_id=sid)
                if bool(self.cfg.get("voice_reply_on_synthesis", False)) and self._voice_reply_enabled():
                    self.solver.submit(self._voice_reply_job, combined, answer)
        except Exception as exc:
            msg = str(exc)
            log(f"会话 {sid} 整段打通失败: {msg}")
            try:
                if self.store:
                    self.store.record_error(sid, "synthesis_error", msg)
            except Exception:
                pass
            try:
                if self.store:
                    rec = self.store.get(sid) or {}
                    combined = combine_session_question(rec.get("base_question", ""), rec.get("supplements", []))
                    self._write_request_log({
                        "event": "synthesis_failed", "session_id": sid, "question": combined,
                        "latency_s": round(time.time() - t0, 2), "error": msg[:500],
                    })
            except Exception:
                pass
        finally:
            with self._session_lock:
                self._session_synth_running.discard(sid)

    def set_resume_context(self, payload: dict[str, Any]) -> None:
        """历史回看里点“继续讨论此题”：记住这道旧题，下一次“加特林”新会话基于它继续讨论。"""
        q = str(payload.get("question") or "").strip()
        a = str(payload.get("text") or "").strip()
        if not q:
            return
        self._resume_context = {
            "question": q,
            "answer": a,
            "session_id": str(payload.get("session_id") or ""),
        }
        log(f"已选定历史问题用于继续讨论：{q[:80]!r}")

    def _wrap_resume_question(self, question: str, ctx: dict[str, Any]) -> str:
        old_q = re.sub(r"\s+", " ", str(ctx.get("question") or "")).strip()
        old_a = re.sub(r"[ \t]+", " ", str(ctx.get("answer") or "")).strip()
        if len(old_q) > 260:
            old_q = old_q[:259] + "…"
        if len(old_a) > 900:
            old_a = old_a[:899] + "…"
        return (
            "【继续讨论之前的问题】\n"
            f"原问题：{old_q}\n"
            f"之前的解答要点：{old_a}\n"
            f"现在我的新要求：{question}\n"
            "请结合当前摄像头里的试卷画面、原问题和之前的解答，在这个基础上继续深入讲解；"
            "默认仍然不要给最终答案，只给思路、关键步骤和启发，除非我明确要答案。"
        )

    def _route_utterance(self, text: str) -> None:
        """把一句 ASR 结果路由为：唤醒/结束/忽略/提问（单独方法，便于离线测试）。"""
        text = (text or "").strip()
        if not text:
            self._emit("transcript", text="", final=True)
            if self.state in ("listening", "recognizing"):
                self.set_state("idle", self._idle_wait_detail())
            return
        wake_mode = bool(self.cfg.get("wake_mode", True))
        if wake_mode:
            # 1) 听到“加特林”= 新 session 开始；上一个 session 到这一刻结束
            m = _WAKE_RE.search(text)
            if m:
                old_sid = getattr(self, "_current_session_id", None)
                if old_sid:
                    self._close_session(old_sid, "next_wake", display=False)
                self._session_topic = None
                self._session_supplements = []
                self._session_resume = self._resume_context
                self._resume_context = None
                self.session_active = True
                self._closing_session_id = None
                sid: str | None = None
                if self.store:
                    try:
                        sid = str(self.store.start_session().get("id") or "") or None
                    except Exception as exc:
                        log(f"创建会话记录失败（忽略，不影响解题）：{exc}")
                self._current_session_id = sid
                self._write_request_log({
                    "event": "session", "session_id": sid or "",
                    "text": "▶ 新会话开始（加特林）：后续不带触发词的要求都算本会话补充；数理化逐层提示，其他科目安静几秒自动整段打通",
                })
                log(f"新会话开始 session={sid}（触发词：加特林）" +
                    (" · 带历史问题继续讨论" if self._session_resume else ""))
                # 去掉这句话里所有“加特林/加特林机枪”触发词（孩子常会连喊好几遍唤醒）
                rest = _WAKE_RE.sub(" ", text).strip(" ，,。！？!?、")
                rest = re.sub(r"^(?:开始|开机|启动|吧|啊|呀|好的|好)[，,。！？!?\s]*", "", rest).strip(" ，,。！？!?、")
                if not rest or legacy.is_filler(rest):
                    self._emit("transcript", text="", final=True)
                    self.set_state("listening", "已唤醒 · 直接说问题，停顿约 1.5 秒自动解答")
                    self._stage("receive", "听到「加特林」，已唤醒正在接收")
                    self._prefetch_frame_for_speech()
                    return
                text = rest
            elif not self.session_active:
                # 待命区间：没听到“加特林”一律不回答，彻底避免电视/闲聊/半句话误触发
                log(f"待命中（未唤醒），忽略：{text!r}")
                self._emit("transcript", text="", final=True)
                if self.state in ("listening", "recognizing"):
                    self.set_state("idle", self._idle_wait_detail())
                return
            # 2) 提问区间内：一旦听到“结束”立即收尾；它后面的话一律不再响应，直到下一次“加特林”
            #    （若一句里是“问题+结束”，只处理“结束”之前的内容，再把整段会话打通）
            me = _END_RE.search(text)
            if me:
                before = text[:me.start()].strip(" ，,。！？!?、")
                after = text[me.end():].strip(" ，,。！？!?、")
                self._cancel_session_timer()
                self._kill_tts()
                if after and not legacy.is_filler(after):
                    log(f"结束：忽略「结束」之后的内容：{after!r}")
                sid = getattr(self, "_current_session_id", None)
                resume_ctx = getattr(self, "_session_resume", None)
                self.session_active = False
                self._session_topic = None
                self._session_supplements = []
                self._session_resume = None
                if self.store and sid:
                    try:
                        self.store.record_user(sid, "end", text)
                    except Exception:
                        pass
                self._emit("transcript", text="", final=True)
                if before and not legacy.is_filler(before):
                    kind = "question"
                    ask_text = before
                    if self.store and sid:
                        rec_now = self.store.get(sid) or {}
                        kind = "question" if not rec_now.get("base_question") else "supplement"
                    if kind == "question" and resume_ctx:
                        ask_text = self._wrap_resume_question(before, resume_ctx)
                        log(f"同句结束：带历史问题继续讨论 {before[:50]!r}")
                    if self.store and sid:
                        self.store.record_user(sid, kind, ask_text)
                        self.store.close_session(sid, "end")
                    self._write_request_log({"event": "session", "session_id": sid or "",
                                             "text": "■ 结束：先答这一句，再把整段会话打通"})
                    log("结束：先答当前这一句，再整段打通，回到待命")
                    self._closing_session_id = sid
                    self._current_session_id = None
                    self._session_topic = None
                    self._session_supplements = []
                    self.ask_async(ask_text, session_id=sid)
                    return
                if self.store and sid:
                    try:
                        self.store.close_session(sid, "end")
                    except Exception:
                        pass
                self._current_session_id = None
                self._closing_session_id = sid
                self._write_request_log({"event": "session", "session_id": sid or "",
                                         "text": "■ 结束：关闭当前会话，回到待命"})
                log("结束：关闭当前会话，回到待命")
                rec = self.store.get(sid) if (self.store and sid) else None
                if rec and rec.get("base_question"):
                    if rec.get("final_answer") and rec.get("synthesis_revision") == rec.get("revision"):
                        # 已经打通好：直接把最新打通版再推回白板并留档
                        self._emit("answer_done", text=rec["final_answer"],
                                   question=rec.get("final_question") or rec.get("base_question"),
                                   seconds=0, usage={}, kind="session_synthesis", session_id=sid)
                    else:
                        self._submit_session_synthesis(sid, display=True, reason="end")
                self.set_state("idle", self._idle_wait_detail())
                return
            if legacy.is_filler(text):
                self._emit("transcript", text="", final=True)
                return
            is_mem_cmd = self._parse_memory_command(text) is not None
            if is_mem_cmd:
                if self.store and self._current_session_id:
                    try:
                        self.store.record_user(self._current_session_id, "note", text)
                    except Exception:
                        pass
                self._emit("transcript", text=text, final=True)
                self.ask_async(text)
                return
            if self._session_topic:
                # 没再说“加特林”：当作对上一问的补充/更新，把本会话里所有补充累积后一起重答
                supps = getattr(self, "_session_supplements", None)
                if supps is None:
                    supps = []
                    self._session_supplements = supps
                supps.append(text.rstrip("。"))
                if len(supps) == 1:
                    sup_text = supps[0]
                else:
                    sup_text = "；".join(f"({i + 1}) {x}" for i, x in enumerate(supps))
                combined = (f"{self._session_topic.rstrip('。')}。补充要求：{sup_text}。"
                            "（这是学生对上一问的补充，请结合上一问的题目与之前解答，重新给出更新后的结果）")
                if self.store and self._current_session_id:
                    try:
                        self.store.record_user(self._current_session_id, "supplement", text)
                    except Exception as exc:
                        log(f"写会话补充失败（忽略）：{exc}")
                log(f"补充追问（累计 {len(supps)} 条，结合上一问）：{text!r}")
                self._emit("transcript", text=text, final=True)
                self.ask_async(combined)
                return
            ask_text = text
            resume_ctx = getattr(self, "_session_resume", None)
            if resume_ctx:
                ask_text = self._wrap_resume_question(text, resume_ctx)
                self._session_resume = None
                log(f"带历史问题继续讨论 {text[:60]!r}")
            self._session_topic = ask_text
            if self.store and self._current_session_id:
                try:
                    self.store.record_user(self._current_session_id, "question", ask_text)
                except Exception as exc:
                    log(f"写会话首问失败（忽略）：{exc}")
            self._emit("transcript", text=text, final=True)
            self.ask_async(ask_text)
            return
        # 关闭唤醒词时保持旧行为：直接按提问过滤触发
        if legacy.is_filler(text):
            self._emit("transcript", text="", final=True)
            if self.state in ("listening", "recognizing"):
                self.set_state("idle", self._idle_wait_detail())
            return
        is_mem_cmd = self._parse_memory_command(text) is not None
        if not is_mem_cmd and not looks_like_request(text):
            # 电视/闲聊/半句话不触发解题，省 key 也避免把真正的问题搅乱
            log(f"忽略（背景声/半句话/系统反馈，不解题）：{text!r}")
            self._emit("transcript", text="", final=True)
            if self.state in ("listening", "recognizing"):
                self.set_state("idle", self._idle_wait_detail())
            return
        self._emit("transcript", text=text, final=True)
        self.ask_async(text)

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        if paused:
            self._cancel_session_timer()
            self._kill_tts()
            self.set_state("paused", "已暂停")
        else:
            try:
                if self.vad is not None:
                    self.vad.reset()
            except Exception:
                pass
            self._flush_audio()
            self._emit("transcript", text="", final=True)
            # 恢复后如果当前会话还有没打通的新内容，继续安排整段打通
            sid = getattr(self, "_current_session_id", None)
            if sid and self.store:
                rec = self.store.get(sid)
                if rec and rec.get("base_question") and not (rec.get("final_answer") and rec.get("synthesis_revision") == rec.get("revision")):
                    self._schedule_session_synthesis(sid)
            self.set_state("idle", self._idle_wait_detail())

    def set_wake_mode(self, on: bool) -> None:
        """界面「唤醒词」勾选框：开=说「加特林」才提问；关=回到旧版直接按提问过滤。"""
        on = bool(on)
        self._kill_tts()
        self.cfg["wake_mode"] = on
        sid = getattr(self, "_current_session_id", None)
        if sid:
            self._close_session(sid, "wake_mode", display=False)
        self.session_active = False
        self._session_topic = None
        self._session_supplements = []
        self._session_resume = None
        self._resume_context = None
        self._current_session_id = None
        try:
            if self.vad is not None:
                self.vad.reset()
        except Exception:
            pass
        self._flush_audio()
        try:
            self._sync_hotkey_settings()
        except Exception as exc:
            log(f"同步热键设置失败（忽略）：{exc}")
        self._emit("transcript", text="", final=True)
        log(f"唤醒词开关：{'开（句中有「加特林」才进入提问）' if on else '关（直接开口按提问过滤）'}")
        if not self.paused:
            self.set_state("idle", self._idle_wait_detail() if on else "待机中 · 纸面变化时自动看卷")

    # ---- 语音讲解（TTS）：白板先出，再让 DeepSeek 把解答改写成 60~110 字老师口吻的提示，用内置扬声器念出来
    def _spoken_script(self, question: str, answer: str) -> tuple[str, dict[str, Any], float]:
        max_chars = int(self.cfg.get("voice_reply_max_chars", 90))
        prompt = (
            "你是一位坐在高中生旁边的全科老师，刚在白板上写完了这道题的解答。请把解答改写成一段直接说给学生听的口语讲解。\n"
            "要求：\n"
            f"1. 50到{max_chars}个字，最多别超过{max_chars + 10}字；\n"
            "2. 第一句直接讲“这题的关键/提示是……”，不要“你好、好的、我们来看、下面是”等任何开场和客套；\n"
            "3. 绝对不要逐句念白板原文，不要复述题干，不要念公式推导细节；只讲：大概是什么意思、为什么给这个提示、来龙去脉，必要时补一句背景知识；\n"
            "4. 用“先……然后……注意……”这种口语，循序渐进，像老师当面点拨，最后留一句引导学生自己往下做；\n"
            "5. 不要写 LaTeX、$、#、* 等符号；数学用口语说，例如“x 的平方”“以 a 为底的对数”；\n"
            "6. 默认不要把最终答案直接说出来（除非白板解答里已经给出了最终答案，也只轻轻点一下结论，不念完整计算）。\n\n"
            f"学生问：{question}\n白板解答：\n{answer[:2200]}"
        )
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是高中全科老师，口语讲解简洁、有启发性、不客套、不念稿。"},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 320,
            "temperature": 0.35,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        headers = {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"}
        timeout = httpx.Timeout(14.0, connect=6.0)
        t0 = time.time()
        for attempt in range(2):
            try:
                r = self._http().post(self.api_url, headers=headers, json=payload, timeout=timeout)
                if r.status_code == 200:
                    data = r.json()
                    msg = ((data.get("choices") or [{}])[0] or {}).get("message") or {}
                    text = str(msg.get("content") or "").strip()
                    text = re.sub(r"```.*?```", "", text, flags=re.S)
                    text = re.sub(r"[$#*`]", "", text)
                    text = re.sub(r"\s+", " ", text).strip()
                    if text:
                        # 按句子截到上限附近，避免硬切半句
                        lim = max_chars + 10
                        if len(text) > lim:
                            cut = max(text.rfind(p, 0, lim) for p in "。！？；")
                            text = text[: cut + 1] if cut >= 30 else text[:lim].rstrip("，、, ") + "。"
                        return text, (data.get("usage") or {}), time.time() - t0
                if r.status_code in (400, 422) and "thinking" in payload:
                    payload.pop("thinking", None)
                    continue
                log(f"语音讲解生成失败：HTTP {r.status_code} {r.text[:120]}")
                return "", {}, time.time() - t0
            except Exception as exc:
                log(f"语音讲解生成异常（第{attempt + 1}次）：{type(exc).__name__}: {exc}")
        return "", {}, time.time() - t0

    def _voice_reply_enabled(self) -> bool:
        """第三轮：语音输出总开关。默认关闭（voice_reply=false / tts_engine=off），
        关闭时不加载本地 TTS、不请求语音讲解、不调用 say/afplay；麦克风输入/ASR 不受影响。"""
        try:
            if not bool(self.cfg.get("voice_reply", False)):
                return False
            return str(self.cfg.get("tts_engine", "off")).lower() not in ("off", "none", "0", "false", "")
        except Exception:
            return False

    def _local_tts_wanted(self) -> bool:
        if not self._voice_reply_enabled():
            return False
        if local_tts is None:
            return False
        if str(self.cfg.get("tts_engine", "off")).lower() not in ("auto", "local", "matcha"):
            return False
        if self._local_tts_fail_count >= 2:
            return False
        try:
            return bool(local_tts.model_available())
        except Exception:
            return False

    def _preload_local_tts(self) -> None:
        try:
            ok = local_tts.load(threads=int(self.cfg.get("local_tts_threads", 4)))
            if ok:
                log(f"本地语音模型已就绪（Matcha-TTS zh-baker + Vocos，加载 {local_tts.load_seconds():.1f}s）")
            else:
                log(f"本地语音模型加载失败，回退系统 say：{local_tts.load_error()}")
        except Exception as exc:
            log(f"本地语音模型预加载异常，回退系统 say：{exc}")
        finally:
            self._local_tts_ready.set()

    def _synth_local(self, text: str) -> tuple[np.ndarray, int] | None:
        """用本地 Matcha-TTS 合成；失败自动回退 say。"""
        if not self._local_tts_wanted():
            return None
        try:
            res = local_tts.synthesize(
                text,
                speed=float(self.cfg.get("local_tts_speed", 0.88)),
                sid=int(self.cfg.get("local_tts_sid", 0)),
                threads=int(self.cfg.get("local_tts_threads", 4)),
            )
            if not res:
                self._local_tts_fail_count += 1
                log(f"本地语音合成失败（第 {self._local_tts_fail_count} 次），回退系统 say")
                return None
            pcm, sr, secs, prepared = res
            dur = len(pcm) / max(1, sr)
            log(f"本地语音合成：朗读 {len(prepared)} 字，音频 {dur:.1f}s，耗时 {secs:.2f}s（RTF {secs / max(dur, 0.01):.2f}）")
            self._local_tts_fail_count = 0
            return pcm, sr
        except Exception as exc:
            self._local_tts_fail_count += 1
            log(f"本地语音合成异常（第 {self._local_tts_fail_count} 次），回退系统 say：{type(exc).__name__}: {exc}")
            return None

    def _play_pcm_via_builtin(self, pcm: np.ndarray, sr: int) -> bool:
        """播放 PCM 到内置扬声器；同一时刻只允许一个播放流，失败重试一次。"""
        try:
            import sounddevice as sd
            idx = legacy._find_builtin_speaker_index()
            if idx is None:
                return False
            with self._audio_play_lock:
                ctrl = legacy._CoreAudioMute.instance()
                old_mute = ctrl.get_mute()
                changed = old_mute == 1 and ctrl.set_mute(0)
                if changed:
                    time.sleep(0.12)
                try:
                    last_exc: Exception | None = None
                    for attempt in range(2):
                        try:
                            sd.stop()
                            sd.play(pcm, sr, device=idx)
                            sd.wait()
                            return True
                        except Exception as exc:
                            last_exc = exc
                            try:
                                sd.stop()
                            except Exception:
                                pass
                            time.sleep(0.25)
                    log(f"内置扬声器播报失败（已重试），回退系统输出：{last_exc}")
                    return False
                finally:
                    if changed:
                        time.sleep(0.08)
                        ctrl.set_mute(1)
        except Exception as exc:
            log(f"内置扬声器播报异常，回退系统输出：{exc}")
            return False

    def _speak_via_builtin(self, text: str, voice: str, rate: int) -> bool:
        """用 macOS say 生成语音，再交给内置扬声器播放（本地语音失败时的回退）。"""
        try:
            import wave
            idx = legacy._find_builtin_speaker_index()
            if idx is None:
                return False
            aiff = APPDIR / "voice_reply.aiff"
            wav = APPDIR / "voice_reply.wav"
            subprocess.run(["/usr/bin/say", "-v", voice, "-r", str(rate), "-o", str(aiff), text],
                           check=True, timeout=30, capture_output=True)
            subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@44100", "-c", "1", str(aiff), str(wav)],
                           check=True, timeout=20, capture_output=True)
            with wave.open(str(wav), "rb") as wf:
                sr = wf.getframerate()
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            if pcm.size == 0:
                return False
            return self._play_pcm_via_builtin(pcm, sr)
        except Exception as exc:
            log(f"内置扬声器播报失败，回退系统 say：{exc}")
            return False

    def _speak_text(self, text: str) -> None:
        if not self._voice_reply_enabled():
            return
        text = str(text or "").strip()
        if not text or self.stop_evt.is_set():
            return
        # 最新一条优先：新播报到来时先打断正在播放的旧播报，再排队进入串行区
        self._speech_epoch += 1
        my_epoch = self._speech_epoch
        self._kill_tts()
        with self._speak_lock:
            if my_epoch != self._speech_epoch or self.stop_evt.is_set() or self.paused:
                return
            self._speak_text_locked(text, my_epoch)

    def _speak_text_locked(self, text: str, my_epoch: int) -> None:
        voice = str(self.cfg.get("voice", "Tingting"))
        rate = int(self.cfg.get("tts_rate", 190))
        try:
            self.tts_active = True
            # 1) 优先本机神经网络语音（Matcha-TTS，纯离线，声音自然、语速可控）
            if self._local_tts_wanted():
                local = self._synth_local(text)
                if my_epoch != self._speech_epoch or self.stop_evt.is_set() or not self.tts_active:
                    return
                if local is not None:
                    pcm, sr = local
                    if bool(self.cfg.get("tts_use_builtin_speaker", True)) and self._play_pcm_via_builtin(pcm, sr):
                        return
                    # 内置扬声器不可用时用默认输出播放本地合成音频
                    try:
                        wav = APPDIR / "voice_reply_local.wav"
                        local_tts.write_wav(pcm, sr, wav)
                        with self.tts_lock:
                            self.tts_proc = subprocess.Popen(
                                ["/usr/bin/afplay", str(wav)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            )
                        proc = self.tts_proc
                        try:
                            proc.wait(timeout=45)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        return
                    except Exception as exc:
                        log(f"本地语音播放失败，回退系统 say：{exc}")
            # 2) 回退 macOS say（Tingting，较慢语速）
            if my_epoch != self._speech_epoch or self.stop_evt.is_set():
                return
            if bool(self.cfg.get("tts_use_builtin_speaker", True)) and self._speak_via_builtin(text, voice, rate):
                return
            with self.tts_lock:
                self.tts_proc = subprocess.Popen(
                    ["/usr/bin/say", "-v", voice, "-r", str(rate), text],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True,
                )
            proc = self.tts_proc
            try:
                proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception as exc:
            log(f"TTS 失败：{exc}")
        finally:
            time.sleep(0.15)
            self.tts_active = False
            with self.tts_lock:
                self.tts_proc = None
            try:
                if self.vad is not None:
                    self.vad.reset()
            except Exception:
                pass
            self._flush_audio()

    def _kill_tts(self) -> None:
        with self.tts_lock:
            proc = self.tts_proc
            self.tts_proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        self.tts_active = False

    def _voice_reply_job(self, question: str, answer: str) -> None:
        if not self._voice_reply_enabled():
            return
        try:
            if self.stop_evt.is_set() or self.paused or not self.cfg.get("voice_reply", True):
                return
            spoken_answer = re.sub(r"```widget[ \t]*\n[\s\S]*?```", "", answer).strip()
            # Socratic 短提示：直接把这一句提示做口播，不再多花一次 API 让模型改写成 90 字讲稿
            if socratic.is_socratic_answer(answer):
                voice_line = socratic.voice_text(answer)
                if voice_line:
                    if self.stop_evt.is_set() or self.paused:
                        return
                    now = time.time()
                    if voice_line == self._last_voice_text and now - self._last_voice_ts < 8.0:
                        log("语音提示与上一条相同，跳过重复播报")
                        return
                    self._last_voice_text = voice_line
                    self._last_voice_ts = now
                    log(f"Socratic 语音提示（{len(voice_line)}字）：{voice_line}")
                    self._speak_text(voice_line)
                    return
            script, usage, secs = self._spoken_script(question, spoken_answer)
            if usage:
                self._record_usage("voice", usage, secs)
            if not script or self.stop_evt.is_set() or self.paused:
                return
            now = time.time()
            if script == self._last_voice_text and now - self._last_voice_ts < 8.0:
                log("语音讲解与上一条相同，跳过重复播报")
                return
            self._last_voice_text = script
            self._last_voice_ts = now
            log(f"语音讲解（{len(script)}字）：{script}")
            self._speak_text(script)
        except Exception as exc:
            log(f"语音讲解失败：{exc}")

    # ---- solving
    def _build_messages(self, question: str, full_b64: str, crop_b64: str | None, *,
                        meta_out: dict[str, Any] | None = None, synthesis: bool = False,
                        session_id: str | None = None, send_images: bool = True,
                        crop_only: bool = False, reuse_note: bool = False) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = []
        if send_images and (full_b64 or crop_b64):
            if crop_only and crop_b64:
                content.append({"type": "text", "text": "图1：摄像头 4K 原帧自动摆正后的高清纸面区域（只发这一张，按它读题；小字公式也按原图看清）。"})
                content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + self._fit_model_b64(crop_b64)}})
            else:
                content.append({"type": "text", "text": "图1：摄像头原始画面；图2：自动摆正后的高清纸面区域（最清晰，优先按图2读题）。"})
                content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + self._fit_model_b64(full_b64)}})
                if crop_b64:
                    content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + self._fit_model_b64(crop_b64)}})
        elif reuse_note:
            content.append({"type": "text", "text": "（同一道题的后续追问：画面未变，不再重复发图。请沿用本会话第一条消息里的原图和之前【题干】内容，不要当新题。）"})
        rec = None
        if self.store and session_id:
            try:
                rec = self.store.get(session_id)
            except Exception:
                rec = None
        base_q = str((rec or {}).get("base_question") or question)
        soc_block, soc_meta = socratic.prompt_block(
            question, self.cfg, synthesis=synthesis, base_question=base_q)
        soc_on = bool(soc_meta.get("socratic"))
        want = wants_answer(question)
        if soc_on:
            # 循循善诱 Socratic：本轮只看“原题 + 之前提示记录 + 学生刚才说”，不把累计补充当成重做全题的要求
            if synthesis:
                b, h, _ = socratic.dialogue_context(
                    rec, question, synthesis=True, max_turns=int(self.cfg.get("socratic_history_turns", 10)))
                user_text = socratic.build_user_text(b or base_q, h, "", synthesis=True)
            else:
                b, h, latest = socratic.dialogue_context(
                    rec, question, max_turns=int(self.cfg.get("socratic_history_turns", 10)))
                user_text = socratic.build_user_text(b or base_q, h, latest, pressure=want)
            content.append({
                "type": "text",
                "text": (user_text + "\n\n（公式用 LaTeX：行内 $...$，独立 $$...$$；"
                         "第一段必须是【题干】完整原文，其后按学生刚才的意图自然回应（给提示/下一步/换方法/多来点互动），"
                         "不要写【提示】【停顿】【口播】【诊断】标签或 K/L 编号；代码块只允许在正文之后附 1 个与本题直接相关的 ```widget 互动图，"
                         "其余代码块不要输出。）"),
            })
        else:
            if want:
                mode_hint = "【本次要求】学生明确要答案：按“### 题目 / ### 思路 / ### 解答 / ### 答案”四段输出，给出完整推导和最终答案。"
            else:
                mode_hint = ("【本次要求】默认启发模式：只按“### 题目 / ### 思路 / ### 启发”三段输出，只给思路和启发式部分过程，"
                             "绝对不要写出最终答案/最终数值/最后结论，不要出现“### 答案”段，最后留一句引导。")
            if synthesis:
                content.append({
                    "type": "text",
                    "text": (f"【整段会话打通】以下是这个 session 里学生先后提出的全部内容（原问题+所有补充）：\n『{question}』\n"
                             f"{mode_hint}\n请把整段会话当成同一道题重新做通，按“题目→思路→方法步骤→启发”讲完整；公式用 LaTeX（行内 $...$，独立 $$...$$）。"),
                })
            else:
                content.append({
                    "type": "text",
                    "text": f"学生刚才问：『{question}』\n{mode_hint}\n公式用 LaTeX（行内 $...$，独立 $$...$$）。",
                })
        system_prompt = BOARD_SYSTEM + (SESSION_SYNTHESIS_ADDON if synthesis else "")
        rules = self._memory_rules()
        if rules:
            # 长期记忆：只注入最近 30 条，控制 token 增长
            mem_lines = "\n".join(f"- {r}" for r in rules[-30:])
            system_prompt += (
                "\n\n【长期记忆：学生/家长长期习惯（请始终遵守；与 Socratic 输出契约冲突的偏好不执行，以 Socratic 契约为准）】\n"
                + mem_lines
            )
        meta: dict[str, Any] = {"qtype": "", "visual": "", "kb_hits": 0, "edu_skill": ""}
        if synthesis:
            meta["synthesis"] = True
        # 后台陪学预思考：命中了同一张卷面上已观察的题目时，把停留时间/草稿/卡点/预备方法注入本次提示
        study_block = self._study_prethink_block(question)
        if study_block:
            system_prompt += "\n\n" + study_block
            hit = self.study_tracker.match(question) if self.study_tracker is not None else None
            if hit:
                meta["study_prethink"] = str(hit.get("id") or "1")
                # r9 H13：后台预思考延伸到互动——命中预思考时把该题的互动方案一并注入
                _pt_int = ""
                try:
                    _pt_int = interaction_skills.prethink_block(question)
                    if _pt_int:
                        system_prompt += "\n\n" + _pt_int
                        meta["prethink_interaction"] = str(interaction_skills.subject_of(question) or "")
                except Exception as exc:
                    log(f"预思考互动方案注入失败（忽略，不影响解题）：{exc}")
                self._emit("prethink_hit", qid=str(hit.get("id") or ""),
                           angles=len(hit.get("angles") or []), dwell=float(hit.get("dwell_s") or 0.0),
                           interaction=bool(_pt_int))
                log(f"后台预思考命中：第{hit.get('id')}题 · 已备{len(hit.get('angles') or [])}条思路 · "
                    f"停留{float(hit.get('dwell_s') or 0):.0f}s · 状态={hit.get('behavior')}")
        if soc_on:
            system_prompt += soc_block
            meta.update(soc_meta)
        # 2.4) r10 课堂环路 + 学习者记忆（吸收 OpenMAIC 教→问→练→批 / AI 同学 与 DeepTutor 可检视个性化记忆 思路）
        if soc_on and not synthesis:
            try:
                _cl_block, _cl_meta = classroom_loop.build_block(
                    question, session_id=str(session_id or ""), cfg=self.cfg, wants_answer=want)
                if _cl_block:
                    system_prompt += _cl_block
                    meta.update(_cl_meta)
                if bool(self.cfg.get("learner_memory_enabled", True)):
                    _lm_block = learner_memory.prompt_block(
                        max_chars=int(self.cfg.get("learner_memory_max_chars", 420)))
                    if _lm_block:
                        system_prompt += "\n\n" + _lm_block
                        meta["learner_memory"] = 1
            except Exception as exc:
                log(f"课堂环路/学习者记忆注入失败（忽略，不影响解题）：{exc}")
        # 3) r9 互动技能（H11/H12）：按学科注入「本题最相关的本地互动组件 + 参数速查 + 台账技能一句话」
        try:
            _isk = interaction_skills.prompt_block(
                question, subject=(str(soc_meta.get("socratic") or "") or None) if soc_on else None)
            if _isk:
                system_prompt += "\n\n" + _isk
                meta["interaction_skill"] = str(interaction_skills.subject_of(question) or (soc_meta.get("socratic") if soc_on else "") or "")
        except Exception as exc:
            log(f"互动技能提示注入失败（忽略，不影响解题）：{exc}")
        # 3.1) LiveBook 240 张本地 3D/2D 活页：按题面匹配课例，让模型直接输出 livebook widget
        try:
            _lbk = interaction_skills.livebook_block(
                question, subject=(str(soc_meta.get("socratic") or "") or None) if soc_on else None)
            if _lbk:
                system_prompt += "\n\n" + _lbk
                meta["livebook_block"] = 1
        except Exception as exc:
            log(f"活页课本提示注入失败（忽略，不影响解题）：{exc}")
        # 1) 本地题型技能库：Socratic 模式下不再用旧的“题型必讲点/强制 widget”块，避免与
        #    “一次只给一层≤60字提示、绝不泄漏中间结论”冲突。图形需求由 Socratic 契约按学生要求放行。
        if bool(self.cfg.get("qtypes_enabled", True)) and not soc_on:
            try:
                qblock, qhits = qtypes.prompt_block(question, include_widget=True)
                if qblock:
                    system_prompt += qblock
                    meta["qtype"] = str(qhits[0].get("name") or "") if qhits else ""
                    meta["visual"] = str(qhits[0].get("visual") or "") if qhits else ""
            except Exception as exc:
                log(f"题型库匹配失败（忽略，不影响解题）：{exc}")
        # 1.5) 教育方法技能包：学生说“错题总错/考前焦虑/背了就忘/不想学/家长怎么沟通”等，注入 1 个方法技能
        if bool(self.cfg.get("edu_skills_enabled", True)):
            try:
                eblock, emeta = edu_skills.prompt_block(
                    question, max_chars=int(self.cfg.get("edu_skill_max_chars", 900)))
                if eblock:
                    system_prompt += eblock
                    meta["edu_skill"] = str(emeta.get("id") or "")
            except Exception as exc:
                log(f"教育技能匹配失败（忽略，不影响解题）：{exc}")
        # 2) 本地知识库：检索教材/错题讲义/方法论片段作背景（仅背景参考，不照搬答案）
        if bool(self.cfg.get("kb_enabled", True)):
            try:
                kb_ctx, khits = kb.context_for(
                    question,
                    k=int(self.cfg.get("kb_top_k", 3)),
                    max_chars=int(self.cfg.get("kb_max_chars", 760)),
                )
                meta["kb_hits"] = len(khits)
                if kb_ctx:
                    system_prompt += (
                        "\n\n【本地知识库检索片段（来自本地教材/错题攻关讲义/方法论，仅作方法/知识点参考，绝不是题目来源，不得把片段里的例题/第几题当成学生当前的题；"
                        "若与图中真实题目不一致，一律以图片为准；不要照搬片段里的答案）】\n" + kb_ctx
                    )
            except Exception as exc:
                log(f"知识库检索失败（忽略，不影响解题）：{exc}")
        if soc_on:
            system_prompt += (
                "\n\n【最终提醒】当前是「循循善诱」Socratic 模式：第一段必须用【题干】开头，按当前图片把题干一五一十完整抄出来"
                "（含题号、全部条件、全部小问与单位，一题不漏；看不到学生说的题就直说“画面中看不到第 X 题…”，【区域】写 none，绝不改答题库里的题）。"
                "题干之后按学生刚才的意图自然回应：要提示就给提示；说“下一步”就在前文基础上推进一小步；说“换个方法”就换一种思路角度；"
                "说“多来点互动/画个图”就优先给互动图或可操作演示；默认只推进一小步，循循善诱。"
                "不要写【提示】【停顿】【口播】【诊断】这些标签，不要写 K1~K6、L0~L3，不要套固定三段/四段/四行模板；"
                "绝不写最终答案、最终数值、选项或完整推导。"
                "最后另起一行隐藏定位【区域】x1,y1,x2,y2（把当前图片看成 1000×1000 的像素坐标，框住你抄录的整道题：从题号到最后一小问全部覆盖，四周留 2%~4% 安全边距；宁可稍大也不要切掉题号/行首/最后一问/图形；框不准写 0,0,1000,1000；看不到题写【区域】none；这行学生看不到）。"
                "再另起一行隐藏【角度】θ（-180~180 的浮点数，顺时针为正，可带小数如 -15.3 或 20.5）：表示你看到的这张图还需顺时针旋转 θ° 才能让所有文字行完全水平正向横排；正向写 0，倒置写 180，横躺写 90 或 270，轻微拍斜（5°/15°/20°/-12° 等）必须给出真实连续角度而不是只写四档；不确定写 0；可另写【方向】0|90|180|270 作粗方向兜底；这行学生看不到）。"
                "需要互动图时（立体几何→geometry3d、电路→circuit、化学实验→chemistry_lab、"
                "元素周期表→periodic_table、平面几何→geometry、函数图像→function_graph、"
                "有匹配课例的实验/3D过程→livebook），"
                "可在正文之后附最多 1 个 ```widget（只画题面结构，不标任何结论）。"
            )
        # r10：本回合是「当场批改 / 练习 / 复盘」时，在最后压轴重申回合格式（避免被上面的“最终提醒”稀释）
        _cl_phase = str(meta.get("classroom_phase") or "")
        if soc_on and not synthesis and _cl_phase in ("grade", "practice", "review"):
            system_prompt += classroom_loop.final_push(_cl_phase)
        target = meta_out if meta_out is not None else self._req_active
        if target is not None:
            target.update(meta)
        return [{"role": "system", "content": system_prompt}, {"role": "user", "content": content}]

    def ask_async(self, question: str, session_id: str | None = None) -> None:
        question = re.sub(r"\s+", " ", question).strip()
        if not question or self.paused:
            return
        sid = session_id if session_id is not None else getattr(self, "_current_session_id", None)
        with self._solve_state_lock:
            if self._solving:
                active = self._req_active or {}
                # 去重守卫：同一道题在 5 秒内被重复提问且请求仍在进行中 → 复用进行中的请求，不再排队/上云
                try:
                    age = time.time() - float(active.get("t0") or 0.0)
                except Exception:
                    age = 999.0
                if str(active.get("question") or "") == question and age <= 5.0:
                    self._write_request_log({"event": "dedup_inflight", "id": active.get("id", "进行中"),
                                             "question": question, "age_s": round(age, 2)})
                    log(f"5 秒内同题重复提问，复用进行中的解答：{question}")
                    return
                # 正在解答时不让新的一句话打断/取消当前请求，只把最新一句排队
                self._pending_question = question
                self._pending_session_id = sid
                self._write_request_log({"event": "queued", "id": "排队", "question": question, "session_id": sid or ""})
                log(f"当前正在解答，新提问先排队：{question}")
                return
            self._solving = True
            self._req_seq += 1
            rid = self._req_seq
            self._req_active = {"id": rid, "question": question, "t0": time.time(),
                                "t_ask": time.monotonic(),
                                "attempts": [], "image": "",
                                "session_id": sid, "t_frame": 0.0, "t_first": 0.0,
                                "frame_source": ""}
        self._ask_gen += 1
        ag = self._ask_gen
        self._write_request_log({"event": "ask", "id": rid, "question": question})
        study_hit = None
        try:
            if self.study_tracker is not None:
                study_hit = self.study_tracker.match(question)
        except Exception:
            study_hit = None
        if study_hit:
            n = len(study_hit.get("angles") or [])
            self._emit("question", text=question)
            self._stage("process", f"命中后台预思考（第{study_hit.get('id')}题，已备{n}条思路），核对最新题面")
            self.set_state("solving", f"后台已备第{study_hit.get('id')}题思路，正在核对最新题面…")
        else:
            self._emit("question", text=question)
            self._stage("process", "把题目上传 DeepSeek 解读")
            self.set_state("solving", "正在看卷并解题…")
        # r11：本地预思考缓存命中 → 复用待机期最新帧与已备思路，跳过冷抓图/冷启动串行等待
        pre_hit = None
        try:
            pre_hit = self.prethink.match(question)
        except Exception:
            pre_hit = None
        if pre_hit:
            self.prethink.mark_hit(question)
            self._req_active["prethink_cache_hit"] = True
            self._req_active["prethink_qid"] = str(pre_hit.get("id") or "")
            self._focus_qid = str(pre_hit.get("id") or self._focus_qid)
            self._emit("prethink_cache", hit=True, qid=str(pre_hit.get("id") or ""),
                       ideas=len(pre_hit.get("ideas") or []))
        else:
            self.prethink.miss()
            self._req_active["prethink_cache_hit"] = False
            self._emit("prethink_cache", hit=False, qid="", ideas=0)
        self.solver.submit(self._solve_worker, question, ag)

    def ask_sync(self, question: str) -> tuple[bool, str, dict[str, Any]]:
        info: dict[str, Any] = {}
        done = threading.Event()
        old_done = self.cb.get("answer_done")
        old_err = self.cb.get("error")

        def _capture(**kw: Any) -> None:
            info.update(kw)
            done.set()

        def _capture_err(**kw: Any) -> None:
            info["error"] = kw.get("message", "未知错误")
            done.set()

        self.cb["answer_done"] = _capture
        self.cb["error"] = _capture_err
        try:
            self.ask_async(question)
            done.wait(timeout=120.0)
            return bool(info.get("text")), str(info.get("text") or ""), info
        finally:
            if old_done is not None:
                self.cb["answer_done"] = old_done
            else:
                self.cb.pop("answer_done", None)
            if old_err is not None:
                self.cb["error"] = old_err
            else:
                self.cb.pop("error", None)

    def _http_error_text(self, status: int, body: str) -> str:
        b = (body or "").strip()
        low = b.lower()
        if status == 401:
            hint = "DeepSeek API Key 无效或已失效（HTTP 401）"
        elif status == 402:
            hint = "DeepSeek 账户余额不足（HTTP 402）"
        elif "model not exist" in low or "model_not_found" in low or "does not exist" in low:
            hint = f"找不到模型（HTTP {status}）：请检查 board_config.json 里的 model={self.model!r} 与 api_base_url"
        elif status == 404:
            hint = f"接口地址或模型名不对（HTTP 404）：请检查 api_base_url={self.api_url!r} 与 model={self.model!r}"
        elif status == 429:
            hint = "DeepSeek 限流（HTTP 429），稍后再问一次即可"
        elif status >= 500:
            hint = f"DeepSeek 服务端繁忙（HTTP {status}）"
        else:
            hint = f"DeepSeek 请求失败（HTTP {status}）"
        return f"{hint}：{b[:180]}" if b else hint

    def _tile_ocr_fallback(self, fast_messages: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
        """大图被接口拒绝时：overlap 分块 OCR 拼接成文字，替换图片后重发同一问题。"""
        try:
            user = list((fast_messages[1] or {}).get("content") or [])
            img_b64 = ""
            for it in user:
                if isinstance(it, dict) and it.get("type") == "image_url":
                    url = str(((it.get("image_url") or {}).get("url")) or "")
                    if url.startswith("data:image") and "," in url:
                        img_b64 = url.split(",", 1)[1]
                        break
            if not img_b64:
                return None
            im = cv2.imdecode(np.frombuffer(base64.b64decode(img_b64), np.uint8), cv2.IMREAD_COLOR)
            if im is None:
                return None
            headers = {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"}
            timeout = httpx.Timeout(float(self.cfg.get("fast_timeout_s", 40)), connect=10.0, write=25.0)

            def _client(jpeg: bytes, prompt: str) -> str:
                b64 = base64.b64encode(jpeg).decode("ascii")
                payload = {
                    "model": self.model,
                    "messages": [{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
                    ]}],
                    "max_tokens": 1200, "temperature": 0.0, "stream": False,
                    "thinking": {"type": "disabled"},
                }
                r = self._http().post(self.api_url, headers=headers, json=payload, timeout=timeout)
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}: {r.text[:160]}")
                ch = ((r.json().get("choices") or [{}])[0] or {}).get("message") or {}
                return str(ch.get("content") or "").strip()

            res = vu.extract_whole_or_tiles(
                im, "请完整抄录图片中所有文字（题号、题干、小问、公式），逐行输出，不要解释，不要给答案。",
                client_fn=_client, force_tiles=True,
                tile_w=int(self.cfg.get("ocr_tile_w", 1800)), tile_h=int(self.cfg.get("ocr_tile_h", 1200)),
                overlap=float(self.cfg.get("ocr_tile_overlap", 0.20)))
            text = str(res.get("text") or "").strip()
            if not text:
                return None
            new_user: list[dict[str, Any]] = []
            inserted = False
            for it in user:
                if isinstance(it, dict) and it.get("type") == "image_url":
                    if not inserted:
                        new_user.append({"type": "text", "text":
                                         "【图片因接口尺寸/格式限制，已用 overlap 分块 OCR 拼接出以下题面文字（请按它读题；公式按 LaTeX 还原）】\n" + text})
                        inserted = True
                    continue
                new_user.append(it)
            log(f"大图自适应分块 OCR 拼接完成：mode={res.get('mode')} tiles={len(res.get('tiles') or [])} 文本 {len(text)} 字")
            return [fast_messages[0], {"role": "user", "content": new_user}]
        except Exception as exc:
            log(f"分块 OCR 回退失败（忽略）：{exc}")
            return None

    def _solve_fast(self, messages: list[dict[str, Any]], question: str,
                    meta: dict[str, Any] | None = None) -> tuple[str, dict[str, Any], str]:
        """主路径：非流式 + 关闭思考，约 2 秒直接给完整解答（复杂几何题也不会被思考耗尽 token）。"""
        try:
            user_content = list(messages[1].get("content") or [])
        except Exception:
            user_content = []
        meta_view = meta if meta is not None else (self._req_active or {})
        is_synth = bool(meta_view.get("synthesis"))
        is_soc = bool(meta_view.get("socratic"))
        if is_synth:
            if is_soc:
                tail = ("循循善诱回顾模式：请按系统里的回顾要求，用自然段落回顾这段思考（卡点 / 走过的关键思路 / "
                        "一个让他自己动笔的下一步或追问），不要输出任何固定小节标题（不要写“本节诊断”“走过的台阶”等），"
                        "不要写 K/L 编号或【诊断】标签，绝不写最终答案、最终数值、完整推导或最终结论；"
                        "全文控制在 320 字以内；不要输出互动图或思考过程。")
            elif wants_answer(question):
                tail = ("整段会话打通模式：请按系统里的【整段会话打通】要求，给出完整解答与最终答案，"
                        "全文控制在 560 字以内；不要输出思考过程。")
            else:
                tail = ("整段会话打通模式：请按系统里的【整段会话打通】要求，按“题目→思路→方法步骤→启发”把整段会话讲通；"
                        "默认只给思路/关键步骤/解题方法，绝对不写最终答案/最终数值/最后结论，不要出现“### 答案”；全文控制在 500 字以内。")
        elif is_soc:
            tail = ("请严格按系统里的「循循善诱」Socratic 输出契约：第一段用【题干】开头，把当前图里的原题一五一十完整抄出来（题号/题干/全部条件/全部小问/单位，不得从知识库或题库补题；画面看不到第 X 题就只写“画面中看不到第 X 题…”并提醒调整摄像头，此时不要附互动图、【区域】写 none）。"
                    "题干之后按学生刚才的意图自然回应：要提示→给提示；说“下一步”→在前文基础上推进一小步；说“换个方法”→换一种思路角度；说“多来点互动/画个图”→优先给互动图或可操作演示；没特别要求→只推进一小步。"
                    "不要写【提示】【停顿】【口播】【诊断】这类固定标签，不要写 K/L 编号，不要套固定段落模板；绝不写最终答案/数值/选项/完整推导。"
                    "最后另起一行隐藏定位【区域】x1,y1,x2,y2（把当前图看成 1000×1000，框住你抄录的整道题：题号到最后小问全覆盖，四周留 2%~4% 安全边距，宁可稍大不要切边；框不准写 0,0,1000,1000；看不到题写【区域】none；这行只给界面裁原图，学生看不到）。"
                    "再另起一行隐藏【角度】θ（-180~180 浮点，顺时针为正）：当前图还需顺时针旋转多少度才能让文字行完全水平；拍斜时给真实连续角度（如 -15.3 / 20.5），正向写 0，倒置写 180，横躺写 90/270；可另写【方向】x 兜底；这行学生看不到。")
        elif wants_answer(question):
            tail = "请直接按“### 题目 / ### 思路 / ### 解答 / ### 答案”四段给出完整答案；不要输出思考过程，简洁明了，控制在 450 字以内。"
        else:
            tail = ("默认启发模式：只按“### 题目 / ### 思路 / ### 启发”三段，给出思路和启发式部分过程；"
                    "绝对不要写出最终答案/最终数值/最后结论，不要出现“### 答案”段；控制在 300 字以内。")
        visual = str(meta_view.get("visual") or "")
        graph_ask = is_graph_request(question)
        if graph_ask:
            tail += ("\n另外：学生明确要求画图/画函数图像。你必须在正文写完后附一个 ```widget 代码块，"
                     "type=\"function_graph\"，按系统提示里的 JSON 格式把函数曲线画出来（可加 points 关键点、lines 渐近线/参考线、xrange/yrange），"
                     "并且绝对不要写“我无法画图/无法生成图片/你在草稿纸上画”之类的话；只能有这一个代码块。")
        elif is_soc:
            tail += ("\n另外：若本题适合互动图（立体几何→geometry3d；平面几何/受力→geometry，可加 aux 辅助线；"
                     "电路/电表/滑动变阻器/伏安法→circuit；化学实验/试剂/现象/放热→chemistry_lab；"
                     "元素周期表/周期律→periodic_table；函数图像→function_graph；含参函数→function_slider；"
                     "解集→number_line；步骤/分类→flowchart），可在正文之后附 1 个 ```widget 代码块，"
                     "按系统提示里的 JSON 格式输出，只画题面结构、绝不标出最终答案或关键中间结论；"
                     "若画图帮助不大则不附图。除这一个 widget 外不要输出任何其他代码块。")
        elif visual in WIDGET_TYPES:
            tail += ("\n另外：本题已命中互动可视化题型，正文写完后必须在最后附一个 ```widget 代码块"
                     f"（type=\"{visual}\"，按系统提示里的 JSON 格式，点/滑块/步骤/装置要真的可互动且与本题相关），只能有这一个代码块。")
        user_content.append({"type": "text", "text": tail})
        fast_messages = [messages[0], {"role": "user", "content": user_content}]
        cap_key = "session_synthesis_max_tokens" if is_synth else ("socratic_max_tokens" if is_soc else "fast_max_tokens")
        cap_def = 2200 if is_synth else (900 if is_soc else 2000)
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": fast_messages,
            "max_tokens": int(self.cfg.get(cap_key, cap_def)),
            "temperature": float(self.cfg.get("temperature", 0.1)),
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        headers = {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"}
        timeout = httpx.Timeout(float(self.cfg.get("fast_timeout_s", 40)), connect=10.0, write=25.0)
        t0 = time.time()
        last_err = ""
        for attempt in range(5):
            try:
                r = self._http().post(self.api_url, headers=headers, json=payload, timeout=timeout)
                if r.status_code == 200:
                    data = r.json()
                    ch0 = (data.get("choices") or [{}])[0] or {}
                    msg = ch0.get("message") or {}
                    usage = data.get("usage") or {}
                    text = clean_answer(msg.get("content") or "")
                    if text:
                        text = ensure_graph_visual(text, question)
                        log(f"快速解答成功：{len(text)} 字（{time.time() - t0:.1f}s）")
                        return text, usage, ""
                    reasoning = str(msg.get("reasoning_content") or "")
                    finish = str(ch0.get("finish_reason") or "-")
                    last_err = (
                        f"模型返回了空正文（finish_reason={finish}，思考内容{len(reasoning)}字，"
                        f"completion_tokens={usage.get('completion_tokens', '?')}）"
                    )
                    self._note_attempt(f"fast#{attempt + 1} 空正文 finish={finish} think={len(reasoning)}字", meta_view)
                    log(f"快速模式空正文：finish_reason={finish}，思考{len(reasoning)}字，usage={usage}")
                    if "thinking" in payload:
                        payload.pop("thinking", None)
                        continue
                    if attempt < 2:
                        time.sleep(0.3)
                        continue
                    break
                body = r.text or ""
                last_err = self._http_error_text(r.status_code, body)
                self._note_attempt(f"fast#{attempt + 1} HTTP {r.status_code}: {body[:100]}", meta_view)
                log(f"快速模式请求失败：{last_err}")
                if r.status_code in (400, 422) and "thinking" in payload:
                    payload.pop("thinking", None)
                    continue
                # 大图/分辨率被接口拒绝：overlap 分块 OCR 拼接后替换图片重发一次
                low_body = (body or "").lower()
                if (r.status_code in (400, 413, 422) and not meta_view.get("ocr_fallback_done")
                        and any(k in low_body for k in ("too large", "image size", "size limit", "payload too large",
                                                        "dimension", "dimensions", "resolution", "bytes", "size",
                                                        "图片", "尺寸", "分辨率"))):
                    fb = self._tile_ocr_fallback(fast_messages)
                    if fb is not None:
                        meta_view["ocr_fallback_done"] = True
                        fast_messages = fb
                        payload["messages"] = fast_messages
                        self._note_attempt(f"fast#{attempt + 1} 大图被拒 → 分块 OCR 拼接重试", meta_view)
                        continue
                if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(0.8)
                    continue
                break
            except httpx.TimeoutException:
                last_err = f"请求超时（快速模式 {int(float(self.cfg.get('fast_timeout_s', 40)))} 秒内没有返回）"
                self._note_attempt(f"fast#{attempt + 1} 超时", meta_view)
                if attempt < 1:
                    continue
                break
            except httpx.ConnectError as exc:
                last_err = f"连不上 DeepSeek 接口（请检查网络/DNS）：{str(exc)[:120]}"
                self._note_attempt(f"fast#{attempt + 1} 连接失败", meta_view)
                if attempt < 1:
                    time.sleep(0.8)
                    continue
                break
            except Exception as exc:
                last_err = f"快速模式异常：{type(exc).__name__}: {str(exc)[:160]}"
                self._note_attempt(f"fast#{attempt + 1} 异常 {type(exc).__name__}", meta_view)
                if attempt < 1:
                    time.sleep(0.5)
                    continue
                break
        log(f"快速模式未成功: {last_err}")
        return "", {}, last_err

    def _solve_streaming(self, messages: list[dict[str, Any]], ag: int, t0: float) -> tuple[str, dict[str, Any], float | None, bool, str]:
        """备用路径：流式输出（首字慢但能一边写一边显示），快速模式失败时才用。"""
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "stream_options": {"include_usage": True},
            "max_tokens": int(self.cfg.get("solve_max_tokens", 4096)),
            "temperature": float(self.cfg.get("temperature", 0.1)),
        }
        parts: list[str] = []
        usage: dict[str, Any] = {}
        first_at: float | None = None
        finish_reason = ""
        stream_api_err = ""
        headers = {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"}
        timeout = httpx.Timeout(float(self.cfg.get("request_timeout_s", 75)), connect=10.0, write=30.0)
        try:
            with self._http().stream("POST", self.api_url, headers=headers, json=payload, timeout=timeout) as resp:
                    if resp.status_code != 200:
                        body = resp.read().decode("utf-8", errors="ignore")
                        err = self._http_error_text(resp.status_code, body)
                        self._note_attempt(f"stream HTTP {resp.status_code}: {body[:100]}")
                        log(f"流式 HTTP {resp.status_code}: {body[:200]}")
                        return "", {}, None, False, err
                    for line in resp.iter_lines():
                        if self.stop_evt.is_set() or ag != self._ask_gen:
                            return "", {}, first_at, True, ""
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except Exception:
                            continue
                        if obj.get("error"):
                            stream_api_err = str(obj.get("error"))[:200]
                            continue
                        if obj.get("usage"):
                            usage = obj["usage"]
                        for ch in obj.get("choices") or []:
                            if ch.get("finish_reason"):
                                finish_reason = str(ch.get("finish_reason"))
                            delta = ch.get("delta") or {}
                            piece = delta.get("content") or ""
                            if piece:
                                if first_at is None:
                                    first_at = time.time()
                                    self.set_state("solving", f"已找到思路，正在写解答…（{first_at - t0:.1f}s）")
                                parts.append(piece)
                                self._emit("answer_delta", text=piece)
        except httpx.TimeoutException:
            err = f"流式请求超时（{int(float(self.cfg.get('request_timeout_s', 75)))} 秒）"
            self._note_attempt("stream 超时")
            return "", {}, first_at, False, err
        except Exception as exc:
            err = f"流式请求异常：{type(exc).__name__}: {str(exc)[:160]}"
            self._note_attempt(f"stream 异常 {type(exc).__name__}")
            return "", {}, first_at, False, err
        if self.stop_evt.is_set() or ag != self._ask_gen:
            return "", {}, first_at, True, ""
        answer = clean_answer("".join(parts))
        if not answer:
            err = f"流式也返回空正文（finish_reason={finish_reason or '-'}，err={stream_api_err or '-'}）"
            self._note_attempt(f"stream 空正文 finish={finish_reason or '-'}")
            log(f"流式无正文（finish_reason={finish_reason or '-'}，usage={usage}，err={stream_api_err or '-'}）")
            if usage:
                self._record_usage("solve_empty", usage, time.time() - t0)
            return "", usage, first_at, False, err
        return answer, usage, first_at, False, ""

    def _solve_worker(self, question: str, ag: int) -> None:
        try:
            self._solve_worker_inner(question, ag)
        finally:
            pending = None
            pending_sid = None
            with self._solve_state_lock:
                self._solving = False
                if self._pending_question:
                    pending = self._pending_question
                    pending_sid = getattr(self, "_pending_session_id", None)
                    self._pending_question = None
                    self._pending_session_id = None
            if pending and not self.stop_evt.is_set() and not self.paused:
                log(f"继续处理排队中的提问：{pending}")
                self.ask_async(pending, session_id=pending_sid)

    def _solve_worker_inner(self, question: str, ag: int) -> None:
        t0 = time.time()
        req = self._req_active or {}
        rid = req.get("id", "-")
        try:
            # 0) “记住：…”“忘记：…” 直接写入本地长期记忆，不调用 DeepSeek、不花 key
            handled_mem, mem_text = self._handle_memory_command(question)
            if handled_mem:
                elapsed = time.time() - t0
                log(f"#{rid} 长期记忆指令（{elapsed:.2f}s），当前共 {self.memory_count()} 条")
                self._finish_request("ok", mode="长期记忆", answer_chars=len(mem_text), latency_s=elapsed)
                self._stage("downlink", "本地长期记忆已更新")
                self._emit("answer_done", text=mem_text, question=question, seconds=elapsed, usage={})
                if ag == self._ask_gen and self.state == "solving":
                    self.set_state("idle", self._idle_wait_detail())
                return
            # 普通提问：统计是否属于反复提出的要求（同类 3 次自动沉淀）
            self._note_question_pattern(question)
            if not self.api_key:
                raise RuntimeError("未找到 DeepSeek API Key（请检查项目 .env.local 或 credentials.json）")
            # r11：预思考命中 → 优先复用待机期已缓存的最新帧，跳过“等收音结束→再抓图”冷路径
            fr = None
            if req.get("prethink_cache_hit"):
                try:
                    wf = self.prethink.latest_frame()
                    if wf and wf.get("b64"):
                        data = base64.b64decode(wf["b64"])
                        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                        small = (cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (64, 36))
                                 if im is not None else np.zeros((36, 64), np.uint8))
                        fr = Frame(ts=float(wf.get("ts") or time.time()), data=data,
                                   sharp=float(wf.get("sharp") or 0.0), small=small, im=im)
                        if self._req_active is not None:
                            self._req_active["frame_source"] = "standby_cache"
                        log(f"#{rid} 预思考命中：复用待机缓存帧（age={time.time() - float(wf.get('ts') or 0):.1f}s），跳过冷抓图")
                except Exception as exc:
                    log(f"#{rid} 缓存帧复用失败，回退冷路径：{exc}")
                    fr = None
            if fr is None:
                # 提问瞬间强制 CameraBridge 立刻写一张最新 4K 帧（不等 1fps 节拍），并在多帧里挑最清晰的一张
                self._request_fresh_frame()
                fr = self._select_frame()
                if fr is not None and self._req_active is not None:
                    self._req_active["frame_source"] = "fresh_select"
            if fr is None:
                # 摄像头卡死时不等用户重问：立刻自动重启并等新帧，拿到就直接解题
                log("提问时暂无新鲜画面，尝试自动恢复摄像头…")
                for _ in range(24):
                    if self.stop_evt.is_set() or ag != self._ask_gen:
                        self._finish_request("cancelled", latency_s=time.time() - t0, error="已取消")
                        return
                    self._ensure_camera_inline()
                    fr = self._select_frame()
                    if fr is not None:
                        break
                    time.sleep(0.3)
            if fr is None:
                raise RuntimeError("摄像头暂时没有恢复画面，已自动重启摄像头，请等 2 秒再问一次")
            full_b64, crop_b64, img_info = self._frame_images(fr)
            if self._req_active is not None:
                self._req_active["t_frame"] = time.monotonic()
            crop_data_url = ""
            crop_path = ""
            chosen = ""
            stamp_now = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            try:
                # chosen 保留 4K 高清原图（用于区域二次裁剪）；落盘/界面显示用缩到 ~2000px 的版本，避免 dataURL 过大
                chosen = crop_b64 or full_b64
                if chosen:
                    mid_b64 = self._fit_model_b64(chosen, max_side=2000, quality=88)
                    raw_saved = base64.b64decode(mid_b64)
                    CROPS_DIR.mkdir(parents=True, exist_ok=True)
                    cp = CROPS_DIR / f"crop_{stamp_now}_{rid}.jpg"
                    cp.write_bytes(raw_saved)
                    crop_path = str(cp)
                    crop_data_url = "data:image/jpeg;base64," + mid_b64
                    old_crops = sorted(CROPS_DIR.glob("crop_*.jpg"))
                    for old in old_crops[:-200]:
                        try: old.unlink()
                        except Exception: pass
            except Exception as exc:
                log(f"原始题图留档失败（忽略）：{exc}")
            if self._req_active is not None:
                self._req_active["image"] = img_info
                if crop_path:
                    self._req_active["crop_path"] = crop_path
            # 省 token / 提速：只发最清晰的纸面裁剪；同一会话同一张图、且只是追问时不再重复发图（沿用首轮【题干】）
            sid_vis = str(req.get("session_id") or "")
            visual_sig = ""
            try:
                visual_sig = hashlib.sha1((chosen if crop_b64 else full_b64).encode("ascii")).hexdigest()[:16]
            except Exception:
                visual_sig = ""
            is_followup_q = bool(re.search(r"(第\s*[0-9一二三四五六七八九十百]+\s*题|下一题|下题|另外一题|换一题|别的题)", question))
            same_visual = bool(sid_vis and visual_sig and self._last_visual.get(sid_vis) == visual_sig)
            reuse_image = bool(same_visual and not is_followup_q and self.cfg.get("reuse_image_in_session", True))
            if sid_vis and visual_sig and not reuse_image:
                self._last_visual[sid_vis] = visual_sig
            log(f"#{rid} 开始解题：{question!r} | 图片：{img_info} | 发图={'否（同图追问）' if reuse_image else '仅裁剪' if crop_b64 else '整帧'} | 长期记忆 {self.memory_count()} 条")
            messages = self._build_messages(question, full_b64, crop_b64, session_id=req.get("session_id"),
                                            send_images=not reuse_image, crop_only=bool(self.cfg.get("send_crop_only", True)),
                                            reuse_note=reuse_image)
            req_meta = self._req_active or {}
            soc_note = (f"Socratic={req_meta.get('socratic')}（卡={req_meta.get('socratic_card') or '-'}）"
                        if req_meta.get("socratic") else "Socratic=关")
            log(f"#{rid} 技能注入：题型={req_meta.get('qtype') or '未命中'} | {soc_note} | 教育技能={req_meta.get('edu_skill') or '-'} | 知识库片段={req_meta.get('kb_hits', 0)} 条 | system {len(str(messages[0].get('content','')))} 字")

            answer = ""
            usage: dict[str, Any] = {}
            first_at: float | None = None
            mode = ""
            # 1) 首选快速模式（约 2 秒出完整答案）
            try:
                answer, usage, fast_err = self._solve_fast(messages, question)
            except Exception as exc:
                fast_err = f"快速模式异常：{type(exc).__name__}: {exc}"
                answer, usage = "", {}
                log(fast_err)
            if self.stop_evt.is_set() or ag != self._ask_gen:
                self._finish_request("cancelled", latency_s=time.time() - t0, error="已取消")
                return
            if answer:
                mode = "快速模式"
            else:
                # 2) 快速模式没拿到正文才退回流式
                log(f"快速模式没拿到正文（{fast_err or '未知原因'}），改用流式重试…")
                self.set_state("solving", "换流式模式重试…")
                answer, stream_usage, first_at, canceled, stream_err = self._solve_streaming(messages, ag, t0)
                if canceled:
                    self._finish_request("cancelled", latency_s=time.time() - t0, error="已取消")
                    return
                if stream_usage:
                    usage = stream_usage
                mode = "流式备用"
                if not answer:
                    err_parts = [x for x in (fast_err, stream_err) if x]
                    detail = "；".join(err_parts) if err_parts else "模型两次都没有返回正文"
                    raise RuntimeError(f"模型没有返回解答：{detail}")
                answer = ensure_graph_visual(answer, question)
            if first_at is None:
                first_at = time.monotonic()
            if self._req_active is not None:
                self._req_active["t_first"] = first_at
            elapsed = time.time() - t0
            self._record_usage("solve", usage, elapsed)
            raw_answer = answer
            voice_src = answer
            req_meta_now = self._req_active or {}
            if req_meta_now.get("socratic"):
                answer = socratic.clean_for_board(answer)
                log(f"Socratic 输出整理（{req_meta_now.get('socratic')}）：{req_meta_now.get('socratic_card') or '无卡'}，{len(answer)} 字")
            # 区域定位：模型隐藏行【区域】→ 从本次纸面裁剪图裁出小题区域（原图框选 + 过程小截图）
            region = socratic.parse_region(raw_answer) if req_meta_now.get("socratic") else None
            region_src = "模型框" if region else ""
            # 第四轮：解码当前纸面图，先对模型框做合理性检查（拒绝 1:1 奇怪正方形/过小/整页），
            # 不合理或没给框时用 vision_region.auto_region 做本地二次定位（题块行定位，非正方形）。
            im0 = None
            if chosen:
                try:
                    arr0 = np.frombuffer(base64.b64decode(chosen), dtype=np.uint8)
                    im0 = cv2.imdecode(arr0, cv2.IMREAD_COLOR)
                except Exception:
                    im0 = None
            if region and im0 is not None and not region_box_is_reasonable(im0, region):
                log(f"模型区域框不合理（近正方形/过小/整页）：{region}，改用本地题块二次校正")
                region = None
                region_src = ""
            if req_meta_now.get("socratic") and region is None:
                log(f"本次未见有效合理【区域】行（模型未框准/被拒），尝试本地兜底裁切；模型原文尾部：{raw_answer[-100:]!r}")
                if im0 is not None and vr is not None:
                    try:
                        reg2 = vr.auto_region(im0)
                        if reg2:
                            region = tuple(float(v) for v in reg2)  # type: ignore[assignment]
                            region_src = "本地兜底框"
                            log(f"本地兜底定位到题目区域：{region}")
                    except Exception as exc:
                        log(f"本地兜底裁切失败（回退整张纸面）：{exc}")
            # 连续角度融合：模型隐藏【角度】θ（连续，-180~180 顺时针为正；兼容旧【方向】）
            # + 本地投影法精细估计（0.1° 精度）+ 在融合角附近 ±3° 再精修；最后 expand 无损摆正。
            model_angle = None
            rot_apply = 0
            skew_final = 0.0
            angle_meta: dict[str, Any] = {}
            if req_meta_now.get("socratic"):
                try:
                    model_angle = socratic.parse_model_angle(raw_answer)
                except Exception:
                    model_angle = None
                if model_angle is None:
                    model_angle = parse_model_orientation(raw_answer)
                if region and vr is not None and im0 is not None and hasattr(vr, "estimate_skew_with_model"):
                    # 任意角度：小角度做本地+模型融合；大角度/换向用模型角粗转缩小图后本地投影精修残余
                    fu = vr.estimate_skew_with_model(im0, model_angle, 0.65)
                    skew_final = float(fu.get("final", fu.get("angle", 0.0)) or 0.0)
                    rot_apply = 0
                    angle_meta = {"source": fu.get("source"), "local": fu.get("local"),
                                  "local_conf": fu.get("local_conf"), "model": model_angle,
                                  "residual": fu.get("residual"), "fused": fu.get("fused"),
                                  "refined": fu.get("refined"), "final": skew_final, "rot": 0}
                    log(f"角度融合：本地 {fu.get('local')}°(conf {fu.get('local_conf')}) + 模型 {model_angle}° "
                        f"→ 最终 {skew_final}°（{fu.get('source')}）")
                elif region and vr is not None and hasattr(vr, "estimate_skew_angle"):
                    # 兼容旧版 vision_region：模型若给的是粗方向（±90/180），先按四档整体旋转
                    if model_angle is not None and abs(model_angle) >= 45:
                        rot_apply = int(round(float(model_angle) / 90.0)) * 90 % 360
                        skew_final = 0.0
                        angle_meta = {"source": "model_coarse", "model": model_angle, "rot": rot_apply, "skew": 0.0}
                    else:
                        loc = vr.estimate_skew_angle(im0) if im0 is not None else {"angle": 0.0, "confidence": 0.0}
                        fu = vr.fuse_skew_angles(loc.get("angle"), float(loc.get("confidence") or 0.0),
                                                 model_angle, 0.65)
                        base_angle = float(fu.get("angle") or 0.0)
                        ref = {"angle": base_angle, "confidence": 0.0}
                        if im0 is not None and hasattr(vr, "refine_skew_angle"):
                            ref = vr.refine_skew_angle(im0, base_angle, search=3.0, step=0.1)
                        ra = float(ref.get("angle", base_angle))
                        skew_final = ra if abs(((ra - base_angle + 180) % 360) - 180) <= 3.0 else base_angle
                        angle_meta = {"source": fu.get("source"), "local": loc.get("angle"),
                                      "local_conf": loc.get("confidence"), "model": model_angle,
                                      "fused": base_angle, "refined": ra, "final": skew_final, "rot": 0}
                        log(f"角度融合：本地 {loc.get('angle')}°(conf {loc.get('confidence')}) + 模型 {model_angle}° "
                            f"→ 融合 {base_angle}° → 精修 {skew_final}°（{fu.get('source')}）")
                elif region and model_angle is not None:
                    skew_final = float(model_angle)
                    if abs(skew_final) >= 45:
                        rot_apply = int(round(skew_final / 90.0)) * 90 % 360
                        skew_final = 0.0
                    angle_meta = {"source": "model_only", "model": model_angle, "rot": rot_apply, "final": skew_final}
            region_data_url, region_path = "", ""
            region_note = ""
            region_angle_total = 0.0
            if req_meta_now.get("socratic"):
                if region:
                    region_data_url, region_path = crop_region_from_b64(
                        chosen, region, rid, stamp_now,
                        min_width=int(self.cfg.get("region_min_width", 900)),
                        max_height=int(self.cfg.get("region_max_height", 1600)),
                        quality=int(self.cfg.get("region_quality", 93)),
                        rotate_angle=rot_apply, skew_angle=skew_final)
                    total_ang = ((float(rot_apply) + float(skew_final) + 180.0) % 360.0) - 180.0
                    region_angle_total = total_ang
                    if region_data_url:
                        if abs(total_ang) >= 0.15:
                            direction = "顺时针" if total_ang > 0 else "逆时针"
                            base_note = "已定位完整题块" if region_src == "模型框" else "本地兜底定位完整题块"
                            region_note = f"{base_note} · 已校正 {abs(total_ang):.1f}°（{direction}）· 点击放大"
                        else:
                            region_note = ("已定位完整题块 · 点击放大" if region_src == "模型框"
                                           else "本地兜底定位完整题块 · 点击放大")
                    else:
                        region_note = "定位区域裁切失败，显示整张纸面"
                elif chosen:
                    region_note = "未定位到单题，显示整张纸面"
                if req_meta_now is not None:
                    self._req_active["region"] = list(region) if region else None
                    self._req_active["region_angle"] = round(region_angle_total, 2)
                    self._req_active["angle_meta"] = angle_meta
                    if region_path:
                        self._req_active["region_path"] = region_path
            total_s = time.time() - t0
            log(f"解答完成 模型 {elapsed:.2f}s（首字 {first_at - t0:.2f}s）+ 后处理 {max(0.0, total_s - elapsed):.2f}s = 总 {total_s:.2f}s，{len(answer)} 字，模式：{mode}，"
                f"区域={region or '无/回退整张'}（{region_src or '无'}），校正角={region_angle_total:.1f}°，角度依据={angle_meta}")
            try:
                stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                (SOLUTION_DIR / f"board_{stamp}.md").write_text(
                    f"提问：{question}\n耗时：{elapsed:.2f}s\n\n{answer}\n", encoding="utf-8")
            except Exception:
                pass
            # r10：课堂环路结果落学习者记忆（批改判定/错因 → L2 掌握度；提问/练习/复盘 → L1 轨迹）
            try:
                _cl_out = classroom_loop.record_outcome(
                    question, answer, req_meta_now, session_id=str(req.get("session_id") or ""), cfg=self.cfg)
                if _cl_out:
                    _cl_log = {k: v for k, v in _cl_out.items() if k != "fact"}
                    _cl_log.update({"event": "classroom", "id": rid})
                    try:
                        self._write_request_log(_cl_log)
                    except Exception:
                        pass
                    log(f"课堂落库：{_cl_log}")
            except Exception as exc:
                log(f"课堂结果落库失败（忽略，不影响解题）：{exc}")
            self._finish_request("ok", mode=mode, answer_chars=len(answer), latency_s=elapsed, usage=usage)
            try:
                self._on_answer_recorded(
                    req.get("session_id"), question, answer, elapsed, usage, mode,
                    extra={"crop_path": crop_path, "region": list(region) if region else None,
                           "region_path": region_path, "region_note": region_note,
                           "region_angle": round(region_angle_total, 2)},
                )
            except Exception as exc:
                log(f"记录会话快答异常（忽略）：{exc}")
            self._stage("downlink", "解读完成，下传新内容")
            self._emit("answer_done", text=answer, question=question, seconds=elapsed, usage=usage,
                       crop=crop_data_url, region=list(region) if region else None,
                       region_crop=region_data_url, region_note=region_note,
                       region_angle=round(region_angle_total, 2))
            if ag == self._ask_gen and self.state == "solving":
                self.set_state("idle", self._idle_wait_detail())
            # 白板先出；随后用老师口吻语音点拨（不逐句念白板）
            if self._voice_reply_enabled() and answer.strip():
                self.solver.submit(self._voice_reply_job, question, voice_src if req_meta_now.get("socratic") else answer)
        except Exception as exc:
            msg = str(exc)
            log(f"解题失败: {msg}\n{traceback.format_exc()}")
            self._finish_request("failed", latency_s=time.time() - t0, error=msg)
            sid_err = req.get("session_id") if isinstance(req, dict) else None
            if sid_err and self.store:
                try:
                    rec_err = self.store.get(sid_err)
                    if rec_err and rec_err.get("ended_at") and rec_err.get("base_question"):
                        self._submit_session_synthesis(sid_err, display=True, reason="end_after_fail")
                except Exception:
                    pass
            if ag != self._ask_gen or self.stop_evt.is_set():
                return
            self._emit("error", message=msg)
            if self.state == "solving":
                self.set_state("idle", "待机中 · 上次解题失败")


def build_history_entries(store: SessionStore | None, max_sessions: int = 200) -> list[dict[str, Any]]:
    """把 session 存储整理成历史回看树：每个 session 一组，包含单次快答 + 整段打通版。"""
    if store is None:
        return []

    def _short(text: Any, n: int) -> str:
        s = re.sub(r"\s+", " ", str(text or "")).strip()
        return s if len(s) <= n else s[: n - 1] + "…"

    out: list[dict[str, Any]] = []
    for s in store.list_sessions(True)[:max_sessions]:
        turns = s.get("turns") or []
        answers = [x for x in turns if x.get("role") == "assistant" and x.get("text")]
        if not answers and not s.get("base_question"):
            continue
        when = str(s.get("started_at") or "").replace("T", " ")[5:16]
        title = socratic.clean_history(str(s.get("title") or s.get("base_question") or "(空会话)")) or "(空会话)"
        tag = "旧记录" if s.get("legacy") else ("已打通" if s.get("final_answer") else "会话")
        parts = []
        for tt in turns:
            if tt.get("role") == "user" and tt.get("kind") in ("question", "supplement"):
                parts.append(("原问题：" if tt.get("kind") == "question" else "补充：") + socratic.clean_history(str(tt.get("text") or "")))
        raw_answers = [str(a.get("text") or "") for a in answers if a.get("kind") == "answer"]
        summary_text = socratic.clean_history(
            s.get("final_answer") or "\n\n--- 单次快答 ---\n\n".join(raw_answers) or str(s.get("raw_answer") or ""))
        # 最新一条带原图/区域小截图的单次快答（历史回看可看到当时看到的原始题图与过程小截图）
        latest_img_turn = None
        for a in reversed(answers):
            if (a.get("crop_path") or a.get("region_path")) and a.get("kind") == "answer":
                latest_img_turn = a
                break
        entry: dict[str, Any] = {
            "when": when, "tag": tag, "title": title,
            "payload": {
                "session_id": str(s.get("id") or ""),
                "question": "\n".join(parts) or socratic.clean_history(str(s.get("base_question") or "")),
                "text": summary_text,
                "timestamp": str(s.get("started_at") or "").replace("T", " "),
                "note": f"历史回看 · 整个会话（{tag}）",
            },
            "children": [],
        }
        if latest_img_turn is not None:
            entry["payload"]["crop_path"] = str(latest_img_turn.get("crop_path") or "")
            entry["payload"]["region_path"] = str(latest_img_turn.get("region_path") or "")
            entry["payload"]["region"] = latest_img_turn.get("region")
            entry["payload"]["region_note"] = str(latest_img_turn.get("region_note") or "")
            entry["payload"]["region_angle"] = float(latest_img_turn.get("region_angle") or 0.0)
        for a in answers:
            kind = a.get("kind")
            if kind == "synthesis":
                label = "★ 整段打通版：" + _short(socratic.clean_history(str(a.get("question") or s.get("final_question") or title)), 38)
                note = "历史回看 · 整段会话打通版"
            elif kind == "answer":
                label = "· 单次快答：" + _short(socratic.clean_history(str(a.get("question") or s.get("raw_question") or title)), 40)
                note = "历史回看 · 当时快答"
            else:
                continue
            ts_str = str(a.get("ts") or "").replace("T", " ")[11:19]
            child_payload: dict[str, Any] = {
                "session_id": str(s.get("id") or ""),
                "question": socratic.clean_history(str(a.get("question") or s.get("base_question") or "")),
                "text": socratic.clean_history(str(a.get("text") or "")),
                "timestamp": str(a.get("ts") or s.get("started_at") or "").replace("T", " "),
                "note": note,
            }
            if a.get("crop_path") or a.get("region_path"):
                child_payload["crop_path"] = str(a.get("crop_path") or "")
                child_payload["region_path"] = str(a.get("region_path") or "")
                child_payload["region"] = a.get("region")
                child_payload["region_note"] = str(a.get("region_note") or "")
                child_payload["region_angle"] = float(a.get("region_angle") or 0.0)
            entry["children"].append({
                "ts": ts_str or when, "label": label, "payload": child_payload,
            })
        if s.get("final_answer") and not any(x.get("kind") == "synthesis" for x in answers):
            entry["children"].append({
                "ts": when, "label": "★ 整段打通版：" + _short(socratic.clean_history(str(s.get("final_question") or title)), 38),
                "payload": {
                    "session_id": str(s.get("id") or ""),
                    "question": socratic.clean_history(str(s.get("final_question") or s.get("base_question") or "")),
                    "text": socratic.clean_history(str(s.get("final_answer") or "")),
                    "timestamp": str(s.get("final_ts") or s.get("started_at") or "").replace("T", " "),
                    "note": "历史回看 · 整段会话打通版",
                },
            })
        out.append(entry)
    return out


# ----------------------------------------------------------------------------- GUI
def filter_widget_blocks(text: str, enabled: bool = True) -> str:
    """配置条“互动图”开关：关闭时只去掉 ```widget 代码块，其余提示文字保留。"""
    if enabled:
        return text
    return re.sub(r"```widget[ \t]*\n[\s\S]*?```", "", text or "").strip()


def run_gui(cfg: dict[str, Any]) -> int:
    from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt, QTimer, QUrl, Signal
    from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import (
        QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QScrollArea,
        QLabel, QLineEdit, QMainWindow, QMenu, QPushButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
    )

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    from history_dialog import HistoryDialog

    class Bridge(QObject):
        state = Signal(str, str)
        transcript = Signal(str, bool)
        question = Signal(str)
        answer_delta = Signal(str)
        answer_done = Signal(dict)
        page_summary = Signal(str)
        error = Signal(str)
        asr_ready = Signal(float)
        usage = Signal(dict)
        mic_ready = Signal()
        stage = Signal(str, str)
        silent = Signal(str, float)
        study = Signal(dict)
        hotkey = Signal(bool, str)
        prethink = Signal(dict)
        region_preview = Signal(dict)
        prethink_cache = Signal(dict)

    def rounded_pixmap(pm: QPixmap, w: int, h: int, radius: int) -> QPixmap:
        src = pm.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x = max(0, (src.width() - w) // 2)
        y = max(0, (src.height() - h) // 2)
        src = src.copy(x, y, w, h)
        out = QPixmap(w, h)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, radius, radius)
        p.setClipPath(path)
        p.drawPixmap(0, 0, src)
        p.end()
        return out

    def rounded_pixmap_contain(pm: QPixmap, w: int, h: int, radius: int,
                               bg: str = "#f2f2f7", dpr: float = 1.0) -> QPixmap:
        """完整 contain 显示（绝不二次裁切），并按屏幕 DPR 渲染避免 Retina 发虚。"""
        dpr = max(1.0, float(dpr or 1.0))
        pw, ph = max(1, int(round(w * dpr))), max(1, int(round(h * dpr)))
        src = pm.scaled(pw, ph, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        out = QPixmap(pw, ph)
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, radius, radius)
        p.setClipPath(path)
        p.fillPath(path, QColor(bg))
        # pixmap 已按物理像素缩放；painter 坐标仍为逻辑像素
        src.setDevicePixelRatio(dpr)
        dx = (w - src.width() / dpr) / 2.0
        dy = (h - src.height() / dpr) / 2.0
        p.drawPixmap(int(round(dx)), int(round(dy)), src)
        p.end()
        return out

    def region_paper_pixmap(pm: QPixmap, w: int, h: int, radius: int, label: str = "",
                            dpr: float = 1.0) -> QPixmap:
        """右侧“识别出的题干区域”：把裁图作为一张白纸卡片（阴影 + 细边框 + 题号小标）居中放进面板，
        等比放大到可用宽度（绝不二次裁切、绝不拉伸变形）。r12：解决宽屏下裁图只占顶部一条、下方大片灰色空白。"""
        dpr = max(1.0, float(dpr or 1.0))
        pw, ph = max(1, int(round(w * dpr))), max(1, int(round(h * dpr)))
        out = QPixmap(pw, ph)
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(w), float(h), float(radius), float(radius))
        p.setClipPath(path)
        p.fillPath(path, QColor("#eef1f5"))
        # 纸片尺寸：左右各留 10px，标题条 22px（有题号时），底部留 10px
        pad = 10.0
        head_h = 22.0 if label else 0.0
        avail_w = max(40.0, w - 2.0 * pad)
        avail_h = max(40.0, h - 2.0 * pad - head_h)
        scaled = pm.scaled(int(avail_w * dpr), int(avail_h * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        iw = scaled.width() / dpr
        ih = scaled.height() / dpr
        paper_w = min(float(w) - 8.0, iw + 2.0 * pad)
        paper_h = min(float(h) - 8.0, ih + 2.0 * pad + head_h)
        px = (w - paper_w) / 2.0
        py = (h - paper_h) / 2.0
        paper = QRectF(px, py, paper_w, paper_h)
        # 阴影
        for k, a in ((3.0, 18), (1.5, 26)):
            sp = QPainterPath()
            sp.addRoundedRect(paper.adjusted(-1.0, k * 0.6, 1.0, k), 9.0, 9.0)
            p.fillPath(sp, QColor(0, 0, 0, a))
        # 白纸
        p.setPen(QPen(QColor("#d7dbe3"), 1.0))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(paper, 9.0, 9.0)
        if label:
            f = QFont("PingFang SC")
            f.setPointSizeF(7.6)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#6e6e73"))
            p.drawText(QRectF(px + pad, py + 5.0, paper_w - 2.0 * pad, 14.0),
                       Qt.AlignLeft | Qt.AlignVCenter, label)
        ix = px + (paper_w - iw) / 2.0
        iy = py + pad + head_h + max(0.0, (paper_h - 2.0 * pad - head_h - ih) / 2.0)
        p.drawPixmap(QRectF(ix, iy, iw, ih), scaled, QRectF(0, 0, scaled.width(), scaled.height()))
        p.end()
        return out


    class HeaderFrame(QFrame):
        doubleClicked = Signal()

        def mouseDoubleClickEvent(self, event) -> None:  # 双击顶部空白区也能最大化/还原
            self.doubleClicked.emit()
            super().mouseDoubleClickEvent(event)

    class ElidedLabel(QLabel):
        """单行不换行：超长自动省略号，悬停看全文（避免顶部栏换行错位）。"""

        def __init__(self, text: str = "", parent: Any = None) -> None:
            super().__init__("", parent)
            self._full = ""
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            self.setTextFormat(Qt.PlainText)
            self._apply(text)

        def _apply(self, text: str) -> None:
            self._full = str(text or "")
            self.setToolTip(self._full if len(self._full) > 8 else "")
            self._refresh()

        def setText(self, text: str) -> None:  # type: ignore[override]
            self._apply(text)

        def fullText(self) -> str:
            return self._full

        def sizeHint(self) -> QSize:  # type: ignore[override]
            fm = self.fontMetrics()
            w = min(fm.horizontalAdvance(self._full) + 6, 440)
            return QSize(max(24, w), fm.height() + 4)

        def minimumSizeHint(self) -> QSize:  # type: ignore[override]
            sh = self.sizeHint()
            return QSize(min(64, sh.width()), sh.height())

        def _refresh(self) -> None:
            fm = self.fontMetrics()
            w = self.width() if self.width() > 12 else self.sizeHint().width()
            super().setText(fm.elidedText(self._full, Qt.ElideRight, max(8, w - 2)))

        def resizeEvent(self, event) -> None:  # type: ignore[override]
            super().resizeEvent(event)
            self._refresh()

        def showEvent(self, event) -> None:  # type: ignore[override]
            super().showEvent(event)
            self._refresh()

    from ui_stageflow import ClickableLabel, StageFlow  # 可点击题图标签 + 五阶段“上传下达”状态流

    def _available_languages() -> list[tuple[str, str]]:
        """语言列表：i18n 模块就绪时用其 LANGUAGES，否则内置 zh/en/es/fr/ar/ru。"""
        builtin = [("zh", "中文"), ("en", "English"), ("es", "Español"),
                   ("fr", "Français"), ("ar", "العربية"), ("ru", "Русский")]
        try:
            if _i18n_mod is not None and hasattr(_i18n_mod, "LANGUAGES"):
                langs = getattr(_i18n_mod, "LANGUAGES")
                if isinstance(langs, (list, tuple)) and langs:
                    out: list[tuple[str, str]] = []
                    for item in langs:
                        if isinstance(item, (list, tuple)) and len(item) >= 2:
                            out.append((str(item[0]), str(item[1])))
                        elif isinstance(item, str):
                            out.append((item, item))
                    if out:
                        return out
        except Exception:
            pass
        return builtin

    class ConfigDialog(QDialog):
        """模型 / 语言 / Key 配置对话框。

        providers 模块就绪时由其提供服务商预设与解析；缺失时降级为内置 DeepSeek 预设。
        API Key 只回传给引擎写入 .env.local，不进 board_config.json，也不在日志/界面回显。
        """

        PRESETS = {
            "deepseek": ("DeepSeek", "https://api.deepseek.com/v1"),
            "openai": ("OpenAI 兼容（自定义 Base URL）", ""),
        }

        def __init__(self, parent: QWidget | None, cfg: dict[str, Any], current_key: str = "") -> None:
            super().__init__(parent)
            self.setWindowTitle("模型 / 语言 / 配置")
            self.setMinimumWidth(420)
            self._cfg = cfg
            langs = _available_languages()
            self._langs = langs

            form = QFormLayout(self)
            form.setContentsMargins(20, 18, 20, 16)
            form.setSpacing(10)

            self.cmb_provider = QComboBox()
            for key, (label, _url) in self.PRESETS.items():
                self.cmb_provider.addItem(label, key)
            cur_provider = str(cfg.get("provider") or "deepseek")
            idx = self.cmb_provider.findData(cur_provider)
            self.cmb_provider.setCurrentIndex(idx if idx >= 0 else 0)
            self.cmb_provider.currentIndexChanged.connect(self._on_preset)
            form.addRow("服务商预设", self.cmb_provider)

            self.edit_key = QLineEdit(current_key)
            self.edit_key.setEchoMode(QLineEdit.Password)
            self.edit_key.setPlaceholderText("填入你自己的 API Key（只存本机 .env.local，不随仓库上传）")
            form.addRow("API Key", self.edit_key)

            self.edit_base = QLineEdit(str(cfg.get("api_base_url") or ""))
            self.edit_base.setPlaceholderText("https://api.deepseek.com/v1")
            form.addRow("Base URL", self.edit_base)

            self.edit_model = QLineEdit(str(cfg.get("model") or ""))
            self.edit_model.setPlaceholderText("deepseek-flash")
            form.addRow("模型名", self.edit_model)

            self.cmb_asr = QComboBox()
            self.cmb_asr.addItem("自动（服务商有兼容 ASR 用云端，否则本地 SenseVoice）", "auto")
            self.cmb_asr.addItem("仅本地 SenseVoice（不上传语音）", "local")
            _asr0 = str(cfg.get("asr_mode") or "auto").strip().lower()
            _asr_idx = self.cmb_asr.findData("local" if _asr0 in ("local", "off", "disabled") else "auto")
            self.cmb_asr.setCurrentIndex(_asr_idx if _asr_idx >= 0 else 0)
            self.cmb_asr.setToolTip(
                "自动模式：DeepSeek / OpenAI / SiliconFlow 等有兼容转写接口时，本地 SenseVoice 只做「加特林」唤醒，"
                "命中后才把有声片段（含唤醒前铺垫）上传云端；其他服务商没有兼容 ASR 时自动改用本地 SenseVoice。"
                "仅本地模式：任何服务商都不上传语音。")
            form.addRow("语音识别", self.cmb_asr)

            self.cmb_lang = QComboBox()
            for code, label in langs:
                self.cmb_lang.addItem(label, code)
            cur_lang = str(cfg.get("language") or "zh")
            li = self.cmb_lang.findData(cur_lang)
            self.cmb_lang.setCurrentIndex(li if li >= 0 else 0)
            form.addRow("界面语言", self.cmb_lang)

            # 唤醒监听模式：默认长时间待命；可选按住热键才监听（松开后音频链路完全休眠，省 CPU）
            self.cmb_listen_mode = QComboBox()
            self.cmb_listen_mode.addItem("长时间待命（默认：随时说「加特林」唤醒）", "standby")
            self.cmb_listen_mode.addItem("按住热键才监听（松开即休眠，省 CPU）", "hotkey")
            mode0 = str(cfg.get("wake_listen_mode") or "standby")
            mi = self.cmb_listen_mode.findData(mode0)
            self.cmb_listen_mode.setCurrentIndex(mi if mi >= 0 else 0)
            form.addRow("语音唤醒模式", self.cmb_listen_mode)

            self.cmb_hotkey = QComboBox()
            for _key, _spec in HOTKEY_SPECS.items():
                self.cmb_hotkey.addItem(str(_spec.get("label") or _key), _key)
            hk0 = str(cfg.get("wake_hotkey") or "left_ctrl")
            hi = self.cmb_hotkey.findData(hk0)
            self.cmb_hotkey.setCurrentIndex(hi if hi >= 0 else 0)
            form.addRow("唤醒热键", self.cmb_hotkey)
            self.lbl_hotkey_hint = QLabel(
                "热键模式：按住左 Ctrl 说「加特林」才开始，说「结束」收尾；松开热键后不跑待命监听/VAD/ASR。"
                "默认左 Ctrl，可改成 Shift / Option / Command 等。")
            self.lbl_hotkey_hint.setWordWrap(True)
            form.addRow("", self.lbl_hotkey_hint)
            self.cmb_listen_mode.currentIndexChanged.connect(self._on_listen_mode_changed)
            self.cmb_hotkey.currentIndexChanged.connect(self._on_listen_mode_changed)
            self._on_listen_mode_changed()

            self.chk_background = QCheckBox("后台陪学观察（无语音时也持续看卷，记录题目/草稿/停留并预备多条思路）")
            self.chk_background.setChecked(bool(cfg.get("background_tutor_enabled", True)))
            self.chk_background.setToolTip(
                "开启后后台会按画面变化与每分钟心跳观察卷面，提前准备解题思路；孩子开口时自动注入并加速响应。")
            form.addRow("", self.chk_background)

            self.chk_silent = QCheckBox("后台静默上行（定时把卷面截图作上下文准备，不主动回答）")
            self.chk_silent.setChecked(bool(cfg.get("silent_upload_enabled", False)))
            form.addRow("", self.chk_silent)

            self.spin_interval = QSpinBox()
            self.spin_range_min, self.spin_range_max = 15, 1800
            self.spin_interval.setRange(self.spin_range_min, self.spin_range_max)
            self.spin_interval.setSuffix(" 秒")
            self.spin_interval.setValue(int(cfg.get("silent_upload_interval_s", 60)))
            form.addRow("静默上行间隔", self.spin_interval)

            buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            form.addRow(buttons)
            self._on_preset()

        def _on_preset(self) -> None:
            key = str(self.cmb_provider.currentData() or "deepseek")
            _label, url = self.PRESETS.get(key, self.PRESETS["deepseek"])
            if url and not self.edit_base.text().strip():
                self.edit_base.setText(url)

        def _on_listen_mode_changed(self, *_args: Any) -> None:
            hot = str(self.cmb_listen_mode.currentData() or "standby") == "hotkey"
            self.cmb_hotkey.setEnabled(hot)
            label = str(self.cmb_hotkey.currentText() or "左 Ctrl")
            if hot:
                self.lbl_hotkey_hint.setText(
                    f"热键模式：按住 {label} 说「加特林」才开始，说「结束」收尾；松开 {label} 后不跑待命监听/VAD/ASR。"
                    "默认左 Ctrl，可改成其他修饰键。")
            else:
                self.lbl_hotkey_hint.setText(
                    f"长时间待命（默认）：不用按热键，随时说「加特林」唤醒。热键可预设为 {label}，切到热键模式后生效。")

        def collect(self) -> tuple[dict[str, Any], str]:
            updates: dict[str, Any] = {
                "provider": str(self.cmb_provider.currentData() or "deepseek"),
                "api_base_url": self.edit_base.text().strip(),
                "model": self.edit_model.text().strip(),
                "asr_mode": str(self.cmb_asr.currentData() or "auto"),
                "language": str(self.cmb_lang.currentData() or "zh"),
                "wake_listen_mode": str(self.cmb_listen_mode.currentData() or "standby"),
                "wake_hotkey": str(self.cmb_hotkey.currentData() or "left_ctrl"),
                "background_tutor_enabled": self.chk_background.isChecked(),
                "silent_upload_enabled": self.chk_silent.isChecked(),
                "silent_upload_interval_s": int(self.spin_interval.value()),
            }
            api_key = self.edit_key.text().strip()
            return updates, api_key

    class BoardWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self._app_name = str(cfg.get("app_name") or "AITutorAir")
            self.setWindowTitle(self._app_name)
            self._make_icon()
            self.setWindowIcon(self._icon)
            self.setMinimumSize(620, 660)
            flags = (Qt.Window | Qt.WindowTitleHint | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint
                     | Qt.WindowMaximizeButtonHint)
            if cfg.get("always_on_top", False):
                flags |= Qt.WindowStaysOnTopHint
            self.setWindowFlags(flags)

            self._page_summary = ""
            self._transcript = ""
            self._question = ""
            self._answer_text = ""
            self._timestamp = ""
            self._state = "idle"
            self._state_detail = ""
            self._board_ready = False
            self._pending_payload: dict[str, Any] | None = None
            self._dirty = False
            self._last_push = 0.0
            self._last_jpg_mtime = 0.0
            self._last_pix: QPixmap | None = None
            self._last_preview_key: tuple[Any, ...] | None = None
            self._history_dialog: Any = None
            self._cam_sig: tuple[Any, ...] | None = None
            self._cam_last_refresh = 0.0
            self._last_crop = ""
            self._zoom_pm: QPixmap | None = None
            self._region_key: tuple[Any, ...] | None = None
            self._stage_reset = QTimer(self)
            self._stage_reset.setSingleShot(True)
            self._stage_reset.timeout.connect(self._stage_idle_timeout)

            self._build_ui()
            self.bridge = Bridge()
            self.engine = BoardEngine(cfg, callbacks={
                "state": lambda state, detail: self.bridge.state.emit(state, detail),
                "transcript": lambda text, final: self.bridge.transcript.emit(text, final),
                "question": lambda text: self.bridge.question.emit(text),
                "answer_delta": lambda text: self.bridge.answer_delta.emit(text),
                "answer_done": lambda **kw: self.bridge.answer_done.emit(kw),
                "page_summary": lambda text: self.bridge.page_summary.emit(text),
                "error": lambda message: self.bridge.error.emit(message),
                "asr_ready": lambda seconds: self.bridge.asr_ready.emit(seconds),
                "usage": lambda record: self.bridge.usage.emit(record),
                "mic_ready": lambda: self.bridge.mic_ready.emit(),
                "stage": lambda stage, detail="": self.bridge.stage.emit(stage, detail),
                "silent": lambda status="", at=0.0: self.bridge.silent.emit(status, at),
                "study_progress": lambda **kw: self.bridge.study.emit(kw),
                "hotkey_state": lambda down=False, source="": self.bridge.hotkey.emit(bool(down), str(source)),
                "prethink_hit": lambda **kw: self.bridge.prethink.emit(kw),
                "region_preview": lambda **kw: self.bridge.region_preview.emit(kw),
                "prethink_cache": lambda **kw: self.bridge.prethink_cache.emit(kw),
            })
            # 复用上次空闲看卷的纸面摘要：同一张试卷重启后不重复调用 API
            if self.engine.page_summary:
                self._page_summary = re.sub(r"^已看卷[：:]\s*", "", str(self.engine.page_summary)).strip()
            self._wire()
            self._refresh_camera_ui(force=True)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self._tick)
            self.timer.start(100)
            QTimer.singleShot(60, self._start_engine)

        def _make_icon(self) -> None:
            pm = QPixmap(128, 128)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#2f6bff"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(6, 6, 116, 116, 28, 28)
            p.setPen(QColor("white"))
            f = QFont("PingFang SC", 48)
            f.setBold(True)
            p.setFont(f)
            p.drawText(pm.rect(), Qt.AlignCenter, "解")
            p.end()
            self._icon = QIcon(pm)

        def _build_ui(self) -> None:
            """第四轮版面（Apple 风）：矮顶栏（仅品牌+状态+卷面/花费）+ 左视频 + 中缝设置篮
            （摄像头/按钮/内联 checkbox/状态流/提示/静默上行）+ 右题干区域 + 下方大面积白板。"""
            geo = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
            if geo is not None:
                w = min(1000, max(640, geo.width() - 80))
                h = min(1068, max(680, geo.height() - 80))
                self.resize(w, h)
                self.move(geo.x() + 24, geo.y() + 26)
            else:
                self.resize(1000, 1068)
            _env_size = os.environ.get("AI_FUZHU_WIN_SIZE", "")
            if _env_size:
                try:
                    _w, _h = (int(x) for x in _env_size.split("x"))
                    self.resize(_w, _h)
                except Exception:
                    pass

            root = QWidget()
            root.setObjectName("root")
            outer = QVBoxLayout(root)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(0)

            # ============ 顶部矮横栏（30–36px，只留品牌 + 极简状态点/文字 + 卷面名与花费）============
            header = HeaderFrame()
            header.setObjectName("header")
            header.setFixedHeight(34)
            hl = QHBoxLayout(header)
            hl.setContentsMargins(16, 0, 16, 0)
            hl.setSpacing(10)

            self.app_title = QLabel(self._app_name)
            self.app_title.setObjectName("appTitle")
            self.app_sub = QLabel("ATA · AI 巡光伴学")
            self.app_sub.setObjectName("appSub")
            # 顶栏只保留极简品牌/必要信息；待命/唤醒/提示/状态机统一交给中缝状态机卡片
            self.dot = QLabel("●")
            self.dot.setObjectName("dot")
            self.dot.setVisible(False)
            self.status = QLabel("正在启动…")
            self.status.setObjectName("status")
            self.status.setVisible(False)
            hl.addWidget(self.app_title, 0, Qt.AlignVCenter)
            hl.addWidget(self.app_sub, 0, Qt.AlignVCenter)
            hl.addStretch(1)

            # 右：卷面名 + 花费（小字，不抢戏）
            self.seen_label = ElidedLabel("")
            self.seen_label.setObjectName("seenInfo")
            self.seen_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.seen_label.setMaximumWidth(180)
            self.seen_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            self.cost = ElidedLabel("今日 ¥0.000 · 记忆 0 条")
            self.cost.setObjectName("cost")
            self.cost.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.cost.setMaximumWidth(170)
            self.cost.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            hl.addWidget(self.seen_label, 0, Qt.AlignVCenter)
            hl.addWidget(self.cost, 0, Qt.AlignVCenter)
            header.doubleClicked.connect(self._toggle_max)
            outer.addWidget(header, 0)

            # ============ 下方主体：上（左视频 + 中缝设置篮 + 右题图）下（思路白板） ============
            body = QWidget()
            body.setObjectName("body")
            bl = QVBoxLayout(body)
            bl.setContentsMargins(16, 12, 16, 14)
            bl.setSpacing(12)

            top_row = QHBoxLayout()
            top_row.setSpacing(12)

            # 左上角：实时摄像头视频
            left_card = QFrame()
            left_card.setObjectName("card")
            self.left_card = left_card
            left_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            left_card.setFixedHeight(400 if self.height() >= 800 else 226)
            lv = QVBoxLayout(left_card)
            lv.setContentsMargins(10, 9, 10, 9)
            lv.setSpacing(7)
            lcap = QHBoxLayout()
            lcap.setSpacing(6)
            ltitle = QLabel("实时画面")
            ltitle.setObjectName("capTitle")
            self.live_badge = QLabel("● 实时")
            self.live_badge.setObjectName("liveBadge")
            lcap.addWidget(ltitle)
            lcap.addStretch(1)
            lcap.addWidget(self.live_badge)
            lv.addLayout(lcap)
            self.preview = QLabel("正在打开摄像头…")
            self.preview.setObjectName("video")
            self.preview.setAlignment(Qt.AlignCenter)
            self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.preview.setMinimumSize(260, 160)
            lv.addWidget(self.preview, 1)
            lfoot = QHBoxLayout()
            self.mic_label = ElidedLabel("麦克风：启动中…")
            self.mic_label.setObjectName("micInfo")
            self.mic_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            self.mic_label.setToolTip("语音输入设备（只听指令，不语音播报）")
            lfoot.addWidget(self.mic_label, 1)
            lv.addLayout(lfoot)
            top_row.addWidget(left_card, 36)

            # 中缝控制列（r11：300px 宽，摄像头下拉+按钮同行、单行 checkbox、整块状态机 284×316 + 提示）
            rail = QFrame()
            rail.setObjectName("rail")
            self.rail = rail
            rail.setFixedWidth(300)
            rail.setFixedHeight(400 if self.height() >= 800 else 226)
            rail_scroll = QScrollArea(rail)
            rail_scroll.setWidgetResizable(True)
            rail_scroll.setFrameShape(QFrame.NoFrame)
            rail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            rail_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            rail_scroll.setStyleSheet("QScrollArea{background:transparent;} QScrollArea>QWidget>QWidget{background:transparent;} QScrollBar:vertical{width:4px;background:transparent;} QScrollBar::handle:vertical{background:#d2d2d7;border-radius:2px;min-height:20px;}")
            self.rail_scroll = rail_scroll
            rail_inner = QWidget()
            rail_inner.setObjectName("railInner")
            self.rail_inner = rail_inner
            rv = QVBoxLayout(rail_inner)
            rv.setContentsMargins(8, 5, 8, 5)
            rv.setSpacing(2)
            # 第一行：左“摄像头”，右“模型 / 语言…”入口（无需滚动即可见）
            self.cam_label = QLabel("摄像头")
            self.cam_label.setObjectName("railCap")
            self.cam_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.btn_settings_link = ClickableLabel("模型 / 语言…")
            self.btn_settings_link.setObjectName("settingsLink")
            self.btn_settings_link.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.btn_settings_link.setToolTip("服务商预设、API Key、Base URL、模型名、界面语言（⌘,）")
            self.btn_settings_link.clicked.connect(self._open_config_dialog)
            cam_row = QHBoxLayout()
            cam_row.setContentsMargins(0, 0, 0, 0)
            cam_row.setSpacing(4)
            cam_row.addWidget(self.cam_label, 0, Qt.AlignVCenter)
            cam_row.addStretch(1)
            cam_row.addWidget(self.btn_settings_link, 0, Qt.AlignVCenter)
            rv.addLayout(cam_row)
            self.cam_combo = QComboBox()
            self.cam_combo.setFixedHeight(24)
            self.cam_combo.setMinimumWidth(110)
            self.cam_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.cam_combo.setToolTip("默认自动：外置 USB 优先，其次 iPhone 连续互通/桌上视角（朝下），最后才内建；可在这里切换")

            self.btn_pause = QPushButton("暂停")
            self.btn_pause.setObjectName("btnPrimary")
            self.btn_pause.setToolTip("暂停 / 继续语音监听（空格）")
            self.btn_history = QPushButton("历史")
            self.btn_history.setObjectName("btnGhost")
            self.btn_history.setToolTip("历史回看：回看问过的问题与解答（H）")
            self.btn_pause.setFixedHeight(26)
            self.btn_history.setFixedHeight(26)
            self.btn_pause.setMinimumWidth(58)
            self.btn_history.setFixedWidth(52)
            # r11：摄像头下拉 + 暂停 + 历史 同一行（中缝 300px 可容），给状态机腾出整块高度
            btn_row = QHBoxLayout()
            btn_row.setSpacing(6)
            btn_row.addWidget(self.cam_combo, 1)
            btn_row.addWidget(self.btn_pause, 0)
            btn_row.addWidget(self.btn_history, 0)
            rv.addLayout(btn_row)

            # 内联设置篮（不再有“设置”按钮/下拉菜单；按 Word 第 38/56/73/80–81 段去掉“语音回复”）
            basket = QFrame()
            basket.setObjectName("basket")
            self.basket = basket
            bv_box = QHBoxLayout(basket)
            bv_box.setContentsMargins(4, 2, 4, 2)
            bv_box.setSpacing(8)
            self.chk_widgets = QCheckBox("互动图")
            self.chk_widgets.setChecked(True)
            self.chk_widgets.setToolTip("允许显示可动手操作的互动图（关闭后只显示文字提示）")
            self.chk_wake = QCheckBox("唤醒词")
            self.chk_wake.setChecked(bool(cfg.get("wake_mode", True)))
            self.chk_wake.setToolTip("唤醒词「加特林」：勾选后说「加特林」才进入提问，说「结束」收尾；取消则直接说话")
            self.chk_pin = QCheckBox("窗口置顶")
            self.chk_pin.setChecked(bool(cfg.get("always_on_top", False)))
            self.chk_pin.setToolTip("默认不置顶；勾选后让本窗口始终显示在其他窗口前面")
            # 1×3 单行内联设置篮（互动图 / 唤醒词 / 窗口置顶；默认不置顶，无语音回复）
            bv_box.addWidget(self.chk_widgets, 0, Qt.AlignVCenter)
            bv_box.addWidget(self.chk_wake, 0, Qt.AlignVCenter)
            bv_box.addWidget(self.chk_pin, 0, Qt.AlignVCenter)
            bv_box.addStretch(1)
            rv.addWidget(basket)

            # 五阶段“上传下达”状态流（真实事件驱动；含两条上行与 本机→云端→模型→白板 拓扑）
            self.stage_flow = StageFlow(self)
            rv.addWidget(self.stage_flow)

            # 关键词 / 下一步提示（移入中缝；默认窗口无需滚动可见）
            self.detail = ElidedLabel("正在启动摄像头与语音识别…")
            self.detail.setObjectName("detail")
            self.detail.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            self.detail.setWordWrap(False)
            self.detail.setToolTip("说「加特林」唤醒；说「给提示 / 下一步 / 换个方法 / 多来点互动」按你的意图回应；说「结束」收尾。"
                                   "快捷键：空格 暂停/继续 · H 历史 · ⌘, 配置 · ⌘M 最大化/还原")
            self.detail.setFixedHeight(18)
            rv.addWidget(self.detail)

            # 静默式上行状态已内嵌进状态机卡片（↻ 静默上行 60s/关）；保留隐藏标签兼容旧代码
            self.silent_label = QLabel("静默上行：未开启")
            self.silent_label.setObjectName("silentHint")
            self.silent_label.setVisible(False)

            rail.setToolTip("快捷键：空格 暂停/继续 · H 历史 · ⌘, 模型/语言配置 · ⌘M 最大化/还原")
            rail_scroll.setWidget(rail_inner)
            rl = QVBoxLayout(rail)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.addWidget(rail_scroll)
            top_row.addWidget(rail, 0)

            # 右侧一大长条：识别出的题干区域局部放大图（确认裁对了）
            right_card = QFrame()
            right_card.setObjectName("card")
            self.right_card = right_card
            right_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            right_card.setFixedHeight(400 if self.height() >= 800 else 226)
            rr = QVBoxLayout(right_card)
            rr.setContentsMargins(12, 9, 12, 9)
            rr.setSpacing(7)
            rcap = QHBoxLayout()
            rcap.setSpacing(8)
            rtitle = QLabel("识别出的题干区域")
            rtitle.setObjectName("capTitle")
            self.region_badge = QLabel("等待识别")
            self.region_badge.setObjectName("regionBadge")
            self.region_badge.setStyleSheet("background:#f2f2f7; color:#6e6e73; border-radius:999px; padding:2px 10px; font-size:11px; font-weight:600;")
            rcap.addWidget(rtitle)
            rcap.addStretch(1)
            rcap.addWidget(self.region_badge)
            rr.addLayout(rcap)
            self.region_view = ClickableLabel("把试卷放到镜头前 · 识别后会在这里放大显示这道题的区域")
            self.region_view.setWordWrap(True)
            self.region_view.setObjectName("regionView")
            self.region_view.setAlignment(Qt.AlignCenter)
            self.region_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.region_view.setMinimumSize(320, 160)
            self.region_view.setCursor(Qt.PointingHandCursor)
            self.region_view.setToolTip("只显示本次识别出的题目区域（不是整张卷子）；点击可全尺寸放大查看")
            self.region_view.clicked.connect(self._zoom_region)
            rr.addWidget(self.region_view, 1)
            self.region_caption = ElidedLabel("确认裁对了：先看区域 → 再看题干 → 再提示（点图放大）")
            self.region_caption.setObjectName("capHint")
            self.region_caption.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            rr.addWidget(self.region_caption)
            top_row.addWidget(right_card, 64)
            bl.addLayout(top_row, 0)

            # 下方：解题思路白板（占主要高度）
            bottom = QFrame()
            bottom.setObjectName("card")
            self.bottom_card = bottom
            bottom.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            bv = QVBoxLayout(bottom)
            bv.setContentsMargins(12, 8, 12, 10)
            bv.setSpacing(7)
            bar = QHBoxLayout()
            bar.setSpacing(12)
            ptitle = QLabel("解题思路")
            ptitle.setObjectName("panelTitle")
            bar.addWidget(ptitle)
            bar.addStretch(1)
            self.btn_livebook = QPushButton("活页实验室")
            self.btn_livebook.setObjectName("btnGhost")
            self.btn_livebook.setToolTip("打开内置 LiveBook 活页课本：33 册教材、240 张 3D/2D 互动实验（本地离线）")
            self.btn_livebook.clicked.connect(self._open_livebook_lab)
            bar.addWidget(self.btn_livebook)
            self.btn_clear = QPushButton("清空白板")
            self.btn_clear.setObjectName("btnGhost")
            self.btn_clear.setToolTip("清空当前白板，回到待机提示")
            bar.addWidget(self.btn_clear)
            bv.addLayout(bar)

            self.view = QWebEngineView(self)
            self.view.setObjectName("board")
            self.view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.view.setMinimumHeight(300)
            try:
                self.view.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
                self.view.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, False)
                self.view.settings().setAttribute(QWebEngineSettings.JavascriptEnabled, True)
            except Exception:
                pass
            self.view.loadFinished.connect(self._on_board_loaded)
            self._livebook_port = None
            try:
                self._livebook_port = livebook_server.ensure_server()
            except Exception as exc:
                log(f"活页课本本地服务启动失败，回退 file:// 白板：{exc}")
            if self._livebook_port:
                self.view.load(QUrl(livebook_server.board_url(self._livebook_port)))
            else:
                self.view.load(QUrl.fromLocalFile(str(BOARD_HTML)))
            bv.addWidget(self.view, 1)
            bl.addWidget(bottom, 1)
            outer.addWidget(body, 1)

            self.setCentralWidget(root)
            self.setStyleSheet("""
                QWidget#root { background:#f5f5f7; }
                QWidget#body { background:#f5f5f7; }
                QFrame#header { background:#ffffff; border:none; border-bottom:1px solid #d2d2d7; }
                QFrame#card { background:#ffffff; border:1px solid #e5e5ea; border-radius:16px; }
                QFrame#rail { background:#ffffff; border:1px solid #e5e5ea; border-radius:14px; }
                QFrame#basket { background:#f7f7f9; border:1px solid #ececf0; border-radius:10px; }
                QLabel { color:#1d1d1f; font-family:"PingFang SC"; font-size:13px; }
                QLabel#appTitle { font-size:15px; font-weight:700; color:#1d1d1f; }
                QLabel#appSub { color:#86868b; font-size:10.5px; }
                QLabel#status { font-size:12px; font-weight:600; color:#1d1d1f; }
                QLabel#detail { color:#6e6e73; font-size:10px; }
                QCheckBox { font-family:"PingFang SC"; font-size:10.5px; color:#1d1d1f; spacing:3px; padding:0px; margin:0px; }
                QCheckBox::indicator { width:12px; height:12px; }
                QLabel#capTitle { color:#6e6e73; font-size:12px; font-weight:600; }
                QLabel#liveBadge { color:#34c759; font-size:11px; font-weight:600; }
                QLabel#capHint { color:#aeaeb2; font-size:10.5px; }
                QLabel#micInfo { color:#86868b; font-size:10.5px; }
                QLabel#seenInfo { color:#0071e3; font-size:11.5px; font-weight:600; }
                QLabel#cost { color:#86868b; font-size:11px; }
                QLabel#railCap { color:#86868b; font-size:11px; font-weight:600; }
                QLabel#keyHint { color:#aeaeb2; font-size:10px; line-height:1.5; }
                QLabel#silentHint { color:#86868b; font-size:10px; }
                QLabel#settingsLink { color:#0071e3; font-size:11px; font-weight:600; }
                QLabel#settingsLink:hover { color:#0077ed; }
                QLabel#panelTitle { color:#1d1d1f; font-size:13px; font-weight:700; }
                QLabel#video { background:#111114; color:#86868b; border-radius:12px; font-size:12px; }
                QLabel#regionView { background:#eef1f5; color:#6e6e73; border:1px solid #e3e6ec; border-radius:12px; font-size:13px; }
                QComboBox { background:#f5f5f7; color:#1d1d1f; border:1px solid #d2d2d7; border-radius:8px;
                            padding:4px 7px; font-family:"PingFang SC"; font-size:11px; font-weight:600; }
                QComboBox:hover { background:#ebebf0; }
                QComboBox:disabled { color:#aeaeb2; background:#f5f5f7; border-color:#e5e5ea; }
                QComboBox QAbstractItemView { background:#ffffff; color:#1d1d1f; selection-background-color:#e8f0fe;
                                              selection-color:#0071e3; font-size:12px; outline:none; }
                QPushButton { border:none; border-radius:9px; padding:7px 6px;
                              font-family:"PingFang SC"; font-size:12px; font-weight:600; }
                QPushButton#btnPrimary { background:#0071e3; color:#ffffff; }
                QPushButton#btnPrimary:hover { background:#0077ed; }
                QPushButton#btnPrimary:pressed { background:#0062c4; }
                QPushButton#btnGhost { background:#f2f2f7; color:#1d1d1f; }
                QPushButton#btnGhost:hover { background:#e8e8ed; }
                QCheckBox { color:#3a3a3c; font-family:"PingFang SC"; font-size:12px; spacing:5px; }
                QCheckBox::indicator { width:15px; height:15px; }
                QLineEdit { background:#f5f5f7; border:1px solid #d2d2d7; border-radius:8px; padding:6px 8px;
                            font-family:"PingFang SC"; font-size:12px; }
                QWebEngineView#board { background:#ffffff; border:none; border-radius:12px; }
            """)

        def _wire(self) -> None:
            b = self.bridge
            b.state.connect(self._on_state)
            b.transcript.connect(self._on_transcript)
            b.question.connect(self._on_question)
            b.answer_delta.connect(self._on_delta)
            b.answer_done.connect(self._on_done)
            b.page_summary.connect(self._on_page_summary)
            b.error.connect(self._on_error)
            b.mic_ready.connect(self._refresh_header)
            b.asr_ready.connect(lambda *_: self._refresh_header())
            b.stage.connect(self._on_stage)
            b.silent.connect(self._on_silent)
            b.study.connect(self._on_study)
            b.hotkey.connect(self._on_hotkey)
            b.prethink.connect(self._on_prethink)
            b.region_preview.connect(self._on_region_preview)
            b.prethink_cache.connect(self._on_prethink_cache)
            self.btn_history.clicked.connect(self._open_history)
            self.btn_pause.clicked.connect(self._toggle_pause)
            self.cam_combo.currentIndexChanged.connect(self._on_camera_changed)
            self.chk_widgets.toggled.connect(self._on_widgets_toggled)
            self.chk_pin.toggled.connect(self._toggle_pin)
            self.chk_wake.toggled.connect(self._toggle_wake)
            self.btn_clear.clicked.connect(self._clear_board)
            # 快捷键：空格 暂停/继续 · H 历史 · ⌘, 配置 · ⌘M 最大化/还原
            self.sc_pause = QShortcut(QKeySequence("Space"), self)
            self.sc_pause.activated.connect(self._toggle_pause)
            self.sc_history = QShortcut(QKeySequence("H"), self)
            self.sc_history.activated.connect(self._open_history)
            self.sc_settings = QShortcut(QKeySequence("Ctrl+,"), self)
            self.sc_settings.activated.connect(self._open_config_dialog)
            self.sc_max = QShortcut(QKeySequence("Ctrl+M"), self)
            self.sc_max.activated.connect(self._toggle_max)

        def _on_widgets_toggled(self, on: bool) -> None:
            self.engine.cfg["show_widgets"] = bool(on)
            log(f"互动图显示：{'开' if on else '关'}")

        def _filter_widgets(self, text: str) -> str:
            """配置条“互动图”关闭时，只去掉 ```widget 代码块，其余提示文字保留。"""
            on = True if getattr(self, "chk_widgets", None) is None else self.chk_widgets.isChecked()
            return filter_widget_blocks(text, on)

        def _start_engine(self) -> None:
            if os.environ.get("AI_FUZHU_NO_ENGINE"):  # 仅离线界面自检用：不启动摄像头/麦克风/引擎线程
                return
            threading.Thread(target=self.engine.start, kwargs={"camera": True, "audio": True}, daemon=True).start()

        def _toggle_max(self) -> None:
            if self.isMaximized():
                self.showNormal()
            else:
                self.showMaximized()

        def _toggle_pin(self, on: bool) -> None:
            was_max = self.isMaximized()
            on = bool(on)
            self.engine.cfg["always_on_top"] = on
            try:
                self.engine._persist_settings()
            except Exception:
                pass
            self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
            if was_max:
                self.showMaximized()
            else:
                self.show()

        def _toggle_wake(self, on: bool) -> None:
            self.engine.set_wake_mode(bool(on))
            try:
                self.engine._persist_settings()
            except Exception:
                pass
            self._refresh_header()

        def _on_voice_toggled(self, on: bool) -> None:
            self.engine.cfg["voice_reply"] = bool(on)
            try:
                self.engine._persist_settings()
            except Exception:
                pass
            log(f"语音回复：{'开' if on else '关'}")
            self._refresh_header()

        def _on_silent(self, status: str, at: float) -> None:
            self._refresh_silent_label(status, at)
            self._flow_sub(silent_status=str(status or "off"))

        def _refresh_camera_ui(self, force: bool = False) -> None:
            """刷新“摄像头”选择键：列出所有摄像头；默认项显示当前自动选中的实际设备。"""
            if not hasattr(self, "cam_combo"):
                return
            now = time.time()
            if not force and now - self._cam_last_refresh < 2.5:
                return
            self._cam_last_refresh = now
            try:
                info = self.engine.list_camera_devices()
            except Exception:
                info = {}
            devices = info.get("devices") if isinstance(info, dict) else []
            if not isinstance(devices, list):
                devices = []
            selected_name = str(info.get("selected_name") or info.get("device") or "")
            selected_auto = bool(info.get("selected_auto", True))
            sig = tuple((str(d.get("id") or ""), str(d.get("name") or ""), str(d.get("type") or "")) for d in devices if isinstance(d, dict))
            short = selected_name if len(selected_name) <= 17 else selected_name[:16] + "…"
            auto_text = f"自动（当前：{short}）" if (selected_name and selected_auto) else "自动（外置/朝下优先）"
            type_cn = {"external": "外置 USB", "continuity": "iPhone 连续互通（后置）",
                       "desk_view": "桌上视角（朝下）", "built_in": "内建自拍（朝人，不推荐）"}
            if force or sig != self._cam_sig:
                self._cam_sig = sig
                self.cam_combo.blockSignals(True)
                self.cam_combo.clear()
                self.cam_combo.addItem(auto_text, "")
                self.cam_combo.setItemData(0, "默认自动：优先外置 USB，其次 iPhone 后置/桌上视角，最后才内建自拍；不主动朝人拍", Qt.ToolTipRole)
                for d in devices:
                    if not isinstance(d, dict):
                        continue
                    did = str(d.get("id") or "")
                    if not did:
                        continue
                    name = str(d.get("name") or did)
                    star = " ★" if d.get("recommended") else ""
                    short_name = name
                    if len(short_name) > 18:
                        parts = short_name.split()
                        short_name = " ".join(parts[1:]) if len(parts) > 2 and len(" ".join(parts[1:])) <= 20 else (short_name[:17] + "…")
                    self.cam_combo.addItem(short_name + star, did)
                    self.cam_combo.setItemData(self.cam_combo.count() - 1, name, Qt.ToolTipRole)
                    desc = type_cn.get(str(d.get("type") or ""), "摄像头")
                    if d.get("recommended"):
                        desc += "；默认推荐"
                    self.cam_combo.setItemData(self.cam_combo.count() - 1, desc, Qt.ToolTipRole)
                want = str(self.engine.cfg.get("camera_device_id", "") or "")
                idx = self.cam_combo.findData(want) if want else 0
                if idx < 0:
                    idx = 0
                self.cam_combo.setCurrentIndex(idx)
                self.cam_combo.blockSignals(False)
                self.cam_combo.setEnabled(len(devices) > 1 or bool(want))
            else:
                if self.cam_combo.count() > 0:
                    self.cam_combo.blockSignals(True)
                    self.cam_combo.setItemText(0, auto_text)
                    self.cam_combo.blockSignals(False)
            cur_txt = selected_name or "未取到画面"
            mode = "自动选择" if selected_auto else "手动指定"
            self.cam_combo.setToolTip(
                f"当前画面：{cur_txt}（{mode}）\n默认自动优先外置/朝下摄像头，绝不优先内建自拍；\n检测到 {len(devices)} 个摄像头，可点这里切换（选择会记住）。"
            )

        def _on_camera_changed(self, idx: int) -> None:
            if idx < 0:
                return
            did = str(self.cam_combo.itemData(idx) or "")
            name = ""
            if did:
                name = str(self.cam_combo.itemText(idx) or "").replace(" ★", "").strip()
            self.detail.setText("正在切换摄像头" + (f"：{name}" if name else "（自动优先外置/朝下）") + "…")
            self._cam_last_refresh = 0.0
            self.engine.set_camera(did, name)

        def changeEvent(self, event) -> None:
            super().changeEvent(event)

        def resizeEvent(self, event) -> None:
            super().resizeEvent(event)
            # 视频与右侧题图都随窗口自适应缩放
            try:
                if hasattr(self, "region_view"):
                    self._refresh_region_view()
                if hasattr(self, "preview") and self._last_pix is not None:
                    self._last_preview_key = None
            except Exception:
                pass
            # 按窗口高度自适应上方三卡高度：常用屏(≥860)给 304px 让中缝所有控件/状态机完整可见；
            # 小窗口(如 720 离屏)压到 226px，保证下方白板始终 ≥50% 高度。
            try:
                target = 400 if self.height() >= 800 else 226
                for w in (getattr(self, "left_card", None), getattr(self, "right_card", None), getattr(self, "rail", None)):
                    if w is not None and w.height() != target:
                        w.setFixedHeight(target)
            except Exception:
                pass

        def _toggle_pause(self) -> None:
            paused = not self.engine.paused
            self.engine.set_paused(paused)
            self.btn_pause.setText("继续" if paused else "暂停")
            self._flow_node("paused" if paused else "standby", "语音 / 后台 / 静默上行一并挂起" if paused else "")

        def _open_config_dialog(self) -> None:
            dlg = ConfigDialog(self, self.engine.cfg, getattr(self.engine, "api_key", ""))
            if dlg.exec() != QDialog.Accepted:
                return
            updates, api_key = dlg.collect()
            self.engine.apply_settings(updates, api_key)
            # 回填界面控件（唤醒词开关要走引擎会话状态）
            self.chk_wake.blockSignals(True)
            self.chk_wake.setChecked(bool(self.engine.cfg.get("wake_mode", True)))
            self.chk_wake.blockSignals(False)
            self.engine.set_wake_mode(bool(self.engine.cfg.get("wake_mode", True)))
            self.chk_pin.blockSignals(True)
            self.chk_pin.setChecked(bool(self.engine.cfg.get("always_on_top", False)))
            self.chk_pin.blockSignals(False)
            self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(self.engine.cfg.get("always_on_top", False)))
            self.show()
            self._refresh_header()

        def _open_history(self) -> None:
            store = getattr(self.engine, "store", None)
            if store is None:
                self.detail.setText("历史回看未启用（请检查 board_config.json 的 session_enabled）")
                return
            if self._history_dialog is None:
                self._history_dialog = HistoryDialog(store, self, self._show_history_payload,
                                                     build_history_entries, on_continue=self._continue_history_payload)
            else:
                self._history_dialog.reload()
            self._history_dialog.show()
            self._history_dialog.raise_()
            self._history_dialog.activateWindow()

        def _show_history_payload(self, payload: dict[str, Any]) -> None:
            q = str(payload.get("question") or "")
            text = socratic.clean_history(str(payload.get("text") or ""))
            ts = str(payload.get("timestamp") or "")
            self._question = q
            self._answer_text = text
            self._timestamp = ts
            self._dirty = False
            out: dict[str, Any] = {
                "question": self._pretty_question(q), "text": text, "final": True, "timestamp": ts,
                "note": str(payload.get("note") or "历史回看"),
            }
            # 历史回看也带当时看到的原始题图 + 小红框 + 过程小区域放大图（旧记录无图则自动省略）
            crop_url = _img_path_to_data_url(payload.get("crop_path"))
            if not crop_url and payload.get("crop"):
                crop_url = str(payload.get("crop") or "")
            if crop_url:
                out["crop"] = crop_url
            region = payload.get("region")
            if isinstance(region, (list, tuple)) and len(region) == 4:
                try:
                    out["region"] = [float(x) for x in region]
                except Exception:
                    pass
            reg_url = _img_path_to_data_url(payload.get("region_path"))
            if reg_url:
                out["region_crop"] = reg_url
            if payload.get("region_note"):
                out["region_note"] = str(payload.get("region_note") or "")
            if payload.get("region_angle") is not None:
                out["region_angle"] = float(payload.get("region_angle") or 0.0)
            self._update_region(out)
            self._flow_node("standby")
            self._push_board(out)
            self._refresh_header()

        def _continue_history_payload(self, payload: dict[str, Any]) -> None:
            """从历史回看回到旧题并设为继续讨论上下文；仍遵守唤醒词：说「加特林 + 新要求」开始。"""
            self._show_history_payload(payload)
            self.engine.set_resume_context(payload)
            q = str(payload.get("question") or "").strip().replace("\n", " ")
            self.detail.setText(
                "已回到历史问题：" + (q[:46] + ("…" if len(q) > 46 else "")) +
                "　继续说「加特林 + 你的新要求」会接着这道题讨论；说「结束」可收尾，下一个「加特林」照常开新会话。"
            )

        def _open_livebook_lab(self) -> None:
            """打开内置 LiveBook 活页课本书架（全屏覆盖层，白板不丢）。"""
            try:
                if self._board_ready:
                    self.view.page().runJavaScript("window.openLivebookLab && window.openLivebookLab();")
            except Exception as exc:
                log(f"打开活页实验室失败：{exc}")

        def _clear_board(self) -> None:
            """配置条“清空白板”：清掉当前解答和右侧题图，回到待机。"""
            self._question = ""
            self._answer_text = ""
            self._dirty = False
            self._last_crop = ""
            self._timestamp = ""
            self._set_region_placeholder("把试卷放到镜头前 · 识别后会在这里放大显示这道题的区域", "等待识别")
            self._flow_node("standby")
            self._push_board({"status": "", "text": "", "final": True, "mode": "clear",
                              "timestamp": "", "question": ""})
            self._refresh_header()

        @staticmethod
        def _pretty_question(q: str) -> str:
            """历史续聊的内部上下文很长，顶部问题条只展示学生实际问的新要求。"""
            s = str(q or "")
            if "【继续讨论之前的问题】" in s and "现在我的新要求：" in s:
                tail = s.split("现在我的新要求：", 1)[1].strip()
                if "。补充要求：" in tail:
                    head = tail.split("。补充要求：", 1)[0]
                    tail = head.strip() + "（含补充）"
                return "↩ 继续讨论：" + tail.strip()
            return s

        def _on_board_loaded(self, ok: bool) -> None:
            self._board_ready = bool(ok)
            if ok:
                pend = self._pending_payload
                if pend:
                    # 白板加载完成前已有待显示内容（启动即来题 / 自检注入）：优先显示它，不覆盖成空态
                    self._pending_payload = None
                    self._push_board(pend)
                else:
                    self._push_board({"status": "", "timestamp": "", "text": "", "final": True})
            else:
                log("board.html 加载失败")

        def _push_board(self, payload: dict[str, Any]) -> None:
            if not self._board_ready:
                self._pending_payload = payload
                return
            try:
                script = "window.setBoard(" + json.dumps(payload, ensure_ascii=True) + ");"
                self.view.page().runJavaScript(script)
            except Exception as exc:
                log(f"board push 失败: {exc}")

        def _now_str(self) -> str:
            return _dt.datetime.now().strftime("%H:%M:%S")

        # ---- engine events（G4：真实引擎事件 → 双线状态机节点）
        _STAGE_NODE = {"receive": "listening", "convert": "recognizing", "process": "solving",
                       "downlink": "solving", "execute": "board", "idle": "standby"}

        def _flow_node(self, node: str, detail: str = "", **sub: Any) -> None:
            """双线状态机唯一入口：节点迁移只由真实引擎事件触发，边耗时取事件真实时间戳差值。"""
            try:
                if node != "error" and getattr(self.stage_flow, "failed_stage", None):
                    self.stage_flow.failed_stage = None
                self.stage_flow.set_node(node, detail, **sub)
            except Exception as exc:
                log(f"stageflow set_node 失败: {exc}")

        def _flow_sub(self, **sub: Any) -> None:
            try:
                self.stage_flow.set_sub(**sub)
            except Exception:
                pass

        def _flow_hotkey_sub(self) -> dict[str, Any]:
            hm = str(self.engine.cfg.get("wake_listen_mode", "standby") or "standby").strip().lower()
            wake_on = bool(self.engine.cfg.get("wake_mode", True))
            hk = getattr(self.engine, "_hotkey_down", None)
            down = False
            try:
                down = bool(hk.is_set()) if hk is not None else False
            except Exception:
                down = False
            return {"hotkey_mode": "hotkey" if (hm == "hotkey" and wake_on) else "standby",
                    "session_active": bool(getattr(self.engine, "session_active", False)),
                    "hotkey_down": down}

        def _on_stage(self, stage: str, detail: str = "") -> None:
            """五阶段引擎事件 → 双线节点（接收→收音 / 转换→转写 / 处理·下发→解答 / 执行→白板 / idle→待命）。"""
            st = str(stage or "idle")
            node = self._STAGE_NODE.get(st, "standby")
            sub: dict[str, Any] = self._flow_hotkey_sub()
            if st == "convert":
                sub["partial"] = False
            elif st == "process":
                sub["streaming"] = "fast"
            elif st == "downlink":
                sub["streaming"] = "done"
            if node != "solving":
                sub["prethink_hit"] = False
            self._flow_node(node, detail, **sub)
            if st == "execute":
                # 白板已渲染：停留几秒展示“白板”完成态，由真实计时收尾（完成→待命）
                self._stage_reset.start(5000)
            elif st != "idle":
                self._stage_reset.stop()

        def _stage_idle_timeout(self) -> None:
            node = self.stage_flow.node
            if node == "board":
                self._flow_node("idle_done", "本题完成")
                self._stage_reset.start(4000)
            elif node in ("idle_done", "error"):
                self._flow_node("standby", **self._flow_hotkey_sub())

        def _on_hotkey(self, down: bool, source: str = "") -> None:
            """热键真实按下/松开事件（CGEventTap / 轮询）→ 待命 ↔ 收音。"""
            sub = self._flow_hotkey_sub()
            node = self.stage_flow.node
            if down and node in ("standby", "idle_done", "prethink_ready", "bg_watch", "board"):
                self._flow_node("listening", f"热键按住监听（{source or 'hotkey'}）", **sub)
            elif (not down) and node == "listening" and self._state in ("idle", "listening"):
                self._flow_node("standby", "热键松开 → 回到待命", **sub)
            else:
                self._flow_sub(**sub)

        def _on_prethink(self, info: dict) -> None:
            """后台预思考命中（同一张卷面已观察的题目）：解答节点打「预」角标，子态记录题号/思路数。"""
            try:
                qid = str(info.get("qid") or "")
                n = int(info.get("angles") or 0)
            except Exception:
                qid, n = "", 0
            self._flow_sub(prethink_hit=True, prethink_id=qid, prethink_angles=n)
            if self.stage_flow.node == "solving":
                self._flow_node("solving", f"命中预思考：第{qid}题 · 已备{n}条思路",
                                prethink_hit=True, prethink_id=qid, prethink_angles=n)

        def _on_prethink_cache(self, info: dict) -> None:
            """r11：本地预思考缓存命中/未命中 → 状态机子态 + 日志可观察（角标“预”）。"""
            hit = bool(info.get("hit"))
            qid = str(info.get("qid") or "")
            ideas = int(info.get("ideas") or 0)
            self._flow_sub(prethink_cache_hit=hit, prethink_cache_qid=qid)
            log(f"预思考缓存：{'命中' if hit else '未命中'} qid={qid} ideas={ideas}")

        def _on_region_preview(self, info: dict) -> None:
            """r11：本地题区跟踪结果 → 右侧题图；沿用/遮挡/倾斜/重试如实上徽标，不空白、不假报整页。"""
            try:
                jpeg_b64 = str(info.get("jpeg_b64") or "")
                status = str(info.get("status") or "")
                badge = str(info.get("badge") or "")
                note = str(info.get("note") or "")
                if jpeg_b64:
                    raw = base64.b64decode(jpeg_b64)
                    pm = QPixmap()
                    pm.loadFromData(raw)
                    if not pm.isNull():
                        self._zoom_pm = pm
                        self._region_key = ("preview", hashlib.sha1(raw).hexdigest()[:16])
                        self._refresh_region_view()
                        colors = {"ok": ("#e8f7ee", "#1f8f47"),
                                  "fallback_last": ("#f2f2f7", "#6e6e73"),
                                  "occluded": ("#fff4e5", "#b25e09"),
                                  "skewed": ("#fff4e5", "#b25e09")}
                        bg, fg = colors.get(status, ("#f2f2f7", "#6e6e73"))
                        self._set_region_badge(badge or "已定位题区", bg, fg)
                        if note:
                            self.region_caption.setText(note)
                        return
                if self._zoom_pm is not None and status == "fallback_last":
                    self._set_region_badge(badge or "沿上一帧", "#f2f2f7", "#6e6e73")
                    if note:
                        self.region_caption.setText(note)
                    return
                self._set_region_placeholder(note or "等待识别题目区域…", badge or "重试中")
            except Exception as exc:
                log(f"region_preview 刷新失败（忽略）：{exc}")

        def _on_study(self, info: dict) -> None:
            """后台静默观察进度（真实 observe 结果）→ 后台线：静默准备 bg_watch / 已备思路 prethink_ready。"""
            status = str(info.get("status") or "")
            detail = str(info.get("detail") or "")
            n_ready, qid = 0, ""
            try:
                tr = getattr(self.engine, "study_tracker", None)
                if tr is not None:
                    now = time.time()
                    with tr._lock:
                        qs = tr.state.get("questions") or {}
                        for rec in qs.values():
                            if not isinstance(rec, dict):
                                continue
                            last = float(rec.get("last_seen") or rec.get("first_seen") or 0.0)
                            if rec.get("visible", True) and (now - last) <= tr.ttl_s and (rec.get("angles") or []):
                                n_ready += 1
                        qid = str(tr.state.get("focus_id") or "")
            except Exception:
                n_ready, qid = 0, ""
            pv = "卷面暂离" not in status
            node = self.stage_flow.node
            if node in ("listening", "recognizing", "solving", "board", "paused", "error"):
                self._flow_sub(prethink_count=n_ready, page_visible=pv)
                return
            if n_ready > 0:
                self._flow_node("prethink_ready", status or f"已备 {n_ready} 题思路",
                                prethink_count=n_ready, prethink_id=qid, page_visible=pv, scan_reason=status)
            else:
                self._flow_node("bg_watch", status or detail, scan_reason=status or detail,
                                prethink_count=0, page_visible=pv)

        def _on_state(self, state: str, detail: str) -> None:
            self._state = state
            self._state_detail = detail
            colors = {"idle": "#34c759", "listening": "#ff9f0a", "recognizing": "#ff9f0a",
                      "solving": "#0071e3", "paused": "#8e8e93"}
            self.dot.setStyleSheet(f"color:{colors.get(state, '#34c759')}; font-size:12px;")
            sub = self._flow_hotkey_sub()
            node = self.stage_flow.node
            # 状态兜底：阶段事件偶发丢失时，用真实 state 把状态流带到正确节点（不凭空前进）
            front_idle = ("standby", "idle_done", "prethink_ready", "bg_watch", "board")
            if state == "listening" and node in front_idle:
                self._flow_node("listening", detail, partial=False, **sub)
            elif state == "recognizing" and node in ("standby", "idle_done", "listening", "prethink_ready", "bg_watch", "board"):
                self._flow_node("recognizing", detail, partial=False, **sub)
            elif state == "solving" and node in ("standby", "idle_done", "listening", "recognizing", "prethink_ready", "bg_watch", "board"):
                self._flow_node("solving", detail, streaming="fast", **sub)
            elif state == "paused":
                self._flow_node("paused", detail, **sub)
            elif state == "idle":
                if node in ("listening", "recognizing", "solving"):
                    self._flow_node("idle_done", detail, **sub)
                elif node not in ("error", "paused"):
                    self._flow_sub(**sub)
            else:
                self._flow_sub(**sub)
            self._refresh_header()

        def _refresh_header(self) -> None:
            if hasattr(self, "mic_label"):
                mn = str(getattr(self.engine, "mic_device_name", "") or "")
                ms = str(getattr(self.engine, "mic_source", "") or "")
                mn_disp = mn.replace(" Audio", "").strip()
                self.mic_label.setText(f"麦克风：{mn_disp}" if mn else "麦克风：启动中…")
                if mn:
                    self.mic_label.setToolTip(f"当前语音输入设备：{mn}（{ms or '自动'}）\n只用于听指令（不播报语音）；默认跟随所选摄像头自带麦克风。")
            ps = re.sub(r"^已看卷[：:]\s*", "", str(self._page_summary or "")).strip()
            study_status = ""
            try:
                study_status = str(self.engine._study_status_text() or "")
            except Exception:
                study_status = ""
            if hasattr(self, "seen_label"):
                self.seen_label.setText(study_status or (("已看卷：" + ps) if ps else ""))
                try:
                    self.seen_label.setToolTip(self.engine._study_detail_text() or "后台陪学观察：当前卷面与题目进度")
                except Exception:
                    pass
            st = self._state
            active = bool(getattr(self.engine, "session_active", False))
            wake_mode = bool(self.engine.cfg.get("wake_mode", True))
            hotkey_mode = bool(wake_mode and getattr(self.engine, "_hotkey_gate_enabled", lambda: False)())
            hk_down = bool(getattr(self.engine, "_hotkey_down").is_set()) if hasattr(getattr(self.engine, "_hotkey_down", None), "is_set") else False
            hk_label = str(self.engine._hotkey_label() or "左 Ctrl") if hasattr(self.engine, "_hotkey_label") else "左 Ctrl"
            if st == "idle":
                if wake_mode and not active:
                    if hotkey_mode:
                        self.status.setText(f"热键待命 · {hk_label}" + ("（已按住）" if hk_down else "（收音休眠）"))
                        if not self.engine.asr_ready:
                            self.detail.setText("语音识别模型加载中…")
                        else:
                            self.detail.setText((f"已按住 {hk_label} · 说「加特林」唤醒" if hk_down
                                                 else f"按住 {hk_label} 后说「加特林」· 松开即休眠省 CPU"))
                    else:
                        self.status.setText("待命中（未唤醒）")
                        if not self.engine.asr_ready:
                            self.detail.setText("语音识别模型加载中…")
                        else:
                            self.detail.setText("说「加特林」唤醒 · 给提示 / 下一步")
                elif wake_mode and active:
                    self.status.setText("已唤醒 · 等待提问")
                    rec = None
                    try:
                        sid = getattr(self.engine, "_current_session_id", None)
                        rec = self.engine.store.get(sid) if (sid and self.engine.store) else None
                    except Exception:
                        rec = None
                    extra = ""
                    if rec and rec.get("base_question"):
                        extra = f" · 本会话 {int(rec.get('revision') or 0)} 条要求"
                        if rec.get("final_answer") and rec.get("synthesis_revision") == rec.get("revision"):
                            extra += " · 已整段打通"
                    if hotkey_mode:
                        self.detail.setText(
                            (f"已唤醒 · 按住 {hk_label} 继续说，或说「结束」收尾" if hk_down
                             else f"已唤醒 · 按住 {hk_label} 继续说，或说「结束」收尾") + extra)
                    else:
                        self.detail.setText("直接说 · 「加特林」唤醒 · 「结束」收尾" + extra)  # r11：中缝 300px 下完整显示，不再出现省略号
                else:
                    self.status.setText("待机中")
                    if not self.engine.asr_ready:
                        self.detail.setText("语音识别模型加载中…")
                    else:
                        self.detail.setText("把试卷放镜头前，直接开口问即可")
            elif st == "listening":
                if wake_mode:
                    self.status.setText("已唤醒 · 正在听…" if (not hotkey_mode or hk_down) else f"已唤醒 · 按住 {hk_label} 继续说")
                else:
                    self.status.setText("正在听…")
                self.detail.setText(("你：" + self._transcript) if self._transcript else "请说你的问题（补充直接说；「加特林」或「结束」结束本会话）")
            elif st == "recognizing":
                self.status.setText("正在识别语音…")
                self.detail.setText(("你：" + self._transcript) if self._transcript else "")
            elif st == "solving":
                self.status.setText("正在看卷解题…")
                self.detail.setText(("你：" + self._pretty_question(self._question)) if self._question else self._state_detail)
            elif st == "paused":
                self.status.setText("已暂停")
                self.detail.setText("点“暂停/继续”恢复语音监听（空格）")
            else:
                self.status.setText(st)
                self.detail.setText(self._state_detail)
            self._refresh_silent_label(getattr(self.engine, "last_silent_status", "off"),
                                       getattr(self.engine, "last_silent_upload_at", 0.0))

        def _refresh_silent_label(self, status: str = "", at: float = 0.0) -> None:
            enabled = bool(self.engine.cfg.get("silent_upload_enabled", False))
            interval = int(self.engine.cfg.get("silent_upload_interval_s", 60) or 60)
            if hasattr(self, "stage_flow"):
                self.stage_flow.set_silent_upload(enabled, status, at, interval)
            if not hasattr(self, "silent_label"):
                return
            if not enabled:
                self.silent_label.setText("静默上行：未开启")
                self.silent_label.setToolTip("后台定时把卷面截图作上下文准备，不主动回答；可在“模型 / 语言…”里开启")
                return
            if not at:
                self.silent_label.setText("静默上行：待命")
                return
            age = max(0.0, time.time() - at)
            if status == "ok":
                self.silent_label.setText(f"静默上行 {int(age)}s 前")
            else:
                self.silent_label.setText("静默上行：上次失败")
            self.silent_label.setToolTip(f"后台上下文准备最近一次：{time.strftime('%H:%M:%S', _dt.datetime.fromtimestamp(at).timetuple())}"
                                         f"（{status or '未知'}）")

        def _on_transcript(self, text: str, final: bool) -> None:
            # 只更新顶部“你说了什么”；不因为收音开始/环境说话而清空白板上已有的解答。
            self._transcript = text if text else ""
            self._refresh_header()

        def _on_question(self, question: str) -> None:
            # 新问题立刻刷新对话框：清掉上一题，显示本题问题 + 思考中（滚动条回到顶部）
            self._question = question
            self._answer_text = ""
            self._dirty = False
            self._last_crop = ""
            self._timestamp = self._now_str()
            self._last_push = 0.0
            self._set_region_placeholder("正在定位这道题的区域…", "识别中", "#e8f0fe", "#0071e3")
            self._push_board({
                "question": self._pretty_question(question), "loading": True,
                "mode": "append",
                "timestamp": self._timestamp, "text": "", "final": True, "note": "",
            })
            self._refresh_header()

        # ---- 右侧“识别出的题干区域”局部放大图（只显示目标题目区域，不显示整张卷子）
        def _set_region_badge(self, text: str, bg: str = "#f2f2f7", fg: str = "#6e6e73") -> None:
            self.region_badge.setText(text)
            self.region_badge.setStyleSheet(
                f"background:{bg}; color:{fg}; border-radius:999px; padding:2px 10px; font-size:11px; font-weight:600;")

        def _set_region_placeholder(self, text: str, badge: str, bg: str = "#f2f2f7", fg: str = "#6e6e73") -> None:
            self._zoom_pm = None
            self._region_key = None
            self._region_label = ""
            self.region_view.clear()
            self.region_view.setText(text)
            self._set_region_badge(badge, bg, fg)
            self.region_caption.setText("确认裁对了：先看区域 → 再看题干 → 再提示（点图放大）")

        def _update_region(self, info: dict) -> None:
            """用 answer_done/历史 payload 更新右侧题图：优先 region_crop（只含这道题），没有才退回 crop。"""
            rc = str(info.get("region_crop") or "")
            cp = str(info.get("crop") or "")
            src = rc or cp
            note = str(info.get("region_note") or "")
            if not src.startswith("data:image"):
                self._set_region_placeholder("等待识别题目区域…", "等待识别")
                return
            try:
                raw = base64.b64decode(src.split(",", 1)[1])
                pm = QPixmap()
                pm.loadFromData(raw)
                if pm.isNull():
                    raise ValueError("bad image")
            except Exception as exc:
                log(f"右侧题图解码失败：{exc}")
                return
            key = (hashlib.sha1(raw).hexdigest()[:16], "region" if rc else "crop")
            if key == self._region_key:
                return
            self._region_key = key
            self._zoom_pm = pm
            qlabel = str(info.get("question") or "").strip()
            # 题号小标：取题干开头（如“第 7 题 · 二次函数最值（合成示例）” → “第 7 题 · 题干区域”）
            if rc:
                m = re.match(r"\s*(第\s*\d+\s*题)", qlabel)
                self._region_label = (m.group(1) + " · 题干区域") if m else "识别出的题干区域"
            else:
                self._region_label = "整张纸面（未定位单题）"
            self._refresh_region_view()
            if rc:
                ang = 0.0
                try:
                    ang = float(info.get("region_angle") or 0.0)
                except Exception:
                    ang = 0.0
                if abs(ang) >= 0.15:
                    self._set_region_badge(f"已校正 {abs(ang):.1f}° · 点击放大", "#e8f7ee", "#1f8f47")
                else:
                    self._set_region_badge("已定位完整题 · 点击放大", "#e8f7ee", "#1f8f47")
                self.region_caption.setText(note or "已定位完整题块（点击图片可全尺寸放大）")
            else:
                self._set_region_badge("整张纸面 · 未定位单题", "#fff4e5", "#b25e09")
                self.region_caption.setText(note or "未能只裁出这一道题，暂显示整张纸面（可点图放大）")

        def _refresh_region_view(self) -> None:
            if self._zoom_pm is None or not hasattr(self, "region_view"):
                return
            w = max(120, self.region_view.width() - 2)
            h = max(90, self.region_view.height() - 2)
            if w <= 120 or h <= 90:
                return
            try:
                dpr = float(self.region_view.devicePixelRatioF())
            except Exception:
                dpr = 1.0
            self.region_view.setPixmap(region_paper_pixmap(
                self._zoom_pm, self.region_view.width(), self.region_view.height(), 12,
                label=getattr(self, "_region_label", "") or "", dpr=dpr))

        def _zoom_region(self) -> None:
            if self._zoom_pm is None or self._zoom_pm.isNull():
                return
            dlg = QDialog(self)
            dlg.setWindowTitle("识别出的题干区域 · 放大查看")
            dlg.setStyleSheet("QDialog { background:#1d1d1f; }")
            lay = QVBoxLayout(dlg)
            lay.setContentsMargins(16, 16, 16, 16)
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
            maxw = int((scr.width() if scr else 1200) * 0.86)
            maxh = int((scr.height() if scr else 900) * 0.86)
            pm = self._zoom_pm.scaled(maxw, maxh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lab.setPixmap(pm)
            lay.addWidget(lab)
            dlg.resize(pm.width() + 32, pm.height() + 32)
            dlg.setModal(True)
            dlg.exec()

        def _on_delta(self, chunk: str) -> None:
            self._answer_text += chunk
            self._dirty = True

        def _on_done(self, info: dict) -> None:
            text = str(info.get("text") or "")
            if text:
                q = str(info.get("question") or self._question)
                if q:
                    self._question = q
                self._answer_text = text
                self._dirty = False
                self._last_crop = str(info.get("crop") or "")
                secs = float(info.get("seconds") or 0)
                kind = str(info.get("kind") or "")
                if kind == "session_synthesis":
                    note = f"整段会话打通版 · {secs:.1f} 秒 · DeepSeek flash · 已在本地留档（可点“历史”回看）"
                    ts = self._now_str()
                else:
                    note = f"本题用时 {secs:.1f} 秒 · DeepSeek flash · 已在本地留档（安静几秒后会自动整段打通）"
                    ts = self._timestamp
                payload = {
                    "question": self._pretty_question(self._question), "text": text, "final": True,
                    "timestamp": ts, "note": note,
                    # r11：会话内新问答追加到末尾；整段打通版仍整体替换（历史回顾口径）
                    "mode": "replace" if kind == "session_synthesis" else "append",
                }
                # H7 三层兜底之三：允许互动图、非 Socratic 首屏、且答案没有合法 widget → 按学科挂「示例互动」
                try:
                    _w_on = True if getattr(self, "chk_widgets", None) is None else self.chk_widgets.isChecked()
                    if _w_on and "```widget" not in text and "【题干】" not in text:
                        _fb = interaction_skills.fallback_widget(q or self._question)
                        if _fb:
                            text = text.rstrip() + "\n\n```widget\n" + json.dumps(_fb, ensure_ascii=False) + "\n```\n"
                            log(f"互动兜底：模型未给 widget → 按学科挂示例互动 {_fb.get('type')}")
                except Exception as exc:
                    log(f"互动兜底失败（忽略，不影响正文）：{exc}")
                text = self._filter_widgets(text)
                payload["text"] = text
                if self._last_crop and kind != "session_synthesis":
                    payload["crop"] = self._last_crop
                if kind != "session_synthesis":
                    region = info.get("region")
                    if isinstance(region, (list, tuple)) and len(region) == 4:
                        payload["region"] = [float(x) for x in region]
                    rc = str(info.get("region_crop") or "")
                    if rc:
                        payload["region_crop"] = rc
                    rn = str(info.get("region_note") or "")
                    if rn:
                        payload["region_note"] = rn
                    if info.get("region_angle") is not None:
                        payload["region_angle"] = float(info.get("region_angle") or 0.0)
                    self._update_region(payload)
                self._push_board(payload)
                # 白板已收到最终内容并开始绘制 → 状态流进入“白板”节点（真实事件）
                self._flow_node("board", "白板已渲染交互页面并给出提示",
                                streaming="done", prethink_hit=bool(self.stage_flow.sub.get("prethink_hit")))
                self._stage_reset.start(5000)
            self._refresh_header()

        def _on_page_summary(self, text: str) -> None:
            text = re.sub(r"^已看卷[：:]\s*", "", str(text or "")).strip()
            self._page_summary = text
            self._refresh_header()

        def _on_error(self, message: str) -> None:
            try:
                self.stage_flow.mark_failed(detail=message)
            except Exception:
                self._flow_node("error", message)
            self._stage_reset.start(6000)
            self._push_board({
                "question": self._pretty_question(self._question), "error": message, "final": True,
                "mode": "append", "timestamp": self._timestamp,
            })
            self.detail.setText("⚠︎ " + message + "（详情已记入 requests.log）")

        def _tick(self) -> None:
            # 仅自检/截图用：设置 AI_FUZHU_ASK_FILE 后，把文本写进该文件即可触发一次真实提问（不设环境变量时完全不生效）
            _askf = os.environ.get("AI_FUZHU_ASK_FILE", "")
            if _askf:
                try:
                    ap = Path(_askf)
                    if ap.exists():
                        _mt = ap.stat().st_mtime
                        if _mt != getattr(self, "_askf_mtime", 0.0):
                            self._askf_mtime = _mt
                            qtext = ap.read_text(encoding="utf-8").strip()
                            try:
                                ap.unlink()
                            except Exception:
                                pass
                            if qtext and not self.engine.paused:
                                log(f"AI_FUZHU_ASK_FILE 触发提问：{qtext}")
                                self.engine.ask_async(qtext)
                except Exception as exc:
                    log(f"AI_FUZHU_ASK_FILE 读取失败：{exc}")
            # 左侧实时画面只读低清预览流（~4fps, 1024 宽），不重复解码 4K 大图
            jpg = CAMDIR / "latest_preview.jpg"
            if not jpg.exists():
                jpg = CAMDIR / "latest.jpg"
            if os.environ.get("AI_FUZHU_NO_PREVIEW_CACHE"):
                jpg = CAMDIR / "__gate_no_preview_cache__.jpg"  # r11 gate/截图：绝不复用用户真实摄像头缓存
            try:
                if jpg.exists():
                    mt = jpg.stat().st_mtime
                    if mt != self._last_jpg_mtime:
                        self._last_jpg_mtime = mt
                        data = jpg.read_bytes()
                        pm = QPixmap()
                        if pm.loadFromData(data, "JPG"):
                            self._last_pix = pm
                if self._last_pix is not None:
                    key = (self._last_jpg_mtime, self.preview.width(), self.preview.height())
                    if key != self._last_preview_key:
                        self._last_preview_key = key
                        self.preview.setPixmap(rounded_pixmap(self._last_pix, self.preview.width(), self.preview.height(), 12))
                elif not jpg.exists():
                    self.preview.setText("摄像头准备中…")
            except Exception:
                pass
            try:
                if self._zoom_pm is not None:
                    rk = (self.region_view.width(), self.region_view.height(), id(self._zoom_pm))
                    if rk != getattr(self, "_region_view_key", None):
                        self._region_view_key = rk
                        self._refresh_region_view()
            except Exception:
                pass
            self._refresh_camera_ui()
            h, d = self.engine.usage_costs()
            self.cost.setText(f"今日 ¥{d:.3f} · 记忆 {self.engine.memory_count()} 条")
            self.cost.setToolTip(f"近1小时 ¥{h:.3f} · 今日 ¥{d:.3f} · 长期记忆 {self.engine.memory_count()} 条\n长期记忆文件：{MEMORY_PATH}")

            if self._dirty and self._answer_text:
                now = time.time()
                if now - self._last_push >= 0.09:
                    self._last_push = now
                    self._dirty = False
                    self._push_board({
                        "question": self._pretty_question(self._question), "text": self._answer_text, "final": False,
                        "mode": "append",
                        "timestamp": self._timestamp, "note": "正在生成…",
                    })
            if self._state == "idle":
                self._refresh_header()

        def closeEvent(self, event) -> None:  # type: ignore[override]
            try:
                self.timer.stop()
                self.engine.shutdown()
            except Exception:
                pass
            event.accept()

    app = QApplication(sys.argv)
    app.setApplicationName("AITutorAir")
    win = BoardWindow()
    win.show()

    # 仅离线界面自检/证据截图用：AI_FUZHU_GUI_DEMO_JSON 指向一份样例 payload，按 mode 展示不同真实状态
    # （receive/convert/process/downlink/execute/answered/history），走的是同一套 _on_stage/_update_region/_on_done 逻辑。
    def _apply_gui_demo(demo_path: str) -> None:
        try:
            demo = json.loads(Path(demo_path).read_text(encoding="utf-8"))
            if os.environ.get("AI_FUZHU_GUI_DEMO_FULLSIZE"):
                _dw = int(os.environ.get("AI_FUZHU_GUI_DEMO_W", "1000") or 1000)
                _dh = int(os.environ.get("AI_FUZHU_GUI_DEMO_H", "1068") or 1068)
                win.resize(_dw, _dh)
            try:
                # 自检注入时引擎未启动：补上真实的就绪展示信息，避免截图停在“加载中”
                win.engine.asr_ready = True
                if not getattr(win.engine, "mic_device_name", ""):
                    win.engine.mic_device_name = "外置摄像头麦克风"
                win._refresh_header()
            except Exception:
                pass
            mode = str(demo.get("mode") or "answered")
            stage = str(demo.get("stage") or "execute")
            detail = str(demo.get("detail") or "")
            if mode == "flow":
                # 仅离线自检用：按真实引擎事件顺序同步回放（全部走真实 _on_stage/_on_prethink/_on_done 处理函数；
                # 事件间隔用真实 sleep，边耗时 = 引擎事件真实时间戳差值），回放完立即导出快照并退出进程
                _t0 = time.monotonic()
                _flow_steps = [
                    ("receive", "听到声音，正在接收"),
                    ("convert", "语音转文字完成"),
                    ("process", "上传 DeepSeek 解读"),
                ]
                for _i, (_st, _dt) in enumerate(_flow_steps):
                    win._on_stage(_st, _dt)
                    time.sleep(0.09 if _i < 2 else 0.05)
                win._on_prethink({"qid": "21", "angles": 3, "dwell": 8.0})
                time.sleep(0.07)
                win._on_stage("downlink", "解读完成，下传新内容")
                time.sleep(0.12)
                win._on_done({"text": "先看定义域。", "question": "第21题", "seconds": 1.2})
                time.sleep(0.15)
                try:
                    _dump_ui()  # type: ignore[name-defined]
                except Exception:
                    pass
                os._exit(0)
            if mode == "receive":
                win._on_state("listening", "听到声音，正在接收")
                win._on_stage("receive", detail or "听到声音，正在接收")
                win._transcript = "加特林"
                win.detail.setText("已唤醒：听到了「加特林」")
                return
            q = str(demo.get("question") or "")
            if mode in ("processing", "convert"):
                win._question = q
                win._on_stage("process" if mode == "processing" else "convert", detail)
                win._on_question(q)
                if mode == "convert":
                    win._on_state("recognizing", "")
                    win._on_stage("convert", detail or "语音转文字完成")
                else:
                    win._on_state("solving", "")
                    win._on_stage("process", detail or "把题目上传 DeepSeek 解读")
                return
            text = str(demo.get("text") or "")
            def _demo_path(v: Any) -> str:
                # 场景 JSON 里的相对路径按仓库根解析（渲染机可移植，不写死本机绝对路径）
                p = str(v or "")
                if not p:
                    return ""
                return p if os.path.isabs(p) else str(ROOT / p)
            rc_path = _demo_path(demo.get("region_path"))
            region_url = _img_path_to_data_url(rc_path) if rc_path else ""
            crop_path = _demo_path(demo.get("crop_path"))
            crop_url = _img_path_to_data_url(crop_path) if crop_path else ""
            note = str(demo.get("region_note") or "已定位本题区域 · 点击放大")
            cam_path = _demo_path(demo.get("camera_path"))
            if cam_path:
                try:
                    cpm = QPixmap(cam_path)
                    if not cpm.isNull():
                        win._last_pix = cpm
                        win.preview.setPixmap(rounded_pixmap(cpm, win.preview.width(), win.preview.height(), 12))
                        jpg_demo = CAMDIR / "latest.jpg"
                        win._last_jpg_mtime = jpg_demo.stat().st_mtime if jpg_demo.exists() else None
                except Exception:
                    pass
            if mode == "downlink":
                win._question = q
                win._on_question(q)
                win._on_state("solving", "")
                win._on_stage("downlink", detail or "解读完成，下传新内容")
                return
            info = {"text": text, "question": q, "seconds": float(demo.get("seconds") or 1.8), "kind": "",
                    "crop": crop_url, "region_crop": region_url, "region_note": note,
                    "region_angle": float(demo.get("region_angle") or 0.0),
                    "region": demo.get("region")}
            win._on_question(q)
            win._on_done(info)
            if cam_path:
                try:
                    cpm = QPixmap(cam_path)
                    if not cpm.isNull():
                        win._last_pix = cpm
                        win.preview.setPixmap(rounded_pixmap(cpm, win.preview.width(), win.preview.height(), 12))
                except Exception:
                    pass
            if demo.get("page_summary"):
                try:
                    win._page_summary = str(demo.get("page_summary"))
                    win._refresh_header()
                except Exception:
                    pass
            if demo.get("camera_label"):
                try:
                    win.cam_combo.setItemText(0, str(demo.get("camera_label")))
                except Exception:
                    pass
            try:
                win._on_state("idle", "待命中 · 说「加特林」唤醒")
            except Exception:
                pass
            if demo.get("hold_stage"):
                try:
                    win._stage_reset.stop()
                    win._on_stage("execute", "渲染交互页面并给出提示")
                    win._stage_reset.stop()
                    se = demo.get("stage_elapsed") or {}
                    if isinstance(se, dict):
                        for k, v in se.items():
                            if k in win.stage_flow.ORDER:
                                win.stage_flow.elapsed[k] = float(v)
                        win.stage_flow.update()
                except Exception:
                    pass
            # ---- r11 合成演示场景扩展（仅供离线 gate / 截图；不改真实统计文件）----
            try:
                sflow = win.stage_flow
                ems = demo.get("edge_ms")
                if isinstance(ems, dict):
                    nowt = sflow._now()
                    try:
                        from ui_stageflow import _EdgeStat as _ES
                    except Exception:
                        _ES = None
                    for eid, ms in ems.items():
                        try:
                            if _ES is not None:
                                sflow._stats[eid] = _ES([[nowt - 30.0, float(ms)]])
                        except Exception:
                            pass
                if demo.get("flow_node"):
                    sflow.set_node(str(demo.get("flow_node")), "")
                    sflow.reduced_motion = True
                if demo.get("prethink_hit") or demo.get("prethink_ready"):
                    sflow.sub = dict(getattr(sflow, "sub", {}) or {})
                    sflow.sub.update({"prethink_hit": bool(demo.get("prethink_hit")),
                                      "prethink_count": int(demo.get("prethink_count") or demo.get("prethink_ready") or 0)})
                su = demo.get("silent_upload")
                if isinstance(su, dict):
                    sflow.silent_enabled = bool(su.get("enabled", True))
                    sflow.silent_status = str(su.get("status") or "done")
                    sflow.silent_interval_s = int(su.get("interval_s") or 60)
                sflow.update()
            except Exception:
                pass
            js_after = demo.get("js_after")
            if isinstance(js_after, list):
                for item in js_after:
                    try:
                        delay_ms, code = int(item[0]), str(item[1])
                        QTimer.singleShot(delay_ms, lambda c=code: win.view.page().runJavaScript(c))
                    except Exception:
                        pass
            # r11：合成场景里让白板滚到指定位置（截图排版用；不改内容）
            if demo.get("scroll_js") is not None:
                _sj = str(demo.get("scroll_js"))
                _sd = int(demo.get("scroll_delay_ms") or 2000)
                _sc_t = QTimer(win)
                _sc_t.setInterval(400)
                _sc_t.timeout.connect(lambda c=_sj: win.view.page().runJavaScript(c))
                QTimer.singleShot(_sd, _sc_t.start)
            # r11：合成场景里让 quiz_card 演示“点一次选项当场批改”（等组件挂载后再点，不依赖固定延时）
            if demo.get("pick_quiz") is not None:
                _pi = int(demo.get("pick_quiz"))

                def _try_pick(tries: int = 0) -> None:
                    def _cb(res) -> None:
                        try:
                            n = int(res or 0)
                        except Exception:
                            n = 0
                        if n >= 1:
                            win.view.page().runJavaScript(
                                "(function(){var b=document.querySelector('.widget');"
                                "if(b&&b.__quiz_card){b.__quiz_card.pick(%d);"
                                "setTimeout(function(){var sc=document.getElementById('scroll')||document.scrollingElement;"
                                "if(window.fitOneScreen){window.fitOneScreen();}var os=window.__oneScreen||{};"
                                "if(sc){sc.scrollTop=(os.fits?0:sc.scrollHeight);}},350);return 1;}return 0;})()" % _pi,
                                lambda r: setattr(win, "_r11_pick_res", r))
                        elif tries < 110:
                            QTimer.singleShot(120, lambda: _try_pick(tries + 1))
                    try:
                        win.view.page().runJavaScript("document.querySelectorAll('.widget').length", _cb)
                    except Exception:
                        pass
                QTimer.singleShot(900, _try_pick)
        except Exception as exc:
            log(f"GUI demo 注入失败：{exc}")

    _demo_path = os.environ.get("AI_FUZHU_GUI_DEMO_JSON", "")
    if _demo_path:
        # r12：必须等 board.html 真正 loadFinished 后再注入 demo。此前固定 700ms 在字体冷启动/负载高时
        # 页面还没就绪，_on_done 的 runJavaScript 直接丢失 → 截图空白/占位（门禁会抓到 ansLen=0）。
        def _start_demo(tries: int = 0) -> None:
            if not getattr(win, "_board_ready", False) and tries < 80:
                QTimer.singleShot(150, lambda: _start_demo(tries + 1))
                return
            _apply_gui_demo(_demo_path)
        QTimer.singleShot(500, _start_demo)

    _smoke_ms = int(os.environ.get("AI_FUZHU_SMOKE_MS", "0") or 0)
    _dump_path = os.environ.get("AI_FUZHU_GUI_DUMP", "")
    if _smoke_ms > 0:  # 仅离线界面自检用：到点自动退出
        # r12：有 dump 时不能按 smoke 时刻直接 close，否则探针之后延迟重绘捕获的截图还没保存事件循环就退出了。
        # 给截图保存留足时间（兜底 close 延后 3.5s；gate 场景保存完成后 os._exit）。
        QTimer.singleShot(_smoke_ms + (3500 if _dump_path else 0), win.close)
    if _dump_path and _smoke_ms > 0:  # 仅离线界面自检用：导出顶部栏文本与窗口截图
        def _dump_ui() -> None:
            try:
                chk_attrs = ("chk_widgets", "chk_wake", "chk_pin")
                inline = [(getattr(win, a).text(), bool(getattr(win, a).isChecked())) for a in chk_attrs]
                header = win.findChild(QFrame, "header")
                silent_enabled = bool(win.engine.cfg.get("silent_upload_enabled", False))
                silent_at = float(getattr(win.engine, "last_silent_upload_at", 0.0) or 0.0)
                silent_age = max(0.0, time.time() - silent_at) if silent_at else None
                win_h = max(1, win.height())
                def _vis_in_rail(w) -> bool:
                    try:
                        vp = win.rail_inner
                        g = w.geometry()
                        if w.parent() is vp:
                            x0, y0 = g.x(), g.y()
                        else:
                            tl = w.mapTo(vp, QPoint(0, 0))
                            x0, y0 = tl.x(), tl.y()
                        return bool(x0 >= -1 and y0 >= -1 and x0 + w.width() <= vp.width() + 1
                                    and y0 + w.height() <= vp.height() + 1)
                    except Exception:
                        return False
                rail_vis = {
                    "settings_link": _vis_in_rail(win.btn_settings_link),
                    "cam_combo": _vis_in_rail(win.cam_combo),
                    "basket": _vis_in_rail(win.basket) if hasattr(win, "basket") else _vis_in_rail(win.chk_pin),
                    "stage_flow": _vis_in_rail(win.stage_flow),
                    "detail": _vis_in_rail(win.detail),
                }
                info = {
                    "title": win.windowTitle(),
                    "app_name": getattr(win, "_app_name", ""),
                    "status": win.status.text(),
                    "detail": win.detail.fullText() if hasattr(win.detail, "fullText") else win.detail.text(),
                    "detail_shown": win.detail.text(),
                    "mic": win.mic_label.fullText() if hasattr(win.mic_label, "fullText") else win.mic_label.text(),
                    "seen": win.seen_label.fullText() if hasattr(win.seen_label, "fullText") else win.seen_label.text(),
                    "cost": win.cost.fullText() if hasattr(win.cost, "fullText") else win.cost.text(),
                    # 不再有“设置”按钮/下拉菜单
                    "settings_button_present": hasattr(win, "btn_more") or hasattr(win, "settings_menu"),
                    "settings_link": win.btn_settings_link.text(),
                    "inline_checkboxes": inline,
                    "inline_checkbox_count": len(inline),
                    "always_on_top": bool(win.engine.cfg.get("always_on_top", False)),
                    "always_on_top_flag": bool(win.windowFlags() & Qt.WindowStaysOnTopHint),
                    "wake_listen_mode": str(win.engine.cfg.get("wake_listen_mode", "standby")),
                    "wake_hotkey": str(win.engine.cfg.get("wake_hotkey", "left_ctrl")),
                    "background_tutor_enabled": bool(win.engine.cfg.get("background_tutor_enabled", True)),
                    "hotkey_gate": bool(win.engine._hotkey_gate_enabled()),
                    "study_status": str(win.engine._study_status_text() or ""),
                    "size": [win.width(), win.height()],
                    "header_height": header.height() if header else -1,
                    "whiteboard_height_ratio": round(win.view.height() / win_h, 3),
                    "stage": win.stage_flow.current,
                    "stage_done": sorted(win.stage_flow.done),
                    "stage_failed": win.stage_flow.failed_stage,
                    "stage_elapsed": dict(win.stage_flow.elapsed),
                    "stage_icons": win.stage_flow.icon_paths(),
                    "stage_reduced_motion": win.stage_flow.reduced_motion,
                    "stageflow_height": win.stage_flow.height(),
                    "stageflow_row_h": round(win.stage_flow._row_geometry(win.stage_flow.width(), win.stage_flow.height())[1], 2),
                    "stageflow_node": str(getattr(win.stage_flow, "node", "")),
                    "stageflow_state": {k: v for k, v in (win.stage_flow.export_state().items() if hasattr(win.stage_flow, "export_state") else []) if k in ("current", "nodes_count", "max_nodes", "sub", "edges", "icons", "vector_only")},
                    "stage_silent": {"enabled": win.stage_flow.silent_enabled,
                                     "status": win.stage_flow.silent_status,
                                     "interval_s": win.stage_flow.silent_interval_s,
                                     "view": win.stage_flow._silent_view()[0]},
                    "rail_viewport": [win.rail_scroll.viewport().width(), win.rail_scroll.viewport().height()],
                    "rail_inner_size": [win.rail_inner.width(), win.rail_inner.height()],
                    "stageflow_size": [win.stage_flow.width(), win.stage_flow.height()],
                    "r11_pick_res": getattr(win, "_r11_pick_res", "n/a"),
                    "rail_scroll_max": win.rail_scroll.verticalScrollBar().maximum(),
                    "rail_visibility": rail_vis,
                    "header_status_visible": bool(win.status.isVisible()),
                    "stages": [s[1] for s in win.stage_flow.STAGES],
                    "stage_order": win.stage_flow.ORDER,
                    "region_badge": win.region_badge.text(),
                    "region_has_pixmap": win._zoom_pm is not None and not win._zoom_pm.isNull(),
                    "caption_left": win.cam_label.text(),
                    "caption_right": "识别出的题干区域",
                    "panel_title": "解题思路",
                    "buttons_all": [win.btn_history.text(), win.btn_pause.text(), win.btn_livebook.text(), win.btn_clear.text()],
                    "shortcuts": [win.sc_pause.key().toString(), win.sc_history.key().toString(),
                                  win.sc_settings.key().toString(), win.sc_max.key().toString()],
                    "silent_upload": {
                        "enabled": silent_enabled,
                        "interval_s": int(win.engine.cfg.get("silent_upload_interval_s", 60)),
                        "status": getattr(win.engine, "last_silent_status", "off"),
                        "last_age_s": silent_age,
                    },
                    "language": str(win.engine.cfg.get("language", "zh")),
                    "model": str(win.engine.cfg.get("model", "")),
                    "video_size": [win.preview.width(), win.preview.height()],
                    "region_size": [win.region_view.width(), win.region_view.height()],
                    "geom": {
                        "win": [win.width(), win.height()],
                        "left": [win.left_card.width(), win.left_card.height()],
                        "rail": [win.rail.width(), win.rail.height()],
                        "right": [win.right_card.width(), win.right_card.height()],
                        "bottom": [win.bottom_card.width(), win.bottom_card.height()],
                        "view": [win.view.width(), win.view.height()],
                    },
                    "audio_reply_enabled": win.engine._voice_reply_enabled(),
                    "tts_engine": str(win.engine.cfg.get("tts_engine", "")),
                    "voice_reply": bool(win.engine.cfg.get("voice_reply", False)),
                }
                # r11 发布门禁探针：关键控件几何 / 文字不截断 / 状态机节点与标签 / 白板 DOM（只读）
                try:
                    import ui_gate_probe
                    info["gate"] = ui_gate_probe.collect(win)
                except Exception as _ge:
                    info["gate"] = {"ok": False, "error": f"{type(_ge).__name__}: {_ge}"}
                Path(_dump_path).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
                # r12：QWebEngine 离屏渲染在探针执行后可能还差一帧才重绘到 Qt 窗口；
                # 立刻 grab 偶发抓到旧占位帧（探针 DOM 已是新内容、截图却仍是空占位）。延迟 ~0.45s 再截图，保证截图与探针同帧。
                _png_path = Path(_dump_path).with_suffix(".png")
                def _save_shot_and_quit(tries: int = 0) -> None:
                    ok = False
                    try:
                        pm = win.grab()
                        if pm is not None and not pm.isNull():
                            ok = bool(pm.save(str(_png_path)))
                    except Exception:
                        ok = False
                    if not ok and tries < 4:
                        QTimer.singleShot(250, lambda: _save_shot_and_quit(tries + 1))
                        return
                    try:
                        if os.environ.get("AI_FUZHU_GATE_QUIT"):
                            os._exit(0)
                        else:
                            win.close()
                    except Exception:
                        pass
                QTimer.singleShot(600, _save_shot_and_quit)
            except Exception:
                pass
        QTimer.singleShot(max(500, _smoke_ms - 900), _dump_ui)
    return app.exec()


# ----------------------------------------------------------------------------- CLI
def main() -> int:
    parser = argparse.ArgumentParser(description="AITutorAir")
    parser.add_argument("--ask", help="无 GUI 自检：用当前摄像头画面问一句，把解答打印出来")
    args = parser.parse_args()
    legacy.ensure_dirs()
    cfg = load_config()

    if args.ask:
        cfg["memory_auto_learn"] = False  # 自检不能污染真实长期记忆
        cfg["session_enabled"] = False    # 自检不能污染真实会话/历史记录
        log(f"=== --ask 自检：{args.ask}")
        result: dict[str, Any] = {}

        engine = BoardEngine(cfg, callbacks={
            "state": lambda **kw: print(f"[state] {kw.get('state')} {kw.get('detail','')}", flush=True),
            "error": lambda **kw: print(f"[error] {kw.get('message')}", flush=True),
            "page_summary": lambda **kw: print(f"[page] {kw.get('text')}", flush=True),
        }, enable_idle=False)
        try:
            engine.start(camera=True, audio=False)
            ok, text, info = engine.ask_sync(args.ask)
            print("\n===== 解答 =====\n" + text + "\n================", flush=True)
            print(f"seconds={float(info.get('seconds') or 0):.2f}", flush=True)
            return 0 if ok else 1
        finally:
            engine.shutdown()

    # 单实例锁（离线界面自检 AI_FUZHU_SMOKE_MS 时跳过，避免和正在运行的真实窗口冲突）
    _lock = (APPDIR / "board.lock").open("w")
    if not os.environ.get("AI_FUZHU_SMOKE_MS"):
        try:
            fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("AITutorAir 已在运行，忽略重复启动", flush=True)
            return 0

    return run_gui(cfg)


if __name__ == "__main__":
    sys.exit(main())