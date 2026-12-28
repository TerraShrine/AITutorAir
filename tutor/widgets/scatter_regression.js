/* scatter_regression: 散点与一元线性回归互动组件，纯 Canvas2D，离线零外部依赖。
 * 注册名 "scatter_regression"；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（全部可省）：
 *   title  {string} 卡片标题
 *   note   {string} 提示语
 *   points {Array<{x:number,y:number}>} 初始散点，缺省 5 个示例点
 *   showResiduals {boolean} 是否显示残差，默认 true
 *
 * 交互：① 拖动散点移动；② 点击空白处加点；③ 按钮删末尾点 / 开关残差；④ 复位。
 * 读数：样本数 n、斜率、截距、相关系数 r、均值、残差平方和。
 * 测试钩子：box.__scatter_regression = { readings, state, addPoint, removeLast, toggleResiduals, reset }。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 3 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  var RANGE = 5; // 坐标 [-5,5]

  function createScatterRegression(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var def = {
      title: typeof spec.title === "string" ? spec.title : "散点与线性回归",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动散点，点击空白加点，观察回归线与 r",
      points: Array.isArray(spec.points) ? spec.points.map(function (p) {
        return { x: clamp(num(p && p.x, 0), -RANGE, RANGE), y: clamp(num(p && p.y, 0), -RANGE, RANGE) };
      }).slice(0, 24) : [
        { x: -2, y: -1.5 }, { x: -1, y: -0.6 }, { x: 0, y: 0.4 },
        { x: 1, y: 1.1 }, { x: 2, y: 1.8 }
      ],
      showResiduals: spec.showResiduals != null ? !!spec.showResiduals : true,
      note: typeof spec.note === "string" ? spec.note : ""
    };

    var box = shell(host, def.title, def.hint);
    var state = { points: def.points.slice(), showResiduals: def.showResiduals };

    var height = 260;
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var canvas = document.createElement("canvas"); canvas.className = "wcanvas"; box.appendChild(canvas);
      return { canvas: canvas, ctx: canvas.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    var btnAdd = document.createElement("button"); btnAdd.className = "wreset"; btnAdd.textContent = "加点"; row.appendChild(btnAdd);
    var btnDel = document.createElement("button"); btnDel.className = "wreset"; btnDel.textContent = "删末尾点"; row.appendChild(btnDel);
    var btnRes = document.createElement("button"); btnRes.className = "wreset"; row.appendChild(btnRes);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    btnAdd.addEventListener("click", function () {
      addPoint(state.points.length ? state.points[state.points.length - 1].x : 0, 0);
    });
    btnDel.addEventListener("click", function () { removeLast(); });
    btnRes.addEventListener("click", function () { toggleResiduals(); });
    resetBtn.addEventListener("click", function () { reset(); });

    function regression() {
      var pts = state.points, n = pts.length;
      var sx = 0, sy = 0, sxy = 0, sx2 = 0, sy2 = 0;
      pts.forEach(function (p) { sx += p.x; sy += p.y; sxy += p.x * p.y; sx2 += p.x * p.x; sy2 += p.y * p.y; });
      var out = { n: n, slope: 0, intercept: 0, r: 0, meanX: n ? sx / n : 0, meanY: n ? sy / n : 0, ssRes: 0, defined: false };
      if (n < 2) return out;
      var denX = n * sx2 - sx * sx, denY = n * sy2 - sy * sy;
      if (denX <= 1e-9 || denY <= 1e-9) return out;
      var b = (n * sxy - sx * sy) / denX;
      var a = out.meanY - b * out.meanX;
      var r = (n * sxy - sx * sy) / Math.sqrt(denX * denY);
      out.slope = b; out.intercept = a; out.r = r; out.defined = true;
      out.ssRes = pts.reduce(function (s, p) { var e = p.y - (b * p.x + a); return s + e * e; }, 0);
      return out;
    }

    function readings() {
      var r = regression();
      return {
        n: r.n, slope: r.slope, intercept: r.intercept, r: r.r,
        meanX: r.meanX, meanY: r.meanY, ssRes: r.ssRes, residuals: state.showResiduals, defined: r.defined
      };
    }

    function updateReadout() {
      var r = readings(), parts = [];
      function add(label, v, n) { parts.push("<span>" + F.esc(label) + " <b>" + fmt(v, n == null ? 3 : n) + "</b></span>"); }
      add("n =", r.n, 0); add("斜率 b =", r.slope); add("截距 a =", r.intercept);
      add("相关系数 r =", r.r); add("残差平方和 =", r.ssRes, 2);
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      btnRes.textContent = state.showResiduals ? "隐藏残差" : "显示残差";
      btnRes.classList.toggle("active", state.showResiduals);
    }

    /* ---------- 坐标变换 ---------- */

    function maps() {
      var padL = 34, padR = 16, padT = 18, padB = 28;
      var W = cv.w, H = cv.h;
      function X(x) { return padL + (x + RANGE) / (2 * RANGE) * (W - padL - padR); }
      function Y(y) { return padT + (RANGE - y) / (2 * RANGE) * (H - padT - padB); }
      return { X: X, Y: Y, padL: padL, padR: padR, padT: padT, padB: padB };
    }

    /* ---------- 绘制 ---------- */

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

      var reg = regression();

      // 回归线
      if (reg.defined) {
        ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 2; ctx.beginPath();
        var y1 = reg.slope * (-RANGE) + reg.intercept, y2 = reg.slope * RANGE + reg.intercept;
        ctx.moveTo(M.X(-RANGE), M.Y(Math.max(-RANGE, Math.min(RANGE, y1))));
        ctx.lineTo(M.X(RANGE), M.Y(Math.max(-RANGE, Math.min(RANGE, y2))));
        ctx.stroke();
      }

      // 残差
      if (reg.defined && state.showResiduals) {
        ctx.strokeStyle = "rgba(224,85,107,.8)"; ctx.lineWidth = 1.4;
        state.points.forEach(function (p) {
          var yLine = reg.slope * p.x + reg.intercept;
          ctx.beginPath(); ctx.moveTo(M.X(p.x), M.Y(p.y)); ctx.lineTo(M.X(p.x), M.Y(yLine)); ctx.stroke();
        });
      }

      // 散点
      state.points.forEach(function (p) {
        ctx.fillStyle = COLOR.blue;
        ctx.beginPath(); ctx.arc(M.X(p.x), M.Y(p.y), 5.5, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.8; ctx.stroke();
      });

      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
      for (var t = -RANGE; t <= RANGE; t += 2) ctx.fillText(String(t), M.X(t), H - 10);
    }

    function refresh() { updateReadout(); draw(); }

    /* ---------- 交互 ---------- */

    function addPoint(x, y) {
      if (state.points.length >= 24) return;
      state.points.push({ x: clamp(num(x, 0), -RANGE, RANGE), y: clamp(num(y, 0), -RANGE, RANGE) });
      refresh();
    }
    function removeLast() { state.points.pop(); refresh(); }
    function toggleResiduals() { state.showResiduals = !state.showResiduals; refresh(); }
    function reset() { state.points = def.points.slice(); state.showResiduals = def.showResiduals; refresh(); }

    var dragIdx = -1;
    function canvasPos(e) { var r = cv.canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e), M = maps();
      for (var i = 0; i < state.points.length; i++) {
        if (Math.hypot(M.X(state.points[i].x) - p.x, M.Y(state.points[i].y) - p.y) <= 12) {
          dragIdx = i;
          if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId);
          e.preventDefault(); return;
        }
      }
      // 空白点击：加点
      var wx = (p.x - M.padL) / (cv.w - M.padL - M.padR) * 2 * RANGE - RANGE;
      var wy = RANGE - (p.y - M.padT) / (cv.h - M.padT - M.padB) * 2 * RANGE;
      addPoint(wx, wy);
      dragIdx = state.points.length - 1;
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (dragIdx < 0) return;
      var p = canvasPos(e), M = maps();
      var wx = (p.x - M.padL) / (cv.w - M.padL - M.padR) * 2 * RANGE - RANGE;
      var wy = RANGE - (p.y - M.padT) / (cv.h - M.padT - M.padB) * 2 * RANGE;
      state.points[dragIdx].x = clamp(wx, -RANGE, RANGE);
      state.points[dragIdx].y = clamp(wy, -RANGE, RANGE);
      refresh();
      e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { dragIdx = -1; });
    cv.canvas.addEventListener("pointercancel", function () { dragIdx = -1; });

    refresh();

    box.__scatter_regression = {
      readings: readings,
      state: function () { return { points: state.points.map(function (p) { return Object.assign({}, p); }), residuals: state.showResiduals }; },
      addPoint: addPoint, removeLast: removeLast, toggleResiduals: toggleResiduals, reset: reset
    };

    function resize() {
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, cv.h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("scatter_regression", createScatterRegression);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
