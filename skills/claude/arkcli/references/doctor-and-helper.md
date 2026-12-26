# 诊断排错与本地接入（doctor / helper / connect）

> 读它之前：CLI 报健康问题、账号/接入点/模型/媒体诊断、错误码解析、提交问题报告；或给本地 AI Agent 配置 Plan/Endpoint/MCP/Supabase，把内嵌 Skills 装入本地 Agent。
> 合并来源：`arkcli-doctor`、`arkcli-helper`、`arkcli-connect`。

## 1. 诊断分流（doctor）

先按用户给定证据选 scope；只给模糊报错就跑通用 `cli`。一个 scope 内先跑只读状态/健康检查，失败再补身份、资源与原始错误上下文；不跨 scope 复跑。

| 证据 | 入口 |
|---|---|
| 未给资源；CLI 版本/更新、登录态、配置文件、Base URL、默认模型、解析链路、环境诊断 | `arkcli doctor cli` |
| 报 401/403、额度/配额、套餐/席位、账号实名、订阅/权益、API Key 健康 | `arkcli doctor account` |
| 已有 `ep-xxx`，或慢/超时/报错/状态异常 | `arkcli doctor infer-endpoint <ep-id>` |
| 模型不可用、未开通、参数/版本/生命周期、模型名不解析 | `arkcli doctor model <name-or-id>` |
| 精确错误码（`InvalidApiKey`/`BalanceNotEnough` 等） | `arkcli doctor error <code>` |
| 模型/接入点延迟、吞吐、TTFT/TPOT 指标 | `arkcli doctor metrics` |
| 要把可复核上下文打包给官方排障 | `arkcli doctor report` |
| 图片/音频/视频本地文件、下载 URL、TOS 对象可不可读 | `arkcli doctor media <path\|url\|tos>` |

### 错误码路由

- `arkcli doctor error <code>`：查产品错误码（消息、HTTP 状态、常见原因、隔离步骤）；产品错误码优先于 HTTP 状态码，`Unknown` 不据此硬定因。
- 同一个状态码在不同 scope 下含义不同；未确认前不跨域归因。
- 常见分流：鉴权 401/403 → account；Key 疑似后端轮换 → 先 `profile apikey refresh`（反应式自愈）；429 限流/配额 → account/usage；资源 NotFound → 对应资源 scope 核对真实 ID；参数被拒 → 模型/叶子命令目录核对。
- 诊断结论分三层：**可复现事实 / 已排除假设 / 待补上下文**；不把环境检测缺失当故障，不在缺凭证/资源/请求记录时下“配置错/权限坏/模型不可用”的结论。

### 各 scope 纪律

- `account`：先身份与订阅/实名，再 Key 与套餐状态；不把本地 Key 库存数量当服务端权益；套餐额度另见 usage。
- `infer-endpoint`：先列表/详情核对状态、绑定模型与版本、region；慢/超时再读指标；不把模型目录问题归给接入点。
- `model`：只做目录/版本/生命周期/参数核对；实际调用报错回到调用方 scope。
- `media`：先验可读性与格式元数据；失败原因按实际读取结果（不存在/不可读/格式/大小/下载失败）归类，不猜内容合规性。
- `report`：打包前说明包含哪些脱敏上下文；不打印完整 AK/SK、token、secret；原始请求头/凭证不入报告。
- `metrics`：公开榜单只用于性能参考，不用于自有 Endpoint 诊断。

## 2. 本地 Agent 配置（helper）

