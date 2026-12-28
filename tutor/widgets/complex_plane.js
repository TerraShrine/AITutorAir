/* complex_plane: 复平面互动组件（加减、乘法=旋转伸缩、共轭、倒数、乘幂），纯 Canvas2D，离线零依赖。
 * 注册名 "complex_plane"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   z1     {re:number,im:number} 复数 z₁，默认 {re:2,im:1}
 *   z2     {re:number,im:number} 复数 z₂，默认 {re:1,im:2}
 *   n      {number} 乘幂指数，默认 2，范围 [-3, 5]
 *   mode   {string} "basic" | "power"，默认 "basic"
 *
 * 交互：① 拖动 z₁ / z₂；② 滑块调 n；③ 按钮切换基础/乘幂模式；④ 复位。
 * 读数：z₁、z₂、z₁+z₂、z₁·z₂、|z|、辐角、共轭、1/z、zⁿ。
 * 测试钩子：box.__complex_plane = { readings, state, setZ, setN, setMode, reset }。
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

  var RANGE = 4;
  var MODES = ["basic", "power"];

  function polar(z) {
    var mod = Math.hypot(z.re, z.im);
    var arg = mod > 1e-9 ? Math.atan2(z.im, z.re) * 180 / Math.PI : 0;
    return { mod: mod, arg: arg };
  }

  function createComplexPlane(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    function cz(v, d) { return { re: clamp(num(v && v.re, d.re), -RANGE, RANGE), im: clamp(num(v && v.im, d.im), -RANGE, RANGE) }; }
    var def = {
      title: typeof spec.title === "string" ? spec.title : "复平面",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动复数点，调 n 看乘幂（棣莫弗公式）",
      z1: cz(spec.z1, { re: 2, im: 1 }),
      z2: cz(spec.z2, { re: 1, im: 2 }),
      n: Math.round(clamp(num(spec.n, 2), -3, 5)),
      mode: MODES.indexOf(String(spec.mode)) >= 0 ? String(spec.mode) : "basic",
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { z1: def.z1, z2: def.z2, n: def.n, mode: def.mode };

    var height = 260;
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var canvas = document.createElement("canvas"); canvas.className = "wcanvas"; box.appendChild(canvas);
      return { canvas: canvas, ctx: canvas.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    var modeBtns = {};
    MODES.forEach(function (m) {
      var b = document.createElement("button");
      b.className = "wreset"; b.textContent = m === "basic" ? "基础运算" : "乘幂 zⁿ";
      b.addEventListener("click", function () { setMode(m); });
      row.appendChild(b); modeBtns[m] = b;
    });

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
    var sN = mkSlider("n", -3, 5, 1, state.n, function (v) { setN(v); });
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    resetBtn.addEventListener("click", function () { reset(); });

    function power(z, n) {
      var p = polar(z);
      if (p.mod < 1e-9) return { re: 0, im: 0 };
      var r = Math.pow(p.mod, n), ang = p.arg * Math.PI / 180 * n;
      return { re: r * Math.cos(ang), im: r * Math.sin(ang) };
    }

    function readings() {
      var z1 = state.z1, z2 = state.z2;
      var sum = { re: z1.re + z2.re, im: z1.im + z2.im };
      var prod = { re: z1.re * z2.re - z1.im * z2.im, im: z1.re * z2.im + z1.im * z2.re };
      var conj = { re: z1.re, im: -z1.im };
      var d = z1.re * z1.re + z1.im * z1.im;
      var inv = d > 1e-9 ? { re: z1.re / d, im: -z1.im / d } : { re: 0, im: 0 };
      var pw = power(z1, state.n);
      return {
        z1: Object.assign({}, z1, polar(z1)),
        z2: Object.assign({}, z2, polar(z2)),
        sum: sum, prod: prod, conj: conj, inv: inv, power: pw, n: state.n, mode: state.mode
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function cplx(z) { return "(" + fmt(z.re) + (z.im >= 0 ? " + " : " − ") + fmt(Math.abs(z.im)) + "i)"; }
      parts.push("<span>z₁ = <b>" + F.esc(cplx(r.z1)) + "</b> |z₁|=" + fmt(r.z1.mod) + " arg=" + fmt(r.z1.arg, 1) + "°</span>");
      parts.push("<span>z₂ = <b>" + F.esc(cplx(r.z2)) + "</b></span>");
      parts.push("<span>z₁+z₂ = <b>" + F.esc(cplx(r.sum)) + "</b></span>");
      parts.push("<span>z₁·z₂ = <b>" + F.esc(cplx(r.prod)) + "</b></span>");
      parts.push("<span>共轭 = <b>" + F.esc(cplx(r.conj)) + "</b></span>");
      parts.push("<span>1/z₁ = <b>" + F.esc(cplx(r.inv)) + "</b></span>");
      parts.push("<span>z₁<sup>n</sup> = <b>" + F.esc(cplx(r.power)) + "</b></span>");
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sN.val.textContent = String(r.n);
      Object.keys(modeBtns).forEach(function (m) { modeBtns[m].classList.toggle("active", m === state.mode); });
    }

    /* ---------- 坐标 ---------- */

    function maps() {
      var padL = 34, padR = 16, padT = 18, padB = 28;
      var W = cv.w, H = cv.h;
      function X(x) { return padL + (x + RANGE) / (2 * RANGE) * (W - padL - padR); }
      function Y(y) { return padT + (RANGE - y) / (2 * RANGE) * (H - padT - padB); }
      return { X: X, Y: Y, padL: padL, padR: padR, padT: padT, padB: padB };
    }

    function drawPoint(ctx, z, color, label) {
      var M = maps();
      ctx.fillStyle = color;
      ctx.beginPath(); ctx.arc(M.X(z.re), M.Y(z.im), 5.5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.8; ctx.stroke();
      ctx.font = "11px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(label, M.X(z.re) + 8, M.Y(z.im) - 6);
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

      var r = readings();
      if (state.mode === "power") {
        drawPoint(ctx, r.power, COLOR.purple, "z₁ⁿ");
        // 辐角旋转辅助弧
        ctx.strokeStyle = "rgba(139,92,246,.5)"; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(M.X(0), M.Y(0), 34, -r.z1.arg * Math.PI / 180, -r.z1.arg * Math.PI / 180 * state.n, state.n > 0); ctx.stroke();
      } else {
        drawPoint(ctx, r.sum, COLOR.green, "z₁+z₂");
        drawPoint(ctx, r.prod, COLOR.purple, "z₁·z₂");
      }
      drawPoint(ctx, r.conj, COLOR.red, "共轭");
      drawPoint(ctx, r.z1, COLOR.blue, "z₁");
      drawPoint(ctx, r.z2, COLOR.orange, "z₂");
    }

    function refresh() { updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setZ(which, re, im) {
      var v = { re: clamp(num(re, 0), -RANGE, RANGE), im: clamp(num(im, 0), -RANGE, RANGE) };
      if (which === "z1") state.z1 = v; else state.z2 = v;
      refresh();
    }
    function setN(v) { state.n = Math.round(clamp(num(v, state.n), -3, 5)); refresh(); }
    function setMode(m) { if (MODES.indexOf(m) >= 0) state.mode = m; refresh(); }
    function reset() { state.z1 = def.z1; state.z2 = def.z2; state.n = def.n; state.mode = def.mode; refresh(); }

    var drag = null;
    function canvasPos(e) { var r = cv.canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e), M = maps();
      if (Math.hypot(M.X(state.z1.re) - p.x, M.Y(state.z1.im) - p.y) <= 13) drag = "z1";
      else if (Math.hypot(M.X(state.z2.re) - p.x, M.Y(state.z2.im) - p.y) <= 13) drag = "z2";
      if (drag) { if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId); e.preventDefault(); }
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var p = canvasPos(e), M = maps();
      var wx = (p.x - M.padL) / (cv.w - M.padL - M.padR) * 2 * RANGE - RANGE;
      var wy = RANGE - (p.y - M.padT) / (cv.h - M.padT - M.padB) * 2 * RANGE;
      setZ(drag, wx, wy);
      e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { drag = null; });
    cv.canvas.addEventListener("pointercancel", function () { drag = null; });

    refresh();

    box.__complex_plane = {
      readings: readings,
      state: function () { return { z1: Object.assign({}, state.z1), z2: Object.assign({}, state.z2), n: state.n, mode: state.mode }; },
      setZ: setZ, setN: setN, setMode: setMode, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("complex_plane", createComplexPlane);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
