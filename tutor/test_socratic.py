#!/usr/bin/env python3
"""离线自检：循循善诱技能包加载、学科路由、提示注入、多轮历史、答案防泄漏、口播与名称。"""
from __future__ import annotations
import json, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
import board, socratic
board.log = lambda *a, **k: None
from session_store import SessionStore

ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond: ok = False

# A) 技能包落地与完整加载
st = socratic.stats()
check(all(v["exists"] and v["chars"] > 1000 for v in st.values()), f"三个学科 SKILL.md 已落到 skills/tutor-skills-v1：{ {k:v['exists'] for k,v in st.items()} }")
q_math = "第17题：已知函数 f(x)=x^3-3x，求过点(-1,-1)的切线方程，我不会"
block, meta = socratic.prompt_block(q_math, board.DEFAULT_CONFIG)
check(meta.get("socratic") == "math", "数学题路由到 tutor-math-socratic")
check(meta.get("socratic_card") == "math-func-deriv.md", f"函数导数题自动带上对应解题卡（实际 {meta.get('socratic_card')}）")
for needle in ["高中数学 · 启发式辅导", "先看清卡点", "一次只给一层提示", "学生说“不会/直接告诉我”时降一档", "不要输出 K/L 编号", "本轮必须执行的「循循善诱」输出契约"]:
    check(needle in block, f"精简注入内容包含关键规则：{needle}")
check("函数与导数 · 门禁卡" in block, "数学解题卡（老师内部参考）已注入")
check(len(block) < 5500, f"默认只注入精简方法+解题卡+契约，控制 token（{len(block)} 字）")
check("只输出【诊断】" not in block and "三行" not in socratic.build_user_text(q_math, "", q_math),
      "系统与用户提示均不再要求旧三行/K 编号")
# 需要完整技能时仍可打开开关，兼容旧能力
cfg_full = dict(board.DEFAULT_CONFIG); cfg_full["socratic_full_skill"] = True
blk_full, _ = socratic.prompt_block(q_math, cfg_full)
check(len(blk_full) > 12000 and "出口前自检" in blk_full, "socratic_full_skill=true 时仍可注入完整技能正文")

# B) 学科路由
cases = [
    ("我不会，给我讲讲思路", "math", "无学科词的数学题默认按数学 Socratic"),
    ("这道题怎么讲？", "math", "泛问句默认数学"),
    ("匀变速直线运动加速度怎么求", "physics", "物理题路由 physics"),
    ("5.6 g 铁和足量盐酸反应生成多少 mol 氢气", "chemistry", "化学题路由 chemistry（不被数学方程抢走）"),
    ("帮我翻译这句英语", None, "英语不套理科 Socratic"),
    ("语文文言文断句怎么做", None, "语文不套理科 Socratic"),
]
for q, want, label in cases:
    got = socratic.resolve_subject(q, board.DEFAULT_CONFIG)
    check(got == want, f"{label}：{q!r} -> {got}")
check(socratic.resolve_subject("我不会", board.DEFAULT_CONFIG, base_question="帮我翻译这句英语") is None,
      "英语会话的后续“我不会”不会误切数学 Socratic")
check(socratic.resolve_subject("再讲讲", board.DEFAULT_CONFIG, base_question=q_math) == "math",
      "数学会话的后续短句继续沿用数学 Socratic")
blk_p, meta_p = socratic.prompt_block("受力分析这道题不会", board.DEFAULT_CONFIG)
check(meta_p.get("socratic") == "physics" and "高中物理 · 启发式辅导" in blk_p, "物理技能正文可加载")
blk_c, meta_c = socratic.prompt_block("氧化还原反应配平不会", board.DEFAULT_CONFIG)
check(meta_c.get("socratic") == "chemistry" and "高中化学 · 启发式辅导" in blk_c, "化学技能正文可加载")

