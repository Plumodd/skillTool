---
name: animejs-editor
description: 给本地前端项目接入 Anime.js v5 可视化编辑器（@animatorkit/editor），并按“可编辑源码”规范写动画：装包、配 Vite 插件或独立保存服务器、给每次动画/时间轴写 literal id、在时间轴上调参、把改动保存回源码、构建后验证。当用户提到 Anime.js 编辑器、anime.js editor、@animatorkit/editor、可视化调动画、时间轴调参、动效写回源码、Editor Kit 时使用；纯 CSS 动画、GSAP、Lottie 不适用。
---

# Anime.js 可视化编辑器

编辑器是 Anime.js v5 官方带的浏览器内可视化工具：它跑在你自己的开发服务器里，把代码里的 `animate` / `createTimeline` / `utils.set` / `createLayout` 渲染成时间轴和参数面板，改完直接写回源码文件，不导出 JSON、不复制粘贴。

## 路由

| 用户意图 / 信号 | 先做 | 参考 |
|---|---|---|
| 首次接入、报“没有编辑器” | 判断是否有 Vite，装包后用对应接法 | `references/setup.md#三种接法` |
| 想知道端口、保存服务器怎么起 | Vite 内建保存；非 Vite 走 `npm run editor` | `references/setup.md#端口与保存服务器` |
| 编辑器里看不到某个动画 | 查该调用有没有 literal `id`、是否被 scan.roots 覆盖 | `references/editable-code.md#id-规则` |
| 参数面板是灰的 / 改不动 | 值是函数、变量或计算属性，改成字面量或可编辑工厂 | `references/editable-code.md#可编辑与不可编辑` |
| 保存报 "Not found" / "Several calls" / "Batch refused" | 按顺序查 id、扫描根、重复注册 | `references/verify-troubleshooting.md#排错表` |
| 用了 stagger / onScroll / spring，调不了 | 这些可视化编辑器属 Editor Kit（付费），免费版只播放和保存 | `references/setup.md#editor-kit` |
| 上线要不要带编辑器 | 不要，生产构建必须不带 editor 与 docked 引导 | `references/setup.md#生产隔离` |
| 存了但页面还是老效果 | 保存只写源码，不等构建；查构建监听与缓存 | `references/verify-troubleshooting.md#保存与刷新` |

## 主干流程

1. 侦察项目：读 `package.json` 的 scripts、有没有 `vite.config.*`、入口文件在哪、是否已有 `editor.config.json`。已有接入就复用，不重复装。
2. 装依赖：`npm i -D @animatorkit/editor` 并确保 `animejs` 为 `^5`（编辑器 peer 要求 5.x，v4/v3 语法不兼容）。
3. 接编辑器（二选一，按项目实际）：
   - Vite 项目：在现有 `vite.config.*` 的 `plugins` 数组里合并 `editor()`，用项目原有 dev 命令启动，不另起保存服务器。
   - 非 Vite（PHP、自建服务、静态服务、别的打包器）：`npm pkg set scripts.editor=animejs-editor`，`npm run editor`（默认 7348），并在仅开发用的入口里 `import '@animatorkit/editor'`，位置在创建动画的模块之前。
4. 写 `editor.config.json`，把 `scan.roots` 收窄到真正放动画源码的目录（如 `src`），排除 `dist`、`build`、`assets`，否则重复 id 会让保存歧义、扫描变慢。
5. 给每次注册写 id：动画、setter、时间轴、时间轴的每个子项、layout 及其过渡都要 literal id，风格是带空格的短标题（`'Hero fade'`），不用短横线、不用模板字符串、不用计数器。
6. 把要调的值写成字面量或可编辑工厂，直接写在调用里；不要抽成变量、不要给属性传函数，否则面板拿不到可编辑字段。
7. 时间轴：子项按播放顺序 add，重叠用 position 表达（`'<+=100'`、label），构造结束处必须 `tl.init()`。
8. 打开真实页面地址，选动画→暂停→擦洗→改值→保存，读源码 diff 确认只改了目标参数，回调与相邻改动完好。
9. 保存后等构建完成再刷新，确认效果来自新源码；最后核对生产页面没有 editor 入口、没有 `__docked__` 引导脚本。

## 硬约束

- `animejs` 必须是 5.x；v3 的 `anime({})`、`duration: { ... }` 写法在编辑器里没有对应行。
- 编辑器必须在动画模块之前加载，且 app 与编辑器解析到同一个 animejs 实例，否则面板空白或保存串行。
- 只有 `id` 是 literal 的调用才会出现在编辑器里；运行时拼出来的 id 一律无效。
- 不要在扫描根里放打包产物、备份、示例副本：重复 id 会触发 "Several calls"，整批保存被拒。
- 保存只写源码、不构建、不刷新；不要为了让改动生效去手改构建产物。
- 生产构建禁止携带 editor、保存服务器、docked 引导脚本。
- Editor Kit 的许可校验不许绕过、不许改已安装的编辑器包；被锁时让用户去账号页处理再刷新。
- 端口以实际为准：Vite 走 dev 端口，独立保存服务器默认 7348（不是 7345，7345 是官方在线演示）。

## 环境

- 本机：Node 22 / npm 10；技能自带 `scripts/setup-editor.ps1` 和一份可直接跑的最小 Vite 起手项目 `assets/starter`。
- 一键接入某个项目：`pwsh -File scripts\setup-editor.ps1 -ProjectPath 'D:\path\to\project'`，加 `-ApplyVite` 会自动往 Vite 配置里合并插件，加 `-Start` 装完直接拉起 dev。