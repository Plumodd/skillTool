# 对话与推理（chat / gen / understand / agent）

> 读它之前：用户要开放式对话、多模态理解、生成图片/视频/语音，或创建/管理 ARK Managed Agent。
> 合并来源：`arkcli-chat`、`arkcli-gen`、`arkcli-understand`、`arkcli-agent`。

## 0. 工作流分流

| 意图 | 入口 |
|---|---|
| 开放问答/追问/推理、带图聊天、多轮接续、Tools、严格 JSON | `+chat` |
| 生成/编辑图片、文生视频/图生视频、参考素材、TTS 语音合成 | `+gen` |
| 转写/字幕/打轴/OCR/视觉定位/文档抽取/视频总结/会议纪要等有明确产出形态 | `+understand` |
| 创建/查询/调试 ARK Managed Agent 及其 Session、Skill、Env、File、Memory、Vault、MCP OAuth | `arkcli agent ...` |

判据：**有 `--input` 且有明确产出形态 → understand；带图聊天/追问/开放感想 → chat；生成新素材 → gen。**

## 1. 对话（+chat）

`+chat` 是数据面 Responses API（`POST /responses`）的高层封装，一次请求返回助手文本。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli +chat --model <id> "<prompt>"` | 最简纯文本对话 |
| `arkcli +chat --model <id> --stream "<prompt>"` | 流式（thinking + response 两段） |
| `--instructions "..."` | 系统级指令 |
| `--temperature` / `--top-p` / `--max-output-tokens` | 采样调节 |
| `--reasoning-effort minimal\|low\|medium\|high` | 思考强度（仅支持 reasoning 的模型） |
| `--input @file`（可多次） | 多模态本地文件：图/视/音/通用文件按扩展名自动分流 |
| `--store` + `--previous-response-id <id>` | 持久化 + 多轮接续 |
| `--tools web_search` / `--tools-file tools.json` + `--tool-choice auto\|required\|none` | Tools：联网检索 / 自定义 function |
| `--caching [--cache-prefix]` / `--thinking` / `--expire-at` | 缓存与思考参数（取值及组合按目标模型版本核对） |
| `--text-format json_object` / `json_schema --text-schema <file> --text-strict` | 合法 JSON / Schema 强约束 |
| `--stream --include-events` | 流式 NDJSON（每行一个 SDK 事件 JSON） |
| `--dry-run` | 无副作用本地预演；不调 Responses API |
| `arkcli chat get <response-id>` / `list-input-items <id>` / `delete <id>` | 对 `--store` 过的 response 做 CRUD |

### 纪律与坑

- **输出 schema 是扁平结构**：`{id, model, content, reasoning_content, usage, ...}`，助手文本直接取 `.content`，不是 Responses 原生 `output[].content[].text` 嵌套；`--format` 不切换 shape。
- 每个回答/已规划分块只发起一次真实 `+chat`；首次响应不完整、strict JSON 无效或不符要求时，保留并报告该次失败，不自动重试或第二次替换；本地提取/保存/校验失败只修本地交付。
- `--model` 缺省时 CLI 回退 active profile 的 `resources.text.default`；显式传不同值时按 profile-defaults 做漂移提示。
- 排查已有请求报错：先整理请求证据（URL/SDK 方法版本、模型或接入点、HTTP 状态/错误码/RequestId），缺项写“未提供”；不用新推理或新建凭证代替取证。
  - 协议字段位置：Chat `/api/v3/chat/completions` 输入 `messages`，输出长度 `max_tokens`/`max_completion_tokens`，结构化输出 `response_format`；Responses `/api/v3/responses` 输入 `input`，输出长度 `max_output_tokens`，结构化输出 `text.format`。
  - `unknown field` 只表明处理链某层拒绝了字段，不能单凭错误文本锁定协议/模型/SDK/网关。
- 模型能力提示（stderr `warn:`）只警告不阻断；声明集 ≠ 服务端接受集，只按实际元数据提示；缺 reasoning 元数据时静默跳过，不把其他 capability 当 reasoning 声明。
- 智能模型路由：不支持 Responses API、图片/视频或上下文缓存；`top_logprobs`/`logprobs`/`logit_bias`/`stop`/`tool_choice`/`parallel_tool_calls` 会报错。`+chat` 默认走 Responses，不能用来验证智能路由的 Chat API 路径。
- 模型访问 Responses API 的只读核对：已知完整版本化 ID 只跑 `models get <id>` 读 `api_support`，不用 `search` 候选摘要代替；`supported=true` 但实际 access 报错，是“目录声明支持，当前 Endpoint/账号路径不可用”。
- 长文分块：固定 `draft.md` + `progress.json`；每块先存原始响应与退出码再验收；`status=incomplete` 只交付已生成部分并说明缺口；失败块保留错误与缺口，已保存正文核对后再推进下一块。

## 2. 生成（+gen）

真实生成是工作流，不是猜一条命令：① 本次资源从哪来 → ② 模型支持哪些参数 → ②.5 批量/多阶段额度预检 → ③ 按可用参数生成。

### Step 1 解析资源

- 用户显式给 Endpoint：`arkcli resources resolve "$ENDPOINT" --format json`，读 `generation_modality` / `resource_region`；不按 Endpoint ID 或绑定模型名的 `seedream`/`seedance` 子串猜模态。
- 未给 Endpoint：`arkcli resources list --modality image|video`，读 `items[].id` 作候选；platform → EP，agent-plan/agent-plan-team → 套餐视觉模型名，coding-plan → platform Endpoint + 后付费 Key。
- 选定一个 `$MODEL` 贯穿 Step 2/3；`is_default: true` 只表默认偏好；核对 `invocable` / `required_overrides` / `data_plane` / `credential_kind`。

### Step 2 查可用参数

```text
arkcli models get "$MODEL" --transform supported_params
```

- 只能用 `support=true` 的参数，取值落在 `min/max/enum` 内；`description` 逐条读（值域/条件子集/跨参数依赖/替代方案四类硬约束都在里面）。
- `default` 与 `min/max` 冲突时以 `default` 为准；目录声明合法却被本地校验拒绝时，保留冲突证据报告，不用 `--force` 掩盖。
- EP（`ep-xxx`）不交给 `models get`：用 Step 1 权威绑定的 FoundationModel 查 `model_name` + `--version`；CustomModel 只可用 `base_model_*` 查 lineage。
- `supported_params` 为空/null：该版本未配目录或不可解析；不手动猜参数，`+gen` 套 modality 兜底默认（video 720p/5s；image 不填 size）。

### Step 2.5 批量预算预检

批量候选、长视频拆段、续写链等多个收费任务时，先列总候选数、阶段数、理论 create 总数与依赖；Agent Plan 批量跑 `usage plan` 与 `usage balance --type free-quota` 快照。快照不是预占；相关桶已耗尽不启动只可能完成一半的批次。没有无计费 Key 探测时，把第一个本来就要交付的任务作数据面准入，不另生成测试图。

### Step 3 生成

```text
arkcli +gen --model "$MODEL" --modality image|video "<prompt>"
# 参考素材：--input @ref.jpg（可多次）
```

- 模态解析优先级：显式 `--modality` > `output_modalities` > task types > `unknown`；元数据冲突/缺失返回 `unknown`，提示显式传 `--modality`，禁止静默猜测。
- 视频输入角色（Seedance 2.x 严格校验，不靠“第一张默认首帧”猜）：

| 意图 | 写法 |
|---|---|
| 单图首帧 | `--input first_frame:@start.jpg` |
| 首帧 + 尾帧 | `--input first_frame:@start.jpg --input last_frame:@end.jpg` |
| 多参考（人物/服装/场景/风格） | `--input reference_image:@ref1.jpg --input reference_image:@ref2.jpg` |
| 参考视频/续写 | `--input reference_video:@ref.mp4`，可再加 `reference_image` |

`first:`/`last:`/`ref:` 是别名，不要混用；带视频/音频的素材每个都必须带 role；首帧/首尾帧模式与多参考模式互斥；多图未说明角色时先确认。

### Step 4 结果处理

| 模态 | 默认行为 | 读法 |
|---|---|---|
| 视频 | 异步：立即返回 `task_id` + `status=queued`（**不是失败**） | `arkcli gen get <task_id> --open` 轮询到 `succeeded`，自动下载本地并回带 `local_path`；不重提 `+gen` |
| 视频 + `--wait` | 同步阻塞到完成，超 `--timeout`（默认 10m）放弃 | 长视频调大 `--timeout 30m`；到点返回 `type: timeout` + task id，任务仍在渲染，继续 `gen get` 轮询 |
| 图片 | 同步：直接返回 `output_url` + `local_path` | `--open` 让成品直接弹出 |

- 产物默认自动下载到 CWD（`--save-to <dir>`；`--save-to=""` 关闭）；预签名 `output_url` 24h 失效，优先引用 `local_path`。
- 给真人出图/出视频的 `+gen` 与轮询成功的 `gen get` 默认加 `--open`（agent 非 TTY，不加只有路径）；“别打开/脚本里/批量 >4 张”才省略或 `--no-open`。
- 轮询脚本契约：`gen get --save-to=""` 只读状态，phase 取 `.status.phase`，对 `succeeded`/`failed`/`cancelled` 显式分支；`succeeded` 最多再下载一次；整个脚本只查已有 task，禁止轮询/失败分支重跑 `+gen`。
- 任务历史：`arkcli gen list`；删除：`arkcli gen delete <task-id>`；素材库：`gen gallery list/clean`。

### TTS 语音合成

Agent Plan 个人版/企业版语音合成走 `arkcli +gen --modality audio <text>`（HTTP/WS 单向双向、增量文本流、比特率、情绪强度、字幕）；使用已绑定 profile 的个人版专属 Key 或企业版席位 Key，不创建 Endpoint。其他广场语音模型只做发现。

### 常见降级

- 模型名 `not found`：按 models-and-pricing.md 归一化规则用 `models search` 核对，不能仅凭此认定下线。
- 报 `has not activated the model`：按授权流程开通（非 TTY 下开通被硬拒，交还真人）；`BalanceNotEnough` 报告实际余额/门槛，不硬编码充值金额。
- 参数被拒（`param_not_supported`）：对照精确版本目录与实际参数；目录支持但 CLI 拒绝时保留冲突证据，不擅自换调用 ID、删硬要求或 `--force` 绕过。
- 内容审核拦截（`ContentRiskBlocked` / `*SensitiveContentDetected`）：不是参数问题，`--force` 绕不过；调整 prompt/素材敏感内容后重试；结构化拦截原因转 `doctor error <code>`。

## 3. 专项理解（+understand）

默认配方复用 Responses API 引擎，每个 sub-skill 是一条配方 `{模态, fallback 模型, 内置 system prompt}`；Platform Profile 省略 `--model` 时用当前 Profile 的 `Resources.Text.Default` Endpoint，Plan 类 Profile 才用 recipe fallback 模型。

### 命令形态

```text
arkcli +understand <sub-skill> --input @file [prompt]
```

- `args[0]` 命中注册表 → 显式 sub-skill，其余位置参数叠加在内置 prompt 之上；不命中 → 整段当 prompt，按首个 `--input` 文件模态自动路由。
- 必须有 `--input`，否则 `missing_input`；纯 prompt 推不出配方。
- 返回值与 `+chat` 一致（扁平 schema）；audio 内联 base64，上限 25MB；image/video/doc 走 Files API 自动上传。
- 本地文件用 `@` 前缀；远程用 `https://` / `tos://` URL；`--system-prompt-append` / `--system-prompt-override` 微调指令。

