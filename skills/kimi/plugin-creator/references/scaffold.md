# 脚手架与目录结构

> 读这份之前：已判方言（Kimi / Codex，见 SKILL.md 路由表）。

## 1. 命名规则

- 插件名归一化为小写连字符：空格、下划线、标点转 `-`，连续连字符合并，首尾去 `-`。
- `My Plugin` → `my-plugin`；`My--Plugin` → `my-plugin`；长度 ≤ 64 字符。
- 外层目录名与清单 `name` 始终一致。
- 市场名匹配 `[a-z0-9][a-z0-9_-]{0,63}`；插件 ID 匹配 `[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*`。

## 2. Kimi 方言脚手架

```bash
python3 scripts/create_plugin.py "<product-name>" \
  --type skill-only \            # skill-only | mcp | mcp+skills
  --display-name "<显示名>" --description "<描述>" \
  --locale zh-CN \               # zh-CN / en-US，跟随用户消息语言，必须显式传
  --category PRODUCTIVITY [--icon-url <已核验图标>] [--mcp-url <MCP URL>]
```

常用标志：

| 标志 | 作用 |
|---|---|
| `--market <name>` | 目标市场，默认 personal；产物落在 `<path>/<market>/<name>/` |
| `--path <dir>` | 显式指定产物根目录；默认库内 `_inbox` 暂存区 |
| `--try-prompts "a\|b"` | 示例提示词，多个用 `|` 分隔；默认从描述派生一条 |
| `--keywords --author --homepage` | 清单元数据字段 |
| `--icon-url <url>` | 下载图标到插件根（`icon.<ext>`，≤256 KiB）；找不到可留空，不要编造 URL |
| `--from-mcp-json <file> --server <entry>` | 从外部 mcp.json 导入指定服务配置（仅 mcp / mcp+skills） |
| `--with-register` | 脚手架后一步注册（内置校验门） |
| `--force` | 整包重建；仅用于推倒重来，日常更新禁止使用 |

组件桩标志（详见 `hooks.md`）：`--with-agents`、`--with-commands`、`--with-session-start`、`--with-system-prompt`、`--with-hooks`。

产物结构：

```text
<market>/<name>/
├── kimi.plugin.json
├── skills/<name>/SKILL.md
├── locales/<其他语言>.json
├── agents/<name>.md          # --with-agents
├── commands/<name>.md         # --with-commands
├── hooks/session-start.sh     # --with-hooks
├── system-prompt.md           # --with-system-prompt
└── .mcp.json                  # mcp 类型且未给 --mcp-url 时
```

### 外部 mcp.json 导入的凭据规则

- URL 去掉 userinfo/query（可能内嵌令牌），保留 scheme/host/path。
- Authorization 不迁移，走 `bearerTokenEnvVar` 环境变量占位。
- 敏感 header/env 值替换为 `${VAR}` 占位；安装后由用户在宿主侧重新配置。

## 3. Codex 方言脚手架

```bash
python3 scripts/create_codex_plugin.py <plugin-name> \
  [--path <父目录>] [--with-skills] [--with-hooks] [--with-scripts] \
  [--with-assets] [--with-mcp] [--with-apps] [--with-marketplace] \
  [--marketplace-path <path>] [--marketplace-name <name>] \
  [--install-policy <policy>] [--auth-policy <policy>] [--category <类别>] [--force]
```

产物结构：

```text
<plugin-name>/
├── <codex-manifest-dir>/plugin.json
├── skills/  hooks/  scripts/  assets/   # 按需生成
├── .mcp.json                            # --with-mcp
└── .app.json                            # --with-apps
```

- `--path` 默认库内 `_inbox` 暂存区；仓库/团队插件才显式传仓库路径。
- `--marketplace-path` 默认库内暂存 `marketplace.json`；个人市场之外的路径必须显式指定，且需先在宿主侧安装该市场。
- `--marketplace-name` 仅在默认 `personal` 名称已被占用、需要新建另一个市场文件时使用；不要用它原地改名已有市场。

## 4. 网页转技能（Kimi skill-only）

把网站做成技能型插件时，注入脚本以 `scripts/web_inject_template.js` 为模板：自包含异步函数，入参由运行时填充，返回紧凑 JSON。

- 页面内循环 N 次的操作必须在一次注入里并发完成（`Promise.all` / 限流并发），不要生成“逐条 navigate + 读取”的流程。
- 每个请求带 `AbortController`，≤8 秒主动中止，不等平台 15 秒超时。
- 只回传关键字段，详情正文按 `maxChars` 截断；不要把整页读进上下文。
- 分层交付：一次注入先返回列表，逐条核验/深析作为用户可选的第二步。
- 红线：不导出/存储任何 cookie、令牌、密码；内部 API 的 URL/参数/响应结构必须来自真实抓包或页面内验证，禁止凭印象编写；同会话浏览器动作严格串行。
