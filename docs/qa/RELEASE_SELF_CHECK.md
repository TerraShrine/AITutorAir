# AITutorAir release self-check — authoritative checklist

**Status:** authoritative for every release (v0.1.0-r11 onwards; r12 版增补 A12–A16 / B7 / F13). · **Owner:** release author + independent reviewer.
**语言 / Language:** this checklist is bilingual at the heading level; reports may be written in English, Chinese or both, as long as every item is marked.

> 这份清单把前几轮用户提出的所有自查要求（真窗口多尺寸几何/像素自检、右侧单题题干区域、会话连续性、静默抓图与预思考、沉浸式课堂与互动组件、对外素材一致性、发布与合规）固化成一个**发布门禁**。
> 以后每次 release 都必须附带一份按本清单逐项标注的**自查报告**（`docs/qa/reports/vX.Y.Z-rN.md`），报告不存在或任一项为 FAIL 时不得 release。
> **用户新指令优先：** 若某次用户的新指令与某条自查原则冲突，按用户新指令执行，但必须在报告里写明「豁免项 / 用户新指令原文 / 原因 / 补偿措施」，不得静默跳过。

---

## 1. 阻塞规则（Blocking rules）

1. **没有自查报告 = 不能 release。** 报告路径固定为 `docs/qa/reports/<tag>.md`（例如 `docs/qa/reports/v0.1.0-r11.md`），并在对应 `docs/release_notes/<tag>.md` 顶部链接。
2. **任一 P0 项为 FAIL = 不能 release。** 任何标了 `P0` 的条目（下面每节以 **P0** 标注）失败即阻塞；P1/P2 失败必须在报告里写明原因与后续计划，由负责人显式签字改为「已知局限」才可 release。
3. **门禁不通过 = 不能 release。**
   - UI 门禁 `tools/r11_ui_gate.py --run`（或其后继）必须输出 `GATE RESULT: PASS`，报告 `docs/launch/evidence/*_ui_gate_report.json` 中 `"pass": true` 且失败项为 0；
   - 对外截图复扫 `--scan` 必须 PASS；
   - 一键自检 `tools/release_self_check.py --tag <tag>` 必须 `RESULT: PASS` 并写出 `docs/qa/reports/<tag>.evidence.json`。
4. **测试不过 = 不能 release。** 核心测试全部 PASS；存在失败必须先判定是「本次回归」还是「历史陈旧测试」——只有在基线提交（上一版）上复跑同样失败、且在报告中如实披露，才允许放行为已知问题；本次引入的新失败一律阻塞。
5. **独立审核未 PASS = 不能 release。** 独立审核（只读、不共享实现者上下文）报告必须存档在 `docs/qa/reports/<tag>_audit.md`；有阻断项必须修复后复审。
6. **对外素材不可追溯 = 不能 release。** 每张对外图 / demo 必须能说清由哪个脚本从哪些真实截图确定性生成，证据写入 `docs/launch/evidence/`；媒体尺寸、大小、帧数/时长、版本必须记录在案。
7. **发布顺序（不得颠倒）：** 代码 + 文档 + 素材 → 测试 PASS → 独立审核 PASS → commit → `git tag` → push `main` + tag（禁止 force push）→ 发布 release 并传附件 → 更新 About / topics / social preview → 线上核对（README、release、asset 链接 200）。之后只允许补 docs/QA 的普通提交，不移动已发布 tag。
8. **失败即阻塞的兜底：** 任何人工目检（截图/大图/小图）发现的裁切、遮挡、裁错题、白板被清空、旧版残留，即使自动化门禁没抓到，也按 FAIL 处理——并应补一条自动化断言防回归。

---

## 2. 豁免规则（Exemption rules）

- 只有**用户的新指令**或**平台硬限制**（如 GitHub 无对应 API、宿主机无法外接摄像头）才能豁免；开发者不能自行豁免 P0。
- 豁免必须记录在报告「豁免与已知局限」表：`条目编号 | 原要求 | 豁免依据（用户原话/平台限制） | 影响面 | 补偿措施/替代证据 | 负责人 | 日期`。
- 被用户新指令覆盖的旧条目要在报告里标 `N/A（被用户新指令覆盖）`，而不是简单删除；下一次用户恢复要求时应恢复检查。
- 历史遗留且本次未触碰的文件（如旧轮次文档/旧截图）允许保留，但不得被新版本对外链接引用；报告里列出「已知历史残留，不对外」。

