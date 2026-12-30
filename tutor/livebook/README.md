# LiveBook 活页课本（内置互动组件层）

AITutorAir 已内置 LiveBook 的完整互动课本运行时与源码快照：

- **33 册人教版教材目录**，**240 张可见活页**：物理 101、化学 75、数学 12、地理 32、英语 20；
- **3D/2D 互动组件与基础器材库**：`upstream/src/lessons/kit/`（约 200 个器材/图表/步骤/预测/记录/读数模块）以及 240 个课例；
- **完整互动方法**：先预测（可跳过、不判错）→ 动手拖拽/点击 → 步骤栏 → 实时读数与数据表/图像 → 错误操作后果 → 结论与全部重来；
- **纯离线运行**：AITutorAir 启动时在 `127.0.0.1` 随机端口启动本地静态服务，白板中的 `livebook` 组件和“活页实验室”按钮都从本机加载，不联网。

## 使用方式

1. **按题自动出活页**：模型按题面匹配到课例后输出：

   ```json
   {"type":"livebook","title":"探究加速度与力、质量的关系","lesson":"newtoncart","book":"wuli-hs1","subject":"物理","note":"拖垫块平衡阻力→只改拉力→只改质量→纸带打点"}
   ```

   白板 `tutor/widgets/livebook.js` 会显示活页卡片，点「打开互动实验」即在卡片内嵌运行完整 3D/2D 实验，点「全屏打开」进入书架覆盖层。

2. **手动浏览全部 240 张活页**：点击白板右上角「活页实验室」，打开 33 册教材书架；活页课本内支持导入本地合法持有的 PDF 教材。

## 匹配与检索

`catalog.json` 中每条活页包含 `id / title / subject / book / book_title / fig / summary / keywords / search_text`。  
`interaction_skills.livebook_matches(question, subject)` 用中文 2-gram + 标题/章节加权匹配，把前 3 个候选注入模型提示词；模型必须原样抄 `lesson` 和 `book`，不得编造。

## 开发与升级

- 上游仓库：https://github.com/derekfuture/livebook
- 源码快照在 `upstream/`，构建配置齐全；在 `upstream/` 中安装 Node >= 22.13、`npm install` 后可重新 `npm run build` 更新 `dist/`（需要上游未随包分发的教材封面/音频等资源时从上游获取）。
- 运行 `python3 tutor/livebook_server.py` 不会单独启动服务，它由 `tutor/board.py` 自动调用 `ensure_server()`；离线测试可直接导入 `livebook_server` 验证 HTTP 路由。

许可证与署名要求见 [`NOTICE.md`](NOTICE.md) 与 [`LICENSE`](LICENSE)。**本目录为 CC BY-NC-SA 4.0 第三方组件：仅限非商业使用、需署名、修改 LiveBook 部分需相同方式共享。**