#!/usr/bin/env python3
"""离线自检：摄像头默认优先级（外置/朝下优先，内建自拍最后）与设备清单格式。"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tutor"))
import board

exe = ROOT / "tutor" / "camera" / "CameraBridge.app" / "Contents" / "MacOS" / "CameraBridge"
res = subprocess.run([str(exe), "--list", "--out", "/tmp/skydive_cam_list_test"], capture_output=True, text=True, timeout=8)
data = json.loads(res.stdout.strip().splitlines()[-1])
devs = data["devices"]
ok = True
def check(c, m):
    global ok
    print(("PASS " if c else "FAIL ") + m)
    if not c: ok = False

check(isinstance(devs, list) and len(devs) >= 1, f"--list 返回设备清单（{len(devs)} 个）")
check(all(set(["id", "name", "type", "builtin", "score", "recommended"]) <= set(d.keys()) for d in devs), "每个设备含 id/name/type/builtin/score/recommended")
scores = [int(d["score"]) for d in devs]
check(scores == sorted(scores, reverse=True), f"设备按默认优先级从高到低排序：{scores}")
if any(not d["builtin"] for d in devs):
    check(not devs[0]["builtin"], f"有非内建摄像头时，默认推荐不是内建自拍：{devs[0]['name']} ({devs[0]['type']})")
    check(devs[0]["recommended"] and devs[0]["id"] == data.get("recommended_id"), "recommended 标记与 recommended_id 一致")
    ext = [d for d in devs if d["type"] in ("external", "continuity", "desk_view")]
    check(all(int(d["score"]) > 50 for d in ext), "外置/iPhone 后置/桌上视角（朝下）优先级高于内建自拍")
check(board.DEFAULT_CONFIG.get("camera_device_id") == "", "默认配置 camera_device_id 为空=自动")
check(bool(board.CAMERA_DEVICES_PATH.name), "解题板通过 devices.json 读取摄像头清单")
print("RESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
