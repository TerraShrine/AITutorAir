#!/usr/bin/env python3
"""互动技能提示注入 + 学科默认互动兜底（r9·H11/H12/H7）。

数据源：`knowledge/interaction_skills/*_ledger.json`（全学科互动学习点台账）。
用途：
1. `prompt_block(question)`：把「本题最相关的互动组件 + 参数速查 + 对应互动技能一句话」注入 system prompt；
2. `fallback_widget(question)`：模型答案没有合法 ```widget 时，按学科挂载一个默认互动组件（标「示例互动」）；
3. `stats()`：供测试/文档统计（各科条目数、new_learned 数、组件类型清单）。

全部离线本地读取，不联网；台账缺失时优雅降级为空块（不影响解题）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

LEDGER_DIR = Path(__file__).resolve().parent.parent / "knowledge" / "interaction_skills"

# 各学科台账文件名与展示名
LEDGER_FILES = {
    "math": ("math_ledger.json", "数学"),
    "physics": ("physics_ledger.json", "物理"),
    "chemistry": ("chemistry_ledger.json", "化学"),
    "chinese": ("chinese_ledger.json", "语文"),
    "english": ("english_ledger.json", "英语"),
}

# 台账里的细粒度 `new:` id → 白板实际可渲染的 23 个新组件类型（+若干已有组件）
LEDGER_ALIAS: dict[str, str] = {
    # ---- 数学
    "new:sequence_board": "sequence_board", "new:unit_circle": "unit_circle",
    "new:dist_histogram": "dist_histogram", "new:scatter_regression": "scatter_regression",
    "new:vector_board": "vector_board", "new:complex_plane": "complex_plane",
    "new:feasible_region": "feasible_region", "new:venn_diagram": "venn_diagram",
    "new:geometry3d_section": "geometry3d",
    # ---- 物理
    "new:incline_plane": "mechanics_slope", "new:friction_block": "mechanics_slope",
    "new:action_reaction": "mechanics_slope", "new:vector_force": "mechanics_slope",
    "new:centripetal": "mechanics_slope", "new:connected_body": "mechanics_slope",
    "new:pulley_system": "mechanics_slope", "new:spring_mass": "mechanics_slope",
    "new:pendulum": "mechanics_slope", "new:coupled_pendulum": "mechanics_slope",
    "new:projectile": "projectile", "new:vertical_throw": "projectile",
    "new:collision": "collision", "new:ball_range": "collision", "new:impulse_graph": "collision",
    "new:circuit_builder": "circuit", "new:ohms_law": "circuit",
    "new:series_resistor": "circuit", "new:parallel_resistor": "circuit",
    "new:circuit_switch": "circuit", "new:capacitor": "circuit",
    "new:self_induction": "circuit", "new:ampere_rod": "circuit",
    "new:faraday": "circuit", "new:ac_generator": "circuit", "new:electron_beam": "circuit",
    "new:refraction": "optics_ray", "new:reflection": "optics_ray",
    "new:lens": "optics_ray", "new:thin_film": "optics_ray",
    "new:double_slit": "wave", "new:wave_interference": "wave", "new:doppler": "wave",
    "new:sound_wave": "wave", "new:standing_wave": "wave", "new:fourier": "wave",
    "new:chladni": "wave", "new:wave_propagation": "wave", "new:wave_superposition": "wave",
    "new:ideal_gas": "function_graph", "new:brownian": "function_graph",
    "new:entropy": "function_graph", "new:diffusion": "function_graph",
    "new:kepler_orbit": "function_graph", "new:grav_orbit": "function_graph",
    "new:relativity": "function_graph", "new:gravity_well": "function_graph",
    # ---- 化学
    "new:atomic_model": "atom_structure", "new:bonding": "atom_structure",
    "new:molecule3d": "geometry3d", "new:equilibrium": "equilibrium",
    "new:precipitation": "equilibrium", "new:titration_curve": "titration_curve",
    "new:acid_base": "titration_curve", "new:conductivity": "titration_curve",
    "new:solution_dilution": "titration_curve", "new:ion_coexistence": "titration_curve",
    "new:reaction_rate": "equilibrium", "new:energy_profile": "equilibrium",
    "new:crystal_cell": "geometry3d", "new:galvanic_cell": "electrochem",
    "new:electrolytic_cell": "electrochem", "new:electrode_map": "electrochem",
    "new:organic_model": "geometry3d", "new:trend_map": "periodic_table",
    # ---- 语文
    "new:poem_timeline": "poetry_timeline", "new:imagery_tag": "poetry_timeline",
    "new:author_card": "poetry_timeline", "new:work_dynasty": "poetry_timeline",
    "new:genre_filter": "poetry_timeline", "new:poem_reading": "poetry_timeline",
    "new:classical_word": "classical_word", "new:function_particle": "classical_word",
    "new:word_class": "classical_word", "new:sense_compare": "classical_word",
    "new:jiazi_flag": "classical_word", "new:translation_pair": "classical_word",
    "new:rhetoric_compare": "literary_tags", "new:paragraph_map": "literary_tags",
    "new:literature_card": "literary_tags", "new:emotion_curve": "literary_tags",
    "new:journey_map": "literary_tags", "new:evidence_card": "literary_tags",
    "new:couplet_match": "literary_tags", "new:syntax_reorder": "classical_word",
    "new:punctuation_drop": "classical_word", "new:idiom_match": "literary_tags",
    "new:idiom_tone": "literary_tags", "new:病句_flag": "literary_tags",
    "new:病句_fix": "literary_tags", "new:outline_drag": "flowchart",
    "new:argument_pair": "literary_tags", "new:opening_card": "literary_tags",
    "new:genre_graph": "poetry_timeline", "new:usage_choice": "literary_tags",
    "new:order_drag": "literary_tags", "new:glyph_pick": "classical_word",
    # ---- 英语
    "new:tense_lab": "tense_switch", "new:future_pick": "tense_switch",
    "new:voice_lab": "tense_switch", "new:tense_fill": "tense_switch",
    "new:signal_sort": "tense_switch", "new:tense_quiz": "tense_switch",
    "new:sentence_parts": "tense_switch", "new:pattern_pick": "tense_switch",
    "new:clause_splice": "tense_switch", "new:sentence_match": "tense_switch",
    "new:long_sentence": "tense_switch", "new:question_type": "tense_switch",
    "new:reading_strategy": "tense_switch", "new:writing_template": "tense_switch",
    "new:connector_sort": "tense_switch",
    "new:morpheme_split": "word_root", "new:word_family": "word_root",
    "new:semantic_field": "word_root", "new:word_match": "word_root",
    "new:flashcard_srs": "word_root", "new:phoneme_board": "word_root",
    "new:stress_pick": "word_root", "new:shadow_beat": "word_root", "new:dictation": "word_root",
    "new:dialogue_branch": "roleplay_dialog", "new:scenario_card": "roleplay_dialog",
    "new:roleplay_card": "roleplay_dialog", "new:dialogue_fill": "roleplay_dialog",
    "new:register_pick": "roleplay_dialog", "new:scene_label": "roleplay_dialog",
}

# 各学科默认兜底组件（模型未给合法 widget 时挂载「示例互动」）
SUBJECT_FALLBACK: dict[str, dict[str, Any]] = {
    "math": {"type": "function_graph", "title": "示例互动 · 函数图像",
             "functions": [{"expr": "x^2", "label": "y=x²", "color": "#2f6bff"}],
             "xrange": [-3, 3], "yrange": [-1, 9], "note": "拖动缩放看图像变化（示例互动）"},
    "physics": {"type": "mechanics_slope", "title": "示例互动 · 斜面受力", "note": "拖滑块改倾角/摩擦（示例互动）"},
    "chemistry": {"type": "chemistry_lab", "title": "示例互动 · 实验台", "preset": "free", "note": "点试剂瓶做实验（示例互动）"},
    "chinese": {"type": "poetry_timeline", "title": "示例互动 · 诗词时间线", "note": "点朝代/篇目看意象（示例互动）"},
    "english": {"type": "tense_switch", "title": "示例互动 · 时态切换", "note": "点时态看例句变化（示例互动）"},
}

# 各科新组件参数速查（给模型看的一行原文；字段以 widget 文件头为准）
WIDGET_HINTS: dict[str, list[str]] = {
    "math": [
        'unit_circle: {"type":"unit_circle","theta":30,"A":1,"omega":1,"phi":0}（θ 度；拖圆上点看 sin/cos 同步）',
        'sequence_board: {"type":"sequence_board","mode":"arithmetic|geometric|recurrence","a1":2,"d":1,"q":1.5,"p":1.5,"q2":0}',
        'dist_histogram: {"type":"dist_histogram","mode":"binomial|normal|frequency","n":10,"p":0.5,"mu":0,"sigma":1,"data":[4,7,9,6,3,2]}',
        'scatter_regression: {"type":"scatter_regression","points":[{"x":1,"y":2}],"showResiduals":true}',
        'vector_board: {"type":"vector_board","a":{"x":2,"y":1},"b":{"x":-1,"y":2},"lambda":1,"showDecomp":true}',
        'complex_plane: {"type":"complex_plane","z1":{"re":2,"im":1},"z2":{"re":1,"im":2},"n":2,"mode":"basic|power"}',
        'feasible_region: {"type":"feasible_region","constraints":[{"a":1,"b":1,"c":4,"op":"<="}],"c1":1,"c2":1,"maximize":true}',
        'venn_diagram: {"type":"venn_diagram","sets":2,"n":40,"A":18,"B":15,"AB":6,"cond":false}',
    ],
    "physics": [
        'mechanics_slope: {"type":"mechanics_slope","theta":30,"mu":0.2,"m":2,"F":0}（斜面受力/摩擦/牛二）',
        'projectile: {"type":"projectile","v0":12,"theta":45,"h":2}（平抛/斜抛）',
        'optics_ray: {"type":"optics_ray","mode":"refraction|tir|lens","n1":1.5,"n2":1.0,"theta1":45,"u":30,"f":10}',
        'wave: {"type":"wave","f":2,"A":18,"lambda":3,"shape":"sine|square|overlay"}',
        'collision: {"type":"collision","m1":2,"m2":1,"v1":3,"v2":-2,"e":0.8}（一维碰撞/动量/动能）',
        'circuit: {"type":"circuit","preset":"measure_R|measure_emf_r|lamp_vi|series|parallel","emf":3,"r":0.5,"R":5,"Rx":5}（已有）',
    ],
    "chemistry": [
        'atom_structure: {"type":"atom_structure","element":"Na","mode":"bohr|orbit"}（H C O Ne Na Mg Cl Ca Fe）',
        'equilibrium: {"type":"equilibrium","A0":1.0,"temp":25,"volume":1}（A⇌2B 简化模型，看 Q/K 与移动方向）',
        'electrochem: {"type":"electrochem","mode":"galvanic|electrolysis","pair":"zn_cu|fe_cu|nacl|cuso4"}',
        'titration_curve: {"type":"titration_curve","type":"strong_strong|weak_strong","V":0,"indicator":"phenolphthalein|methyl_orange"}',
        'chemistry_lab: {"type":"chemistry_lab","preset":"neutralization|cu_naoh|fe_scn|na_water|conc_h2so4|kmno4_o2|free"}（已有）',
        'periodic_table: {"type":"periodic_table","highlight":["Na","Cl"]}（已有）',
    ],
    "chinese": [
        'poetry_timeline: {"type":"poetry_timeline","eras":[{"id":"tang","name":"唐","works":[{"title":"登高","author":"杜甫","line":"无边落木萧萧下","images":["木"],"mood":"沉郁"}]}]}（缺省内置示例）',
        'classical_word: {"type":"classical_word","groups":[{"label":"实词","words":[{"word":"谢","senses":[{"pos":"动","meaning":"辞别","example":"…","source":"…"}]}]}]}（缺省内置示例）',
        'literary_tags: {"type":"literary_tags","segments":[{"id":"s1","text":"…"}],"tags":[{"id":"t1","label":"借景抒情","segments":["s1"],"explain":"…"}]}（缺省内置示例）',
        'flowchart: 思路步骤/文章结构（已有）',
    ],
    "english": [
        'tense_switch: {"type":"tense_switch","verb":"write","subject":"He"}（时态/句型切换，缺省内置例句表）',
        'word_root: {"type":"word_root","word":"unhappy"}（词根词缀拆解，缺省内置词表）',
        'roleplay_dialog: {"type":"roleplay_dialog","scene":"restaurant|directions"}（情景对话分支，缺省内置剧本）',
        'flowchart: 篇章结构（已有）',
    ],
}

_SUBJECT_RE: dict[str, re.Pattern[str]] = {
    "chinese": re.compile(r"(语文|古诗|诗词|文言|文言语|实词|虚词|修辞|成语|病句|作文|赏析|意象|诗人|词人|散文|阅读|鉴赏|默写)"),
    "english": re.compile(r"(英语|英文|english|时态|从句|单词|词汇|语法|读音|音标|词根|词缀|翻译|写作|作文|阅读|口语|对话|一般现在|一般过去|现在时|过去时|将来时|完成时|进行时|过去式|被动语态)",
                         re.IGNORECASE),
    "physics": re.compile(r"(物理|受力|斜面|摩擦力|牛顿|加速度|抛体|平抛|斜抛|动量|碰撞|电路|电阻|电压|电流|欧姆|电功率|透镜|折射|反射|全反射|临界角|波动|波长|声波|机械波|磁场|电场|洛伦兹|电磁感应|单摆|弹簧振子|功率|速度|位移)"),
    "chemistry": re.compile(r"(化学|元素|周期表|周期律|摩尔|溶液|浓度|滴定|中和|pH|反应速率|平衡|勒夏特列|电解|电池|原电池|氧化|还原|沉淀|气体|原子结构|电子层|电子排布|分子|化学键|晶体|晶胞|有机|官能团|实验|试剂)"),
    "math": re.compile(r"(数学|函数|方程|不等式|几何|向量|三角|数列|导数|概率|统计|分布|回归|韦恩|集合|复数|复数|线性规划|可行域|直线|圆|圆锥曲线|椭圆|双曲线|抛物线|立体|二面角|积分)"),
}


def subject_of(question: str, default: str | None = None) -> str | None:
    """按问题文本猜学科；都不命中返回 default。"""
    q = str(question or "")
    best: tuple[int, str] | None = None
    for subj, pat in _SUBJECT_RE.items():
        hits = len(pat.findall(q))
        if hits and (best is None or hits > best[0]):
            best = (hits, subj)
    if best:
        return best[1]
    return default


_CACHE: dict[str, list[dict[str, Any]]] = {}


def load_ledger(subject: str) -> list[dict[str, Any]]:
    if subject in _CACHE:
        return _CACHE[subject]
    fn = LEDGER_FILES.get(subject, (None, ""))[0]
    out: list[dict[str, Any]] = []
    if fn:
        try:
            data = json.loads((LEDGER_DIR / fn).read_text(encoding="utf-8"))
            ents = data.get("entries") if isinstance(data, dict) else data
            if isinstance(ents, list):
                out = [e for e in ents if isinstance(e, dict)]
        except Exception:
            out = []
    _CACHE[subject] = out
    return out


_SUBJECT_DEFAULT_TYPE = {"math": "function_graph", "physics": "mechanics_slope",
                         "chemistry": "chemistry_lab", "chinese": "literary_tags",
                         "english": "tense_switch"}


def map_widget(name: str, subject: str | None = None) -> str:
    """台账 widget 名 → 白板可渲染类型（未登记的细粒度 `new:` id 归到该学科默认互动组件）。"""
    n = str(name or "")
    if n in LEDGER_ALIAS:
        return LEDGER_ALIAS[n]
    if n.startswith("new:") and subject:
        return _SUBJECT_DEFAULT_TYPE.get(subject, "flowchart")
    return n


def _score(entry: dict[str, Any], question: str) -> int:
    q = str(question or "")
    text = " ".join(str(entry.get(k) or "") for k in ("subcategory", "title", "skill_text", "interaction"))
    text += " " + " ".join(str(p) for p in (entry.get("params") or []))
    score = 0
    # 2-gram 命中计分（中文按 2 字切）
    grams = set()
    for seg in re.findall(r"[\u4e00-\u9fff]+", text):
        for i in range(len(seg) - 1):
            grams.add(seg[i:i + 2])
    for w in re.findall(r"[A-Za-z]{3,}", text):
        grams.add(w.lower())
    ql = q.lower()
    for g in grams:
        if g and g in ql:
            score += 1
    return score


def prompt_block(question: str, subject: str | None = None, max_chars: int = 1400) -> str:
    """生成注入 system prompt 的「互动技能块」；无把握时返回空串（不打扰解题）。"""
    subj = subject or subject_of(question)
    if not subj:
        return ""
    hints = WIDGET_HINTS.get(subj) or []
    ents = load_ledger(subj)
    top: list[tuple[int, dict[str, Any]]] = []
    for e in ents:
        sc = _score(e, question)
        if sc >= 4:
            top.append((sc, e))
    top.sort(key=lambda x: -x[0])
    lines: list[str] = ["【互动技能（r9）：本题可优先选用的本地互动组件（纯离线，最多 1 个，放在答题最后 ```widget 代码块里）】"]
    lines.extend("- " + h for h in hints)
    if top:
        lines.append("参考技能（台账命中，按相关度取前 3 条；只借用法，不照抄示例题面）：")
        seen: set[str] = set()
        for _, e in top:
            w = map_widget(str(e.get("widget") or ""))
            key = (w, str(e.get("skill_text") or ""))
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"- [{w}] {str(e.get('skill_text') or e.get('title') or '').strip()[:90]}")
            if len(seen) >= 3:
                break
    else:
        # 未命中具体条目：列出该学科台账条目总数（让模型知道可用的组件范围）
        n_new = sum(1 for e in ents if str(e.get("origin") or "") == "new_learned")
        if ents:
            lines.append(f"（{LEDGER_FILES[subj][1]}互动技能台账共 {len(ents)} 条，其中新学 {n_new} 条；按上面组件参数挂载最贴合的那一个）")
    block = "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars].rstrip() + "\n…"
    return block


def prethink_block(question: str, subject: str | None = None, max_chars: int = 700) -> str:
    """H13：后台预思考延伸到互动——为预思考命中的题预排互动方案（学科 + 首选/备选组件 + 参数速查）。"""
    subj = subject or subject_of(question)
    if not subj:
        return ""
    hints = WIDGET_HINTS.get(subj) or []
    fb = fallback_widget(question, subject=subj)
    prim = str((fb or {}).get("type") or "flowchart")
    matched = [h for h in hints if prim in h]
    if not matched:
        matched = [f'{prim}: 通用组件（按题面传参；缺省即示例）']
    ordered = matched + [h for h in hints if prim not in h]
    alts = []
    for h in ordered[1:4]:
        alts.append(h.split(":", 1)[0].strip())
    lines = [
        "【后台已备互动方案（r9·H13：静默线在后台预排的互动；学生问“哪里看不懂/给我看”时，"
        "先用上面的已备提示，再把学生最新原话 + 最新题面 + 本学科互动技能发给线上模型，直接产出互动）】",
        f"- 学科：{LEDGER_FILES[subj][1]}；首选组件：{prim}；备选：{' / '.join(a for a in alts if a) or prim}",
    ]
    lines.extend("- " + h for h in ordered[:3])
    block = "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars].rstrip() + "\n…"
    return block


def fallback_widget(question: str, subject: str | None = None) -> dict[str, Any] | None:
    """模型答案没有合法 widget 时的学科默认互动组件（含「示例互动」标记）。"""
    subj = subject or subject_of(question)
    spec = SUBJECT_FALLBACK.get(subj or "")
    return dict(spec) if spec else None


LIVEBOOK_CATALOG_PATH = Path(__file__).resolve().parent / "livebook" / "catalog.json"
_LIVEBOOK_CACHE: list[dict[str, Any]] | None = None
_LB_SUBJECT = {"math": "数学", "physics": "物理", "chemistry": "化学", "english": "英语", "geography": "地理"}


def load_livebook_catalog() -> list[dict[str, Any]]:
    """加载内置 LiveBook 240 张活页目录（纯本地 JSON，失败时降级为空）。"""
    global _LIVEBOOK_CACHE
    if _LIVEBOOK_CACHE is not None:
        return _LIVEBOOK_CACHE
    try:
        data = json.loads(LIVEBOOK_CATALOG_PATH.read_text(encoding="utf-8"))
        ents = data.get("entries") if isinstance(data, dict) else data
        _LIVEBOOK_CACHE = [e for e in (ents or []) if isinstance(e, dict) and e.get("id")]
    except Exception:
        _LIVEBOOK_CACHE = []
    return _LIVEBOOK_CACHE


def _grams(text: str) -> set[str]:
    g: set[str] = set()
    for seg in re.findall(r"[\u4e00-\u9fff]+", str(text or "")):
        for i in range(len(seg) - 1):
            g.add(seg[i:i + 2])
    for w in re.findall(r"[A-Za-z]{3,}", str(text or "")):
        g.add(w.lower())
    return g


def livebook_matches(question: str, subject: str | None = None, limit: int = 3) -> list[tuple[int, dict[str, Any]]]:
    """按题面关键词匹配最贴近的 LiveBook 活页；无把握时返回空列表。"""
    ents = load_livebook_catalog()
    if not ents:
        return []
    q = str(question or "")
    qg = _grams(q)
    ql = q.lower()
    want_cn = _LB_SUBJECT.get(subject or "")
    out: list[tuple[int, dict[str, Any]]] = []
    for e in ents:
        if want_cn and e.get("subject") != want_cn:
            continue
        title = str(e.get("title") or "")
        sec = str(e.get("sec") or "")
        head = f"{title} {sec}"
        hg = _grams(head)
        score = 5 * len(qg & hg)
        if title and len(title) >= 2 and (title in q or (len(q) >= 4 and q in title)):
            score += 12
        kws = set(e.get("keywords") or [])
        score += min(8, len(qg & kws))
        # 同学科但题面未命中任何词时不给强推荐
        if score < 5:
            continue
        out.append((score, e))
    out.sort(key=lambda x: (-x[0], str(x[1].get("subject") or ""), str(x[1].get("id") or "")))
    return out[:limit]


def livebook_block(question: str, subject: str | None = None, max_chars: int = 680) -> str:
    """把本题最贴近的 LiveBook 3D/2D 活页注入提示词，让模型输出 livebook widget。"""
    subj = subject or subject_of(question)
    if subj not in ("math", "physics", "chemistry", "english"):
        return ""
    matches = livebook_matches(question, subject=subj, limit=3)
    lines: list[str] = [
        "【活页课本 · 3D/2D 互动实验（已内置 LiveBook 240 张本地活页；物理/化学/数学实验、装置读数、现象探究优先用）】",
        '- JSON：{"type":"livebook","title":"…","lesson":"课例id","book":"教材id","subject":"物理","note":"一句话说明怎么动手"}；放在答题最后的 ```widget 代码块，最多 1 个；点开就是可拖拽/可读数/先预测再动手的完整实验。',
    ]
    if matches:
        lines.append("本题可能匹配（优先选最贴近的 1 个，不要硬套）：")
        for sc, e in matches:
            summary = str(e.get("summary") or "").strip().replace("\n", " ")[:80]
            lines.append(
                f"- {e.get('id')}《{e.get('title')}》（{e.get('book_title')}·{e.get('fig')}）：{summary}"
            )
    else:
        lines.append("若题面有明显实验/装置/现象，谨慎选课例；没有贴切课例就用普通学科组件，不要编造 lesson id。")
    block = "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars].rstrip() + "\n…"
    return block


def stats() -> dict[str, Any]:
    out: dict[str, Any] = {"subjects": {}, "ledger_entries": 0, "new_learned": 0}
    for subj in LEDGER_FILES:
        ents = load_ledger(subj)
        new = sum(1 for e in ents if str(e.get("origin") or "") == "new_learned")
        out["subjects"][subj] = {"entries": len(ents), "new_learned": new}
        out["ledger_entries"] += len(ents)
        out["new_learned"] += new
    return out


if __name__ == "__main__":
    print(json.dumps(stats(), ensure_ascii=False, indent=2))
    for q in ("三角函数 y=sin x 图像", "斜面受力分析求加速度", "酸碱中和滴定曲线", "《登高》意象赏析", "一般现在时和过去时区别"):
        print("\nQ:", q, "→", subject_of(q))
        print(prompt_block(q)[:400])