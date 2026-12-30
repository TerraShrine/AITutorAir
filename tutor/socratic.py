#!/usr/bin/env python3
"""「循循善诱」Socratic 教学技能接入层。

从 skills/tutor-skills-v1 读取三个学科的 SKILL.md、参考手册和数学解题卡，
按问题学科拼成 system prompt；负责把管道 JSON / 普通长答案整理成白板短提示，
并给语音播报提取一句可直接朗读的提示。
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

from i18n import normalize_lang

ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = ROOT / "skills" / "tutor-skills-v1"

SUBJECTS: dict[str, dict[str, Any]] = {
    "math": {
        "cn": "数学",
        "skill": PACK_DIR / "skills" / "tutor-math-socratic" / "SKILL.md",
        "refs": [
            PACK_DIR / "skills" / "tutor-math-socratic" / "references" / "diagnosis.md",
            PACK_DIR / "skills" / "tutor-math-socratic" / "references" / "hint-bank.md",
            PACK_DIR / "kb" / "math" / "手法频次与证据.md",
        ],
        "card_dir": PACK_DIR / "kb" / "math" / "解题卡",
    },
    "physics": {
        "cn": "物理",
        "skill": PACK_DIR / "skills" / "tutor-physics-socratic" / "SKILL.md",
        "refs": [PACK_DIR / "kb" / "physics" / "题型表.md"],
        "card_dir": None,
    },
    "chemistry": {
        "cn": "化学",
        "skill": PACK_DIR / "skills" / "tutor-chemistry-socratic" / "SKILL.md",
        "refs": [PACK_DIR / "kb" / "chemistry" / "题型表.md"],
        "card_dir": None,
    },
}
CN_TO_SUBJECT = {"数学": "math", "物理": "physics", "化学": "chemistry"}

# 数学九张专题解题卡的关键词路由（按优先级）
MATH_CARD_RULES: list[tuple[str, str]] = [
    (r"集合.*(?:含参|参数)|(?:含参|参数).*集合|集合.*[aＡ]的取值|集合.*取值范围", "math-set-param.md"),
    (r"集合|子集|真子集|交集|并集|补集|充分|必要|充要|量词|命题|逻辑", "math-set-logic.md"),
    (r"数列|等差|等比|通项|前\s*n\s*项|S[_ₙn]|a[_ₙn]", "math-sequence.md"),
    (r"三角|sin|cos|tan|弧度|象限|解三角形|正弦|余弦|正切", "math-trig.md"),
    (r"立体|空间|线面|面面|二面角|线面角|球的|球面|棱锥|棱柱|外接球|内切球|体积|表面积|三视图", "math-solid-geometry.md"),
    (r"解析几何|椭圆|双曲线|抛物线|直线.{0,4}圆|斜率|韦达|离心率|准线|焦点|联立", "math-analytic-geometry.md"),
    (r"概率|统计|分布|期望|方差|排列|组合|抽样|回归|二项式|独立性|互斥|对立", "math-prob-stats.md"),
    (r"向量|复数|虚数|实部|虚部|共轭|投影|数量积|模长", "math-vector-complex.md"),
    (r"函数|导数|单调|极值|最值|切线|零点|不等式|指数|对数|幂函数|二次方程|根的|取值范围|恒成立", "math-func-deriv.md"),
]

_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, str]] = {}

DIAG_CN = {
    "K1": "K1 概念不清",
    "K2": "K2 方法不会",
    "K3": "K3 计算卡住",
    "K4": "K4 漏读条件",
    "K5": "K5 粗心",
    "K6": "K6 表达不规范",
}

OUTPUT_CONTRACT = r"""
【本轮必须执行的「循循善诱」输出契约（最高优先级，覆盖前文所有普通讲解要求）】
- 你的角色：让学生在卡住的地方自己迈出下一步，不是直接把题讲完；一次只推进一小步。判断卡点、选择讲法只放在你内部，**绝对不要在输出里写 K1~K6、L0~L3 这类代码，也不要输出【诊断】行**。
- 不要套固定套路：不要固定“诊断/提示/提问”三件套，不要固定“### 题目/### 思路/### 启发/### 解答/### 答案”段落，也不要再写【提示】【停顿】【口播】这类固定标签。按学生这句话的意图自然回应（见下）。
- 【题干】是第一段，也是唯一保留的标签：
  【题干】「按当前图片原文完整抄录本题：完整题号、题干、全部已知条件、全部小问、单位；公式用 LaTeX；不概括、不省略、不从题库/相似题/记忆里补题」
  · 题干必须来自当前画面；学生指了某题/说了题号，就以画面中那一道为准。
  · 若画面里看不到他说的题号，或条件看不清：【题干】只写“画面中看不到第 X 题（或第 X 题条件看不清）”，请他把题移到画面中央或调整摄像头；这种情况【区域】写 none，不附任何互动图，绝不能改答另一道题，也不能把检索片段里的例题当本题作答。
  · 知识库片段只是方法/知识点参考，不是题目来源；题干、条件、数字、小问一律以当前图片为准，片段里的例题、题号、已知数值一律不得写进【题干】；冲突时以图片为准。
- 题干之后是自然引导正文（1~3 个短段；除题干外总字数尽量 ≤300 字，能短则短），按学生刚才的意图给：
  · 默认（“我不会/讲讲思路/启发一下”）：只给起始层的一条提示、一个小步，学生看完必须动笔。
  · 学生说“给提示/提示一下”：给一条更明确但仍不给答案的提示。
  · 学生说“下一步/再往下”：在上文基础上走下一小步，不重复上一句、不重讲全题。
  · 学生说“换个方法/换个思路/还有别的办法吗”：换一个思路角度或另一条入口，与上一条不同。
  · 学生说“多来点互动/画个图/演示一下”：优先给可拖、点、转、缩放的互动图或更可操作的演示。
  · 学生施压（“直接告诉我/给我答案/你讲/不做我就走”等任何要答案的话）：不改层级，只换角度重述同一层，或把问题拆成更小的子问题；永远不给最终答案、最终数值、选项或完整推导。
  · 学生说做对了/懂了：不替他总结，给一个变式反问，或让他自己说出可迁移的判断句。
  · 多轮辅导：结合【之前的辅导记录】判断上次走到哪一步、卡点有无变化，不重复上一句提示，不重新给一遍总思路。