---

## 3. 如何使用（How to run / where things live）

| 用途 | 命令 / 路径 |
| :--- | :--- |
| 权威清单（本文件） | `docs/qa/RELEASE_SELF_CHECK.md` |
| 某版本自查报告 | `docs/qa/reports/<tag>.md`（+ `<tag>_audit.md` 独立审核 + `<tag>.evidence.json` 机器证据） |
| 一键自检（版本/报告/门禁/素材/禁用词/链接） | `.venv/bin/python tools/release_self_check.py --tag v0.1.0-r11`（可加 `--run-tests`、`--run-gate`） |
| 真打包 App 多尺寸 UI 门禁 | `QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tools/r11_ui_gate.py --run` |
| 对外截图复扫 | `.venv/bin/python tools/r11_ui_gate.py --scan docs/screenshots/aitutorair_r11_classroom_teach_ask.png docs/screenshots/aitutorair_r11_classroom_grade_quiz.png docs/screenshots/aitutorair_r11_standby_silent.png` |
| r11 功能自检 | `tutor/test_r12_crop.py`、`tutor/test_r12_session.py`、`tutor/test_r12_prethink.py`、`tutor/test_round3_ui.py`、`tutor/test_classroom_r10.py`、`tutor/test_quiz_card_r10.py` … |
| 截图生成 | `tools/make_r11_screens.py`（真实打包 App 离屏、合成卷面、无真实照片） |
| 素材生成（Pillow + OpenCV 确定性绘制） | `tools/build_launch_assets_r11.py` |
| 门禁 / 素材证据 | `docs/launch/evidence/` |
| 发布说明 | `docs/release_notes/<tag>.md`、`CHANGELOG.md` |
| 发布文案 | `docs/launch/<tag>_launch_kit.md`、`press_kit.md`、`press_release.md`、`github_about.md`、`docs/launch/README.md` |

> 注：`tools/` 与 `docs/screenshots/` 在 `.gitignore` 中有忽略规则，发布提交需 `git add -f`（截图 PNG、工具脚本、场景 JSON 为有意入库；`*.dump.json` 探针 dump 不进仓库）。
> 新版本若沿用 r11 的脚本名（`r11_ui_gate.py` 等），应在下一版改名/复制为通用名或以 tag 参数化，保持「每一步都可复现」。

---

## 4. 可勾选 Checklist

> 标记说明：**[P0]** = 失败即阻塞发布；**[P1]** = 须在报告说明；**[P2]** = 建议项。
> 每条勾选后面括注证据路径（报告或 evidence JSON / 截图 / 测试文件名）。

### A. 真实打包 App 多尺寸 GUI 与几何/像素自检 [P0]

