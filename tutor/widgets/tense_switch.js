/* tense_switch: 英语时态 / 句型对照互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("tense_switch", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略）：
 *   spec.title    {string} 卡片标题
 *   spec.verb     {string} 示例动词（仅展示用，内置例句表不随之变形，保证语法准确）
 *   spec.subject  {string} 示例主语（同上，展示用）
 *   spec.examples {array} 覆盖例句表：[{ id, label, parts:[{k:角色, t:片段}], sentence, markers:[...], timeline:"past|now|future|recent" }]
 *
 * 交互：
 *   1. 顶部时态 chips 切换；例句按角色分块着色（主语 / 助动词 / 动词 / 状语）
 *   2. 点击任意着色块 → 读数显示该块语法角色；时间轴指示点随时态移动
 *
 * 读数字段（测试钩子 box.__tense_switch）：
 *   tense() 当前时态 id；sentence() 当前例句；parts() 分块；markers() 时间标志词；
 *   partRole(i) 第 i 块角色；pick(i) 程序化切换时态。
 */
(function () {
  "use strict";

  var DEFAULT_EXAMPLES = [
    { id: "simple_present", label: "一般现在", timeline: "now", markers: ["every day"],
      parts: [{ k: "主语", t: "I" }, { k: "动词", t: "write" }, { k: "状语", t: "a letter every day" }],
      sentence: "I write a letter every day." },
    { id: "simple_past", label: "一般过去", timeline: "past", markers: ["yesterday"],
      parts: [{ k: "主语", t: "I" }, { k: "动词", t: "wrote" }, { k: "状语", t: "a letter yesterday" }],
      sentence: "I wrote a letter yesterday." },
    { id: "simple_future", label: "一般将来", timeline: "future", markers: ["tomorrow"],
      parts: [{ k: "主语", t: "I" }, { k: "助动词", t: "will" }, { k: "动词", t: "write" }, { k: "状语", t: "a letter tomorrow" }],
      sentence: "I will write a letter tomorrow." },
    { id: "present_continuous", label: "现在进行", timeline: "now", markers: ["now"],
      parts: [{ k: "主语", t: "I" }, { k: "助动词", t: "am" }, { k: "动词", t: "writing" }, { k: "状语", t: "a letter now" }],
      sentence: "I am writing a letter now." },
    { id: "present_perfect", label: "现在完成", timeline: "recent", markers: ["already"],
      parts: [{ k: "主语", t: "I" }, { k: "助动词", t: "have" }, { k: "动词", t: "written" }, { k: "状语", t: "a letter already" }],
      sentence: "I have written a letter already." },
    { id: "passive", label: "一般现在被动", timeline: "now", markers: ["every week"],
      parts: [{ k: "主语", t: "A letter" }, { k: "助动词", t: "is" }, { k: "动词", t: "written" }, { k: "状语", t: "by me every week" }],
      sentence: "The letter is written by me every week." }
  ];

  var ROLE_COLOR = { "主语": "#bcd9f5", "助动词": "#fde9b8", "动词": "#c9e7cf", "状语": "#f5cfe0" };
  var TL_ORDER = ["past", "now", "future"];
  var TL_LABEL = { past: "过去", now: "现在", future: "将来" };

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-tense")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-tense";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-flex{display:flex;flex-wrap:wrap;gap:4px;align-items:center}" +
      ".lw-part{border-radius:6px;padding:2px 7px;cursor:pointer;font-size:13px}" +
      ".lw-tl{display:flex;align-items:center;gap:8px;margin-top:8px}" +
      ".lw-tl-dot{width:11px;height:11px;border-radius:50%;background:#c9d6f2;display:inline-block}" +
      ".lw-tl-dot.active{background:#2f6bff;transform:scale(1.3)}" +
      ".lw-tl-line{flex:1;height:2px;background:#e6ecf8}" +
      ".lw-tl-label{font-size:11.5px;color:#7b8aa6}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var examples = (spec.examples && spec.examples.length ? spec.examples : DEFAULT_EXAMPLES);
    var state = { idx: 0, part: -1 };

    var box = api.shell(host, spec.title || "英语时态对照 · 同句变形", "切时态看例句着色与时间轴");

    var chipsRow = document.createElement("div");
    chipsRow.className = "lw-chips";
    box.appendChild(chipsRow);

    var panel = document.createElement("div");
    panel.className = "lw-panel";
    box.appendChild(panel);

    var sentenceEl = document.createElement("div");
    sentenceEl.className = "lw-flex";
    sentenceEl.style.marginTop = "4px";
    panel.appendChild(sentenceEl);

    var markersEl = document.createElement("div");
    markersEl.style.marginTop = "6px";
    markersEl.style.fontSize = "12px";
    markersEl.style.color = "#4b5d7d";
    panel.appendChild(markersEl);

    var timeline = document.createElement("div");
    timeline.className = "lw-tl";
    panel.appendChild(timeline);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function current() { return examples[state.idx] || null; }

    function renderChips() {
      chipsRow.innerHTML = "";
      examples.forEach(function (ex, i) {
        var c = document.createElement("button");
        c.className = "lw-chip" + (i === state.idx ? " active" : "");
        c.textContent = ex.label;
        c.addEventListener("click", function () { pick(i); });
        chipsRow.appendChild(c);
      });
    }

    function renderSentence() {
      sentenceEl.innerHTML = "";
      var ex = current();
      if (!ex) return;
      (ex.parts || []).forEach(function (p, i) {
        var el = document.createElement("span");
        el.className = "lw-part" + (i === state.part ? " active" : "");
        el.style.background = ROLE_COLOR[p.k] || "#eef2fa";
        el.style.outline = i === state.part ? "2px solid #2f6bff" : "none";
        el.textContent = p.t;
        el.addEventListener("click", function () { state.part = i; renderSentence(); renderReadout(); });
        sentenceEl.appendChild(el);
        if (i < (ex.parts || []).length - 1) sentenceEl.appendChild(document.createTextNode(" "));
      });
      markersEl.innerHTML = "时间标志词：" + (ex.markers || []).map(function (m) {
        return "<b style='color:#2f6bff'>" + api.esc(m) + "</b>";
      }).join("、");
    }

    function renderTimeline() {
      timeline.innerHTML = "";
      var ex = current();
      var tl = ex ? ex.timeline : "now";
      var active = tl === "recent" ? "now" : tl;
      TL_ORDER.forEach(function (key, i) {
        var dot = document.createElement("span");
        dot.className = "lw-tl-dot" + (key === active ? " active" : "");
        timeline.appendChild(dot);
        var lab = document.createElement("span");
        lab.className = "lw-tl-label";
        lab.textContent = TL_LABEL[key];
        timeline.appendChild(lab);
        if (i < TL_ORDER.length - 1) {
          var line = document.createElement("span");
          line.className = "lw-tl-line";
          timeline.appendChild(line);
        }
      });
    }

    function renderReadout() {
      var ex = current();
      var part = ex && ex.parts ? ex.parts[state.part] : null;
      readout.innerHTML = ex
        ? "<span>时态：<b>" + api.esc(ex.label) + "</b> · 例句：<b>" + api.esc(ex.sentence) + "</b></span>" +
          (part ? "<span>当前块：<b>" + api.esc(part.k) + "</b></span>" : "")
        : "<span>尚未选择时态</span>";
    }

    function pick(i) {
      if (i < 0 || i >= examples.length) return;
      state.idx = i; state.part = -1;
      renderChips(); renderSentence(); renderTimeline(); renderReadout();
    }

    renderChips(); renderSentence(); renderTimeline(); renderReadout();

    box.__tense_switch = {
      tense: function () { var ex = current(); return ex ? ex.id : null; },
      sentence: function () { var ex = current(); return ex ? ex.sentence : null; },
      parts: function () { var ex = current(); return ex ? (ex.parts || []).map(function (p) { return { k: p.k, t: p.t }; }) : []; },
      markers: function () { var ex = current(); return ex ? (ex.markers || []).slice() : []; },
      partRole: function (i) { var ex = current(); var p = ex && ex.parts ? ex.parts[i] : null; return p ? p.k : null; },
      pick: pick
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("tense_switch", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
