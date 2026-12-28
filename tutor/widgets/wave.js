/* wave: 机械波 / 声波互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("wave", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   f  频率 Hz (2)      A  振幅 (18 px)      lambda 波长 m (3)
 *   shape 波形：sine 正弦 / square 方波 / overlay 两列叠加 (sine)
 * 关系：ω=2πf，k=2π/λ，v=λf，T=1/f；质点位移 y=A·sin(ωt−kx)。
 * 测试钩子：box.__wave = {state, readings, setF, setA, setLambda, setShape, play, pause, reset}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a" };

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

    var SHAPES = ["sine", "square", "overlay"];
    var def = {
      title: typeof spec.title === "string" ? spec.title : "机械波",
      hint: typeof spec.hint === "string" ? spec.hint : "调频率/振幅/波长，红点为上下振动的质点",
      f: clamp(num(spec.f, 2), 0.5, 5),
      A: clamp(num(spec.A, 18), 4, 30),
      lambda: clamp(num(spec.lambda, 3), 1, 6),
      shape: SHAPES.indexOf(String(spec.shape)) >= 0 ? String(spec.shape) : "sine"
    };

    var box = shell(host, def.title, def.hint);
    var state = { f: def.f, A: def.A, lambda: def.lambda, shape: def.shape, t: 0, playing: true };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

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
    var slF = makeSlider("f=", 0.5, 5, 0.1, state.f, function (v) { state.f = v; refresh(); });
    var slA = makeSlider("A=", 4, 30, 1, state.A, function (v) { state.A = v; refresh(); });
    var slL = makeSlider("λ=", 1, 6, 0.1, state.lambda, function (v) { state.lambda = v; refresh(); });

    var shapeLab = document.createElement("label"); shapeLab.textContent = "波形 ";
    var shapeSel = document.createElement("select");
    [["sine", "正弦"], ["square", "方波"], ["overlay", "两列叠加"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; shapeSel.appendChild(op);
    });
    shapeSel.value = state.shape; shapeLab.appendChild(shapeSel); row.appendChild(shapeLab);

    var playBtn = document.createElement("button"); playBtn.className = "wreset active"; row.appendChild(playBtn);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    var last = {};
  function shapeVal(phi) {
      if (state.shape === "square") return Math.sin(phi) >= 0 ? 1 : -1;
      if (state.shape === "overlay") return Math.sin(phi) + 0.6 * Math.sin(phi + Math.PI / 3);
      return Math.sin(phi);
    }
    function solve() {
      var omega = 2 * Math.PI * state.f;
      var k = 2 * Math.PI / state.lambda;
      var T = 1 / state.f;
      var v = state.lambda * state.f;
      // 数据域：画布横向展示 2 个波长
      var y1 = state.A * shapeVal(omega * state.t - k * 0.5 * state.lambda);
      var y2 = state.A * shapeVal(omega * state.t - k * 1.3 * state.lambda);
      last = { omega: omega, k: k, T: T, v: v, y1: y1, y2: y2 };
      return last;
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var cy = H / 2;
      // 坐标轴
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(16, cy); ctx.lineTo(W - 16, cy); ctx.stroke();
      // 波形：横向 2λ
      var N = 120;
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 2; ctx.beginPath();
      for (var i = 0; i <= N; i++) {
        var xm = 2 * state.lambda * i / N;
        var phi = last.omega * state.t - last.k * xm;
        var y = state.A * shapeVal(phi);
        var px = 16 + (W - 32) * i / N;
        var py = cy - y;
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();
      // 两个质点
      function particle(xFrac, yVal) {
        var px = 16 + (W - 32) * xFrac;
        ctx.fillStyle = COLOR.red;
        ctx.beginPath(); ctx.arc(px, cy - yVal, 6, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = COLOR.red; ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(px, cy); ctx.lineTo(px, cy - yVal); ctx.stroke();
        ctx.setLineDash([]);
      }
      particle(0.25, last.y1); particle(0.65, last.y2);
    }

    function updateReadout() {
      var parts = [];
      function add(label, val, unit) { parts.push("<span>" + F.esc(label) + " <b>" + F.fmt(val, 2) + " " + F.esc(unit) + "</b></span>"); }
      add("f", state.f, "Hz"); add("λ", state.lambda, "m"); add("v=λf", last.v, "m/s");
      add("T", last.T, "s"); add("y₁", last.y1, "px"); add("y₂", last.y2, "px");
      readout.innerHTML = parts.join("");
      slF.out.textContent = fmt(state.f, 1); slA.out.textContent = fmt(state.A, 0); slL.out.textContent = fmt(state.lambda, 1);
      playBtn.textContent = state.playing ? "暂停" : "▶ 播放";
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setF(v) { state.f = clamp(num(v, state.f), 0.5, 5); slF.set(state.f); refresh(); }
    function setA(v) { state.A = clamp(num(v, state.A), 4, 30); slA.set(state.A); refresh(); }
    function setLambda(v) { state.lambda = clamp(num(v, state.lambda), 1, 6); slL.set(state.lambda); refresh(); }
    function setShape(s) { if (SHAPES.indexOf(String(s)) >= 0) { state.shape = String(s); shapeSel.value = state.shape; refresh(); } }
    function play() { state.playing = true; refresh(); }
    function pause() { state.playing = false; refresh(); }
    function reset() {
      state.f = def.f; state.A = def.A; state.lambda = def.lambda; state.shape = def.shape; state.t = 0; state.playing = true;
      slF.set(state.f); slA.set(state.A); slL.set(state.lambda); shapeSel.value = state.shape;
      refresh();
    }

    shapeSel.addEventListener("change", function () { setShape(shapeSel.value); });
    playBtn.addEventListener("click", function () { state.playing ? pause() : play(); });
    resetBtn.addEventListener("click", reset);

    var raf = 0, lastT = 0;
    function tick(ts) {
      var dt = lastT ? Math.min(0.05, (ts - lastT) / 1000) : 0.016;
      lastT = ts;
      if (state.playing) { state.t += dt; refresh(); }
      raf = requestAnimationFrame(tick);
    }

    box.__wave = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setF: setF, setA: setA, setLambda: setLambda, setShape: setShape, play: play, pause: pause, reset: reset,
      solve: solve
    };

    function resize() {
      var h = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    refresh();
    raf = requestAnimationFrame(tick);
    return { resize: resize, dispose: function () { cancelAnimationFrame(raf); } };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("wave", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
