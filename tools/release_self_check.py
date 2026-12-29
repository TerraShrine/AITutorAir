#!/usr/bin/env python3
"""release_self_check.py — one-command release self-check (pre-release gate).

See docs/qa/RELEASE_SELF_CHECK.md for the authoritative checklist this script enforces.

Usage:
    .venv/bin/python tools/release_self_check.py --tag v0.1.0-r11
    .venv/bin/python tools/release_self_check.py --tag v0.1.0-r11 --run-gate   # + UI gate (slow, ~8 min)
    .venv/bin/python tools/release_self_check.py --tag v0.1.0-r11 --run-tests  # + core tests
    .venv/bin/python tools/release_self_check.py --tag v0.1.0-r11 --skip-scan  # skip screenshot rescan

It checks, for the given tag:
  1. version consistency  — App Info.plist, tutor/build_board_app.sh, pyproject.toml,
     CITATION.cff, CHANGELOG.md, README badges, llms.txt, release notes, git tag;
  2. QA report archived   — docs/qa/reports/<tag>.md exists and covers every checklist item
     (A1..G11), docs/qa/reports/<tag>_audit.md exists with PASS;
  3. UI gate report       — docs/launch/evidence/<rn>_ui_gate_report.json has pass=true,
     0 failed, relative app path and the required window sizes (optionally re-run with --run-gate);
  4. external screenshots — tools/r11_ui_gate.py --scan over the three full-window shots (unless --skip-scan);
  5. launch assets        — demo GIF/MP4/social preview/cards/screenshots/stateflow/press kit exist,
     GIF and MP4 durations agree (±2 s), media metadata captured in docs/qa/reports/<tag>.evidence.json;
  6. public-doc hygiene   — forbidden internal names / local absolute paths / keys, and
     relative markdown links resolve; release notes link the QA report;
  7. optional core tests with --run-tests.

Exit code 0 only when every check passes (RESULT: PASS). Any failure blocks the release.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QA_DIR = ROOT / "docs" / "qa"
REPORTS = QA_DIR / "reports"
EVIDENCE = ROOT / "docs" / "launch" / "evidence"

REQUIRED_SIZES = ["1440x900", "1512x982", "1600x1000", "2400x1080", "1000x820"]

# Checklist item ids that every report must mention (r12: A1..A16, B1..B7, C1..C5, D1..D6, E1..E6, F1..F13, G1..G11)
REQUIRED_ITEMS = (
    [f"A{i}" for i in range(1, 17)]
    + [f"B{i}" for i in range(1, 8)]
    + [f"C{i}" for i in range(1, 6)]
    + [f"D{i}" for i in range(1, 7)]
    + [f"E{i}" for i in range(1, 7)]
    + [f"F{i}" for i in range(1, 14)]
    + [f"G{i}" for i in range(1, 12)]
)

# Forbidden tokens in public docs. Kept as pieces so this script itself stays clean.
FORBIDDEN = [
    ("old project name", re.compile("mini" + "skydive", re.I)),
    ("old internal round name", re.compile(r"\b" + "K" + r"2\b")),
    ("local user path", re.compile(r"/Users/[A-Za-z0-9_.-]+/")),
    ("secret-like token", re.compile(r"sk-[A-Za-z0-9]{16,}")),
]

PUBLIC_DOC_GLOBS = [
    "README.md", "README.zh-CN.md", "CHANGELOG.md", "llms.txt", "CITATION.cff",
    "CONTRIBUTING.md", "pyproject.toml", "THIRD_PARTY_NOTICES.md",
]


def run(cmd, env=None, timeout=900):
    e = os.environ.copy()
    if env:
        e.update(env)
    p = subprocess.run(cmd, cwd=str(ROOT), env=e, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def git(*args):
    rc, out = run(["git", *args], timeout=60)
    return out.strip() if rc == 0 else ""


class Checker:
    def __init__(self, tag: str):
        self.tag = tag
        self.rn = tag[1:] if tag.startswith("v") else tag          # 0.1.0-r11
        self.short = self.rn.split("-")[-1]                        # r11
        self.results = []   # (area, name, ok, detail)
        self.assets = {}
        self.versions = {}

    def add(self, area, name, ok, detail=""):
        self.results.append({"area": area, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
        print(f"[{'PASS' if ok else 'FAIL'}] {area}: {name}" + (f" — {detail}" if detail else ""))

    # ---------- 1. versions ----------
    def check_versions(self):
        import plistlib
        tag, rn, short = self.tag, self.rn, self.short

        plist = ROOT / "tutor" / "build" / "AITutorAir.app" / "Contents" / "Info.plist"
        app_ver = app_build = None
        if plist.exists():
            try:
                d = plistlib.loads(plist.read_bytes())
                app_ver = d.get("CFBundleShortVersionString")
                app_build = str(d.get("CFBundleVersion"))
            except Exception as e:  # noqa: BLE001
                self.add("versions", "Info.plist readable", False, repr(e))
        else:
            self.add("versions", "Info.plist exists", False, str(plist.relative_to(ROOT)))
        self.versions["app"] = f"{app_ver} ({app_build})"

        script = (ROOT / "tutor" / "build_board_app.sh").read_text(encoding="utf-8", errors="replace")
        def _plist_line(key, val):
            return bool(val) and bool(re.search(rf"<key>{key}</key>\s*<string>{re.escape(val)}</string>", script))
        self.add("versions", "build_board_app.sh sets app version", _plist_line("CFBundleShortVersionString", app_ver), str(app_ver))
        self.add("versions", "build_board_app.sh sets build number", _plist_line("CFBundleVersion", app_build), str(app_build))

        py = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        m = re.search(r'^version\s*=\s*"([^"]+)"', py, re.M)
        pyv = m.group(1) if m else None
        self.versions["pyproject"] = pyv
        self.add("versions", "pyproject version == App version", pyv is not None and pyv == app_ver, f"{pyv} vs {app_ver}")

        cit = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        cv = re.search(r'^version:\s*"([^"]+)"', cit, re.M)
        cd = re.search(r'^date-released:\s*"([^"]+)"', cit, re.M)
        self.versions["citation"] = cv.group(1) if cv else None
        self.versions["date_released"] = cd.group(1) if cd else None
        self.add("versions", "CITATION version == release version", bool(cv) and cv.group(1) == rn, f"{self.versions['citation']} vs {rn}")

        ch = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first = next((l for l in ch.splitlines() if l.startswith("## ")), "")
        self.versions["changelog_top"] = first.strip()
        self.add("versions", "CHANGELOG top heading has tag", tag in first, first.strip())
        if cd and cd.group(1) and first:
            self.add("versions", "CHANGELOG date == CITATION date-released", cd.group(1) in first, f"{cd.group(1)} in '{first.strip()}'")
        if app_ver and first:
            self.add("versions", "CHANGELOG top heading has App version", app_ver in first, first.strip())

        for fn in ("README.md", "README.zh-CN.md"):
            t = (ROOT / fn).read_text(encoding="utf-8")
            self.add("versions", f"{fn} badge tag ({tag})", f"releases/tag/{tag}" in t)
            self.add("versions", f"{fn} links QA self-check checklist", "docs/qa/RELEASE_SELF_CHECK.md" in t)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.add("versions", "llms.txt mentions current short version", short in llms)
        self.add("versions", "CONTRIBUTING.md documents release self-check", "RELEASE_SELF_CHECK.md" in (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8"))
        rn_doc = ROOT / "docs" / "release_notes" / f"{tag}.md"
        if rn_doc.exists():
            t = rn_doc.read_text(encoding="utf-8")
            self.add("versions", "release notes exist & mention tag", tag in t, str(rn_doc.relative_to(ROOT)))
            self.add("versions", "release notes link QA self-check report",
                     f"../qa/reports/{tag}.md" in t or f"qa/reports/{tag}.md" in t)
            self.add("versions", "release notes link independent audit",
                     f"../qa/reports/{tag}_audit.md" in t or f"qa/reports/{tag}_audit.md" in t)
            self.add("versions", "release notes mention App version", bool(app_ver) and app_ver in t)
        else:
            self.add("versions", "release notes exist", False, str(rn_doc.relative_to(ROOT)))

        tags = git("tag", "--list", tag)
        self.add("versions", f"git tag {tag} exists locally", tags == tag, tags)

    # ---------- 2. QA reports ----------
    def check_reports(self):
        tag = self.tag
        rp = REPORTS / f"{tag}.md"
        if not rp.exists():
            self.add("qa", "self-check report exists", False, str(rp.relative_to(ROOT)))
        else:
            t = rp.read_text(encoding="utf-8")
            missing = [i for i in REQUIRED_ITEMS if not re.search(rf"\b{i}\b", t)]
            self.add("qa", "self-check report exists", True, str(rp.relative_to(ROOT)))
            self.add("qa", "self-check report covers every checklist item", not missing, f"missing={missing}")
            self.add("qa", "self-check report verdict PASS", bool(re.search(r"Verdict.*PASS", t, re.I)))
            self.add("qa", "self-check report links checklist", "RELEASE_SELF_CHECK.md" in t)
        ap = REPORTS / f"{tag}_audit.md"
        if ap.exists():
            t = ap.read_text(encoding="utf-8")
            self.add("qa", "independent audit report exists & PASS", "PASS" in t, str(ap.relative_to(ROOT)))
        else:
            self.add("qa", "independent audit report exists", False, str(ap.relative_to(ROOT)))
        chk = QA_DIR / "RELEASE_SELF_CHECK.md"
        self.add("qa", "authoritative checklist exists", chk.exists())
        if chk.exists():
            t = chk.read_text(encoding="utf-8")
            self.add("qa", "checklist has template / blocking / exemption sections",
                     all(k in t for k in ("报告模板", "阻塞规则", "豁免规则", f"reports/{tag}.md")))

    # ---------- 3. UI gate report ----------
    def check_gate(self, run_gate=False):
        short = self.short
        if run_gate:
            env = {"QT_QPA_PLATFORM": "offscreen", "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"}
            print("  running UI gate (this takes several minutes)…")
            rc, out = run([sys.executable, "tools/r11_ui_gate.py", "--run"], env=env, timeout=3600)
            self.add("gate", "UI gate re-run PASS", rc == 0 and "GATE RESULT: PASS" in out, out.strip().splitlines()[-1] if out.strip() else f"rc={rc}")
        gp = EVIDENCE / f"{short}_ui_gate_report.json"
        if not gp.exists():
            self.add("gate", "UI gate report exists", False, str(gp.relative_to(ROOT)))
            return
        try:
            rep = json.loads(gp.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            self.add("gate", "UI gate report parses", False, repr(e))
            return
        ok = rep.get("pass") is True
        fails = sum(len(r.get("fails", []) or []) for r in rep.get("results", []) or [])
        n = len(rep.get("results", []) or [])
        self.add("gate", "UI gate report pass=true & 0 fails", ok and fails == 0, f"groups={n} fails={fails} pass={rep.get('pass')}")
        app = str(rep.get("app", ""))
        self.add("gate", "gate ran packaged app, relative path", app and not app.startswith("/") and "AITutorAir.app" in app, app)
        sizes = set()
        for r in rep.get("results", []) or []:
            sz = r.get("size") or (r.get("stats", {}) or {}).get("size")
            if isinstance(sz, str):
                sizes.add(sz)
            elif isinstance(sz, (list, tuple)) and len(sz) == 2:
                sizes.add(f"{sz[0]}x{sz[1]}")
        miss = [s for s in REQUIRED_SIZES if s not in sizes]
        self.add("gate", "gate covers required window sizes", not miss, f"sizes={sorted(sizes)} missing={miss}")
        blob = json.dumps(rep, ensure_ascii=False)
        self.add("gate", "gate results include pixel probes (ink / dark counts)",
                 all(k in blob for k in ("stageflow_ink", "right_dark", "bottom_dark", "edge_dark")))
        self.add("gate", "gate covers the four key scenes (classroom/grade/standby/solving)",
                 all(any((r.get("scene") == sc) for r in rep.get("results", []) or []) for sc in ("classroom", "grade", "standby", "solving_ms")))
        # r12：门禁必须真的检查视口可见/一屏/状态机错误标签/顶栏入口，而不是只看 DOM 存在
        self.add("gate", "gate enforces r12 viewport/one-screen/label/settings probes",
                 all(k in blob for k in ("oneScreen", "marks", "inView", "global_label_room_px", "settings_link_info", "region_has_pixmap")),
                 "oneScreen/marks/inView/global_label_room_px/settings_link_info/region_has_pixmap")
        r12_ok = True
        r12_detail = []
        for r in rep.get("results", []) or []:
            w = (r.get("stats", {}) or {}).get("web", {}) or {}
            if not w or w.get("oneScreen", {}).get("fits") is not True:
                r12_ok = False
                r12_detail.append(f"{r.get('size')}/{r.get('scene')} no-fit")
            if any(m.get("visible") is not True for m in (w.get("marks") or {}).values() if m.get("found")):
                r12_ok = False
                r12_detail.append(f"{r.get('size')}/{r.get('scene')} mark-out")
            for wg in w.get("widgets", []) or []:
                if wg.get("inView") is not True:
                    r12_ok = False
                    r12_detail.append(f"{r.get('size')}/{r.get('scene')} widget-out")
        self.add("gate", "every gate group has fits=true & visible marks/widgets", r12_ok, "; ".join(r12_detail[:5]) or "all groups visible in viewport")

    # ---------- 4. screenshot rescan ----------
    def check_scan(self, skip=False):
        if skip:
            self.add("scan", "screenshot rescan", True, "skipped by --skip-scan")
            return
        short = self.short
        shots = [
            ROOT / "docs" / "screenshots" / f"aitutorair_{short}_classroom_teach_ask.png",
            ROOT / "docs" / "screenshots" / f"aitutorair_{short}_classroom_grade_quiz.png",
            ROOT / "docs" / "screenshots" / f"aitutorair_{short}_standby_silent.png",
        ]
        missing = [str(s.relative_to(ROOT)) for s in shots if not s.exists()]
        if missing:
            self.add("scan", "three external screenshots exist", False, f"missing={missing}")
            return
        env = {"QT_QPA_PLATFORM": "offscreen", "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"}
        rc, out = run([sys.executable, "tools/r11_ui_gate.py", "--scan", *[str(s) for s in shots]], env=env, timeout=300)
        line = next((l for l in out.splitlines() if "SCAN RESULT" in l), out.strip()[-200:])
        self.add("scan", "external screenshots rescan (3 shots)", rc == 0 and "SCAN RESULT: PASS" in out, line)

    # ---------- 5. assets ----------
    def check_assets(self):
        short = self.short
        try:
            from PIL import Image
        except Exception as e:  # noqa: BLE001
            self.add("assets", "Pillow available for media metadata", False, repr(e))
            return

        def meta(path):
            im = Image.open(path)
            m = {"path": str(Path(path).relative_to(ROOT)), "size": list(im.size), "bytes": os.path.getsize(path)}
            if str(path).lower().endswith(".gif"):
                total = 0
                for i in range(im.n_frames):
                    im.seek(i)
                    total += int(im.info.get("duration", 0) or 0)
                m["frames"] = im.n_frames
                m["duration_ms"] = total
            elif str(path).lower().endswith(".png"):
                im.load()
            return m

        items = {
            "demo_gif": ROOT / "docs" / "launch" / f"demo_aitutorair_{short}.gif",
            "demo_mp4": ROOT / "docs" / "launch" / f"demo_aitutorair_{short}.mp4",
            "social_preview": ROOT / "docs" / "launch" / f"social_preview_{short}_1280x640.png",
            "card_wide": ROOT / "docs" / "launch" / f"social_cards_{short}" / "card_wide_1600x900.png",
            "card_square": ROOT / "docs" / "launch" / f"social_cards_{short}" / "card_square_1080.png",
            "card_vertical_zh": ROOT / "docs" / "launch" / f"social_cards_{short}" / "card_vertical_1242x1660_zh.png",
            "shot_teach_ask": ROOT / "docs" / "screenshots" / f"aitutorair_{short}_classroom_teach_ask.png",
            "shot_grade_quiz": ROOT / "docs" / "screenshots" / f"aitutorair_{short}_classroom_grade_quiz.png",
            "shot_standby": ROOT / "docs" / "screenshots" / f"aitutorair_{short}_standby_silent.png",
            "stateflow_big": ROOT / "docs" / "screenshots" / f"aitutorair_{short}_stateflow_big.png",
            "stateflow_rail": ROOT / "docs" / "screenshots" / f"aitutorair_{short}_stateflow_rail.png",
            "press_kit_zip": ROOT / "docs" / "launch" / "AITutorAir_press_kit.zip",
            "evidence_build": EVIDENCE / f"launch_assets_{short}_build.json",
            "evidence_prethink": EVIDENCE / f"{short}_prethink_harness.json",
            "evidence_gate": EVIDENCE / f"{short}_ui_gate_report.json",
        }
        for k, p in items.items():
            if not p.exists():
                self.add("assets", f"{k} exists", False, str(p.relative_to(ROOT)))
                continue
            if p.suffix.lower() in (".png", ".gif"):
                try:
                    self.assets[k] = meta(p)
                except Exception as e:  # noqa: BLE001
                    self.add("assets", f"{k} readable", False, repr(e))
                    continue
            else:
                self.assets[k] = {"path": str(p.relative_to(ROOT)), "bytes": os.path.getsize(p)}
        self.add("assets", "all required launch assets exist", all(k in self.assets for k in items), f"{len(self.assets)}/{len(items)}")

        # MP4 metadata via OpenCV
        try:
            import cv2
            mp4 = items["demo_mp4"]
            if mp4.exists():
                cap = cv2.VideoCapture(str(mp4))
                n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                fps = cap.get(cv2.CAP_PROP_FPS) or 0
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                cap.release()
                dur_s = n / fps if fps else 0
                self.assets["demo_mp4"].update({"size": [w, h], "fps": round(fps, 2), "frames": int(n), "duration_s": round(dur_s, 2)})
                g = self.assets.get("demo_gif", {})
                if g.get("duration_ms"):
                    self.add("assets", "GIF duration agrees with MP4 (±2 s)",
                             abs(g["duration_ms"] / 1000.0 - dur_s) <= 2.0,
                             f"gif={g['duration_ms']/1000.0:.1f}s mp4={dur_s:.1f}s")
        except Exception as e:  # noqa: BLE001
            self.add("assets", "MP4 metadata readable", False, repr(e))

        g = self.assets.get("demo_gif", {})
        self.add("assets", "demo GIF is real animation (>= 5 frames, >= 20 s)",
                 g.get("frames", 0) >= 5 and g.get("duration_ms", 0) >= 20000,
                 f"frames={g.get('frames')} duration_ms={g.get('duration_ms')}")
        self.add("assets", "press kit zip non-trivial & no dump json",
                 items["press_kit_zip"].exists() and os.path.getsize(items["press_kit_zip"]) > 500_000)
        if items["press_kit_zip"].exists():
            import zipfile
            names = zipfile.ZipFile(items["press_kit_zip"]).namelist()
            self.assets["press_kit_zip"]["entries"] = names
            self.add("assets", "press kit contains no dump.json", not any("dump" in n for n in names), str(names))

    # ---------- 6. public-doc hygiene ----------
    def check_docs(self):
        # Current-facing public docs. Third-party attribution (THIRD_PARTY_NOTICES.md) legitimately names
        # the upstream repository it derives from; legacy internal research/audit notes under docs/*.md
        # are tracked separately as known historical residue (see QA report "known limitations").
        files = [ROOT / f for f in PUBLIC_DOC_GLOBS if (ROOT / f).exists() and f != "THIRD_PARTY_NOTICES.md"]
        for sub in ("release_notes", "qa", "launch"):
            d = ROOT / "docs" / sub
            if d.exists():
                files += sorted(d.rglob("*.md")) + sorted(d.rglob("*.json"))
        hits = []
        for p in files:
            if p.resolve() == Path(__file__).resolve():
                continue
            try:
                t = p.read_text(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                continue
            for label, rx in FORBIDDEN:
                for m in rx.finditer(t):
                    ln = t.count("\n", 0, m.start()) + 1
                    hits.append(f"{p.relative_to(ROOT)}:{ln} [{label}]")
        self.add("docs", "no forbidden internal names / local paths / secrets in public docs", not hits,
                 "; ".join(hits[:8]) + (f" (+{len(hits)-8} more)" if len(hits) > 8 else ""))

        # relative links
        link_files = [ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "CONTRIBUTING.md",
                      ROOT / "docs" / "qa" / "RELEASE_SELF_CHECK.md",
                      ROOT / "docs" / "release_notes" / f"{self.tag}.md"] + sorted(REPORTS.glob(f"*{self.tag}*.md"))
        bad = []
        rx = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
        for p in link_files:
            if not p.exists():
                continue
            for m in rx.finditer(p.read_text(encoding="utf-8", errors="replace")):
                u = m.group(1).strip("<>")
                if u.startswith(("http://", "https://", "mailto:", "#", "data:")):
                    continue
                u = u.split("#")[0].split("?")[0]
                if not u:
                    continue
                target = (p.parent / u).resolve()
                if not target.exists():
                    bad.append(f"{p.relative_to(ROOT)} -> {u}")
        self.add("docs", "relative markdown links resolve", not bad, "; ".join(bad[:8]) + (f" (+{len(bad)-8})" if len(bad) > 8 else ""))

        # stale version references in key public docs
        stale = []
        prev = self._prev_short()
        if prev:
            for fn in ("README.md", "README.zh-CN.md", "llms.txt", "CITATION.cff", "pyproject.toml"):
                t = (ROOT / fn).read_text(encoding="utf-8")
                # allow "previous" historical references (release notes list, changelog history), only flag badge/current version lines
                for i, line in enumerate(t.splitlines(), 1):
                    if prev in line and ("badge" in line or "img.shields" in line) and "releases/tag" in line:
                        stale.append(f"{fn}:{i}")
        self.add("docs", "no stale previous version in live badges", not stale, "; ".join(stale))

    def _prev_short(self):
        try:
            m = re.match(r"r(\d+)$", self.short)
            if m and int(m.group(1)) > 1:
                return f"r{int(m.group(1)) - 1}"
        except Exception:  # noqa: BLE001
            pass
        return None

    # ---------- 7. optional core tests ----------
    def check_tests(self, run_tests=False):
        if not run_tests:
            self.add("tests", "core test subset", True, "skipped (pass --run-tests to execute)")
            return
        short = self.short
        tests = [
            f"tutor/test_{short}_crop.py",
            f"tutor/test_{short}_session.py",
            f"tutor/test_{short}_prethink.py",
            "tutor/test_round3_ui.py",
            "tutor/test_classroom_r10.py",
            "tutor/test_quiz_card_r10.py",
        ]
        env = {"QT_QPA_PLATFORM": "offscreen", "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"}
        for t in tests:
            if not (ROOT / t).exists():
                self.add("tests", f"{t} exists", False)
                continue
            rc, out = run([sys.executable, t], env=env, timeout=600)
            tail = out.strip().splitlines()[-1] if out.strip() else ""
            self.add("tests", t, rc == 0, tail)

    # ---------- evidence ----------
    def write_evidence(self):
        REPORTS.mkdir(parents=True, exist_ok=True)
        out = {
            "tag": self.tag,
            "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "commit": git("rev-parse", "HEAD"),
            "checklist": "docs/qa/RELEASE_SELF_CHECK.md",
            "report": f"docs/qa/reports/{self.tag}.md",
            "verdict": "PASS" if all(r["ok"] for r in self.results) else "FAIL",
            "versions": self.versions,
            "assets": self.assets,
            "checks": self.results,
        }
        p = REPORTS / f"{self.tag}.evidence.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return p

    def run_all(self, args):
        self.check_versions()
        self.check_reports()
        self.check_gate(run_gate=args.run_gate)
        self.check_scan(skip=args.skip_scan)
        self.check_assets()
        self.check_docs()
        self.check_tests(run_tests=args.run_tests)
        p = self.write_evidence()
        fails = [r for r in self.results if not r["ok"]]
        print()
        print(f"Evidence: {p.relative_to(ROOT)}")
        if fails:
            print(f"RESULT: FAIL ({len(fails)} failed)")
            for r in fails:
                print(f"  - {r['area']}: {r['name']} — {r['detail']}")
            return 1
        print(f"RESULT: PASS ({len(self.results)} checks)")
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="AITutorAir release self-check (see docs/qa/RELEASE_SELF_CHECK.md)")
    ap.add_argument("--tag", required=True, help="release tag, e.g. v0.1.0-r11")
    ap.add_argument("--run-gate", action="store_true", help="re-run the multi-size UI gate before checking (slow)")
    ap.add_argument("--skip-scan", action="store_true", help="skip rescanning external screenshots")
    ap.add_argument("--run-tests", action="store_true", help="also run the core test subset")
    args = ap.parse_args(argv)
    return Checker(args.tag).run_all(args)


if __name__ == "__main__":
    raise SystemExit(main())
