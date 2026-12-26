# 清单字段与权限规范

> 读这份之前：脚手架已生成骨架（见 `scaffold.md`）；本文件说明清单里每个字段的含义、取值与边界。

## 1. Kimi 清单（kimi.plugin.json）

### 顶层字段

| 字段 | 说明 |
|---|---|
| `name` | 插件 ID，小写连字符；与目录名一致 |
| `version` | 严格 semver；本地迭代追加 `+local.<时间戳>`，不污染正式版本号 |
| `description` | 一句话用途摘要 |
| `keywords` | 搜索标签数组 |
| `author` / `license` / `homepage` | 作者、许可证、文档地址 |
| `skills` | 技能目录相对路径（skill-only / mcp+skills） |
| `mcpServers` | MCP 服务声明：内联对象，或指向 `.mcp.json` 的路径 |
| `agents` / `commands` | 子代理目录 / 命令目录（相对路径） |
| `sessionStart` | 会话启动时自动加载的内置技能引用 |
| `systemPromptPath` | 注入系统提示词的文件路径（精简，32 KB 上限） |
| `hooks` | 钩子数组，元素为 `{event, command, timeout?}` 对象（详见 `hooks.md`） |
| `interface` | 展示元数据块，见下 |

### interface 字段

| 字段 | 说明 |
|---|---|
| `displayName` | 插件页展示名（用户可见） |
| `shortDescription` / `longDescription` | 紧凑副标题 / 详情页长描述 |
| `developerName` | 发布方名称 |
| `category` | 分类：PRODUCTIVITY / DEVELOPER / FINANCE / LIFESTYLE_HEALTH / SYSTEM |
| `websiteURL` | 公开网站 URL（存在时必须是绝对 `https://`） |
| `defaultLocale` / `locales` | 基础语言（zh-CN / en-US）与本地化目录；两个语言需成对覆盖 |
| `tryPrompts` | 起始提示词，至少一条；多条在 `--try-prompts` 用 `|` 分隔 |
| `iconUrl` | 图标地址；本地图标按文件名约定放在插件根 |
| `skillOverrides` / `mcpOverrides` | 各技能/MCP 服务的 displayName 与描述覆盖 |

### 本地化

- 必须显式传 `--locale`；否则清单会按文案里是否含中文字符自动判定，一个夹杂的中文专有名词就会把基础语言翻成 zh-CN。
- `locales/<其他语言>.json` 初始复制基础文案，发布前必须完整翻译；缺键会被平台校验拒绝。

## 2. Codex 清单（方言清单目录下的 plugin.json）

### 顶层字段

| 字段 | 说明 |
|---|---|
| `name` | 插件标识，kebab-case，无空格 |
| `version` | semver |
| `description` | 简短用途 |
| `author` | `{name, email?, url?}` |
| `homepage` / `repository` / `license` / `keywords` | 文档、源码、许可证、标签 |
| `skills` / `hooks` / `mcpServers` / `apps` | 组件路径或对象；`hooks` 不被本清单接受，不要写入 |
| `interface` | 展示元数据块 |

### interface 字段

| 字段 | 说明 |
|---|---|
| `displayName` / `shortDescription` / `longDescription` | 展示名 / 副标题 / 详情描述 |
| `developerName` / `category` / `capabilities` | 发布方 / 分类 / 能力列表 |
| `websiteURL` / `privacyPolicyURL` / `termsOfServiceURL` | 存在时必须为绝对 `https://` URL |
| `defaultPrompt` | 起始提示词，最多 3 条，每条 ≤128 字符（超长截断），建议约 50 字符 |
| `brandColor` | 卡片主题色 |
| `composerIcon` / `logo` / `logoDark` / `screenshots` | 资源路径，相对插件根；截图必须是 `./assets/` 下的 PNG |

### 路径约定

- 路径值用相对路径并以 `./` 开头。
- `skills`、`hooks`、字符串型 `mcpServers` 在默认组件发现之上补充，不替换默认发现。
- `apps` 仅在 `.app.json` 实际存在时才写进清单；`mcpServers` 可指向 `.mcp.json`，也可直接内联 MCP 对象。

## 3. MCP 服务声明

- 远程服务：`{"url": "...", "transport": "http" | "sse"}`，可带 `headers`、`bearerTokenEnvVar`、`auth: "oauth"`。
- 本地 stdio 服务：`{"command": "...", "args": [...], "env": {...}, "cwd": "./"}`；绝对路径命令在导入时降级为 PATH 命令名。
- 凭据规则：Authorization 走 `bearerTokenEnvVar`；敏感 header/env 值用 `${VAR}` 占位；不把令牌、密码、cookie 写进清单。
- `enabledTools` / `disabledTools` 必须是字符串数组；`startupTimeoutMs` / `toolTimeoutMs` 为正整数；`enabled` 为布尔值；非法类型字段会被丢弃并记备注。

## 4. 清单校验要点

- 必填真实值：`name`、`version`、`description`、`author.name` 及必需的 interface 字段。
- 图标、截图路径必须指向插件包内真实存在的文件。
- 不留 `[TODO: ...]` 占位；校验脚本会把残留占位判为失败。
- 不写校验器拒绝的不支持字段（Codex 方言的 `hooks` 等）。
- 交付前跑对应方言的校验脚本，0 错误再发布。