给本地 AI Agent（claude-code、codex、opencode、openclaw、trae、deepseek-harness、workbuddy、workflow-buddy 等）注入 Ark Plan/Platform 配置、MCP 工具与托管路由。普通准入从 `arkcli helper list` 和用户指定目标开始；不为补齐上下文自动跑 `profile show/list/keys list`。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli helper list` | 只读：支持的 agent + 安装/配置状态 |
| `arkcli helper configure <harness> [--profile P] [--model M\|--endpoint ep-id] [--with-mcp] [--keep-native-websearch] [--with-supabase] [--with-routing]` | 改 model/provider（Plan 用 model；Platform 必须 `--endpoint`）。仅 Plan 可加 MCP/Supabase；强制路由仅 Agent Plan 可用 |
| `arkcli helper mcp [target] [--capability <datapro\|web-search\|agent-memory\|cua>] [--profile P] [--ov-resource <库名>] [--scope project] [--keep-native-websearch]` | 只配 Harness 工具、不改 model；不传 `--capability` 配整组 Agent Plan MCP；单项分别为专业数据集 / 豆包搜索 / Agent 记忆 / 云电脑 |
| `arkcli helper supabase [--profile P]` | 非 MCP：装 byted-supabase-cli + skill + 注入火山登录态；仅 Agent Plan（个人全档 + 团队全档） |
| `arkcli helper reset <harness>` | 完整回滚：移除 ArkCLI 写入的 model/provider/MCP/托管路由 hook/tool/plugin，并恢复 ArkCLI 拥有且未被外部修改的原生搜索字段 |

### 路由决策

- 用户要点名某个 agent 配工具 → `helper mcp <target>`；说“当前/这个 Agent”或没点名 → `helper mcp`（自动检测当前 host）。
- “把 agent 指向我的 plan（连模型一起）” → `helper configure`；只查看用法也跑 `helper configure --help`，不退化成父级 `helper --help`。
- “全套 harness 工具一次配齐（MCP + Supabase）” → `helper configure <h> --with-mcp --with-supabase`；`--with-mcp` 不含 Supabase，想带必须显式加 `--with-supabase`；资格不够/失败只 warn，不阻断 harness 配置。交互向导 `arkcli helper` 要 TTY，agent 跑不了。
- 启用强制受管 Provider 路由（routing.v1，防止豆包搜索/DataPro/OpenViking/Supabase 串路由）→ `helper configure <h> --with-routing`。

### 边界与写操作纪律

- 选 Model 前先资格核对：`helper list` 看目标客户端/Profile 状态；Plan 可用模型清单见 plans；Platform 文本 Endpoint 由 `resources list --modality text` 提供。Coding Plan 个人版 text 用后付费 Key，不是“Coding Plan Key”。
- 配置成功后命令立即输出：客户端、作用域、配置路径与 `helper reset <harness>`；reset 是完整回滚，不是“只恢复搜索”。
- 豆包搜索（`web-search`）选后默认关闭目标客户端原生 `WebSearch/web_search`；用户要求保留加 `--keep-native-websearch`。发生关闭时立即输出作用域、配置文件和完整 reset 命令。
- `agent-memory` 仅个人版，多库用 `--ov-resource`；`cua` 仅个人版 Medium/Large/Max，只装云电脑 Skill，不写 MCP。
- trae（AI IDE）是 MCP-only，无运行态宿主检测，只能显式 `helper mcp trae`；用户级/项目级两个写入作用域按 flag 区分。
- workbuddy（CodeBuddy IDE，VSCode 系）同时支持 model + MCP，无宿主检测，只能显式调用；不支持原生 WebSearch 关闭。
- deepseek-harness（DSH）：独立 provider 段，不覆盖官方 DeepSeek 模型；检测到旧版 ArkCLI 指纹/纯 flat credentials 时拒绝自动迁移，要求先 `helper reset deepseek-harness` 再配置。
- 配置写入前复述将改动的客户端、作用域与 model/provider 来源；变更凭证、覆盖原生配置须用户明确确认。
- Supabase 与 MCP 注入是两类能力：`helper supabase` 不写 agent 的 mcp 配置，配的是独立 CLI 工具本身。

## 3. 内嵌 Skills 安装（+connect）

把 arkcli 仓库内嵌的 26 个业务 Skills 安装到本地 Agent；不是远程 Skill 市场。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli +connect list` | 已安装/可安装 skill、版本与来源 |
| `arkcli +connect install <skill-name> [--target <agent>] [--scope user\|project]` | 安装指定 skill；`--target` 缺省探测当前宿主，`--scope` 选择全局/项目级 |
| `arkcli +connect uninstall <skill-name>` | 移除（写操作，先确认） |
| `arkcli +connect info <skill-name>` | 查看内嵌 skill 的说明与安装目标 |

### 纪律

- `install` 目标宿主与作用域以 `list` 输出和用户指定为准；项目级作用域须在对应 Agent 设置里启用项目级配置并重开项目。
- 安装/卸载前复述会写入/移除的 skill 名、目标 agent 与作用域；不批量静默安装。
- 内嵌 skill 版本随 ArkCLI 升级；第三方/镜像安装覆盖本地改动时不自动合入。
