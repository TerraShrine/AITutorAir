/* venn_diagram: 韦恩图 / 集合运算互动组件（两 / 三集合），纯 Canvas2D，离线零外部依赖。
 * 注册名 "venn_diagram"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   sets   {number} 集合个数 2 | 3，默认 2
 *   n      {number} 全集元素总数，默认 40，范围 [10, 100]
 *   A, B, C     {number} 各集合元素个数
 *   AB, AC, BC  {number} 两两交集元素个数（三集合模式）
 *   ABC   {number} 三者交集元素个数（三集合模式）
 *   cond  {boolean} 是否显示条件概率 P(B|A)，默认 false
 *
 * 交互：① 按钮切换两/三集合；② 滑块调各集合与交集计数；③ 按钮开关条件概率；④ 复位。
 * 读数：A∩B、A∪B、补集 A'、条件概率 P(B|A)。
 * 测试钩子：box.__venn_diagram = { readings, state, setMode, setCount, toggleCond, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createVennDiagram(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var n = Math.round(clamp(num(spec.n, 40), 10, 100));
    var def = {
      title: typeof spec.title === "string" ? spec.title : "韦恩图",
      hint: typeof spec.hint === "string" ? spec.hint : "切换集合个数，调滑块看交并补与条件概率",
      sets: spec.sets === 3 ? 3 : 2,
      n: n,
      A: Math.round(clamp(num(spec.A, 18), 0, n)),
      B: Math.round(clamp(num(spec.B, 15), 0, n)),
      C: Math.round(clamp(num(spec.C, 12), 0, n)),
      AB: Math.round(clamp(num(spec.AB, 6), 0, n)),
      AC: Math.round(clamp(num(spec.AC, 4), 0, n)),
      BC: Math.round(clamp(num(spec.BC, 3), 0, n)),
      ABC: Math.round(clamp(num(spec.ABC, 1), 0, n)),
      cond: !!spec.cond,
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = {
      sets: def.sets, n: def.n, A: def.A, B: def.B, C: def.C,
      AB: def.AB, AC: def.AC, BC: def.BC, ABC: def.ABC, cond: def.cond
    };

    var height = 260;
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var canvas = document.createElement("canvas"); canvas.className = "wcanvas"; box.appendChild(canvas);
      return { canvas: canvas, ctx: canvas.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    var btn2 = document.createElement("button"); btn2.className = "wreset"; btn2.textContent = "两集合"; row.appendChild(btn2);
    var btn3 = document.createElement("button"); btn3.className = "wreset"; btn3.textContent = "三集合"; row.appendChild(btn3);
    var btnCond = document.createElement("button"); btnCond.className = "wreset"; row.appendChild(btnCond);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    btn2.addEventListener("click", function () { setMode(2); });
    btn3.addEventListener("click", function () { setMode(3); });
    btnCond.addEventListener("click", function () { toggleCond(); });
    resetBtn.addEventListener("click", function () { reset(); });

    function mkSlider(label, min, max, value, onInput) {
      var lab = document.createElement("label");
      var txt = document.createElement("span"); txt.textContent = label + " ";
      var inp = document.createElement("input");
      inp.type = "range"; inp.min = String(min); inp.max = String(max); inp.step = "1"; inp.value = String(value);
      var val = document.createElement("b");
      lab.appendChild(txt); lab.appendChild(inp); lab.appendChild(val);
      row.appendChild(lab);
      inp.addEventListener("input", function () { onInput(Number(inp.value)); });
      return { inp: inp, val: val };
    }

    var sA = mkSlider("|A|", 0, state.n, state.A, function (v) { setCount("A", v); });
    var sB = mkSlider("|B|", 0, state.n, state.B, function (v) { setCount("B", v); });
    var sAB = mkSlider("|A∩B|", 0, state.n, state.AB, function (v) { setCount("AB", v); });
    var sC = mkSlider("|C|", 0, state.n, state.C, function (v) { setCount("C", v); });
    var sAC = mkSlider("|A∩C|", 0, state.n, state.AC, function (v) { setCount("AC", v); });
    var sBC = mkSlider("|B∩C|", 0, state.n, state.BC, function (v) { setCount("BC", v); });
    var sABC = mkSlider("|A∩B∩C|", 0, state.n, state.ABC, function (v) { setCount("ABC", v); });

    function regions() {
      var s = state, r = { Aonly: s.A, Bonly: s.B, Conly: s.C, AB: s.AB, AC: s.AC, BC: s.BC, ABC: s.ABC };
      if (s.sets === 2) {
        r.AB = Math.min(s.AB, s.A, s.B);
        r.Aonly = Math.max(0, s.A - r.AB);
        r.Bonly = Math.max(0, s.B - r.AB);
      } else {
        r.ABC = Math.min(s.ABC, s.AB, s.AC, s.BC, s.A, s.B, s.C);
        r.AB = Math.max(0, Math.min(s.AB, s.A, s.B) - r.ABC);
        r.AC = Math.max(0, Math.min(s.AC, s.A, s.C) - r.ABC);
        r.BC = Math.max(0, Math.min(s.BC, s.B, s.C) - r.ABC);
        r.Aonly = Math.max(0, s.A - r.AB - r.AC - r.ABC);
        r.Bonly = Math.max(0, s.B - r.AB - r.BC - r.ABC);
        r.Conly = Math.max(0, s.C - r.AC - r.BC - r.ABC);
      }
      return r;
    }

    function readings() {
      var s = state, r = regions();
      var union = s.sets === 2 ? s.A + s.B - r.AB : s.A + s.B + s.C - r.AB - r.AC - r.BC - 2 * r.ABC;
      var compA = s.n - s.A;
      var condProb = s.A > 1e-9 ? r.AB / s.A : 0;
      return {
        n: s.n, sets: s.sets, A: s.A, B: s.B, C: s.C,
        AB: r.AB, AC: r.AC, BC: r.BC, ABC: r.ABC,
        union: union, compA: compA, condProb: condProb
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 2 : n) + "</b></span>"); }
      add("|A∩B| =", r.AB, 0);
      parts.push("<span>|A∪B| = <b>" + fmt(r.union, 0) + "</b></span>");
      parts.push("<span>|A′| = <b>" + fmt(r.compA, 0) + "</b></span>");
      if (state.cond) parts.push("<span>P(B|A) = |A∩B|/|A| = <b>" + fmt(r.condProb) + "</b></span>");
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sA.val.textContent = String(r.A); sB.val.textContent = String(r.B); sAB.val.textContent = String(r.AB);
      sC.val.textContent = String(r.C); sAC.val.textContent = String(r.AC);
      sBC.val.textContent = String(r.BC); sABC.val.textContent = String(r.ABC);
      btn2.classList.toggle("active", state.sets === 2);
      btn3.classList.toggle("active", state.sets === 3);
      btnCond.textContent = state.cond ? "隐藏条件概率" : "显示条件概率";
      btnCond.classList.toggle("active", state.cond);
    }

    /* ---------- 绘制 ---------- */

    function drawCircle(ctx, x, y, rad, fill, stroke) {
      ctx.fillStyle = fill; ctx.strokeStyle = stroke; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    function label(ctx, x, y, text, color) {
      ctx.font = "12px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = color; ctx.textAlign = "center";
      ctx.fillText(text, x, y);
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h, r = regions();
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);

      var cy = H / 2 + 6, rad = Math.min(76, H / 2 - 26);
      if (state.sets === 2) {
        var xA = W * 0.38, xB = W * 0.62;
        drawCircle(ctx, xA, cy, rad, "rgba(47,107,255,.16)", COLOR.blue);
        drawCircle(ctx, xB, cy, rad, "rgba(224,122,47,.16)", COLOR.orange);
        label(ctx, xA - rad * 0.5, cy, "A", COLOR.blue);
        label(ctx, xB + rad * 0.5, cy, "B", COLOR.orange);
        label(ctx, xA, cy, String(r.Aonly), COLOR.ink);
        label(ctx, xB, cy, String(r.Bonly), COLOR.ink);
        label(ctx, (xA + xB) / 2, cy, String(r.AB), "#ffffff");
        // 全集边框
        ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
        ctx.strokeRect(10, 10, W - 20, H - 20);
        label(ctx, W - 30, 24, "U", COLOR.gray);
      } else {
        var x1 = W * 0.38, x2 = W * 0.62, y1 = cy - rad * 0.42, y2 = cy + rad * 0.42;
        drawCircle(ctx, x1, y1, rad, "rgba(47,107,255,.15)", COLOR.blue);
        drawCircle(ctx, x2, y1, rad, "rgba(224,122,47,.15)", COLOR.orange);
        drawCircle(ctx, (x1 + x2) / 2, y2, rad, "rgba(47,191,113,.15)", COLOR.green);
        label(ctx, x1 - rad * 0.5, y1 - 4, "A", COLOR.blue);
        label(ctx, x2 + rad * 0.5, y1 - 4, "B", COLOR.orange);
        label(ctx, (x1 + x2) / 2, y2 + rad * 0.55, "C", COLOR.green);
        label(ctx, x1 - rad * 0.35, y1 + rad * 0.3, String(r.Aonly), COLOR.ink);
        label(ctx, x2 + rad * 0.35, y1 + rad * 0.3, String(r.Bonly), COLOR.ink);
        label(ctx, (x1 + x2) / 2, y2 + rad * 0.25, String(r.Conly), COLOR.ink);
        label(ctx, (x1 + x2) / 2, y1 - rad * 0.15, String(r.AB), COLOR.ink);
        label(ctx, x1 + rad * 0.18, y2 - rad * 0.1, String(r.AC), COLOR.ink);
        label(ctx, x2 - rad * 0.18, y2 - rad * 0.1, String(r.BC), COLOR.ink);
        label(ctx, (x1 + x2) / 2, y1 + rad * 0.18, String(r.ABC), "#ffffff");
        ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
        ctx.strokeRect(10, 10, W - 20, H - 20);
        label(ctx, W - 30, 24, "U", COLOR.gray);
      }
    }

    function refresh() { updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setMode(sets) { state.sets = sets === 3 ? 3 : 2; refresh(); }
    function setCount(name, v) {
      v = Math.round(clamp(num(v, 0), 0, state.n));
      if (name === "A") state.A = v;
      else if (name === "B") state.B = v;
      else if (name === "C") state.C = v;
      else if (name === "AB") state.AB = v;
      else if (name === "AC") state.AC = v;
      else if (name === "BC") state.BC = v;
      else if (name === "ABC") state.ABC = v;
      refresh();
    }
    function toggleCond() { state.cond = !state.cond; refresh(); }
    function reset() {
      state.sets = def.sets; state.n = def.n; state.A = def.A; state.B = def.B; state.C = def.C;
      state.AB = def.AB; state.AC = def.AC; state.BC = def.BC; state.ABC = def.ABC; state.cond = def.cond;
      refresh();
    }

    refresh();

    box.__venn_diagram = {
      readings: readings,
      state: function () { return Object.assign({}, state); },
      setMode: setMode, setCount: setCount, toggleCond: toggleCond, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("venn_diagram", createVennDiagram);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
