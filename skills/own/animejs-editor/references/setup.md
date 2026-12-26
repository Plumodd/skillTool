# 接入与配置

## 版本矩阵

| 版本 | Vite 插件 | 非 Vite 的页面导入 |
|---|---|---|
| 免费版 `@animatorkit/editor` | `@animatorkit/editor/vite` | `import '@animatorkit/editor'` |
| Editor Kit `@animatorkit/editor-kit` | `@animatorkit/editor/vite`（同一个插件，装了 Kit 自动加载） | `import '@animatorkit/editor-kit'` |

页面里调 `editor.config()` 时，两种版本都从 `'@animatorkit/editor'` 导入。

依赖要求：`animejs@^5.0.0` 必需；`vite@>=5`、`three@>=0.150`、`@types/three` 为可选 peer。当前安装版本：editor 1.1.0 / animejs 5.0.1。

## 三种接法

### 一、Vite 项目（优先）

```js
// vite.config.js —— 合并进已有 plugins，不要覆盖
import { defineConfig } from 'vite';
import editor from '@animatorkit/editor/vite';

export default defineConfig({ plugins: [editor()] });
```

- 插件在页面模块之前注入编辑器，保存和 docked 模式都走 Vite 自己的端口。
- 不要另外起保存服务器，也不要再写 boot 标签。
- `vite preview` 与生产构建不会加载编辑器。
- HMR：替换前先把旧的 scope / 实例 revert 掉，避免同一个动画注册两次；页面无法干净替换时改为整页刷新。

### 二、其它服务器（PHP、自建服务、静态服务、别的打包器）

保留原来的 app server 不动，另外起保存服务器：

```powershell
npm pkg set scripts.editor=animejs-editor   # npx @animatorkit/editor 也会自动加这条
npm run editor            # 默认 7348
npm run editor 7349       # 换端口
```

页面侧只加一个开发专用入口，且必须在动画模块之前：

```js
// 只在开发页面加载，生产页面不要引
import '@animatorkit/editor'; // Editor Kit: '@animatorkit/editor-kit'
```

独立 dev bundle 要把 `animejs` 和 `@animatorkit/editor/tweaks/` 外部化到与 app 相同的浏览器 URL，否则两边不是同一个实例。

Docked 模式（页面嵌在编辑器旁边）：在开发页 `<head>` 最前面，模块脚本和热更新客户端之前，加一条 classic script，端口填实际保存端口：

```html
<script src="http://localhost:7348/__docked__/iframe.js"></script>
```

### 三、无打包的浏览器 ES 模块

按第二种起保存服务器，页面用 import map：

```html
<script type="importmap">
{
  "imports": {
    "@animatorkit/editor": "/node_modules/@animatorkit/editor/editor.js",
    "animejs": "/node_modules/animejs/dist/modules/index.js",
    "animejs/adapters/three": "/node_modules/animejs/dist/modules/adapters/three/index.js",
    "three": "/node_modules/three/build/three.module.js"
  }
}
</script>
```

- 用 Kit 时把 `"@animatorkit/editor"` 换成 `/node_modules/@animatorkit/editor-kit/editor.js`，另加 `"@animatorkit/editor/": "/node_modules/@animatorkit/editor/"`，并导入 Kit。
- three 两条只在 Three.js 页面需要；用了 addons 再加 `"three/addons/"` 前缀。
- 项目必须通过 HTTP 提供，不能 `file://` 直接开。

## 端口与保存服务器

| 场景 | 端口 | 说明 |
|---|---|---|
| Vite | dev 端口（默认 5173） | 插件在同源上提供保存与 docked |
| 独立保存服务器 | 7348 | `npm run editor`，参数换成 7349 等 |
| 官方在线演示 | 7345 | 只是 animejs.com/editor 的演示，不是本地默认值 |

## editor.config.json

放在保存服务器根目录（Vite 项目的 Vite root）。不存在就新建，已存在就只改 `scan`，保留原有设置：

```json
{
  "$schema": "./node_modules/@animatorkit/editor/editor.config.schema.json",
  "scan": {
    "roots": ["src"],
    "exclude": ["dist", "build", "assets"]
  }
}
```

- `roots` 相对保存服务器根目录，可以是文件、目录或 glob。
- `exclude` 填目录名。
- 只扫描 `js / ts / jsx / tsx / html`；动画代码要放在这些文件里。
- 每次保存都会重读 roots 下所有文件：根目录收窄能显著提速，也能避免重复 id。
- 改完配置要重启保存服务器或 Vite。

## 生产隔离

- Vite 插件与 `vite preview` 都不进生产包。
- 非 Vite 场景：开发入口单独一份，生产构建里不要有 `import '@animatorkit/editor'`，也不要有 `__docked__/iframe.js`。
- 动画代码本身必须能在没有 editor 包的条件下运行：id 只是普通参数，不影响生产执行。

## Editor Kit

- 免费版能显示、重定时、复制、保存 stagger / random / onScroll / spring / steps / irregular 的值，只是没有对应的可视化编辑器，也没有页面上的 transform gizmo。
- 装 Kit：`npx @animatorkit/editor kit`，会提示粘贴账号页拿到的 key；装到 `.animatorkit/`，自动加进 `.gitignore`，作为 optional dependency。要求 Kit ≥ 1.1.0，不兼容的 Kit 不会加载。
- 更新或 clone 后重装：`npx @animatorkit/editor@latest kit`。
- 回退免费版：`npx @animatorkit/editor free`（保留 key，非 Vite 场景要把页面导入改回 `'@animatorkit/editor'`）。
- 永远不要替用户粘贴 key，也不要把 key 写进命令行。

## 安装与升级

```powershell
npx @animatorkit/editor                 # 自动判断 Vite 插件或 editor 脚本
npm i -D @animatorkit/editor@latest     # 升级免费版
```

`npx @animatorkit/editor` 会往 `AGENTS.md`（没有则由 `CLAUDE.md` 承担导入）写一段块，把 agent 指向 `node_modules/@animatorkit/editor/docs/agents.md`；重复运行只重写这一段。该文件 577 行，是官方给 coding agent 的完整规则，遇到细节以它为准。