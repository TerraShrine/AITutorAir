#!/usr/bin/env python3
"""r11 界面自检门禁（发布阻塞门禁，不再只看“离屏截图 PASS”）。

对“真实打包的 AITutorAir.app”（Contents/MacOS/launcher → tutor/board.py，离屏 Qt 平台）在多个窗口尺寸与
多个合成场景（课堂 教+问+同学小π+互动组件 / 当场批改 quiz_card / 静默 standby / 状态机解答命中）下：
  1) 采集真实窗口截图 + `ui_gate_probe.collect()` 的几何/DOM 探针（board.py 的 AI_FUZHU_GUI_DUMP 输出里的 "gate"）；
  2) 断言：中缝无滚动无横向裁切；按钮/复选框/下拉/提示文字按真实字体宽度不截断；状态机 10 节点全在卡片内、
     前后台标签与耗时胶囊宽度在各自列宽内；三卡/白板在窗口内；白板互动组件不被任何祖先容器裁切、range 等控件
     完整在组件内；正文非空；
  3) 像素级复核已采集 PNG：从截图裁出状态机卡片，检查右列（后台节点/标签）与底部（暂停/错误）有墨迹、
     右边界 1px 无墨迹（没有裁到一半的字）；扫描准备发布的截图，任一失败 → 退出码 1 阻塞发布。
用法：
  .venv/bin/python tools/r11_ui_gate.py --run            # 跑全部门禁（多尺寸×场景）
  .venv/bin/python tools/r11_ui_gate.py --scan a.png b.png --dump a.png.dump.json
结果写到 docs/launch/evidence/r12_ui_gate_report.json（release 证据）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
APP_LAUNCHER = ROOT / "tutor" / "build" / "AITutorAir.app" / "Contents" / "MacOS" / "launcher"
EVID = ROOT / "docs" / "launch" / "evidence"
EVID.mkdir(parents=True, exist_ok=True)

# 常见真实窗口尺寸（不是物理屏尺寸，而是窗口内容尺寸；覆盖 1440×900 / 1512×982 / 1600×1000 / 2400×1080 桌面上的默认窗口）
# 覆盖：1440×900 / 1512×982 / 1600×1000 / 2400×1080 桌面的“默认窗口”（宽 min(1000,屏-80)，高 min(1068,屏-80)）
# 以及最大化（= 屏幕尺寸）后的整屏窗口；1000x1068 为设计基准窗口。
SIZES = ["1000x820", "1000x902", "1000x920", "1000x1000", "1000x1068", "1440x900", "1512x982", "1600x1000", "2400x1080"]
ALL_SCENES_SIZES = {"1000x820", "1000x902", "1000x1068", "1440x900", "1512x982", "2400x1080"}
SCENES = ["classroom", "grade", "standby", "solving_ms"]


def _check(name: str, cond: bool, detail: str, fails: list[str], notes: list[str]) -> None:
    if cond:
        notes.append(f"PASS {name}：{detail}")
    else:
        fails.append(f"FAIL {name}：{detail}")


def _ink_stats(img: Image.Image, rect: list[int]) -> dict:
    """在窗口截图上按矩形统计墨迹（暗像素）分布。"""
    x, y, w, h = rect
    W, H = img.size
    box = (max(0, x), max(0, y), min(W, x + w), min(H, y + h))
    crop = img.crop(box).convert("L")
    px = crop.load()
    cw, ch = crop.size
    if cw < 8 or ch < 8:
        return {"ok": False}
    def dark_ratio(x0, x1, y0, y1, thr=150):
        n = d = 0
        for yy in range(int(y0), int(y1)):
            for xx in range(int(x0), int(x1)):
                n += 1
                if px[xx, yy] < thr:
                    d += 1
        return d, n
    rd, rn = dark_ratio(cw * 0.62, cw - 2, 0, ch)
    bd, bn = dark_ratio(0, cw, ch - 48, ch, thr=185)
    ed, en = dark_ratio(cw - 2, cw, 0, ch)
    td, tn = dark_ratio(0, cw, 0, 16)
    return {"ok": True, "right_dark": rd, "right_n": rn, "bottom_dark": bd, "bottom_n": bn,
            "edge_dark": ed, "top_dark": td, "size": [cw, ch]}


def pixel_checks(png: Path, dump: dict) -> tuple[list[str], list[str], dict]:
    fails: list[str] = []
    notes: list[str] = []
    img = Image.open(png).convert("RGB")
    gate = dump.get("gate") or {}
    rects = gate.get("rects") or {}
    flow_rect = rects.get("stage_flow") or dump.get("stageflow_rect")
    st: dict = {"png": str(png), "png_size": list(img.size)}
    if flow_rect:
        stats = _ink_stats(img, flow_rect)
        st["stageflow_ink"] = stats
        _check(f"{png.name}·状态机右列有墨迹(后台节点/标签)", stats.get("ok") and stats.get("right_dark", 0) >= 120,
               f"right_dark={stats.get('right_dark')}/{stats.get('right_n')}", fails, notes)
        _check(f"{png.name}·状态机底部有墨迹(暂停/错误)", stats.get("ok") and stats.get("bottom_dark", 0) >= 40,
               f"bottom_dark={stats.get('bottom_dark')}/{stats.get('bottom_n')}", fails, notes)
        _check(f"{png.name}·状态机右边界未被裁到半字", stats.get("ok") and stats.get("edge_dark", 0) <= 2,
               f"edge_dark={stats.get('edge_dark')}（右 2px 列暗像素数）", fails, notes)
    return fails, notes, st


def gate_checks(dump: dict, scene: str) -> tuple[list[str], list[str], dict]:
    fails: list[str] = []
    notes: list[str] = []
    gate = dump.get("gate") or {}
    st: dict = {}
    _check("gate.probe 存在", bool(gate.get("ok")), str(gate.get("error") or "ok"), fails, notes)
    if not gate.get("ok"):
        return fails, notes, st
    rects = gate.get("rects", {})
    checks = gate.get("checks", {})
    for k, v in checks.items():
        _check(f"几何 {k}", bool(v), f"rect={rects.get(k.replace('_in_rail', '').replace('_in_window', ''))}", fails, notes)
    rsmax = gate.get("rail_scroll_max", 0)
    _check("中缝无纵向滚动（全部控件一屏可见）", rsmax == 0, f"rail_scroll_max={rsmax}", fails, notes)
    for name, fit in (gate.get("text_fit") or {}).items():
        _check(f"文字完整不截断 {name}", not fit.get("clipped"),
               f"“{fit.get('text')}” 宽 {fit.get('advance')}px / 可用 {fit.get('avail')}px", fails, notes)
    fl = gate.get("flow") or {}
    if fl:
        st["flow"] = fl
        _check("状态机 10 节点几何", fl.get("nodes_count") == 10 and all(fl.get("node_inside", {}).values()),
               f"nodes={fl.get('nodes_count')} inside={sum(1 for v in fl.get('node_inside', {}).values() if v)}/{len(fl.get('node_inside', {}))}", fails, notes)
        _check("状态机卡片宽度≥最小宽且≥280", fl.get("size", [0])[0] >= 280 and fl.get("size", [0])[0] >= fl.get("min_width", 0),
               f"size={fl.get('size')} min_w={fl.get('min_width')}", fails, notes)
        _check("前台标签/子态不截断", fl.get("front_label_max_px", 0) <= fl.get("front_label_room_px", 0) and
               fl.get("front_sub_max_px", 0) <= fl.get("front_label_room_px", 0),
               f"label {fl.get('front_label_max_px')}px / sub {fl.get('front_sub_max_px')}px / 可用 {fl.get('front_label_room_px')}px", fails, notes)
        _check("后台标签列宽足够（静默准备/已备思路）", fl.get("back_label_max_px", 0) <= 80,
               f"back_label_max={fl.get('back_label_max_px')}px", fails, notes)
        _check("耗时胶囊宽度适配列宽", bool(fl.get("edge_labels_fit")),
               f"label_w={fl.get('edge_label_w')} room={fl.get('front_label_room_px')}", fails, notes)
        _check("状态机行高 ≥ 30（节点+标签不挤）", fl.get("row_h", 0) >= 30.0, f"row_h={fl.get('row_h')}", fails, notes)
        _check("状态机全局节点标签有足够宽度（暂停 / 错误 文字不被裁空）",
               fl.get("global_label_room_px", 0) >= fl.get("global_label_max_px", 999),
               f"room={fl.get('global_label_room_px')}px need={fl.get('global_label_max_px')}px", fails, notes)
    sl = gate.get("settings_link_info") or {}
    if sl:
        st["settings_link_info"] = sl
        _check("顶栏“模型 / 语言…”入口可见、可点且提示完整",
               bool(sl.get("visible") and sl.get("enabled") and sl.get("text") and len(str(sl.get("tooltip") or "")) >= 8),
               json.dumps(sl, ensure_ascii=False), fails, notes)
    # r12：右侧题干区域必须真的显示了裁图（非空白占位）
    st["region_has_pixmap"] = bool(dump.get("region_has_pixmap"))
    _check("右侧题干区域已显示裁图（非空白占位）", bool(dump.get("region_has_pixmap")),
           f"region_has_pixmap={dump.get('region_has_pixmap')} badge={dump.get('region_badge')}", fails, notes)
    web = gate.get("web") or {}
    if not web:
        # 用户实测漏洞：真实 App 正在运行时共享 QWebEngine profile 会渲染空白、web 探针缺失，
        # 旧逻辑 `if web:` 直接跳过所有白板断言导致“空白白板也 PASS”。现在 web 缺失一律 FAIL。
        _check("白板 DOM 探针 web 可用（缺失=空白页/共享 profile 冲突，禁止假通过）", False,
               f"web_raw={gate.get('web_raw')!r}", fails, notes)
        return fails, notes, st
    st["web"] = web
    _check("白板正文非空", web.get("ansLen", 0) > (8 if scene == "standby" else 40),
           f"ansLen={web.get('ansLen')} blocks={web.get('blocks')}", fails, notes)
    ws = web.get("widgets") or []
    if scene in ("classroom", "grade", "standby", "solving_ms"):
        _check("互动组件已挂载（≥1）", len(ws) >= 1, f"widgets={len(ws)}", fails, notes)
    for w in ws:
        _check(f"组件#{w.get('i')} 不被内部裁切", not w.get("internalClip"),
               f"scrollH={w.get('scrollH')} clientH={w.get('clientH')}", fails, notes)
        _check(f"组件#{w.get('i')} 不被祖先容器裁切", not w.get("cutByAncestors"),
               json.dumps(w.get("cutByAncestors"), ensure_ascii=False), fails, notes)
        _check(f"组件#{w.get('i')} 控件完整在组件内", w.get("ctrlOutside", 0) == 0 and w.get("rangeOutside", 0) == 0,
               f"controls={w.get('controls')} outside={w.get('ctrlOutside')} rangeOutside={w.get('rangeOutside')} detail={w.get('ctrlOutsideDetail')}", fails, notes)
        _check(f"组件#{w.get('i')} 完整在截图视口内（不被滚出/裁切）", bool(w.get("inView")),
               f"rect={w.get('rect')} inView={w.get('inView')} scrollTop={web.get('scrollTop')}", fails, notes)
    os_ = web.get("oneScreen") or {}
    _check("白板内容一屏可见（fitOneScreen fits）", bool(os_.get("fits")),
           f"oneScreen={os_} scrollH={web.get('scrollH')} clientH={web.get('clientH')} scrollTop={web.get('scrollTop')} class={web.get('answerClass')}", fails, notes)
    need_marks = {
        "classroom": ["【教】", "【问】", "【同学·小π】"],
        "standby": ["【教】", "【问】", "【同学·小π】"],
        "solving_ms": ["【教】", "【问】", "【同学·小π】"],
        "grade": ["【批改】", "【错因】", "【下一步】"],
    }.get(scene, [])
    marks = web.get("marks") or {}
    for m in need_marks:
        info = marks.get(m) or {}
        _check(f"关键内容在截图视口内可见 {m}", bool(info.get("found") and info.get("visible")),
               f"{json.dumps(info, ensure_ascii=False)} viewport={web.get('viewport')} scrollTop={web.get('scrollTop')}", fails, notes)
    _check("白板无 JS 组件错误", not web.get("errs"), str(web.get("errs")), fails, notes)
    return fails, notes, st


def _run_one_once(size: str, scene: str, outdir: Path) -> tuple[list[str], list[str], dict]:
    scene_json = ROOT / "tools" / "r11_scenes" / f"{scene}.json"
    if not scene_json.is_file():
        return [f"FAIL 场景文件缺失 {scene_json}"], [], {}
    dump_path = outdir / f"{scene}_{size}.json"
    for _old in (dump_path, dump_path.with_suffix(".png")):
        try:
            _old.unlink()
        except FileNotFoundError:
            pass
    # r12：每次运行使用隔离的 HOME / XDG / Chromium user-data-dir。
    # 真实 AITutorAir.app 正在运行时，QWebEngine 默认 profile 被占用会渲染空白且 web 探针缺失；
    # 隔离后离屏实例稳定渲染（可与正在运行的真实 App 并行做门禁）。
    iso = outdir / f"iso_{scene}_{size}"
    if iso.exists():
        shutil.rmtree(iso, ignore_errors=True)
    iso_home = iso / "home"
    iso_home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({
        "HOME": str(iso_home),
        "XDG_CONFIG_HOME": str(iso_home / ".config"),
        "XDG_CACHE_HOME": str(iso_home / ".cache"),
        "XDG_DATA_HOME": str(iso_home / ".local" / "share"),
        "QTWEBENGINE_DISABLE_SANDBOX": "1",
        "QT_QPA_PLATFORM": "offscreen",
        "QTWEBENGINE_CHROMIUM_FLAGS": f"--disable-gpu --user-data-dir={iso / 'chromium'} --disk-cache-size=1",
        "AI_FUZHU_NO_ENGINE": "1", "AI_FUZHU_WIN_SIZE": size, "AI_FUZHU_GUI_DEMO_JSON": str(scene_json),
        "AI_FUZHU_GUI_DUMP": str(dump_path), "AI_FUZHU_SMOKE_MS": "8000", "AI_FUZHU_GATE_QUIT": "1", "AI_FUZHU_NO_PREVIEW_CACHE": "1",
    })
    cmd = [str(APP_LAUNCHER)] if APP_LAUNCHER.is_file() else [sys.executable, str(ROOT / "tutor" / "board.py")]
    t0 = time.time()
    logf = outdir / f"{scene}_{size}.log"
    try:
        # 不能用 capture_output：Chromium 子进程会继承管道导致 wait 挂死；输出写文件
        with open(logf, "w", encoding="utf-8") as lf:
            subprocess.run(cmd, env=env, stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, timeout=75)
    except Exception as exc:
        return [f"FAIL 启动 {size}/{scene}: {type(exc).__name__}: {exc}"], [], {}
    dt = round(time.time() - t0, 1)
    if not dump_path.is_file():
        return [f"FAIL {size}/{scene} 未产出 dump（{dt}s；launcher={APP_LAUNCHER.is_file()}）"], [], {}
    dump = json.loads(dump_path.read_text(encoding="utf-8"))
    png = dump_path.with_suffix(".png")
    fails, notes, st = gate_checks(dump, scene)
    if png.is_file():
        f2, n2, st2 = pixel_checks(png, dump)
        fails += f2
        notes += n2
        st.update(st2)
    else:
        fails.append(f"FAIL {size}/{scene} 未产出截图")
    st.update({"size": size, "scene": scene, "seconds": dt, "dump": str(dump_path), "png": str(png)})
    return fails, notes, st



def run_one(size: str, scene: str, outdir: Path) -> tuple[list[str], list[str], dict]:
    """单次离屏实例偶发 QWebEngine 渲染进程冷启动/抢占失败（web=None、未产出截图、demo 未落地 ansLen=0）时，
    用全新的隔离 HOME/user-data-dir 重跑至多 3 次；只有真正渲染成功并通过全部断言才 PASS，绝不跳过断言。"""
    last = ([], [], {})
    for attempt in range(3):
        f, n, st = _run_one_once(size, scene, outdir)
        last = (f, n, st)
        joined = " ".join(f)
        transient = ("web 可用" in joined or "未产出截图" in joined or "ansLen=0" in joined)
        if not f or not transient:
            if attempt:
                st["retries"] = attempt
            return f, n, st
        print(f"  retry {attempt + 1} {size}/{scene}（瞬时渲染失败：{f[:1]}）", flush=True)
    return last


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--scan", nargs="*", default=[])
    ap.add_argument("--dump", default="")
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--scenes", default=",".join(SCENES))
    ap.add_argument("--outdir", default="")
    args = ap.parse_args()

    # 1) 扫描已产出的发布截图（必须带同名 .dump.json 才能做几何+像素核对）
    scan_fail: list[str] = []
    scan_notes: list[str] = []
    if args.scan:
        for p in args.scan:
            pp = Path(p)
            if not pp.is_file():
                scan_fail.append(f"FAIL 截图不存在 {pp}")
                continue
            dp = Path(args.dump) if args.dump else pp.with_suffix(".png.dump.json")
            if not dp.is_file():
                scan_fail.append(f"FAIL 截图缺少探针 dump：{pp}（需用 AI_FUZHU_GUI_DUMP 同源生成）")
                continue
            dump = json.loads(dp.read_text(encoding="utf-8"))
            f, n, _ = gate_checks(dump, str(dump.get("scene") or ""))
            f2, n2, _ = pixel_checks(pp, dump)
            scan_fail += f + f2
            scan_notes += n + n2
            print(("PASS " if not (f + f2) else "FAIL ") + pp.name, flush=True)
    if not args.run:
        for x in scan_notes:
            print(" ", x)
        for x in scan_fail:
            print(" ", x)
        print(f"SCAN RESULT: {'PASS' if not scan_fail else 'FAIL'} ({len(args.scan)} 张)")
        return 0 if not scan_fail else 1

    outdir = Path(args.outdir) if args.outdir else Path(tempfile.mkdtemp(prefix="r11_ui_gate_"))
    outdir.mkdir(parents=True, exist_ok=True)
    report = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
              "app": str(APP_LAUNCHER.relative_to(ROOT)) if APP_LAUNCHER.is_file() else "tutor/board.py",
              "app_exists": APP_LAUNCHER.is_file(), "results": [], "fails": [], "notes": []}
    all_scenes = [s for s in args.scenes.split(",") if s]
    for size in [s for s in args.sizes.split(",") if s]:
        use_scenes = all_scenes if (size in ALL_SCENES_SIZES or len(all_scenes) == 1) else [all_scenes[0]]
        for scene in use_scenes:
            f, n, st = run_one(size, scene, outdir)
            report["results"].append({"size": size, "scene": scene, "pass": not f, "fails": f, "stats": st})
            report["fails"] += [f"{size}/{scene} {x}" for x in f]
            report["notes"] += [f"{size}/{scene} {x}" for x in n]
            print(("PASS " if not f else "FAIL ") + f"{size} / {scene} ({st.get('seconds', '?')}s)" + ("" if not f else " → " + "; ".join(f[:2])), flush=True)
    report["pass"] = not report["fails"]
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "r12_ui_gate_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"GATE RESULT: {'PASS' if report['pass'] else 'FAIL'}（{len(report['results'])} 组，失败 {len(report['fails'])} 项）→ {EVID / 'r12_ui_gate_report.json'}")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())