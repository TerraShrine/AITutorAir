/* projectile: 平抛 / 斜抛运动互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("projectile", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   v0  初速度 m/s (12)      theta 抛射角 ° (45)      h  初始高度 m (2)
 * 运动学（g=9.8 m/s²）：
 *   vx = v0 cosθ；vy0 = v0 sinθ；x(t)=vx·t；y(t)=h+vy0·t−½gt²；
 *   飞行时间 T=(vy0+√(vy0²+2gh))/g；射高 yMax=h+vy0²/(2g)；射程 R=vx·T；
 *   vy(t)=vy0−gt；v=√(vx²+vy²)。
 * 测试钩子：box.__projectile = {state, readings, setV0, setAngle, setHeight, play, pause, reset}。
 */
(function () {
  "use strict";

  var G = 9.8;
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
      title: typeof spec.title === "string" ? spec.title : "抛体运动",
      hint: typeof spec.hint === "string" ? spec.hint : "调初速度/角度/高度，▶ 播放轨迹动画，可暂停",
      v0: clamp(num(spec.v0, 12), 0, 30),
      theta: clamp(num(spec.theta, 45), 0, 80),
      h: clamp(num(spec.h, 2), 0, 20)
    };

    var box = shell(host, def.title, def.hint);
    var state = { v0: def.v0, theta: def.theta, h: def.h, t: 0, playing: false };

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
    var slV = makeSlider("v₀=", 0, 30, 0.5, state.v0, function (v) { state.v0 = v; restart(); });
    var slTh = makeSlider("θ=", 0, 80, 1, state.theta, function (v) { state.theta = v; restart(); });
    var slH = makeSlider("h=", 0, 20, 0.5, state.h, function (v) { state.h = v; restart(); });

    var playBtn = document.createElement("button"); playBtn.className = "wreset active"; row.appendChild(playBtn);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    var last = {};
    function solve() {
      var th = state.theta * Math.PI / 180;
      var vx = state.v0 * Math.cos(th);
      var vy0 = state.v0 * Math.sin(th);
      var T = (vy0 + Math.sqrt(Math.max(0, vy0 * vy0 + 2 * G * state.h))) / G;
      var yMax = state.h + (vy0 > 0 ? vy0 * vy0 / (2 * G) : 0);
      var range = vx * T;
      var t = clamp(state.t, 0, T);
      var vy = vy0 - G * t;
      var x = vx * t, y = state.h + vy0 * t - 0.5 * G * t * t;
      last = { vx: vx, vy0: vy0, vy: vy, v: Math.sqrt(vx * vx + vy * vy), T: T, yMax: yMax, range: range,
               t: t, x: x, y: y, landed: t >= T - 1e-6, th: th };
      return last;
    }

    /* 坐标映射：x ∈ [0, R]，y ∈ [0, yMax]（y 向上） */
    var map = { sx: 1, sy: 1, ox: 24, oy: 24 };
    function computeMap() {
      solve();
      var W = cv.w, H = cv.h;
      map.ox = 26; map.oy = 18;
      var xmax = Math.max(1, last.range);
      var ymax = Math.max(1, last.yMax);
      map.sx = (W - 50) / xmax;
      map.sy = (H - 46) / ymax;
    }
    function X(x) { return map.ox + x * map.sx; }
    function Y(y) { return cv.h - 22 - y * map.sy; }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      computeMap();
      // 坐标轴
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(map.ox, H - 22); ctx.lineTo(W - 16, H - 22); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(map.ox, H - 22); ctx.lineTo(map.ox, 14); ctx.stroke();
      // 轨迹（解析曲线）
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 1.8; ctx.beginPath();
      var N = 60;
      for (var i = 0; i <= N; i++) {
        var tt = last.T * i / N;
        var xx = last.vx * tt;
        var yy = state.h + last.vy0 * tt - 0.5 * G * tt * tt;
        if (i === 0) ctx.moveTo(X(xx), Y(yy)); else ctx.lineTo(X(xx), Y(yy));
      }
      ctx.stroke();
      // 最高点 / 落点
  if (last.vy0 > 0) {
        var tp = last.vy0 / G;
        ctx.fillStyle = COLOR.orange;
        ctx.beginPath(); ctx.arc(X(last.vx * tp), Y(last.yMax), 4, 0, Math.PI * 2); ctx.fill();
        ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = COLOR.orange; ctx.textAlign = "center";
        ctx.fillText("最高点", X(last.vx * tp), Y(last.yMax) - 8);
      }
      ctx.fillStyle = COLOR.green;
      ctx.beginPath(); ctx.arc(X(last.range), Y(0), 4, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = COLOR.gray; ctx.textAlign = "center";
      ctx.fillText("落点 R", X(last.range), H - 10);
      // 当前位置 + 速度矢量
      ctx.fillStyle = COLOR.red;
      ctx.beginPath(); ctx.arc(X(last.x), Y(last.y), 6, 0, Math.PI * 2); ctx.fill();
      var vk = 9;
      ctx.strokeStyle = COLOR.red; ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(X(last.x), Y(last.y));
      ctx.lineTo(X(last.x) + last.vx * vk, Y(last.y) - last.vy * vk);
      ctx.stroke();
    }

    function updateReadout() {
      var parts = [];
      function add(label, val, unit) { parts.push("<span>" + F.esc(label) + " <b>" + F.fmt(val, 2) + " " + F.esc(unit) + "</b></span>"); }
      add("飞行时间 T", last.T, "s"); add("射程 R", last.range, "m"); add("射高", last.yMax, "m");
      add("t", last.t, "s"); add("vx", last.vx, "m/s"); add("vy", last.vy, "m/s"); add("v", last.v, "m/s");
  readout.innerHTML = parts.join("");
      slV.out.textContent = fmt(state.v0, 1); slTh.out.textContent = fmt(state.theta, 1); slH.out.textContent = fmt(state.h, 1);
      playBtn.textContent = state.playing ? "暂停" : "▶ 播放";
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function restart() { state.t = 0; state.playing = false; refresh(); }
    function play() { state.playing = true; refresh(); }
    function pause() { state.playing = false; refresh(); }

    function setV0(v) { state.v0 = clamp(num(v, state.v0), 0, 30); slV.set(state.v0); restart(); }
    function setAngle(v) { state.theta = clamp(num(v, state.theta), 0, 80); slTh.set(state.theta); restart(); }
    function setHeight(v) { state.h = clamp(num(v, state.h), 0, 20); slH.set(state.h); restart(); }
    function reset() {
      state.v0 = def.v0; state.theta = def.theta; state.h = def.h; restart();
      slV.set(state.v0); slTh.set(state.theta); slH.set(state.h);
    }

    playBtn.addEventListener("click", function () {
      if (state.playing) pause(); else { if (last.landed) restart(); play(); }
    });
    resetBtn.addEventListener("click", reset);

    /* 动画节拍 */
    var raf = 0, lastT = 0;
    function tick(ts) {
      var dt = lastT ? Math.min(0.05, (ts - lastT) / 1000) : 0.016;
      lastT = ts;
      if (state.playing) {
        state.t += dt;
        if (state.t >= last.T) { state.t = last.T; state.playing = false; }
        refresh();
      }
      raf = requestAnimationFrame(tick);
    }

    box.__projectile = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setV0: setV0, setAngle: setAngle, setHeight: setHeight, play: play, pause: pause, reset: reset,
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
      window.SkydiveWidgets.register("projectile", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
