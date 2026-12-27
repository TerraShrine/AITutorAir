/* chemistry_lab: 化学实验台互动组件（纯 Canvas2D，离线无依赖）。
 * register("chemistry_lab", factory)；factory(spec, host, api) -> {resize, dispose}。
 * 测试钩子：box.__chem = {state, setPreset, addReagent, setVolume, heat, drop, reset, temp, ph, color}。
 */
(function () {
  "use strict";

  var PRESETS = ["neutralization", "cu_naoh", "fe_scn", "na_water", "conc_h2so4", "kmno4_o2", "free"];

  // free 台试剂架：id / 中文名 / 液体颜色
  var SHELF = [
    { id: "CuSO4",   cn: "硫酸铜",   color: "rgba(66,133,244,.55)" },
    { id: "NaOH",    cn: "氢氧化钠",  color: "rgba(255,255,255,.92)" },
    { id: "HCl",     cn: "盐酸",     color: "rgba(255,255,255,.92)" },
    { id: "FeCl3",   cn: "氯化铁",   color: "rgba(230,190,60,.55)" },
    { id: "FeSO4",   cn: "硫酸亚铁", color: "rgba(120,200,140,.5)" },
    { id: "KSCN",    cn: "硫氰化钾", color: "rgba(255,255,255,.92)" },
    { id: "Na2CO3",  cn: "碳酸钠",   color: "rgba(255,255,255,.92)" },
    { id: "Ca(OH)2", cn: "石灰水",   color: "rgba(255,255,255,.92)" },
    { id: "KMnO4",   cn: "高锰酸钾", color: "rgba(139,92,246,.55)" },
    { id: "酚酞",    cn: "酚酞试液", color: "rgba(255,255,255,.92)" },
    { id: "石蕊",    cn: "石蕊试液", color: "rgba(139,92,246,.4)" },
    { id: "浓硫酸",  cn: "浓硫酸",   color: "rgba(255,255,255,.92)" },
    { id: "水",      cn: "蒸馏水",   color: "rgba(255,255,255,.92)" },
    { id: "Na",      cn: "金属钠",   color: "rgba(190,195,205,.9)" },
    { id: "BaCl2",   cn: "氯化钡",   color: "rgba(255,255,255,.92)" },
    { id: "AgNO3",   cn: "硝酸银",   color: "rgba(255,255,255,.92)" }
  ];

  // free 台反应规则（双向匹配）
  var RULES = [
    { a: "CuSO4", b: "NaOH",  precip: "#3f8efc", pcn: "蓝色絮状沉淀 Cu(OH)2",
      msg: "CuSO4 + 2NaOH → Cu(OH)2↓ + Na2SO4：产生蓝色絮状沉淀" },
    { a: "FeCl3", b: "NaOH",  precip: "#7a4a21", pcn: "红褐色沉淀 Fe(OH)3",
      msg: "FeCl3 + 3NaOH → Fe(OH)3↓ + 3NaCl：产生红褐色沉淀" },
    { a: "FeCl3", b: "KSCN",  sol: "#b01e3c",
      msg: "FeCl3 + 3KSCN → Fe(SCN)3 + 3KCl：溶液变血红色" },
    { a: "FeSO4", b: "NaOH",  precip: "#e9e9e9", pcn: "白色沉淀（迅速变灰绿）",
      msg: "FeSO4 + 2NaOH → Fe(OH)2↓ + Na2SO4：白色沉淀，随后变灰绿色" },
    { a: "Na2CO3", b: "HCl",  bubbles: true,
      msg: "Na2CO3 + 2HCl → 2NaCl + H2O + CO2↑：产生气泡" },
    { a: "Na2CO3", b: "Ca(OH)2", precip: "#f2f2f2", pcn: "白色沉淀 CaCO3",
      msg: "Na2CO3 + Ca(OH)2 → CaCO3↓ + 2NaOH：产生白色沉淀" },
    { a: "AgNO3", b: "BaCl2", precip: "#f2f2f2", pcn: "白色沉淀 AgCl",
      msg: "2AgNO3 + BaCl2 → 2AgCl↓ + Ba(NO3)2：产生白色沉淀" },
    { a: "AgNO3", b: "NaCl",  precip: "#f2f2f2", pcn: "白色沉淀 AgCl",
      msg: "AgNO3 + NaCl → AgCl↓ + NaNO3：产生白色沉淀" },
    { a: "CuSO4", b: "BaCl2", precip: "#f2f2f2", pcn: "白色沉淀 BaSO4",
      msg: "CuSO4 + BaCl2 → BaSO4↓ + CuCl2：产生白色沉淀" },
    { a: "酚酞", b: "NaOH",    sol: "#f7a8c4",
      msg: "酚酞遇碱变红：溶液呈红色" },
    { a: "石蕊", b: "HCl",    sol: "#e0556b",
      msg: "石蕊遇酸变红" },
    { a: "石蕊", b: "NaOH",   sol: "#2f6bff",
      msg: "石蕊遇碱变蓝" },
    { a: "Na", b: "水",       sodium: true,
      msg: "钠投入水中：浮、熔、游、响、红（2Na + 2H2O → 2NaOH + H2↑）" },
    { a: "浓硫酸", b: "水",   heat: true,
      msg: "浓硫酸溶于水放出大量热：必须酸入水、沿器壁、缓慢倒、不断搅拌" }
  ];

  function shelfById(id) {
    for (var i = 0; i < SHELF.length; i++) if (SHELF[i].id === id) return SHELF[i];
    return null;
  }

  function phFor(V) {
    if (Math.abs(V - 20) < 1e-6) return 7;
    if (V < 20) {
      var h = 0.1 * (20 - V) / (20 + V);
      return -Math.log10(Math.max(h, 1e-12));
    }
    var oh = 0.1 * (V - 20) / (20 + V);
    return 14 + Math.log10(Math.max(oh, 1e-12));
  }

  function colorState(V) {
    if (V < 19.0) return "无色";
    if (V <= 20.5) return "浅粉红";
    return "红色";
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    var title = spec.title || "化学实验台";
    var preset = PRESETS.indexOf(spec.preset) >= 0 ? spec.preset : "free";
    var note = spec.note || "";

    var hintMap = {
      neutralization: "滴加 NaOH 滴定 HCl，观察 pH 与颜色突变",
      cu_naoh: "向 CuSO4 溶液中滴加 NaOH，再加热沉淀",
      fe_scn: "向 FeCl3 溶液中滴加 KSCN",
      na_water: "把钠块投入滴有酚酞的水中",
      conc_h2so4: "浓硫酸稀释：注意酸入水",
      kmno4_o2: "加热高锰酸钾，排水法收集氧气",
      free: "点击右侧试剂瓶，把试剂加入烧杯"
    };
    var box = api.shell(host, title, hintMap[preset] || "");
    var height = Math.max(210, Math.min(300, Math.round(window.innerHeight * 0.26)));
    var cv = api.setupCanvas(box, height);
    var ctx = cv.ctx, W = cv.w, H = cv.h;

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);
    var rowEl = document.createElement("div");
    rowEl.className = "wrow";
    box.appendChild(rowEl);

    // ---------- 状态 ----------
    var S = null;
    var particles = { precip: [], bubbles: [], steam: [], splash: [] };
    var raf = null;
    var timer = null;
    var continuous = false;
    var holding = false, lastT = 0;

    function freshState(p) {
      var st = {
        preset: p,
        volume: 0,
        temp: 20,
        tempTarget: 20,
        sol: null,            // 溶液颜色 rgba
        solName: "",
        precip: null,         // {color, name, amount}
        bubbles: 0,
        heated: false,
        lampOn: false,
        collected: false,
        sodium: null,
        splash: false,
        warning: "",
        msg: "",
        added: [],
        acidAdded: false
      };
      if (p === "neutralization") {
        st.sol = "rgba(255,255,255,.85)";
        st.solName = "20.00 mL 0.100 mol/L HCl + 2 滴酚酞";
        st.msg = "滴定管装 0.100 mol/L NaOH；锥形瓶中为 HCl 溶液，初始无色。";
      } else if (p === "cu_naoh") {
        st.sol = "rgba(66,133,244,.35)";
        st.solName = "CuSO4 溶液";
        st.msg = "向蓝色 CuSO4 溶液中滴加 NaOH 溶液。";
      } else if (p === "fe_scn") {
        st.sol = "rgba(230,190,60,.30)";
        st.solName = "FeCl3 溶液";
        st.msg = "向黄色 FeCl3 溶液中滴加 KSCN 溶液。";
      } else if (p === "na_water") {
        st.sol = "rgba(255,255,255,.85)";
        st.solName = "滴有酚酞的水";
        st.msg = "点击「投入钠」，观察钠在水中的现象。";
      } else if (p === "conc_h2so4") {
        st.sol = "rgba(255,255,255,.85)";
        st.solName = "水";
        st.msg = "烧杯中盛水与温度计；浓硫酸稀释必须酸入水。";
      } else if (p === "kmno4_o2") {
        st.solName = "KMnO4 固体";
        st.msg = "加热高锰酸钾，用排水法收集氧气。";
      } else {
        st.sol = "rgba(255,255,255,.85)";
        st.solName = "蒸馏水";
        st.msg = "从试剂架选择试剂加入烧杯，观察现象。";
      }
      return st;
    }

    function clearParticles() {
      particles.precip = []; particles.bubbles = [];
      particles.steam = []; particles.splash = [];
    }

    function msg(text) { S.msg = text; updateReadout(); }

    function updateReadout() {
      var parts = [];
      if (S.preset === "neutralization") {
        parts.push("<span>已加 NaOH：<b>" + api.fmt(S.volume, 2) + " mL</b></span>");
        parts.push("<span>pH：<b>" + api.fmt(phFor(S.volume), 2) + "</b></span>");
        parts.push("<span>颜色：<b>" + api.esc(colorState(S.volume)) + "</b></span>");
      } else {
        parts.push("<span>温度：<b>" + api.fmt(S.temp, 1) + " ℃</b></span>");
        if (S.precip) parts.push("<span>沉淀：<b>" + api.esc(S.precip.name) + "</b></span>");
        if (S.bubbles > 0) parts.push("<span>气泡：<b>有</b></span>");
      }
      if (S.warning) parts.push("<span style='color:#e0556b'><b>" + api.esc(S.warning) + "</b></span>");
      parts.push("<span>" + api.esc(S.msg) + "</span>");
      readout.innerHTML = parts.join("");
    }

    // ---------- 容器内腔（像素坐标） ----------
    function vesselRect() {
      var bottom = H - 34;
      var cx = W * 0.3, bw = 120, bh = H - 80, level = 0.6;
      if (S.preset === "cu_naoh") { bw = 110; level = 0.55; }
      else if (S.preset === "neutralization") { cx = W * 0.22; bw = 90; level = 0.5; }
      else if (S.preset === "fe_scn") { cx = W * 0.5; bw = 34; level = 0.5; }
      else if (S.preset === "kmno4_o2") { cx = W * 0.68; bw = 70; level = S.collected ? 0.35 : 0.9; }
      var top = bottom - 6 - bh * level;
      return { x0: cx - bw / 2 + 8, x1: cx + bw / 2 - 8, top: top, bottom: bottom - 6,
               cx: cx, bottomY: bottom };
    }

    // ---------- 粒子生成（像素坐标，约束在容器内腔） ----------
    function spawnPrecip(color, n) {
      var v = vesselRect();
      for (var i = 0; i < n; i++) {
        particles.precip.push({
          x: v.x0 + Math.random() * (v.x1 - v.x0),
          y: v.top + Math.random() * ((v.bottom - v.top) * 0.35),
          vy: 0.5 + Math.random() * 0.6, color: color, r: 1.6 + Math.random() * 1.6
        });
      }
    }
    function spawnBubbles(n) {
      var v = vesselRect();
      for (var i = 0; i < n; i++) {
        particles.bubbles.push({
          x: v.x0 + Math.random() * (v.x1 - v.x0),
          y: v.bottom - 4 - Math.random() * ((v.bottom - v.top) * 0.3),
          vy: 1.1 + Math.random() * 0.9, r: 1.5 + Math.random() * 2, a: 1
        });
      }
    }
    function spawnSteam(n) {
      var v = vesselRect();
      for (var i = 0; i < n; i++) {
        particles.steam.push({
          x: v.x0 + Math.random() * (v.x1 - v.x0),
          y: v.top - 2,
          vy: 0.7 + Math.random() * 0.6, r: 3 + Math.random() * 4, a: 0.5
        });
      }
    }
    function spawnSplash() {
      var v = vesselRect();
      for (var i = 0; i < 18; i++) {
        particles.splash.push({
          x: v.cx, y: v.top, vx: (Math.random() - 0.5) * 1.4, vy: -1.0 - Math.random() * 1.0,
          color: "#e0556b", r: 2 + Math.random() * 2, a: 1
        });
      }
    }

    // ---------- 反应效果 ----------
    function applyRule(rule) {
      if (rule.sol) S.sol = rule.sol;
      if (rule.precip) {
        S.precip = { color: rule.precip, name: rule.pcn, amount: 1 };
        spawnPrecip(rule.precip, 26);
      }
      if (rule.bubbles) { S.bubbles = 1; spawnBubbles(16); }
      if (rule.sodium) {
        var v0 = vesselRect();
        S.sodium = { x: v0.cx, y: v0.top + 10, vx: 1.2, vy: 0, r: 7, life: 1 };
        S.sol = "rgba(247,168,196,.35)";
        spawnBubbles(14);
      }
      if (rule.heat) {
        S.tempTarget = 75; S.temp = 75;
        S.warning = "浓硫酸溶于水放热！必须酸入水、沿器壁、缓慢倒、不断搅拌";
        spawnSteam(20);
      }
      msg(rule.msg);
    }

    function matchRule(x, y) {
      for (var i = 0; i < RULES.length; i++) {
        var r = RULES[i];
        if ((r.a === x && r.b === y) || (r.a === y && r.b === x)) return r;
      }
      return null;
    }

    // ---------- 操作 ----------
    function addReagent(name) {
      if (!name) return;
      var id = String(name);
      if (S.preset === "free") {
        if (S.added.indexOf(id) >= 0) { msg("该试剂已加入烧杯。"); return; }
        var rule = null;
        for (var i = 0; i < S.added.length; i++) {
          var r = matchRule(S.added[i], id);
          if (r) { rule = r; break; }
        }
        S.added.push(id);
        var shNow = shelfById(id);
        S.solName = S.added.length === 1 ? (shNow ? shNow.cn + "溶液" : "混合溶液") : "混合溶液";
        if (rule) applyRule(rule);
        else {
          var sh = shNow;
          if (sh && sh.color && id !== "水" && id !== "NaOH" && id !== "HCl" && id !== "KSCN" && id !== "Na2CO3" && id !== "Ca(OH)2" && id !== "BaCl2" && id !== "AgNO3" && id !== "浓硫酸") {
            S.sol = sh.color;
          }
          var neutral = (id === "NaOH" || id === "HCl");
          msg(neutral ? id + " 与烧杯中试剂发生中和，无明显外观现象。" : "加入 " + (sh ? sh.cn : id) + "：无明显现象。");
        }
        return;
      }
      if (S.preset === "conc_h2so4" && (id === "浓硫酸" || id === "加浓硫酸")) {
        S.acidAdded = true;
        S.tempTarget = 75; S.temp = 75;
        S.warning = "酸入水！沿器壁缓慢倒，不断搅拌；液体微翻、冒蒸汽。";
        spawnSteam(22);
        msg("浓硫酸沿器壁缓缓注入水中，温度升高到 " + api.fmt(S.temp, 0) + " ℃。");
        return;
      }
      if (S.preset === "cu_naoh" && id === "NaOH") {
        drop(); return;
      }
      if (S.preset === "fe_scn" && id === "KSCN") {
        drop(); return;
      }
      if (S.preset === "na_water" && (id === "Na" || id === "投入钠")) {
        drop(); return;
      }
    }

    function drop() {
      if (S.preset === "neutralization") {
        setVolume(Math.min(30, S.volume + 0.5));
      } else if (S.preset === "cu_naoh") {
        if (S.precip) { msg("蓝色絮状沉淀已生成，可点击「加热」观察变黑。"); return; }
        S.precip = { color: "#3f8efc", name: "蓝色絮状沉淀 Cu(OH)2", amount: 1 };
        spawnPrecip("#3f8efc", 26);
        msg("CuSO4 + 2NaOH → Cu(OH)2↓ + Na2SO4：产生蓝色絮状沉淀。");
      } else if (S.preset === "fe_scn") {
        S.sol = "#b01e3c";
        msg("FeCl3 + 3KSCN → Fe(SCN)3 + 3KCl：溶液变为血红色。");
      } else if (S.preset === "na_water") {
        if (S.sodium) { msg("钠已反应完毕，溶液变红。"); return; }
        var v0 = vesselRect();
        S.sodium = { x: v0.cx, y: v0.top + 10, vx: 1.2, vy: 0, r: 7, life: 1 };
        S.sol = "rgba(247,168,196,.35)";
        S.temp = 32;
        spawnBubbles(14);
        msg("浮、熔、游、响、红：钠熔成小球在水面游动，发出嘶响，溶液变红。");
      } else if (S.preset === "conc_h2so4") {
        addReagent("浓硫酸");
      }
    }

    function applyVolume(nv) {
      S.volume = nv;
      var cs = colorState(nv);
      if (cs === "无色") S.sol = "rgba(255,255,255,.85)";
      else if (cs === "浅粉红") S.sol = "rgba(247,168,196,.30)";
      else S.sol = "rgba(224,85,107,.40)";
      if (S._volSlider) S._volSlider.value = nv;
    }

    function setVolume(v) {
      var nv = Math.max(0, Math.min(30, Number(v) || 0));
      applyVolume(nv);
      msg("已滴加 " + api.fmt(nv, 2) + " mL NaOH，pH = " + api.fmt(phFor(nv), 2) + "，颜色：" + colorState(nv) + "。");
    }

    // 滴定管活塞（旋塞）命中区，仅 neutralization
    function stopcockRect() {
      var sx = W * 0.22, top = 14, len = H * 0.42;
      var sy = top + len + 4;
      return { x0: sx - 16, x1: sx + 16, y0: sy - 7, y1: sy + 7, cx: sx, cy: sy };
    }

    function heat(on) {
      if (S.preset === "cu_naoh") {
        if (!S.precip) { msg("先滴加 NaOH 生成蓝色沉淀，再加热。"); return; }
        S.heated = !!on;
        S.precip = { color: "#2b2b2b", name: "黑色沉淀 CuO", amount: 1 };
        spawnPrecip("#2b2b2b", 18);
        msg("Cu(OH)2 △ CuO + H2O：蓝色沉淀受热变为黑色 CuO。");
      } else if (S.preset === "kmno4_o2") {
        S.lampOn = !!on;
        if (S.lampOn) msg("酒精灯点燃，高锰酸钾受热分解，导管口冒出气泡。");
        else msg("酒精灯熄灭，反应停止。");
      } else if (S.preset === "conc_h2so4") {
        S.tempTarget = on ? 75 : 20; S.temp = on ? 75 : 20;
      }
    }

    function reset() {
      clearParticles();
      holding = false;
      var keepPreset = S.preset;
      S = freshState(keepPreset);
      updateReadout();
    }

    function setPreset(name) {
      if (PRESETS.indexOf(name) < 0) name = "free";
      clearParticles();
      holding = false;
      S = freshState(name);
      buildRow();
      updateReadout();
    }

    function temp() { return S.temp; }
    function ph() { return S.preset === "neutralization" ? phFor(S.volume) : null; }
    function color() { return S.preset === "neutralization" ? colorState(S.volume) : (S.sol || "无色"); }
    function state() {
      return {
        preset: S.preset, volume: S.volume, temp: S.temp,
        sol: S.sol, solName: S.solName,
        precip: S.precip ? { color: S.precip.color, name: S.precip.name, amount: S.precip.amount } : null,
        bubbles: S.bubbles, lampOn: S.lampOn, heated: S.heated,
        warning: S.warning, msg: S.msg, added: S.added.slice()
      };
    }

    // ---------- 按钮行 ----------
    function mkBtn(label, onClick) {
      var b = document.createElement("button");
      b.className = "wreset";
      b.textContent = label;
      b.addEventListener("click", onClick);
      return b;
    }

    function buildRow() {
      rowEl.innerHTML = "";
      if (S.preset === "neutralization") {
        rowEl.appendChild(mkBtn("滴一滴", function () { drop(); }));
        var contBtn = mkBtn("连续滴加", function () {
          continuous = !continuous;
          contBtn.textContent = continuous ? "停止" : "连续滴加";
          if (continuous) {
            timer = setInterval(function () {
              if (S.volume >= 30) { continuous = false; contBtn.textContent = "连续滴加"; clearInterval(timer); return; }
              drop();
            }, 130);
          } else if (timer) { clearInterval(timer); }
        });
        rowEl.appendChild(contBtn);
        var lab = document.createElement("label");
        lab.innerHTML = "体积 <input type='range' min='0' max='30' step='0.1' value='0'>";
        var inp = lab.querySelector("input");
        inp.addEventListener("input", function () { setVolume(Number(inp.value)); });
        rowEl.appendChild(lab);
        S._volSlider = inp;
      } else if (S.preset === "cu_naoh") {
        rowEl.appendChild(mkBtn("滴加 NaOH", function () { drop(); }));
        rowEl.appendChild(mkBtn("加热", function () { heat(true); }));
      } else if (S.preset === "fe_scn") {
        rowEl.appendChild(mkBtn("滴加 KSCN", function () { drop(); }));
      } else if (S.preset === "na_water") {
        rowEl.appendChild(mkBtn("投入钠", function () { drop(); }));
      } else if (S.preset === "conc_h2so4") {
        rowEl.appendChild(mkBtn("加浓硫酸（酸入水）", function () { addReagent("浓硫酸"); }));
        rowEl.appendChild(mkBtn("水入酸（错误操作）", function () {
          S.splash = true;
          S.warning = "液体飞溅！绝对不能把水倒入浓硫酸！必须酸入水。";
          spawnSplash();
          msg("错误操作：水入酸，局部暴沸飞溅！正确做法是酸入水。");
        }));
      } else if (S.preset === "kmno4_o2") {
        rowEl.appendChild(mkBtn(S.lampOn ? "熄灭酒精灯" : "点燃酒精灯", function () { heat(!S.lampOn); }));
        rowEl.appendChild(mkBtn("收集完毕", function () {
          S.collected = true; S.lampOn = false;
          msg("2KMnO4 △ K2MnO4 + MnO2 + O2↑：氧气已用排水法收集完毕。");
        }));
      }
      if (S.preset === "free") {
        // 试剂架 chips
        SHELF.forEach(function (r) {
          var c = document.createElement("button");
          c.className = "wreset";
          c.style.display = "inline-flex"; c.style.alignItems = "center"; c.style.gap = "5px";
          var dot = document.createElement("span");
          dot.style.width = "9px"; dot.style.height = "9px"; dot.style.borderRadius = "50%";
          dot.style.background = r.color === "rgba(255,255,255,.92)" ? "#dfe7f8" : r.color;
          dot.style.border = "1px solid #c9d6f2";
          c.appendChild(dot);
          c.appendChild(document.createTextNode(r.cn));
          c.addEventListener("click", function () { addReagent(r.id); });
          rowEl.appendChild(c);
        });
      }
      rowEl.appendChild(mkBtn("重置", function () { reset(); }));
    }

    // ---------- 绘制 ----------
    function outline(g, path) {
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6; g.stroke();
    }

    function drawBeaker(g, cx, bottom, w, h, sol, level, label) {
      var x = cx - w / 2, y = bottom - h;
      g.save();
      g.beginPath();
      g.moveTo(x, y); g.lineTo(x, bottom - 6); g.lineTo(x + w, bottom - 6); g.lineTo(x + w, y);
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6; g.stroke();
      // 液面
      if (sol && level > 0.02) {
        var lvl = Math.max(0.15, Math.min(0.85, level));
        var ly = bottom - 6 - h * lvl;
        g.fillStyle = sol;
        g.beginPath();
        g.moveTo(x + 1.5, ly); g.lineTo(x + 1.5, bottom - 7); g.lineTo(x + w - 1.5, bottom - 7); g.lineTo(x + w - 1.5, ly);
        g.closePath(); g.fill();
        g.strokeStyle = "rgba(90,107,140,.5)"; g.lineWidth = 1;
        g.beginPath(); g.moveTo(x + 2, ly); g.quadraticCurveTo(cx, ly - 4, x + w - 2, ly); g.stroke();
      }
      if (label) {
        g.fillStyle = "#6d7c96"; g.font = "10px -apple-system, PingFang SC, sans-serif";
        g.textAlign = "center"; g.fillText(label, cx, bottom + 14);
      }
      g.restore();
    }

    function drawFlask(g, cx, bottom, w, h, sol, level) {
      var topY = bottom - h;
      g.save();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.beginPath();
      g.moveTo(cx - 10, topY); g.lineTo(cx - 10, topY + h * 0.3);
      g.lineTo(cx - w / 2, bottom - 6); g.lineTo(cx + w / 2, bottom - 6); g.lineTo(cx + 10, topY + h * 0.3); g.lineTo(cx + 10, topY);
      g.stroke();
      if (sol && level > 0.02) {
        var lvl = Math.max(0.15, Math.min(0.8, level));
        var ly = bottom - 6 - h * lvl * 0.7;
        g.fillStyle = sol;
        g.beginPath();
        g.moveTo(cx - w / 2 + 3, bottom - 7); g.lineTo(cx + w / 2 - 3, bottom - 7);
        g.lineTo(cx + w * 0.18, ly); g.lineTo(cx - w * 0.18, ly);
        g.closePath(); g.fill();
      }
      g.restore();
    }

    function drawTube(g, cx, top, len, sol, level) {
      var w = 34, bottom = top + len;
      g.save();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.beginPath();
      g.moveTo(cx - w / 2, top); g.lineTo(cx - w / 2, bottom - 12);
      g.quadraticCurveTo(cx - w / 2, bottom, cx, bottom);
      g.quadraticCurveTo(cx + w / 2, bottom, cx + w / 2, bottom - 12);
      g.lineTo(cx + w / 2, top);
      g.stroke();
      if (sol && level > 0.02) {
        var lvl = Math.max(0.2, Math.min(0.8, level));
        var ly = bottom - 10 - len * lvl * 0.7;
        g.fillStyle = sol;
        g.beginPath();
        g.moveTo(cx - w / 2 + 2, ly); g.lineTo(cx - w / 2 + 2, bottom - 12);
        g.quadraticCurveTo(cx - w / 2 + 2, bottom - 2, cx, bottom - 2);
        g.quadraticCurveTo(cx + w / 2 - 2, bottom - 2, cx + w / 2 - 2, bottom - 12);
        g.lineTo(cx + w / 2 - 2, ly); g.closePath(); g.fill();
      }
      g.restore();
    }

    function drawBurette(g, cx, top, len, volRatio) {
      g.save();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.strokeRect(cx - 7, top, 14, len);
      // 刻度
      g.strokeStyle = "#9aa7bd"; g.lineWidth = 1;
      for (var i = 1; i < 10; i++) {
        var ty = top + len * i / 10;
        g.beginPath(); g.moveTo(cx - 7, ty); g.lineTo(cx - 2, ty); g.stroke();
      }
      // 剩余液体
      if (volRatio > 0.02) {
        g.fillStyle = "rgba(224,122,47,.35)";
        g.fillRect(cx - 5.5, top + 2, 11, len * volRatio - 4);
      }
      // 活塞
      g.fillStyle = "#5a6b8c";
      g.fillRect(cx - 12, top + len + 2, 24, 5);
      // 尖嘴
      g.beginPath();
      g.moveTo(cx - 4, top + len + 7); g.lineTo(cx + 4, top + len + 7); g.lineTo(cx, top + len + 18);
      g.closePath(); g.fill();
      g.restore();
    }

    function drawDropper(g, cx, top) {
      g.save();
      g.fillStyle = "#8b99b3";
      g.beginPath(); g.ellipse(cx, top + 6, 6, 8, 0, 0, Math.PI * 2); g.fill();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.beginPath(); g.moveTo(cx - 4, top + 12); g.lineTo(cx - 2, top + 40); g.lineTo(cx + 2, top + 40); g.lineTo(cx + 4, top + 12); g.stroke();
      g.restore();
    }

    function drawLamp(g, cx, bottom, on, t) {
      g.save();
      // 灯身
      g.fillStyle = "#eef3ff"; g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.beginPath(); g.ellipse(cx, bottom - 10, 22, 10, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillRect(cx - 5, bottom - 24, 10, 12);
      // 火焰
      if (on) {
        var flick = Math.sin(t / 120) * 2;
        g.fillStyle = "#e07a2f";
        g.beginPath();
        g.moveTo(cx, bottom - 26);
        g.quadraticCurveTo(cx - 9, bottom - 40 + flick, cx, bottom - 52 - flick);
        g.quadraticCurveTo(cx + 9, bottom - 40 + flick, cx, bottom - 26);
        g.closePath(); g.fill();
        g.fillStyle = "#fde9b8";
        g.beginPath();
        g.moveTo(cx, bottom - 27);
        g.quadraticCurveTo(cx - 4, bottom - 35, cx, bottom - 42);
        g.quadraticCurveTo(cx + 4, bottom - 35, cx, bottom - 27);
        g.closePath(); g.fill();
      }
      g.restore();
    }

    function drawThermo(g, x, top, len, temp) {
      g.save();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.4;
      g.strokeRect(x - 3, top, 6, len);
      g.beginPath(); g.arc(x, top + len + 4, 6, 0, Math.PI * 2); g.stroke();
      var ratio = Math.max(0, Math.min(1, (temp - 0) / 100));
      g.fillStyle = "#e0556b";
      g.fillRect(x - 1.5, top + len - len * ratio, 3, len * ratio);
      g.beginPath(); g.arc(x, top + len + 4, 4.5, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#6d7c96"; g.font = "10px -apple-system, PingFang SC, sans-serif";
      g.textAlign = "left"; g.fillText(api.fmt(temp, 0) + "℃", x + 10, top + 10);
      g.restore();
    }

    function drawGasBottle(g, cx, bottom, w, h, waterLevel) {
      // 倒置集气瓶，waterLevel 0..1（瓶内水位下降）
      g.save();
      g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
      g.strokeRect(cx - w / 2, bottom - h, w, h);
      g.beginPath(); g.moveTo(cx - 6, bottom); g.lineTo(cx + 6, bottom); g.stroke();
      if (waterLevel < 0.98) {
        var ly = bottom - h * waterLevel;
        g.fillStyle = "rgba(66,133,244,.25)";
        g.fillRect(cx - w / 2 + 1.5, ly, w - 3, bottom - ly - 1.5);
      }
      g.restore();
    }

    function drawParticles(g) {
      particles.precip.forEach(function (p) {
        g.fillStyle = p.color;
        g.beginPath(); g.arc(p.x, p.y, p.r, 0, Math.PI * 2); g.fill();
      });
      particles.bubbles.forEach(function (b) {
        g.strokeStyle = "rgba(66,133,244," + b.a + ")"; g.lineWidth = 1;
        g.beginPath(); g.arc(b.x, b.y, b.r, 0, Math.PI * 2); g.stroke();
      });
      particles.steam.forEach(function (s) {
        g.fillStyle = "rgba(160,175,200," + s.a + ")";
        g.beginPath(); g.arc(s.x, s.y, s.r, 0, Math.PI * 2); g.fill();
      });
      particles.splash.forEach(function (p) {
        g.fillStyle = p.color;
        g.beginPath(); g.arc(p.x, p.y, p.r, 0, Math.PI * 2); g.fill();
      });
    }

    function updateParticles(dt) {
      var v = vesselRect();
      particles.precip.forEach(function (p) {
        p.y += p.vy;
        if (p.y > v.bottom - 3) p.y = v.bottom - 3;
        if (p.x < v.x0 + 2) p.x = v.x0 + 2;
        if (p.x > v.x1 - 2) p.x = v.x1 - 2;
      });
      particles.bubbles.forEach(function (b) {
        b.y -= b.vy; b.a -= 0.01;
        if (b.x < v.x0 + 2) b.x = v.x0 + 2;
        if (b.x > v.x1 - 2) b.x = v.x1 - 2;
      });
      particles.bubbles = particles.bubbles.filter(function (b) { return b.y > v.top && b.a > 0; });
      particles.steam.forEach(function (s) { s.y -= s.vy; s.a -= 0.008; s.r += 0.04; });
      particles.steam = particles.steam.filter(function (s) { return s.a > 0 && s.y > 4; });
      particles.splash.forEach(function (p) {
        p.x += p.vx; p.y += p.vy; p.vy += 0.07; p.a -= 0.02;
      });
      particles.splash = particles.splash.filter(function (p) { return p.a > 0 && p.y < H; });
      // 钠游动（限制在烧杯液面范围内）
      if (S.sodium && S.sodium.life > 0) {
        var na = S.sodium;
        na.x += na.vx;
        if (na.x < v.x0 + 8 || na.x > v.x1 - 8) na.vx = -na.vx;
        na.x = Math.max(v.x0 + 8, Math.min(v.x1 - 8, na.x));
        na.y = v.top + (v.bottom - v.top) * 0.15;
        na.life -= 0.01;
        if (na.life <= 0) S.sodium = null;
      }
    }

    function drawChart(g) {
      // 右侧 pH–V 曲线
      var gx = W * 0.60, gy = 18, gw = W - gx - 12, gh = H - 56;
      g.save();
      g.strokeStyle = "#e6ecf8"; g.strokeRect(gx, gy, gw, gh);
      g.fillStyle = "#8b99b3"; g.font = "10px -apple-system, PingFang SC, sans-serif";
      g.textAlign = "left"; g.fillText("pH–V 曲线", gx + 4, gy + 12);
      // 轴：V 0..30, pH 0..14
      function X(v) { return gx + 6 + v / 30 * (gw - 12); }
      function Y(ph) { return gy + gh - 6 - ph / 14 * (gh - 16); }
      g.strokeStyle = "#c3ccdc"; g.lineWidth = 1;
      g.beginPath(); g.moveTo(gx + 6, Y(7)); g.lineTo(gx + gw - 6, Y(7)); g.stroke();
      g.strokeStyle = "#2f6bff"; g.lineWidth = 1.6; g.beginPath();
      for (var i = 0; i <= 60; i++) {
        var v = 30 * i / 60, ph = phFor(v);
        var px = X(v), py = Y(ph);
        if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
      }
      g.stroke();
      // 当前点
      g.fillStyle = "#e07a2f";
      g.beginPath(); g.arc(X(S.volume), Y(phFor(S.volume)), 4, 0, Math.PI * 2); g.fill();
      g.restore();
    }

    function draw(t) {
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var g = ctx;
      var cx = W * 0.3, bottom = H - 34;

      if (S.preset === "neutralization") {
        drawBurette(g, W * 0.22, 14, H * 0.42, 1 - S.volume / 30);
        drawFlask(g, W * 0.22, bottom, 90, H - 70, S.sol, 0.5);
        drawChart(g);
      } else if (S.preset === "cu_naoh") {
        drawDropper(g, cx, 14);
        drawBeaker(g, cx, bottom, 110, H - 80, S.sol, 0.55, S.solName);
        if (S.heated) drawLamp(g, cx, bottom + 4, true, t);
      } else if (S.preset === "fe_scn") {
        drawTube(g, cx, 26, H - 70, S.sol, 0.5);
      } else if (S.preset === "na_water") {
        drawBeaker(g, cx, bottom, 120, H - 80, S.sol, 0.6, S.solName);
        drawThermo(g, W * 0.62, 30, H - 90, S.temp);
        if (S.sodium) {
          g.fillStyle = "#c8cdd6";
          g.beginPath(); g.arc(S.sodium.x, S.sodium.y, S.sodium.r, 0, Math.PI * 2); g.fill();
        }
      } else if (S.preset === "conc_h2so4") {
        drawBeaker(g, cx, bottom, 120, H - 80, S.sol, 0.6, S.solName);
        drawThermo(g, W * 0.60, 30, H - 90, S.temp);
      } else if (S.preset === "kmno4_o2") {
        // 斜置试管
        g.save();
        g.translate(W * 0.28, H * 0.42); g.rotate(-0.28);
        g.strokeStyle = "#5a6b8c"; g.lineWidth = 1.6;
        g.strokeRect(-55, -14, 110, 28);
        g.fillStyle = S.lampOn ? "#5b3a86" : "#8b5cf6";
        g.fillRect(-52, -11, 44, 22);
        g.restore();
        // 棉花
        g.fillStyle = "#f2f2f2"; g.beginPath(); g.arc(W * 0.34, H * 0.36, 6, 0, Math.PI * 2); g.fill();
        drawLamp(g, W * 0.22, bottom, S.lampOn, t);
        // 导管
        g.strokeStyle = "#5a6b8c"; g.lineWidth = 2;
        g.beginPath(); g.moveTo(W * 0.34, H * 0.36); g.lineTo(W * 0.55, H * 0.36); g.lineTo(W * 0.55, H * 0.6); g.stroke();
        drawGasBottle(g, W * 0.68, bottom, 70, H - 90, S.collected ? 0.35 : 0.9);
        if (S.lampOn && !S.collected) spawnBubbles(1);
      } else {
        // free
        drawBeaker(g, cx, bottom, 120, H - 80, S.sol, 0.6, S.solName);
        drawThermo(g, W * 0.60, 30, H - 90, S.temp);
      }
      drawParticles(g);
    }

    function evPos(ev) {
      var r = cv.canvas.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * (W / r.width), y: (ev.clientY - r.top) * (H / r.height) };
    }

    function loop(t) {
      if (!lastT) lastT = t;
      var dt = Math.min(0.05, (t - lastT) / 1000); lastT = t;
      if (holding && S.preset === "neutralization" && S.volume < 30) {
        applyVolume(Math.min(30, S.volume + 0.6 * dt));
        updateReadout();
      }
      updateParticles();
      draw(t || 0);
      raf = requestAnimationFrame(loop);
    }

    cv.canvas.addEventListener("pointerdown", function (ev) {
      if (S.preset !== "neutralization") return;
      var p = evPos(ev), sc = stopcockRect();
      if (p.x >= sc.x0 && p.x <= sc.x1 && p.y >= sc.y0 && p.y <= sc.y1) {
        holding = true;
        try { cv.canvas.setPointerCapture(ev.pointerId); } catch (e) {}
        ev.preventDefault();
      }
    });
    function releaseHold() { holding = false; }
    cv.canvas.addEventListener("pointerup", releaseHold);
    cv.canvas.addEventListener("pointercancel", releaseHold);
    cv.canvas.addEventListener("pointermove", function (ev) {
      if (S.preset !== "neutralization") return;
      var p = evPos(ev), sc = stopcockRect();
      cv.canvas.style.cursor = (p.x >= sc.x0 && p.x <= sc.x1 && p.y >= sc.y0 && p.y <= sc.y1) ? "pointer" : "default";
    });

    function resize() {
      var r = api.resizeCanvas(cv.canvas, Math.max(210, Math.min(300, Math.round(window.innerHeight * 0.26))));
      cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; W = r.w; H = r.h;
      draw(performance.now());
    }

    S = freshState(preset);
    buildRow();
    updateReadout();
    raf = requestAnimationFrame(loop);

    box.__chem = {
      state: state,
      setPreset: setPreset,
      addReagent: addReagent,
      setVolume: setVolume,
      heat: heat,
      drop: drop,
      reset: reset,
      temp: temp,
      ph: ph,
      color: color,
      hold: function (b) { holding = !!b; },
      stopcock: stopcockRect
    };

    return {
      resize: resize,
      dispose: function () {
        if (raf) cancelAnimationFrame(raf);
        if (timer) clearInterval(timer);
        raf = null; timer = null;
      }
    };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("chemistry_lab", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
