/* atom_structure: 原子结构互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("atom_structure", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   element 元素符号 (Na)，可选 H C O Ne Na Mg Cl Ca Fe
 *   mode 模型：bohr 分层模型 / orbit 轨道示意 (bohr)
 * 读数：质子数 Z、电子排布 shells（如 2,8,1）、最外层电子数、核外电子总数。
 * 测试钩子：box.__atom_structure = {state, readings, setElement, setMode}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb" };

  var ELEMENTS = {
    H:  { Z: 1,  shells: [1] },
    C:  { Z: 6,  shells: [2, 4] },
    O:  { Z: 8,  shells: [2, 6] },
    Ne: { Z: 10, shells: [2, 8] },
    Na: { Z: 11, shells: [2, 8, 1] },
    Mg: { Z: 12, shells: [2, 8, 2] },
    Cl: { Z: 17, shells: [2, 8, 7] },
    Ca: { Z: 20, shells: [2, 8, 8, 2] },
    Fe: { Z: 26, shells: [2, 8, 14, 2] }
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createWidget(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

  var def = {
      title: typeof spec.title === "string" ? spec.title : "原子结构",
      hint: typeof spec.hint === "string" ? spec.hint : "选择元素，切换分层模型 / 轨道示意",
      element: ELEMENTS[String(spec.element)] ? String(spec.element) : "Na",
      mode: String(spec.mode) === "orbit" ? "orbit" : "bohr"
    };

    var box = shell(host, def.title, def.hint);
    var state = { element: def.element, mode: def.mode, phase: 0 };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

    var elLab = document.createElement("label"); elLab.textContent = "元素 ";
    var elSel = document.createElement("select");
    Object.keys(ELEMENTS).forEach(function (sym) {
      var op = document.createElement("option"); op.value = sym; op.textContent = sym; elSel.appendChild(op);
    });
    elSel.value = state.element; elLab.appendChild(elSel); row.appendChild(elLab);

    var modeLab = document.createElement("label"); modeLab.textContent = "模型 ";
    var modeSel = document.createElement("select");
    [["bohr", "分层模型"], ["orbit", "轨道示意"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; modeSel.appendChild(op);
    });
    modeSel.value = state.mode; modeLab.appendChild(modeSel); row.appendChild(modeLab);

    var last = {};
    function solve() {
      var e = ELEMENTS[state.element];
      var shells = e.shells.slice();
      var outer = shells[ shells.length - 1 ];
      var total = shells.reduce(function (a, b) { return a + b; }, 0);
      last = { Z: e.Z, shells: shells, config: shells.join(","), outer: outer, total: total };
      return last;
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var cx = W / 2, cy = H / 2;
      var shells = last.shells;
      var n = shells.length;
      var rMin = 30, rMax = Math.min(W, H) / 2 - 16;
      function shellR(i) { return n === 1 ? (rMin + rMax) / 2 : rMin + (rMax - rMin) * i / (n - 1); }

      // 轨道圆
      shells.forEach(function (cnt, i) {
        ctx.strokeStyle = state.mode === "orbit" ? "#c9d6f2" : COLOR.gray;
        ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(cx, cy, shellR(i), 0, Math.PI * 2); ctx.stroke();
      });
      // 电子
      shells.forEach(function (cnt, i) {
        var r = shellR(i);
        for (var e = 0; e < cnt; e++) {
          var ang = 2 * Math.PI * e / cnt + (state.mode === "orbit" ? state.phase * (i + 1) : 0);
          var ex = cx + r * Math.cos(ang), ey = cy + r * Math.sin(ang);
          ctx.fillStyle = COLOR.blue;
          ctx.beginPath(); ctx.arc(ex, ey, 4, 0, Math.PI * 2); ctx.fill();
        }
      });
      // 原子核
      ctx.fillStyle = COLOR.orange;
      ctx.beginPath(); ctx.arc(cx, cy, 20, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.font = "bold 12px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
      ctx.fillText("+" + last.Z, cx, cy + 4);
      ctx.fillStyle = COLOR.ink; ctx.font = "11px -apple-system, PingFang SC, sans-serif";
      ctx.fillText(state.element, cx, cy + 34);
    }

    function updateReadout() {
      var parts = [];
      parts.push("<span>质子 Z = <b>" + last.Z + "</b></span>");
      parts.push("<span>电子排布 <b>" + last.config + "</b></span>");
      parts.push("<span>最外层 <b>" + last.outer + "</b> e⁻</span>");
      parts.push("<span>核外电子 <b>" + last.total + "</b></span>");
      readout.innerHTML = parts.join("");
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setElement(sym) {
      if (ELEMENTS[String(sym)]) { state.element = String(sym); elSel.value = state.element; refresh(); }
    }
    function setMode(m) { if (m === "orbit" || m === "bohr") { state.mode = m; modeSel.value = state.mode; refresh(); } }

    elSel.addEventListener("change", function () { setElement(elSel.value); });
    modeSel.addEventListener("change", function () { setMode(modeSel.value); });

    var raf = 0;
    function tick() {
      if (state.mode === "orbit") { state.phase += 0.02; draw(); }
      raf = requestAnimationFrame(tick);
    }

    box.__atom_structure = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setElement: setElement, setMode: setMode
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
      window.SkydiveWidgets.register("atom_structure", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
