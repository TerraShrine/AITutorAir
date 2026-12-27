/* periodic_table: 元素周期表互动组件（纯 Canvas2D，离线无依赖）。
 * register("periodic_table", factory)；factory(spec, host, api) -> {resize, dispose}。
 * 测试钩子：box.__ptable = {elements: 118, click, selected, detail, highlighted}。
 */
(function () {
  "use strict";

  // [z, sym, 中文名, 相对原子质量, 类别, 周期, 族(列), 电子排布, 常见化合价, 性质一句话]
  var CAT = {
    alkali:      { cn: "碱金属",   color: "#f9c8c0" },
    alkaline:    { cn: "碱土金属", color: "#fbd9a8" },
    transition:  { cn: "过渡金属", color: "#fde9b8" },
    post:        { cn: "主族金属", color: "#c9e7cf" },
    metalloid:   { cn: "类金属",   color: "#bfe3dd" },
    nonmetal:    { cn: "非金属",   color: "#bcd9f5" },
    halogen:     { cn: "卤素",     color: "#c8d7f7" },
    noble:       { cn: "稀有气体", color: "#e6d4f5" },
    lanthanide:  { cn: "镧系",     color: "#f5cfe0" },
    actinide:    { cn: "锕系",     color: "#e9c9c9" }
  };

  var E = [
    [1,"H","氢","1.008","nonmetal",1,1,"1","+1","最轻的元素，宇宙中最丰富"],
    [2,"He","氦","4.003","noble",1,18,"2","0","稀有气体，极难发生反应"],
    [3,"Li","锂","6.94","alkali",2,1,"2,1","+1","最轻的金属，质软"],
    [4,"Be","铍","9.012","alkaline",2,2,"2,2","+2","轻而坚硬的金属"],
    [5,"B","硼","10.81","metalloid",2,13,"2,3","+3","类金属，硬度高"],
    [6,"C","碳","12.01","nonmetal",2,14,"2,4","+4 / -4","有机化学的核心元素"],
    [7,"N","氮","14.01","nonmetal",2,15,"2,5","+5 / -3","空气的主要成分"],
    [8,"O","氧","16.00","nonmetal",2,16,"2,6","-2","呼吸与燃烧所必需"],
    [9,"F","氟","19.00","halogen",2,17,"2,7","-1","最活泼的非金属"],
    [10,"Ne","氖","20.18","noble",2,18,"2,8","0","用于霓虹灯管"],
    [11,"Na","钠","22.99","alkali",3,1,"2,8,1","+1","活泼金属，遇水剧烈反应"],
    [12,"Mg","镁","24.31","alkaline",3,2,"2,8,2","+2","燃烧发出耀眼白光"],
    [13,"Al","铝","26.98","post",3,13,"2,8,3","+3","常见轻金属，导电导热"],
    [14,"Si","硅","28.09","metalloid",3,14,"2,8,4","+4","重要的半导体材料"],
    [15,"P","磷","30.97","nonmetal",3,15,"2,8,5","+5 / -3","白磷易燃"],
    [16,"S","硫","32.06","nonmetal",3,16,"2,8,6","+6 / -2","黄色固体，俗称硫磺"],
    [17,"Cl","氯","35.45","halogen",3,17,"2,8,7","-1","黄绿色气体，用于消毒"],
    [18,"Ar","氩","39.95","noble",3,18,"2,8,8","0","惰性保护气"],
    [19,"K","钾","39.10","alkali",4,1,"2,8,8,1","+1","活泼金属，焰色紫色"],
    [20,"Ca","钙","40.08","alkaline",4,2,"2,8,8,2","+2","骨骼和牙齿的主要成分"],
    [21,"Sc","钪","44.96","transition",4,3,"2,8,9,2","+3","轻稀有金属"],
    [22,"Ti","钛","47.87","transition",4,4,"2,8,10,2","+4","强度高、耐腐蚀"],
    [23,"V","钒","50.94","transition",4,5,"2,8,11,2","+5","合金钢添加剂"],
    [24,"Cr","铬","52.00","transition",4,6,"2,8,13,1","+6 / +3","硬度高，镀铬防锈"],
    [25,"Mn","锰","54.94","transition",4,7,"2,8,13,2","+7 / +2","炼钢脱氧剂"],
    [26,"Fe","铁","55.85","transition",4,8,"2,8,14,2","+3 / +2","最常用的金属，黑色金属"],
    [27,"Co","钴","58.93","transition",4,9,"2,8,15,2","+2 / +3","磁性材料"],
    [28,"Ni","镍","58.69","transition",4,10,"2,8,16,2","+2","耐腐蚀，用于电镀"],
    [29,"Cu","铜","63.55","transition",4,11,"2,8,18,1","+2 / +1","紫红色导电导热金属"],
    [30,"Zn","锌","65.38","transition",4,12,"2,8,18,2","+2","银白色，镀锌防锈"],
    [31,"Ga","镓","69.72","post",4,13,"2,8,18,3","+3","熔点低，可在手心熔化"],
    [32,"Ge","锗","72.63","metalloid",4,14,"2,8,18,4","+4","半导体材料"],
    [33,"As","砷","74.92","metalloid",4,15,"2,8,18,5","+3","有毒类金属"],
    [34,"Se","硒","78.97","nonmetal",4,16,"2,8,18,6","+4","半导体，光电材料"],
    [35,"Br","溴","79.90","halogen",4,17,"2,8,18,7","-1","常温下为液态的非金属"],
    [36,"Kr","氪","83.80","noble",4,18,"2,8,18,8","0","稀有气体，用于闪光灯"],
    [37,"Rb","铷","85.47","alkali",5,1,"—","+1","活泼的碱金属"],
    [38,"Sr","锶","87.62","alkaline",5,2,"—","+2","焰色洋红色"],
    [39,"Y","钇","88.91","transition",5,3,"—","+3","稀土金属"],
    [40,"Zr","锆","91.22","transition",5,4,"—","+4","耐腐蚀，核反应堆材料"],
    [41,"Nb","铌","92.91","transition",5,5,"—","+5","超导与合金钢"],
    [42,"Mo","钼","95.95","transition",5,6,"—","+6","高熔点合金钢"],
    [43,"Tc","锝","[98]","transition",5,7,"—","+7","人造放射性元素"],
    [44,"Ru","钌","101.07","transition",5,8,"—","+3","铂族金属"],
    [45,"Rh","铑","102.91","transition",5,9,"—","+3","铂族金属，催化剂"],
    [46,"Pd","钯","106.42","transition",5,10,"—","+2","催化加氢材料"],
    [47,"Ag","银","107.87","transition",5,11,"—","+1","导电导热最好的金属"],
    [48,"Cd","镉","112.41","transition",5,12,"—","+2","重金属，有毒"],
    [49,"In","铟","114.82","post",5,13,"—","+3","软金属，用于显示屏"],
    [50,"Sn","锡","118.71","post",5,14,"—","+4 / +2","马口铁、焊锡"],
    [51,"Sb","锑","121.76","metalloid",5,15,"—","+3","阻燃合金"],
    [52,"Te","碲","127.60","metalloid",5,16,"—","+4","类金属，半导体"],
    [53,"I","碘","126.90","halogen",5,17,"—","-1","紫黑色固体，易升华"],
    [54,"Xe","氙","131.29","noble",5,18,"—","0","稀有气体，可发光"],
    [55,"Cs","铯","132.91","alkali",6,1,"—","+1","极活泼的碱金属"],
    [56,"Ba","钡","137.33","alkaline",6,2,"—","+2","焰色黄绿色"],
    [57,"La","镧","138.91","lanthanide",8,3,"—","+3","镧系元素"],
    [58,"Ce","铈","140.12","lanthanide",8,4,"—","+3 / +4","镧系元素"],
    [59,"Pr","镨","140.91","lanthanide",8,5,"—","+3","镧系元素"],
    [60,"Nd","钕","144.24","lanthanide",8,6,"—","+3","钕铁硼永磁材料"],
    [61,"Pm","钷","[145]","lanthanide",8,7,"—","+3","放射性镧系元素"],
    [62,"Sm","钐","150.36","lanthanide",8,8,"—","+3","稀土永磁材料"],
    [63,"Eu","铕","151.96","lanthanide",8,9,"—","+3","荧光材料"],
    [64,"Gd","钆","157.25","lanthanide",8,10,"—","+3","磁性材料"],
    [65,"Tb","铽","158.93","lanthanide",8,11,"—","+3","发光材料"],
    [66,"Dy","镝","162.50","lanthanide",8,12,"—","+3","稀土永磁材料"],
    [67,"Ho","钬","164.93","lanthanide",8,13,"—","+3","磁性材料"],
    [68,"Er","铒","167.26","lanthanide",8,14,"—","+3","光纤掺杂材料"],
    [69,"Tm","铥","168.93","lanthanide",8,15,"—","+3","稀土金属"],
    [70,"Yb","镱","173.05","lanthanide",8,16,"—","+3","稀土金属"],
    [71,"Lu","镥","174.97","lanthanide",8,17,"—","+3","镧系最后一个"],
    [72,"Hf","铪","178.49","transition",6,4,"—","+4","核反应堆控制棒"],
    [73,"Ta","钽","180.95","transition",6,5,"—","+5","耐腐蚀电容器材料"],
    [74,"W","钨","183.84","transition",6,6,"—","+6","熔点最高的金属，灯丝"],
    [75,"Re","铼","186.21","transition",6,7,"—","+7","高熔点稀有金属"],
    [76,"Os","锇","190.23","transition",6,8,"—","+4","密度最大的金属之一"],
    [77,"Ir","铱","192.22","transition",6,9,"—","+3 / +4","最耐腐蚀的金属"],
    [78,"Pt","铂","195.08","transition",6,10,"—","+2 / +4","贵金属，催化剂"],
    [79,"Au","金","196.97","transition",6,11,"—","+1 / +3","黄色贵金属，延展性好"],
    [80,"Hg","汞","200.59","transition",6,12,"—","+2","常温下为液态的金属"],
    [81,"Tl","铊","204.38","post",6,13,"—","+1 / +3","有毒重金属"],
    [82,"Pb","铅","207.2","post",6,14,"—","+2 / +4","重金属，蓄电池"],
    [83,"Bi","铋","208.98","post",6,15,"—","+3","脆而银白色的金属"],
    [84,"Po","钋","[209]","metalloid",6,16,"—","+2","放射性元素"],
    [85,"At","砹","[210]","halogen",6,17,"—","-1","放射性卤素"],
    [86,"Rn","氡","[222]","noble",6,18,"—","0","放射性稀有气体"],
    [87,"Fr","钫","[223]","alkali",7,1,"—","+1","放射性碱金属"],
    [88,"Ra","镭","[226]","alkaline",7,2,"—","+2","放射性碱土金属"],
    [89,"Ac","锕","[227]","actinide",9,3,"—","+3","放射性锕系"],
    [90,"Th","钍","232.04","actinide",9,4,"—","+4","放射性核燃料"],
    [91,"Pa","镤","231.04","actinide",9,5,"—","+5","放射性元素"],
    [92,"U","铀","238.03","actinide",9,6,"—","+6","核燃料"],
    [93,"Np","镎","[237]","actinide",9,7,"—","+5","人造放射性元素"],
    [94,"Pu","钚","[244]","actinide",9,8,"—","+4","人造放射性核燃料"],
    [95,"Am","镅","[243]","actinide",9,9,"—","+3","人造放射性元素"],
    [96,"Cm","锔","[247]","actinide",9,10,"—","+3","人造放射性元素"],
    [97,"Bk","锫","[247]","actinide",9,11,"—","+3","人造放射性元素"],
    [98,"Cf","锎","[251]","actinide",9,12,"—","+3","人造放射性元素"],
    [99,"Es","锿","[252]","actinide",9,13,"—","+2","人造元素"],
    [100,"Fm","镄","[257]","actinide",9,14,"—","+3","人造元素"],
    [101,"Md","钔","[258]","actinide",9,15,"—","+2","人造元素"],
    [102,"No","锘","[259]","actinide",9,16,"—","+2","人造元素"],
    [103,"Lr","铹","[266]","actinide",9,17,"—","+3","人造锕系"],
    [104,"Rf","鑪","[267]","transition",7,4,"—","+4","人造过渡金属"],
    [105,"Db","𨧀","[268]","transition",7,5,"—","+5","人造元素"],
    [106,"Sg","𨭎","[269]","transition",7,6,"—","+6","人造元素"],
    [107,"Bh","𨨏","[270]","transition",7,7,"—","+7","人造元素"],
    [108,"Hs","𨭆","[277]","transition",7,8,"—","+8","人造元素"],
    [109,"Mt","䥑","[278]","transition",7,9,"—","—","人造元素"],
    [110,"Ds","鐽","[281]","transition",7,10,"—","—","人造元素"],
    [111,"Rg","錀","[282]","transition",7,11,"—","—","人造元素"],
    [112,"Cn","鎶","[285]","transition",7,12,"—","+2","人造元素"],
    [113,"Nh","鉨","[286]","post",7,13,"—","+3","人造元素"],
    [114,"Fl","鈇","[289]","post",7,14,"—","—","人造元素"],
    [115,"Mc","镆","[290]","post",7,15,"—","—","人造元素"],
    [116,"Lv","鉝","[293]","post",7,16,"—","—","人造元素"],
    [117,"Ts","鿬","[294]","halogen",7,17,"—","—","人造元素"],
    [118,"Og","鿫","[294]","noble",7,18,"—","0","人造稀有气体"]
  ];

  function factory(spec, host, api) {
    spec = spec || {};
    api = api || window.SkydiveWidget;
    var box = api.shell(host, spec.title || "元素周期表", "点击元素查看详情");
    var height = Math.max(210, Math.min(300, Math.round(window.innerHeight * 0.26)));
    var cv = api.setupCanvas(box, height);
    var ctx = cv.ctx, W = cv.w, H = cv.h;

    var highlightSet = {};
    (spec.highlight || []).forEach(function (s) { highlightSet[String(s)] = true; });
    var selected = null;   // symbol
    var hovered = null;

    var detailEl = document.createElement("div");
    detailEl.className = "wreadout";
    box.appendChild(detailEl);
    var rowEl = document.createElement("div");
    rowEl.className = "wrow";
    box.appendChild(rowEl);

    function bySym(sym) {
      for (var i = 0; i < E.length; i++) if (E[i][1] === sym) return E[i];
      return null;
    }

    function detailOf(el) {
      if (!el) return null;
      return {
        z: el[0], sym: el[1], name: el[2], mass: el[3],
        category: CAT[el[4]].cn, period: el[5], group: el[6],
        config: el[7], valence: el[8], prop: el[9]
      };
    }

    function renderDetail() {
      var d = detailOf(bySym(selected));
      if (!d) {
        detailEl.innerHTML = "<span>点击元素查看详情</span>";
        return;
      }
      detailEl.innerHTML =
        "<span><b>" + api.esc(d.name) + " " + d.sym + "</b> · 原子序数 " + d.z +
        " · 相对原子质量 " + api.esc(d.mass) + "</span>" +
        "<span>" + api.esc(d.category) + " · 第 " + d.period + " 周期 · 第 " + d.group + " 族</span>" +
        "<span>电子排布 " + api.esc(d.config) + " · 常见化合价 " + api.esc(d.valence) + "</span>" +
        "<span>" + api.esc(d.prop) + "</span>";
    }

    // 布局：18 列 × 7 周期 + 2 f 行；宽、高同时约束缩放，保证镧系/锕系完整可见
    var CW = 30, CH = 24, GAP = 3, F_GAP = 10;
    var BASE_W = 18 * CW + 17 * GAP;
    var BASE_H = 7 * (CH + GAP) + F_GAP + 2 * (CH + GAP);
    function layout() {
      var availW = W - 8, availH = H - 8;
      var scale = Math.min(1, availW / BASE_W, availH / BASE_H);
      var cw = CW * scale, ch = CH * scale, gap = GAP * scale;
      var gridW = 18 * cw + 17 * gap;
      var ox = (W - gridW) / 2;
      var fGap = F_GAP * scale;
      var rows = 7;
      var rowH = ch + gap;
      var totalH = rows * rowH + fGap + 2 * rowH;
      var oy = Math.max(4, (H - totalH) / 2);
      return { cw: cw, ch: ch, gap: gap, ox: ox, oy: oy, rowH: rowH, fGap: fGap, scale: scale };
    }

    function cellRect(el) {
      var L = layout();
      var p = el[5], g = el[6];
      var row = p <= 7 ? p - 1 : (p === 8 ? 7 : 8);
      var ry = L.oy + (p <= 7 ? row * L.rowH : (7 * L.rowH + L.fGap + (p === 9 ? L.rowH : 0)));
      var rx = L.ox + (g - 1) * (L.cw + L.gap);
      return { x: rx, y: ry, w: L.cw, h: L.ch };
    }

    function draw() {
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, W, H);
      var L = layout();
      E.forEach(function (el) {
        var r = cellRect(el);
        var cat = CAT[el[4]];
        ctx.fillStyle = cat.color;
        ctx.beginPath(); ctx.rect(r.x, r.y, r.w, r.h); ctx.fill();
        var isHL = !!highlightSet[el[1]];
        var isSel = selected === el[1];
        var isHov = hovered === el[1];
        ctx.lineWidth = isSel ? 2.4 : (isHL ? 2 : 1);
        ctx.strokeStyle = isSel ? "#e07a2f" : (isHL ? "#2f6bff" : (isHov ? "#8b5cf6" : "#dfe7f8"));
        ctx.stroke();
        // 原子序数
        ctx.fillStyle = "#46587a";
        ctx.font = Math.max(7, 8 * L.scale) + "px -apple-system, PingFang SC, sans-serif";
        ctx.textAlign = "left";
        ctx.fillText(String(el[0]), r.x + 2, r.y + 9 * L.scale + 2);
        // 符号
        ctx.fillStyle = "#16213a";
        ctx.font = "bold " + Math.max(9, 12 * L.scale) + "px -apple-system, PingFang SC, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(el[1], r.x + r.w / 2, r.y + r.h / 2 + 4 * L.scale);
      });
    }

    function hit(px, py) {
      for (var i = 0; i < E.length; i++) {
        var r = cellRect(E[i]);
        if (px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h) return E[i][1];
      }
      return null;
    }

    function pos(ev) {
      var r = cv.canvas.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * (W / r.width), y: (ev.clientY - r.top) * (H / r.height) };
    }

    cv.canvas.addEventListener("pointermove", function (ev) {
      var p = pos(ev);
      var sym = hit(p.x, p.y);
      if (sym !== hovered) { hovered = sym; draw(); }
    });
    cv.canvas.addEventListener("pointerleave", function () { hovered = null; draw(); });
    cv.canvas.addEventListener("pointerdown", function (ev) {
      var p = pos(ev);
      var sym = hit(p.x, p.y);
      if (sym) { selected = sym; renderDetail(); draw(); }
    });

    function click(sym) {
      if (bySym(sym)) { selected = sym; renderDetail(); draw(); }
    }

    function resize() {
      var r = api.resizeCanvas(cv.canvas, Math.max(210, Math.min(300, Math.round(window.innerHeight * 0.26))));
      cv.w = r.w; cv.h = r.h; cv.ctx = r.ctx; W = r.w; H = r.h;
      draw();
    }

    renderDetail();
    draw();

    box.__ptable = {
      elements: E.length,
      click: click,
      selected: function () { return selected; },
      detail: function () { return detailOf(bySym(selected)); },
      highlighted: function () { return Object.keys(highlightSet); },
      rect: function (sym) { var el = bySym(sym); return el ? cellRect(el) : null; }
    };

    return { resize: resize, dispose: function () {} };
  }

  function register() {
    if (window.SkydiveWidgets && typeof window.SkydiveWidgets.register === "function") {
      window.SkydiveWidgets.register("periodic_table", factory);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", register);
  } else { register(); }
})();
