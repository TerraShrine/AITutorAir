/* quiz_card: 当场批改练习卡（r10，吸收 OpenMAIC「互动课堂 · 当场批改」思路，纯 DOM 离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("quiz_card", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段：
 *   spec.title     {string} 卡片标题，默认「练一练 · 当场批改」
 *   spec.questions {array}  1~6 题，每题：
 *       { stem: "题干（可用 $...$ LaTeX）", options: ["A","B","C","D"], answer: 1, explain: "为什么对/错" }
 *       · answer 为正确选项下标（0 开始），也接受 "A"/"B"/"C"/"D" 或选项原文；越界时按 0 处理。
 *
 * 交互：点选项 → 立即本地判定（不联网、不调模型）→ 选中项红/绿着色、正确项高亮、显示解析 → 「下一题」/「再来一遍」。
 * 读数（测试钩子 box.__quiz_card）：state() 当前 {idx, picked, correct, answered, total, right}；
 *   pick(i) 程序化作答；next() 下一题；reset() 重做；snapshot() 全部统计。
 */
(function () {
  "use strict";

  function ensureStyles() {
    if (document.getElementById("skydive-quiz-card-styles")) return;
    var st = document.createElement("style");
    st.id = "skydive-quiz-card-styles";
    st.textContent =
      ".qc-wrap{display:flex;flex-direction:column;gap:6px}" +
      ".qc-head{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#5a6b88}" +
      ".qc-stem{font-size:14.5px;line-height:1.55;color:#1f2d45;font-weight:600}" +
      ".qc-opts{display:flex;flex-direction:column;gap:5px;margin-top:4px}" +
      ".qc-opt{display:flex;align-items:flex-start;gap:7px;text-align:left;border:1px solid #cfdbf2;background:#fff;border-radius:8px;" +
      "padding:6px 10px;font-size:14px;line-height:1.5;color:#1f2d45;cursor:pointer;transition:background .12s,border-color .12s}" +
      ".qc-opt:hover{background:#f4f8ff;border-color:#8fb0ff}" +
      ".qc-opt .qc-key{flex:none;width:20px;height:20px;border-radius:50%;background:#eef3fd;color:#2f5bd0;font-weight:700;" +
      "font-size:12px;display:inline-flex;align-items:center;justify-content:center;margin-top:1px}" +
      ".qc-opt.right{border-color:#2fbf71;background:#eafaf1}" +
      ".qc-opt.right .qc-key{background:#2fbf71;color:#fff}" +
      ".qc-opt.wrong{border-color:#e0556b;background:#fdeef0}" +
      ".qc-opt.wrong .qc-key{background:#e0556b;color:#fff}" +
      ".qc-opt.dim{opacity:.62}" +
      ".qc-opt[disabled]{cursor:default}" +
      ".qc-fb{font-size:13px;line-height:1.5;border-radius:8px;padding:6px 9px;display:none}" +
      ".qc-fb.ok{display:block;background:#eafaf1;border:1px solid #9fe0bd;color:#145c39}" +
      ".qc-fb.bad{display:block;background:#fdeef0;border:1px solid #f2aab6;color:#8f2233}" +
      ".qc-row{display:flex;gap:8px;align-items:center;margin-top:2px}" +
      ".qc-btn{border:1px solid #b9cdf5;background:#f4f8ff;color:#254fc7;border-radius:7px;padding:4px 12px;font-size:12.5px;cursor:pointer}" +
      ".qc-btn:hover{background:#e8f0ff}" +
      ".qc-btn.ghost{background:#fff;color:#5a6b88;border-color:#d7e0f0}";
    document.head.appendChild(st);
  }

  function typeset(el) {
    try {
      if (el && typeof window.renderMathInElement === "function") {
        window.renderMathInElement(el, {
          delimiters: [
            { left: "$$", right: "$$", display: true },
            { left: "\\[", right: "\\]", display: true },
            { left: "$", right: "$", display: false },
            { left: "\\(", right: "\\)", display: false }
          ],
          throwOnError: false, strict: "ignore"
        });
      }
    } catch (e) { /* 保持原始文本可读 */ }
  }

  function normAnswer(raw, opts) {
    var n = opts.length;
    if (typeof raw === "number" && isFinite(raw)) {
      var i = Math.round(raw);
      return (i >= 0 && i < n) ? i : 0;
    }
    var s = String(raw == null ? "" : raw).trim();
    if (/^[0-9]+$/.test(s)) { var k = parseInt(s, 10); return (k >= 0 && k < n) ? k : 0; }
    if (/^[A-Fa-f]$/.test(s)) { var j = s.toUpperCase().charCodeAt(0) - 65; return (j >= 0 && j < n) ? j : 0; }
    var idx = opts.indexOf(s);
    return idx >= 0 ? idx : 0;
  }

  function normalize(spec) {
    spec = spec || {};
    var qs = Array.isArray(spec.questions) ? spec.questions.slice(0, 6) : [];
    var out = [];
    qs.forEach(function (q) {
      if (!q || typeof q !== "object") return;
      var stem = String(q.stem == null ? q.question == null ? "" : q.question : q.stem);
      var opts = Array.isArray(q.options) ? q.options.map(function (o) { return String(o == null ? "" : o); }) : [];
      if (opts.length < 2) return;
      out.push({
        stem: stem || "（未写题干）",
        options: opts.slice(0, 6),
        answer: normAnswer(q.answer == null ? q.correct : q.answer, opts.slice(0, 6)),
        explain: String(q.explain == null ? q.explanation == null ? "" : q.explanation : q.explain)
      });
    });
    if (!out.length) {
      out.push({ stem: "（这个练习卡还没填题目）", options: ["A", "B"], answer: 0, explain: "" });
    }
    return { title: String(spec.title || "练一练 · 当场批改"), questions: out };
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget || {};
    ensureStyles();

    var esc = api.esc || function (s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); };
    var data = normalize(spec);
    var box = (api.shell ? api.shell(host, data.title, "点选项 → 马上判定 + 看解析（本地判分，不联网）") : document.createElement("div"));
    if (!api.shell) { box.className = "widget"; host.appendChild(box); }

    var state = { idx: 0, picked: -1, answered: false, right: 0, done: 0, total: data.questions.length };

    var wrap = document.createElement("div");
    wrap.className = "qc-wrap";
    box.appendChild(wrap);

    var head = document.createElement("div");
    head.className = "qc-head";
    wrap.appendChild(head);

    var stemEl = document.createElement("div");
    stemEl.className = "qc-stem";
    wrap.appendChild(stemEl);

    var optsEl = document.createElement("div");
    optsEl.className = "qc-opts";
    wrap.appendChild(optsEl);

    var fbEl = document.createElement("div");
    fbEl.className = "qc-fb";
    wrap.appendChild(fbEl);

    var row = document.createElement("div");
    row.className = "qc-row";
    wrap.appendChild(row);

    var nextBtn = document.createElement("button");
    nextBtn.className = "qc-btn";
    nextBtn.type = "button";
    nextBtn.textContent = "下一题";
    nextBtn.style.display = "none";
    nextBtn.addEventListener("click", function () { next(); });
    row.appendChild(nextBtn);

    var resetBtn = document.createElement("button");
    resetBtn.className = "qc-btn ghost";
    resetBtn.type = "button";
    resetBtn.textContent = "重做";
    resetBtn.addEventListener("click", function () { reset(); });
    row.appendChild(resetBtn);

    function cur() { return data.questions[state.idx] || data.questions[0]; }

    function renderHead() {
      var q = cur();
      head.innerHTML = "<span>第 " + (state.idx + 1) + " / " + state.total + " 题</span>" +
        "<span>已答对 " + state.right + " / " + state.done + "</span>";
      return q;
    }

    function renderOptions() {
      var q = cur();
      optsEl.innerHTML = "";
      q.options.forEach(function (text, i) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "qc-opt";
        b.setAttribute("data-opt", String(i));
        var key = document.createElement("span");
        key.className = "qc-key";
        key.textContent = String.fromCharCode(65 + i);
        var tx = document.createElement("span");
        tx.className = "qc-opt-text";
        tx.textContent = text;
        b.appendChild(key); b.appendChild(tx);
        if (state.answered) {
          b.disabled = true;
          if (i === q.answer) b.classList.add("right");
          else if (i === state.picked) b.classList.add("wrong");
          else b.classList.add("dim");
        } else {
          b.addEventListener("click", function () { pick(i); });
        }
        optsEl.appendChild(b);
      });
      typeset(optsEl);
    }

    function renderFeedback() {
      var q = cur();
      if (!state.answered) {
        fbEl.className = "qc-fb";
        fbEl.textContent = "";
        nextBtn.style.display = "none";
        return;
      }
      var ok = state.picked === q.answer;
      var letter = String.fromCharCode(65 + q.answer);
      fbEl.className = "qc-fb " + (ok ? "ok" : "bad");
      fbEl.textContent = (ok ? "✓ 答对了！" : "✗ 再想想：这题选 " + letter + "。") + (q.explain ? " 解析：" + q.explain : "");
      typeset(fbEl);
      nextBtn.style.display = "";
      var last = state.idx >= state.total - 1;
      nextBtn.textContent = last ? "看小结" : "下一题";
    }

    function render() {
      var q = renderHead();
      stemEl.textContent = q.stem;
      typeset(stemEl);
      renderOptions();
      renderFeedback();
    }

    function pick(i) {
      if (state.answered) return;
      var q = cur();
      var idx = Math.round(Number(i));
      if (!(idx >= 0 && idx < q.options.length)) return;
      state.picked = idx;
      state.answered = true;
      state.done += 1;
      if (idx === q.answer) state.right += 1;
      render();
    }

    function next() {
      if (!state.answered) return;
      if (state.idx < state.total - 1) {
        state.idx += 1;
        state.picked = -1;
        state.answered = false;
        render();
      } else {
        var r = state.right, n = state.total;
        fbEl.className = "qc-fb " + (r === n ? "ok" : "bad");
        fbEl.textContent = "本轮小结：" + n + " 题答对 " + r + " 题。" + (r === n ? "这个考点过关了，可以回到原题往下走。" : "把错的那步讲给同桌听，再说“再练一题”。");
        nextBtn.style.display = "none";
        head.innerHTML = "<span>练习结束</span><span>答对 " + r + " / " + n + "</span>";
      }
    }

    function reset() {
      state.idx = 0;
      state.picked = -1;
      state.answered = false;
      state.right = 0;
      state.done = 0;
      render();
    }

    render();

    box.__quiz_card = {
      state: function () { return { idx: state.idx, picked: state.picked, answered: state.answered, right: state.right, done: state.done, total: state.total }; },
      pick: pick,
      next: next,
      reset: reset,
      snapshot: function () { return { idx: state.idx, right: state.right, done: state.done, total: state.total, title: data.title }; }
    };

    return { dispose: function () { try { wrap.innerHTML = ""; } catch (e) {} } };
  }

  if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
    window.SkydiveWidgets.register("quiz_card", factory);
  }
})();