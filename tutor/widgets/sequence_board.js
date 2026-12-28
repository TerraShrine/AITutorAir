/* sequence_board: 数列互动组件（等差 / 等比 / 递推），纯 Canvas2D，离线零外部依赖。
 * 注册名 "sequence_board"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   mode   {string} "arithmetic" | "geometric" | "recurrence"，默认 "arithmetic"
 *   a1     {number} 首项 a₁，默认 2，范围 [-10, 10]
 *   d      {number} 公差（等差），默认 1，范围 [-3, 3]
 *   q      {number} 公比（等比），默认 1.5，范围 [0.2, 3]
 *   p      {number} 递推系数 a_{n+1}=p·a_n+q₂，默认 1.5，范围 [-2, 2]
 *   q2     {number} 递推常数项，默认 0，范围 [-3, 3]
 *   n      {number} 项数 N，默认 10，范围 [2, 20]
 *
 * 交互：① 切换等差/等比/递推按钮；② 滑块调 a₁、公差/公比/递推系数、项数；③ 复位。
 * 读数：aₙ、Sₙ、公差/公比、各项与前 n 项和。
 * 测试钩子：box.__sequence_board = { readings, state, setMode, setParam, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8"
  };

  var MODES = ["arithmetic", "geometric", "recurrence"];
  var MODE_CN = { arithmetic: "等差", geometric: "等比", recurrence: "递推" };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createSequenceBoard(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var def = {
      title: typeof spec.title === "string" ? spec.title : "数列探索板",
      hint: typeof spec.hint === "string" ? spec.hint : "切换数列类型，调滑块看通项与前 n 项和",
      mode: MODES.indexOf(String(spec.mode)) >= 0 ? String(spec.mode) : "arithmetic",
      a1: clamp(num(spec.a1, 2), -10, 10),
      d: clamp(num(spec.d, 1), -3, 3),
      q: clamp(num(spec.q, 1.5), 0.2, 3),
      p: clamp(num(spec.p, 1.5), -2, 2),
      q2: clamp(num(spec.q2, 0), -3, 3),
      n: Math.round(clamp(num(spec.n, 10), 2, 20)),
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { mode: def.mode, a1: def.a1, d: def.d, q: def.q, p: def.p, q2: def.q2, n: def.n };

    var height = 250;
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
      b.className = "wreset"; b.textContent = MODE_CN[m];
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

    var sA1 = mkSlider("a₁", -10, 10, 0.1, state.a1, function (v) { setParam("a1", v); });
    var sD = mkSlider("公差 d", -3, 3, 0.1, state.d, function (v) { setParam("d", v); });
    var sQ = mkSlider("公比 q", 0.2, 3, 0.05, state.q, function (v) { setParam("q", v); });
    var sP = mkSlider("p", -2, 2, 0.05, state.p, function (v) { setParam("p", v); });
    var sQ2 = mkSlider("q₂", -3, 3, 0.1, state.q2, function (v) { setParam("q2", v); });
    var sN = mkSlider("项数 n", 2, 20, 1, state.n, function (v) { setParam("n", v); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    resetBtn.addEventListener("click", function () { reset(); });

    function compute() {
      var terms = [], S = 0, prev = state.a1;
      for (var k = 1; k <= state.n; k++) {
        var ak;
        if (state.mode === "arithmetic") ak = state.a1 + (k - 1) * state.d;
        else if (state.mode === "geometric") ak = state.a1 * Math.pow(state.q, k - 1);
        else ak = (k === 1) ? state.a1 : state.p * prev + state.q2;
        terms.push(ak); S += ak; prev = ak;
      }
      return { terms: terms, Sn: S, an: terms[terms.length - 1] };
    }

    function readings() {
      var c = compute();
      return {
        mode: state.mode, a1: state.a1, d: state.d, q: state.q, p: state.p, q2: state.q2,
        n: state.n, an: c.an, Sn: c.Sn, terms: c.terms.slice()
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 2 : n) + "</b></span>"); }
      add("aₙ =", r.an); add("Sₙ =", r.Sn);
      if (state.mode === "arithmetic") add("公差 d =", r.d, 1);
      else if (state.mode === "geometric") add("公比 q =", r.q, 2);
      else parts.push("<span>a<sub>n+1</sub> = " + fmt(r.p, 2) + "·a<sub>n</sub> + " + fmt(r.q2, 1) + "</span>");
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sA1.val.textContent = fmt(r.a1, 1);
      sD.val.textContent = fmt(r.d, 1);
      sQ.val.textContent = fmt(r.q, 2);
      sP.val.textContent = fmt(r.p, 2);
      sQ2.val.textContent = fmt(r.q2, 1);
      sN.val.textContent = String(r.n);
    }

    /* ---------- 绘制 ---------- */

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var c = compute(), terms = c.terms;

      var padL = 40, padR = 16, padT = 22, padB = 28;
      var yVals = terms.slice();
      var min = Math.min.apply(null, yVals.concat([0])), max = Math.max.apply(null, yVals.concat([0]));
      if (max - min < 1e-6) { min -= 1; max += 1; }
      function X(k) { return padL + (k - 1) / (state.n - 1) * (W - padL - padR); }
      function Y(y) { return padT + (max - y) / (max - min) * (H - padT - padB); }

      // 网格与轴
      ctx.strokeStyle = COLOR.light; ctx.lineWidth = 1;
      var steps = 4;
      for (var g = 0; g <= steps; g++) {
        var gy = min + (max - min) * g / steps;
        ctx.beginPath(); ctx.moveTo(padL, Y(gy)); ctx.lineTo(W - padR, Y(gy)); ctx.stroke();
      }
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      if (min <= 0 && max >= 0) { ctx.beginPath(); ctx.moveTo(padL, Y(0)); ctx.lineTo(W - padR, Y(0)); ctx.stroke(); }

      // 前 n 项和柱状（浅橙）
      var cum = 0;
      for (var i = 0; i < terms.length; i++) {
        cum += terms[i];
        var bw = Math.max(4, (W - padL - padR) / state.n * 0.5);
        ctx.fillStyle = "rgba(224,122,47,.16)";
        ctx.fillRect(X(i + 1) - bw / 2, Math.min(Y(0), Y(cum)), bw, Math.abs(Y(cum) - Y(0)));
      }

      // 通项折线与点
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 1.8; ctx.beginPath();
      terms.forEach(function (ak, i) {
        var sx = X(i + 1), sy = Y(ak);
        if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
      });
      ctx.stroke();
      terms.forEach(function (ak, i) {
        ctx.fillStyle = COLOR.blue;
        ctx.beginPath(); ctx.arc(X(i + 1), Y(ak), 4.5, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.6; ctx.stroke();
      });

      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
      for (var t = 1; t <= state.n; t += Math.ceil(state.n / 6)) ctx.fillText("a" + t, X(t), H - 10);
      ctx.textAlign = "left";
    }

    function refresh() { syncSliders(); updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setMode(m) { if (MODES.indexOf(m) >= 0) state.mode = m; refresh(); }
    function setParam(name, v) {
      if (name === "a1") state.a1 = clamp(num(v, state.a1), -10, 10);
      else if (name === "d") state.d = clamp(num(v, state.d), -3, 3);
      else if (name === "q") state.q = clamp(num(v, state.q), 0.2, 3);
      else if (name === "p") state.p = clamp(num(v, state.p), -2, 2);
      else if (name === "q2") state.q2 = clamp(num(v, state.q2), -3, 3);
      else if (name === "n") state.n = Math.round(clamp(num(v, state.n), 2, 20));
      refresh();
    }
    function reset() {
      state.mode = def.mode; state.a1 = def.a1; state.d = def.d; state.q = def.q;
      state.p = def.p; state.q2 = def.q2; state.n = def.n;
      refresh();
    }

    function syncSliders() {
      sA1.inp.value = String(state.a1); sD.inp.value = String(state.d);
      sQ.inp.value = String(state.q); sP.inp.value = String(state.p);
      sQ2.inp.value = String(state.q2); sN.inp.value = String(state.n);
      Object.keys(modeBtns).forEach(function (m) { modeBtns[m].classList.toggle("active", m === state.mode); });
    }

    refresh();
    syncSliders();

    box.__sequence_board = {
      readings: readings,
      state: function () { return Object.assign({}, state); },
      setMode: setMode, setParam: setParam, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("sequence_board", createSequenceBoard);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
