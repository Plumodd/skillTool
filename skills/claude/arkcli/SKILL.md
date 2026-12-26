---
name: arkcli
description: 火山方舟 ArkCLI 命令行工具的统一操作族：认证与 Profile 配置、模型目录与计价、对话/生成/理解推理、精调训练与接入点部署、套餐与账单用量、官方文档与示例代码、诊断排错与本地 Agent 集成。当用户提到 arkcli、ark、方舟、火山方舟，或要查可用模型与价格、开通/激活模型、对话与多模态理解、图片/视频/语音生成、提交微调精调任务、管理数据集、创建或管理推理接入点、买/续费套餐、查账单与用量额度、查官方文档与 SDK 示例、报错诊断鉴权失败、把方舟能力接入本地 AI Agent 时使用。触发词：arkcli、ark、方舟、火山方舟、模型列表、模型搜索、模型查询、模型详情、计价、价格、单价、折扣、免费额度、套餐、Agent Plan、Coding Plan、席位、续费、账单、对账、用量、额度、Token 消耗、部署、上线、接入点、endpoint、微调、精调、SFT、LoRA、DPO、训练任务、数据集、ds-、mcj-、自定义模型、cm-、对话、推理、+chat、生成、文生图、文生视频、图生图、TTS、语音合成、ASR、转写、字幕、OCR、文档抽取、示例代码、SDK 示例、官方文档、api explorer、raw api、诊断、排错、报错、鉴权失败、401、403、限流、健康检查、helper、mcp、+connect。边界：不负责通用云资源采购与财务后台操作，不负责飞书等办公协作，不做通用网页搜索，不操作与方舟无关的云账号；通用文生图、图生图、文生视频、语音合成、OCR 与字幕识别归 creative-image、creative-video、media-toolkit，本技能只在 arkcli CLI 命令语境下使用对应子命令。
---

# arkcli（火山方舟命令行工具族）

通过 `arkcli` 命令行查询和操作火山方舟（ARK）：模型目录与计价、对话/生成/理解、精调训练与接入点、套餐账单与用量、文档示例、诊断排错。所有能力共享同一套认证闸门、输出契约与写操作确认规则。

## 路由

先按用户意图定位分组，再读对应 reference；命令名见 `references/subcommand-index.md`（保留全部原子子命令名，说老词也能找到）。

| 用户意图 / 信号 | 先做 | 参考 |
|---|---|---|
| 登录、鉴权状态、SSO、API Key、退出登录、Profile 切面、配置归因、默认资源、本地配置排障 | 先 `arkcli auth status`，再按身份/配置问题分流 | `references/auth-and-config.md` |
| 查公共基础模型目录/详情/激活、模型性能、自定义模型（cm-*）仓库、当前 Profile 可用资源、模型与套餐单价 | 只读查询；选型先于调用 | `references/models-and-pricing.md` |
| 开放式对话、多轮接续、Tools、严格 JSON；文生图/图生图/文生视频/参考素材、TTS 语音合成；转写/字幕/OCR/定位/文档抽取等专项理解；Managed Agent 会话与技能 | 先判工作流 chat / gen / understand，再取资源与模型 | `references/chat-and-inference.md` |
| 精调训练任务（mcj-*）、训练/验证数据集、模型产物导出；创建/复用/管理推理接入点；端到端接入向导 | 控制面 SSO/STS；写操作先确认 | `references/training-and-deploy.md` |
| 套餐持有/购买/续费/席位管理、API Key 轮换；Token/请求用量、套餐额度快照、按模型明细、拆分账单金额 | 分清「持有 / 消耗 / 单价 / 已结算金额」 | `references/account-and-billing.md` |
| 查方舟官方文档、API 契约、生成多语言 SDK/curl 示例；产品命令覆盖不了时的已注册 Action 兜底 | 先产品命令，`arkcli api` 仅兜底 | `references/docs-and-examples.md` |
| 业务侧诊断：CLI 健康、账号、错误码、单接入点/模型诊断、指标、问题上报、媒体来源验证；给本地 Agent 配置 Plan/Endpoint/MCP；把内嵌 Skills 装入本地 Agent | 有资源 ID 先走资源 scope 诊断 | `references/doctor-and-helper.md` |

## 通用调用骨架

### 命令形态

```text
arkcli <domain> <verb> [--profile <name>] [--format json] [参数...]
arkcli +<workflow> [--model <id>] [--input @file] [参数...]
```

- 产品命令优先：`arkcli <domain> <verb>` 或 `arkcli +<workflow>`；`arkcli api <action>` 是产品命令确实覆盖不了时的兜底，不是默认入口。
- 机器消费用 `--format json` / `yaml`；人读列表用 `table` / `wide`；抽字段配 `--transform`。
- `--dry-run` 不是全局 flag：只由支持 Client Preview 的叶子命令注册，以该命令 `--help` 为准；预览只生成本地 `preview.v1`，不联网、不证明资源存在或服务端接受。

### 鉴权前置

1. 除 `auth ...`、`profile list/show`、`+connect list`、`update ...` 外，业务命令默认先过认证闸门：先 `arkcli auth status`，已登录再继续目标命令。
2. 未登录/凭证失效：火山场景 `arkcli auth login volc-sso`；无浏览器环境走 `auth login --no-browser` 两段式（Phase 1 取 `authorize_url`，Phase 2 带 `--code` 完成）。AK/SK 登录通道当前暂关。
3. `stage=authorize_pending` 且用户未完成授权时等待，不要重跑登录；仅收到明确会话过期/不存在错误或用户要求重启登录，才重开 Phase 1。
4. 身份核对用 `arkcli auth whoami`；不要手动解 JWT，不要为普通准入调用会同步/回写 Key 的 `profile show/list/keys list`。

### 执行面与凭证

