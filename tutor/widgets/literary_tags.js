/* literary_tags: 现代文 / 诗词赏析标签互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("literary_tags", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略，缺省用内置绝句赏析示例）：
 *   spec.title    {string} 卡片标题
 *   spec.segments {array} 句段：[{ id, text }]
 *   spec.tags     {array} 赏析标签：[{ id, label, segments:[segmentId...], explain }]
 *
 * 交互：
 *   1. 点击标签 → 高亮对应句段并显示赏析解释
 *   2. 点击句段 → 高亮与其相关的标签
 *
 * 读数字段（测试钩子 box.__literary_tags）：
 *   tag() 当前标签 id；segment() 当前句段 id；tagCount() / segmentCount()；
 *   pickTag(i) / pickSegment(i) 程序化选择。
 */
(function () {
  "use strict";

  var DEFAULT_SEGMENTS = [
    { id: "s1", text: "床前明月光" },
    { id: "s2", text: "疑是地上霜" },
    { id: "s3", text: "举头望明月" },
    { id: "s4", text: "低头思故乡" }
  ];
  var DEFAULT_TAGS = [
    { id: "moon", label: "意象·月", segments: ["s1", "s3"], explain: "明月是古典诗词中思乡的典型意象；清冷月光常唤起羁旅孤栖之感。" },
    { id: "frost", label: "意象·霜", segments: ["s2"], explain: "“霜”既写月光洁白，又衬出心境的清冷孤寂。" },
    { id: "home", label: "情感·思乡", segments: ["s3", "s4"], explain: "抬头望月与低头思乡动作对照，直抒客居他乡的怀乡之情。" }
  ];

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-literary")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-literary";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-segrow{display:flex;flex-wrap:wrap;gap:6px;align-items:center}" +
      ".lw-seg{display:inline-block;background:#fff;border:1px solid #dfe7f8;border-radius:8px;padding:6px 10px;font-size:13px;cursor:pointer;color:#1d1d1f}" +
      ".lw-seg.active{background:#eef4ff;border-color:#2f6bff;color:#1c2c55;font-weight:600}" +
      ".lw-tag{display:inline-block;border-radius:10px;background:#f1f4fb;color:#25406f;font-size:12px;padding:2px 10px;margin:2px 4px 2px 0;cursor:pointer}" +
      ".lw-tag.active{background:#2f6bff;color:#fff}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var segments = (spec.segments && spec.segments.length ? spec.segments : DEFAULT_SEGMENTS);
    var tags = (spec.tags && spec.tags.length ? spec.tags : DEFAULT_TAGS);
    var state = { tag: -1, segment: -1 };

    var box = api.shell(host, spec.title || "句段赏析 · 标签标注", "点标签看句段，点句段看相关标签");

    var segRow = document.createElement("div");
    segRow.className = "lw-panel lw-segrow";
    box.appendChild(segRow);

    var tagRow = document.createElement("div");
    tagRow.className = "lw-chips";
    tagRow.style.marginTop = "6px";
    box.appendChild(tagRow);

    var explain = document.createElement("div");
    explain.className = "lw-panel";
    explain.style.marginTop = "6px";
    box.appendChild(explain);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function segById(id) { for (var i = 0; i < segments.length; i++) if (segments[i].id === id) return segments[i]; return null; }
    function tagSegSet(i) { var t = tags[i] || null; return t ? (t.segments || []) : []; }

    function renderSegs() {
      segRow.innerHTML = "";
      segments.forEach(function (s, i) {
        var el = document.createElement("span");
        el.className = "lw-seg" + (i === state.segment ? " active" : "");
        el.textContent = s.text;
        el.addEventListener("click", function () { pickSegment(i); });
        segRow.appendChild(el);
      });
    }

    function renderTags() {
      tagRow.innerHTML = "";
      tags.forEach(function (t, i) {
        var el = document.createElement("span");
        el.className = "lw-tag" + (i === state.tag ? " active" : "");
        el.textContent = t.label;
        el.addEventListener("click", function () { pickTag(i); });
        tagRow.appendChild(el);
      });
    }

    function renderExplain() {
      explain.innerHTML = "";
      var t = tags[state.tag];
      if (t) {
        var h = document.createElement("div");
        h.style.fontWeight = "700";
        h.style.color = "#1c2c55";
        h.textContent = t.label;
        explain.appendChild(h);
        var d = document.createElement("div");
        d.style.fontSize = "12.5px";
        d.style.color = "#3a4f78";
        d.style.marginTop = "3px";
        d.textContent = t.explain;
        explain.appendChild(d);
      } else {
        explain.innerHTML = "<span style='font-size:12.5px;color:#7b8aa6'>点击上方标签查看赏析解释</span>";
      }
    }

    function renderReadout() {
      var t = tags[state.tag];
      var s = segments[state.segment];
      readout.innerHTML =
        (t ? "<span>标签：<b>" + api.esc(t.label) + "</b></span>" : "") +
        (s ? "<span>句段：<b>" + api.esc(s.text) + "</b></span>" : "") ||
        "<span>尚未选择标签或句段</span>";
    }

    function pickTag(i) {
      if (i < 0 || i >= tags.length) return;
      state.tag = i; state.segment = -1;
      var ss = tagSegSet(i);
      if (ss.length) {
        for (var k = 0; k < segments.length; k++) {
          if (segments[k].id === ss[0]) { state.segment = k; break; }
        }
      }
      renderSegs(); renderTags(); renderExplain(); renderReadout();
    }
    function pickSegment(i) {
      if (i < 0 || i >= segments.length) return;
      state.segment = i; state.tag = -1;
      var id = segments[i].id;
      for (var k = 0; k < tags.length; k++) {
        if ((tags[k].segments || []).indexOf(id) >= 0) { state.tag = k; break; }
      }
      renderSegs(); renderTags(); renderExplain(); renderReadout();
    }

    renderSegs(); renderTags(); renderExplain(); renderReadout();

    box.__literary_tags = {
      tag: function () { var t = tags[state.tag]; return t ? t.id : null; },
      segment: function () { var s = segments[state.segment]; return s ? s.id : null; },
      tagCount: function () { return tags.length; },
      segmentCount: function () { return segments.length; },
      pickTag: pickTag,
      pickSegment: pickSegment
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("literary_tags", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