- [ ] A1 用**真实打包 App**（`tutor/build/AITutorAir.app` / `/Applications/AITutorAir.app` 的 launcher，而不是只跑 `board.py` 或离屏控件）启动并截图；Info.plist 版本号与本次发布一致。（证据：gate 报告 `app` 字段、`build_board_app.sh` 版本、`Info.plist`）
- [ ] A2 覆盖至少这些窗口尺寸：**1440×900、1512×982、1600×1000、2400×1080、1000×820**，另加 1000×902 / 1000×920 / 1000×1000 / 1000×1068（r11 共 9 种）；关键尺寸上跑全部场景（classroom / grade / standby / solving_ms）。
- [ ] A3 几何断言（每个尺寸）：左侧实时画面、摄像头行、状态机卡、右侧题干区、白板三卡都在窗口/容器内，无溢出、无内部滚动（`rail_scroll_max == 0`）。
- [ ] A4 文字断言：控件/按钮/复选框/提示文字按 `sizeHint`/字体度量核对，**不截断、无异常省略号**（elided 只在允许的标签列且可见文本完整）；字号可读（不压成小字）。
- [ ] A5 中缝不被挤窄：rail 宽度 ≥ 300 px（1000 宽窗口）、状态机卡 ≥ 280 px 宽且 ≥ 296 高、行高 ≥ 30 px；三段布局在 1000×820 仍成立。
- [ ] A6 顶部**窗口置顶复选框**、**暂停 / 错误按钮**、**输入提示**（如「直接说问题或补充…」/「说「加特林」唤醒 · 「结束」收尾」）完整显示且可操作（在 rail 内、未被截字、可点击），三按钮同行不换行/不挤压。
- [ ] A7 白板互动组件**完整位于视口/容器内**：组件自身 `scrollH == clientH`、无祖先 `overflow: hidden/clip/auto/scroll` 裁切、全部控件（含底部 θ 滑块、A/ω/φ 滑块、复位按钮）在组件矩形内、无 JS 错误。
- [ ] A8 状态机**双线 10 节点、15 条可见边**全部画出且清晰：前台线（待命/收音/转写/解答/白板/完成）、后台线（静默准备/已备思路）、全局（暂停/错误）；每条边有耗时标签（实测 ms，无数据时如实显示占位文案）；矢量 icon 在大图（2× stateflow_big）、中缝原尺寸（stateflow_rail）与整窗截图里都完整、无裁切、无遮挡、无穿字。
- [ ] A9 像素探针：状态机右列（后台节点/标签）有墨迹、底部（暂停/错误）有墨迹、最右 2 px 列无“被裁到半字”的暗像素；右侧题干区有且只有当前单题。
- [ ] A10 白板正文非空（standby 场景也保留上一题，不空白）；三张对外整窗截图 `--scan` PASS。
- [ ] A11 门禁失败必须阻塞：脚本以非 0 退出且报告 `pass=false`；不得只打印警告。（检查 `tools/r11_ui_gate.py` 的 `raise SystemExit` 路径）
- [ ] A12 **禁止 `web=None` 假通过**：白板 DOM 探针缺失（`gate.web` 为空/`web_raw=None`）必须直接 FAIL，不得用 `if web:` 跳过“白板正文非空/互动组件挂载”等断言；每次离屏运行必须使用**隔离的 HOME / XDG_CONFIG_HOME / XDG_CACHE_HOME / XDG_DATA_HOME 与独立 Chromium `--user-data-dir`**，保证真实 `AITutorAir.app` 正在运行时门禁仍能正常渲染（用户实测漏洞，r12 修复）。瞬时渲染失败允许在同一场景用全新隔离目录重跑（至多 3 次），但绝不允许降级断言或把空白算 PASS；demo 注入必须等 `board.html loadFinished` 后再执行，截图必须在探针之后延迟重绘再抓取（截图与 DOM 同帧）。
- [ ] A13 **关键内容在截图视口内可见**（不是只查 DOM 存在）：课堂/待命/解答场景的 `教 / 问 / 同学·小π` 标记胶囊、批改场景的 `批改 / 错因 / 下一步` 标记胶囊，按真实 Range/元素几何必须落在白板截图视口内；互动组件矩形必须 `inView`（完整可见、不被滚出/裁切）；白板必须满足 `fitOneScreen.fits == true`（`scrollHeight <= clientHeight`）。
- [ ] A14 **短窗口一屏布局**：1440×900、1512×982、1000×902、1000×820 下不得把题干/教学开头滚出视野只留底部组件或半行同学小π；必须通过分级密度（normal → compact → tight → 双栏 → ultra → micro + 画布高度上限）与智能滚动（一屏放得下回顶部，放不下才滚最新）保证教→问→练→批与互动组件同屏完整可见；场景脚本不得再无脑 `scrollTop = scrollHeight`。门禁覆盖尺寸须包含 1440×900、1512×982、1000×902 的全场景。
- [ ] A15 状态机全局节点（暂停 / 错误）**文字标签完整**：底部“错误”节点必须显示“错误”文字与副标题（非 error 状态默认“异常提示”，error 状态显示真实异常摘要），不得只剩三角 icon；门禁核对 `global_label_room_px >= global_label_max_px`。
- [ ] A16 顶栏 `模型 / 语言…` 入口**可见、可点、提示完整**：`ClickableLabel` 实际在窗口内（`onscreen`）、`enabled=true`、有 `clicked → _open_config_dialog` 连接，tooltip 长度 ≥ 8 且说明服务商/API Key/Base URL/模型名/语言（⌘,）；省略号只能出现在文字本身，不能是控件被裁。