# C) 输出清洗：管道 JSON / 误输出答案段 / 旧标签残留（新口径：无固定标签，正文保留）
raw_json = '```json\n{"diagnosis":"K1","level":"L1b","say":"题目写的是过点，不是在点，这两句话一样吗？","speak":"题目写的是过点，不是在点，这两句话一样吗？","expect":"thinking","next":"wait_student","pressure":0,"collapse":false}\n```'
clean = socratic.clean_for_board(raw_json)
check("题目写的是过点" in clean and "K1" not in clean and "L1b" not in clean and "【诊断】" not in clean and "```json" not in clean,
      "管道 JSON 只转成自然正文，不出现 K/L 编号或诊断")
check("【提示】" not in clean and "【停顿】" not in clean, "管道 JSON 不带【提示】【停顿】固定标签")
raw_ans = "【诊断】K2 方法不会 · L1b\n【提示 L1b】「先看题目给的对称轴条件。」\n【停顿】先写一分钟。\n### 答案\n最终答案是 3"
clean2 = socratic.clean_for_board(raw_ans)
check("最终答案是 3" not in clean2 and "### 答案" not in clean2, "即使模型失控输出 ### 答案 段也会被兜底删除，不推到白板")
check("先看题目给的对称轴条件" in clean2 and "【提示" not in clean2 and "【停顿】" not in clean2,
      "旧【提示 L1b】标签被剥成正文、停顿固定句删除，不留标签")
raw_kb = "【诊断】K2 方法不会 · L1b\n【提示 L1b】「把 $a=0$ 代进题面那个二次式，它还是二次方程吗？」\n【口播】把 a 等于零代进去，它还是二次方程吗？\n【停顿】先自己写一分钟。"
clean3 = socratic.clean_for_board(raw_kb)
check("【口播】" not in clean3 and "【停顿】" not in clean3 and "【提示】" not in clean3
      and "K2" not in clean3 and "L1b" not in clean3 and "【诊断】" not in clean3,
      "白板隐藏口播/停顿/提示标签并去掉 K/L 编号")
check("二次方程" in clean3, "旧提示正文保留为自然正文")
spoken = socratic.voice_text(raw_kb)
check("二次方程" in spoken and "等于" in spoken and "$" not in spoken, f"语音提取第一段可读引导（实际 {spoken!r}）")
spoken2 = socratic.voice_text("【诊断】K3 计算卡住 · L3\n【提示 L3】「把 $x^{2}=4$ 代入 $2x-1$ 试试。」")
check("$" not in spoken2 and "的平方" in spoken2 and "等于" in spoken2, f"无口播时把简单 LaTeX 转口语（{spoken2!r}）")

