/* circuit 互动组件：电池 / 电阻 / 滑动变阻器 / 小灯泡 / 开关 / 电流表 / 电压表
 * 纯 Canvas2D、纯离线；注册名 "circuit"。factory(spec, host, api) -> {resize, dispose}。
 * 直流求解：通用 MNA（改进节点法）+ 灯泡非线性迭代；奇异网络返回全 0，不抛异常。
 */
(function () {
  "use strict";

  var COLOR = {
    blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b",
    gray: "#8b99b3", ink: "#46587a", light: "#e6ecf8", soft: "#f1f4fb"
  };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  /* ---------------- 通用直流 MNA 求解器 ---------------- */

  function zeros(n) { var a = []; for (var i = 0; i < n; i++) a.push(0); return a; }
  function mat(n) { var a = []; for (var i = 0; i < n; i++) a.push(zeros(n)); return a; }

  function gauss(A, z) {
    var n = z.length, x = zeros(n);
    try {
      for (var c = 0; c < n; c++) {
        var piv = c;
        for (var r = c + 1; r < n; r++) if (Math.abs(A[r][c]) > Math.abs(A[piv][c])) piv = r;
        if (Math.abs(A[piv][c]) < 1e-10) continue;
        if (piv !== c) {
          var t = A[c]; A[c] = A[piv]; A[piv] = t;
          var tz = z[c]; z[c] = z[piv]; z[piv] = tz;
        }
        for (var r2 = 0; r2 < n; r2++) {
          if (r2 === c) continue;
          var f = A[r2][c] / A[c][c];
          if (!isFinite(f)) continue;
          for (var k = c; k < n; k++) A[r2][k] -= f * A[c][k];
          z[r2] -= f * z[c];
        }
      }
      for (var i = 0; i < n; i++) x[i] = Math.abs(A[i][i]) < 1e-10 ? 0 : (isFinite(z[i] / A[i][i]) ? z[i] / A[i][i] : 0);
    } catch (e) { return zeros(n); }
    return x;
  }

  /* branches: {id, kind, a, b, R, E, r, closed}
   * kind: battery | resistor | rheostat | lamp | ammeter | voltmeter | switch | wire
   * 返回带 v(=Va-Vb) 与 i(支路电流) 的分支副本。
   */
  function mnaSolve(branches) {
    // 电池/电流表拆成理想源（E 或 0V）+ 串联内阻电阻，避免病态小电阻与符号错误
    var clean = [], srcCount = 0;
    branches.forEach(function (b) {
      var serR = b.kind === "battery" ? num(b.r, 0) : num(b.R, 0);
      if ((b.kind === "battery" || b.kind === "ammeter") && serR > 1e-9) {
        var x = "__src_" + (srcCount++);
        clean.push({ id: b.id, kind: b.kind, a: b.a, b: x, E: num(b.E, 0), r: 0 });
        clean.push({ id: b.id + "_ri", kind: "resistor", a: x, b: b.b, R: serR });
      } else {
        clean.push(Object.assign({}, b));
      }
    });
    var nodeNames = {};
    clean.forEach(function (b) { nodeNames[b.a] = 1; nodeNames[b.b] = 1; });
    var names = Object.keys(nodeNames), idx = {};
    names.forEach(function (nm, i) { idx[nm] = i; });
    var n = names.length;
    // 电压源（电池）与理想电流表（0V 源）都带支路电流未知量
    var sources = clean.filter(function (b) { return b.kind === "battery" || b.kind === "ammeter"; });
    var m = sources.length, N = n + m;
    var A = mat(N), z = zeros(N);

    function resStamp(a, b, R, cond) {
      var ia = idx[a], ib = idx[b];
      var g = cond != null ? cond : (R <= 1e-9 ? 1e9 : 1 / R);
      A[ia][ia] += g; A[ib][ib] += g; A[ia][ib] -= g; A[ib][ia] -= g;
    }

    clean.forEach(function (b) {
      if (b.kind === "battery" || b.kind === "ammeter") {
        var si = n + sources.indexOf(b);
        var ia = idx[b.a], ib = idx[b.b];
        A[ia][si] += 1; A[ib][si] -= 1;
        A[si][ia] += 1; A[si][ib] -= 1;
        z[si] = b.kind === "battery" ? num(b.E, 0) : 0;
      } else if (b.kind === "switch") {
        resStamp(b.a, b.b, 0, b.closed ? 1e9 : 1e-12);
      } else if (b.kind === "wire") {
        resStamp(b.a, b.b, 0, 1e9);
      } else {
        resStamp(b.a, b.b, num(b.R, 0));
      }
    });

    var x = gauss(A, z);
    var volt = {};
    names.forEach(function (nm, i) { volt[nm] = x[i] || 0; });
    var srcI = {};
    sources.forEach(function (s, i) { srcI[s.id] = x[n + i] || 0; });

    clean.forEach(function (b) {
      b.v = (volt[b.a] || 0) - (volt[b.b] || 0);
      if (b.kind === "battery" || b.kind === "ammeter") b.i = srcI[b.id] || 0;
      else {
        var g = num(b.R, 0) <= 1e-9 ? 1e9 : 1 / num(b.R, 0);
        b.i = g * b.v;
      }
    });
    return clean;
  }

  /* ---------------- 组件工厂 ---------------- */

  var PRESETS = ["measure_R", "measure_emf_r", "lamp_vi", "series", "parallel"];

  function createCircuit(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

    var def = {
      title: typeof spec.title === "string" ? spec.title : "电路实验",
      hint: typeof spec.hint === "string" ? spec.hint : "拖动滑片，点击开关观察电表读数",
      preset: PRESETS.indexOf(String(spec.preset || "")) >= 0 ? String(spec.preset) : "measure_R",
      E: num(spec.emf, 3), r: num(spec.r, 0.5),
      Rmax: num(spec.Rmax, 20), Rmin: num(spec.Rmin, 0),
      ratio: clamp(num(spec.ratio, 0.5), 0, 1),
      Rx: num(spec.Rx, 5), R1: num(spec.R1, 10), R2: num(spec.R2, 10),
      ra: num(spec.ra, 0), rv: num(spec.rv, 0),
      lampR0: num(spec.Rlamp0, 1),
      open: !!spec.open,
      note: typeof spec.note === "string" ? spec.note : "",
      elements: Array.isArray(spec.elements) ? spec.elements : null
    };
    // 测电源电动势/内阻：默认把变阻器最小阻值抬到 1Ω，避免 ratio=0 时电源短路
    if (def.preset === "measure_emf_r" && spec.Rmin == null) def.Rmin = 1;

    var box = shell(host, def.title, def.hint);

    var state = {
      preset: def.preset, ratio: def.ratio, closed: !def.open,
      E: def.E, r: def.r, Rmax: def.Rmax, Rmin: def.Rmin,
      Rx: def.Rx, R1: def.R1, R2: def.R2, ra: def.ra, rv: def.rv,
      lampR0: def.lampR0, lampR: Math.max(0.5, def.lampR0)
    };

    var height = Math.max(210, Math.min(290, Math.round(window.innerHeight * 0.24)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var canvas = document.createElement("canvas"); canvas.className = "wcanvas"; box.appendChild(canvas);
      return { canvas: canvas, ctx: canvas.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

    var lab = document.createElement("label");
    var labTxt = document.createElement("span"); labTxt.textContent = "滑片 R₀ = ";
    var slider = document.createElement("input");
    slider.type = "range"; slider.min = "0"; slider.max = "1"; slider.step = "0.01"; slider.value = String(state.ratio);
    var labVal = document.createElement("b");
    lab.appendChild(labTxt); lab.appendChild(slider); lab.appendChild(labVal);
    row.appendChild(lab);

    var swBtn = document.createElement("button"); swBtn.className = "wreset"; row.appendChild(swBtn);
    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);
    var err = document.createElement("div"); err.className = "werr"; box.appendChild(err);

    /* ---------- 网表构造 ---------- */

    function rheostatR() {
      return state.Rmin + state.ratio * (state.Rmax - state.Rmin);
    }

    function buildNetlist() {
      var st = state, R0 = rheostatR(), br = [];
      function add(o) { br.push(o); }

      if (state.preset === "measure_R") {
        add({ id: "BAT", kind: "battery", a: "P", b: "N", E: st.E, r: st.r });
        add({ id: "SW", kind: "switch", a: "P", b: "S1", closed: st.closed });
        add({ id: "AM", kind: "ammeter", a: "S1", b: "A1", R: st.ra || 0 });
        add({ id: "RH", kind: "rheostat", a: "A1", b: "R0x", R: R0 });
        add({ id: "RX", kind: "resistor", a: "R0x", b: "N", R: st.Rx });
        add({ id: "VM", kind: "voltmeter", a: "R0x", b: "N", R: st.rv <= 0 ? 1e9 : st.rv });
      } else if (state.preset === "measure_emf_r") {
        add({ id: "BAT", kind: "battery", a: "P", b: "N", E: st.E, r: st.r });
        add({ id: "SW", kind: "switch", a: "P", b: "S1", closed: st.closed });
        add({ id: "AM", kind: "ammeter", a: "S1", b: "A1", R: st.ra || 0 });
        add({ id: "RH", kind: "rheostat", a: "A1", b: "N", R: R0 });
        add({ id: "VM", kind: "voltmeter", a: "P", b: "N", R: st.rv <= 0 ? 1e9 : st.rv });
      } else if (state.preset === "lamp_vi") {
        add({ id: "BAT", kind: "battery", a: "P", b: "N", E: st.E, r: st.r });
        add({ id: "SW", kind: "switch", a: "P", b: "S1", closed: st.closed });
        add({ id: "AM", kind: "ammeter", a: "S1", b: "A1", R: st.ra || 0 });
        add({ id: "RH", kind: "rheostat", a: "A1", b: "Lx", R: R0 });
        add({ id: "LP", kind: "lamp", a: "Lx", b: "N", R: st.lampR });
        add({ id: "VM", kind: "voltmeter", a: "Lx", b: "N", R: st.rv <= 0 ? 1e9 : st.rv });
      } else if (state.preset === "series") {
        add({ id: "BAT", kind: "battery", a: "P", b: "N", E: st.E, r: st.r });
        add({ id: "SW", kind: "switch", a: "P", b: "S1", closed: st.closed });
        add({ id: "AM", kind: "ammeter", a: "S1", b: "A1", R: st.ra || 0 });
        add({ id: "R1", kind: "resistor", a: "A1", b: "R1x", R: st.R1 });
        add({ id: "R2", kind: "resistor", a: "R1x", b: "N", R: st.R2 });
        add({ id: "V1", kind: "voltmeter", a: "A1", b: "R1x", R: st.rv <= 0 ? 1e9 : st.rv });
        add({ id: "V2", kind: "voltmeter", a: "R1x", b: "N", R: st.rv <= 0 ? 1e9 : st.rv });
      } else if (state.preset === "parallel") {
        add({ id: "BAT", kind: "battery", a: "P", b: "N", E: st.E, r: st.r });
        add({ id: "SW", kind: "switch", a: "P", b: "S1", closed: st.closed });
        add({ id: "AM", kind: "ammeter", a: "S1", b: "H", R: st.ra || 0 });
        add({ id: "R1", kind: "resistor", a: "H", b: "N", R: st.R1 });
        add({ id: "R2", kind: "resistor", a: "H", b: "N", R: st.R2 });
        add({ id: "VM", kind: "voltmeter", a: "H", b: "N", R: st.rv <= 0 ? 1e9 : st.rv });
      } else if (def.elements && def.elements.length) {
        // 自定义网表（preset 不匹配时兜底）
        def.elements.forEach(function (el, i) {
          if (!el || !el.between || el.between.length < 2) return;
          var kind = String(el.kind || "resistor");
          var id = String(el.id || ("E" + i));
          var o = { id: id, kind: kind, a: String(el.between[0]), b: String(el.between[1]) };
          if (kind === "battery") { o.E = num(el.value, st.E); o.r = st.r; }
          else if (kind === "rheostat") { o.R = R0; }
          else if (kind === "lamp") { o.R = st.lampR; }
          else if (kind === "ammeter") { o.R = st.ra || 0; }
          else if (kind === "voltmeter") { o.R = st.rv <= 0 ? 1e9 : st.rv; }
          else if (kind === "switch") { o.closed = st.closed; }
          else { o.R = num(el.value, 10); }
          add(o);
        });
      }
      return br;
    }

    var last = {
      I: 0, U: 0, P: 0, R: 0, R0: 0, U1: 0, U2: 0, I1: 0, I2: 0,
      lampR: 0, brightness: 0, overload: false, closed: state.closed
    };

    function solve() {
      var br = buildNetlist();
      // 灯泡非线性迭代：R(I)=R0·(1+2I)，下限 0.5Ω
      if (state.preset === "lamp_vi" || (def.elements && def.elements.length)) {
        for (var it = 0; it < 12; it++) {
          var sol = mnaSolve(br);
          var lp = sol.filter(function (b) { return b.kind === "lamp"; })[0];
          if (!lp) break;
          var Il = Math.abs(lp.i);
          var newR = Math.max(0.5, state.lampR0 * (1 + 2 * Il));
          state.lampR = newR;
          br.forEach(function (b) { if (b.kind === "lamp") b.R = newR; });
          if (Math.abs(newR - state.lampR) < 1e-4) break;
        }
      }
      var sol = mnaSolve(br);
      function B(id) { return sol.filter(function (b) { return b.id === id; })[0]; }
      function absI(id) { var b = B(id); return b ? Math.abs(b.i) : 0; }
      function absV(id) { var b = B(id); return b ? Math.abs(b.v) : 0; }

      var R0 = rheostatR();
      var out = { R0: R0, closed: state.closed };

      if (state.preset === "measure_R") {
        out.I = absI("AM"); out.U = absV("VM");
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
        out.P = out.U * out.I;
      } else if (state.preset === "measure_emf_r") {
        out.I = absI("AM"); out.U = absV("VM");
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
        out.P = out.U * out.I;
      } else if (state.preset === "lamp_vi") {
        var lp = B("LP");
        out.I = absI("AM"); out.U = absV("VM");
        out.P = out.U * out.I;
        out.lampR = lp ? Math.abs(lp.R) : 0;
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
        out.brightness = clamp(out.P / 1.2, 0, 1);
      } else if (state.preset === "series") {
        out.I = absI("AM"); out.U1 = absV("V1"); out.U2 = absV("V2");
        out.U = out.U1 + out.U2;
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
        out.P = out.U * out.I;
      } else if (state.preset === "parallel") {
        out.I = absI("AM"); out.U = absV("VM");
        out.I1 = out.U / Math.max(state.R1, 1e-6);
        out.I2 = out.U / Math.max(state.R2, 1e-6);
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
        out.P = out.U * out.I;
      } else {
        var am = sol.filter(function (b) { return b.kind === "ammeter"; })[0];
        var vm = sol.filter(function (b) { return b.kind === "voltmeter"; })[0];
        out.I = am ? Math.abs(am.i) : 0;
        out.U = vm ? Math.abs(vm.v) : 0;
        out.P = out.U * out.I;
        out.R = out.I > 1e-6 ? out.U / out.I : 0;
      }
      out.overload = out.I > 3;
      last = out;
      return out;
    }

    /* ---------- 读数条 ---------- */

    function updateReadout() {
      var o = solve(), parts = [];
      function add(label, val, unit) {
        parts.push("<span>" + F.esc(label) + " <b>" + fmt(val) + " " + F.esc(unit) + "</b></span>");
      }
      if (state.preset === "measure_R") {
        add("电流表 I =", o.I, "A"); add("电压表 U =", o.U, "V"); add("R测 =", o.R, "Ω");
      } else if (state.preset === "measure_emf_r") {
        add("电流表 I =", o.I, "A"); add("电压表 U =", o.U, "V");
        parts.push("<span>U = E − I·r</span>");
      } else if (state.preset === "lamp_vi") {
        add("I =", o.I, "A"); add("U =", o.U, "V"); add("P =", o.P, "W"); add("R =", o.R, "Ω");
      } else if (state.preset === "series") {
        add("I =", o.I, "A"); add("U₁ =", o.U1, "V"); add("U₂ =", o.U2, "V"); add("U =", o.U, "V");
      } else if (state.preset === "parallel") {
        add("干路 I =", o.I, "A"); add("U =", o.U, "V"); add("I₁ =", o.I1, "A"); add("I₂ =", o.I2, "A");
      } else {
        add("I =", o.I, "A"); add("U =", o.U, "V"); add("P =", o.P, "W");
      }
      if (o.overload) parts.push('<span style="color:' + COLOR.red + '">⚠ 电流过载，注意量程</span>');
      if (def.note) parts.push("<span>" + F.esc(def.note) + "</span>");
      readout.innerHTML = parts.join("");
      swBtn.textContent = state.closed ? "断开开关" : "闭合开关";
      labVal.textContent = fmt(o.R0, 1);
    }

    /* ---------- 绘制 ---------- */

    var layout = { wires: [], symbols: [], switchPt: null, rheo: null, lampPt: null, vm: null };
    var anim = { phase: 0, raf: 0, lastT: 0 };

    function computeLayout() {
      var W = cv.w, H = cv.h;
      layout.wires = []; layout.symbols = []; layout.switchPt = null; layout.rheo = null; layout.lampPt = null; layout.vm = null;
      var xL = 64, xR = W - 64, yT = 58, yB = H - 56;
      var preset = state.preset;

      function wire(pts) { layout.wires.push(pts); }
      function sym(kind, x, y, extra) { var o = Object.assign({ kind: kind, x: x, y: y }, extra || {}); layout.symbols.push(o); return o; }

      if (preset === "parallel") {
        wire([[xL, yT], [xR, yT]]);
        wire([[xL, yB], [xR, yB]]);
        wire([[xL, yT], [xL, yB]]);
        sym("battery", xL, (yT + yB) / 2, { vert: true });
        sym("switch", 150, yT, {});
        sym("ammeter", 250, yT, {});
        sym("resistor", xR - 34, (yT + yB) / 2, { vert: true, label: "R₁", val: state.R1 });
        sym("resistor", xR - 82, (yT + yB) / 2, { vert: true, label: "R₂", val: state.R2 });
        sym("voltmeter", xR - 128, (yT + yB) / 2, { vert: true });
        wire([[xR - 34, yT], [xR - 34, yB]]);
        wire([[xR - 82, yT], [xR - 82, yB]]);
        wire([[xR - 128, yT], [xR - 128, yB]]);
        layout.switchPt = { x: 150, y: yT };
        return;
      }

      // 串联类主回路：左电池、顶边元件、右边回线、底边
      wire([[xL, yT], [xR, yT]]);
      wire([[xL, yB], [xR, yB]]);
      wire([[xL, yT], [xL, yB]]);
      wire([[xR, yT], [xR, yB]]);
      sym("battery", xL, (yT + yB) / 2, { vert: true });
      sym("switch", 150, yT, {});
      sym("ammeter", 245, yT, {});
      layout.switchPt = { x: 150, y: yT };

      if (preset === "series") {
        sym("resistor", 350, yT, { label: "R₁", val: state.R1 });
        sym("resistor", xR - 120, yT, { label: "R₂", val: state.R2 });
      } else if (preset === "measure_R") {
        var rh = sym("rheostat", 360, yT, { ratio: state.ratio, R0: last.R0 });
        layout.rheo = rh;
        sym("resistor", xR - 120, yT, { label: "Rx", val: state.Rx });
        layout.vm = { x: xR - 120, y: yT + 44, yTop: yT };
      } else if (preset === "measure_emf_r") {
        var rh2 = sym("rheostat", 360, yT, { ratio: state.ratio, R0: last.R0 });
        layout.rheo = rh2;
        layout.vm = { x: xL + 30, y: (yT + yB) / 2, yTop: yT, yBot: yB };
      } else if (preset === "lamp_vi") {
        var rh3 = sym("rheostat", 360, yT, { ratio: state.ratio, R0: last.R0 });
        layout.rheo = rh3;
        var lp = sym("lamp", xR - 120, yT, { brightness: last.brightness });
        layout.lampPt = { x: xR - 120, y: yT };
        layout.vm = { x: xR - 120, y: yT + 44, yTop: yT };
      }
    }

    function drawWire(ctx, pts) {
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8; ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (var i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      ctx.stroke();
      pts.forEach(function (p) { ctx.beginPath(); ctx.arc(p[0], p[1], 3, 0, Math.PI * 2); ctx.fillStyle = COLOR.ink; ctx.fill(); });
    }

    function drawBattery(ctx, s) {
      var x = s.x, y = s.y;
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 2;
      if (s.vert) {
        ctx.beginPath(); ctx.moveTo(x - 16, y - 8); ctx.lineTo(x + 16, y - 8); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x - 8, y + 8); ctx.lineTo(x + 8, y + 8); ctx.stroke();
        ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "left";
        ctx.fillText("E=" + fmt(state.E, 1) + "V", x + 20, y - 4);
        ctx.fillText("r=" + fmt(state.r, 1) + "Ω", x + 20, y + 10);
      } else {
        ctx.beginPath(); ctx.moveTo(x - 8, y - 12); ctx.lineTo(x - 8, y + 12); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x + 8, y - 6); ctx.lineTo(x + 8, y + 6); ctx.stroke();
      }
    }

    function drawResistor(ctx, s) {
      var w = 46, h = 18;
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8; ctx.fillStyle = "#ffffff";
      if (s.vert) {
        ctx.strokeRect(s.x - w / 2, s.y - h, w, h * 2);
        ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
        ctx.fillText(s.label || "R", s.x, s.y - h - 5);
      } else {
        ctx.strokeRect(s.x - w / 2, s.y - h / 2, w, h);
        ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
        ctx.fillText(s.label || "R", s.x, s.y - 12);
      }
    }

    function drawRheostat(ctx, s) {
      var w = 50, h = 18;
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8; ctx.fillStyle = "#ffffff";
      ctx.strokeRect(s.x - w / 2, s.y - h / 2, w, h);
      ctx.beginPath(); ctx.moveTo(s.x - w / 2 + 6, s.y - h / 2 - 4); ctx.lineTo(s.x + w / 2 - 6, s.y + h / 2 + 4); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(s.x + w / 2 - 6, s.y + h / 2 + 4); ctx.lineTo(s.x + w / 2 - 12, s.y + h / 2 + 2);
      ctx.moveTo(s.x + w / 2 - 6, s.y + h / 2 + 4); ctx.lineTo(s.x + w / 2 - 4, s.y + h / 2 - 3); ctx.stroke();
      var px = s.x - w / 2 + state.ratio * w;
      ctx.strokeStyle = COLOR.orange; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(px, s.y - h / 2 - 8); ctx.lineTo(px, s.y - h / 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(px - 5, s.y - h / 2 - 8); ctx.lineTo(px + 5, s.y - h / 2 - 8); ctx.stroke();
      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
      ctx.fillText("R₀=" + fmt(last.R0, 1) + "Ω", s.x, s.y + 24);
    }

    function drawLamp(ctx, s) {
      var r = 16, b = clamp(s.brightness || 0, 0, 1);
      if (b > 0.02) {
        var g = ctx.createRadialGradient(s.x, s.y, 2, s.x, s.y, r + 18 + b * 14);
        g.addColorStop(0, "rgba(255,196,87," + (0.55 * b) + ")");
        g.addColorStop(1, "rgba(255,196,87,0)");
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(s.x, s.y, r + 18 + b * 14, 0, Math.PI * 2); ctx.fill();
      }
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.8; ctx.fillStyle = b > 0.05 ? "#fff3d9" : "#ffffff";
      ctx.beginPath(); ctx.arc(s.x, s.y, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(s.x - r / 1.4, s.y - r / 1.4); ctx.lineTo(s.x + r / 1.4, s.y + r / 1.4);
      ctx.moveTo(s.x + r / 1.4, s.y - r / 1.4); ctx.lineTo(s.x - r / 1.4, s.y + r / 1.4);
      ctx.stroke();
      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = "#6d7c96"; ctx.textAlign = "center";
      ctx.fillText("L", s.x, s.y - r - 5);
    }

    function drawSwitch(ctx, s) {
      var closed = state.closed, x = s.x, y = s.y;
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x - 18, y, 3, 0, Math.PI * 2); ctx.fillStyle = COLOR.ink; ctx.fill();
      ctx.beginPath(); ctx.arc(x + 18, y, 3, 0, Math.PI * 2); ctx.fill();
      var ang = closed ? 0 : -0.42;
      ctx.beginPath(); ctx.moveTo(x - 18, y);
      ctx.lineTo(x - 18 + 36 * Math.cos(ang), y + 36 * Math.sin(ang));
      ctx.stroke();
      ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = closed ? COLOR.green : COLOR.red; ctx.textAlign = "center";
      ctx.fillText(closed ? "闭合" : "断开", x, y + 22);
    }

    function drawMeter(ctx, s, letter, color) {
      var r = 16;
      ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.arc(s.x, s.y, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.font = "bold 13px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = color; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(letter, s.x, s.y + 1);
      ctx.textBaseline = "alphabetic";
    }

    function drawVoltmeterBranch(ctx) {
      if (!layout.vm) return;
      var vm = layout.vm;
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 1.5;
      if (vm.yTop != null) {
        ctx.beginPath();
        ctx.moveTo(vm.x - 23, vm.yTop); ctx.lineTo(vm.x - 23, vm.y);
        ctx.lineTo(vm.x + 23, vm.y); ctx.lineTo(vm.x + 23, vm.yTop);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(vm.x, vm.yTop == null ? vm.y - 16 : vm.yTop); ctx.lineTo(vm.x, vm.y);
        ctx.stroke();
      }
    }

    function drawTracks(ctx) {
      if (last.I < 1e-6) return;
      var speed = clamp(last.I / 1.2, 0, 1);
      layout.wires.forEach(function (pts) {
        var len = 0, segs = [];
        for (var i = 1; i < pts.length; i++) {
          var dx = pts[i][0] - pts[i - 1][0], dy = pts[i][1] - pts[i - 1][1];
          var L = Math.hypot(dx, dy); segs.push(L); len += L;
        }
        if (len < 4) return;
        var dots = Math.min(5, Math.max(1, Math.round(len / 60)));
        for (var d = 0; d < dots; d++) {
          var t = (anim.phase + d / dots) % 1;
          var dist = t * len, acc = 0, pos = pts[0];
          for (var k = 0; k < segs.length; k++) {
            if (dist <= acc + segs[k]) {
              var f = segs[k] > 0 ? (dist - acc) / segs[k] : 0;
              pos = [pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f];
              break;
            }
            acc += segs[k];
          }
          ctx.beginPath(); ctx.arc(pos[0], pos[1], 3, 0, Math.PI * 2);
          ctx.fillStyle = "rgba(47,107,255," + (0.35 + 0.5 * speed) + ")"; ctx.fill();
        }
      });
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      computeLayout();
      layout.wires.forEach(function (p) { drawWire(ctx, p); });
      drawVoltmeterBranch(ctx);
      layout.symbols.forEach(function (s) {
        if (s.kind === "battery") drawBattery(ctx, s);
        else if (s.kind === "resistor") drawResistor(ctx, s);
        else if (s.kind === "rheostat") drawRheostat(ctx, s);
        else if (s.kind === "lamp") drawLamp(ctx, s);
        else if (s.kind === "switch") drawSwitch(ctx, s);
        else if (s.kind === "ammeter") drawMeter(ctx, s, "A", COLOR.blue);
        else if (s.kind === "voltmeter") drawMeter(ctx, s, "V", COLOR.orange);
      });
      if (layout.vm && layout.vm.yTop != null) drawMeter(ctx, { x: layout.vm.x, y: layout.vm.y }, "V", COLOR.orange);
      drawTracks(ctx);
    }

    function tick(ts) {
      var dt = anim.lastT ? Math.min(0.05, (ts - anim.lastT) / 1000) : 0.016;
      anim.lastT = ts;
      anim.phase = (anim.phase + dt * clamp(last.I / 1.2, 0, 1) * 0.6) % 1;
      draw();
      anim.raf = requestAnimationFrame(tick);
    }

    /* ---------- 交互 ---------- */

    function refresh() {
      solve(); updateReadout(); draw();
    }

    function setRatio(v) {
      state.ratio = clamp(num(v, state.ratio), 0, 1);
      slider.value = String(state.ratio);
      refresh();
    }
    function setSwitch(b) {
      state.closed = !!b;
      refresh();
    }

    slider.addEventListener("input", function () { setRatio(Number(slider.value)); });
    swBtn.addEventListener("click", function () { setSwitch(!state.closed); });
    resetBtn.addEventListener("click", function () { reset(); });

    var dragRheo = false;
    function canvasPos(e) {
      var r = cv.canvas.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    }
    cv.canvas.addEventListener("pointerdown", function (e) {
      var p = canvasPos(e);
      if (layout.switchPt && Math.hypot(p.x - layout.switchPt.x, p.y - layout.switchPt.y) <= 18) {
        setSwitch(!state.closed); e.preventDefault(); return;
      }
      if (layout.rheo) {
        var rh = layout.rheo, w = 50;
        if (Math.abs(p.y - rh.y) <= 16 && Math.abs(p.x - rh.x) <= w / 2 + 10) {
          dragRheo = true;
          if (cv.canvas.setPointerCapture) cv.canvas.setPointerCapture(e.pointerId);
          setRatio((p.x - (rh.x - w / 2)) / w); e.preventDefault(); return;
        }
      }
    });
    cv.canvas.addEventListener("pointermove", function (e) {
      if (!dragRheo || !layout.rheo) return;
      var p = canvasPos(e), rh = layout.rheo, w = 50;
      setRatio((p.x - (rh.x - w / 2)) / w); e.preventDefault();
    });
    cv.canvas.addEventListener("pointerup", function () { dragRheo = false; });
    cv.canvas.addEventListener("pointercancel", function () { dragRheo = false; });

    function reset() {
      state.ratio = def.ratio; state.closed = !def.open;
      state.E = def.E; state.r = def.r; state.Rmax = def.Rmax; state.Rmin = def.Rmin;
      state.Rx = def.Rx; state.R1 = def.R1; state.R2 = def.R2; state.ra = def.ra; state.rv = def.rv;
      state.lampR = Math.max(0.5, def.lampR0);
      slider.value = String(state.ratio);
      anim.phase = 0;
      refresh();
    }

    function setPreset(name, params) {
      if (PRESETS.indexOf(String(name)) >= 0) state.preset = String(name);
      params = params || {};
      if (params.emf != null) state.E = num(params.emf, state.E);
      if (params.r != null) state.r = num(params.r, state.r);
      if (params.Rmax != null) state.Rmax = num(params.Rmax, state.Rmax);
      if (params.Rmin != null) state.Rmin = num(params.Rmin, state.Rmin);
      if (params.Rx != null) state.Rx = num(params.Rx, state.Rx);
      if (params.R1 != null) state.R1 = num(params.R1, state.R1);
      if (params.R2 != null) state.R2 = num(params.R2, state.R2);
      if (params.ra != null) state.ra = num(params.ra, state.ra);
      if (params.rv != null) state.rv = num(params.rv, state.rv);
      if (params.ratio != null) setRatio(params.ratio);
      if (params.closed != null) state.closed = !!params.closed;
      if (params.open != null) state.closed = !params.open;
      refresh();
    }

    /* ---------- 测试钩子 ---------- */

    box.__circuit = {
      state: function () {
        return {
          preset: state.preset, ratio: state.ratio, closed: state.closed,
          E: state.E, r: state.r, Rmax: state.Rmax, Rmin: state.Rmin,
          Rx: state.Rx, R1: state.R1, R2: state.R2, ra: state.ra, rv: state.rv,
          R0: last.R0, lampR: state.lampR
        };
      },
      readings: function () { return Object.assign({}, last); },
      setRatio: setRatio,
      setSwitch: setSwitch,
      setPreset: setPreset,
      reset: reset,
      solve: function () { return solve(); }
    };

    function resize() {
      var h = Math.max(210, Math.min(290, Math.round(window.innerHeight * 0.24)));
      if (resizeCanvas) { var r = resizeCanvas(cv.canvas, h); cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; }
      refresh();
    }

    refresh();
    anim.raf = requestAnimationFrame(tick);

    return {
      resize: resize,
      dispose: function () {
        cancelAnimationFrame(anim.raf);
      }
    };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("circuit", createCircuit);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else {
    register();
  }
})();
