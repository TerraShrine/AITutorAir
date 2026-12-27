/* geometry3d：纯 Canvas2D 离线 3D 立体几何互动组件（无外部库、无网络）。
 * factory(spec, host, api) 返回 {resize, dispose}。
 * spec: {type, title, preset, points, edges, faces, measures, view, showAxes, note}
 */
(function () {
  "use strict";

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }

  // ---------- preset 生成：返回 {points, edges, faces} ----------
  function presetCube(kind) {
    var hx = kind === "cuboid" ? 2.0 : 1.0;
    var hy = kind === "cuboid" ? 1.2 : 1.0;
    var hz = kind === "cuboid" ? 1.6 : 1.0;
    var pts = [
      { id: "A",  x: 0, y: 0,  z: 0  },
      { id: "B",  x: hx, y: 0,  z: 0  },
      { id: "C",  x: hx, y: hy, z: 0  },
      { id: "D",  x: 0, y: hy, z: 0  },
      { id: "A1", x: 0, y: 0,  z: hz },
      { id: "B1", x: hx, y: 0,  z: hz },
      { id: "C1", x: hx, y: hy, z: hz },
      { id: "D1", x: 0, y: hy, z: hz }
    ];
    var edges = [
      ["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"],
      ["A1", "B1"], ["B1", "C1"], ["C1", "D1"], ["D1", "A1"],
      ["A", "A1"], ["B", "B1"], ["C", "C1"], ["D", "D1"]
    ];
    var faces = [
      ["A", "B", "C", "D"], ["A1", "B1", "C1", "D1"],
      ["A", "B", "B1", "A1"], ["B", "C", "C1", "B1"],
      ["C", "D", "D1", "C1"], ["D", "A", "A1", "D1"]
    ];
    return { points: pts, edges: edges, faces: faces };
  }

  function presetPyramid() {
    var pts = [
      { id: "A", x: 1.1, y: 0,    z: 0   },
      { id: "B", x: -1.1, y: 0,   z: 0   },
      { id: "C", x: -1.1, y: 1.2, z: 0   },
      { id: "D", x: 1.1, y: 1.2,  z: 0   },
      { id: "P", x: 0,   y: 0.6,  z: 1.8 }
    ];
    var edges = [
      ["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"],
      ["P", "A"], ["P", "B"], ["P", "C"], ["P", "D"]
    ];
    var faces = [["A", "B", "C", "D"], ["P", "A", "B"], ["P", "B", "C"], ["P", "C", "D"], ["P", "D", "A"]];
    return { points: pts, edges: edges, faces: faces };
  }

  function presetTetra() {
    var pts = [
      { id: "A", x: 1.1,  y: 0,    z: 0   },
      { id: "B", x: -0.55, y: 0.95, z: 0  },
      { id: "C", x: -0.55, y: -0.5, z: 0  },
      { id: "D", x: 0,    y: 0.2,  z: 1.35 }
    ];
    var edges = [["A", "B"], ["B", "C"], ["C", "A"], ["D", "A"], ["D", "B"], ["D", "C"]];
    var faces = [["A", "B", "C"], ["D", "A", "B"], ["D", "B", "C"], ["D", "C", "A"]];
    return { points: pts, edges: edges, faces: faces };
  }

  function presetPrism() {
    var pts = [
      { id: "A",  x: 1.1,  y: 0,   z: 0   },
      { id: "B",  x: -1.1, y: 0,   z: 0   },
      { id: "C",  x: 0,    y: 1.0, z: 0   },
      { id: "A1", x: 1.1,  y: 0,   z: 1.5 },
      { id: "B1", x: -1.1, y: 0,   z: 1.5 },
      { id: "C1", x: 0,    y: 1.0, z: 1.5 }
    ];
    var edges = [
      ["A", "B"], ["B", "C"], ["C", "A"],
      ["A1", "B1"], ["B1", "C1"], ["C1", "A1"],
      ["A", "A1"], ["B", "B1"], ["C", "C1"]
    ];
    var faces = [["A", "B", "C"], ["A1", "B1", "C1"], ["A", "B", "B1", "A1"],
                 ["B", "C", "C1", "B1"], ["C", "A", "A1", "C1"]];
    return { points: pts, edges: edges, faces: faces };
  }

  function presetRing(kind) {
    var N = 12;
    var pts = [], edges = [], faces = [];
    var R = 1.15, z0 = 0;
    var i, ids, j;
    if (kind === "cone") {
      for (i = 0; i < N; i++) {
        var a = 2 * Math.PI * i / N;
        pts.push({ id: "B" + i, x: R * Math.cos(a), y: R * Math.sin(a), z: z0 });
      }
      pts.push({ id: "P", x: 0, y: 0, z: 1.7 });
      for (i = 0; i < N; i++) {
        j = (i + 1) % N;
        edges.push(["B" + i, "B" + j]);
        edges.push(["P", "B" + i]);
        faces.push(["P", "B" + i, "B" + j]);
      }
      faces.push(Array.from({ length: N }, function (_, k) { return "B" + k; }));
      return { points: pts, edges: edges, faces: faces };
    }
    // cylinder
    var h = 1.55;
    for (i = 0; i < N; i++) {
      var a2 = 2 * Math.PI * i / N;
      pts.push({ id: "B" + i, x: R * Math.cos(a2), y: R * Math.sin(a2), z: 0 });
      pts.push({ id: "T" + i, x: R * Math.cos(a2), y: R * Math.sin(a2), z: h });
    }
    for (i = 0; i < N; i++) {
      j = (i + 1) % N;
      edges.push(["B" + i, "B" + j]);
      edges.push(["T" + i, "T" + j]);
      edges.push(["B" + i, "T" + i]);
      faces.push(["B" + i, "B" + j, "T" + j, "T" + i]);
    }
    faces.push(Array.from({ length: N }, function (_, k) { return "B" + k; }));
    faces.push(Array.from({ length: N }, function (_, k) { return "T" + k; }));
    return { points: pts, edges: edges, faces: faces };
  }

  function presetSphere() {
    var pts = [], edges = [], faces = [];
    var rings = 5, segs = 14, R = 1.2;
    var ri, si, t, phi, lat;
    for (ri = 0; ri <= rings; ri++) {
      phi = Math.PI * ri / rings;
      lat = Math.PI / 2 - phi;
      for (si = 0; si < segs; si++) {
        t = 2 * Math.PI * si / segs;
        pts.push({ id: "p" + ri + "_" + si,
          x: R * Math.cos(lat) * Math.cos(t),
          y: R * Math.sin(lat),
          z: R * Math.cos(lat) * Math.sin(t) });
      }
    }
    for (ri = 0; ri < rings; ri++) {
      for (si = 0; si < segs; si++) {
        var sj = (si + 1) % segs;
        edges.push(["p" + ri + "_" + si, "p" + ri + "_" + sj]);
        edges.push(["p" + ri + "_" + si, "p" + (ri + 1) + "_" + si]);
      }
    }
    return { points: pts, edges: edges, faces: faces };
  }

  function buildPreset(name) {
    switch (String(name || "").toLowerCase()) {
      case "cuboid": return presetCube("cuboid");
      case "pyramid": return presetPyramid();
      case "tetrahedron": case "tetra": return presetTetra();
      case "prism": return presetPrism();
      case "cylinder": return presetRing("cylinder");
      case "cone": return presetRing("cone");
      case "sphere": return presetSphere();
      case "cube":
      default: return presetCube("cube");
    }
  }

  function register(name, factory) {
    try {
      if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
        window.SkydiveWidgets.register(name, factory);
      }
    } catch (e) { /* 注册表不可用时静默 */ }
  }

  register("geometry3d", function (spec, host, api) {
    spec = spec || {};
    api = api || {};
    var esc = api.esc || function (s) { return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); };
    var fmt = api.fmt || function (v, n) {
      return (Math.round(v * Math.pow(10, n)) / Math.pow(10, n)).toFixed(n); };

    // ---- 数据归一化（容错：缺字段默认、非法数据不抛异常） ----
    var preset = buildPreset(spec.preset);
    var rawPts = Array.isArray(spec.points) && spec.points.length ? spec.points : preset.points;
    var rawEdges = Array.isArray(spec.edges) && spec.edges.length ? spec.edges : preset.edges;
    var rawFaces = Array.isArray(spec.faces) && spec.faces.length ? spec.faces : preset.faces;

    var points = [];
    var byId = {};
    rawPts.forEach(function (p, i) {
      if (!p || typeof p !== "object") return;
      var id = String(p.id != null ? p.id : ("P" + i));
      if (!id || byId[id]) return;
      var pt = {
        id: id,
        x: num(p.x, 0), y: num(p.y, 0), z: num(p.z, 0),
        label: String(p.label || id),
        drag: !!p.drag,
        color: p.color || null
      };
      points.push(pt); byId[id] = pt;
    });
    if (!points.length) points = preset.points.slice();

    function normEdge(e) {
      if (!e) return null;
      if (Array.isArray(e)) {
        if (e.length < 2) return null;
        return { a: String(e[0]), b: String(e[1]), dashed: false, color: null };
      }
      if (typeof e === "object") {
        var a = String(e.a != null ? e.a : (e[0] != null ? e[0] : ""));
        var b = String(e.b != null ? e.b : (e[1] != null ? e[1] : ""));
        if (!a || !b) return null;
        return { a: a, b: b, dashed: !!e.dashed, color: e.color || null };
      }
      return null;
    }
    var edges = rawEdges.map(normEdge).filter(function (e) { return e && byId[e.a] && byId[e.b]; });

    function normFace(f) {
      if (!f) return null;
      var ids = Array.isArray(f) ? f : (Array.isArray(f.ids) ? f.ids : []);
      ids = ids.map(String).filter(function (id) { return byId[id]; });
      if (ids.length < 3) return null;
      return { ids: ids, color: (f && typeof f === "object") ? f.color || null : null };
    }
    var faces = rawFaces.map(normFace).filter(Boolean);

    var measures = (Array.isArray(spec.measures) ? spec.measures : []).filter(function (m) { return typeof m === "string"; }).slice(0, 6);
    var view0 = {
      yaw: num(spec.view && spec.view.yaw, 0.65),
      pitch: num(spec.view && spec.view.pitch, 0.35),
      zoom: num(spec.view && spec.view.zoom, 1)
    };
    var view = { yaw: view0.yaw, pitch: view0.pitch, zoom: view0.zoom };
    var initial = points.map(function (p) { return { x: p.x, y: p.y, z: p.z }; });
    var showAxes = !!spec.showAxes;

    // ---- 骨架 DOM ----
    var height = Math.max(190, Math.min(280, Math.round(window.innerHeight * 0.24)));
    var box;
    if (api.shell) {
      box = api.shell(host, spec.title || "3D 立体几何", spec.note || "拖动旋转 · 滚轮缩放");
    } else {
      box = document.createElement("div");
      box.className = "widget";
      var head = document.createElement("div");
      head.className = "wtitle";
      var t = document.createElement("span"); t.textContent = spec.title || "3D 立体几何";
      head.appendChild(t); box.appendChild(head); host.appendChild(box);
    }
    var setup = api.setupCanvas ? api.setupCanvas(box, height) : null;
    var canvas = setup ? setup.canvas : document.createElement("canvas");
    if (!setup) {
      canvas.className = "wcanvas";
      canvas.style.height = height + "px";
      box.appendChild(canvas);
    }
    var cv = { canvas: canvas, ctx: setup ? setup.ctx : canvas.getContext("2d"),
               w: setup ? setup.w : canvas.clientWidth, h: setup ? setup.h : height };

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);
    var row = document.createElement("div");
    row.className = "wrow";
    var resetBtn = document.createElement("button");
    resetBtn.className = "wreset"; resetBtn.textContent = "复位";
    row.appendChild(resetBtn);
    box.appendChild(row);

    // ---- 3D 变换 ----
    function rotate(p) {
      var cy = Math.cos(view.yaw), sy = Math.sin(view.yaw);
      var cp = Math.cos(view.pitch), sp = Math.sin(view.pitch);
      var x1 = cy * p.x + sy * p.z;
      var y1 = p.y;
      var z1 = -sy * p.x + cy * p.z;
      var x2 = x1;
      var y2 = cp * y1 - sp * z1;
      var z2 = sp * y1 + cp * z1;
      return { x: x2, y: y2, z: z2 };
    }
    function invRotate(q) {
      var cy = Math.cos(view.yaw), sy = Math.sin(view.yaw);
      var cp = Math.cos(view.pitch), sp = Math.sin(view.pitch);
      var y1 = cp * q.y + sp * q.z;
      var z1 = -sp * q.y + cp * q.z;
      var x = cy * q.x - sy * z1;
      var y = y1;
      var z = sy * q.x + cy * z1;
      return { x: x, y: y, z: z };
    }
    // 质心：几何体围绕画布中心排布，半径按到质心距离计算
    var centroid = { x: 0, y: 0, z: 0 };
    points.forEach(function (p) { centroid.x += p.x; centroid.y += p.y; centroid.z += p.z; });
    if (points.length) { centroid.x /= points.length; centroid.y /= points.length; centroid.z /= points.length; }
    function rel(p) { return { x: p.x - centroid.x, y: p.y - centroid.y, z: p.z - centroid.z }; }
    function fitRadius() {
      var r = 1;
      points.forEach(function (p) {
        var d = Math.sqrt(Math.pow(p.x - centroid.x, 2) + Math.pow(p.y - centroid.y, 2) + Math.pow(p.z - centroid.z, 2));
        if (d > r) r = d;
      });
      return r;
    }
    var baseScale = function () {
      var R = Math.max(0.5, fitRadius());
      var m = Math.min(cv.w, cv.h);
      var margin = 14; // 任意旋转后顶点距画布边 ≥14px
      var fit = (m / 2 - margin) / m;
      var factor = Math.min(0.46, Math.max(0.3, fit));
      return m * factor / R;
    };
    function project(id) {
      var p = byId[id]; if (!p) return { x: 0, y: 0, z: 0 };
      var r = rotate(rel(p));
      var S = baseScale() * view.zoom;
      return { x: cv.w / 2 + r.x * S, y: cv.h / 2 - r.y * S, z: r.z, rx: r.x, ry: r.y, rz: r.z };
    }

    // 按已知点 id 贪心切分（支持 A1、B1、M1 等多字符 id）；最长 id 优先匹配
    function tokenizeIds(s) {
      var rest = String(s).replace(/[^A-Za-z0-9]/g, "");
      var ids = Object.keys(byId).sort(function (a, b) { return b.length - a.length; });
      var out = [];
      while (rest.length) {
        var matched = null;
        for (var i = 0; i < ids.length; i++) {
          if (rest.indexOf(ids[i]) === 0) { matched = ids[i]; break; }
        }
        if (!matched) return null;
        out.push(matched); rest = rest.slice(matched.length);
      }
      return out;
    }
    // arg 形如 A1-B-A / A1-B / AB / A1B；count 为期望点数，解析不出已知点返回 null
    function parseIds(arg, count) {
      var parts = String(arg).split("-").map(function (s) { return s.trim(); }).filter(Boolean);
      var ids;
      if (parts.length >= count) {
        ids = parts.slice(0, count);
      } else {
        ids = tokenizeIds(arg);
        if (ids && ids.length >= count) ids = ids.slice(0, count);
      }
      if (!ids || ids.length !== count) return null;
      var ps = ids.map(function (id) { return byId[id]; }).filter(Boolean);
      return ps.length === count ? ps : null;
    }

    function measureItem(m) {
      var idx = m.indexOf(":");
      var kind = (idx >= 0 ? m.slice(0, idx) : m).trim().toLowerCase();
      var arg = idx >= 0 ? m.slice(idx + 1) : m;
      if (kind === "coord") {
        var pc = parseIds(arg, 1);
        if (!pc) return null;
        return { label: "坐标 " + pc[0].id,
          value: "(" + fmt(pc[0].x, 2) + ", " + fmt(pc[0].y, 2) + ", " + fmt(pc[0].z, 2) + ")" };
      }
      if (kind === "distance" || kind === "length") {
        var pd = parseIds(arg, 2);
        if (!pd) return null;
        var d = Math.sqrt(Math.pow(pd[1].x - pd[0].x, 2) + Math.pow(pd[1].y - pd[0].y, 2) + Math.pow(pd[1].z - pd[0].z, 2));
        return { label: "|" + pd[0].id + pd[1].id + "|", value: fmt(d, 2) };
      }
      if (kind === "angle") {
        var pa = parseIds(arg, 3);
        if (!pa) return null;
        var v = pa[1], a = pa[0], c = pa[2];
        var ux = a.x - v.x, uy = a.y - v.y, uz = a.z - v.z;
        var wx = c.x - v.x, wy = c.y - v.y, wz = c.z - v.z;
        var nu = Math.sqrt(ux * ux + uy * uy + uz * uz);
        var nw = Math.sqrt(wx * wx + wy * wy + wz * wz);
        if (nu < 1e-9 || nw < 1e-9) return { label: "∠" + a.id + v.id + c.id, value: "—" };
        var cosv = Math.max(-1, Math.min(1, (ux * wx + uy * wy + uz * wz) / (nu * nw)));
        return { label: "∠" + a.id + v.id + c.id, value: fmt(Math.acos(cosv) * 180 / Math.PI, 1) + "°" };
      }
      return null;
    }

    function updateReadout() {
      var parts = [];
      parts.push("<span>视角 yaw <b>" + fmt(view.yaw, 2) + "</b> · pitch <b>" + fmt(view.pitch, 2) +
                 "</b> · 缩放 <b>" + fmt(view.zoom, 2) + "</b></span>");
      measures.forEach(function (m) {
        var item = measureItem(m);
        if (!item) return;
        parts.push("<span>" + esc(item.label) + " = <b>" + esc(item.value) + "</b></span>");
      });
      if (spec.note) parts.push("<span>" + esc(String(spec.note)) + "</span>");
      readout.innerHTML = parts.join("");
    }

    function draw() {
      var ctx = cv.ctx, w = cv.w, h = cv.h;
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, w, h);

      // 坐标轴
      if (showAxes) {
        var R = fitRadius();
        var axes = [{ x: 1, y: 0, z: 0, label: "x", color: "#c0392b" },
                    { x: 0, y: 1, z: 0, label: "y", color: "#27ae60" },
                    { x: 0, y: 0, z: 1, label: "z", color: "#2f6bff" }];
        var o = rotate({ x: 0, y: 0, z: 0 });
        var S0 = baseScale() * view.zoom;
        axes.forEach(function (ax) {
          var p = rotate({ x: ax.x * R, y: ax.y * R, z: ax.z * R });
          var ox = w / 2 + o.x * S0, oy = h / 2 - o.y * S0;
          var px = w / 2 + p.x * S0, py = h / 2 - p.y * S0;
          ctx.strokeStyle = ax.color; ctx.lineWidth = 1; ctx.setLineDash([]);
          ctx.beginPath(); ctx.moveTo(ox, oy); ctx.lineTo(px, py); ctx.stroke();
          ctx.fillStyle = ax.color; ctx.font = "11px -apple-system, PingFang SC, sans-serif";
          ctx.fillText(ax.label, px + 3, py - 3);
        });
      }

      // 面（画家算法：远的先画，前蓝后橙）
      var faceDepth = faces.map(function (f) {
        var dz = 0;
        f.ids.forEach(function (id) { var r = rotate(rel(byId[id])); dz += r.z; });
        return { face: f, depth: dz / f.ids.length };
      });
      faceDepth.sort(function (a, b) { return a.depth - b.depth; });
      faceDepth.forEach(function (fd) {
        var f = fd.face;
        var pts2 = f.ids.map(function (id) { return project(id); });
        ctx.beginPath();
        pts2.forEach(function (q, i) { if (i === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y); });
        ctx.closePath();
        var back = fd.depth < 0;
        ctx.fillStyle = f.color || (back ? "rgba(224,122,47,.13)" : "rgba(47,107,255,.15)");
        ctx.fill();
      });

      // 棱：虚线先画，实线后画
      edges.forEach(function (e) { if (e.dashed) drawEdge(e, true); });
      edges.forEach(function (e) { if (!e.dashed) drawEdge(e, false); });

      function drawEdge(e, dashed) {
        var a = project(e.a), b = project(e.b);
        ctx.strokeStyle = e.color || (dashed ? "#9aa7bd" : "#46587a");
        ctx.lineWidth = dashed ? 1.3 : 1.6;
        ctx.setLineDash(dashed ? [6, 4] : []);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        ctx.setLineDash([]);
      }

      // 顶点与标签
      points.forEach(function (p) {
        var q = project(p.id);
        ctx.beginPath();
        ctx.arc(q.x, q.y, p.drag ? 6 : 4.5, 0, Math.PI * 2);
        ctx.fillStyle = p.color || (p.drag ? "#2f6bff" : "#44567a");
        ctx.fill();
        if (p.drag) { ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.stroke(); }
        if (selected === p) {
          ctx.beginPath(); ctx.arc(q.x, q.y, 10, 0, Math.PI * 2);
          ctx.strokeStyle = "#2f6bff"; ctx.lineWidth = 1.6; ctx.stroke();
        }
        ctx.fillStyle = "#16213a";
        ctx.font = "bold 12.5px -apple-system, PingFang SC, sans-serif";
        ctx.fillText(p.label, q.x + 9, q.y - 8);
      });

      updateReadout();
    }

    // ---- 交互 ----
    function evPos(e) {
      var r = canvas.getBoundingClientRect();
      return { x: (e.clientX - r.left) * (cv.w / r.width), y: (e.clientY - r.top) * (cv.h / r.height) };
    }
    function hitPoint(pos, radius) {
      var best = null, bd = radius || 12;
      points.forEach(function (p) {
        var q = project(p.id);
        var d = Math.hypot(q.x - pos.x, q.y - pos.y);
        if (d < bd) { bd = d; best = p; }
      });
      return best;
    }

    var dragPt = null, rot = null, selected = null;
    canvas.addEventListener("pointerdown", function (e) {
      var pos = evPos(e);
      var hit = hitPoint(pos, 12);
      if (hit) selected = hit;
      if (hit && hit.drag) {
        dragPt = hit;
      } else {
        rot = { x: pos.x, y: pos.y, yaw: view.yaw, pitch: view.pitch };
      }
      try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
      e.preventDefault();
    });
    canvas.addEventListener("pointermove", function (e) {
      var pos = evPos(e);
      if (dragPt) {
        var S = baseScale() * view.zoom;
        var q = rotate(rel(dragPt));
        var rx = (pos.x - cv.w / 2) / S;
        var ry = (cv.h / 2 - pos.y) / S;
        var world = invRotate({ x: rx, y: ry, z: q.z });
        dragPt.x = centroid.x + world.x; dragPt.y = centroid.y + world.y; dragPt.z = centroid.z + world.z;
        draw(); e.preventDefault();
        return;
      }
      if (rot) {
        var dx = pos.x - rot.x, dy = pos.y - rot.y;
        view.yaw = rot.yaw - dx * 0.008;
        view.pitch = Math.max(-1.2, Math.min(1.2, rot.pitch + dy * 0.008));
        draw(); e.preventDefault();
      }
    });
    function endPtr(e) { dragPt = null; rot = null; selected = null; if (e) e.preventDefault(); }
    canvas.addEventListener("pointerup", endPtr);
    canvas.addEventListener("pointercancel", endPtr);
    canvas.addEventListener("wheel", function (e) {
      e.preventDefault();
      var f = e.deltaY > 0 ? 0.92 : 1.08;
      view.zoom = Math.max(0.4, Math.min(3, view.zoom * f));
      draw();
    }, { passive: false });
    canvas.addEventListener("dblclick", function () { reset(); });

    function reset() {
      view.yaw = view0.yaw; view.pitch = view0.pitch; view.zoom = view0.zoom;
      points.forEach(function (p, i) { p.x = initial[i].x; p.y = initial[i].y; p.z = initial[i].z; });
      draw();
    }
    resetBtn.addEventListener("click", reset);

    function resize() {
      var r = api.resizeCanvas ? api.resizeCanvas(canvas, height) : null;
      if (r) { cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      draw();
    }
    var onWinResize = function () { resize(); };
    window.addEventListener("resize", onWinResize);

    // 测试钩子
    box.__geo3d = {
      state: view,
      points: points,
      project: function (id) { var q = project(id); return { x: q.x, y: q.y }; },
      reset: reset,
      setView: function (yaw, pitch, zoom) {
        view.yaw = num(yaw, view.yaw); view.pitch = num(pitch, view.pitch);
        view.zoom = Math.max(0.4, Math.min(3, num(zoom, view.zoom)));
        draw();
      },
      pointPos: function (id) { var p = byId[id]; return p ? { x: p.x, y: p.y, z: p.z } : null; }
    };

    draw();
    return { resize: resize, dispose: function () {
      try { window.removeEventListener("resize", onWinResize); } catch (e) {}
    } };
  });
})();
