/* classical_word: 文言实词 / 虚词多义对照互动组件（纯 DOM，离线零外链）。
 *
 * 注册类型：window.SkydiveWidgets.register("classical_word", factory)
 * factory(spec, host, api) -> { dispose }
 *
 * spec 字段（均可省略，缺省用内置常见词示例）：
 *   spec.title  {string} 卡片标题
 *   spec.groups {array} 每项 { label, words:[{ word, senses:[{ pos, meaning, example, source }] }] }
 *
 * 交互：
 *   1. 顶部「实词 / 虚词」标签页切换；左侧词表点选词条
 *   2. 右侧义项卡片点选，高亮对应例句并显示词性、出处
 *
 * 读数字段（测试钩子 box.__classical_word）：
 *   tab() 当前标签索引；word() 当前词条索引；sense() 当前义项索引；
 *   items() 当前词条义项数；pickTab(i) / pickWord(i) / pickSense(i) 程序化选择。
 */
(function () {
  "use strict";

  var DEFAULT_GROUPS = [
    { label: "实词", words: [
      { word: "谢", senses: [
        { pos: "动词", meaning: "道歉、请罪", example: "因宾客至蔺相如门谢罪。", source: "《史记·廉颇蔺相如列传》" },
        { pos: "动词", meaning: "辞别", example: "往昔初阳岁，谢家来贵门。", source: "《孔雀东南飞》" },
        { pos: "动词", meaning: "感谢", example: "哙拜谢，起，立而饮之。", source: "《史记·项羽本纪》" },
        { pos: "动词", meaning: "凋谢、凋落", example: "花谢花飞花满天。", source: "《红楼梦·葬花吟》" }
      ]},
      { word: "道", senses: [
        { pos: "名词", meaning: "道路", example: "士不可以不弘毅，任重而道远。", source: "《论语·泰伯》" },
        { pos: "名词", meaning: "道理、规律", example: "师者，所以传道受业解惑也。", source: "韩愈《师说》" },
        { pos: "动词", meaning: "说、谈论", example: "此中人语云：不足为外人道也。", source: "陶渊明《桃花源记》" },
        { pos: "名词", meaning: "方法、途径", example: "赂秦而力亏，破灭之道也。", source: "苏洵《六国论》" }
      ]},
      { word: "兵", senses: [
        { pos: "名词", meaning: "兵器、武器", example: "斩木为兵，揭竿为旗。", source: "贾谊《过秦论》" },
        { pos: "名词", meaning: "军队", example: "赵亦盛设兵以待秦。", source: "《史记·廉颇蔺相如列传》" },
        { pos: "名词", meaning: "战争、军事", example: "兵者，国之大事。", source: "《孙子兵法·计篇》" }
      ]},
      { word: "亡", senses: [
        { pos: "动词", meaning: "灭亡、消亡", example: "山东豪俊遂并起而亡秦族矣。", source: "贾谊《过秦论》" },
        { pos: "动词", meaning: "逃跑", example: "今亡亦死，举大计亦死。", source: "《史记·陈涉世家》" },
        { pos: "动词", meaning: "丢失、遗失", example: "暮而果大亡其财。", source: "《韩非子·说难》" }
      ]}
    ]},
    { label: "虚词", words: [
      { word: "之", senses: [
        { pos: "代词", meaning: "他 / 它（代人或事物）", example: "人非生而知之者，孰能无惑？", source: "韩愈《师说》" },
        { pos: "助词", meaning: "结构助词，的", example: "壬戌之秋，七月既望。", source: "苏轼《赤壁赋》" },
        { pos: "助词", meaning: "宾语前置的标志", example: "何陋之有？", source: "《论语·子罕》" },
        { pos: "动词", meaning: "往、到……去", example: "项伯乃夜驰之沛公军。", source: "《史记·项羽本纪》" }
      ]},
      { word: "其", senses: [
        { pos: "代词", meaning: "他的 / 它的", example: "其出人也远矣。", source: "韩愈《师说》" },
        { pos: "代词", meaning: "那、那些", example: "有蒋氏者，专其利三世矣。", source: "柳宗元《捕蛇者说》" },
        { pos: "副词", meaning: "表反问，难道", example: "其孰能讥之乎？", source: "韩愈《师说》" }
      ]},
      { word: "而", senses: [
        { pos: "连词", meaning: "并列，又、并且", example: "黑质而白章。", source: "柳宗元《捕蛇者说》" },
        { pos: "连词", meaning: "承接，然后、就", example: "学而时习之，不亦说乎？", source: "《论语·学而》" },
        { pos: "连词", meaning: "转折，却、但是", example: "而犹有可以不赂而胜之之势。", source: "苏洵《六国论》" },
        { pos: "连词", meaning: "修饰，地、着", example: "吾尝终日而思矣。", source: "《荀子·劝学》" }
      ]},
      { word: "以", senses: [
        { pos: "介词", meaning: "用、拿", example: "以刀劈狼首。", source: "《聊斋志异·狼》" },
        { pos: "介词", meaning: "凭、凭借", example: "以勇气闻于诸侯。", source: "《史记·廉颇蔺相如列传》" },
        { pos: "连词", meaning: "目的，来、以便", example: "不宜妄自菲薄，以光先帝遗德。", source: "诸葛亮《出师表》" },
        { pos: "连词", meaning: "原因，因为", example: "不以物喜，不以己悲。", source: "范仲淹《岳阳楼记》" }
      ]}
    ]}
  ];

  function ensureStyles() {
    if (document.getElementById("skydive-lang-styles-classical")) return;
    var st = document.createElement("style");
    st.id = "skydive-lang-styles-classical";
    st.textContent =
      ".lw-chips{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}" +
      ".lw-chip{border:1px solid #c9d6f2;background:#fff;color:#254fc7;border-radius:6px;padding:3px 10px;font-size:12.5px;cursor:pointer;line-height:1.4}" +
      ".lw-chip:hover{background:#f4f8ff}" +
      ".lw-chip.active{background:#eef4ff;border-color:#2f6bff;color:#2f6bff;font-weight:600}" +
      ".lw-card{background:#fff;border:1px solid #dfe7f8;border-radius:8px;padding:7px 9px;cursor:pointer;line-height:1.5}" +
      ".lw-card:hover{background:#f7f9ff}" +
      ".lw-card.active{background:#eef4ff;box-shadow:0 0 0 2px rgba(47,107,255,.22)}" +
      ".lw-panel{background:#fff;border:1px solid #e6ecf8;border-radius:8px;padding:8px 10px}" +
      ".lw-grid2{display:grid;grid-template-columns:150px 1fr;gap:8px}" +
      ".lw-scroll{max-height:236px;overflow-y:auto}" +
      ".lw-sense{border-left:3px solid #dfe7f8;background:#fff;border:1px solid #dfe7f8;border-radius:8px;padding:7px 9px;margin-bottom:6px;cursor:pointer}" +
      ".lw-sense.active{border-left-color:#2f6bff;background:#eef4ff}" +
      ".lw-ex{font-size:12.5px;color:#1d1d1f;margin-top:3px}" +
      ".lw-src{font-size:11.5px;color:#7b8aa6;margin-top:2px}";
    document.head.appendChild(st);
  }

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    ensureStyles();

    var groups = (spec.groups && spec.groups.length ? spec.groups : DEFAULT_GROUPS);
    var state = { tab: 0, word: 0, sense: 0 };

    var box = api.shell(host, spec.title || "文言实词 · 虚词多义对照", "切标签、选词、点义项看例句");

    var tabsRow = document.createElement("div");
    tabsRow.className = "lw-chips";
    box.appendChild(tabsRow);

    var body = document.createElement("div");
    body.className = "lw-grid2 lw-scroll";
    box.appendChild(body);

    var wordCol = document.createElement("div");
    var senseCol = document.createElement("div");
    body.appendChild(wordCol);
    body.appendChild(senseCol);

    var readout = document.createElement("div");
    readout.className = "wreadout";
    box.appendChild(readout);

    function words() { return (groups[state.tab] && groups[state.tab].words) || []; }
    function currentWord() { return words()[state.word] || null; }
    function senses() { var w = currentWord(); return w ? w.senses : []; }

    function renderTabs() {
      tabsRow.innerHTML = "";
      groups.forEach(function (g, i) {
        var c = document.createElement("button");
        c.className = "lw-chip" + (i === state.tab ? " active" : "");
        c.textContent = g.label;
        c.addEventListener("click", function () { pickTab(i); });
        tabsRow.appendChild(c);
      });
    }

    function renderWords() {
      wordCol.innerHTML = "";
      words().forEach(function (w, i) {
        var card = document.createElement("div");
        card.className = "lw-card" + (i === state.word ? " active" : "");
        card.textContent = w.word;
        card.addEventListener("click", function () { pickWord(i); });
        wordCol.appendChild(card);
      });
      if (!words().length) wordCol.innerHTML = "<div class='lw-panel'>暂无词条</div>";
    }

    function renderSenses() {
      senseCol.innerHTML = "";
      var ss = senses();
      ss.forEach(function (s, i) {
        var card = document.createElement("div");
        card.className = "lw-sense" + (i === state.sense ? " active" : "");
        var head = document.createElement("div");
        head.style.fontWeight = "700";
        head.style.color = "#1c2c55";
        head.textContent = (i + 1) + ". " + s.pos + " · " + s.meaning;
        card.appendChild(head);
        var ex = document.createElement("div");
        ex.className = "lw-ex";
        ex.textContent = s.example;
        card.appendChild(ex);
        var src = document.createElement("div");
        src.className = "lw-src";
        src.textContent = s.source;
        card.appendChild(src);
        card.addEventListener("click", function () { pickSense(i); });
        senseCol.appendChild(card);
      });
      if (!ss.length) senseCol.innerHTML = "<div class='lw-panel'>点击左侧词条查看义项</div>";
    }

    function renderReadout() {
      var w = currentWord();
      var s = senses()[state.sense];
      readout.innerHTML = w
        ? "<span>词条：<b>" + api.esc(w.word) + "</b> · " + api.esc(groups[state.tab].label) +
          (s ? " · 义项：<b>" + api.esc(s.meaning) + "</b>" : "") + "</span>"
        : "<span>尚未选择词条</span>";
    }

    function pickTab(i) {
      if (i < 0 || i >= groups.length) return;
      state.tab = i; state.word = 0; state.sense = 0;
      renderTabs(); renderWords(); renderSenses(); renderReadout();
    }
    function pickWord(i) {
      var n = words().length;
      if (i < 0 || i >= n) return;
      state.word = i; state.sense = 0;
      renderWords(); renderSenses(); renderReadout();
    }
    function pickSense(i) {
      var n = senses().length;
      if (i < 0 || i >= n) return;
      state.sense = i;
      renderSenses(); renderReadout();
    }

    renderTabs(); renderWords(); renderSenses(); renderReadout();

    box.__classical_word = {
      tab: function () { return state.tab; },
      word: function () { var w = currentWord(); return w ? w.word : null; },
      sense: function () { return state.sense; },
      items: function () { return senses().length; },
      pickTab: pickTab,
      pickWord: pickWord,
      pickSense: pickSense
    };

    return { dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("classical_word", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