### 12 个 sub-skill

| sub-skill | 模态 | 一句话用途 |
|---|---|---|
| `image-caption` | image | 单/多图描述、OCR（保留原文，不意译） |
| `image-grounding` | image | 视觉定位：输出 bbox `(x1,y1,x2,y2)` + confidence |
| `image-gui` | image | GUI 截图 → 可执行操作序列（12 类操作 JSON 数组） |
| `doc-extract` | file | PDF/文档按 schema 抽取结构化 JSON（缺失填 null，保留 page） |
| `video-summary` | video | 视频总结：overall / segment / chapter + 关键时间点 |
| `video-qa` | video | 视频问答：画面+音频+时间轴精准回答 |
| `vau` | video | 音视频联合理解：声音元素分析报告 |
| `asr` | audio | 语音转写：仅纯文本，无前缀/格式 |
| `asr-align` | audio | 字幕打轴：默认 SRT（序号+起止时间+文本） |
| `asr-speakers` | audio | 多说话人转写：标 `[spk0]`/`[spk1]` |
| `ast` | audio | 语音翻译：音频译成文本 |
| `meeting-minutes` | audio | 会议纪要：结构化 markdown（主题/参会人/要点/决议/待跟进） |

省略 sub-skill 时自动路由：image → `image-caption`；video → `video-qa`；audio → `asr`；file → `doc-extract`。只按文件模态兜底，不做 prompt 关键词级路由；要非默认 sub-skill 显式写名。

