/* livebook: LiveBook 活页课本 3D/2D 互动实验入口（240 张本地活页，CC BY-NC-SA 4.0）。
 *
 * 注册类型：window.SkydiveWidgets.register("livebook", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段：
 *   spec.lesson  {string} LiveBook 课例 id（从后端注入的匹配目录原样抄，如 "newtoncart"）
 *   spec.book    {string} 教材 id（如 "wuli-hs1"；省略时从内置 catalog 自动补全）
 *   spec.title   {string} 卡片标题，默认取 catalog 中的课例标题
 *   spec.subject {string} 学科展示名（物理/化学/数学/地理/英语）
 *   spec.note    {string} 一句话说明怎么动手
 *
 * 行为：卡片展示课例信息；点「打开互动实验」在卡片内嵌 iframe 打开完整 LiveBook 活页
 *   （3D 装置/可拖拽器材/预测/步骤/读数/数据表/结论全部由本地 LiveBook 运行时提供）；
 *   「全屏」调用 window.openLivebookLab 打开书架覆盖层。未指定 lesson 时直接打开书架。
 */
(function () {
  "use strict";

  function ensureStyles() {
    if (document.getElementById("skydive-livebook-styles")) return;
    var st = document.createElement("style");
    st.id = "skydive-livebook-styles";
    st.textContent =
      ".lbx-wrap{width:100%}" +
      ".lbx-card{border:1px solid #dfe4ee;border-radius:14px;background:linear-gradient(180deg,#fff 0%,#f6f9ff 100%);padding:13px 15px;box-sizing:border-box}" +
      ".lbx-head{display:flex;align-items:center;gap:7px;flex-wrap:wrap}" +
      ".lbx-badge{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;background:#eaf2ff;color:#1d4ed8;font-size:11px;font-weight:700}" +
      ".lbx-badge.three{background:#eaf7ee;color:#1f7a3f}" +
      ".lbx-title{font-size:15.5px;font-weight:700;color:#1d1d1f;line-height:1.35}" +
      ".lbx-meta{margin-top:4px;font-size:11.5px;color:#6e6e73}" +
      ".lbx-note{margin-top:7px;font-size:13px;line-height:1.55;color:#343840}" +
      ".lbx-feats{margin-top:8px;display:flex;gap:6px;flex-wrap:wrap}" +
      ".lbx-feat{font-size:11px;color:#4b5563;background:#fff;border:1px solid #e5e7eb;border-radius:7px;padding:2px 7px}" +
      ".lbx-actions{margin-top:10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}" +
      ".lbx-btn{appearance:none;border:none;border-radius:9px;background:#1d4ed8;color:#fff;font-size:12.5px;font-weight:600;padding:8px 13px;cursor:pointer;font-family:inherit}" +
      ".lbx-btn:hover{background:#1a44bd}" +
      ".lbx-btn.ghost{background:#fff;color:#1d4ed8;border:1px solid #cfdcf8}" +
      ".lbx-btn.ghost:hover{background:#f2f7ff}" +
      ".lbx-hint{font-size:11px;color:#8a8f98}" +
      ".lbx-stage{margin-top:11px;border:1px solid #dfe4ee;border-radius:12px;overflow:hidden;background:#211b14;display:none}" +
      ".lbx-stage.open{display:block}" +
      ".lbx-stage-bar{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 10px;background:#f4f5f8;border-bottom:1px solid #e2e5ec;font-size:11px;color:#555}" +
      ".lbx-stage-bar button{border:none;background:transparent;color:#1d4ed8;cursor:pointer;font-size:11px;font-family:inherit}" +
      ".lbx-frame{display:block;width:100%;height:560px;border:none;background:#1d1710}" +
      "@media (max-width:760px){.lbx-frame{height:430px}}";
    document.head.appendChild(st);
  }

  function defaultUrl(lesson, book) {
    if (typeof window.livebookUrl === "function") return window.livebookUrl(lesson || "", book || "");
    var base = 'livebook/dist/index.html';
    return base + (book ? ('?book=' + encodeURIComponent(book)) : '') +
      (lesson ? ('#live=' + encodeURIComponent(lesson)) : '');
  }

  function findLesson(query) {
    var cat = window.LIVEBOOK_CATALOG || {};
    var q = String(query || "").trim().toLowerCase();
    if (!q) return null;
    var ids = Object.keys(cat);
    for (var i = 0; i < ids.length; i++) {
      var e = cat[ids[i]];
      if (e && String(e.title || "").toLowerCase().indexOf(q) >= 0) return e;
    }
    return null;
  }

  function factory(spec, host, api) {
    spec = spec || {};
    ensureStyles();
    var catalog = window.LIVEBOOK_CATALOG || {};
    var lesson = String(spec.lesson || spec.id || "").trim();
    var meta = lesson ? (catalog[lesson] || null) : null;
    if (!lesson && spec.query) {
      meta = findLesson(spec.query);
      if (meta) lesson = meta.id;
    }
    var book = String(spec.book || (meta && meta.book) || "").trim();
    var subject = String(spec.subject || (meta && meta.subject) || "").trim();
    var title = String(spec.title || (meta && meta.title) || "活页课本 · 互动实验").trim();
    var note = String(spec.note || (meta && meta.summary) || "").trim();
    if (!note) note = "先预测，再动手：拖拽器材、读仪表、记录数据，最后从实验现象得出结论。";
    var bookTitle = meta ? String(meta.book_title || "").trim() : "";
    var fig = meta ? String(meta.fig || "").trim() : "";
    var known = !lesson || !!meta || /^[a-z0-9_-]+$/i.test(lesson);

    var box = document.createElement("div");
    box.className = "widget lbx-wrap";
    box.setAttribute("data-livebook-lesson", lesson || "");
    var card = document.createElement("div");
    card.className = "lbx-card";

    var head = document.createElement("div");
    head.className = "lbx-head";
    var badge = document.createElement("span");
    badge.className = "lbx-badge" + (subject === "物理" || subject === "化学" || subject === "地理" ? " three" : "");
    badge.textContent = (subject ? subject + " · " : "") + "LiveBook 活页";
    head.appendChild(badge);
    if (fig) {
      var figEl = document.createElement("span");
      figEl.className = "lbx-hint";
      figEl.textContent = fig;
      head.appendChild(figEl);
    }

    var titleEl = document.createElement("div");
    titleEl.className = "lbx-title";
    titleEl.textContent = title;

    var metaParts = [];
    if (bookTitle) metaParts.push(bookTitle);
    if (subject && !bookTitle) metaParts.push(subject);
    if (lesson) metaParts.push("课例 " + lesson);
    if (metaParts.length) {
      var metaEl = document.createElement("div");
      metaEl.className = "lbx-meta";
      metaEl.textContent = metaParts.join(" · ");
      card.appendChild(metaEl);
    }
    card.insertBefore(head, card.firstChild);
    card.insertBefore(titleEl, card.firstChild ? head.nextSibling : null);

    var noteEl = document.createElement("div");
    noteEl.className = "lbx-note";
    noteEl.textContent = known ? note : "未找到该活页课例，可打开活页课本书架从 240 张活页中选择。";
    card.appendChild(noteEl);

    var feats = document.createElement("div");
    feats.className = "lbx-feats";
    ["3D/2D 可拖拽", "先预测 · 再动手", "实时读数与数据记录", "本地离线"].forEach(function (t) {
      var f = document.createElement("span");
      f.className = "lbx-feat";
      f.textContent = t;
      feats.appendChild(f);
    });
    card.appendChild(feats);

    var actions = document.createElement("div");
    actions.className = "lbx-actions";
    var openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "lbx-btn";
    openBtn.textContent = lesson && known ? "▶ 打开互动实验" : "打开活页课本书架";
    actions.appendChild(openBtn);
    var fullBtn = document.createElement("button");
    fullBtn.type = "button";
    fullBtn.className = "lbx-btn ghost";
    fullBtn.textContent = "全屏打开";
    actions.appendChild(fullBtn);
    var hint = document.createElement("span");
    hint.className = "lbx-hint";
    hint.textContent = "点开后在本卡片内运行完整实验";
    actions.appendChild(hint);
    card.appendChild(actions);
    box.appendChild(card);

    var stage = document.createElement("div");
    stage.className = "lbx-stage";
    var stageBar = document.createElement("div");
    stageBar.className = "lbx-stage-bar";
    var stageTitle = document.createElement("span");
    stageTitle.textContent = "LiveBook 互动实验 · " + title;
    stageBar.appendChild(stageTitle);
    var collapseBtn = document.createElement("button");
    collapseBtn.type = "button";
    collapseBtn.textContent = "收起实验";
    stageBar.appendChild(collapseBtn);
    stage.appendChild(stageBar);
    var iframe = document.createElement("iframe");
    iframe.className = "lbx-frame";
    iframe.title = title;
    iframe.setAttribute("allowfullscreen", "true");
    stage.appendChild(iframe);
    box.appendChild(stage);
    host.appendChild(box);

    var url = lesson && known ? defaultUrl(lesson, book) : defaultUrl("", "");
    iframe.dataset.src = url;

    function openInline() {
      if (!lesson || !known) {
        if (typeof window.openLivebookLab === "function") window.openLivebookLab();
        return false;
      }
      if (!iframe.getAttribute("src")) iframe.setAttribute("src", url);
      stage.classList.add("open");
      openBtn.textContent = "收起实验";
      return true;
    }
    function closeInline() {
      stage.classList.remove("open");
      openBtn.textContent = "▶ 打开互动实验";
    }
    function isOpen() { return stage.classList.contains("open"); }

    openBtn.addEventListener("click", function () {
      if (isOpen()) closeInline();
      else openInline();
    });
    collapseBtn.addEventListener("click", closeInline);
    fullBtn.addEventListener("click", function () {
      if (typeof window.openLivebookLab === "function") {
        if (lesson && known) window.openLivebookLab(lesson, book);
        else window.openLivebookLab();
      } else if (lesson && known) {
        window.open(url, "_blank");
      }
    });

    box.__livebook = {
      spec: spec, lesson: lesson, book: book, url: url,
      open: openInline, close: closeInline, isOpen: isOpen,
      iframe: iframe, stage: stage
    };

    return {
      dispose: function () {
        try { iframe.setAttribute("src", "about:blank"); } catch (e) { /* ignore */ }
        if (box.parentNode) box.parentNode.removeChild(box);
      }
    };
  }

  if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
    window.SkydiveWidgets.register("livebook", factory);
  }
})();