/* collision: 一维碰撞互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("collision", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   m1 物块1质量 kg (2)   m2 物块2质量 kg (1)
 *   v1 物块1初速度 m/s (3)  v2 物块2初速度 m/s (-2)
 *   e  恢复系数 0(完全非弹性)~1(完全弹性) (0.8)
 * 碰撞公式（动量守恒 + 相对分离速度 = e·接近速度）：
 *   v1' = [m1v1+m2v2 − e·m2(v1−v2)] / (m1+m2)
 *   v2' = [m1v1+m2v2 + e·m1(v1−v2)] / (m1+m2)
 * 动量 P=mv；动能 K=½mv²；损失 ΔK=K₀−K₁。
 * 测试钩子：box.__collision = {state, readings, setM1, setM2, setV1, setV2, setE, play, reset}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb" };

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
      title: typeof spec.title === "string" ? spec.title : "一维碰撞",
      hint: typeof spec.hint === "string" ? spec.hint : "调质量/初速度/恢复系数，▶ 播放碰撞过程",
      m1: clamp(num(spec.m1, 2), 0.5, 10),
      m2: clamp(num(spec.m2, 1), 0.5, 10),
      v1: clamp(num(spec.v1, 3), -10, 10),
      v2: clamp(num(spec.v2, -2), -10, 10),
      e: clamp(num(spec.e, 0.8), 0, 1)
    };

    var box = shell(host, def.title, def.hint);
    var state = { m1: def.m1, m2: def.m2, v1: def.v1, v2: def.v2, e: def.e,
                  x1: 0, x2: 0, collided: false, playing: false };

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
    var slM1 = makeSlider("m₁=", 0.5, 10, 0.1, state.m1, function (v) { state.m1 = v; resetSim(); });
    var slM2 = makeSlider("m₂=", 0.5, 10, 0.1, state.m2, function (v) { state.m2 = v; resetSim(); });
    var slV1 = makeSlider("v₁=", -10, 10, 0.1, state.v1, function (v) { state.v1 = v; resetSim(); });
    var slV2 = makeSlider("v₂=", -10, 10, 0.1, state.v2, function (v) { state.v2 = v; resetSim(); });
    var slE = makeSlider("e=", 0, 1, 0.05, state.e, function (v) { state.e = v; resetSim(); });

    var playBtn = document.createElement("button"); playBtn.className = "wreset active"; row.appendChild(playBtn);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    var last = {};
    function solve() {
      var M = state.m1 + state.m2;
      var v1p = (state.m1 * state.v1 + state.m2 * state.v2 - state.e * state.m2 * (state.v1 - state.v2)) / M;
      var v2p = (state.m1 * state.v1 + state.m2 * state.v2 + state.e * state.m1 * (state.v1 - state.v2)) / M;
      var P0 = state.m1 * state.v1 + state.m2 * state.v2;
      var P1 = state.m1 * v1p + state.m2 * v2p;
      var K0 = 0.5 * state.m1 * state.v1 * state.v1 + 0.5 * state.m2 * state.v2 * state.v2;
      var K1 = 0.5 * state.m1 * v1p * v1p + 0.5 * state.m2 * v2p * v2p;
      last = { v1p: v1p, v2p: v2p, P0: P0, P1: P1, K0: K0, K1: K1, Kloss: K0 - K1 };
      return last;
    }

    var boxW = 42;
    function layoutX() {
      var W = cv.w;
      return { x1: 0.18 * W, x2: 0.78 * W, railY: cv.h / 2 };
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var L = layoutX();
      // 导轨
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(20, L.railY + boxW / 2); ctx.lineTo(W - 20, L.railY + boxW / 2); ctx.stroke();

      function block(x, v, color, label) {
        ctx.fillStyle = COLOR.soft; ctx.strokeStyle = color; ctx.lineWidth = 2;
        ctx.fillRect(x - boxW / 2, L.railY - boxW / 2, boxW, boxW);
        ctx.strokeRect(x - boxW / 2, L.railY - boxW / 2, boxW, boxW);
        ctx.fillStyle = color; ctx.font = "11px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
        ctx.fillText(label, x, L.railY + 4);
        if (Math.abs(v) > 1e-6) {
          var s = v > 0 ? 1 : -1;
          ctx.strokeStyle = color; ctx.lineWidth = 1.8;
          ctx.beginPath(); ctx.moveTo(x, L.railY - boxW / 2 - 6);
          ctx.lineTo(x + s * 26, L.railY - boxW / 2 - 6); ctx.stroke();
          ctx.fillStyle = color;
          ctx.beginPath(); ctx.arc(x + s * 26, L.railY - boxW / 2 - 6, 3, 0, Math.PI * 2); ctx.fill();
        }
      }
  var v1Draw = state.collided ? last.v1p : state.v1;
      var v2Draw = state.collided ? last.v2p : state.v2;
      block(state.x1, v1Draw, COLOR.blue, "m₁");
      block(state.x2, v2Draw, COLOR.orange, "m₂");
    }

    function updateReadout() {
      var parts = [];
      function add(label, val, unit) { parts.push("<span>" + F.esc(label) + " <b>" + F.fmt(val, 2) + " " + F.esc(unit) + "</b></span>"); }
      add("v₁'", last.v1p, "m/s"); add("v₂'", last.v2p, "m/s");
      add("P前", last.P0, "kg·m/s"); add("P后", last.P1, "kg·m/s");
      add("K前", last.K0, "J"); add("K后", last.K1, "J"); add("ΔK", last.Kloss, "J");
      readout.innerHTML = parts.join("");
      slM1.out.textContent = fmt(state.m1, 1); slM2.out.textContent = fmt(state.m2, 1);
      slV1.out.textContent = fmt(state.v1, 1); slV2.out.textContent = fmt(state.v2, 1); slE.out.textContent = fmt(state.e, 2);
      playBtn.textContent = state.playing ? "暂停" : "▶ 播放";
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function resetSim() {
      var L = layoutX();
      state.x1 = L.x1; state.x2 = L.x2; state.collided = false; state.playing = false;
      refresh();
    }
    function play() { state.playing = true; refresh(); }
    function reset() {
      state.m1 = def.m1; state.m2 = def.m2; state.v1 = def.v1; state.v2 = def.v2; state.e = def.e;
      slM1.set(state.m1); slM2.set(state.m2); slV1.set(state.v1); slV2.set(state.v2); slE.set(state.e);
      resetSim();
    }

    function setM1(v) { state.m1 = clamp(num(v, state.m1), 0.5, 10); slM1.set(state.m1); resetSim(); }
    function setM2(v) { state.m2 = clamp(num(v, state.m2), 0.5, 10); slM2.set(state.m2); resetSim(); }
    function setV1(v) { state.v1 = clamp(num(v, state.v1), -10, 10); slV1.set(state.v1); resetSim(); }
    function setV2(v) { state.v2 = clamp(num(v, state.v2), -10, 10); slV2.set(state.v2); resetSim(); }
    function setE(v) { state.e = clamp(num(v, state.e), 0, 1); slE.set(state.e); resetSim(); }

    playBtn.addEventListener("click", function () { state.playing ? (state.playing = false) : play(); });
    resetBtn.addEventListener("click", reset);

    var raf = 0, lastT = 0;
    function tick(ts) {
      var dt = lastT ? Math.min(0.05, (ts - lastT) / 1000) : 0.016;
      lastT = ts;
      if (state.playing) {
        if (!state.collided) {
          state.x1 += state.v1 * dt * 22;
          state.x2 += state.v2 * dt * 22;
          if (state.x1 + boxW / 2 >= state.x2 - boxW / 2) { state.collided = true; }
        } else {
          state.x1 += last.v1p * dt * 22;
          state.x2 += last.v2p * dt * 22;
          if (state.x1 < 20 || state.x2 > cv.w - 20 || state.x1 > state.x2) state.playing = false;
        }
        refresh();
      }
      raf = requestAnimationFrame(tick);
    }

    box.__collision = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setM1: setM1, setM2: setM2, setV1: setV1, setV2: setV2, setE: setE, play: play, reset: reset,
      solve: solve
    };

    function resize() {
      var h = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      resetSim();
    }

    resetSim();
    raf = requestAnimationFrame(tick);
    return { resize: resize, dispose: function () { cancelAnimationFrame(raf); } };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("collision", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