### 原生 ASR 分支

Agent Plan 个人/企业版 Seed ASR 2.0：`+understand asr` 或 `asr-align`，显式 `--audio-protocol ws-bidirectional`（流式）或 `ws-unidirectional`（完整音频后返回）；也可 `--model doubao-seed-asr-2.0`。专属/席位 Key、原生 ASR 参数与真实时间戳，不走 Responses 配方、Endpoint 或临时 Key/Base URL。

## 4. Managed Agent（arkcli agent）

控制面优先走 ForTop/OpenTOP；Session 运行时、事件、线程、Files 走数据面直联；MCP OAuth 先查后端 provider，再用 `arkcli agent +mcp-login`。

### 路径与命令

| 意图 | 命令 |
|---|---|
| 仅开通 MA 服务（火山） | `arkcli agent activate` |
| 创建/更新/删除 Agent | `arkcli agent agent create / get / list / update` |
| 复制已有 Agent 改名/局部覆盖 | `arkcli +new-agent --fork <agent-id> [--name <new-name>]` |
| 选主模型 / 工具绑定模型 | `arkcli agent model list [--query <意图>] [--usage agent\|tool\|vision]`；`agent model config <foundation-model-name>` 查运行参数 |
| Skill 管理 | `agent skill list --source custom\|ark\|all`；`skill create --zip <file>`；`skill github scan/import`；`skill update/delete/download/set-protection` |
| 环境 | `agent env create / list`；`env work list / get / stats / stop`；`--setup-script @./bootstrap.sh`；`--runtime-type self_hosted` 自托管 |
| 会话 | `agent session create / get / list / upgrade / compact`；`session resources add <sid> --path <file>`；`session threads list` |
| 会话对话 | `arkcli +new session`；`events send`（`--stream` 跟随 event cursor；`--poll` 大 payload）；`events stream`；`+tail` |
| Files | `agent file upload / list / wait` |
| 记忆 | `agent memory-store list`；`memory-store memories list` |
| Dream 任务（火山） | `agent dream create / list / get / cancel / wait` |
| Vault / MCP OAuth | `agent vault create / list`；`vault credentials create`；`vault oauth-flow create`；`vault env-oauth-flow create`；`vault oauth-provider list` |
| 诊断/导出 | `arkcli +debug <session-id>`；`arkcli +export <session-id>` |

