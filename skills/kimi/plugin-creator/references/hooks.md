# 权限、钩子与组件

> 读这份之前：已选好插件类型（skill-only / mcp / mcp+skills）。本文件说明各可选组件的声明方式与安全边界。

## 1. 组件一览（Kimi 方言）

| 组件 | 脚手架标志 | 清单字段 | 生成的桩文件 |
|---|---|---|---|
| 子代理角色 | `--with-agents` | `agents: ["./agents/"]` | `agents/<name>.md`（frontmatter name/description + 角色行为正文） |
| 斜杠命令 | `--with-commands` | `commands: "./commands/"` | `commands/<name>.md`（正文写 `$ARGUMENTS` 替换用户参数；不写则参数追加到末尾） |
| 会话启动提醒 | `--with-session-start` | `sessionStart: {"skill": <name>}` | 复用插件内置技能；无技能时自动升级为 mcp+skills |
| 系统提示词约定 | `--with-system-prompt` | `systemPromptPath: "./system-prompt.md"` | `system-prompt.md`（注入每个会话的系统提示词，精简，32 KB 上限） |
| 会话事件钩子 | `--with-hooks` | `hooks` 数组 | `hooks/session-start.sh`（SessionStart 示例） |

一次性全开：

```bash
python3 scripts/create_plugin.py "<name>" --type mcp+skills \
  --with-agents --with-commands --with-session-start --with-system-prompt --with-hooks \
  --locale <request-language> --description "<描述>" --mcp-url <MCP URL>
```

## 2. 钩子（hooks）规则

- 钩子在会话事件触发时自动执行；注册前必须让用户审阅：事件、命令、超时逐项确认。
- 清单里的钩子元素为 `{event, command, timeout?}` 结构；校验器对任何钩子声明只发 WARN，不阻断，但注册流程会把含钩子的插件列入待审阅桶。
- 钩子脚本默认在插件目录下运行；写文件、联网、改环境变量之前必须取得用户明确确认。
- Codex 方言清单不接受 `hooks` 字段；该方言的钩子目录仅作为可选目录生成，不写入清单。

## 3. setup.sh（二进制/依赖安装脚本）

- 约定：插件需要 CLI 二进制或系统依赖时，在插件根放 `setup.sh`，幂等安装（已装则跳过）。
- 转换脚本与注册脚本**都不执行** `setup.sh`；是否运行、何时运行由用户自己决定。
- 交付时必须明确提醒用户：插件附带 `setup.sh`（二进制/依赖安装脚本），请先审阅内容再自行执行；技能不代跑。
- 检测到 `setup.sh` 时，注册流程会打印提示并记录到交付说明。

## 4. 权限与凭据红线

- 不打包凭据/密钥文件：`.env`、`*.key`、`*.pem`、`token*`、`cookie*`、`auth.json` 一律排除。
- 敏感配置走环境变量占位（`${VAR}` / `bearerTokenEnvVar`），安装后由用户在宿主侧填写。
- 写、删、联网类操作在插件说明里标注“使用前确认”；注册动作本身是可逆的本地操作，不属此类。
- 子代理、命令、系统提示词桩文件生成后，要把占位说明替换成真实职责；不留 TODO。

## 5. 组件与类型的匹配

- skill-only：只含技能与命令/子代理等轻量组件。
- mcp：只声明 MCP 服务；需要随插件带技能时用 mcp+skills。
- 选了 `--with-session-start` 但类型不含技能时，脚手架自动升级为 mcp+skills。
