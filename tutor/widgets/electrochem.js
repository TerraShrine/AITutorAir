/* electrochem: 电化学互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("electrochem", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * spec 字段（默认值）：
 *   mode  galvanic 原电池 / electrolysis 电解池 (galvanic)
 *   pair  galvanic: zn_cu(Zn-Cu) / fe_cu(Fe-Cu)；electrolysis: nacl(NaCl) / cuso4(CuSO₄) (zn_cu)
 * 显示电极、外电路电子流向（动画点）、溶液离子迁移方向与两极半反应式。
 * 测试钩子：box.__electrochem = {state, readings, setMode, setPair, reset}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb" };

  var DATA = {
    galvanic: {
      zn_cu: {
        left: { metal: "Zn", sign: "负极", role: "阳极", half: "Zn − 2e⁻ → Zn²⁺ + 2e⁻" },
        right: { metal: "Cu", sign: "正极", role: "阴极", half: "Cu²⁺ + 2e⁻ → Cu" },
        flow: "电子：Zn → Cu（外电路）", ions: "Zn²⁺ 入液 · Cu²⁺ 往 Cu 极迁移"
      },
      fe_cu: {
        left: { metal: "Fe", sign: "负极", role: "阳极", half: "Fe − 2e⁻ → Fe²⁺ + 2e⁻" },
        right: { metal: "Cu", sign: "正极", role: "阴极", half: "Cu²⁺ + 2e⁻ → Cu" },
        flow: "电子：Fe → Cu（外电路）", ions: "Fe²⁺ 入液 · Cu²⁺ 往 Cu 极迁移"
      }
    },
    electrolysis: {
      nacl: {
        left: { metal: "阴极", sign: "阴极 (−)", role: "阴极", half: "2H₂O + 2e⁻ → H₂↑ + 2OH⁻" },
        right: { metal: "阳极", sign: "阳极 (+)", role: "阳极", half: "2Cl⁻ − 2e⁻ → Cl₂↑" },
        flow: "电子：阳极 → 电源 → 阴极（外电路）", ions: "Cl⁻ 往阳极迁移 · 阳离子往阴极迁移"
      },
      cuso4: {
        left: { metal: "阴极", sign: "阴极 (−)", role: "阴极", half: "Cu²⁺ + 2e⁻ → Cu" },
        right: { metal: "阳极", sign: "阳极 (+)", role: "阳极", half: "2H₂O − 4e⁻ → O₂↑ + 4H⁺" },
        flow: "电子：阳极 → 电源 → 阴极（外电路）", ions: "Cu²⁺ 往阴极迁移 · OH⁻ 往阳极迁移"
      }
    }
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

    var defMode = DATA[String(spec.mode)] ? String(spec.mode) : "galvanic";
    var defPair = (spec.pair != null && DATA[defMode][String(spec.pair)])
      ? String(spec.pair) : Object.keys(DATA[defMode])[0];
    var def = {
      title: typeof spec.title === "string" ? spec.title : "电化学",
      hint: typeof spec.hint === "string" ? spec.hint : "切换原电池/电解池与电极材料",
      mode: defMode,
      pair: defPair
    };

    var box = shell(host, def.title, def.hint);
    var state = { mode: def.mode, pair: def.pair, phase: 0 };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

    var modeLab = document.createElement("label"); modeLab.textContent = "类型 ";
    var modeSel = document.createElement("select");
    [["galvanic", "原电池"], ["electrolysis", "电解池"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; modeSel.appendChild(op);
    });
    modeSel.value = state.mode; modeLab.appendChild(modeSel); row.appendChild(modeLab);

    var pairLab = document.createElement("label"); pairLab.textContent = "体系 ";
    var pairSel = document.createElement("select");
    pairLab.appendChild(pairSel); row.appendChild(pairLab);

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    function fillPairs() {
      pairSel.innerHTML = "";
      Object.keys(DATA[state.mode]).forEach(function (p) {
        var op = document.createElement("option"); op.value = p;
        op.textContent = state.mode === "galvanic" ? (p === "zn_cu" ? "Zn–Cu" : "Fe–Cu") : (p === "nacl" ? "NaCl 溶液" : "CuSO₄ 溶液");
        pairSel.appendChild(op);
      });
      pairSel.value = state.pair;
    }

    var last = {};
    function solve() {
      var d = DATA[state.mode][state.pair];
      last = { left: d.left, right: d.right, flow: d.flow, ions: d.ions };
      return last;
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var cy = H / 2 + 18, beakerTop = H / 2 - 6, beakerBot = H - 26;
      var ex = 0.28 * W, ex2 = 0.72 * W;
      // 烧杯（溶液）
      ctx.fillStyle = "rgba(47,107,255,.08)";
      ctx.fillRect(ex - 40, beakerTop, ex2 - ex + 80, beakerBot - beakerTop);
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(ex - 40, beakerTop); ctx.lineTo(ex - 40, beakerBot); ctx.lineTo(ex2 + 40, beakerBot); ctx.lineTo(ex2 + 40, beakerTop);
      ctx.stroke();
      // 电极
      function electrode(x, d, color) {
        ctx.fillStyle = COLOR.soft; ctx.strokeStyle = color; ctx.lineWidth = 2;
        ctx.fillRect(x - 9, beakerTop - 26, 18, beakerBot - beakerTop + 10);
        ctx.strokeRect(x - 9, beakerTop - 26, 18, beakerBot - beakerTop + 10);
        ctx.fillStyle = color; ctx.font = "bold 11px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
        ctx.fillText(d.metal, x, beakerTop - 32);
        ctx.fillStyle = COLOR.ink; ctx.font = "10.5px -apple-system, PingFang SC, sans-serif";
        ctx.fillText(d.sign, x, beakerBot + 14);
      }
      electrode(ex, last.left, COLOR.red);
      electrode(ex2, last.right, COLOR.blue);
      // 外电路导线
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8;
      var wireY = beakerTop - 52;
      ctx.beginPath(); ctx.moveTo(ex, beakerTop - 26); ctx.lineTo(ex, wireY);
      ctx.lineTo(ex2, wireY); ctx.lineTo(ex2, beakerTop - 26); ctx.stroke();
      // 电源符号（电解池）
      if (state.mode === "electrolysis") {
        ctx.fillStyle = "#fff"; ctx.strokeStyle = COLOR.ink;
        ctx.fillRect(W / 2 - 22, wireY - 12, 44, 24); ctx.strokeRect(W / 2 - 22, wireY - 12, 44, 24);
        ctx.fillStyle = COLOR.ink; ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
        ctx.fillText("电源", W / 2, wireY + 4);
      }
      // 电子动画点（沿导线，原电池左→右；电解池右→左）
      var dir = state.mode === "galvanic" ? 1 : -1;
      for (var i = 0; i < 4; i++) {
        var t = (state.phase + i / 4) % 1;
        var exx = dir === 1 ? ex + (ex2 - ex) * t : ex2 - (ex2 - ex) * t;
        ctx.fillStyle = COLOR.orange;
        ctx.beginPath(); ctx.arc(exx, wireY, 4, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#fff"; ctx.font = "8px -apple-system, sans-serif"; ctx.textAlign = "center";
        ctx.fillText("e", exx, wireY + 3);
      }
      // 溶液内离子迁移箭头
  ctx.strokeStyle = COLOR.green; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(ex + 16, cy); ctx.lineTo(ex2 - 16, cy); ctx.stroke();
      ctx.fillStyle = COLOR.green;
      ctx.beginPath(); ctx.moveTo(ex2 - 16, cy); ctx.lineTo(ex2 - 25, cy - 5); ctx.lineTo(ex2 - 25, cy + 5); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(ex2 - 16, cy + 16); ctx.lineTo(ex + 16, cy + 16); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(ex + 16, cy + 16); ctx.lineTo(ex + 25, cy + 11); ctx.lineTo(ex + 25, cy + 21); ctx.closePath(); ctx.fill();
    }

    function updateReadout() {
      var parts = [];
      parts.push("<span>左极：<b>" + F.esc(last.left.sign + " · " + last.left.role) + "</b></span>");
      parts.push("<span>右极：<b>" + F.esc(last.right.sign + " · " + last.right.role) + "</b></span>");
      parts.push("<span>" + F.esc(last.left.half) + "</span>");
      parts.push("<span>" + F.esc(last.right.half) + "</span>");
      parts.push("<span style='color:#e07a2f'>" + F.esc(last.flow) + "</span>");
      readout.innerHTML = parts.join("");
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setMode(m) {
      if (DATA[String(m)]) {
        state.mode = String(m); state.pair = Object.keys(DATA[state.mode])[0];
        modeSel.value = state.mode; fillPairs(); refresh();
      }
    }
    function setPair(p) {
      if (DATA[state.mode][String(p)]) { state.pair = String(p); pairSel.value = state.pair; refresh(); }
    }
    function reset() {
      state.mode = def.mode; state.pair = def.pair;
      modeSel.value = state.mode; fillPairs(); refresh();
    }

    modeSel.addEventListener("change", function () { setMode(modeSel.value); });
    pairSel.addEventListener("change", function () { setPair(pairSel.value); });
    resetBtn.addEventListener("click", reset);

    fillPairs();
    var raf = 0;
    function tick() { state.phase = (state.phase + 0.015) % 1; draw(); raf = requestAnimationFrame(tick); }

    box.__electrochem = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setMode: setMode, setPair: setPair, reset: reset, solve: solve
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
      window.SkydiveWidgets.register("electrochem", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