### 纪律

- 创建成功必须回读 `agent agent get <agent-id> --format json`，展示服务端最终 Model/System/Tools/Skills/McpServers 与扩展配置。
- 未指定主模型时，创建任务可按 `--query` 详情、实时资格与意图择优并说明依据；明确硬指标须用对应版本 metadata 验证；多个候选能力/费用实质影响结果且无法安全判断时，停点让用户选。择优不替代执行授权，也不适用复制/更新/删除时的目标消歧。
- 未指定 Skill：先查本账号 custom，未命中再查 market/SkillHub；本地 zip 先 `skill create --zip` 拿 `skill-...` ID 再创建 Agent。
- 未指定工具：用 CLI 注入的完整默认工具集；显式 `--tool` 全量替换默认工具；未明确要求工具模型绑定时不查询工具模型，不自行添加生图/视频模型。
- 未指定环境：先确认 Session 实际 Project，再选同 Project 的 Environment 显式传 ID；不从 account-wide 结果直接取最新环境。
- 认证：未显式提供 API Key 时，MA 用 `type=platform` Profile，不自动用 Agent/Coding Plan 套餐凭证；需要时显式 `--profile <platform-profile>`，不自动 `profile use` 改全局默认。数据面接受显式 `--api-key`/`ARK_API_KEY`。
- Vision/Ultra 视觉 Agent 走 `--usage vision`；BYOK 第三方模型按 BYOK 配置与请求凭证处理，不强行匹配 ArkModels。
