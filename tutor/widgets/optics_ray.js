/* optics_ray: 几何光学互动组件（纯 Canvas2D / DOM，离线零依赖）。
 * register("optics_ray", factory)；factory(spec, host, api) -> {resize, dispose}。
 *
 * 模式 spec.mode：refraction 折射界面 / tir 全反射 / lens 凸透镜成像。
 * spec 字段（默认值）：
 *   n1 上介质折射率 (1.5)   n2 下介质折射率 (1.0)   theta1 入射角 ° (45)
 *   u  物距 cm (30)          f  焦距 cm (10)
 * 定律：
 *   折射 n1·sinθ1 = n2·sinθ2；n1>n2 且 sinθ1>n2/n1 → 全反射；临界角 θc=asin(n2/n1)。
 *   透镜 1/f = 1/u + 1/v；放大率 m = −v/u；v>0 实像（倒立），v<0 虚像（正立）。
 * 测试钩子：box.__optics_ray = {state, readings, setMode, setN1, setN2, setAngle1, setU, setF, reset}。
 */
(function () {
  "use strict";

  var COLOR = { blue: "#2f6bff", orange: "#e07a2f", green: "#2fbf71", red: "#e0556b", gray: "#8b99b3", ink: "#46587a", soft: "#f1f4fb" };

  function num(v, d) { v = Number(v); return isFinite(v) ? v : d; }
  function fmt(v, n) { v = Number(v); if (!isFinite(v)) v = 0; return v.toFixed(n == null ? 2 : n); }
  function clamp(v, a, b) { v = Number(v); if (!isFinite(v)) v = a; return Math.max(a, Math.min(b, v)); }
  function deg(r) { return r * 180 / Math.PI; }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function createWidget(spec, host, api) {
    spec = spec || {};
    api = api || {};
    var shell = api.shell || function (h, t) { var d = document.createElement("div"); d.className = "widget"; h.appendChild(d); return d; };
    var setupCanvas = api.setupCanvas, resizeCanvas = api.resizeCanvas;
    var F = { esc: api.esc || esc, num: api.num || num, fmt: api.fmt || fmt };

  var MODES = ["refraction", "tir", "lens"];
    var def = {
      title: typeof spec.title === "string" ? spec.title : "几何光学",
      hint: typeof spec.hint === "string" ? spec.hint : "切换模式，调折射率/入射角或物距/焦距",
      mode: MODES.indexOf(String(spec.mode)) >= 0 ? String(spec.mode) : "refraction",
      n1: clamp(num(spec.n1, 1.5), 1.0, 1.6),
      n2: clamp(num(spec.n2, 1.0), 1.0, 1.6),
      theta1: clamp(num(spec.theta1, 45), 0, 89),
      u: clamp(num(spec.u, 30), 4, 60),
      f: clamp(num(spec.f, 10), 2, 20)
    };

    var box = shell(host, def.title, def.hint);
    var state = { mode: def.mode, n1: def.n1, n2: def.n2, theta1: def.theta1, u: def.u, f: def.f };

    var height = Math.max(220, Math.min(280, Math.round(window.innerHeight * 0.26)));
    var cv = setupCanvas ? setupCanvas(box, height) : (function () {
      var c = document.createElement("canvas"); c.className = "wcanvas"; box.appendChild(c);
      return { canvas: c, ctx: c.getContext("2d"), w: 560, h: height };
    })();

    var readout = document.createElement("div"); readout.className = "wreadout"; box.appendChild(readout);
    var row = document.createElement("div"); row.className = "wrow"; box.appendChild(row);

    // 模式切换
    var modeLab = document.createElement("label");
    modeLab.textContent = "模式 ";
    var modeSel = document.createElement("select");
    [["refraction", "折射界面"], ["tir", "全反射"], ["lens", "凸透镜成像"]].forEach(function (o) {
      var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; modeSel.appendChild(op);
    });
    modeSel.value = state.mode;
    modeLab.appendChild(modeSel); row.appendChild(modeLab);

    function makeSlider(label, min, max, step, value, cb) {
      var lab = document.createElement("label");
      var txt = document.createElement("span"); txt.textContent = label;
      var inp = document.createElement("input");
      inp.type = "range"; inp.min = String(min); inp.max = String(max); inp.step = String(step); inp.value = String(value);
      var out = document.createElement("b");
      lab.appendChild(txt); lab.appendChild(inp); lab.appendChild(out); row.appendChild(lab);
      inp.addEventListener("input", function () { cb(Number(inp.value)); });
      return { inp: inp, out: out, set: function (v) { inp.value = String(v); }, lab: lab };
    }
    var slN1 = makeSlider("n1=", 1.0, 1.6, 0.01, state.n1, function (v) { state.n1 = v; refresh(); });
    var slN2 = makeSlider("n2=", 1.0, 1.6, 0.01, state.n2, function (v) { state.n2 = v; refresh(); });
    var slA1 = makeSlider("θ1=", 0, 89, 1, state.theta1, function (v) { state.theta1 = v; refresh(); });
    var slU = makeSlider("u=", 4, 60, 1, state.u, function (v) { state.u = v; refresh(); });
    var slF = makeSlider("f=", 2, 20, 0.5, state.f, function (v) { state.f = v; refresh(); });

    var resetBtn = document.createElement("button"); resetBtn.className = "wreset"; resetBtn.textContent = "复位"; row.appendChild(resetBtn);

    var last = {};
    function solve() {
      var th1 = state.theta1 * Math.PI / 180;
      var s1 = Math.sin(th1);
      var tir = false, th2 = null, thC = null;
      if (state.n1 > state.n2) thC = Math.asin(clamp(state.n2 / state.n1, 0, 1));
      var ratio = state.n1 * s1 / state.n2;
      if (ratio > 1) { tir = true; } else { th2 = Math.asin(clamp(ratio, 0, 1)); }
      if (state.mode === "tir") tir = true; // 全反射模式：直接按反射绘制
      // 透镜
      var v = null, m = null, imageType = "—", upright = null;
      if (state.u > state.f) {
        v = 1 / (1 / state.f - 1 / state.u);
        m = -v / state.u;
        imageType = "实像"; upright = false;
      } else if (state.u < state.f) {
        v = 1 / (1 / state.f - 1 / state.u); // 负值
        m = -v / state.u;
        imageType = "虚像"; upright = true;
      } else {
        imageType = "不成像（平行光）"; upright = null;
      }
      last = { th1: th1, th2: th2, tir: tir, thC: thC, thetaC: thC == null ? null : deg(thC), v: v, m: m, imageType: imageType, upright: upright, ratio: ratio };
      return last;
    }

    function arrow(ctx, x0, y0, x1, y1, color) {
      ctx.strokeStyle = color; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      var ang = Math.atan2(y1 - y0, x1 - x0), ah = 8;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x1 - ah * Math.cos(ang - 0.35), y1 - ah * Math.sin(ang - 0.35));
      ctx.lineTo(x1 - ah * Math.cos(ang + 0.35), y1 - ah * Math.sin(ang + 0.35));
      ctx.closePath(); ctx.fill();
    }

    function drawInterface() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      var Oy = H / 2, Ox = W / 2;
      // 介质底色
      ctx.fillStyle = "rgba(47,107,255,.06)"; ctx.fillRect(0, 0, W, Oy);
      ctx.fillStyle = "rgba(224,122,47,.06)"; ctx.fillRect(0, Oy, W, H - Oy);
      ctx.strokeStyle = COLOR.ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(16, Oy); ctx.lineTo(W - 16, Oy); ctx.stroke();
      // 法线（虚线）
      ctx.strokeStyle = COLOR.gray; ctx.setLineDash([5, 4]); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(Ox, 16); ctx.lineTo(Ox, H - 16); ctx.stroke();
      ctx.setLineDash([]);
      ctx.font = "10.5px -apple-system, PingFang SC, sans-serif"; ctx.fillStyle = COLOR.gray;
      ctx.fillText("n1=" + fmt(state.n1, 2), 20, 28);
      ctx.fillText("n2=" + fmt(state.n2, 2), 20, H - 14);

      var L = 120;
      // 入射光（左上 → O）
      var di = { x: Math.sin(last.th1), y: Math.cos(last.th1) };
  arrow(ctx, Ox - di.x * L, Oy - di.y * L, Ox, Oy, COLOR.blue);
      if (last.tir) {
        // 反射光（右上）
        var drf = { x: Math.sin(last.th1), y: -Math.cos(last.th1) };
        arrow(ctx, Ox, Oy, Ox + drf.x * L, Oy + drf.y * L, COLOR.red);
        ctx.fillStyle = COLOR.red; ctx.textAlign = "left";
        ctx.fillText("全反射（反射角=入射角）", Ox + 16, Oy - 20);
      } else {
        var d2 = { x: Math.sin(last.th2), y: Math.cos(last.th2) };
        arrow(ctx, Ox, Oy, Ox + d2.x * L, Oy + d2.y * L, COLOR.green);
      }
      // 临界角标注
      if (last.thC != null) {
        ctx.fillStyle = COLOR.orange; ctx.textAlign = "left";
        ctx.fillText("临界角 θc=" + fmt(deg(last.thC), 1) + "°", Ox + 16, Oy + 30);
      }
    }

    function drawLens() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      var cy = H / 2, Lx = W / 2;
      // 主轴
      ctx.strokeStyle = COLOR.gray; ctx.lineWidth = 1.2; ctx.setLineDash([6, 5]);
      ctx.beginPath(); ctx.moveTo(20, cy); ctx.lineTo(W - 20, cy); ctx.stroke();
      ctx.setLineDash([]);
      // 焦距映射
      var fPx = 60;
      var fo = Lx - fPx, fi = Lx + fPx;
      ctx.fillStyle = COLOR.gray; ctx.font = "10px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
      ctx.fillText("F", fo, cy + 16); ctx.fillText("F", fi, cy + 16);
      // 透镜（双凸轮廓）
      ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(Lx, cy - 58);
      ctx.quadraticCurveTo(Lx + 14, cy, Lx, cy + 58);
      ctx.quadraticCurveTo(Lx - 14, cy, Lx, cy - 58);
      ctx.stroke();
      // 物距/像距映射（1 cm = 3 px，限制范围）
      var uPx = state.u * 3;
      var ho = 34;
      var objX = Lx - uPx;
      // 物箭头
      ctx.strokeStyle = COLOR.ink; ctx.fillStyle = COLOR.ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(objX, cy); ctx.lineTo(objX, cy - ho); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(objX, cy - ho); ctx.lineTo(objX - 5, cy - ho + 9); ctx.lineTo(objX + 5, cy - ho + 9); ctx.closePath(); ctx.fill();
      ctx.font = "10.5px -apple-system, PingFang SC, sans-serif"; ctx.textAlign = "center";
      ctx.fillText("物", objX, cy + 16);

      if (last.v != null && Math.abs(last.v) < 200) {
        var vPx = last.v * 3;
        var imgX = Lx + vPx;
        var hi = Math.abs(last.m) * ho;
        var down = last.m < 0;
        ctx.strokeStyle = last.upright ? COLOR.green : COLOR.red;
        ctx.fillStyle = last.upright ? COLOR.green : COLOR.red;
        ctx.lineWidth = 2;
        var yTop = down ? cy + hi : cy - hi;
        ctx.beginPath(); ctx.moveTo(imgX, cy); ctx.lineTo(imgX, yTop); ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(imgX, yTop); ctx.lineTo(imgX - 5, yTop + (down ? -9 : 9)); ctx.lineTo(imgX + 5, yTop + (down ? -9 : 9));
        ctx.closePath(); ctx.fill();
        ctx.fillText(last.upright ? "虚像" : "实像", imgX, cy + 16);
        // 过光心光线
        ctx.beginPath(); ctx.moveTo(objX, cy - ho); ctx.lineTo(imgX, yTop); ctx.strokeStyle = COLOR.blue; ctx.lineWidth = 1.2; ctx.stroke();
      } else {
        ctx.fillStyle = COLOR.gray; ctx.textAlign = "center";
        ctx.fillText("光线平行，不成像", Lx, cy + 40);
      }
    }

    function draw() {
      var ctx = cv.ctx, W = cv.w, H = cv.h;
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      if (state.mode === "lens") drawLens(); else drawInterface();
    }

    function updateReadout() {
      var parts = [];
      if (state.mode === "lens") {
        parts.push("<span>物距 u = <b>" + F.fmt(state.u, 1) + " cm</b></span>");
        parts.push("<span>焦距 f = <b>" + F.fmt(state.f, 1) + " cm</b></span>");
        if (last.v != null) parts.push("<span>像距 v = <b>" + F.fmt(last.v, 2) + " cm</b></span>");
        if (last.m != null) parts.push("<span>放大率 m = <b>" + F.fmt(last.m, 2) + "</b></span>");
        parts.push("<span>" + F.esc(last.imageType) + (last.upright === true ? " · 正立" : last.upright === false ? " · 倒立" : "") + "</span>");
      } else {
        parts.push("<span>θ1 = <b>" + F.fmt(state.theta1, 1) + "°</b></span>");
        parts.push("<span>n1 = <b>" + F.fmt(state.n1, 2) + "</b></span>");
        parts.push("<span>n2 = <b>" + F.fmt(state.n2, 2) + "</b></span>");
        if (last.th2 != null) parts.push("<span>θ2 = <b>" + F.fmt(deg(last.th2), 1) + "°</b></span>");
        if (last.thC != null) parts.push("<span>临界角 θc = <b>" + F.fmt(deg(last.thC), 1) + "°</b></span>");
        parts.push("<span>" + (last.tir ? '<b style="color:#e0556b">全反射</b>' : "未全反射") + "</span>");
      }
      readout.innerHTML = parts.join("");
      slN1.out.textContent = fmt(state.n1, 2); slN2.out.textContent = fmt(state.n2, 2);
      slA1.out.textContent = fmt(state.theta1, 1); slU.out.textContent = fmt(state.u, 1); slF.out.textContent = fmt(state.f, 1);
      var isLens = state.mode === "lens";
      slU.lab.style.display = slF.lab.style.display = isLens ? "" : "none";
      slN1.lab.style.display = slN2.lab.style.display = slA1.lab.style.display = isLens ? "none" : "";
    }

    function refresh() { solve(); updateReadout(); draw(); }

    function setMode(m) { if (MODES.indexOf(String(m)) >= 0) { state.mode = String(m); modeSel.value = state.mode; refresh(); } }
    function setN1(v) { state.n1 = clamp(num(v, state.n1), 1.0, 1.6); slN1.set(state.n1); refresh(); }
    function setN2(v) { state.n2 = clamp(num(v, state.n2), 1.0, 1.6); slN2.set(state.n2); refresh(); }
    function setAngle1(v) { state.theta1 = clamp(num(v, state.theta1), 0, 89); slA1.set(state.theta1); refresh(); }
    function setU(v) { state.u = clamp(num(v, state.u), 4, 60); slU.set(state.u); refresh(); }
    function setF(v) { state.f = clamp(num(v, state.f), 2, 20); slF.set(state.f); refresh(); }
    function reset() {
      state.mode = def.mode; state.n1 = def.n1; state.n2 = def.n2; state.theta1 = def.theta1; state.u = def.u; state.f = def.f;
      modeSel.value = state.mode;
      slN1.set(state.n1); slN2.set(state.n2); slA1.set(state.theta1); slU.set(state.u); slF.set(state.f);
      refresh();
    }

    modeSel.addEventListener("change", function () { setMode(modeSel.value); });
    resetBtn.addEventListener("click", reset);

    box.__optics_ray = {
      state: function () { return Object.assign({}, state); },
      readings: function () { return Object.assign({}, last); },
      setMode: setMode, setN1: setN1, setN2: setN2, setAngle1: setAngle1, setU: setU, setF: setF, reset: reset,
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
      window.SkydiveWidgets.register("optics_ray", createWidget);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", register);
  else register();
})();
