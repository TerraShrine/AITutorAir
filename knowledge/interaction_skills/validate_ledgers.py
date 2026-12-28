#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用 interaction ledger 校验脚本（数学 / 物理 / 化学 / 语文 / 英语 等 ledger 复用）。

用法：
    python3 validate_ledgers.py [ledger.json ...]

不传参数时，校验本目录下的 math_ledger.json。

校验项：
  1. JSON 可解析；条目为列表；
  2. id 全局唯一；
  3. 必填字段齐全（subject/subcategory/title/source/interaction/widget/params/
     skill_text/example/test/origin）；
  4. origin ∈ new_learned | inherited | self_derived；
  5. skill_text 不超过 60 字；source 四个子字段（project/url/ref/license）非空；
  6. 计数：new_learned 总数 ≥ ledger.target；子分类达到 ledger.minimums（若提供）；
  7. 额外输出两栏计数：new_learned（对比 target）与 inherited / self_derived；
  8. 按来源项目汇总 new_learned 贡献点数，便于核对来源证明。

退出码：0 全部通过；1 存在校验失败。
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = [
    "id", "subject", "subcategory", "title", "source", "interaction",
    "widget", "params", "skill_text", "example", "test", "origin",
]
SOURCE_FIELDS = ["project", "url", "ref", "license"]
ORIGINS = ("new_learned", "inherited", "self_derived")
SKILL_TEXT_MAX = 60
# 公开教材 / 词典 / 教辅类条目允许 url 留空（不复制正文，仅作教学引用）
PUBLIC_MATERIAL = ("教材", "词典", "手册", "辞书")

DEFAULT_MINIMUMS = {
    "函数": 10, "平面几何": 10, "立体几何": 10, "三角函数": 10, "解析几何": 10,
    "概率统计": 10, "数列": 10, "不等式": 10, "平面向量": 6, "导数与变化率": 8,
    "复数": 6, "集合与常用逻辑": 6,
}


def validate(path: Path) -> list[str]:
    """返回错误信息列表；空列表表示通过。"""
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"JSON 解析失败: {exc}"]

    entries = data.get("entries", [])
    if not isinstance(entries, list) or not entries:
        return ["entries 为空或不是列表"]

    target = int(data.get("target", 100))
    minimums = data.get("minimums") or DEFAULT_MINIMUMS

    ids = [e.get("id") for e in entries]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        errors.append(f"id 重复: {dup}")

    nl_by_sub: Counter = Counter()
    origin_counter: Counter = Counter()
    src_by_project: dict[str, Counter] = defaultdict(Counter)
    example_with_widget = 0

    for e in entries:
        eid = e.get("id", "?")
        for k in REQUIRED:
            if k not in e:
                errors.append(f"{eid} 缺必填字段: {k}")
        origin = e.get("origin")
        if origin not in ORIGINS:
            errors.append(f"{eid} origin 非法: {origin!r}")
        else:
            origin_counter[origin] += 1

        skill = e.get("skill_text", "")
        if isinstance(skill, str) and len(skill) > SKILL_TEXT_MAX:
            errors.append(f"{eid} skill_text 超过 {SKILL_TEXT_MAX} 字 ({len(skill)})")

        src = e.get("source", {})
        if not isinstance(src, dict):
            errors.append(f"{eid} source 不是对象")
        else:
            for k in SOURCE_FIELDS:
                if k == "url" and not src.get(k) and any(
                        m in src.get("project", "") for m in PUBLIC_MATERIAL):
                    continue
                if not src.get(k):
                    errors.append(f"{eid} source.{k} 为空")
            project = src.get("project", "?")
            if origin == "new_learned":
                if project.lower() in ("self", "自研") or "自研" in project:
                    errors.append(f"{eid} new_learned 不得记为 self/自研 来源")
                src_by_project[project]["new_learned"] += 1
            elif origin == "inherited":
                src_by_project[project]["inherited"] += 1
            else:
                src_by_project[project]["self_derived"] += 1

        if e.get("example", {}).get("widget_json"):
            example_with_widget += 1

        if origin == "new_learned":
            nl_by_sub[e.get("subcategory", "?")] += 1

    new_total = origin_counter["new_learned"]
    if new_total < target:
        errors.append(f"new_learned 总数 {new_total} < target {target}")

    for sub, need in minimums.items():
        got = nl_by_sub.get(sub, 0)
        if got < need:
            errors.append(f"子分类 {sub} new_learned={got} < 最低要求 {need}")

    # ---- 报告 ----
    print(f"\n=== {path.name} ===")
    print(f"条目总数: {len(entries)} | target: {target}")
    print(f"new_learned: {new_total}（{'≥' if new_total >= target else '<'} {target}） | "
          f"inherited: {origin_counter['inherited']} | self_derived: {origin_counter['self_derived']}")
    print("子分类 new_learned 计数:")
    for sub, need in minimums.items():
        print(f"  {sub}: {nl_by_sub.get(sub, 0)}（最低 ≥{need}）")
    extra_subs = [s for s in nl_by_sub if s not in minimums]
    for sub in extra_subs:
        print(f"  {sub}: {nl_by_sub[sub]}（未配置最低要求）")
    print(f"含完整 widget_json 示例: {example_with_widget}/{len(entries)}")
    print("来源项目 → 贡献点数:")
    for project, c in sorted(src_by_project.items(), key=lambda kv: -kv[1]["new_learned"]):
        print(f"  {project}: new_learned={c['new_learned']}, "
              f"inherited={c['inherited']}, self_derived={c['self_derived']}")

    return errors


def main(argv: list[str]) -> int:
    here = Path(__file__).resolve().parent
    raw = [Path(a) for a in argv] or sorted(here.glob("*_ledger.json"))
    paths = []
    for p in raw:
        # 兼容裸文件名：CWD 找不到时回退到脚本所在目录
        paths.append(p if p.exists() else here / p.name)
    all_errors: list[str] = []
    for p in paths:
        if not p.exists():
            all_errors.append(f"文件不存在: {p}")
            continue
        all_errors.extend(validate(p))

    if all_errors:
        print("\n❌ 校验未通过:")
        for err in all_errors:
            print(f"  - {err}")
        return 1
    print("\n✅ 全部 ledger 校验通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