### B. 右侧「识别出的题干区域」：单题裁图 [P0]

- [ ] B1 只显示**当前单题**的一整块完整题区（含题号/条件/选项/小问），**不得**整页、不得多题合并、不得只截半题。
- [ ] B2 空白（ink < 0.0025）、全暗/手指遮挡（dark ratio > 0.25 或最大暗块 > 0.12）、倾斜/透视、近正方形（0.85–1.18）、整页（b/w 或 b/h > 0.92）、多题合并（b/h > 0.72）都必须被拒绝或降级，而不是误报为「已定位完整题块」。
- [ ] B3 遮挡/倾斜时回退到上次好裁图（`fallback_last`），并**如实显示徽标/状态文案**；空白/无块时显示提示而非旧题图。
- [ ] B4 换题（题号变化）后区域跟随新题，**不得停留在旧题**；`observe` 成功后更新焦点题号；TTL 到期回到中性状态。
- [ ] B5 有测试证据与成功率：`tutor/test_r12_crop.py` 等，覆盖多角度/多题/换题/遮挡/空白/失败→重试→恢复；报告写明样本量与合成版式数量（样本少时如实写「局限」）。
- [ ] B6 整窗截图里右侧区域为自写合成卷面的单题（第 7 题）裁图，不是整页 7–13 题，且不是真实学生作业。
- [ ] B7 右侧「识别出的题干区域」面板适配：裁图必须真实绘制（`region_has_pixmap=true`，不是空白占位/纯灰底）；宽屏（如 1512×982）下用白纸卡片 + 细边框/阴影居中呈现，**等比放大到可用宽度**（`KeepAspectRatio`，不拉伸、不二次裁切），并显示题号小标（`第 N 题 · 题干区域`）；不得只占顶部一条、下面大片空白灰底。真实照片裁图须保持清晰（不糊、不压扁）。

### C. 会话连续性：未「结束」前白板只追加不清空 [P0]

- [ ] C1 未说「结束」、未手动清空前，新问题与追问在**同一看板追加**，旧题块、旧讲解、旧互动图均保留；可上下回看。
- [ ] C2 **不得整页刷新清空**；`render` 的默认行为不再是无条件替换；只有「结束」/手动清空（`mode=clear`）才 clear 并可回到占位。
- [ ] C3 loading 只在末尾挂轻量思考占位，不遮/不顶替旧内容；**streaming 流式分片**只写末尾临时块（`.stream-live`），final 落地时临时块被最终块替换、不重复；**error** 不清旧白板（错误提示追加/显示在旁）。
- [ ] C4 连续多题 + 追问的上下文测试：`tutor/test_r12_session.py`（含流式分片用例）PASS；跨题引用（「上面第二题」）历史题干仍在上下文（`_build_messages` 测试）。
- [ ] C5 白板在 standby 时保留上一题讲解（`aitutorair_r11_standby_silent.png` 可见），不做成空白页。

### D. 静默抓图与预思考加速 [P0]

- [ ] D1 待机（standby）期间持续抓帧 + 题面/ROI 识别 + 预生成思路/互动草稿缓存；缓存按题号（归一化）匹配，识别到题号但未命中不误命中。
- [ ] D2 开口/唤醒立即复用 `standby_frame` 与预思考缓存：命中时跳过冷抓图（`select_frame` 0 次、抓图等待 0 ms），冷路径承担固定抓图等待（≈350 ms 设定）。
- [ ] D3 逐请求记录 `frame_source`（`standby_cache` / `fresh_select`）与 `timing{frame_s, first_s}`、命中/未中统计、首提示事件与首 token 对比。
- [ ] D4 有**可复现基准**与回归测试：`tutor/test_r12_prethink.py`（离线假模型 120 ms + 冷抓图 350 ms、各 3 次中位数），输出落盘 `docs/launch/evidence/r11_prethink_harness.json`；断言暖/冷差异（≥200 ms）并打印命中率。
- [ ] D5 **如实注明**：离线假模型数据的首 token 绝对值含线程启动常数、随机器负载浮动（复跑区间写入报告）；真实模型/音频端到端首响仍待真机量化（或提供真机实测数据）。
- [ ] D6 状态机上有「预」/已备思路角标、静默准备状态与边耗时标签（真实事件驱动，不是静态图）。

