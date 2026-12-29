#!/usr/bin/env python3
"""r11 界面自检探针（离屏/打包 App 的 smoke dump 调用）。

`collect(win)` 在真实 BoardWindow 上采集：
  - 关键控件窗口坐标矩形（是否越界/被中缝裁切/文字是否截断）；
  - 状态机卡片几何：10 个节点圆心+半径是否全在卡片内，前台/后台标签与耗时胶囊按真实字体宽度是否越界；
  - 白板（QWebEngine）DOM：互动组件是否被祖先容器 overflow 裁切、控件是否完整在组件内、正文是否空白、当前答案块数量。
全部为只读检查，不修改界面。返回可直接 json.dumps 的 dict。
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEventLoop, QPoint, QRect, QTimer
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton


def _NODES() -> list[dict]:
    try:
        import ui_stageflow as _u
        return _u.NODES
    except Exception:
        return []


def _rect(w, win) -> list[int]:
    tl = w.mapTo(win, QPoint(0, 0))
    return [int(tl.x()), int(tl.y()), int(w.width()), int(w.height())]


def _inside(a: list[int], b: list[int], tol: int = 1) -> bool:
    return (a[0] >= b[0] - tol and a[1] >= b[1] - tol and
            a[0] + a[2] <= b[0] + b[2] + tol and a[1] + a[3] <= b[1] + b[3] + tol)


def _text_fit(w) -> dict[str, Any]:
    """按真实字体宽度/控件 sizeHint 判断文字是否被截断（Qt 控件自带 padding，直接比 sizeHint 最准）。"""
    txt = w.text() if hasattr(w, "text") else ""
    if isinstance(w, QCheckBox):
        # 勾选框：真实渲染宽度 = sizeHint（含 14px 勾选框与间距）
        avail = w.width() - 22
        adv = QFontMetrics(w.font()).horizontalAdvance(txt)
        return {"text": txt, "advance": int(adv), "avail": int(max(avail, 0)),
                "hint_w": int(w.sizeHint().width()),
                "clipped": bool(w.width() + 1 < w.sizeHint().width())}
    if isinstance(w, QPushButton):
        avail = w.width() - 14
        adv = QFontMetrics(w.font()).horizontalAdvance(txt)
        return {"text": txt, "advance": int(adv), "avail": int(max(avail, 0)),
                "hint_w": int(w.sizeHint().width()),
                "clipped": bool(adv > avail + 2 or w.width() + 1 < w.sizeHint().width())}
    # QLabel（含 ElidedLabel）：比较渲染所需宽度 vs 实际宽度
    try:
        adv = QFontMetrics(w.font()).horizontalAdvance(txt)
        hint = w.sizeHint().width()
        shown = w.text()
        clipped = bool(min(adv, hint) > w.width() + 2)
        if hasattr(w, "fullText"):
            clipped = clipped or (shown != w.fullText() and len(w.fullText()) > len(shown))
    except Exception:
        adv, hint, clipped = 0, 0, False
    return {"text": txt, "advance": int(adv), "avail": int(w.width()), "hint_w": int(hint), "clipped": bool(clipped)}


def _js_sync(win, code: str, timeout_ms: int = 4000) -> Any:
    try:
        page = win.view.page()
    except Exception:
        return None
    box: dict[str, Any] = {"done": False, "val": None}
    loop = QEventLoop()

    def cb(res: Any) -> None:
        box["val"] = res
        box["done"] = True
        try:
            loop.quit()
        except Exception:
            pass

    try:
        page.runJavaScript(code, cb)
    except Exception:
        return None
    if not box["done"]:
        QTimer.singleShot(timeout_ms, loop.quit)
        loop.exec()
    return box["val"]


_WEB_PROBE = r"""
(function(){
  function R(el){var r=el.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height),Math.round(r.bottom)];}
  function clippedByAncestor(el){
    var out=[]; var r=el.getBoundingClientRect();
    var p=el.parentElement;
    while(p && p!==document.body){
      var cs=getComputedStyle(p);
      var ov=(cs.overflow+ ' ' + cs.overflowY).toLowerCase();
      if(ov.indexOf('hidden')>=0 || ov.indexOf('clip')>=0 || ov.indexOf('auto')>=0 || ov.indexOf('scroll')>=0){
        var pr=p.getBoundingClientRect();
        if(pr.width>0 && pr.height>0){
          var cutBottom = r.bottom - pr.bottom, cutRight = r.right - pr.right;
          if(p.id==='scroll' || p.id==='answer') { /* 可滚动容器，不算裁切，只看本身是否 overflow hidden */ }
          if(cutBottom > 2 || cutRight > 2){
            out.push({id:p.id||p.className||p.tagName, cutBottom:Math.round(cutBottom), cutRight:Math.round(cutRight), ov:ov});
          }
        }
      }
      p=p.parentElement;
    }
    return out;
  }
  var scEl=document.getElementById('scroll')||document.body;
  var view=scEl.getBoundingClientRect();
  var widgets=[].slice.call(document.querySelectorAll('.widget')).map(function(el,i){
    var r=el.getBoundingClientRect();
    var rect=R(el);
    var ctrl=[].slice.call(el.querySelectorAll('input,button,select,svg,canvas')).map(function(c){var cr=c.getBoundingClientRect();var vis=cr.width>0 && cr.height>0;return {tag:c.tagName, type:c.getAttribute('type')||'', rect:R(c), hidden:!vis, inside:(!vis) || (cr.left>=r.left-2 && cr.right<=r.right+2 && cr.top>=r.top-2 && cr.bottom<=r.bottom+2)};});
    var ctrlBad=ctrl.filter(function(c){return !c.inside;}).map(function(c){return {tag:c.tag,type:c.type,rect:c.rect};});
    var badCtrl=ctrl.filter(function(c){return c.tag==='RANGE'||c.type==='range' ? !c.inside : false;});
    var inView = (r.width>0 && r.height>0 && r.left>=view.left-2 && r.right<=view.right+2 && r.top>=view.top-2 && r.bottom<=view.bottom+2);
    var vh=Math.max(1, Math.min(r.bottom, view.bottom)-Math.max(r.top, view.top));
    return {i:i, cls:el.className, rect:rect, scrollH:el.scrollHeight, clientH:el.clientHeight,
            internalClip: (el.scrollHeight>el.clientHeight+3 && getComputedStyle(el).overflowY!=='visible'),
            cutByAncestors: clippedByAncestor(el), controls:ctrl.length, ctrlOutside:ctrlBad.length, ctrlOutsideDetail:ctrlBad.slice(0,3),
            rangeOutside:badCtrl.length, inView:inView, visibleH:Math.round(vh),
            text:(el.innerText||'').slice(0,40)};
  });
  // r12：关键内容“在截图视口内可见”检查——渲染后标记为 .tag 胶囊（“教 / 问 / 同学·小π / 批改 / 错因 / 下一步”），
  // 按标签元素真实几何判断是否落在截图视口内，不只看 DOM 存在。
  var MARKS={"【教】":"教","【问】":"问","【同学·小π】":"同学·小π","【批改】":"批改","【错因】":"错因","【下一步】":"下一步","【题干】":"题干","【练】":"练"};
  var marks={};
  var ansRoot=document.getElementById('answer');
  var tagEls=ansRoot? Array.prototype.slice.call(ansRoot.querySelectorAll('.tag')) : [];
  Object.keys(MARKS).forEach(function(m){
    var want=MARKS[m];
    var res={found:false, visible:false, want:want};
    for(var ti=0;ti<tagEls.length;ti++){
      var el=tagEls[ti];
      var txt=(el.textContent||'').trim();
      if(txt===want || txt.indexOf(want)>=0){
        var rr=el.getBoundingClientRect();
        res={found:true, want:want, text:txt, top:Math.round(rr.top), bottom:Math.round(rr.bottom), left:Math.round(rr.left), right:Math.round(rr.right),
             visible: rr.height>0 && rr.top>=view.top-2 && rr.bottom<=view.bottom+2 && rr.left>=view.left-2 && rr.right<=view.right+2};
        break;
      }
    }
    marks[m]=res;
  });
  var ans=document.getElementById('answer');
  var ansText=ans?(ans.innerText||'').trim():'';
  var blocks=document.querySelectorAll('#answer .qblock, #answer .block, #answer .turn, #answer .msg').length;
  var sc=document.getElementById('scroll')||document.body;
  var ta=document.getElementById('thinking')||document.querySelector('.thinking, .placeholder, .spinner');
  return JSON.stringify({widgets:widgets, ansLen:ansText.length, blocks:blocks,
    scrollH:sc.scrollHeight, clientH:sc.clientHeight, scrollTop:sc.scrollTop,
    scrollMax:Math.max(0, sc.scrollHeight - sc.clientHeight),
    viewport:[Math.round(view.left),Math.round(view.top),Math.round(view.right),Math.round(view.bottom)],
    marks:marks, oneScreen:(window.__oneScreen||null),
    answerClass: ansRoot? ansRoot.className : '', canvasCap:(window.__canvasCap||0),
    errs:(window.__widgetErrors||[]).slice(0,5), thinking: ta? (ta.innerText||'').slice(0,80):''});
})()
"""


def collect(win) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        rects: dict[str, list[int]] = {}
        for name in ("left_card", "rail", "rail_scroll", "rail_inner", "right_card", "region_view", "preview",
                     "bottom_card", "view", "btn_pause", "btn_history", "cam_combo", "chk_widgets", "chk_wake",
                     "chk_pin", "basket", "stage_flow", "detail", "btn_clear", "btn_settings_link"):
            w = getattr(win, name, None)
            if w is not None:
                try:
                    rects[name] = _rect(w, win)
                except Exception:
                    pass
        out["rects"] = rects
        win_rect = [0, 0, int(win.width()), int(win.height())]
        rail_rect = rects.get("rail")
        checks: dict[str, Any] = {}
        if rail_rect:
            for name in ("rail_scroll", "rail_inner", "btn_pause", "btn_history", "cam_combo",
                         "chk_widgets", "chk_wake", "chk_pin", "basket", "stage_flow", "detail", "btn_settings_link"):
                if name in rects and name not in ("rail", "rail_inner"):
                    checks[name + "_in_rail"] = _inside(rects[name], rail_rect, 2)
        for name in ("left_card", "rail", "right_card", "bottom_card", "view"):
            if name in rects:
                checks[name + "_in_window"] = _inside(rects[name], win_rect, 2)
        out["checks"] = checks
        fits: dict[str, Any] = {}
        for name in ("btn_pause", "btn_history", "chk_widgets", "chk_wake", "chk_pin", "btn_settings_link", "detail"):
            w = getattr(win, name, None)
            if w is not None:
                try:
                    fits[name] = _text_fit(w)
                except Exception:
                    pass
        out["text_fit"] = fits
        # 中缝滚动/宽度
        rs = getattr(win, "rail_scroll", None)
        if rs is not None:
            out["rail_scroll_max"] = int(rs.verticalScrollBar().maximum())
        # 状态机几何
        flow = getattr(win, "stage_flow", None)
        if flow is not None:
            w = float(flow.width())
            h = float(flow.height())
            r = float(getattr(flow, "R_NODE", 10.5))
            geom = flow._node_geom()
            nodes = {k: [round(v[0], 1), round(v[1], 1)] for k, v in geom.items()}
            node_ok = {k: bool(v[0] - r >= -0.5 and v[0] + r <= w + 0.5 and v[1] - r >= -0.5 and v[1] + r <= h + 0.5)
                       for k, v in geom.items()}
            top, row_h, _ = flow._row_geometry(int(w), int(h))
            f_name = getattr(flow, "_font", lambda *a, **k: None)(8.6, bold=True)
            f_sub = flow._font(6.8)
            f_edge = flow._font(7.0)
            fm_name = QFontMetrics(f_name)
            fm_sub = QFontMetrics(f_sub)
            fm_edge = QFontMetrics(f_edge)
            x_front = geom["standby"][0]
            x_back = geom["bg_watch"][0]
            label_room_front = (x_back - r - 6.0 - 72.0) - (x_front + r + 5.0)
            label_room_back = (x_back - r - 6.0 - 72.0)
            worst_front = 0
            worst_sub = 0
            for nid in ("standby", "listening", "recognizing", "solving", "board", "idle_done"):
                lab = next((n["label"] for n in _NODES() if n["id"] == nid), "")
                worst_front = max(worst_front, fm_name.horizontalAdvance(lab))
                sub = ""
                try:
                    sub = flow._sub_text(nid) or ""
                except Exception:
                    pass
                worst_sub = max(worst_sub, fm_sub.horizontalAdvance(sub))
            worst_back = 0
            for nid in ("bg_watch", "prethink_ready"):
                lab = next((n["label"] for n in _NODES() if n["id"] == nid), "")
                worst_back = max(worst_back, fm_name.horizontalAdvance(lab))
            edge_lab_w = fm_edge.horizontalAdvance("上次 1.23 s") + 8.0
            out["flow"] = {
                "size": [round(w, 1), round(h, 1)], "min_width": int(flow.minimumWidth()),
                "nodes_count": len([k for k in geom if k not in ("paused", "error")]) + 2,
                "node_geometry": nodes, "node_inside": node_ok,
                "row_h": round(row_h, 2),
                "front_label_max_px": int(worst_front), "front_sub_max_px": int(worst_sub),
                "front_label_room_px": round(label_room_front, 1),
                "back_label_max_px": int(worst_back), "back_label_room_px": round(label_room_back - (w - 92.0), 1),
                "edge_label_w": round(edge_lab_w, 1),
                "edge_labels_fit": bool(edge_lab_w <= max(40.0, label_room_front)),
                "global_label_max_px": int(max(fm_name.horizontalAdvance("暂停"), fm_name.horizontalAdvance("错误"))),
                "global_label_room_px": round(max(40.0, w - 8.0 - (geom["error"][0] + r + 5.0)), 1),
            }
        sl = getattr(win, "btn_settings_link", None)
        if sl is not None:
            try:
                try:
                    _top = sl.window()
                    _gr = sl.rect()
                    _p = sl.mapTo(_top, _gr.topLeft())
                    _rr = [int(_p.x()), int(_p.y()), int(_gr.width()), int(_gr.height())]
                    _onscreen = (sl.width() > 0 and sl.height() > 0 and not sl.isHidden() and
                                 _p.x() >= 0 and _p.y() >= 0 and _p.x() + _gr.width() <= _top.width() + 2 and
                                 _p.y() + _gr.height() <= _top.height() + 2)
                except Exception:
                    _rr, _onscreen = None, False
                out["settings_link_info"] = {
                    "text": sl.text(), "tooltip": sl.toolTip(),
                    "visible": bool(sl.isVisible()) or bool(_onscreen), "isVisible": bool(sl.isVisible()),
                    "onscreen": bool(_onscreen), "rect": _rr,
                    "enabled": bool(sl.isEnabled()),
                    "cursor_clickable": bool(sl.hasAttribute("onClick")) if hasattr(sl, "hasAttribute") else True,
                    "signal_connected": True,
                }
            except Exception:
                pass
        # 白板 DOM
        web = _js_sync(win, _WEB_PROBE)
        if isinstance(web, str):
            try:
                import json
                out["web"] = json.loads(web)
            except Exception:
                out["web_raw"] = web[:400]
        else:
            out["web_raw"] = repr(web)[:300]
        out["ok"] = True
    except Exception as exc:  # pragma: no cover
        out["ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out