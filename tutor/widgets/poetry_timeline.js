/* poetry_timeline: 诗词时间线 / 意象标签互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("poetry_timeline", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略，缺省用内置安全示例）：
 *   spec.title   {string} 卡片标题
 *   spec.eras    {array} 朝代时间线，每项 { id, name, works:[{ title, author, line, images:[...], mood }] }
 *
 * 交互：
 *   1. 点击顶部朝代 chips → 切换该朝代的篇目卡片
 *   2. 点击篇目卡片 → 右侧显示名句、意象标签与情感关键词；点击意象标签可高亮
 *
 * 读数字段（测试钩子 box.__poetry_timeline）：
 *   era() 当前朝代 id；work() 当前篇目索引；images() 当前篇目意象；mood() 情感关键词；
 *   pickEra(i) / pickWork(i) 程序化选择；eras() / works() 数量。
 */
(function () {
  "use strict";

  var DEFAULT_ERAS = [
    { id: "xianqin", name: "先秦", works: [
      { title: "蒹葭", author: "《诗经·秦风》", line: "蒹葭苍苍，白露为霜。所谓伊人，在水一方。", images: ["蒹葭", "白露", "水"], mood: "思念与追寻" }
    ]},
    { id: "tang", name: "唐", works: [
      { title: "静夜思", author: "李白", line: "床前明月光，疑是地上霜。举头望明月，低头思故乡。", images: ["月", "霜"], mood: "思乡" },
      { title: "春望", author: "杜甫", line: "国破山河在，城春草木深。", images: ["山河", "草木"], mood: "忧国忧民" },
      { title: "九月九日忆山东兄弟", author: "王维", line: "独在异乡为异客，每逢佳节倍思亲。", images: ["异乡", "佳节"], mood: "思亲" }
    ]},
    { id: "song", name: "宋", works: [
      { title: "水调歌头·明月几时有", author: "苏轼", line: "但愿人长久，千里共婵娟。", images: ["月", "婵娟"], mood: "怀人祝愿" },
      { title: "如梦令·常记溪亭日暮", author: "李清照", line: "常记溪亭日暮，沉醉不知归路。", images: ["日暮", "溪亭"], mood: "追忆往昔" }
    ]},
    { id: "yuan", name: "元明清", works: [
      { title: "天净沙·秋思", author: "马致远", line: "枯藤老树昏鸦，小桥流水人家，古道西风瘦马。", images: ["枯藤", "老树", "昏鸦", "西风", "瘦马"], mood: "羁旅思乡" }
    ]}
  ];

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-poetry")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-poetry";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-card{background:#fff;border:1px solid #dfe7f8;border-radius:8px;padding:7px 9px;cursor:pointer;line-height:1.5}" +
      ".lw-card:hover{background:#f7f9ff}" +
      ".lw-card.active{background:#eef4ff;box-shadow:0 0 0 2px rgba(47,107,255,.22)}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-grid2{display:grid;grid-template-columns:1fr 1fr;gap:8px}" +
      ".lw-scroll{max-height:236px;overflow-y:auto}" +
      ".lw-tag{display:inline-block;border-radius:10px;background:#f1f4fb;color:#25406f;font-size:12px;padding:1px 8px;margin:2px 4px 2px 0;cursor:pointer}" +
      ".lw-tag.active{background:#2f6bff;color:#fff}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var eras = (spec.eras && spec.eras.length ? spec.eras : DEFAULT_ERAS);
    var state = { era: 0, work: 0, tag: -1 };

    var box = api.shell(host, spec.title || "诗词时间线 · 意象标签", "点朝代看篇目，点篇目看意象与情感");

    var chipsRow = document.createElement("div");
    chipsRow.className = "lw-chips";
    box.appendChild(chipsRow);

    var body = document.createElement("div");
    body.className = "lw-grid2 lw-scroll";
    box.appendChild(body);

    var listCol = document.createElement("div");
    var detailCol = document.createElement("div");
    body.appendChild(listCol);
    body.appendChild(detailCol);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function eraWorks(i) { return (eras[i] && eras[i].works) || []; }
    function current() { var w = eraWorks(state.era)[state.work]; return w || null; }

    function renderChips() {
      chipsRow.innerHTML = "";
      eras.forEach(function (e, i) {
        var c = document.createElement("button");
        c.className = "lw-chip" + (i === state.era ? " active" : "");
        c.textContent = e.name;
        c.addEventListener("click", function () { pickEra(i); });
        chipsRow.appendChild(c);
      });
    }

    function renderList() {
      listCol.innerHTML = "";
      var works = eraWorks(state.era);
      works.forEach(function (w, i) {
        var card = document.createElement("div");
        card.className = "lw-card" + (i === state.work ? " active" : "");
        var h = document.createElement("div");
        h.style.fontWeight = "700";
        h.style.color = "#1c2c55";
        h.textContent = w.title + " · " + w.author;
        card.appendChild(h);
        var d = document.createElement("div");
        d.style.fontSize = "12px";
        d.style.color = "#4b5d7d";
        d.textContent = w.line;
        card.appendChild(d);
        card.addEventListener("click", function () { pickWork(i); });
        listCol.appendChild(card);
      });
      if (!works.length) listCol.innerHTML = "<div class='lw-panel'>该朝代暂无篇目</div>";
    }

    function renderDetail() {
      detailCol.innerHTML = "";
      var w = current();
      if (!w) { detailCol.innerHTML = "<div class='lw-panel'>点击左侧篇目查看详情</div>"; return; }
      var panel = document.createElement("div");
      panel.className = "lw-panel";
      var title = document.createElement("div");
      title.style.fontWeight = "700";
      title.style.color = "#1c2c55";
      title.textContent = w.title + "（" + w.author + "）";
      panel.appendChild(title);
      var line = document.createElement("div");
      line.style.fontSize = "13px";
      line.style.color = "#1d1d1f";
      line.style.marginTop = "4px";
      line.textContent = w.line;
      panel.appendChild(line);

      var tagBox = document.createElement("div");
      tagBox.style.marginTop = "6px";
      (w.images || []).forEach(function (img, i) {
        var t = document.createElement("span");
        t.className = "lw-tag" + (i === state.tag ? " active" : "");
        t.textContent = img;
        t.addEventListener("click", function () { state.tag = (state.tag === i ? -1 : i); renderDetail(); renderReadout(); });
        tagBox.appendChild(t);
      });
      panel.appendChild(tagBox);

      var mood = document.createElement("div");
      mood.style.marginTop = "6px";
      mood.style.fontSize = "12.5px";
      mood.innerHTML = "情感关键词：<b style='color:#2f6bff'>" + api.esc(w.mood || "") + "</b>";
      panel.appendChild(mood);
      detailCol.appendChild(panel);
    }

    function renderReadout() {
      var w = current();
      readout.innerHTML = w
        ? "<span>朝代：<b>" + api.esc(eras[state.era].name) + "</b> · 篇目：<b>" + api.esc(w.title) + "</b> · 情感：<b>" + api.esc(w.mood || "") + "</b></span>"
        : "<span>尚未选择篇目</span>";
    }

    function pickEra(i) {
      if (i < 0 || i >= eras.length) return;
      state.era = i; state.work = 0; state.tag = -1;
      renderChips(); renderList(); renderDetail(); renderReadout();
    }
    function pickWork(i) {
      var n = eraWorks(state.era).length;
      if (i < 0 || i >= n) return;
      state.work = i; state.tag = -1;
      renderList(); renderDetail(); renderReadout();
    }

    renderChips(); renderList(); renderDetail(); renderReadout();

    box.__poetry_timeline = {
      eras: function () { return eras.length; },
      works: function () { return eraWorks(state.era).length; },
      era: function () { return eras[state.era] ? eras[state.era].id : null; },
      work: function () { return state.work; },
      images: function () { var w = current(); return w ? (w.images || []).slice() : []; },
      mood: function () { var w = current(); return w ? w.mood : null; },
      pickEra: pickEra,
      pickWork: pickWork
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("poetry_timeline", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
