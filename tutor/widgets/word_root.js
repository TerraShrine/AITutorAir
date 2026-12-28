/* word_root: 英语词根词缀拆解互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("word_root", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略，缺省用内置常用词示例）：
 *   spec.title {string} 卡片标题
 *   spec.words {array} 拆解表：[{ word, parts:[{ t:片段, role:"前缀|词根|后缀", mean:含义 }], derivatives:[...] }]
 *
 * 交互：
 *   1. 顶部单词 chips 切换；拆解为前缀 / 词根 / 后缀彩色块，点击块显示含义
 *   2. 下方衍生词 chips 点选，读数显示当前衍生词
 *
 * 读数字段（测试钩子 box.__word_root）：
 *   word() 当前单词；part() 当前拆解块索引；derivatives() 衍生词列表；words() 单词总数；
 *   pickWord(i) / pickPart(i) / pickDerivative(i) 程序化选择。
 */
(function () {
  "use strict";

  var DEFAULT_WORDS = [
    { word: "unhappy", parts: [
      { t: "un-", role: "前缀", mean: "不、否定" },
      { t: "happy", role: "词根", mean: "快乐的" }
    ], derivatives: ["happiness", "happily", "unhappiness"] },
    { word: "reusable", parts: [
      { t: "re-", role: "前缀", mean: "再、重新" },
      { t: "use", role: "词根", mean: "用" },
      { t: "-able", role: "后缀", mean: "可……的" }
    ], derivatives: ["use", "useful", "useless"] },
    { word: "careless", parts: [
      { t: "care", role: "词根", mean: "关心、在意" },
      { t: "-less", role: "后缀", mean: "无、不、没有" }
    ], derivatives: ["careful", "care", "caring"] },
    { word: "impossible", parts: [
      { t: "im-", role: "前缀", mean: "不、否定" },
      { t: "possible", role: "词根", mean: "可能的" }
    ], derivatives: ["possible", "possibility", "possibly"] },
    { word: "television", parts: [
      { t: "tele-", role: "前缀", mean: "远、远距离" },
      { t: "vis", role: "词根", mean: "看" },
      { t: "-ion", role: "后缀", mean: "名词后缀" }
    ], derivatives: ["vision", "visible", "visit"] },
    { word: "biology", parts: [
      { t: "bio-", role: "前缀", mean: "生命、生物" },
      { t: "-logy", role: "后缀", mean: "……学科" }
    ], derivatives: ["biologist", "biography", "biosphere"] },
    { word: "disagree", parts: [
      { t: "dis-", role: "前缀", mean: "否定、相反" },
      { t: "agree", role: "词根", mean: "同意" }
    ], derivatives: ["agreement", "agree", "agreeable"] },
    { word: "kindness", parts: [
      { t: "kind", role: "词根", mean: "善良的" },
      { t: "-ness", role: "后缀", mean: "名词后缀，表性质" }
    ], derivatives: ["kind", "kindly", "kindness"] }
  ];

  var ROLE_COLOR = { "前缀": "#fde9b8", "词根": "#c9e7cf", "后缀": "#bcd9f5" };

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-wordroot")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-wordroot";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-flex{display:flex;flex-wrap:wrap;gap:6px;align-items:center}" +
      ".lw-part{border-radius:6px;padding:5px 9px;font-size:14px;cursor:pointer;display:inline-block}" +
      ".lw-deriv{display:inline-block;border:1px solid #dfe7f8;background:#fff;border-radius:10px;padding:2px 10px;font-size:12.5px;color:#25406f;cursor:pointer}" +
      ".lw-deriv.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var words = (spec.words && spec.words.length ? spec.words : DEFAULT_WORDS);
    var state = { word: 0, part: -1, deriv: -1 };

    var box = api.shell(host, spec.title || "词根词缀拆解", "点单词看拆解，点色块看含义");

    var wordRow = document.createElement("div");
    wordRow.className = "lw-chips";
    box.appendChild(wordRow);

    var panel = document.createElement("div");
    panel.className = "lw-panel";
    box.appendChild(panel);

    var partsRow = document.createElement("div");
    partsRow.className = "lw-flex";
    panel.appendChild(partsRow);

    var meanEl = document.createElement("div");
    meanEl.style.marginTop = "6px";
    meanEl.style.fontSize = "12.5px";
    meanEl.style.color = "#3a4f78";
    panel.appendChild(meanEl);

    var derivRow = document.createElement("div");
    derivRow.className = "lw-flex";
    derivRow.style.marginTop = "6px";
    panel.appendChild(derivRow);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function current() { return words[state.word] || null; }

    function renderWords() {
      wordRow.innerHTML = "";
      words.forEach(function (w, i) {
        var c = document.createElement("button");
        c.className = "lw-chip" + (i === state.word ? " active" : "");
        c.textContent = w.word;
        c.addEventListener("click", function () { pickWord(i); });
        wordRow.appendChild(c);
      });
    }

    function renderParts() {
      partsRow.innerHTML = "";
      var w = current();
      if (!w) return;
      (w.parts || []).forEach(function (p, i) {
        var el = document.createElement("span");
        el.className = "lw-part" + (i === state.part ? " active" : "");
        el.style.background = ROLE_COLOR[p.role] || "#eef2fa";
        el.style.outline = i === state.part ? "2px solid #2f6bff" : "none";
        el.textContent = p.t;
        el.addEventListener("click", function () { state.part = i; state.deriv = -1; renderParts(); renderDerivs(); renderReadout(); });
        partsRow.appendChild(el);
      });
      var part = (w.parts || [])[state.part];
      meanEl.innerHTML = part
        ? part.role + " <b style='color:#2f6bff'>" + api.esc(part.t) + "</b>：" + api.esc(part.mean)
        : "<span style='color:#7b8aa6'>点击色块查看前缀 / 词根 / 后缀含义</span>";
    }

    function renderDerivs() {
      derivRow.innerHTML = "";
      var w = current();
      if (!w) return;
      (w.derivatives || []).forEach(function (d, i) {
        var el = document.createElement("span");
        el.className = "lw-deriv" + (i === state.deriv ? " active" : "");
        el.textContent = d;
        el.addEventListener("click", function () { state.deriv = i; state.part = -1; renderParts(); renderDerivs(); renderReadout(); });
        derivRow.appendChild(el);
      });
    }

    function renderReadout() {
      var w = current();
      var part = w && w.parts ? w.parts[state.part] : null;
      var d = w && w.derivatives ? w.derivatives[state.deriv] : null;
      readout.innerHTML = w
        ? "<span>单词：<b>" + api.esc(w.word) + "</b></span>" +
          (part ? "<span>拆解：<b>" + api.esc(part.t) + "</b>（" + api.esc(part.role) + "）</span>" : "") +
          (d ? "<span>衍生词：<b>" + api.esc(d) + "</b></span>" : "")
        : "<span>尚未选择单词</span>";
    }

    function pickWord(i) {
      if (i < 0 || i >= words.length) return;
      state.word = i; state.part = -1; state.deriv = -1;
      renderWords(); renderParts(); renderDerivs(); renderReadout();
    }
    function pickPart(i) {
      var w = current();
      var n = w ? (w.parts || []).length : 0;
      if (i < 0 || i >= n) return;
      state.part = i; state.deriv = -1;
      renderParts(); renderDerivs(); renderReadout();
    }
    function pickDerivative(i) {
      var w = current();
      var n = w ? (w.derivatives || []).length : 0;
      if (i < 0 || i >= n) return;
      state.deriv = i; state.part = -1;
      renderParts(); renderDerivs(); renderReadout();
    }

    renderWords(); renderParts(); renderDerivs(); renderReadout();

    box.__word_root = {
      word: function () { var w = current(); return w ? w.word : null; },
      part: function () { var w = current(); var p = w && w.parts ? w.parts[state.part] : null; return p ? p.t : null; },
      derivatives: function () { var w = current(); return w ? (w.derivatives || []).slice() : []; },
      words: function () { return words.length; },
      pickWord: pickWord,
      pickPart: pickPart,
      pickDerivative: pickDerivative
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("word_root", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