### E. 课堂与互动（r10/r11 能力不回归） [P0]

- [ ] E1 33 种离线互动组件（含 `quiz_card`）可注册、可在白板选中/挂载、无脚本错误（`test_widget_routing.py`、`test_board_widgets_r9_all.py`、`test_quiz_card_r10.py`）。
- [ ] E2 课堂环路 **教 → 问 → 练 → 批** 正常：教给提示并收一个可回答的问题；问后推进；练给同考点变式；批给【批改】【错因】【下一步】且不泄漏最终答案（`test_classroom_r10.py` 122/122）。
- [ ] E3 AI 同学·小π：教/复习轮可出现一句同伴误解，批改/练习轮不出现（测试覆盖）。
- [ ] E4 学习者记忆 L1/L2/L3 与当天批改记录、间隔复习生效（`learner_memory` 测试）。
- [ ] E5 一屏布局与互动控件可操作：互动组件滑块/按钮在视口内可点（`test_one_screen_layout.py`、`test_round3_ui.py`、`test_simulation_round9.py`）。
- [ ] E6 截图/demo 必须表达沉浸式课堂（教·问·同学小π·互动组件；批改/错因/下一步 + quiz_card 已判红绿）和静默 standby 卖点（已备思路(3)、静默准备、白板保留）。

### F. 对外素材检查（用户特别要求「把这些素材加到自查清单」） [P0]

- [ ] F1 **版本与文件名一致**：`README.md`、`README.zh-CN.md`、`CHANGELOG.md`、`llms.txt`、`CITATION.cff`、`pyproject.toml`、`docs/release_notes/<tag>.md`、`docs/launch/<rn>_launch_kit.md`、`press_kit.md`、`press_release.md`、`github_about.md`、`share_links.md`、`faq*.md`、`launch_kit_*.md`、`outreach_playbook.md`、`7_day_launch_plan.md` 全部指向最新 tag 与最新文件名；旧版素材文件保留在磁盘但不被新文档引用。
- [ ] F2 **素材集合齐备**：rNN 整窗截图 ≥3（classroom / grade / standby）、状态机大图 + 中缝原尺寸、demo GIF + MP4、social preview 1280×640、3 张社交卡（wide 1600×900 / square 1080 / vertical 中文 1242×1660）、press kit zip、evidence JSON 均存在。
- [ ] F3 **截图与 demo 卖点**：必须体现沉浸式课堂（教→问→练→批、AI 同学·小π、当场批改 quiz_card 红绿、互动组件完整）；必须体现静默 standby（静默准备 / 已备思路 / 白板保留）；状态机在小图（中缝）和大图（2×）都清晰完整（10 节点 15 边 + ms）。
- [ ] F4 **隐私**：不得用真实学生作业/照片/姓名/学号/真实摄像头画面；一律自写合成卷面（脚本可复现）；截图与 demo 用 `AI_FUZHU_NO_PREVIEW_CACHE=1` 屏蔽旧摄像头缓存。
- [ ] F5 **旧内部名**：对外文档/素材/公开提交文件中不得出现旧项目代号（M 开头）或旧轮次代号（字母 K + 数字 2）等内部称谓——由 `tools/release_self_check.py` 的禁用词扫描强制；源码内部 docstring 若历史残留需列入「已知历史残留，不对外」。
- [ ] F6 **公开文档口径**：只写产品功能与技术事实，不写个人心理活动、敏感内容、去敏感规则；作者口径为「复旦大学附属中学（复旦附中）+ 热爱数学」；项目图标在 README 顶部，**不混个人头像**。
- [ ] F7 **语言**：英文用正式书面语（尽量英式拼写：behaviour / licence / colour…），中英文版本互相对应、数字一致；中文 README 与英文 README 同构。
- [ ] F8 **素材确定性**：所有图/表/GIF/MP4 由 Pillow + OpenCV 等确定性脚本生成，**不使用任何生成式像素图像模型**；生成脚本与输入截图写入 evidence。
- [ ] F9 **链接可达**：README/README.zh-CN/release notes/press kit 中的相对链接在仓库里真实存在；线上 raw 链接抽查 200（截图、demo GIF/MP4、证据 JSON）。
- [ ] F10 **媒体证据记录在案**：demo GIF（像素、帧数、时长、字节）、MP4（像素、fps、时长、字节）、social preview/cards（像素）、截图（像素、字节、sha256 可选）写入 `docs/qa/reports/<tag>.evidence.json` 与 `docs/launch/evidence/*`。
- [ ] F11 清理本机路径：公开提交的 JSON/MD/脚本中不得含 `/Users/<name>/…` 绝对路径（场景文件用仓库相对路径；证据里只写相对路径）。
- [ ] F12 不含 `*.dump.json`、`.venv`、密钥、token、`.env`、个人配置。
- [ ] F13 **对外截图必须一屏完整表达卖点**：整窗截图里教→问→同学小π→互动组件（classroom/standby）与批改→错因→下一步→quiz_card 红绿对照（grade）必须同屏完整可见，不能只截到底部互动图/半行同学小π；截图尺寸须覆盖用户实机短窗口（1440×900 等），且截图为探针之后的重绘同帧，不含空白占位/旧占位文字。