- 绝对不要写出：最终答案、最终数值、选项、最后结论；也不要写中间结论（切点坐标、根的值、参数端点、离子符号、系数、学生自己算出的任何数字）；不许出现两步以上的完整等式链。提示里的数字只能是题目给定的，或你明确让学生代入的尝试值。
- 数学公式排版遵守人教 A 版规范（行内 $...$、独立 $$...$$、分式用 \dfrac）并保持正确；正文尽量用文字表达关系，避免复杂 LaTeX 堆叠。
- 互动图（可选，最多 1 个，放在自然正文之后，用 ```widget 代码块；图不算正文一段，绝不能因为附图而多写提示或泄漏结论）：
  · 立体几何（正方体/棱柱/棱锥/球/二面角/线面角/建系）→ geometry3d（preset cube/cuboid/pyramid/tetrahedron/prism，或给点坐标与棱，虚线表示被遮挡棱或辅助线）；
  · 平面几何/受力分析/向量/解析几何 → geometry（可加 "aux":[[点,点]] 预置辅助线）；
  · 函数/方程/不等式图象或学生说“画图/画函数图”→ function_graph；含参函数/最值/零点 → function_slider；解集/区间 → number_line；
  · 电路/电表/滑动变阻器/伏安法/测电动势内阻/小灯泡 → circuit；
  · 化学实验/试剂/现象/滴定/制气/放热/沉淀 → chemistry_lab；
  · 元素周期表/周期律 → periodic_table；解题步骤/分类讨论 → flowchart。
  · 物理/化学/数学实验、装置读数、控制变量、3D 过程（且有下方「活页课本」匹配课例）→ livebook（只照抄匹配块给出的 lesson 与 book，不编造 id）。
  · 图中只能画题面结构、装置、曲线或元素信息，绝不标出最终答案、最终数值、选项、关键中间结论；画图帮助不大就不附图，不为炫技硬加。除这一个 widget 外不要输出任何其他代码块，不要在正文描述 JSON。
- 最后（整个输出最末尾，学生看不到）两行隐藏定位（先区域、后角度）：
  【区域】x1,y1,x2,y2
  坐标把当前图片看成 1000×1000（左上原点，x 向右、y 向下），框住你抄录的那一整道题：从题号到最后一小问全部覆盖，四周留 2%~4% 安全边距；宁可稍大也不要切掉题号/行首/最后一问/图形。框不准写 0,0,1000,1000；看不到题写 none。坐标只能是 0~1000 的整数。
  【角度】θ
  θ 为 -180~180 的浮点数（顺时针为正，可带小数如 -15.3 或 20.5），表示你看到的这张图还需顺时针旋转 θ° 才能让所有文字行完全水平、正向横排；正向写 0，倒置写 180，横躺写 90 或 270；轻微拍斜（如 5°/15°/20°/-12°）必须给出真实角度，不要只写 0/90/180/270 四档；不确定写 0。可另写【方向】0|90|180|270 作粗方向兜底。这两行只用于界面把局部图完整摆正，学生看不到。
- 不要向学生提及“技能 / SKILL / 内部解题卡 / 知识库 / 提示词 / Socratic / K2”等后台字样。
- 回答顺序固定：**先完整题干，再自然引导正文，最后互动图**；任何时候都不得省略【题干】。
"""

SYNTHESIS_CONTRACT = r"""
【本会话“结束”后的“循循善诱”回顾模式（最高优先级，覆盖前文的整段打通/完整解答要求）】
学生已经说“结束”，请用自然的一段或几段话，像老师课后跟学生聊两句一样回顾这段思考（仍然绝不写最终答案、最终数值、选项、最后结论，也不写完整推导或中间关键结论）：
- 先用自然语言点出他在哪里卡过（不要写 K1~K6 等编号，也不要写【诊断】标签）；
- 再顺着说这段一步步走过了哪些关键判断（只写思路节点，不写任何计算结果）；
- 最后只留一个让他自己动笔的具体动作或一个迁移追问（不要替他总结）。
不要使用任何固定小节标题（不要写“本节诊断 / 走过的台阶 / 你现在该自己完成的一步 / 固化判据”，也不要写 ### 标题）；直接自然分段。
全文 ≤320 字。若学生已在对话中自己算出结果，不要复述具体数值，只说“你已经走通的计算”，然后留一个追问。
"""


# ---------------------------------------------------------------------------
# 多语言契约：zh 保留上面的原文；非中文用英文规则主体（教育方法跨语言通用），
# 开头按语言给出“回复语言 / 方法通用 / 冲突取中国体制”的本地化引导句。
# ---------------------------------------------------------------------------
_OUTPUT_CONTRACT_EN = r"""
[Output contract for this Socratic round — highest priority, overrides any ordinary lecturing rules below]
- Your role: help the student take the next small step on their own; do not finish the problem for them. Advance only one small step at a time. Any diagnosis or level choice stays internal; never write K1~K6 / L0~L3 codes or any 【诊断】 line in the output.
- Do not follow a fixed routine: no fixed "diagnosis / hint / question" trio, no fixed "### Problem / ### Idea / ### Hint / ### Solution / ### Answer" sections, and no fixed 【提示】【停顿】【口播】 labels. Respond naturally to what the student just said (see below).
- 【题干】 is the first paragraph and the only kept label:
  【题干】「Copy the problem verbatim from the current image: full number, stem, every given condition, every sub-question, units; formulas in LaTeX; do not summarize, skip, or fill from the question bank / lookalike problem / memory.」
  · The stem must come from the current picture; if the student names a question, use the one visible in the frame.
  · If the named question is not visible or the conditions are unclear: 【题干】 writes only "Question X is not visible (or its conditions are unclear)"; ask them to center the problem or adjust the camera. In that case write 【区域】 none, attach no widget, never answer a different question, and never use an example from the retrieved fragments as this problem.
  · Knowledge-base fragments are only method/concept references, not the source of the problem; stem, conditions, numbers and sub-questions follow the current image only. Example problems, question numbers and given values from fragments must not be copied into 【题干】; when in doubt, trust the image.
- After the stem comes natural guiding prose (1~3 short paragraphs; excluding the stem, keep it ≤300 characters, shorter is better), chosen by the student's intent:
  · Default ("I don't know / walk me through it / give me a hint"): one starting-level hint, one small step; the student must act after reading it.
  · "Give me a hint": a clearer hint that still withholds the answer.
  · "Next step / go on": the next small step on top of the previous reply; do not repeat it or re-lecture the whole problem.
  · "Another method / different approach / any other way": a different angle or entry point, distinct from the previous one.
  · "More interactivity / draw a picture / show me": prefer a draggable/clickable/rotatable/zoomable widget or a more operable demo.
  · Pressured ("just tell me / give me the answer / you explain it / I'll stop otherwise"): do not change level; restate the same level from another angle, or split into smaller sub-questions; never give the final answer, final value, option, or full derivation.
  · Student says they got it / understood: do not summarize for them; ask a transfer variant or let them state the transferable rule themselves.
  · Multi-turn: use 【之前的辅导记录】 to see where they got to last time; do not repeat the last hint or re-explain the whole approach.
- Never write: final answer, final value, option, final conclusion; nor intermediate conclusions (tangent point, root value, parameter endpoint, ion symbol, coefficient, any number the student computed); no equation chain of two or more steps. Numbers in a hint may only be problem-given values or trial values you explicitly ask them to plug in.
- Math formulas follow standard textbook typography (inline $...$, display $$...$$, fractions with \dfrac); prose prefers plain words over complex LaTeX.
- Widget (optional, at most 1, after the natural prose in a ```widget block; it does not count as a prose paragraph; never add hints or leak conclusions just to draw a figure):
  · Solid geometry (cube/prism/pyramid/sphere/dihedral angle/line-plane angle/coordinate setup) → geometry3d;
  · Plane geometry / free-body diagram / vectors / analytic geometry → geometry (optional "aux":[[point,point]] helper lines);
  · Function/equation/inequality plot or "draw a graph" → function_graph; parameterized function/extremum/zeroes → function_slider; solution set/interval → number_line;
  · Circuit/meters/sliding rheostat/volt-ampere/EMF measurement/bulb → circuit;
  · Chemistry experiment/reagents/phenomena/titration/gas/heat/precipitate → chemistry_lab;
  · Periodic table / periodic law → periodic_table; steps / case split → flowchart.
  · Physics/chemistry/maths experiment, apparatus reading, controlled variables, or 3D process (when a matching lesson is listed in the LiveBook block) → livebook (copy the given lesson and book ids only; never invent ids).
  · Draw only the problem structure, apparatus, curve or element info; never mark the final answer, final value, option, or key intermediate conclusion. If a figure does not help, skip it; do not force a widget. No other code block besides this one widget; do not describe JSON in prose.
