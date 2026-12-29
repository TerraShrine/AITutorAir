/* unit_circle: 三角函数联动互动组件（纯 Canvas2D，离线零外部依赖）。
 * 注册名 "unit_circle"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省，缺省/NaN/越界走默认值）：
 *   title   {string} 卡片标题
 *   note    {string} 提示语，附加在读数条末尾
 *   theta   {number} 初始角 θ（度），默认 30，范围 [-360, 720]
 *   A       {number} 振幅，默认 1，范围 [0, 2]
 *   omega   {number} 角频率 ω，默认 1，范围 [0.2, 3]
 *   phi     {number} 初相 φ（弧度），默认 0，范围 [-π, π]
 *
 * 交互：① 拖动单位圆上的蓝色角度点改 θ；② 滑块调 θ / A / ω / φ；③ 复位按钮。
 * 读数：θ(度/弧度)、sinθ、cosθ、A、ω、φ。
 * 测试钩子：box.__unit_circle = { readings, state, setTheta, setA, setOmega, setPhi, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8", soft: "#f1f4fb"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 3 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createUnitCircle(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var def = {
      title: typeof spec.title === "string" ? spec.title : "单位圆与正弦曲线",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动圆点改角度，调滑块看振幅/周期/相位变化",
      theta: clamp(num(spec.theta, 30), -360, 720),
      A: clamp(num(spec.A, 1), 0, 2),
      omega: clamp(num(spec.omega, 1), 0.2, 3),
      phi: clamp(num(spec.phi, 0), -Math.PI, Math.PI),
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { theta: def.theta, A: def.A, omega: def.omega, phi: def.phi };

    var height = 250;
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

    var sTheta = mkSlider("θ", 0, 360, 1, state.theta, function (v) { setTheta(v); });
    var sA = mkSlider("A", 0, 2, 0.1, state.A, function (v) { setA(v); });
    var sOmega = mkSlider("ω", 0.2, 3, 0.1, state.omega, function (v) { setOmega(v); });
    var sPhi = mkSlider("φ", -3.14, 3.14, 0.05, state.phi, function (v) { setPhi(v); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    resetBtn.addEventListener("click", function () { reset(); });

    function readings() {
      var th = state.theta * Math.PI / 180;
      return {
        thetaDeg: state.theta, thetaRad: th,
        sin: Math.sin(th), cos: Math.cos(th),
        A: state.A, omega: state.omega, phi: state.phi
      };
    }

    function syncSliders() {
      sTheta.inp.value = String(state.theta);
      sA.inp.value = String(state.A);
      sOmega.inp.value = String(state.omega);
      sPhi.inp.value = String(state.phi);
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 3 : n) + "</b></span>"); }
      add("θ =", r.thetaDeg, 1); parts.push("<span>(" + fmt(r.thetaRad, 3) + " rad)</span>");
      add("sinθ =", r.sin); add("cosθ =", r.cos);
      add("A =", r.A, 1); add("ω =", r.omega, 1); add("φ =", r.phi, 2);
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sTheta.val.textContent = fmt(r.thetaDeg, 1);
      sA.val.textContent = fmt(r.A, 1);
      sOmega.val.textContent = fmt(r.omega, 1);
      sPhi.val.textContent = fmt(r.phi, 2);
    }

    /* ---------- 绘制 ---------- */

    function drawAxes(ctx, x0, x1, y0, y1, X, Y) {
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.1;
      if (y0 <= 0 && y1 >= 0) { ctx.beginPath(); ctx.moveTo(X(x0), Y(0)); ctx.lineTo(X(x1), Y(0)); ctx.stroke(); }
      if (x0 <= 0 && x1 >= 0) { ctx.beginPath(); ctx.moveTo(X(0), Y(y0)); ctx.lineTo(X(0), Y(y1)); ctx.stroke(); }
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);

      var R = 78, cx = 118, cy = H / 2;
      var th = state.theta * Math.PI / 180;
      var px = cx + R * Math.cos(th), py = cy - R * Math.sin(th);

      // 左：单位圆
      ctx.strokeStyle = COLOR.light; ctx.lineWidth = 1;
      for (var gx = -R; gx <= R; gx += R / 2) {
        ctx.beginPath(); ctx.moveTo(cx + gx, cy - R); ctx.lineTo(cx + gx, cy + R); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(cx - R, cy + gx); ctx.lineTo(cx + R, cy + gx); ctx.stroke();
      }
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(cx - R - 14, cy); ctx.lineTo(cx + R + 14, cy); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx, cy - R - 14); ctx.lineTo(cx, cy + R + 14); ctx.stroke();
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();

      // 角弧
      ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(cx, cy, 26, -th, 0, th > 0); ctx.stroke();

      // sin 线段（蓝，竖直）/ cos 线段（橙，水平）
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.moveTo(px, cy); ctx.lineTo(px, py); ctx.stroke();
      ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(px, cy); ctx.stroke();

      // 半径 OP
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(px, py); ctx.stroke();

      // 点
      ctx.fillStyle = COLOR.blue;
      ctx.beginPath(); ctx.arc(px, py, 6, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke();

      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
      ctx.fillText("sinθ", px, py - 8);
      ctx.textAlign = "left"; ctx.fillText("cosθ", cx + 4, cy + 14);

      // 右：y = A·sin(ωx+φ)
      var xL = 236, xR = W - 16, yC = H / 2, amp = 72;
      var x0 = 0, x1 = 2 * Math.PI, half = Math.max(0.4, state.A + 0.2);
      function X(x) { return xL + (x - x0) / (x1 - x0) * (xR - xL); }
      function Y(y) { return yC - y / half * amp; }
      drawAxes(ctx, x0, x1, -half, half, X, Y);

      ctx.strokeStyle = COLOR.light; ctx.lineWidth = 1;
      for (var gx2 = 0; gx2 <= 2 * Math.PI; gx2 += Math.PI / 2) {
        ctx.beginPath(); ctx.moveTo(X(gx2), yC - amp); ctx.lineTo(X(gx2), yC + amp); ctx.stroke();
      }

      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 2; ctx.beginPath();
      var steps = 120;
      for (var i = 0; i <= steps; i++) {
        var x = x0 + (x1 - x0) * i / steps;
        var y = state.A * Math.sin(state.omega * x + state.phi);
        var sx = X(x), sy = Y(y);
        if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
      }
      ctx.stroke();

      // 当前点
      var cy2 = state.A * Math.sin(state.omega * th + state.phi);
      ctx.fillStyle = COLOR.orange;
      ctx.beginPath(); ctx.arc(X(th), Y(cy2), 5.5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke();

      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "left";
      ctx.fillText("y = " + fmt(state.A, 1) + "·sin(" + fmt(state.omega, 1) + "x" +
        (state.phi >= 0 ? " + " : " − ") + fmt(Math.abs(state.phi), 2) + ")", xL + 4, 16);
    }

    function refresh() { syncSliders(); updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setTheta(v) { state.theta = clamp(num(v, state.theta), -360, 720); refresh(); }
    function setA(v) { state.A = clamp(num(v, state.A), 0, 2); refresh(); }
    function setOmega(v) { state.omega = clamp(num(v, state.omega), 0.2, 3); refresh(); }
    function setPhi(v) { state.phi = clamp(num(v, state.phi), -Math.PI, Math.PI); refresh(); }

    function reset() {
      state.theta = def.theta; state.A = def.A; state.omega = def.omega; state.phi = def.phi;
      refresh();
    }

    var dragging = false;
    function canvasPos(e) {
      var r = cv.canvas.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    }
    function dragPoint() {
      var R = 78, cx = 118, cy = cv.h / 2;
      var th = state.theta * Math.PI / 180;
      return { x: cx + R * Math.cos(th), y: cy - R * Math.sin(th) };
    }
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e), q = dragPoint();
      if (Math.hypot(p.x - q.x, p.y - q.y) <= 20) {
        dragging = true;
        if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId);
        e.preventDefault();
      }
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      var p = canvasPos(e), cx = 118, cy = cv.h / 2;
      var deg = Math.atan2(-(p.y - cy), p.x - cx) * 180 / Math.PI;
      setTheta(deg);
      e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { dragging = false; });
    cv.canvas.addEventListener("pointercancel", function () { dragging = false; });

    /* ---------- 测试钩子 ---------- */
    box.__unit_circle = {
      readings: readings,
      state: function () { return Object.assign({}, state); },
      setTheta: setTheta, setA: setA, setOmega: setOmega, setPhi: setPhi, reset: reset
    };

    function resize() {
      // r12：始终按原始设计高度 250 请求，由 resizeCanvas 统一按白板密度（__canvasCap）钳位；
      // 这样从紧致恢复普通密度时画布也能回到 250（此前用 cv.h 会被永久锁在小高度）。
      var h = 250;
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    refresh();
    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("unit_circle", createUnitCircle);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
