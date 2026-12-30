# LiveBook（活页课本）第三方组件说明

本目录是 AITutorAir 内置的 LiveBook 活页课本组件层，来源：

- 上游仓库：https://github.com/derekfuture/livebook
- 上游快照提交：`ecb0b0a3e5ff5706fd8497951527406bb9ea8e46`（2026-12-26）
- 上游许可证：**CC BY-NC-SA 4.0**（署名—非商业性使用—相同方式共享 4.0 国际）
  - 许可证原文：[`LICENSE`](LICENSE)
  - 法律文本：https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.zh-hans

## 目录内容

| 路径 | 内容 |
| :--- | :--- |
| `dist/` | 用上游源码构建的纯静态网站产物（Vite + Three.js + pdfjs-dist），供 AITutorAir 本地内置浏览器打开；已去掉与互动课本无关的 97 MB 历史长卷 `scroll/` |
| `upstream/src/` | 上游源码快照：`src/lessons/`（240 张活页 + `kit/` 基础互动器材）、`src/live/`、`src/stage/`、`src/book/`、`src/ui/`、`src/world/`、`src/content/` 等 |
| `upstream/docs/design/` | 上游互动设计规范（`QUALITY.md`、`DESIGN-物理.md`、`DESIGN-数学.md` 等） |
| `upstream/package.json`、`vite.config.js`、`index.html` | 上游构建配置，便于后续升级或二次构建 |
| `catalog.json` | 由 `books.json` 生成的 240 张活页目录，供后端按题面匹配课例 |
| `catalog.js` | 轻量前端索引，供白板 `livebook` 组件查课例所属教材与标题 |

## 对上游做的本地修改

1. **构建与裁剪**：用上游 `npm run build` 生成 `dist/`；删除不上传教材 PDF 的 `scroll/` 历史长卷、Worker 部署文件（`_worker.js`、`_routes.json`、`_headers`、`release.json`）；未修改 LiveBook 业务代码。
2. **新增适配层（AITutorAir 自有 Apache-2.0 代码，不在本目录许可证覆盖范围内）**：
   - `tutor/livebook_server.py`：仅监听 `127.0.0.1` 随机端口的静态服务，提供白板与 LiveBook 的同源 HTTP 访问；
   - `tutor/widgets/livebook.js`：白板 `livebook` 互动组件，按课例 id 内嵌打开对应 3D/2D 活页；
   - `tutor/interaction_skills.py` 的 `livebook_matches()` / `livebook_block()`：按题面从 `catalog.json` 匹配课例并注入提示词；
   - `catalog.json` / `catalog.js`：从上游 `books.json` 和活页源码提取的检索目录。
3. **未做**：未修改上游课例、器材组件、Three.js 场景与教材引用文本；未把教材 PDF 或教材照片打包进来（上游本身也不分发 PDF；用户可在 LiveBook 界面导入本地合法持有的 PDF）。

## 许可证与混合分发注意事项

- **LiveBook 部分**（本目录 `dist/`、`upstream/`、`catalog.*` 及其任何改编）继续按 **CC BY-NC-SA 4.0** 许可：
  - **署名**：保留原作者 `derekfuture` 与上游链接、许可证链接；
  - **非商业性使用**：不得将本目录内容用于商业目的；
  - **相同方式共享**：如修改 LiveBook 源码/课例/组件，修改后的 LiveBook 衍生部分必须以相同许可证发布；
  - 不再附加其它法律限制。
- **AITutorAir 自有代码**继续按 **Apache-2.0** 发布（根目录 `LICENSE`）。`tutor/livebook/` 是独立第三方组件目录，不与 Apache-2.0 代码合并为单一许可作品；但**包含本目录的整包/安装包属于包含非商业组件，整体不得商用**。如未来需要商用，请移除整个 `tutor/livebook/` 目录并关闭 `livebook` 组件（或联系 LiveBook 作者获得商业授权）。
- 教材内容版权归人民教育出版社等原权利人所有；本目录只包含互动实验代码与教材引文，不包含教材 PDF 扫描页。请在合法持有教材的前提下导入本地 PDF。