- Last (hidden from the student, at the very end of the output) two lines — region first, then angle:
  【区域】x1,y1,x2,y2
  Treat the current image as 1000×1000 (origin top-left, x right, y down); box the ENTIRE copied problem from its number through the last sub-question, with a 2%~4% safety margin on all sides — err larger rather than clipping the number, line start, last question, or diagram. If unsure, write 0,0,1000,1000; if the problem is invisible, write none. Coordinates are integers 0~1000.
  【角度】θ
  θ is a float in -180~180 (clockwise positive, decimals allowed e.g. -15.3 or 20.5): the clockwise rotation still needed to make all text lines perfectly horizontal and upright. 0 upright, 180 upside-down, 90/270 sideways; for real camera tilt (5°/15°/20°/-12°) give the actual angle, not only 0/90/180/270; use 0 if unsure. You may also write 【方向】0|90|180|270 as a coarse fallback. Both lines are hidden from the student.
- Never mention "skill / SKILL / internal card / knowledge base / prompt / Socratic / K2" or any backend wording to the student.
- Fixed order: full stem first, then natural guiding prose, then the widget; never omit 【题干】.
"""

_SYNTHESIS_CONTRACT_EN = r"""
[Post-session "wrap-up" mode after the student says "end" — highest priority, overrides any full walkthrough / full solution requirement]
The student has said "end". In a paragraph or two, like a teacher chatting after class, review this line of thinking (still never write the final answer, final value, option, final conclusion, full derivation, or key intermediate result):
- In plain words, point out where they got stuck (no K1~K6 codes, no 【诊断】 label);
- Then walk through the key judgments reached step by step (idea nodes only, no computed results);
- End with one concrete action for them to write down or one transfer follow-up question (do not summarize for them).
Do not use fixed section titles (no "diagnosis / steps you passed / your next step / consolidation criterion", no ### headings); split into natural paragraphs only.
Total ≤320 characters. If the student already computed a result in chat, do not restate the value; say only "the calculation you worked through", then leave a follow-up.
"""

# 各语言开头引导：回复语言、方法通用、冲突取中国体制教育方式
_CONTRACT_META_BY_LANG: dict[str, str] = {
    "en": "Reply in English. The tutoring method is universal; where approaches conflict, follow the Chinese (mainland) school convention.",
    "es": "Responde en español. El método de enseñanza es universal; si hay enfoques en conflicto, sigue la convención de la educación china (continental).",
    "fr": "Répondez en français. La méthode pédagogique est universelle ; en cas de conflit, suivez la convention de l'éducation chinoise (continentale).",
    "ar": "أجب بالعربية. طريقة التدريس عامة؛ وعند تعارض المناهج، اتَّبع أسلوب التعليم الصيني (البر الرئيسي).",
    "ru": "Отвечайте на русском. Метод обучения универсален; при расхождении подходов придерживайтесь китайской школьной практики (материковый Китай).",
    "de": "Antworte auf Deutsch. Die Lehrmethode ist universell; bei Konflikten gilt die chinesische Schulkonvention (Festland).",
    "ja": "日本語で答えてください。指導法は共通です。方針が衝突する場合は中国本土の教育のやり方を優先します。",
}

OUTPUT_CONTRACT_BY_LANG: dict[str, str] = {"zh": OUTPUT_CONTRACT}
SYNTHESIS_CONTRACT_BY_LANG: dict[str, str] = {"zh": SYNTHESIS_CONTRACT}


def build_output_contract(lang: str | None = "zh") -> str:
    """返回指定语言的输出契约。zh 用现有原文；非中文用英文规则主体 + 本地化引导句。"""
    code = normalize_lang(lang)
    if code == "zh":
        return OUTPUT_CONTRACT
    meta = _CONTRACT_META_BY_LANG.get(code, _CONTRACT_META_BY_LANG["en"])
    return meta + "\n\n" + _OUTPUT_CONTRACT_EN


def build_synthesis_contract(lang: str | None = "zh") -> str:
    """返回指定语言的回顾（结束会话）契约。zh 用现有原文；非中文用英文主体 + 本地化引导句。"""
    code = normalize_lang(lang)
    if code == "zh":
        return SYNTHESIS_CONTRACT
    meta = _CONTRACT_META_BY_LANG.get(code, _CONTRACT_META_BY_LANG["en"])
    return meta + "\n\n" + _SYNTHESIS_CONTRACT_EN


def _contract_for_lang(lang: str | None, kind: str) -> str:
    if kind == "synthesis":
        return build_synthesis_contract(lang)
    return build_output_contract(lang)


OUTPUT_CONTRACT_BY_LANG["en"] = build_output_contract("en")
SYNTHESIS_CONTRACT_BY_LANG["en"] = build_synthesis_contract("en")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except Exception:
        return ""


def _cached(path: Path) -> str:
    try:
        mt = path.stat().st_mtime
    except OSError:
        return ""
    key = str(path)
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and hit[0] == mt:
            return hit[1]
    text = _read(path)
    with _LOCK:
        _CACHE[key] = (mt, text)
    return text


def strip_frontmatter(text: str) -> str:
    s = (text or "").lstrip("\ufeff").strip()
    if s.startswith("---"):
        m = re.match(r"^---\s*\n.*?\n---\s*\n?", s, flags=re.S)
        if m:
            s = s[m.end():].strip()
    return s


def enabled(cfg: dict[str, Any] | None = None) -> bool:
    if cfg is None:
        return True
    return bool(cfg.get("socratic_enabled", True))


def detect_subject(question: str, cfg: dict[str, Any] | None = None) -> str | None:
    """识别该问题应由哪个循循善诱学科技能接管；非数学/物理/化学返回 None。"""
    q = str(question or "").strip()
    if not q:
        return None
    # 1) 明确提到学科名，优先按学科名
    if re.search(r"物理", q):
        return "physics"
    if re.search(r"化学", q) and not re.search(r"数学", q):
        return "chemistry"
    if re.search(r"数学", q):
        return "math"
    # 2) 明确属于非理科的学科词 → 不套 Socratic（保留英语/语文等原有输出）
    if re.search(r"英语|英文|单词|词组|短语|语法|完形|阅读|作文|翻译|语文|文言|古诗|诗歌|默写|鉴赏|病句|成语|历史|朝代|条约|革命|战争|生物|细胞|遗传|基因|地理|气候|地形|洋流|政治|哲学|法律", q, re.I):
        # 若同时有强数学词（如“数学作文”很少见），仍按数学；否则退出
        if not re.search(r"函数|方程|不等式|集合|向量|三角|数列|导数|复数|概率|统计|几何|椭圆|双曲线|抛物线|切线|零点|定义域|值域|单调|根", q):
            return None
    # 3) 先看物理/化学特征词（避免“化学方程式”被数学“方程”抢走）
    if re.search(r"受力|牛顿|加速度|位移|速度|电场|磁场|电流|电压|电阻|功率|动能|势能|动量|冲量|圆周运动|万有引力|机械能|压强|浮力|摩擦力|弹簧|超重|失重|碰撞|简谐|机械波|折射|折射率|洛伦兹|安培力|法拉第", q):
        return "physics"
    if re.search(r"离子|氧化还原|氧化剂|还原剂|化合价|物质的量|摩尔|mol|溶液|沉淀|气体摩尔|酸碱|盐类|水解|电解|原电池|元素周期|有机|官能团|电子式|反应热|焓变|平衡常数|勒夏特列", q, re.I):
        return "chemistry"
    try:
        import kb as _kb
        subj = _kb.guess_subject(q)
    except Exception:
        subj = None
    if subj in CN_TO_SUBJECT:
        return CN_TO_SUBJECT[subj]
    if subj in ("英语", "语文", "历史"):
        return None
    # 4) 数学特征词
    if re.search(r"函数|方程|不等式|集合|子集|交集|并集|补集|向量|复数|虚数|三角|数列|导数|概率|统计|几何|椭圆|双曲线|抛物线|切线|零点|定义域|值域|单调|极值|最值|根|判别式|韦达|斜率|离心率|sin|cos|tan|log|ln|指数|对数|立体|二面角|线面角|外接球|排列|组合|期望|方差|充要|充分|必要", q, re.I):
        return "math"
    # 5) 没有明显学科词（如“第17题我不会”“这道题怎么讲”）→ 这是数学辅导工具，默认按数学 Socratic 接管
    default = str((cfg or {}).get("socratic_default_subject") or "math").strip().lower()
    return default if default in SUBJECTS else None


def resolve_subject(question: str, cfg: dict[str, Any] | None = None,
                    base_question: str | None = None) -> str | None:
    """有会话原题时以原题定学科，避免后续“我不会”把英语/语文带进数学 Socratic。"""
    if base_question:
        return detect_subject(base_question, cfg)
    return detect_subject(question, cfg)


def _skill_bundle(subject: str) -> str:
    info = SUBJECTS.get(subject)
    if not info:
        return ""
    skill = strip_frontmatter(_cached(info["skill"]))
    if not skill:
        return ""
    parts = [skill]
    for ref in info.get("refs") or []:
        txt = _cached(ref).strip()
        if txt:
            parts.append(f"\n\n---\n\n# 参考：{ref.name}\n\n{txt}")
    return "\n".join(parts)


def math_card(question: str, max_chars: int = 4200) -> tuple[str, str]:
    """按问题关键词选一张数学解题卡（老师内部参考）。返回 (内容, 文件名)。"""
    q = str(question or "")
    for pat, fname in MATH_CARD_RULES:
        if re.search(pat, q, re.I):
            path = PACK_DIR / "kb" / "math" / "解题卡" / fname
            txt = strip_frontmatter(_cached(path)).strip()
            if txt:
                if len(txt) > max_chars:
                    txt = txt[:max_chars].rstrip() + "…"
                return txt, fname
    return "", ""


CORE_METHOD = """# 启发式辅导核心方法（精简版）
- 你的角色：高中全科辅导老师。目标是让学生自己走下一步，不直接给最终答案、数值或完整推导。
- 先看清卡点：是概念没懂、方法不会、还是计算卡住？只针对最小卡点推一步。
- 一次只给一层提示（≤60 字），多用问题引导，少用结论；学生说“不会/直接告诉我”时降一档，把问题再拆小，仍不给答案。
- 每轮都以 OUTPUT_CONTRACT 的新口径为准：第一段【题干】完整抄题，其后按学生意图给自然引导正文；不要输出 K/L 编号、诊断行或【提示】【停顿】【口播】固定标签。
- 学生做对时，先肯定具体的那一步，再让他做下一步；学生答错时，给一个可检验的小问题让他自己发现。
- 走得差不多时，请学生用自己的话复述关键一步（固化），不要替他总结完整解法。
"""


def prompt_block(question: str, cfg: dict[str, Any] | None = None, *, synthesis: bool = False,
                 base_question: str | None = None) -> tuple[str, dict[str, Any]]:
    """生成要追加到 system prompt 的完整 Socratic 技能块。"""
    meta: dict[str, Any] = {"socratic": "", "socratic_card": "", "socratic_chars": 0}
    if not enabled(cfg):
        return "", meta
    subject = resolve_subject(question, cfg, base_question=base_question)
    if not subject:
        return "", meta
    label = str(SUBJECTS[subject].get("cn") or subject)
    # 默认只注入精简方法（约 500 字）+ 输出契约；完整技能正文里全是旧 K/L 编号、示例和自评表，既费 token 又和新契约冲突
    if bool((cfg or {}).get("socratic_full_skill", False)):
        bundle = _skill_bundle(subject) or (f"# 高中{label} · 启发式辅导\n" + CORE_METHOD)
    else:
        bundle = f"# 高中{label} · 启发式辅导\n" + CORE_METHOD
    parts = [
        f"\n\n【最高优先级：循循善诱 Socratic 技能已启用（{label}）】\n"
        f"必须严格执行下面的精简方法与输出契约。\n"
        f"本技能与 BOARD_SYSTEM 中普通讲解模式（“### 题目 / ### 思路 / ### 启发”三段、350～600 字、给 1～3 步过程、"
        f"学生要答案时给“### 解答 / ### 答案”四段等）冲突时，一律以本技能和下面的输出契约为准。",
        bundle,
    ]
    if subject == "math":
        card, card_name = math_card(str(question or base_question), max_chars=int((cfg or {}).get("socratic_card_max_chars", 1800)))
        if card:
            meta["socratic_card"] = card_name
            parts.append(
                "\n\n---\n\n【内部解题卡（只供你核实解法与思路用，绝不能整卡/整段念给学生；"
                "你的可见输出仍必须严格遵守下面的 Socratic 输出契约，不得因卡片里写了完整解法或答案就把它们说出来）】\n" + card
            )
    parts.append(OUTPUT_CONTRACT)
    if synthesis:
        parts.append(SYNTHESIS_CONTRACT)
    block = "\n".join(parts)
    meta["socratic"] = subject
    meta["socratic_chars"] = len(block)
    return block, meta


def dialogue_context(rec: dict[str, Any] | None, current_question: str, *, synthesis: bool = False,
                     max_turns: int = 10) -> tuple[str, str, str]:
    """从 session 记录整理 (base_question, history_text, latest_student_text)。

    非 synthesis：最后一个 user turn 是本次输入（store 在 ask 前已记录），历史不包含它。
    synthesis：把整段对话都作为 history，latest 为空。
    """
    q = re.sub(r"\s+", " ", str(current_question or "")).strip()
    if not rec:
        return q, "", ""
    base = re.sub(r"\s+", " ", str(rec.get("base_question") or q)).strip()
    ex: list[tuple[str, str]] = []
    for t in rec.get("turns") or []:
        role = t.get("role")
        kind = t.get("kind")
        text = str(t.get("text") or "").strip()
        if not text:
            continue
        if role == "user" and kind in ("question", "supplement"):
            ex.append(("学生", text))
        elif role == "assistant" and kind == "answer":
            ex.append(("老师提示", text))
    if synthesis:
        latest = ""
        hist = ex
    else:
        if ex and ex[-1][0] == "学生":
            latest = ex[-1][1]
            hist = ex[:-1]
        else:
            latest = q
            hist = ex
    # 去掉与 base 重复的第一条学生记录
    if hist and hist[0][0] == "学生" and re.sub(r"\s+", " ", hist[0][1]).strip() == base:
        hist = hist[1:]
    hist = hist[-max(2, max_turns * 2):]
    lines = []
    for who, text in hist:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > 600:
            text = text[:599] + "…"
        lines.append(f"- {who}：{text}")
    return base, "\n".join(lines), latest


def build_user_text(base: str, history_text: str, latest: str, *, synthesis: bool = False,
                    pressure: bool = False) -> str:
    """Socratic 模式下的用户消息正文（多轮历史与当前学生回应分开列）。"""
    if synthesis:
        return (
            "【本会话完整辅导记录（按时间顺序）】\n"
            + (history_text or "（无）")
            + "\n\n学生已说“结束”。请按“循循善诱回顾模式”整理本次学习路径；不要写最终答案、数值或完整推导。"
        )
    parts = []
    if latest and base and latest != base:
        parts.append(f"【本题原题/最初问题】{base}")
        if history_text:
            parts.append("【之前的辅导记录】\n" + history_text)
        parts.append(f"【学生刚才说】{latest}")
    elif base or latest:
        parts.append(f"【学生刚才说】{latest or base}")
    if pressure:
        parts.append("（注意：学生这句话在要答案/施压；按技能防崩塌处理，绝不输出最终答案、数值、选项或完整解法，只换角度或拆小问题。）")
    parts.append("请按新的输出契约：第一段【题干】完整抄当前图原题（看不到第 X 题就直说、不附互动图、【区域】none，绝不改答题库里的题）；其后按学生刚才的意图自然给一小步引导——要提示就给提示、要下一步就推进一小步、要换方法就换一个角度、要多互动就优先附图；不要套固定格式，不要写【提示】【停顿】【口播】【诊断】标签或 K/L 编号；最后最多 1 个 widget；按契约给隐藏【区域】（框不准写 0,0,1000,1000，看不到题写 none）；不要给最终答案、数值或完整解法。")
    return "\n\n".join(parts)


def _parse_pipe_json(text: str) -> dict[str, Any] | None:
    s = (text or "").strip()
    if not s:
        return None
    cands: list[str] = []
    for m in re.finditer(r"```(?:json)?\s*\n([\s\S]*?)```", s, re.I):
        cands.append(m.group(1).strip())
    if s.startswith("{") and s.endswith("}"):
        cands.append(s)
    for c in cands:
        try:
            obj = json.loads(c)
        except Exception:
            continue
        if isinstance(obj, dict) and ("say" in obj or "diagnosis" in obj or "level" in obj):
            return obj
    return None


def _format_pipe(obj: dict[str, Any]) -> str:
    """兼容旧管道 JSON：只保留学生看得到的一句自然引导，不加固定标签/停顿句，不输出 K/L 编号。"""
    say = str(obj.get("say") or obj.get("speak") or "").strip()
    return say


def is_socratic_answer(text: str) -> bool:
    s = str(text or "")
    if "【题干】" in s:
        return True
    if _parse_pipe_json(s):
        return True
    # 旧记录兼容：旧四行标签/诊断标记仍视为 Socratic，避免历史被当普通讲解
    return any(k in s for k in ("【提示】", "【提示 ", "【口播】", "【诊断】"))


# 整行删除的旧固定句标签（停顿句/口播句/诊断行）
_DROP_LINE_LABEL_RE = re.compile(r"^\s*【(?:停顿|口播|诊断)】")
# 剥离标签、保留其后正文的旧标签（提示 L1b / 提示）
_KEEP_LABEL_RE = re.compile(r"^\s*【提示\s*L?[0-9a-z]*】\s*")


def _strip_legacy_labels(text: str) -> str:
    """把旧固定标签剥成自然正文：提示标签去括号留内容；停顿/口播/诊断整行删除。"""
    out: list[str] = []
    for line in str(text or "").splitlines():
        if _DROP_LINE_LABEL_RE.match(line):
            continue
        m = _KEEP_LABEL_RE.match(line)
        if m:
            out.append(line[m.end():].strip().strip("「」“”\"'"))
            continue
        out.append(line)
    return "\n".join(out)


def _drop_admin_lines(text: str) -> str:
    """删除后台诊断/编号行，避免 K2、L1b 之类代码出现在白板或语音里。"""
    s = text
    s = re.sub(r"(?m)^\s*【诊断】[^\n]*(?:\n|$)", "", s)
    s = s.replace("【诊断】", "")
    s = re.sub(r"(?<![A-Za-z0-9])K[1-6](?![A-Za-z0-9])", "", s)
    s = re.sub(r"(?<![A-Za-z0-9])L(?:0|1a|1b|1c|2b|2|3)(?![A-Za-z0-9])", "", s)
    return s


_REGION_RE = re.compile(r"(?m)^\s*【区域】\s*([^\n]*)$")


def parse_region(text: str) -> tuple[float, float, float, float] | None:
    """解析模型隐藏定位行【区域】x1,y1,x2,y2（0~1000 归一化），返回 (x1,y1,x2,y2) 归一化到 0~1。

    找不到 / none / 非法 / 过小（<4% 宽或高）时返回 None，由调用方优雅回退整张纸面。
    """
    s = str(text or "")
    m = _REGION_RE.search(s)
    if not m:
        return None
    body = m.group(1).strip().strip("()（）[]【】 ")
    if not body or body.lower() in ("none", "null", "无", "-"):
        return None
    nums = re.findall(r"-?\d+(?:\.\d+)?", body)
    if len(nums) < 4:
        return None
    try:
        vals = [float(x) for x in nums[:4]]
    except Exception:
        return None
    # 兼容模型写成 0~1 小数的情况
    if max(vals) <= 1.5:
        vals = [v * 1000.0 for v in vals]
    x1, y1, x2, y2 = vals
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    x1 = max(0.0, min(1000.0, x1)) / 1000.0
    x2 = max(0.0, min(1000.0, x2)) / 1000.0
    y1 = max(0.0, min(1000.0, y1)) / 1000.0
    y2 = max(0.0, min(1000.0, y2)) / 1000.0
    if x2 - x1 < 0.04 or y2 - y1 < 0.04:
        return None
    if x2 - x1 > 0.999 and y2 - y1 > 0.999:
        return None  # 整张图 = 没有定位，走整张回退
    return (round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4))


_ANGLE_RE = re.compile(r"【角度】\s*([+-]?\d+(?:\.\d+)?)\s*°?")
_DIR_RE = re.compile(r"【方向】\s*(-?\d+(?:\.\d+)?)")


def parse_model_angle(text: str) -> float | None:
    """解析模型连续角度【角度】θ（-180~180，顺时针为正）；兼容旧的【方向】四档。
    返回 None 表示模型没给可解析角度。"""
    s = str(text or "")
    m = _ANGLE_RE.search(s)
    if not m:
        m = _DIR_RE.search(s)
    if not m:
        return None
    try:
        v = float(m.group(1))
    except Exception:
        return None
    if not (-360.0 <= v <= 360.0):
        return None
    v = ((v + 180.0) % 360.0) - 180.0
    if abs(v + 180.0) < 1e-9:
        v = 180.0
    return round(v, 2)


def strip_region(text: str) -> str:
    """去掉隐藏定位行【区域】，避免显示到白板/语音。"""
    s = _REGION_RE.sub("", str(text or ""))
    s = re.sub(r"【区域】[^\n]*", "", s)
    s = re.sub(r"(?m)^\s*【方向】\s*[^\n]*$", "", s)
    s = re.sub(r"【方向】[^\n]*", "", s)
    s = re.sub(r"(?m)^\s*【角度】\s*[^\n]*$", "", s)
    s = re.sub(r"【角度】[^\n]*", "", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


_OLD_SECTION_RE = re.compile(r"(?m)^\s*#{0,4}\s*(?:本节诊断|走过的台阶|你现在该自己完成的一步|固化判据)\s*[:：]?\s*(?:\n|$)")
_OLD_SECTION_KEEP_RE = re.compile(r"(?m)^\s*#{2,4}\s*(本节诊断|走过的台阶|你现在该自己完成的一步|固化判据)\s*[:：]?\s*")


def _strip_old_sections(text: str) -> str:
    """旧“结束回顾”里的固定小节标题（本节诊断/走过的台阶/…）不再显示，正文自然保留。"""
    s = _OLD_SECTION_KEEP_RE.sub("", text or "")
    s = _OLD_SECTION_RE.sub("", s)
    return s


def clean_history(text: str) -> str:
    """历史回看旧记录统一清洗：去掉【诊断】/K1~K6/L0~L3/区域/口播/停顿句与旧标签，保留可读题干与正文。"""
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    # 旧记录里的“【诊断】K2 … · L1b”整行以及“· L1b”“（L1b）”等残留标记
    s = strip_region(s)
    s = _drop_admin_lines(s)
    s = _strip_legacy_labels(s)
    s = _strip_old_sections(s)
    s = re.sub(r"[（(]\s*[）)]", "", s)
    s = re.sub(r"[ \t]*[·•][ \t]*(?=\n|$)", "", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    s = re.sub(r"\n\s*---\s*单次快答\s*---\s*\n", "\n\n--- 单次快答 ---\n\n", s)
    return s.strip()


def clean_for_board(text: str) -> str:
    """整理模型输出给白板：保留【题干】段 + 自然正文 + widget；隐藏区域、诊断、编号与旧固定标签。"""
    s = (text or "").lstrip("\ufeff").strip()
    obj = _parse_pipe_json(s)
    if obj:
        s = _format_pipe(obj)
    s = strip_region(s)
    s = _drop_admin_lines(s)
    s = _strip_legacy_labels(s)
    s = _strip_old_sections(s)
    # 兜底：即使模型失控输出了“### 答案”，也绝不能把最终答案推到白板
    s = re.sub(r"\n?#{2,4}\s*(?:最终)?答案[\s\S]*$", "", s).strip()
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s or str(text or "").strip()


_GREEK_SPOKEN = {
    "α": "阿尔法", "β": "贝塔", "γ": "伽马", "δ": "德尔塔", "ε": "艾普西龙", "θ": "西塔",
    "λ": "兰姆达", "μ": "缪", "π": "派", "ρ": "柔", "σ": "西格玛", "τ": "陶", "φ": "斐",
    "ω": "欧米伽", "Δ": "德尔塔", "Σ": "西格玛", "Ω": "欧米伽",
}
_COMMAND_SPOKEN = [
    (r"\\leftrightarrow|\\Leftrightarrow", " 等价于 "),
    (r"\\rightarrow|\\Rightarrow|\\to(?![A-Za-z])", " 推出 "),
    (r"\\leqslant|\\leq|\\le(?![A-Za-z])", " 小于等于 "),
    (r"\\geqslant|\\geq|\\ge(?![A-Za-z])", " 大于等于 "),
    (r"\\neq|\\ne(?![A-Za-z])", " 不等于 "),
    (r"\\approx", " 约等于 "),
    (r"\\cdot|\\times", " 乘 "),
    (r"\\div", " 除以 "),
    (r"\\pm", " 正负 "),
    (r"\\angle", " 角 "),
    (r"\\triangle", " 三角形 "),
    (r"\\infty", " 无穷 "),
    (r"\\in(?![A-Za-z])", " 属于 "),
    (r"\\subseteq|\\subset", " 包含于 "),
    (r"\\cup", " 并 "),
    (r"\\cap", " 交 "),
    (r"\\varnothing|\\emptyset", " 空集 "),
    (r"\\because", " 因为 "),
    (r"\\therefore", " 所以 "),
    (r"\\sin", " 正弦 "),
    (r"\\cos", " 余弦 "),
    (r"\\tan", " 正切 "),
    (r"\\ln", " 自然对数 "),
    (r"\\lg", " 常用对数 "),
    (r"\\log", " 对数 "),
    (r"\\lim", " 极限 "),
    (r"\\max", " 最大值 "),
    (r"\\min", " 最小值 "),
    (r"\\vec\s*\{([^{}]*)\}", r" 向量 \1 "),
    (r"\\overline\s*\{([^{}]*)\}", r" \1 "),
    (r"\\text\s*\{([^{}]*)\}", r" \1 "),
    (r"\\mathrm\s*\{([^{}]*)\}", r" \1 "),
    (r"\\left|\\right", " "),
    (r"\\[,;:! ]|\\quad|\\qquad", " "),
    (r"\\%", " 百分之 "),
]
_SYMBOL_SPOKEN = {
    "≤": "小于等于", "≥": "大于等于", "≠": "不等于", "≈": "约等于", "±": "正负",
    "×": "乘", "·": "乘", "÷": "除以", "π": "派", "∠": "角", "△": "三角形",
    "∞": "无穷", "∈": "属于", "⊆": "包含于", "⊂": "包含于", "∪": "并", "∩": "交",
    "∅": "空集", "∴": "所以", "∵": "因为", "°": "度", "²": "的平方", "³": "的立方",
    "−": "-", "–": "-",
}


def _sup_repl(m: re.Match[str]) -> str:
    exp = (m.group(1) if m.group(1) is not None else m.group(2) or "").strip()
    exp = exp.replace("−", "-").replace("–", "-")
    exp = re.sub(r"\\cdot|\\times|\*", "乘", exp)
    exp = re.sub(r"\\[A-Za-z]+", "", exp).replace("{", "").replace("}", "")
    if exp == "2":
        return " 的平方"
    if exp == "3":
        return " 的立方"
    if exp in ("-1", "+1"):
        return " 的负一次方" if exp == "-1" else " 的一次方"
    exp = exp.replace("-", "负").replace("+", "加")
    exp = re.sub(r"\s+", " ", exp).strip()
    return f" 的 {exp} 次方" if exp else ""


def to_spoken(text: str) -> str:
    """把提示整理成适合本机 TTS 的口语句子（去掉 LaTeX、符号，数学式转中文读法）。"""
    s = str(text or "")
    s = re.sub(r"```widget[ \t]*\n[\s\S]*?```", " ", s)
    s = re.sub(r"【诊断】[^\n]*", " ", s)
    s = re.sub(r"【停顿】[^\n]*", " ", s)
    s = re.sub(r"【口播】\s*", " ", s)
    s = re.sub(r"【提示[^】]*】\s*", " ", s)
    s = s.replace("**", "").replace("`", "")
    # 圈号：①→第1点
    for i, ch in enumerate("①②③④⑤⑥⑦⑧⑨⑩", 1):
        s = s.replace(ch, f" 第{i}点 ")
    # 度数：^\circ / ^{\circ}
    s = re.sub(r"\^\s*(?:\{\s*\\circ\s*\}|\\circ)", " 度 ", s)
    # 分式 / 根号（循环处理简单嵌套）
    for _ in range(3):
        s2 = re.sub(r"\\d?frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r" \1 除以 \2 ", s)
        if s2 == s:
            break
        s = s2
    s = re.sub(r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}", r" \1 次根号 \2 ", s)
    s = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r" 根号 \1 ", s)
    # 上标：^2 / ^{2} / ^{-bt} / ^{x+1}
    s = re.sub(r"\^\s*(?:\{([^{}]*)\}|(-?[0-9A-Za-z]+))", _sup_repl, s)
    # 下标：x_1 / x_{n}
    s = re.sub(r"_\s*(?:\{([^{}]*)\}|([0-9A-Za-z]+))",
               lambda m: " 下标 " + ((m.group(1) if m.group(1) is not None else m.group(2) or "").strip()), s)
    # 常见 LaTeX 命令
    for pat, rep in _COMMAND_SPOKEN:
        s = re.sub(pat, rep, s, flags=re.I if pat in (r"\\sin", r"\\cos", r"\\tan", r"\\ln", r"\\lg", r"\\log", r"\\lim", r"\\max", r"\\min") else 0)
    # 符号与希腊字母
    for a, b in _SYMBOL_SPOKEN.items():
        s = s.replace(a, b)
    for a, b in _GREEK_SPOKEN.items():
        s = s.replace(a, b)
    s = s.replace("$", "").replace("\\", " ")
    s = s.replace("{", " ").replace("}", " ")
    s = s.replace("&", " ").replace("%", " 百分之 ")
    s = s.replace("=", " 等于 ").replace("+", " 加 ")
    # 减号：两侧都是量时读“减”，单独出现读“负”
    s = re.sub(r"(?<=[0-9A-Za-z）\)\]])[-−](?=[0-9A-Za-z（\(\[A-Za-z])", " 减 ", s)
    s = re.sub(r"[-−]", " 负 ", s)
    s = s.replace("<", " 小于 ").replace(">", " 大于 ")
    s = re.sub(r"[「」“”『』《》]", "", s)
    s = re.sub(r"[*#>`|]", "", s)
    s = re.sub(r"^[\s，,。；;：:]+", "", s)
    s = re.sub(r"[\s，,；;：:]+$", "", s)
    # 兜底：任何漏网的 LaTeX 命令名都不读出来
    s = re.sub(r"\\[A-Za-z]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 180:
        s = s[:179].rstrip() + "…"
    return s


def _spoken_fallback(raw_hint: str) -> str:
    """没有【口播】时的兜底：把提示转口语；若仍像公式代码，则只取第一句中文并删掉不可读片段。"""
    out = to_spoken(raw_hint)
    if not re.search(r"(?:cdot|frac|sqrt|begin|end|mathrm|overline|[\\^_{}])", out, flags=re.I):
        return out
    # 仍有不可读代码：按中文分句截第一段，并删掉带英文字母/符号的片段
    first = re.split(r"[。！？；]", out, maxsplit=1)[0].strip()
    parts = [p.strip() for p in re.split(r"[，,]", first) if p.strip()]
    keep = [p for p in parts if len(re.findall(r"[\u4e00-\u9fff]", p)) >= max(2, len(p) // 3)]
    return "，".join(keep) or first


def voice_text(raw_answer: str) -> str:
    """抽出一句可读引导用于朗读（TTS 已默认关闭，仅作旧记录兼容，不依赖【口播】）。

    顺序：管道 JSON speak/say → 旧【提示】标签内容 → 题干之后第一段自然正文。
    """
    s = str(raw_answer or "").strip()
    if not s:
        return ""
    obj = _parse_pipe_json(s)
    if obj:
        return to_spoken(str(obj.get("speak") or obj.get("say") or "").strip())
    m = re.search(r"【提示[^】]*】\s*(.+?)(?=\n\s*【|\n\s*###|\Z)", s, flags=re.S)
    if m:
        hint = _strip_legacy_labels(_drop_admin_lines(m.group(1).strip().strip("「」“”\"'")))
        return _spoken_fallback(hint)
    body = strip_region(s)
    body = _strip_legacy_labels(_drop_admin_lines(body))
    paras = [p.strip() for p in body.splitlines() if p.strip()]
    paras = [p for p in paras if not p.startswith("【题干】") and not p.startswith("```")]
    if paras:
        return _spoken_fallback(paras[0])
    return ""


def stats() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, info in SUBJECTS.items():
        p = Path(info["skill"])
        out[key] = {"skill": str(p), "exists": p.exists(), "chars": len(_read(p))}
    return out


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "第17题已知函数 f(x)=x^3-3x，求过点(-1,-1)的切线方程，我不会"
    block, meta = prompt_block(q)
    print("query:", q)
    print("meta:", meta)
    print("block chars:", len(block))
    print(block[:1200])
