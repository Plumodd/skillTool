---
name: plugin-creator
description: 为宿主 Agent 开发插件：生成插件骨架与清单（manifest）、配置权限与钩子、本地调试与加载、打包发布到个人/团队市场，并排查常见报错。覆盖两种方言：Kimi 本地插件（kimi.plugin.json，经客户端 CLI 注册）与 Codex 插件（方言清单目录下的 plugin.json + marketplace.json）。当用户要新建插件、做扩展开发、写 manifest/插件清单、配置 hook/钩子、加 MCP 服务、生成或更新 marketplace 条目、本地调试加载插件、打包发布插件，或遇到插件校验失败、ID 冲突、版本不更新等问题时使用。触发词：插件、plugin、plugin-builder、plugin-creator、扩展开发、manifest、plugin.json、kimi.plugin.json、钩子、hook、hooks、打包发布、marketplace、插件骨架、插件清单、MCP 插件、skill-only、mcp+skills、注册插件、插件调试、cachebuster。不负责创建或改造 Agent Skill（交 skill-creator）。
---

# 插件创建与发布

把一个想法、上传文件或已有目录做成可安装的插件：脚手架生成清单与桩文件 → 本地校验 → 注册/发布到市场 → 迭代更新。脚本默认产物落在库内 `_inbox` 暂存区；宿主客户端的真实市场目录由运行时环境变量或显式参数提供，技能不写死任何机器路径。

## 方言判断

先判断目标宿主，再选对应脚本与清单格式：

| 方言 | 清单位置 | 注册/市场 | 脚手架脚本 | 校验脚本 |
|---|---|---|---|---|
| Kimi 本地插件 | `kimi.plugin.json` | 客户端 CLI `kimi-daimon kimi-plugin register-personal`，个人市场 | `scripts/create_plugin.py` | `scripts/validate_plugin.py` |
| Codex 插件 | 方言清单目录下的 `plugin.json`（目录名遵循目标运行时约定） | `marketplace.json` 条目（个人或仓库/团队市场） | `scripts/create_codex_plugin.py` | `scripts/validate_codex_plugin.py` |

## 路由

| 用户意图/信号 | 先做 | 参考 |
|---|---|---|
| 插件骨架与清单（新建插件、目录结构、manifest 字段） | 判方言 → 跑脚手架 → 填真实字段，不留 TODO/假 URL/坏图标 | `references/scaffold.md`、`references/manifest-and-permissions.md` |
| 权限与钩子（agents/commands/hooks/sessionStart/systemPrompt、MCP 服务） | 选组件标志生成桩文件 → 复核清单字段与凭据占位 | `references/hooks.md`、`references/manifest-and-permissions.md` |
| 本地调试与加载（校验、版本缓存、重装、读回验证） | 跑校验 → 改源码后 bump 版本 → 重装 → 新会话验证 | `references/debug-and-load.md` |
| 打包发布（marketplace 条目、策略字段、图标截图、交付链接） | 生成/更新市场条目 → 策略取默认值 → 输出交付链接 | `references/publish.md` |
| 常见报错（校验失败、ID 冲突、版本不更新、依赖/后端缺失） | 按报错对照排查表定位 | `references/debug-and-load.md` |

## 主干流程（Kimi 方言）

1. **取输入**：描述 → 自动填充；上传文件/清单 → 以它为底；外部 mcp.json → 用 `--from-mcp-json --server` 导入配置（凭据不迁移）。
2. **脚手架**：`create_plugin.py` 生成清单、技能桩、本地化骨架；只向用户索要缺失的私有信息（MCP URL、找不到的图标）。
3. **填真实字段**：直接编辑清单与桩文件，清掉所有 TODO；产品文案语言跟随用户最近一条消息。
4. **校验**：`validate_plugin.py` 必须 0 错误；注册脚本内置强制校验门，校验不过不注册。
5. **注册**：`register_personal.sh`（或 `.py`）注册到个人市场；注册后读回条目核对 id/版本/源路径。
6. **交付**：引导用户在插件页 Personal 标签点 ＋ 安装；守护进程侧热重载，无需重启客户端。

## 主干流程（Codex 方言）

1. **脚手架**：`create_codex_plugin.py <plugin-name>`，目录名与清单 `name` 始终一致。
2. **可选组件**：`--with-skills/--with-hooks/--with-scripts/--with-assets/--with-mcp/--with-apps` 生成对应目录或桩文件。
3. **市场条目**：`--with-marketplace` 生成或更新 `marketplace.json`；仓库/团队市场需显式 `--path` 与 `--marketplace-path`。
4. **校验**：`validate_codex_plugin.py <plugin-path>` 通过后再交付。
5. **迭代**：改清单元数据走更新流程；改源码后用 `update_plugin_cachebuster.py` 刷新版本后缀，再重装。

## 硬约束

- 清单必须由脚手架生成，不要凭印象手写骨架；更新已有插件时直接改既有清单字段是允许的。
- 插件名归一化为小写连字符；目录名与清单 `name` 一致；`version` 用严格 semver。
- 不留 `[TODO: ...]` 占位、假 URL、坏图标；敏感凭据不进清单，用环境变量占位。
- 只改插件**源目录**，不碰已安装目录里的托管副本；日常更新不用 `--force` 重建（会覆盖已写内容）。
- 含 `setup.sh` 或钩子的插件不自动注册：先列给用户审阅，确认后再注册；`setup.sh` 不由技能代为执行。
- 凭据/密钥类文件（`.env`、`*.key`、`token*`、`cookie*`）不打包进插件。

## 边界与回退

- 批量仓库转换、跨平台插件迁移（整仓扫描、批量转换、批量注册）不在本族范围；对应脚本已归档，需要时从归档取回。
- 技能文件本身的编写规范（frontmatter、触发词、references 拆分）归 `skill-creator` 族。
- 网页转技能的浏览器注入脚本模板见 `scripts/web_inject_template.js`；注入类能力依赖宿主内置浏览器工具，缺工具时如实说明，不用 curl/回环绕过。
- 第三方镜像脚本随宿主应用升级整目录覆盖，不自动合入；升级后需手工摘取新增脚本与章节。

## 参考

- `references/scaffold.md` — 两种方言的脚手架用法、参数、组件标志、目录结构与命名规则
- `references/manifest-and-permissions.md` — 清单字段规范、interface 元数据、策略取值、MCP 服务声明与凭据占位
- `references/hooks.md` — agents/commands/hooks/sessionStart/systemPrompt 组件的声明方式与安全规则
- `references/debug-and-load.md` — 校验门、版本缓存、重装与读回验证、常见报错排查表
- `references/publish.md` — marketplace 条目规范、策略默认值、图标截图、交付链接与发布前检查
