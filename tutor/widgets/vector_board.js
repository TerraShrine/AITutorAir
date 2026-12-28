/* vector_board: 平面向量互动组件（和差、数乘、点积、夹角），纯 Canvas2D，离线零外部依赖。
 * 注册名 "vector_board"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   a      {x:number,y:number} 向量 a 终点坐标，默认 {x:2,y:1}
 *   b      {x:number,y:number} 向量 b 终点坐标，默认 {x:-1,y:2}
 *   lambda {number} 数乘系数 λ，默认 1，范围 [-2, 2]
 *   showDecomp {boolean} 是否显示正交分解，默认 true
 *
 * 交互：① 拖动 a / b 的端点；② 滑块调 λ；③ 按钮开关正交分解；④ 复位。
 * 读数：|a|、|b|、a+b、a−b、a·b、夹角、λa。
 * 测试钩子：box.__vector_board = { readings, state, setVector, setLambda, toggleDecomp, reset }。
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

  function createVectorBoard(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    function pt(v, d) {
      return { x: clamp(num(v && v.x, d.x), -RANGE, RANGE), y: clamp(num(v && v.y, d.y), -RANGE, RANGE) };
    }
    var def = {
      title: typeof spec.title === "string" ? spec.title : "平面向量",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动向量端点，调 λ 看数乘与点积",
      a: pt(spec.a, { x: 2, y: 1 }),
      b: pt(spec.b, { x: -1, y: 2 }),
      lambda: clamp(num(spec.lambda, 1), -2, 2),
      showDecomp: spec.showDecomp != null ? !!spec.showDecomp : true,
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { a: def.a, b: def.b, lambda: def.lambda, showDecomp: def.showDecomp };

    var height = 260;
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
    var sLam = mkSlider("λ", -2, 2, 0.1, state.lambda, function (v) { setLambda(v); });
    var btnDecomp = document.createElement("button"); btnDecomp.className = "wreset"; row.appendChild(btnDecomp);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    btnDecomp.addEventListener("click", function () { toggleDecomp(); });
    resetBtn.addEventListener("click", function () { reset(); });

    function readings() {
      var a = state.a, b = state.b;
      var lenA = Math.hypot(a.x, a.y), lenB = Math.hypot(b.x, b.y);
      var dot = a.x * b.x + a.y * b.y;
      var cos = (lenA > 1e-9 && lenB > 1e-9) ? clamp(dot / (lenA * lenB), -1, 1) : 0;
      var angleDeg = Math.acos(cos) * 180 / Math.PI;
      return {
        ax: a.x, ay: a.y, bx: b.x, by: b.y, lambda: state.lambda,
        lenA: lenA, lenB: lenB, dot: dot,
        sum: [a.x + b.x, a.y + b.y], diff: [a.x - b.x, a.y - b.y],
        lambdaA: [state.lambda * a.x, state.lambda * a.y], angleDeg: angleDeg
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 2 : n) + "</b></span>"); }
      add("|a| =", r.lenA); add("|b| =", r.lenB); add("a·b =", r.dot);
      add("夹角 =", r.angleDeg, 1);
      parts.push("<span>a+b = (" + fmt(r.sum[0]) + ", " + fmt(r.sum[1]) + ")</span>");
      parts.push("<span>a−b = (" + fmt(r.diff[0]) + ", " + fmt(r.diff[1]) + ")</span>");
      parts.push("<span>λa = (" + fmt(r.lambdaA[0]) + ", " + fmt(r.lambdaA[1]) + ")</span>");
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      sLam.val.textContent = fmt(r.lambda, 1);
      btnDecomp.textContent = state.showDecomp ? "隐藏分解" : "显示分解";
      btnDecomp.classList.toggle("active", state.showDecomp);
    }

    /* ---------- 坐标 ---------- */

    function maps() {
      var padL = 34, padR = 16, padT = 18, padB = 28;
      var W = cv.w, H = cv.h;
      function X(x) { return padL + (x + RANGE) / (2 * RANGE) * (W - padL - padR); }
      function Y(y) { return padT + (RANGE - y) / (2 * RANGE) * (H - padT - padB); }
      return { X: X, Y: Y, padL: padL, padR: padR, padT: padT, padB: padB };
    }

    function drawArrow(ctx, x0, y0, x1, y1, color, width, dashed) {
      ctx.strokeStyle = color; ctx.lineWidth = width;
      if (dashed) ctx.setLineDash([5, 4]); else ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      ctx.setLineDash([]);
      var ang = Math.atan2(y1 - y0, x1 - x0), head = 8;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x1 - head * Math.cos(ang - 0.4), y1 - head * Math.sin(ang - 0.4));
      ctx.lineTo(x1 - head * Math.cos(ang + 0.4), y1 - head * Math.sin(ang + 0.4));
      ctx.closePath(); ctx.fill();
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

      var O = { x: M.X(0), y: M.Y(0) };
      var r = readings();

      // 平行四边形：a+b（绿）
      drawArrow(ctx, O.x, O.y, M.X(r.sum[0]), M.Y(r.sum[1]), COLOR.green, 2, false);
      drawArrow(ctx, M.X(state.b.x), M.Y(state.b.y), M.X(r.sum[0]), M.Y(r.sum[1]), COLOR.light, 1.2, true);
      drawArrow(ctx, M.X(state.a.x), M.Y(state.a.y), M.X(r.sum[0]), M.Y(r.sum[1]), COLOR.light, 1.2, true);

      // a−b（紫，虚线）
      drawArrow(ctx, M.X(state.b.x), M.Y(state.b.y), M.X(state.a.x), M.Y(state.a.y), COLOR.purple, 1.8, true);

      // λa（浅蓝）
      drawArrow(ctx, O.x, O.y, M.X(r.lambdaA[0]), M.Y(r.lambdaA[1]), "rgba(47,107,255,.35)", 1.6, false);

      // 正交分解
      if (state.showDecomp) {
        ctx.strokeStyle = "rgba(139,153,179,.8)"; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(M.X(state.a.x), M.Y(state.a.y)); ctx.lineTo(M.X(state.a.x), M.Y(0)); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(M.X(state.a.x), M.Y(0)); ctx.lineTo(M.X(0), M.Y(0)); ctx.stroke();
      }

      // a / b
      drawArrow(ctx, O.x, O.y, M.X(state.a.x), M.Y(state.a.y), COLOR.blue, 2.4, false);
      drawArrow(ctx, O.x, O.y, M.X(state.b.x), M.Y(state.b.y), COLOR.orange, 2.4, false);

      // 端点
      ctx.fillStyle = COLOR.blue; ctx.beginPath(); ctx.arc(M.X(state.a.x), M.Y(state.a.y), 5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = COLOR.orange; ctx.beginPath(); ctx.arc(M.X(state.b.x), M.Y(state.b.y), 5, 0, Math.PI * 2); ctx.fill();

      ctx.font = "11px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = COLOR.blue; ctx.textAlign = "left";
      ctx.fillText("a", M.X(state.a.x) + 8, M.Y(state.a.y) - 6);
      ctx.fillStyle = COLOR.orange;
      ctx.fillText("b", M.X(state.b.x) + 8, M.Y(state.b.y) - 6);
    }

    function refresh() { updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function setVector(which, x, y) {
      var v = { x: clamp(num(x, 0), -RANGE, RANGE), y: clamp(num(y, 0), -RANGE, RANGE) };
      if (which === "a") state.a = v; else state.b = v;
      refresh();
    }
    function setLambda(v) { state.lambda = clamp(num(v, state.lambda), -2, 2); refresh(); }
    function toggleDecomp() { state.showDecomp = !state.showDecomp; refresh(); }
    function reset() { state.a = def.a; state.b = def.b; state.lambda = def.lambda; state.showDecomp = def.showDecomp; refresh(); }

    var drag = null;
    function canvasPos(e) { var r = cv.canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e), M = maps();
      if (Math.hypot(M.X(state.a.x) - p.x, M.Y(state.a.y) - p.y) <= 13) drag = "a";
      else if (Math.hypot(M.X(state.b.x) - p.x, M.Y(state.b.y) - p.y) <= 13) drag = "b";
      if (drag) { if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId); e.preventDefault(); }
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var p = canvasPos(e), M = maps();
      var wx = (p.x - M.padL) / (cv.w - M.padL - M.padR) * 2 * RANGE - RANGE;
      var wy = RANGE - (p.y - M.padT) / (cv.h - M.padT - M.padB) * 2 * RANGE;
      setVector(drag, wx, wy);
      e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { drag = null; });
    cv.canvas.addEventListener("pointercancel", function () { drag = null; });

    refresh();

    box.__vector_board = {
      readings: readings,
      state: function () { return { a: Object.assign({}, state.a), b: Object.assign({}, state.b), lambda: state.lambda, decomp: state.showDecomp }; },
      setVector: setVector, setLambda: setLambda, toggleDecomp: toggleDecomp, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("vector_board", createVectorBoard);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
