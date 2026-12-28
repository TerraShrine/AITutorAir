/* feasible_region: 线性规划可行域互动组件，纯 Canvas2D，离线零外部依赖。
 * 注册名 "feasible_region"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   constraints {Array<{a:number,b:number,c:number,op:"<="|">="}>} 约束，缺省内置 4 条
 *   c1, c2 {number} 目标函数 z = c1·x + c2·y 系数，默认 1, 1
 *   maximize {boolean} 求最大值（默认 true），false 求最小值
 *
 * 交互：① 滑块调目标函数系数 c1、c2；② 按钮切换求最大/最小；③ 复位。
 * 读数：可行域顶点、最优点坐标与最优值、目标系数。
 * 测试钩子：box.__feasible_region = { readings, state, setObjective, setMode, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    purple: "#8b5cf6", gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  var RANGE = 5;

  function defaultConstraints() {
    return [
      { a: 1, b: 0, c: 0, op: ">=" },
      { a: 0, b: 1, c: 0, op: ">=" },
      { a: 2, b: 1, c: 8, op: "<=" },
      { a: 1, b: 1, c: 5, op: "<=" }
    ];
  }

  function createFeasibleRegion(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var cons = Array.isArray(spec.constraints) && spec.constraints.length ? spec.constraints.map(function (c) {
      return { a: num(c.a, 0), b: num(c.b, 0), c: num(c.c, 0), op: c.op === ">=" ? ">=" : "<=" };
    }) : defaultConstraints();

    var def = {
      title: typeof spec.title === "string" ? spec.title : "线性规划可行域",
      hint: typeof spec.hint === "string" ? spec.hint : "调目标函数系数，观察最优点在可行域顶点间移动",
      constraints: cons,
      c1: clamp(num(spec.c1, 1), -3, 3),
      c2: clamp(num(spec.c2, 1), -3, 3),
      maximize: spec.maximize != null ? !!spec.maximize : true,
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { constraints: def.constraints, c1: def.c1, c2: def.c2, maximize: def.maximize };

    var height = 270;
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var canvas = document.createElement("canvas"); canvas.className = "wcanvas"; box.appendChild(canvas);
      return { canvas: canvas, ctx: canvas.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    function mkSlider(label, min, max, step, value, onInput) {
      var lab = document.createElement("label");
      var txt = document.createElement("span"); txt.textContent = label + " ";
      var inp = document.createElement("input");
      inp.type = "range"; inp.min = String(min); inp.max = String(max); inp.step = String(step); inp.value = String(value);
      var val = document.createElement("b");
      lab.appendChild(txt); lab.appendChild(inp); lab.appendChild(val);
      row.appendChild(lab);
      inp.addEventListener("input", function () { onInput(Number(inp.value)); });
      return { inp: inp, val: val };
    }
    var sC1 = mkSlider("c₁", -3, 3, 0.1, state.c1, function (v) { setObjective("c1", v); });
    var sC2 = mkSlider("c₂", -3, 3, 0.1, state.c2, function (v) { setObjective("c2", v); });
    var btnMode = document.createElement("button"); btnMode.className = "wreset"; row.appendChild(btnMode);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    btnMode.addEventListener("click", function () { setMode(!state.maximize); });
    resetBtn.addEventListener("click", function () { reset(); });

    function inside(p, con) {
      var v = con.a * p.x + con.b * p.y - con.c;
      return con.op === "<=" ? v <= 1e-9 : v >= -1e-9;
    }
    function intersect(S, E, con) {
      var fS = con.a * S.x + con.b * S.y - con.c, fE = con.a * E.x + con.b * E.y - con.c;
      var t = Math.abs(fE - fS) < 1e-12 ? 0 : -fS / (fE - fS);
      return { x: S.x + t * (E.x - S.x), y: S.y + t * (E.y - S.y) };
    }
    function clip(poly, con) {
      var out = [];
      if (!poly.length) return poly;
      for (var i = 0; i < poly.length; i++) {
        var S = poly[i], E = poly[(i + 1) % poly.length];
        var Sin = inside(S, con), Ein = inside(E, con);
        if (Sin && Ein) out.push(E);
        else if (Sin && !Ein) out.push(intersect(S, E, con));
        else if (!Sin && Ein) { out.push(intersect(S, E, con)); out.push(E); }
      }
      return out;
    }

    function feasiblePoly() {
      var poly = [ { x: -RANGE, y: -RANGE }, { x: RANGE, y: -RANGE }, { x: RANGE, y: RANGE }, { x: -RANGE, y: RANGE } ];
      state.constraints.forEach(function (con) { poly = clip(poly, con); });
      var out = [];
      poly.forEach(function (p) {
        var last = out[out.length - 1];
        if (!last || Math.abs(p.x - last.x) > 1e-6 || Math.abs(p.y - last.y) > 1e-6) out.push(p);
      });
      if (out.length > 1) {
        var f = out[0], l = out[out.length - 1];
        if (Math.abs(f.x - l.x) < 1e-6 && Math.abs(f.y - l.y) < 1e-6) out.pop();
      }
      return out;
    }

    function solve() {
      var poly = feasiblePoly();
      var opt = null;
      if (poly.length) {
        var best = null;
        poly.forEach(function (p) {
          var z = state.c1 * p.x + state.c2 * p.y;
          if (best == null || (state.maximize ? z > best.z : z < best.z)) best = { x: p.x, y: p.y, z: z };
        });
        opt = best;
      }
      return { vertices: poly, optimum: opt };
    }

    function readings() {
      var s = solve();
      return {
        vertices: s.vertices.map(function (p) { return [round2(p.x), round2(p.y)]; }),
        optimum: s.optimum ? { x: round2(s.optimum.x), y: round2(s.optimum.y), z: round2(s.optimum.z) } : null,
        c1: state.c1, c2: state.c2, maximize: state.maximize,
        constraints: state.constraints.map(function (c) { return { a: c.a, b: c.b, c: c.c, op: c.op }; })
      };
    }
    function round2(v) { return Math.round(v * 100) / 100; }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 2 : n) + "</b></span>"); }
      add("c₁ =", r.c1, 1); add("c₂ =", r.c2, 1);
      if (r.optimum) {
        parts.push("<span>" + (state.maximize ? "最大值" : "最小值") + " z = <b>" + fmt(r.optimum.z) + "</b>");
        parts.push(" 在 (" + fmt(r.optimum.x) + ", " + fmt(r.optimum.y) + ")</span>");
      } else {
        parts.push('<span style="color:' + COLOR.red + '">可行域为空</span>');
      }
      parts.push("<span>顶点数 " + r.vertices.length + "</span>");
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sC1.val.textContent = fmt(r.c1, 1); sC2.val.textContent = fmt(r.c2, 1);
      btnMode.textContent = state.maximize ? "求最小值" : "求最大值";
      btnMode.classList.toggle("active", state.maximize);
    }

    /* ---------- 坐标 ---------- */

    function maps() {
      var padL = 34, padR = 16, padT = 18, padB = 28;
      var W = cv.w, H = cv.h;
      function X(x) { return padL + (x + RANGE) / (2 * RANGE) * (W - padL - padR); }
      function Y(y) { return padT + (RANGE - y) / (2 * RANGE) * (H - padT - padB); }
      return { X: X, Y: Y, padL: padL, padR: padR, padT: padT, padB: padB };
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h, M = maps();
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);

      ctx.strokeStyle = COLOR.light; ctx.lineWidth = 1;
      for (var g = -RANGE; g <= RANGE; g++) {
        ctx.beginPath(); ctx.moveTo(M.X(g), M.Y(-RANGE)); ctx.lineTo(M.X(g), M.Y(RANGE)); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(M.X(-RANGE), M.Y(g)); ctx.lineTo(M.X(RANGE), M.Y(g)); ctx.stroke();
      }
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(M.X(-RANGE), M.Y(0)); ctx.lineTo(M.X(RANGE), M.Y(0)); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(M.X(0), M.Y(-RANGE)); ctx.lineTo(M.X(0), M.Y(RANGE)); ctx.stroke();

      var s = solve(), poly = s.vertices;

      // 可行域填充
      if (poly.length) {
        ctx.fillStyle = "rgba(47,107,255,.14)";
        ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 1.8;
        ctx.beginPath();
        poly.forEach(function (p, i) { if (i === 0) ctx.moveTo(M.X(p.x), M.Y(p.y)); else ctx.lineTo(M.X(p.x), M.Y(p.y)); });
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }

      // 约束直线
      state.constraints.forEach(function (con) {
        ctx.strokeStyle = "rgba(139,153,179,.85)"; ctx.lineWidth = 1.2;
        var pts = [];
        if (Math.abs(con.b) > 1e-9) {
          pts.push({ x: -RANGE, y: (con.c - con.a * -RANGE) / con.b });
          pts.push({ x: RANGE, y: (con.c - con.a * RANGE) / con.b });
        } else if (Math.abs(con.a) > 1e-9) {
          pts.push({ x: con.c / con.a, y: -RANGE });
          pts.push({ x: con.c / con.a, y: RANGE });
        }
        ctx.beginPath(); ctx.moveTo(M.X(pts[0].x), M.Y(pts[0].y)); ctx.lineTo(M.X(pts[1].x), M.Y(pts[1].y)); ctx.stroke();
      });

      // 目标函数等值线
      if (s.optimum) {
        var o = s.optimum, z = state.c1 * o.x + state.c2 * o.y;
        ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 2; ctx.setLineDash([6, 4]);
        var iso = [];
        if (Math.abs(state.c2) > 1e-9) {
          iso.push({ x: -RANGE, y: (z - state.c1 * -RANGE) / state.c2 });
          iso.push({ x: RANGE, y: (z - state.c1 * RANGE) / state.c2 });
        } else if (Math.abs(state.c1) > 1e-9) {
          iso.push({ x: z / state.c1, y: -RANGE });
          iso.push({ x: z / state.c1, y: RANGE });
        }
        ctx.beginPath(); ctx.moveTo(M.X(iso[0].x), M.Y(iso[0].y)); ctx.lineTo(M.X(iso[1].x), M.Y(iso[1].y)); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = COLOR.green;
        ctx.beginPath(); ctx.arc(M.X(o.x), M.Y(o.y), 6, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke();
      }
    }

    function refresh() { updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setObjective(name, v) {
      if (name === "c1") state.c1 = clamp(num(v, state.c1), -3, 3);
      else state.c2 = clamp(num(v, state.c2), -3, 3);
      refresh();
    }
    function setMode(max) { state.maximize = !!max; refresh(); }
    function reset() {
      state.constraints = def.constraints.map(function (c) { return Object.assign({}, c); });
      state.c1 = def.c1; state.c2 = def.c2; state.maximize = def.maximize;
      refresh();
    }

    refresh();

    box.__feasible_region = {
      readings: readings,
      state: function () { return { c1: state.c1, c2: state.c2, maximize: state.maximize, vertices: readings().vertices }; },
      setObjective: setObjective, setMode: setMode, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("feasible_region", createFeasibleRegion);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
