/* equilibrium: 化学平衡 A ⇌ 2B 互动组件（纯 Canvas2D / DOM，离线零依赖，简化模型）。
 * register("equilibrium", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   A0      初始 A 浓度 mol/L (1.0)
 *   temp    温度 ℃ (25)        volume 体积 L (1)
 * 简化动力学模型：正反应速率 rf=kf·[A]，逆反应 rr=kr·[B]²；K=kf/kr；
 *   d[A]/dt=−(rf−rr)，d[B]/dt=2(rf−rr)；假定正反应吸热，升温 K 增大；
 *   Q=[B]²/[A]，Q<K 正向移动(→)，Q>K 逆向移动(←)，接近则平衡不移动。
 * 说明：本组件为教学简化模型，未做活度系数与实际热容计算。
 * 测试钩子：box.__equilibrium = {state, readings, setA0, setTemp, setVolume, reset}。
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

    var def = {
      title: typeof spec.title === "string" ? spec.title : "化学平衡 A ⇌ 2B",
      hint: typeof spec.hint === "string" ? spec.hint : "调初始浓度/温度/体积，观察正逆速率与浓度曲线",
      A0: clamp(num(spec.A0, 1.0), 0.2, 2.5),
      temp: clamp(num(spec.temp, 25), 0, 100),
      volume: clamp(num(spec.volume, 1), 0.5, 3)
    };

    var box = shell(host, def.title, def.hint);
    var state = { A0: def.A0, temp: def.temp, volume: def.volume, A: 0, B: 0, t: 0 };
    var hist = { t: [], A: [], B: [], rf: [], rr: [] };

    var height = Math.max(240, Math.min(300, Math.round(window.innerHeight * 0.28)));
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
    var slA0 = makeSlider("初始[A]=", 0.2, 2.5, 0.05, state.A0, function (v) { state.A0 = v; resetMix(); });
    var slT = makeSlider("温度=", 0, 100, 1, state.temp, function (v) { state.temp = v; refresh(); });
    var slV = makeSlider("体积=", 0.5, 3, 0.05, state.volume, function (v) { state.volume = v; resetMix(); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    var last = {};
    function Kvalue() {
      // 假定正反应吸热：升温 K 增大；K ∈ [0.05, 20]
      return clamp(Math.pow(10, (state.temp - 25) / 50), 0.05, 20);
    }
    function solve() {
      var K = Kvalue();
      var kf = 1.0, kr = kf / K;
      var rf = kf * state.A;
      var rr = kr * state.B * state.B;
  var Q = state.A > 1e-6 ? state.B * state.B / state.A : Infinity;
      var dir;
      if (Q === Infinity || Math.abs(Q - K) / K < 0.06) dir = "平衡 · 不移动";
      else dir = Q < K ? "→ 正向移动" : "← 逆向移动";
      last = { K: K, Q: Q, A: state.A, B: state.B, rf: rf, rr: rr, dir: dir };
      return last;
    }

    function resetMix() {
      state.A = state.A0 / state.volume;
      state.B = 0; state.t = 0;
      hist.t.length = 0; hist.A.length = 0; hist.B.length = 0; hist.rf.length = 0; hist.rr.length = 0;
      refresh();
    }

    function step(dt) {
  var K = Kvalue(), kr = 1 / K;
      var rf = 1.0 * state.A, rr = kr * state.B * state.B;
      var d = rf - rr;
      state.A = Math.max(0, state.A - d * dt);
      state.B = Math.max(0, state.B + 2 * d * dt);
      state.t += dt;
      hist.t.push(state.t); hist.A.push(state.A); hist.B.push(state.B);
      hist.rf.push(rf); hist.rr.push(rr);
      if (hist.t.length > 160) { hist.t.shift(); hist.A.shift(); hist.B.shift(); hist.rf.shift(); hist.rr.shift(); }
    }

    function panel(yb, yh) {
      var ctx = cv.ctx, W = cv.w;
      ctx.strokeStyle = "#e6ecf8"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(16, yb + yh); ctx.lineTo(W - 16, yb + yh); ctx.stroke();
      return { left: 28, right: W - 20, top: yb, h: yh };
    }
    function series(p, data, maxV, color, label) {
      if (!data.length) return;
      var ctx = cv.ctx;
      var tmax = Math.max(hist.t[hist.t.length - 1], 1);
      var ymax = Math.max(maxV, 0.1);
      ctx.strokeStyle = color; ctx.lineWidth = 1.8; ctx.beginPath();
      for (var i = 0; i < data.length; i++) {
        var px = p.left + (p.right - p.left) * hist.t[i] / tmax;
        var py = p.top + p.h - p.h * data[i] / ymax;
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();
      ctx.fillStyle = color; ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(label, p.right - 70, p.top + 12);
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var p1 = panel(14, (H - 40) / 2 - 6);
      var p2 = panel(p1.top + p1.h + 16, (H - 40) / 2 - 6);
      var concMax = Math.max(state.A, state.B, 0.2);
      series(p1, hist.A, concMax, COLOR.blue, "[A]");
      series(p1, hist.B, concMax, COLOR.orange, "[B]");
      var rateMax = Math.max.apply(null, hist.rf.concat(hist.rr, [0.1]));
      series(p2, hist.rf, rateMax, COLOR.green, "v正");
      series(p2, hist.rr, rateMax, COLOR.red, "v逆");
      ctx.fillStyle = COLOR.gray; ctx.font = "10px -apple-system, PingFang SC, sans-serif";
      ctx.fillText("浓度–时间", 20, p1.top + 12);
      ctx.fillText("速率–时间", 20, p2.top + 12);
    }

    function updateReadout() {
      var parts = [];
      function add(label, val, unit) { parts.push("<span>" + F.esc(label) + " <b>" + F.fmt(val, 2) + " " + F.esc(unit) + "</b></span>"); }
      add("K", last.K, ""); add("Q", last.Q, ""); add("[A]", state.A, "mol/L"); add("[B]", state.B, "mol/L");
      add("v正", last.rf, ""); add("v逆", last.rr, "");
      parts.push("<span>" + F.esc(last.dir) + "</span>");
      readout.innerHTML = parts.join("");
      slA0.out.textContent = fmt(state.A0, 2); slT.out.textContent = fmt(state.temp, 0); slV.out.textContent = fmt(state.volume, 2);
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setA0(v) { state.A0 = clamp(num(v, state.A0), 0.2, 2.5); slA0.set(state.A0); resetMix(); }
    function setTemp(v) { state.temp = clamp(num(v, state.temp), 0, 100); slT.set(state.temp); refresh(); }
    function setVolume(v) { state.volume = clamp(num(v, state.volume), 0.5, 3); slV.set(state.volume); resetMix(); }
    function reset() {
      state.A0 = def.A0; state.temp = def.temp; state.volume = def.volume;
      slA0.set(state.A0); slT.set(state.temp); slV.set(state.volume);
      resetMix();
    }

    resetBtn.addEventListener("click", reset);

    var raf = 0;
    function tick() { step(0.03); refresh(); raf = requestAnimationFrame(tick); }

    box.__equilibrium = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setA0: setA0, setTemp: setTemp, setVolume: setVolume, reset: reset,
      solve: solve
    };

    function resize() {
      var h = Math.max(240, Math.min(300, Math.round(window.innerHeight * 0.28)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    resetMix();
    raf = requestAnimationFrame(tick);
    return { resize: resize, dispose: function () { cancelAnimationFrame(raf); } };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("equilibrium", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
