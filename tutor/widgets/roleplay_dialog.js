/* roleplay_dialog: 英语情景对话分支互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("roleplay_dialog", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略，缺省用内置点餐 / 问路小剧本）：
 *   spec.title {string} 卡片标题
 *   spec.scene {string} 初始场景 id
 *   spec.script {array} 剧本：[{ id, label, order:[nodeId...], nodes:{ id:{ npc, options:[{ text, reply, level:"good|mid|bad", tip }] } } }]
 *
 * 交互：
 *   1. 顶部场景 chips 切换剧本；对话气泡按步推进
 *   2. 点选回应选项 → 走对应分支，给出反馈（地道 / 可用 / 不地道 + 提示）；可点重来
 *
 * 读数字段（测试钩子 box.__roleplay_dialog）：
 *   scene() 当前场景 id；node() 当前节点 id；options() 当前可选回应；feedback() 当前反馈；
 *   history() 对话记录；pickOption(i) / restart() 程序化操作。
 */
(function () {
  "use strict";

  var DEFAULT_SCRIPT = [
    { id: "order", label: "点餐", order: ["start", "drink", "main"], nodes: {
      start: { npc: "Good evening! Welcome to Sunny Restaurant. A table for how many?", options: [
        { text: "A table for two, please.", reply: "Sure! This way, please. Here's the menu.", level: "good", tip: "“A table for two” 是餐厅里最地道的说法。" },
        { text: "I want two people.", reply: "This way, please.", level: "mid", tip: "意思能懂，但不够地道；点餐常用 “A table for two”。" },
        { text: "Two persons eat here.", reply: "…", level: "bad", tip: "语序生硬，母语者一般不这样表达。" }
      ]},
      drink: { npc: "Here are your menus. Would you like something to drink first?", options: [
        { text: "I'd like a glass of orange juice, please.", reply: "Certainly. One orange juice.", level: "good", tip: "“I'd like …, please.” 点单礼貌又自然。" },
        { text: "Give me juice.", reply: "Orange juice, coming up.", level: "mid", tip: "略显直接，加上 please 会更礼貌。" },
        { text: "I drink orange.", reply: "…", level: "bad", tip: "搭配不当，应说 orange juice。" }
      ]},
      main: { npc: "Are you ready to order?", options: [
        { text: "I'll have the beef noodles, please.", reply: "Beef noodles, coming right up.", level: "good", tip: "“I'll have …” 是餐厅点单常用句型。" },
        { text: "I order beef noodles.", reply: "Beef noodles, OK.", level: "mid", tip: "语法可懂，母语者点单更常用 I'll have …。" },
        { text: "Beef noodles for me to eat.", reply: "…", level: "bad", tip: "表达累赘生硬，去掉 to eat 更自然。" }
      ]}
    }},
    { id: "ask", label: "问路", order: ["start", "direct", "thanks"], nodes: {
      start: { npc: "Excuse me, you look lost. Can I help you?", options: [
        { text: "Could you tell me how to get to the nearest subway station?", reply: "Of course! Go straight ahead.", level: "good", tip: "Could you tell me how to get to …? 问路礼貌得体。" },
        { text: "Where is subway station?", reply: "Go straight, then turn left.", level: "mid", tip: "缺少冠词，应为 the subway station。" },
        { text: "Subway where?", reply: "…", level: "bad", tip: "过于简略，母语者难以理解。" }
      ]},
      direct: { npc: "Go straight ahead, then turn left at the second crossing.", options: [
        { text: "Is it within walking distance?", reply: "Yes, it's about five minutes on foot.", level: "good", tip: "within walking distance 表示“步行可达”。" },
        { text: "Far or not?", reply: "Not far, about five minutes.", level: "mid", tip: "语序中式，应说 Is it far?。" },
        { text: "Walk far?", reply: "…", level: "bad", tip: "表达不完整，无法清楚询问距离。" }
      ]},
      thanks: { npc: "It's just across from the bank. You can't miss it.", options: [
        { text: "Thank you very much for your help!", reply: "You're welcome!", level: "good", tip: "感谢具体、完整，符合交际习惯。" },
        { text: "Thanks.", reply: "No problem.", level: "mid", tip: "简洁可用，正式场合可再加一句。" },
        { text: "Good.", reply: "…", level: "bad", tip: "没有表达感谢，交际上不恰当。" }
      ]}
    }}
  ];

  var LEVEL_TEXT = { good: "地道", mid: "可用", bad: "不地道" };
  var LEVEL_CLASS = { good: "good", mid: "mid", bad: "bad" };

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-roleplay")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-roleplay";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-bubble{border-radius:10px;padding:7px 10px;font-size:12.5px;line-height:1.5;margin-bottom:6px;max-width:92%}" +
      ".lw-bubble.npc{background:#f1f4fb;color:#1d1d1f}" +
      ".lw-bubble.me{background:#eef4ff;color:#1c2c55;margin-left:auto}" +
      ".lw-opt{display:block;width:100%;text-align:left;border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:7px;padding:5px 10px;font-size:12.5px;cursor:pointer;margin-top:6px}" +
      ".lw-opt:hover{background:#f4f8ff}" +
      ".lw-opt.active{background:#eef4ff;border-color:#2f6bff;font-weight:600}" +
      ".lw-feedback{font-size:12.5px;border-radius:7px;padding:6px 9px;margin-top:6px}" +
      ".lw-feedback.good{background:#eefaf1;color:#1c7a3d}" +
      ".lw-feedback.mid{background:#fff8ec;color:#9a6a16}" +
      ".lw-feedback.bad{background:#fff2f2;color:#b43c3c}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var script = (spec.script && spec.script.length ? spec.script : DEFAULT_SCRIPT);
    var startScene = spec.scene || script[0].id;
    var state = { scene: startScene, node: 0, history: [], feedback: null, done: false };

    var box = api.shell(host, spec.title || "情景对话 · 选回应", "切场景、选回应，看反馈与提示");

    var sceneRow = document.createElement("div");
    sceneRow.className = "lw-chips";
    box.appendChild(sceneRow);

    var chatPanel = document.createElement("div");
    chatPanel.className = "lw-panel";
    chatPanel.style.maxHeight = "170px";
    chatPanel.style.overflowY = "auto";
    box.appendChild(chatPanel);

    var optRow = document.createElement("div");
    box.appendChild(optRow);

    var feedbackEl = document.createElement("div");
    box.appendChild(feedbackEl);

    var resetBtn = document.createElement("button");
    resetBtn.className = "lw-chip";
    resetBtn.textContent = "重来";
    resetBtn.style.marginTop = "6px";
    resetBtn.addEventListener("click", restart);
    box.appendChild(resetBtn);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function sceneById(id) { for (var i = 0; i < script.length; i++) if (script[i].id === id) return script[i]; return null; }
    function currentScene() { return sceneById(state.scene) || script[0]; }
    function currentNode() {
      var sc = currentScene();
      var nid = sc.order[Math.min(state.node, sc.order.length - 1)];
      return sc.nodes[nid] || null;
    }

    function renderScenes() {
      sceneRow.innerHTML = "";
      script.forEach(function (sc, i) {
        var c = document.createElement("button");
        c.className = "lw-chip" + (sc.id === state.scene ? " active" : "");
        c.textContent = sc.label;
        c.addEventListener("click", function () { pickScene(sc.id); });
        sceneRow.appendChild(c);
      });
    }

    function renderChat() {
      chatPanel.innerHTML = "";
      state.history.forEach(function (h) {
        var b = document.createElement("div");
        b.className = "lw-bubble " + (h.who === "npc" ? "npc" : "me");
        b.textContent = h.text;
        chatPanel.appendChild(b);
      });
      if (!state.history.length) {
        var n = currentNode();
        if (n) {
          var b = document.createElement("div");
          b.className = "lw-bubble npc";
          b.textContent = n.npc;
          chatPanel.appendChild(b);
        }
      }
      chatPanel.scrollTop = chatPanel.scrollHeight;
    }

    function renderOptions() {
      optRow.innerHTML = "";
      var n = currentNode();
      if (!n || state.done) return;
      (n.options || []).forEach(function (op, i) {
        var b = document.createElement("button");
        b.className = "lw-opt";
        b.textContent = op.text;
        b.addEventListener("click", function () { pickOption(i); });
        optRow.appendChild(b);
      });
    }

    function renderFeedback() {
      feedbackEl.innerHTML = "";
      if (!state.feedback) return;
      var f = state.feedback;
      var div = document.createElement("div");
      div.className = "lw-feedback " + (LEVEL_CLASS[f.level] || "mid");
      div.innerHTML = "<b>" + LEVEL_TEXT[f.level] + "</b> · " + api.esc(f.tip);
      feedbackEl.appendChild(div);
    }

    function renderReadout() {
      var n = currentNode();
      readout.innerHTML =
        "<span>场景：<b>" + api.esc(currentScene().label) + "</b></span>" +
        (n ? "<span>当前回合：<b>" + (state.node + 1) + "/" + currentScene().order.length + "</b></span>" : "") +
        (state.feedback ? "<span>反馈：<b>" + LEVEL_TEXT[state.feedback.level] + "</b></span>" : "");
    }

    function pickScene(id) {
      if (!sceneById(id)) return;
      state.scene = id; state.node = 0; state.history = []; state.feedback = null; state.done = false;
      renderScenes(); renderChat(); renderOptions(); renderFeedback(); renderReadout();
    }

    function pickOption(i) {
      var n = currentNode();
      if (!n || state.done) return;
      var op = (n.options || [])[i];
      if (!op) return;
      state.history.push({ who: "me", text: op.text });
      state.history.push({ who: "npc", text: op.reply });
      state.feedback = op;
      state.node += 1;
      if (state.node >= currentScene().order.length) state.done = true;
      renderChat(); renderOptions(); renderFeedback(); renderReadout();
    }

    function restart() {
      state.node = 0; state.history = []; state.feedback = null; state.done = false;
      renderChat(); renderOptions(); renderFeedback(); renderReadout();
    }

    renderScenes(); renderChat(); renderOptions(); renderFeedback(); renderReadout();

    box.__roleplay_dialog = {
      scene: function () { return state.scene; },
      node: function () { var n = currentNode(); return n ? currentScene().order[Math.min(state.node, currentScene().order.length - 1)] : null; },
      options: function () { var n = currentNode(); return n ? (n.options || []).map(function (o) { return o.text; }) : []; },
      feedback: function () { return state.feedback ? { level: state.feedback.level, tip: state.feedback.tip } : null; },
      history: function () { return state.history.slice(); },
      pickOption: pickOption,
      pickScene: pickScene,
      restart: restart
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("roleplay_dialog", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
