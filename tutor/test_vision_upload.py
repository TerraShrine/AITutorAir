#!/usr/bin/env python3
"""离线自测：``vision_upload`` 整张 / 分块规划、overlap 钳制、覆盖边界、文本去重拼接、
超限自动回退分块。

运行：
    .venv/bin/python tutor/test_vision_upload.py

风格沿用 ``tutor/test_vision_region.py``：逐条打印 PASS/FAIL，任一失败退出码非 0。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tutor"))

import vision_upload as vu  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def _white(w: int, h: int) -> np.ndarray:
    return np.full((h, w, 3), 255, np.uint8)


def _noise(w: int, h: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (h, w, 3), dtype=np.uint8)


class _SizeLimit(Exception):
    def __init__(self, msg: str, status_code: int = 413):
        super().__init__(msg)
        self.status_code = status_code


class _GenericError(Exception):
    pass


def main() -> int:
    # ---------- 1. 小图：整张模式 ----------
    small = _white(400, 300)
    plan = vu.plan_uploads(small)
    check("小图阈值内 -> mode=whole", plan["mode"] == "whole", plan["reason"])
    whole_tile = plan["tiles"][0]
    check("整张 tile bbox 覆盖全图", whole_tile["bbox"] == [0, 0, 400, 300])
    check("整张 JPEG 非空", bool(whole_tile["jpeg"]), f"{len(whole_tile['jpeg'])}B")

    # ---------- 2. 像素阈值超限 -> 分块 ----------
    big = _noise(4000, 3000, seed=1)  # 12,000,000 像素 > 10,000,000
    plan_big = vu.plan_uploads(big)
    check("像素超限 -> mode=tiles", plan_big["mode"] == "tiles", plan_big["reason"])

    # ---------- 3. 字节阈值超限 -> 分块 ----------
    noisy = _noise(640, 480, seed=2)
    plan_bytes = vu.plan_uploads(noisy, max_single_bytes=128)
    check("整张 JPEG 字节超限 -> mode=tiles", plan_bytes["mode"] == "tiles",
          f"{len(vu.encode_jpeg(noisy))}B > 128B")

    # ---------- 4. overlap 钳制到 [0.15, 0.25] ----------
    p_low = vu.plan_uploads(big, overlap=0.05)
    check("overlap=0.05 钳制到 0.15", abs(p_low["overlap"] - 0.15) < 1e-9,
          f"{p_low['overlap']:.2f}")
    p_high = vu.plan_uploads(big, overlap=0.90)
    check("overlap=0.90 钳制到 0.25", abs(p_high["overlap"] - 0.25) < 1e-9,
          f"{p_high['overlap']:.2f}")
    p_mid = vu.plan_uploads(big, overlap=0.22)
    check("overlap=0.22 保留在区间内", abs(p_mid["overlap"] - 0.22) < 1e-9)

    # ---------- 5. 分块覆盖整图、边缘不遗漏 ----------
    plan_t = vu.plan_uploads(big, tile_w=1800, tile_h=1200, overlap=0.20)
    tiles = plan_t["tiles"]
    w, h = big.shape[1], big.shape[0]
    first = tiles[0]["bbox"]
    last = tiles[-1]["bbox"]
    check("首块从 (0,0) 起", first[0] == 0 and first[1] == 0, str(first))
    check("末块贴齐右/下边缘", last[2] == w and last[3] == h, str(last))

    # 相邻块横向/纵向均有重叠，且无间隙
    xs = sorted({t["bbox"][0] for t in tiles})
    ys = sorted({t["bbox"][1] for t in tiles})
    overlap_ok = True
    detail: list[str] = []
    for x1, x2 in zip(xs, xs[1:]):
        step = x2 - x1
        if step >= 1800:  # 无重叠
            overlap_ok = False
        detail.append(f"dx={step}")
    for y1, y2 in zip(ys, ys[1:]):
        if y2 - y1 >= 1200:
            overlap_ok = False
    check("相邻块存在重叠且无间隙", overlap_ok, ", ".join(detail))

    # 每块宽高不超过 tile 尺寸
    size_ok = all(t["bbox"][2] - t["bbox"][0] <= 1800 and
                  t["bbox"][3] - t["bbox"][1] <= 1200 for t in tiles)
    check("tile 宽高均不超过 tile_w/tile_h", size_ok)

    # ---------- 6. 3840×2160 横排长题图默认分块 ----------
    photo = _noise(3840, 2160, seed=3)
    plan_4k = vu.plan_uploads(photo)
    check("4K 像素未超 10M 时默认整张可上传", plan_4k["mode"] == "whole",
          f"{3840*2160} 像素")
    plan_4k_tiles = vu.plan_uploads(photo, force_tiles=True)
    check("4K 强制分块 -> 多块", len(plan_4k_tiles["tiles"]) > 1,
          f"tile_count={len(plan_4k_tiles['tiles'])}")
    check("4K 分块每块宽高达标",
          all(t["bbox"][2] - t["bbox"][0] <= 1800 and
              t["bbox"][3] - t["bbox"][1] <= 1200 for t in plan_4k_tiles["tiles"]))

    # ---------- 7. merge_tile_texts：相邻重复行去重 ----------
    tile_a = "12. 已知函数 f(x)=x²−2ax+3（a 为常数）\n(1) 求 f(x) 在 [0,3] 上的最小值"
    tile_b = "12. 已知函数 f(x)=x²−2ax+3（a 为常数）\n(1) 求 f(x) 在 [0,3] 上的最小值\n(2) 求实数 a 的取值范围"
    merged = vu.merge_tile_texts([tile_a, tile_b])
    merged_lines = merged.splitlines()
    check("相邻边界重复行被删除", len(merged_lines) == 3, str(merged_lines))
    check("重复行只保留一份", merged.count("12. 已知函数") == 1)
    check("新增小问 (2) 保留", any("(2)" in ln for ln in merged_lines))

    # ---------- 8. 题内相同但不相邻的行不被误删 ----------
    a2 = "① 先审清题干\n② 列出已知条件"
    b2 = "② 列出已知条件\n③ 检验结果\n① 先审清题干"
    merged2 = vu.merge_tile_texts([a2, b2])
    check("不相邻相同行保留（题内重复）", merged2.count("① 先审清题干") == 2,
          repr(merged2))

    # ---------- 9. 小问顺序保持、不丢行 ----------
    seq = vu.merge_tile_texts([
        "第 12 题\n(1) 第一小问",
        "第 12 题\n(1) 第一小问\n(2) 第二小问\n(3) 第三小问",
    ])
    order = [seq.find("(1)"), seq.find("(2)"), seq.find("(3)")]
    check("小问顺序保持", order[0] < order[1] < order[2], str(order))
    check("合并后不丢行", len(seq.splitlines()) == 4, str(seq.splitlines()))

    # ---------- 10. 重叠行版本不一致：保留更完整/更长版本 ----------
    a_short = "12. 已知 f(x)=x²−2ax+3"
    b_long = "12. 已知 f(x)=x²−2ax+3（a 为常数，定义域为全体实数）"
    merged3 = vu.merge_tile_texts([a_short, b_long])
    check("重叠行保留更长版本", "（a 为常数" in merged3 and len(merged3.splitlines()) == 1,
          repr(merged3))
    merged4 = vu.merge_tile_texts([b_long, a_short])
    check("更长版本在 A 侧时不被短版本覆盖", "（a 为常数" in merged4, repr(merged4))

    # ---------- 11. 标点 / 空白规范化后保守匹配 ----------
    a_p = "(1) 若 a=1，求最小值；"
    b_p = "(1) 若a=1 求最小值"
    merged5 = vu.merge_tile_texts([a_p, b_p, "(2) 求 a 的范围"])
    check("标点/空白差异视为同一重复行", len(merged5.splitlines()) == 2, repr(merged5))

    # ---------- 11b. 左右块头部重复行（重叠带在顶部）去重 ----------
    hh_a = "12. 已知函数 f(x)=x²−2ax+3\n(1) 求最小值"
    hh_b = "12. 已知函数 f(x)=x²−2ax+3\n(1) 求最小值\n(2) 求 a 的范围"
    merged_hh = vu.merge_tile_texts([hh_a, hh_b])
    check("左右块头部重复行被删除", len(merged_hh.splitlines()) == 3, str(merged_hh.splitlines()))

    # ---------- 11c. 左边缘半行（后缀）匹配，保留完整版本 ----------
    sf = vu.merge_tile_texts([
        "12. 已知函数 f(x)=x²−2ax+3（a 为常数）",
        "为常数）。",
    ])
    check("半行后缀匹配并保留完整版本", len(sf.splitlines()) == 1 and "12." in sf, repr(sf))

    # ---------- 12. 块内部相邻重复行不被去重 ----------
    a_inner = "重复行\n重复行\n第三行"
    merged6 = vu.merge_tile_texts([a_inner, "第三行"])
    check("块内部重复行保留", merged6.count("重复行") == 2, repr(merged6))

    # ---------- 13. 整张成功：不触发分块 ----------
    calls: list[tuple[int, str]] = []

    def ok_client(jpeg: bytes, prompt: str) -> str:
        calls.append((len(jpeg), prompt))
        return "整张 OCR 文本"

    out = vu.extract_whole_or_tiles(small, "抄题", ok_client)
    check("整张成功 -> mode=whole", out["mode"] == "whole")
    check("整张成功只调用一次回调", len(calls) == 1)
    check("whole_attempt 记录成功", out["whole_attempt"]["ok"] is True)
    check("整张文本透传", out["text"] == "整张 OCR 文本")

    # ---------- 14. 整张报 413 / too large -> 自动回退分块 ----------
    medium = _noise(1200, 900, seed=4)  # 像素阈值内，先尝试整张
    state = {"n": 0}

    def limit_then_ok(jpeg: bytes, prompt: str) -> str:
        state["n"] += 1
        if state["n"] == 1:
            raise _SizeLimit("image too large: payload 413", status_code=413)
        return f"分块 OCR 第{state['n']}块"

    out2 = vu.extract_whole_or_tiles(medium, "抄题", limit_then_ok)
    check("疑似超限 -> 自动回退 mode=tiles", out2["mode"] == "tiles", out2["reason"])
    check("回退记录 whole_attempt 失败", out2["whole_attempt"]["ok"] is False
          and out2["whole_attempt"]["mode"] == "fallback")
    check("分块文本已拼接", out2["text"] != "")
    check("分块逐块回调", len(out2["tile_texts"]) == len(out2["tiles"]))

    # 400 + size 关键词也算超限
    def limit400(jpeg: bytes, prompt: str) -> str:
        raise _SizeLimit("HTTP 400: image dimension exceeds limit", status_code=400)

    out3 = vu.extract_whole_or_tiles(small, "抄题", limit400)
    check("400 + dimension 关键词 -> 回退分块", out3["mode"] == "tiles")

    # ---------- 15. 非超限异常原样抛出 ----------
    def generic_client(jpeg: bytes, prompt: str) -> str:
        raise _GenericError("鉴权失败 401")

    raised = False
    try:
        vu.extract_whole_or_tiles(small, "抄题", generic_client)
    except _GenericError:
        raised = True
    check("非超限异常原样向上抛出", raised)

    # ---------- 16. force_tiles=True 小图也分块 ----------
    out4 = vu.extract_whole_or_tiles(small, "抄题", ok_client, force_tiles=True)
    check("force_tiles=True -> mode=tiles", out4["mode"] == "tiles")
    check("强制分块 tile_count>=1", len(out4["tiles"]) >= 1)

    # ---------- 17. ocr_tiles_with：单块失败隔离 ----------
    plan_one = vu.plan_uploads(small)

    def flaky_client(jpeg: bytes, prompt: str) -> str:
        raise _GenericError("单块网络抖动")

    results_tiles = vu.ocr_tiles_with(flaky_client, plan_one["tiles"])
    check("单块失败被记录 error", results_tiles[0]["error"] is not None)
    check("失败块文本为空", results_tiles[0]["text"] == "")

    # ---------- 汇总 ----------
    failed = [n for n, ok, _ in results if not ok]
    print("-" * 60)
    if failed:
        print(f"RESULT: FAIL  失败 {len(failed)} 项: {failed}")
        return 1
    print(f"RESULT: PASS  共 {len(results)} 项全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
