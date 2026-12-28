/* mechanics_slope: 斜面受力分析互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("mechanics_slope", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   theta  倾角 θ，度 (30)        mu  动/静摩擦因数 μ (0.2)
 *   m      物块质量 kg (2)        F   沿斜面向上施加的拉力 N (0)
 *   s      物块沿斜面位置 0~1 (0.5)
 * 计算（g=9.8 m/s²）：
 *   N = m g cosθ；G = m g；沿斜面（向上为正）D = F − m g sinθ；
 *   静摩擦上限 f_smax = μ N；|D| ≤ f_smax 静止，f = −D；否则滑动，
 *   动摩擦 f = μ N 与运动方向相反；a = (D − f·sign(D)) / m。
 * 测试钩子：box.__mechanics_slope = {state, readings, setTheta, setMu, setMass, setPull, reset}。
 */
(function () {
  "use strict";

  var G = 9.8;
  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    purple: "#8b5cf6", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createWidget(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var def = {
      title: typeof spec.title === "string" ? spec.title : "斜面受力分析",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动滑块调倾角/摩擦/质量/拉力，可直接拖动物块",
      theta: clamp(num(spec.theta, 30), 0, 60),
      mu: clamp(num(spec.mu, 0.2), 0, 0.8),
      m: clamp(num(spec.m, 2), 1, 10),
      F: clamp(num(spec.F, 0), 0, 50),
      s: clamp(num(spec.s, 0.5), 0.08, 0.92)
    };

    var box = shell(host, def.title, def.hint);
    var state = { theta: def.theta, mu: def.mu, m: def.m, F: def.F, s: def.s };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    /* ---- 滑块 ---- */
    function makeSlider(label, min, max, step, value, cb) {
      var lab = document.createElement("label");
      var txt = document.createElement("span"); txt.textContent = label;
      var inp = document.createElement("input");
      inp.type = "range"; inp.min = String(min); inp.max = String(max); inp.step = String(step); inp.value = String(value);
      var out = document.createElement("b");
      lab.appendChild(txt); lab.appendChild(inp); lab.appendChild(out); row.appendChild(lab);
      inp.addEventListener("input", function () { cb(Number(inp.value)); });
      return { inp: inp, out: out, set: function (v) { inp.value = String(v); } };
    }
    var slTheta = makeSlider("倾角 θ=", 0, 60, 1, state.theta, function (v) { state.theta = v; refresh(); });
    var slMu = makeSlider("μ=", 0, 0.8, 0.01, state.mu, function (v) { state.mu = v; refresh(); });
    var slM = makeSlider("m=", 1, 10, 0.1, state.m, function (v) { state.m = v; refresh(); });
    var slF = makeSlider("拉力 F=", 0, 50, 0.5, state.F, function (v) { state.F = v; refresh(); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    /* ---- 物理计算 ---- */
    var last = {};
    function solve() {
      var th = state.theta * Math.PI / 180;
      var Gm = state.m * G;
      var N = Gm * Math.cos(th);
      var Gpar = Gm * Math.sin(th);              // 重力沿斜面向下分量
      var D = state.F - Gpar;                    // 沿斜面（向上为正）净驱动（不含摩擦）
      var fsmax = state.mu * N;
      var moving, f, a, fKind, tendency;
      if (Math.abs(D) <= fsmax + 1e-9) {
        moving = false; f = -D; fKind = "静摩擦"; a = 0;
        tendency = Math.abs(D) < 1e-6 ? "静止平衡" : (D > 0 ? "有上滑趋势" : "有下滑趋势");
      } else {
        moving = true;
        var motion = D > 0 ? 1 : -1;                 // 滑动方向（沿斜面为正）
        f = -state.mu * N * motion;                  // 动摩擦与运动方向相反（带符号）
        a = (D + f) / state.m;
        fKind = "动摩擦";
        tendency = D > 0 ? "向上滑动" : "向下滑动";
      }
      last = {
        G: Gm, N: N, f: f, fsmax: fsmax, a: a, moving: moving,
        fKind: fKind, tendency: tendency, Gpar: Gpar, th: th
      };
      return last;
    }

    /* ---- 布局 ---- */
    var layout = { P0: null, u: null, n: null, C: null, L: 150 };

    function computeLayout() {
      var W = cv.w, H = cv.h;
    layout.P0 = { x: 70, y: H - 42 };
      layout.L = Math.min(W - 150, 170);
      var th = last.th;
      layout.u = { x: Math.cos(th), y: -Math.sin(th) };
      layout.n = { x: -Math.sin(th), y: -Math.cos(th) };   // 斜面外法线（canvas y 向下）
      layout.C = {
        x: layout.P0.x + state.s * layout.L * layout.u.x,
        y: layout.P0.y + state.s * layout.L * layout.u.y
      };
    }

    /* ---- 绘制 ---- */
    function arrow(ctx, x0, y0, x1, y1, color, label) {
      ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      var ang = Math.atan2(y1 - y0, x1 - x0);
      var ah = 8;
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x1 - ah * Math.cos(ang - 0.35), y1 - ah * Math.sin(ang - 0.35));
      ctx.lineTo(x1 - ah * Math.cos(ang + 0.35), y1 - ah * Math.sin(ang + 0.35));
      ctx.closePath(); ctx.fill();
      if (label) {
        ctx.font = "10.5px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "left";
        ctx.fillText(label, x1 + 6, y1 + 3);
      }
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      computeLayout();
      var P0 = layout.P0, u = layout.u, n = layout.n, C = layout.C;

      // 地面
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(24, P0.y); ctx.lineTo(W - 24, P0.y); ctx.stroke();
      for (var gx = 30; gx < W - 30; gx += 18) {
        ctx.beginPath(); ctx.moveTo(gx, P0.y); ctx.lineTo(gx - 8, P0.y + 10); ctx.stroke();
      }
      // 斜面
      var P1 = { x: P0.x + layout.L * u.x, y: P0.y + layout.L * u.y };
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.moveTo(P0.x, P0.y); ctx.lineTo(P1.x, P1.y); ctx.stroke();
      // 倾角标注
      ctx.beginPath(); ctx.arc(P0.x, P0.y, 26, Math.PI, Math.PI + last.th); ctx.strokeStyle = COLOR.gray; ctx.stroke();
      ctx.font = "10.5px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = COLOR.gray; ctx.textAlign = "left";
      ctx.fillText("θ=" + fmt(state.theta, 1) + "°", P0.x + 30, P0.y - 14);

      // 物块
      var bs = 26;
      ctx.save();
      ctx.translate(C.x, C.y); ctx.rotate(-last.th);
      ctx.fillStyle = COLOR.soft; ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 1.8;
      ctx.fillRect(-bs / 2, -bs / 2, bs, bs); ctx.strokeRect(-bs / 2, -bs / 2, bs, bs);
      ctx.restore();

      var k = 7; // 力矢量比例
      // 重力 G（竖直向下）
  arrow(ctx, C.x, C.y, C.x + 0, C.y + last.G * k / 10, COLOR.red, "G=" + fmt(last.G, 1));
      // 支持力 N（外法线方向）
      arrow(ctx, C.x, C.y, C.x + n.x * last.N * k / 10, C.y + n.y * last.N * k / 10, COLOR.orange, "N=" + fmt(last.N, 1));
      // 摩擦力 f（沿斜面）
      if (Math.abs(last.f) > 1e-6) {
        var fs = last.f / Math.abs(last.f);
        arrow(ctx, C.x, C.y, C.x + u.x * fs * Math.abs(last.f) * k / 10, C.y + u.y * fs * Math.abs(last.f) * k / 10, COLOR.green, last.fKind + " f=" + fmt(Math.abs(last.f), 1));
      }
      // 合力/加速度（沿斜面）
      if (last.moving && Math.abs(last.a) > 1e-6) {
        var as = last.a > 0 ? 1 : -1;
        arrow(ctx, C.x, C.y, C.x + u.x * as * Math.abs(last.a) * 14, C.y + u.y * as * Math.abs(last.a) * 14, COLOR.purple, "a=" + fmt(last.a, 2));
      }
      // 重力分解虚线：平行分量 / 垂直分量
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      var Gpar = last.Gpar;
      ctx.beginPath();
      ctx.moveTo(C.x, C.y);
      ctx.lineTo(C.x + u.x * (-Gpar) * k / 10, C.y + u.y * (-Gpar) * k / 10);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(C.x, C.y);
      ctx.lineTo(C.x - n.x * last.N * k / 10, C.y - n.y * last.N * k / 10);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    function updateReadout() {
      var parts = [];
      function add(label, val, unit) { parts.push("<span>" + F.esc(label) + " <b>" + F.fmt(val, 2) + " " + F.esc(unit) + "</b></span>"); }
      add("G =", last.G, "N"); add("N =", last.N, "N"); add("f =", last.f, "N");
      add("静摩擦上限", last.fsmax, "N"); add("a =", last.a, "m/s²");
      parts.push("<span>" + F.esc(last.fKind) + " · <b>" + F.esc(last.tendency) + "</b></span>");
      readout.innerHTML = parts.join("");
      slTheta.out.textContent = fmt(state.theta, 1);
      slMu.out.textContent = fmt(state.mu, 2);
      slM.out.textContent = fmt(state.m, 1);
      slF.out.textContent = fmt(state.F, 1);
    }

    function refresh() { solve(); updateReadout(); draw(); }

    /* ---- 交互 ---- */
    function canvasPos(e) {
      var r = cv.canvas.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    }
    var dragBlock = false;
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e), C = layout.C;
      if (C && Math.hypot(p.x - C.x, p.y - C.y) <= 24) {
        dragBlock = true;
        if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId);
        e.preventDefault();
      }
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (!dragBlock) return;
      var p = canvasPos(e);
      var rel = (p.x - layout.P0.x) * layout.u.x + (p.y - layout.P0.y) * layout.u.y;
      state.s = clamp(rel / layout.L, 0.08, 0.92);
      refresh(); e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { dragBlock = false; });
    cv.canvas.addEventListener("pointercancel", function () { dragBlock = false; });

    function setTheta(v) { state.theta = clamp(num(v, state.theta), 0, 60); slTheta.set(state.theta); refresh(); }
    function setMu(v) { state.mu = clamp(num(v, state.mu), 0, 0.8); slMu.set(state.mu); refresh(); }
    function setMass(v) { state.m = clamp(num(v, state.m), 1, 10); slM.set(state.m); refresh(); }
    function setPull(v) { state.F = clamp(num(v, state.F), 0, 50); slF.set(state.F); refresh(); }
    function reset() {
      state.theta = def.theta; state.mu = def.mu; state.m = def.m; state.F = def.F; state.s = def.s;
      slTheta.set(state.theta); slMu.set(state.mu); slM.set(state.m); slF.set(state.F);
      refresh();
    }
    resetBtn.addEventListener("click", reset);

    box.__mechanics_slope = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setTheta: setTheta, setMu: setMu, setMass: setMass, setPull: setPull, reset: reset,
  solve: solve
    };

    function resize() {
      var h = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    refresh();
    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("mechanics_slope", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