| 功能 | 执行面 | 凭证/路由 | 硬约束 |
|---|---|---|---|
| 模型目录、Endpoint、自定义模型、Dataset、精调训练、用量/账单等管理 | 控制面（OpenTOP/BFF） | SSO 派生 STS；可用 `--env` | 不消费数据面 `--api-key` / `--base-url`；`.env` 的 `ARK_API_KEY` 只服务推理 |
| `+chat` / `+gen` / `+understand` / Managed Agent session/files / raw `arkruntime` | 数据面 | Profile API Key、套餐席位 Key，或显式 `--api-key`（按需配 `--base-url`） | 只做推理/会话调用，不改控制面资源；Plan Key 与 Platform paygo Key 不能互借 |

- 控制面命令显式收到 `--api-key` / `--base-url` 会 fail-fast；训练创建与 TOS 上传不能用数据面 Key。
- 临时传入的 `--api-key` / `--base-url` / Endpoint 只作用于本次调用，不写回 Profile。

### 常见参数

| Flag | 作用 |
|---|---|
| `--profile <name>` | 选择本次调用的持久上下文；`--profile` 优先级高于环境变量与配置文件 |
| `--api-key` / `--base-url` | 仅覆盖本次数据面调用；显式 Base URL 必须同时给显式 API Key |
| `--env prod\|stg` | 选择控制面环境 |
| `--format` | `json` / `yaml` / `table` / `wide` / `csv` / `jsonl` / `pretty` |
| `--transform <path>` | 对输出做 gjson 路径提取 |
| `--page-all` / `--page-limit` / `--page-delay` | 自动翻页、翻页次数、翻页间隔（ms） |
| `--debug` | 请求/响应调试信息输出到 stderr |

`--region` 与 `--project-name` 已从根命令删除；Region/Project 由所选 Profile 持有。

### 输出与错误处理

- `stdout` 只放结构化结果；解释、调试、错误走 `stderr`。首次调用和决定结论的调用不得用 `2>/dev/null` 吞掉 stderr。
- 禁止先用 `head`/`tail`/`sed -n`/`head -c` 截断再解析 JSON；输出较大时优先 `--output <file>`，落盘后用 `jq`/`yq` 提取。
- 二次确认：删除资源、变更凭证、产生费用等高危操作，非交互环境返回 `ExitValidation`、`type="requires_confirmation"`。先向用户确认，确认后给原命令加 `--yes` 重试；取消则返回“操作已取消”。
- 鉴权 401/403：核对当前 lane 凭证；疑似后端轮换且未主动换 Key 时，先 `arkcli profile apikey refresh` 同步一次再重试（反应式自愈，不预防性刷新）；救不了再按认证流程恢复。
- 429 区分限流与配额耗尽；额度报错先查用量快照，不自动轮转 Key、切 Profile 或收费路径。
- 错误码排查走 `arkcli doctor error <code>`；带资源 ID 的问题先走资源 scope 诊断，见 `references/doctor-and-helper.md`。

## 硬约束

- 每个最终事实必须对应实际返回、已读文档正文或已查看输入；未看图片用中性称呼，不从文件名或展示名推断内容。
- 候选只能来自本轮完整结构化结果；按 0 / 1 / N 收敛：0 个补关键条件，1 个复述精确 ID，N 个且选择改变远端结果时必须询问，选定前停止 preview/create/update/delete。
- 查询覆盖范围与返回状态分开报告：截断、分页未完成或只取部分行时，只能描述已核对部分，不能宣称“全部启用/全部没有”。
- 写操作（创建/删除/切换默认/变更凭证/产生费用）执行前复述影响范围并征得明确确认；不打印完整 AK/SK、token、secret。
- 语音模型边界：广场可搜不证明可调用。Agent Plan 个人/企业版 TTS 走 `+gen --modality audio`；原生 ASR 走 `+understand asr/asr-align --audio-protocol ws-*`；其他语音能力不构造未实现命令，也不创建 Endpoint。
- 不把 `arkcli api` 当默认入口；不从 Action 名反推命令设计；未注册 Action 不猜字段名。

## 边界与回退

- 本族只管火山方舟 ARK 范围内的 CLI 操作；通用云资源采购、财务后台手动对账、飞书等办公协作、与方舟无关的账号操作不在范围内。
- 正式接入与部署：普通带护栏创建走 `+deploy`；脚本化/CI/无护栏原始 CRUD 走 `infer endpoint create`；已有 Endpoint 的全生命周期管理走 `infer endpoint` 子命令。
- 套餐动词分流：列/绑/分/轮换席位 Key → `plans`；用/消耗/还剩多少额度 → `usage`；单价询价 → `pricing`；已结算金额 → `billing`。
- 第三方/镜像升级会覆盖本地改动，不自动合入；来源记录见各 reference 头部说明。

## 参考

- `references/auth-and-config.md` — 登录与 SSO、身份解析、API Key 分池、Profile 切面、配置归因、共享执行协议
- `references/models-and-pricing.md` — 基础模型目录与激活、自定义模型仓库、资源发现、模型/套餐计价
- `references/chat-and-inference.md` — `+chat`、`+gen`（图/视频/TTS）、`+understand` 专项理解、Managed Agent
- `references/training-and-deploy.md` — 精调任务、数据集、产物导出、接入点创建/管理、接入向导
- `references/account-and-billing.md` — 套餐购买/续费/席位、用量与额度快照、拆分账单
- `references/docs-and-examples.md` — 官方文档检索、API 契约、多语言示例代码、Raw API Explorer
- `references/doctor-and-helper.md` — 诊断 scope 与错误码、Agent Harness 配置、内嵌 Skills 安装
- `references/subcommand-index.md` — 全部原子子命令名与一句话用途（老词路由表）
