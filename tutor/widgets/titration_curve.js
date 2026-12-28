/* titration_curve: 酸碱滴定曲线互动组件（纯 Canvas2D / DOM，离线零依赖，简化模型）。
 * register("titration_curve", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   type      strong_strong 强酸被强碱滴定 / weak_strong 弱酸被强碱滴定 (strong_strong)
 *   V         已滴加体积 mL (0)
 *   indicator phenolphthalein 酚酞 / methyl_orange 甲基橙 (phenolphthalein)
 * 简化模型：酸液 25 mL、浓度 0.1 mol/L，滴定剂 0.1 mol/L，当量点 Veq=25 mL；
 *   强酸强碱按剩余 H⁺/OH⁻ 计算 pH；弱酸按缓冲式 pH=pKa+log([A⁻]/[HA])，pKa≈4.74。
 * 测试钩子：box.__titration_curve = {state, readings, setVolume, setIndicator, setType, reset}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb" };
  var KA = 1.8e-5, PKA = 4.74;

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
      title: typeof spec.title === "string" ? spec.title : "酸碱滴定曲线",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动滴加体积滑块，切换指示剂观察变色",
      type: String(spec.type) === "weak_strong" ? "weak_strong" : "strong_strong",
      V: clamp(num(spec.V, 0), 0, 50),
      indicator: String(spec.indicator) === "methyl_orange" ? "methyl_orange" : "phenolphthalein"
    };
    var VEQS = 25;

    var box = shell(host, def.title, def.hint);
    var state = { type: def.type, V: def.V, indicator: def.indicator };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

    var slV = (function () {
      var lab = document.createElement("label");
      lab.textContent = "滴加 V=";
      var inp = document.createElement("input");
      inp.type = "range"; inp.min = "0"; inp.max = "50"; inp.step = "0.5"; inp.value = String(state.V);
      var out = document.createElement("b");
      lab.appendChild(inp); lab.appendChild(out); row.appendChild(lab);
      inp.addEventListener("input", function () { setVolume(Number(inp.value)); });
      return { inp: inp, out: out };
    })();

    var typeLab = document.createElement("label"); typeLab.textContent = "类型 ";
    var typeSel = document.createElement("select");
    [["strong_strong", "强酸强碱"], ["weak_strong", "弱酸强碱"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; typeSel.appendChild(op);
    });
    typeSel.value = state.type; typeLab.appendChild(typeSel); row.appendChild(typeLab);

    var indLab = document.createElement("label"); indLab.textContent = "指示剂 ";
    var indSel = document.createElement("select");
    [["phenolphthalein", "酚酞"], ["methyl_orange", "甲基橙"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; indSel.appendChild(op);
    });
    indSel.value = state.indicator; indLab.appendChild(indSel); row.appendChild(indLab);

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    function phAt(V) {
      var Va = 25;
      if (state.type === "strong_strong") {
        if (Math.abs(V - VEQS) < 1e-9) return 7;
        if (V < VEQS) {
          var h = (Va - V) * 0.1 / (Va + V);
          return -Math.log10(Math.max(1e-14, h));
        }
        var oh = (V - VEQS) * 0.1 / (Va + V);
        return 14 + Math.log10(Math.max(1e-14, oh));
      }
      // 弱酸（醋酸）被强碱滴定
      if (V <= 1e-9) return -Math.log10(Math.sqrt(KA * 0.1));
      if (Math.abs(V - VEQS) < 1e-9) return 8.7;
      if (V < VEQS) {
        var A = V * 0.1 / (Va + V), HA = (Va - V) * 0.1 / (Va + V);
        return PKA + Math.log10(Math.max(1e-9, A) / Math.max(1e-9, HA));
      }
      var oh2 = (V - VEQS) * 0.1 / (Va + V);
      return 14 + Math.log10(Math.max(1e-14, oh2));
    }

    function indicatorColor(pH) {
      if (state.indicator === "phenolphthalein") {
        if (pH < 8.2) return "无色";
        if (pH < 10) return "浅粉";
        return "粉红";
      }
      if (pH < 3.1) return "红色";
      if (pH < 4.4) return "橙色";
      return "黄色";
    }

    var last = {};
    function solve() {
      var pH = phAt(state.V);
      last = { pH: pH, color: indicatorColor(pH), Veq: VEQS, jumped: Math.abs(state.V - VEQS) <= 1.5 };
      return last;
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var left = 42, right = W - 18, top = 16, bot = H - 30;
      function X(v) { return left + (right - left) * v / 50; }
      function Y(p) { return bot - (bot - top) * p / 14; }
      // 网格与坐标轴
      ctx.strokeStyle = "#e6ecf8"; ctx.lineWidth = 1;
      for (var p = 0; p <= 14; p += 2) {
        ctx.beginPath(); ctx.moveTo(left, Y(p)); ctx.lineTo(right, Y(p)); ctx.stroke();
      }
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(left, bot); ctx.lineTo(right, bot); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(left, top); ctx.lineTo(left, bot); ctx.stroke();
  ctx.fillStyle = COLOR.gray; ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
      ctx.fillText("0", X(0), bot + 14); ctx.fillText("25", X(25), bot + 14); ctx.fillText("50 mL", X(50), bot + 14);
      ctx.textAlign = "right"; ctx.fillText("14", left - 6, Y(14) + 3); ctx.fillText("7", left - 6, Y(7) + 3);
      // 当量线
      ctx.strokeStyle = COLOR.orange; ctx.setLineDash([5, 4]); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(X(VEQS), top); ctx.lineTo(X(VEQS), bot); ctx.stroke();
      ctx.setLineDash([]);
      // 完整滴定曲线
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 2; ctx.beginPath();
      var N = 100;
      for (var i = 0; i <= N; i++) {
        var v = 50 * i / N;
        var px = X(v), py = Y(clamp(phAt(v), 0, 14));
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();
      // 当前点
      ctx.fillStyle = COLOR.red;
      ctx.beginPath(); ctx.arc(X(state.V), Y(clamp(last.pH, 0, 14)), 6, 0, Math.PI * 2); ctx.fill();
    }

    function updateReadout() {
      var parts = [];
      parts.push("<span>V = <b>" + F.fmt(state.V, 1) + " mL</b></span>");
      parts.push("<span>pH = <b>" + F.fmt(last.pH, 2) + "</b></span>");
      parts.push("<span>指示剂：<b>" + F.esc(state.indicator === "phenolphthalein" ? "酚酞" : "甲基橙") + " → " + F.esc(last.color) + "</b></span>");
      parts.push("<span>当量点 Veq = <b>" + last.Veq + " mL</b></span>");
      if (last.jumped) parts.push('<span style="color:#e07a2f">突跃区间</span>');
      readout.innerHTML = parts.join("");
      slV.out.textContent = fmt(state.V, 1);
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setVolume(v) { state.V = clamp(num(v, state.V), 0, 50); slV.inp.value = String(state.V); refresh(); }
    function setIndicator(k) { if (k === "phenolphthalein" || k === "methyl_orange") { state.indicator = k; indSel.value = state.indicator; refresh(); } }
    function setType(t) { if (t === "strong_strong" || t === "weak_strong") { state.type = t; typeSel.value = state.type; refresh(); } }
    function reset() {
      state.type = def.type; state.V = def.V; state.indicator = def.indicator;
      slV.inp.value = String(state.V); typeSel.value = state.type; indSel.value = state.indicator;
      refresh();
    }

    typeSel.addEventListener("change", function () { setType(typeSel.value); });
    indSel.addEventListener("change", function () { setIndicator(indSel.value); });
    resetBtn.addEventListener("click", reset);

    box.__titration_curve = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setVolume: setVolume, setIndicator: setIndicator, setType: setType, reset: reset,
      solve: solve
    };

    function resize() {
      var h = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    refresh();
    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("titration_curve", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