### G. 发布与合规 [P0]

- [ ] G1 版本号一致：App `Info.plist`（`CFBundleShortVersionString` / `CFBundleVersion`）、`pyproject.toml`、`CITATION.cff`、`llms.txt`、README badge、`CHANGELOG.md` 顶部、`docs/release_notes/<tag>.md`、git tag、GitHub Release 标题/正文 —— 逐项核对一致。
- [ ] G2 App 已重新构建并安装（`bash tutor/build_board_app.sh`），`plutil -lint` OK；重建后的 App 冒烟跑过一次（gate 或 dump）。
- [ ] G3 GitHub 线上核对：tag 存在、Release 已 Publish（非草稿）、附件名/大小正确、About description（≤200 字符）/homepage/20 个 topics、social preview 为新图；若通过页面手工设置需记录状态。
- [ ] G4 纯离线 / 无 CDN：核心流程不联网、不注册，进度只存本机；KaTeX 等静态资源本地打包（无 CDN 引用）；BYOK 模型密钥本地存储、不写进仓库/对话。
- [ ] G5 模型约束：按用户要求只用 **DeepSeek-V4.1 flash**，不得引入其他模型；文档中不得把其他模型写成默认推荐。
- [ ] G6 许可证与第三方声明：`LICENSE`（Apache-2.0）、`THIRD_PARTY_NOTICES.md` 与所用开源组件一致；与 OpenMAIC/DeepTutor 的「仅对照、无上游代码、非背书」声明保留。
- [ ] G7 公开安全扫描：diff 中无密钥/token/私钥/高熵串，无个人路径、无学生信息；`.gitignore` 被 `-f` 绕过的文件均为有意入库（工具/截图），报告里列出清单。
- [ ] G8 测试与审核：核心测试 PASS（含新增测试）；独立审核报告 `docs/qa/reports/<tag>_audit.md` PASS；非阻断问题逐条处理或列入已知局限。
- [ ] G9 遗留局限如实披露：测试失败（历史陈旧）、离线/真机差距、样本量不足、平台限制等必须写进 release notes 与自查报告，不得淡化或省略。
- [ ] G10 发布顺序与 git 规则：先 commit，再 tag，再 push `main` + tag 到 `aitora`（`GIT_SSH_COMMAND="ssh -i ~/.ssh/id_ed25519_terrashrine -o IdentitiesOnly=yes -o BatchMode=yes"`），**禁止 force push**；发布后不再移动 tag。
- [ ] G11 新版本必须改名（素材/证据文件带版本号，避免与旧版混淆）；打印/导出类资料不带页码（如适用）。

---

## 5. 自查报告模板（Report template）

> 复制为 `docs/qa/reports/<tag>.md` 填写。语言可中可英，但每条必须给结论与证据。