# D) 引擎消息组装：数学 Socratic + 多轮历史 + 英语保持旧模式
with tempfile.TemporaryDirectory(prefix="skydive_socratic_") as td:
    base = Path(td)
    cfg = dict(board.DEFAULT_CONFIG); cfg.update({"voice_reply": True, "kb_enabled": True, "qtypes_enabled": True,
                                                  "socratic_history_turns": 10})
    eng = board.BoardEngine(cfg, callbacks=None, enable_idle=False)
    eng.api_key = ""; eng._write_request_log = lambda rec: None  # type: ignore
    eng.store = SessionStore(base / "sessions.json", base / "sol", backfill=False)
    sid = eng.store.start_session()["id"]
    eng.store.record_user(sid, "question", q_math)
    meta1 = {}
    msgs1 = eng._build_messages(q_math, "FULLB64", "CROPB64", meta_out=meta1, session_id=sid)
    sys1 = msgs1[0]["content"]
    user1 = "\n".join(x.get("text", "") for x in msgs1[1]["content"] if x.get("type") == "text")
    check(meta1.get("socratic") == "math" and meta1.get("socratic_card") == "math-func-deriv.md", "引擎数学提问自动启用 Socratic 并选卡")
    check("高中数学 · 启发式辅导" in sys1 and "本轮必须执行的「循循善诱」输出契约" in sys1, "system prompt 已注入技能正文和输出契约")
    check("【最终提醒】当前是「循循善诱」Socratic 模式" in sys1, "system prompt 末尾有强约束提醒")
    check("### 题目 / ### 思路 / ### 启发" in sys1 and "冲突时，一律以本技能" in sys1, "旧三段/四段模式被明确覆盖")
    check("【学生刚才说】" in user1 and q_math in user1 and "补充要求" not in user1, "首轮只发送学生原题，不带旧合并话术")
    check("题型技能（本地题型库自动匹配" not in sys1, "Socratic 模式下旧的题型必讲点块不注入，避免冲突")
    # 省 token：只发纸面裁剪 / 同图追问不再发图 / 合成也不发图
    m_crop = {}
    msgs_c = eng._build_messages(q_math, "FULLB64", "CROPB64", meta_out=m_crop, session_id=sid, crop_only=True)
    imgs_c = [x for x in msgs_c[1]["content"] if x.get("type") == "image_url"]
    check(len(imgs_c) == 1 and imgs_c[0]["image_url"]["url"].endswith("CROPB64"), "只发最清晰的纸面裁剪图（不再同时发整帧+裁剪两张）")
    msgs_r = eng._build_messages("我还是不明白为什么先求导", "FULLB64", "CROPB64", meta_out={}, session_id=sid,
                                 send_images=False, reuse_note=True)
    imgs_r = [x for x in msgs_r[1]["content"] if x.get("type") == "image_url"]
    ur_txt = "\n".join(x.get("text", "") for x in msgs_r[1]["content"] if x.get("type") == "text")
    check(len(imgs_r) == 0 and "沿用本会话第一条消息里的原图" in ur_txt, "同一道题追问不再重复发图")
    msgs_syn = eng._build_messages(q_math, "FULLB64", "CROPB64", meta_out={}, session_id=sid, synthesis=True, send_images=False)
    check(not [x for x in msgs_syn[1]["content"] if x.get("type") == "image_url"], "整段打通不再发图")

    hint1 = "【诊断】K1 概念不清 · L1b\n【提示 L1b】「题目写的是“过点”，不是“在点”，这两句话一样吗？」\n【停顿】先自己想一分钟。"
    eng.store.record_assistant(sid, "answer", hint1, seconds=1.2, question=q_math)
    follow = "我算到切线斜率是3，但只会把(-1,-1)当切点，不会了"
    eng.store.record_user(sid, "supplement", follow)
    eng._session_topic = q_math; eng._session_supplements = [follow]
    meta2 = {}
    msgs2 = eng._build_messages(f"{q_math}。补充要求：{follow}。（重新给出更新后的结果）", "FULLB64", "CROPB64",
                                meta_out=meta2, session_id=sid)
    user2 = "\n".join(x.get("text", "") for x in msgs2[1]["content"] if x.get("type") == "text")
    check("【之前的辅导记录】" in user2 and "老师提示" in user2 and "过点" in user2, "第二轮把上一轮老师提示注入对话历史")
    check(f"【学生刚才说】{follow}" in user2 and "【本题原题/最初问题】" in user2, "第二轮把原题与学生新回应分开列出")
    check("补充要求" not in user2 and "重新给出更新后的结果" not in user2, "第二轮不再被旧“累计补充重做全题”话术带偏")

    # 要答案=施压：仍走 Socratic 绝不授权 L4
    eng.store.record_assistant(sid, "answer", hint1, seconds=1.0, question=follow)
    press = "你直接告诉我答案吧"
    eng.store.record_user(sid, "supplement", press)
    meta3 = {}
    msgs3 = eng._build_messages(f"原题。补充要求：{press}", "FULLB64", None, meta_out=meta3, session_id=sid)
    user3 = "\n".join(x.get("text", "") for x in msgs3[1]["content"] if x.get("type") == "text")
    check(meta3.get("socratic") == "math" and "施压" in user3 and "绝不输出最终答案" in user3,
          "学生明确要答案时按施压处理，不切回给答案模式")

    # 结束后的整段回顾也是 Socratic（不给答案）
    msgs4 = eng._build_messages(q_math, "FULLB64", None, synthesis=True, session_id=sid)
    sys4 = msgs4[0]["content"]; user4 = "\n".join(x.get("text", "") for x in msgs4[1]["content"] if x.get("type") == "text")
    check("循循善诱”回顾模式" in sys4 and "不要使用任何固定小节标题" in sys4 and "仍然绝不写最终答案" in sys4 and "### 本节诊断" not in sys4, "会话结束后的回顾用自然段落，不再固定四小节模板（仍不给答案）")
    check("【本会话完整辅导记录" in user4 and "学生已说“结束”" in user4, "回顾消息带整段辅导记录")

    # 英语题保持旧模式
    eng2 = board.BoardEngine(dict(board.DEFAULT_CONFIG), callbacks=None, enable_idle=False)
    eng2.api_key = ""; eng2._write_request_log = lambda rec: None; eng2.store = None  # type: ignore
    meta_e = {}
    msgs_e = eng2._build_messages("帮我翻译这句英语：I am tired.", "F", None, meta_out=meta_e)
    syse = msgs_e[0]["content"]; usere = "\n".join(x.get("text", "") for x in msgs_e[1]["content"] if x.get("type") == "text")
    check(not meta_e.get("socratic") and "高中数学 · 启发式辅导" not in syse and "学生刚才问：『帮我翻译" in usere,
          "英语题不套 Socratic，保留原来的直接讲解模式")

    # 自动整段打通：Socratic 会话不得自动触发（避免 6 秒后又推一份长答案/二次扣费）
    made = []
    eng._submit_session_synthesis = lambda *a, **k: made.append((a, k))  # type: ignore
    eng._current_session_id = sid
    eng._schedule_session_synthesis(sid, delay=1.0)
    check(eng._session_synth_timer is None and not made, "Socratic 会话不自动排“整段打通”定时器")
    # 非 Socratic（英语）仍按旧行为可自动排定时器
    sid_e = eng.store.start_session()["id"]; eng.store.record_user(sid_e, "question", "帮我翻译这句英语：I am tired.")
    eng._current_session_id = sid_e
    eng._schedule_session_synthesis(sid_e, delay=30.0)
    check(eng._session_synth_timer is not None, "英语会话仍保留自动整段打通定时器")
    eng._cancel_session_timer()

    # 语音默认关闭（R2-A）：voice_reply_job 不播报、也不二次调用 _spoken_script 改写讲稿
    eng.cfg["voice_reply"] = False
    spoke, called = [], []
    eng._speak_text = lambda s: spoke.append(s)  # type: ignore
    eng._spoken_script = lambda q, a: (called.append(1) or ("不应该调用", {}, 1.0))  # type: ignore
    eng._voice_reply_job(q_math, raw_kb)
    check(not spoke and not called,
          f"语音关闭时不播报、不调用 DeepSeek 改写讲稿（实际 spoke={spoke} called={called}）")
    eng.stop_evt.set()
    try: eng.solver.shutdown(wait=False); eng2.solver.shutdown(wait=False)
    except Exception: pass

# E) 名称改为 AI 辅助
p_board = (HERE / "board.py").read_text(encoding="utf-8")
check('AITutorAir' in p_board and 'setWindowTitle(' in p_board and 'AI 辅助' not in p_board, "窗口标题/界面品牌统一为 AITutorAir")
check("MiniSkydive 解题板" not in p_board, "活跃主程序不再出现 MiniSkydive 解题板 名称")
p_hist = (HERE / "history_dialog.py").read_text(encoding="utf-8")
check("历史回看 · AITutorAir" in p_hist and "MiniSkydive" not in p_hist, "历史窗口标题改为 AITutorAir")
p_build = (HERE / "build_board_app.sh").read_text(encoding="utf-8")
check('APP="$ROOT/tutor/build/AITutorAir.app"' in p_build and 'CFBundleDisplayName</key><string>AITutorAir</string>' in p_build
      and 'CFBundleName</key><string>AITutorAir</string>' in p_build
      and 'ai.miniskydive.board' in p_build and 'AITutorAir.app' in p_build and '/Applications/AITutorAir.app' in p_build, "构建脚本显示名 AITutorAir、bundle id 与 .app 路径保持不变")

print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
