/* dist_histogram: 概率统计直方图互动组件（二项 / 正态 / 频率分布），纯 Canvas2D，离线零依赖。
 * 注册名 "dist_histogram"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   mode   {string} "binomial" | "normal" | "frequency"，默认 "binomial"
 *   n      {number} 二项试验次数，默认 10，范围 [2, 20]
 *   p      {number} 单次成功概率，默认 0.5，范围 [0.05, 0.95]
 *   mu     {number} 正态均值 μ，默认 0，范围 [-3, 3]
 *   sigma  {number} 正态标准差 σ，默认 1，范围 [0.3, 2]
 *   data   {number[]} 频率模式的各区间频数，默认 [4,7,9,6,3,2]
 *
 * 交互：① 切换二项/正态/频率按钮；② 滑块调 n、p 或 μ、σ；③ 复位。
 * 读数：均值、方差、峰值概率/密度、μ±σ 区间概率。
 * 测试钩子：box.__dist_histogram = { readings, state, setMode, setParam, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8"
  };

  var MODES = ["binomial", "normal", "frequency"];
  var MODE_CN = { binomial: "二项 B(n,p)", normal: "正态 N(μ,σ)", frequency: "频率直方图" };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 3 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function binomialPmf(n, p) {
    var pmf = [], pk = Math.pow(1 - p, n);
    for (var k = 0; k <= n; k++) {
      pmf.push(pk);
      if (k < n) pk = pk * (n - k) / (k + 1) * p / Math.max(1e-9, 1 - p);
    }
    return pmf;
  }
  function normalPdf(x, mu, sigma) {
    return 1 / (sigma * Math.sqrt(2 * Math.PI)) * Math.exp(-(x - mu) * (x - mu) / (2 * sigma * sigma));
  }

  function createDistHistogram(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var freqData = Array.isArray(spec.data) ? spec.data.map(function (v) { return Math.max(0, num(v, 0)); }) : [4, 7, 9, 6, 3, 2];

    var def = {
      title: typeof spec.title === "string" ? spec.title : "概率分布直方图",
      hint: typeof spec.hint === "string" ? spec.hint : "切换分布类型，调滑块看柱形与概率变化",
      mode: MODES.indexOf(String(spec.mode)) >= 0 ? String(spec.mode) : "binomial",
      n: Math.round(clamp(num(spec.n, 10), 2, 20)),
      p: clamp(num(spec.p, 0.5), 0.05, 0.95),
      mu: clamp(num(spec.mu, 0), -3, 3),
      sigma: clamp(num(spec.sigma, 1), 0.3, 2),
      data: freqData,
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { mode: def.mode, n: def.n, p: def.p, mu: def.mu, sigma: def.sigma, data: def.data.slice() };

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

    var sN = mkSlider("n", 2, 20, 1, state.n, function (v) { setParam("n", v); });
    var sP = mkSlider("p", 0.05, 0.95, 0.01, state.p, function (v) { setParam("p", v); });
    var sMu = mkSlider("μ", -3, 3, 0.1, state.mu, function (v) { setParam("mu", v); });
    var sSigma = mkSlider("σ", 0.3, 2, 0.05, state.sigma, function (v) { setParam("sigma", v); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    resetBtn.addEventListener("click", function () { reset(); });

    function compute() {
      var out = { mean: 0, variance: 0, peakP: 0, peakK: null, probInterval: 0, bars: [], labels: [] };
      if (state.mode === "binomial") {
        var pmf = binomialPmf(state.n, state.p);
        out.bars = pmf; out.labels = pmf.map(function (_, k) { return String(k); });
        out.mean = state.n * state.p;
        out.variance = state.n * state.p * (1 - state.p);
        out.peakP = Math.max.apply(null, pmf);
        var pk = Math.round(state.n * state.p);
        out.peakK = pk;
        out.probInterval = pmf.reduce(function (s, v, k) { return (k >= Math.round(state.mean - Math.sqrt(out.variance)) && k <= Math.round(state.mean + Math.sqrt(out.variance))) ? s + v : s; }, 0);
      } else if (state.mode === "normal") {
        var bars = [];
        for (var x = state.mu - 3 * state.sigma; x <= state.mu + 3 * state.sigma + 1e-9; x += state.sigma / 2) bars.push(x);
        out.bars = bars.map(function (x) { return normalPdf(x, state.mu, state.sigma); });
        out.labels = bars.map(function (x) { return fmt(x, 1); });
        out.mean = state.mu; out.variance = state.sigma * state.sigma;
        out.peakP = normalPdf(state.mu, state.mu, state.sigma);
        out.probInterval = 0.6827;
      } else {
        var data = state.data, total = data.reduce(function (a, b) { return a + b; }, 0);
        var m = total > 0 ? data.reduce(function (s, v, k) { return s + k * v; }, 0) / total : 0;
        var v2 = total > 0 ? data.reduce(function (s, v, k) { return s + v * (k - m) * (k - m); }, 0) / total : 0;
        out.bars = data; out.labels = data.map(function (_, k) { return String(k + 1); });
        out.mean = m; out.variance = v2; out.peakP = Math.max.apply(null, data.concat([0]));
        out.probInterval = 0;
      }
      return out;
    }

    function readings() {
      var c = compute();
      return {
        mode: state.mode, n: state.n, p: state.p, mu: state.mu, sigma: state.sigma,
        mean: c.mean, variance: c.variance, peakP: c.peakP, probInterval: c.probInterval,
        data: state.data.slice()
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 3 : n) + "</b></span>"); }
      add("均值 E(X) =", r.mean, 2); add("方差 D(X) =", r.variance, 2);
      if (state.mode === "binomial") add("峰值 P(X=" + (r.peakK == null ? "" : r.peakK) + ") =", r.peakP, 3);
      else if (state.mode === "normal") add("峰值密度 =", r.peakP, 3);
      else add("最高频数 =", r.peakP, 1);
      if (state.mode === "normal") add("P(μ−σ<X<μ+σ) ≈", r.probInterval, 4);
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sN.val.textContent = String(r.n); sP.val.textContent = fmt(r.p, 2);
      sMu.val.textContent = fmt(r.mu, 1); sSigma.val.textContent = fmt(r.sigma, 2);
    }

    /* ---------- 绘制 ---------- */

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var c = compute(), bars = c.bars;
      var padL = 40, padR = 16, padT = 22, padB = 30;
      var max = Math.max.apply(null, bars.concat([0.0001]));
      var bw = (W - padL - padR) / bars.length * 0.7;

      ctx.strokeStyle = COLOR.light; ctx.lineWidth = 1;
      for (var g = 0; g <= 4; g++) {
        var gy = padT + (H - padT - padB) * g / 4;
        ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      }
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(padL, padT); ctx.lineTo(padL, H - padB); ctx.lineTo(W - padR, H - padB); ctx.stroke();

      bars.forEach(function (v, i) {
        var x = padL + (W - padL - padR) * (i + 0.5) / bars.length - bw / 2;
        var bh = (v / max) * (H - padT - padB);
        ctx.fillStyle = state.mode === "frequency" ? "rgba(224,122,47,.7)" : "rgba(47,107,255,.72)";
        ctx.fillRect(x, H - padB - bh, bw, bh);
        ctx.font = "9px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
        if (bars.length <= 12 || i % 2 === 0) ctx.fillText(c.labels[i], x + bw / 2, H - 16);
      });

      // 正态曲线叠加
      if (state.mode === "normal") {
        ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 2; ctx.beginPath();
        var steps = 80;
        for (var s = 0; s <= steps; s++) {
          var x = state.mu - 3 * state.sigma + 6 * state.sigma * s / steps;
          var y = normalPdf(x, state.mu, state.sigma);
          var sx = padL + (x - (state.mu - 3 * state.sigma)) / (6 * state.sigma) * (W - padL - padR);
          var sy = H - padB - y / max * (H - padT - padB);
          if (s === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        }
        ctx.stroke();
      }
    }

    function refresh() { syncSliders(); updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setMode(m) { if (MODES.indexOf(m) >= 0) state.mode = m; refresh(); }
    function setParam(name, v) {
      if (name === "n") state.n = Math.round(clamp(num(v, state.n), 2, 20));
      else if (name === "p") state.p = clamp(num(v, state.p), 0.05, 0.95);
      else if (name === "mu") state.mu = clamp(num(v, state.mu), -3, 3);
      else if (name === "sigma") state.sigma = clamp(num(v, state.sigma), 0.3, 2);
      refresh();
    }
    function reset() {
      state.mode = def.mode; state.n = def.n; state.p = def.p; state.mu = def.mu; state.sigma = def.sigma;
      state.data = def.data.slice();
      refresh();
    }

    function syncSliders() {
      sN.inp.value = String(state.n); sP.inp.value = String(state.p);
      sMu.inp.value = String(state.mu); sSigma.inp.value = String(state.sigma);
      Object.keys(modeBtns).forEach(function (m) { modeBtns[m].classList.toggle("active", m === state.mode); });
    }

    refresh();
    syncSliders();

    box.__dist_histogram = {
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
      window.SkydiveWidgets.register("dist_histogram", createDistHistogram);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