```markdown
# AITutorAir <tag> — release self-check report

**日期 / Date:** YYYY-MM-DD · **App 版本 / App version:** X.Y.Z (build N) · **commit:** `<sha>` · **tag:** `<tag>`
**清单版本 / Checklist:** docs/qa/RELEASE_SELF_CHECK.md（<git sha or date>）
**结论 / Verdict:** PASS | PASS with exemptions | FAIL（不得 release）

## 0. 摘要（Summary）
- 一句话结论；阻塞项 0；豁免 n 条；已知局限 m 条。

## 1. 逐项核对（Item-by-item）
| 编号 | 结论 (PASS/FAIL/N/A) | 证据（路径 / 命令输出 / 数字） | 备注 |
| :--- | :--- | :--- | :--- |
| A1 | PASS | `docs/launch/evidence/<rn>_ui_gate_report.json`（app 字段、pass: true） | |
| … | | | |

（可按节用多张表；A–G 所有条目都要出现。）

## 2. 关键实测数据（Measured）
- 门禁：N 组，失败 0；尺寸列表…
- 截图复扫：PASS (N)
- 功能/性能：…（数字 + 引用 evidence 文件）
- 测试：X/Y PASS；失败项及基线复跑结论
- 独立审核：PASS / FAIL，链接 `docs/qa/reports/<tag>_audit.md`

## 3. 对外素材清单与证据（Assets & provenance）
| 素材 | 路径 | 尺寸/帧数/时长/字节 | 生成脚本 | 证据 JSON |
| :--- | :--- | :--- | :--- | :--- |

## 4. 豁免与已知局限（Exemptions & known limitations）
| 编号 | 原要求 | 豁免依据（用户原话/平台限制） | 影响面 | 补偿措施 | 负责人 | 日期 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
（无则写 None。）

## 5. 发布核对（Release checklist）
- [ ] 报告存在并被 `docs/release_notes/<tag>.md` 链接
- [ ] `tools/release_self_check.py --tag <tag>` → RESULT: PASS（证据 `docs/qa/reports/<tag>.evidence.json`）
- [ ] commit / tag / push（不 force）；Release 已发布且附件齐；About/topics/social preview 已核对
- [ ] 线上链接抽查 200

## 6. 签署（Sign-off）
- 实现者：<name/agent>，日期
- 独立审核：<name/agent>，日期，结论
```

---

## 6. 证据清单约定（Evidence conventions）

| 证据 | 路径 |
| :--- | :--- |
| UI 门禁报告（多尺寸×场景，几何 + 像素） | `docs/launch/evidence/<rn>_ui_gate_report.json` |
| 对外截图 + 探针 dump | `docs/screenshots/aitutorair_<rn>_*.png`（+ 本地 `.png.dump.json`，不入库） |
| 素材构建证据（尺寸/来源/脚本） | `docs/launch/evidence/launch_assets_<rn>_build.json` |
| 预思考基准原始时序 | `docs/launch/evidence/<rn>_prethink_harness.json` |
| 一键自检机器证据 | `docs/qa/reports/<tag>.evidence.json` |
| 独立审核报告 | `docs/qa/reports/<tag>_audit.md` |
| 发布说明 / CHANGELOG | `docs/release_notes/<tag>.md` / `CHANGELOG.md` |
| 本地性能基准（如适用） | `docs/launch/local_500ms_benchmark.json` 等 |

---

## 7. 历史版本（Reports）

| 版本 | 自查报告 | 独立审核 | 备注 |
| :--- | :--- | :--- | :--- |
| v0.1.0-r12 | [`reports/v0.1.0-r12.md`](reports/v0.1.0-r12.md) | [`reports/v0.1.0-r12_audit.md`](reports/v0.1.0-r12_audit.md) | 补丁版：门禁假通过/短窗口一屏/错误标签/右侧题干面板/顶栏入口 5 项实测修复；清单增补 A12–A16、B7、F13 |
| v0.1.0-r11 | [`reports/v0.1.0-r11.md`](reports/v0.1.0-r11.md) | [`reports/v0.1.0-r11_audit.md`](reports/v0.1.0-r11_audit.md) | 本清单首次回填（r12 增补后仍保留历史记录） |
| v0.1.0-r10 及更早 | —（当时未固化为统一清单） | 见历史审核文档 | 旧证据见 `docs/launch/evidence/`、`docs/独立审核报告_*.md` |
