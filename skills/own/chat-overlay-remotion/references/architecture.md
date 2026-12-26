# 工程结构与修改入口

## 控制器

- `web/App.tsx`：项目编辑、2K 旧项目迁移、手动时机记录、实拍预览、新建/导入/保存项目、渲染任务状态。
- `web/main.tsx`：控制器入口。
- `web/styles.css`：控制器布局；这里的样式不等于输出画面样式。
- `index.html`、`vite.config.mjs`：Vite 入口与开发服务配置。

## 输出画面

- `src/overlay/ChatOverlay.tsx`：论坛/聊天双模式、预存帖子、逐字输入、发布动画与长列表 spring 自动滚动。
- `src/overlay/ForumPost.tsx`：左右气泡、正文、头像和发布时间；不要添加解释性状态徽章。
- `src/overlay/types.ts`：`mode`、标题字段、`isContext`、`postedLabel`、输入与发布时间等数据模型。
- `src/overlay/schema.ts`：项目 JSON 的 Zod 校验；新增字段时同步更新类型、默认值、迁移和编辑器。
- `src/overlay/defaultProject.ts`：2K 错时空论坛示例和默认玻璃样式。
- `src/Root.tsx`：Remotion composition，预览基准为 2560×1440。
- `src/components/Avatar.tsx`、`src/utils/media.ts`：头像与媒体辅助逻辑。

## 渲染服务

- `server.mjs`：本地服务与 `POST /api/render`；只接受 ProRes，任务结果通过 `/out/` 下载。
- `overlay-renderer.mjs`：以对话框为中心紧密裁剪，保留 32 预览像素透明边距，输出偶数宽高和 ProRes 4444 MOV。
- `render-overlay.mjs`：命令行入口，接收项目 JSON 并打印实际裁剪尺寸。
- `启动控制器.bat`：Windows 首次安装依赖并启动服务的入口。

## 修改顺序

1. 改数据模型时，依次同步 `types.ts`、`schema.ts`、默认项目、旧项目迁移、消息编辑器和渲染组件。
2. 改视觉时，优先改 `ForumPost.tsx` 或 `ChatOverlay.tsx`，不要用控制器 CSS 覆盖输出样式。
3. 改自动滚动时，保持估算高度、帧数和 spring 完全由项目数据决定，避免依赖浏览器实时 DOM 测量。
4. 改裁剪时，同时检查服务接口、CLI、控制器导出说明和实际 FFprobe/Alpha 结果。
5. 不提交 `node_modules/`、`out/`、`dist-web/` 或本地浏览器草稿。

## 验证基线

- `npm run type-check`
- `npm run build`
- 浏览器验证输入、发布、预存保留、自动滚动和纯净输出。
- MOV 应为 ProRes 4444、`yuva444p12le`，Alpha 范围覆盖 0–255，角落完全透明。
