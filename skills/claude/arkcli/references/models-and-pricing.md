# 模型与计价（models / pricing / custommodel / resources）

> 读它之前：用户要找模型、看模型详情/能力/性能、查自定义模型仓库、看当前 Profile 可用资源，或问单价/套餐价/免费额度。
> 合并来源：`arkcli-models`、`arkcli-pricing`、`arkcli-custommodel`、`arkcli-resources`。

## 1. 模型目录（models）

优先使用产品命令 `arkcli models ...`；只有产品命令覆盖不了才回退 Raw API。本族是其他业务链路的依赖 skill：为 `+chat`/`+gen`/`+deploy` 挑模型时先只读查询，查完回到原任务。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli models list` | 列公共基础模型目录（分页/筛选） |
| `arkcli models search "<keyword>" [--size 10] [--format json]` | 按名称/家族/能力/模态检索候选 |
| `arkcli models get <model-id> [--version <ver>] --format json` | 单模型详情：模态、`supported_params`、`api_support`、`pricing`、生命周期 |
| `arkcli models activate <model-name>` | 开通/激活模型服务（账号级计费写动作，二次确认） |
| `arkcli models performance rank` / `trend` / `input-length` | Volc：TTFT/TPOT 性能排行、延迟趋势、输入长度对比 |
| `arkcli models finetune-config <model> <version> --type <type>` | 按版本校验精调能力与超参（精调链路用，见 training-and-deploy.md） |

### 选型流程

1. **第 0 步先查场景表**：按意图（复杂推理、图片生成、视频生成、角色扮演、字段抽取等）查策展场景标签 → 取推荐模型族名词干 → `models search <族名>` 回左表校验实时 lifecycle → 置顶推荐 + 2–3 备选。表里版本/full-id 只是起点，以 search 实时返回为准。
2. 只有明确数值/能力硬约束（“200K 上下文”“必须 functioncall”）且场景表无对应标签，或点名第三方/开源/历史模型时，才降级到 `search` + 命名启发式。
3. 候选字段取真实 `display_name/name/primary_version/lifecycle_status/input_modalities/output_modalities/create_time/update_time`；新接入优先 Published，排除 internal/test 与 Shutdown/Retiring；版本非空才拼 `name-version`，不猜日期。
4. 0/1/N 收敛：0 个补关键条件；1 个复述真实 ID；N 个且选择改变远端结果时询问，选定前停止 preview/create。

### 模型事实纪律

- 账号开通状态以 `models get` 的 `pricing.state` 为准：`Available` 已开通，`Unavailable` 权益不可用；缺失/null/未知标未核实。没有 Endpoint、没有价格、免费额度为零都不是未开通证据。
- `supported_params` 是按 `name` 识别的数组（嵌套 `properties` 同样是数组），先检查类型再 `.supported_params[] | select(.name == "<参数名>")`；`support=true` 才据此说支持。缺失/null/空数组说明本次无参数目录，不证明参数不支持。
- `api_support` 仅说明目录声明哪些 API 可用，不说明用户实际请求走了哪条 API；单 `unknown field` 不能证明用了 Responses。
- 场景表是“广场选型层”，数据源永远是 `models search`；“当前 profile 能不能调用、确切可调用 id”是下游可用性层，由 `resources list` → `models get` → `+chat`/`+gen` 负责。
- 模型名归一化：点号形态只在“点号 == 小写 DisplayName”时可用；带日期快照一律用连字符形态（`doubao-seedream-5-0-pro-260628`）；仍 `not found` 用 `models search <族名>` 核对规范名。
- 下线通知与广场目录是不同证据域：先核对对应产品官方下线公告（Agent Plan / Coding Plan / 按量 Endpoint 各自独立），再看账号实时清单；不把某套餐日期套到另一产品。

### 反唤起

- 最终目标是对话/生成/部署：本族只承担只读候选查询，owning skill 由创建路径确定。
- 找自己账号下的 Endpoint、看慢/报错：转 `doctor-and-helper.md`；公共榜单不用于 Endpoint 诊断。
- 鉴权/profile/base-url 排障：转 `auth-and-config.md`。

## 2. 资源发现（resources，只读）

`arkcli resources` 域始终只读：即使用户在资源列表语境提出创建意图，也转 `training-and-deploy.md`，不由本域创建/修改/删除。

| 命令 | 说明 |
|---|---|
| `arkcli resources list --modality <text\|image\|video> [--profile <name>] --format json` | 列当前/指定 profile 可见资源与调用兼容性；每次打上游，无本地缓存 |
| `arkcli resources resolve <endpoint-id>` | 权威解析 Endpoint 绑定模型、模态、候选工作流与 region |

- 派发按 `profile.Type`：platform → `ListEndpoints`；agent-plan/coding-plan 的 text → 对应 VirtualModelID API。
- 输出 `items[]` 含 `id / resource_kind / data_plane / credential_kind / invocable / required_overrides`；`is_default` 只表默认偏好。`invocable=true` 只说明 Profile/资源类型兼容，不证明 Key 未失效、有权限或有额度。
- `resources list`（当前 Profile 资源发现）vs `models`（全平台目录）：前者按 profile.type 切 endpoint/plan/coding API，无缓存；后者走通用 ListFoundationModel。两者都不保证真实数据面调用成功。
- Coding Plan 个人/团队的 image/video 走 platform Endpoint 池 + 后付费 Key；团队席位 Key 不能发到该路径。

## 3. 自定义模型仓库（models custommodel，cm-*）

自定义模型（CustomModel，`cm-xxxxx`）与公共基础模型是两套独立资源。来源两类：`import`（从 TOS 上传权重，走 `upload`/`UploadModel`）；`customization`（精调任务产物，走 `train finetune artifacts export`/`CreateCustomModel`，两条 API 不互通）。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli models custommodel list [--mine] [--search <kw>] [--statuses ready]` | 列表；`--mine` 服务端原生按创建者过滤；`--sort-order` 只接受 `asc`/`desc` |
| `arkcli models custommodel get <cm-id>` | 详情、产物形态、活跃 endpoint 引用、artifact types |
| `arkcli models custommodel upload` | 从 TOS 导入权重；必填 `--name` / `--base-model <foundation-id>` / `--tos tos://<bucket>/<prefix>` |
| `arkcli models custommodel update <cm-id>` | 改名/改描述 |
| `arkcli models custommodel delete <cm-id>` | 删除；先查 `active_endpoints` 确认无引用，再单独确认 |
| `arkcli models custommodel available-quantizations <cm-id>` | 查可用量化模式与 `supported_inference_types_by_quantization` |
| `arkcli models custommodel quantize <cm-id> --quantization <mode>` | 提交量化任务；结果是独立新 `cm-xxxxx`；源模型/量化结果/最终 Endpoint 三类资源不混用 ID |

### 边界

- `cm-*` 不能直接传给 `+chat`/`+gen`；推理前必须先获得或部署 Endpoint。用户要求“用 cm-* 直接对话/试效果”时只说明边界与下一步选择，不擅自部署、查询 Endpoint 或发起推理。
- 生命周期状态机：`preparation → processing → ready`（成功）或 `failed`；导出场景另有 `exporting` / `exportfailed`。
- `upload`/`quantize` 是异步任务：返回后用 `get <id>` 轮询 status，不原地循环重提。
- 从精调 step（`global_step_N`）注册成 `cm-` 走精调产物导出，不用本族 `upload`。
- `--format table/csv` 时每条模型是一行；分页元数据保留用 JSON/YAML。

## 4. 计价（pricing）

“多少钱/询价”走 pricing；“买/续费”走 plans；“已花了多少”走 billing；“还剩多少额度”走 usage。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli pricing models [--model <id>] [--modality <enum>]` | 基础模型结算单价目录（按量、按 token）；`cm-*` 自动反查 base 并透出 `resolved_custom_model` |
| `arkcli pricing plans [--edition enterprise] [--plan <plan>]` | AgentPlan/CodingPlan 套餐订阅价（个人版 + 企业版共 12 档） |

### 模型 vs 套餐判别

| 用户措辞 | 命令 |
|---|---|
| “X 模型多少钱”“图生图多少钱一张” | `pricing models`，在 ChargeItems 抽对应 Type |
| “精调多少钱”“精调模型调用多少钱” | `pricing models`；`cm-*` 用 `--model cm-xxx` 看 `resolved_custom_model.customization_type` |
| “Agent Plan / Coding Plan 多少钱” | `pricing plans`；企业版加 `--edition enterprise` |

### 取值纪律

- `Price` 是含当前账号折扣的最终单价（后端已算），不再客户端折上折；`OriginalPrice` 是公示原价；`Price < OriginalPrice` 即有折扣。
- 缺价不等于免费或可调用；单项失败不能把整个目录报成空。空目录/缺计价项就说明价格源未覆盖，不外推调用能力。
- `--modality` 后端枚举是粗粒度：文本 `LLM`、图像/视频/3D `ComputerVision`、音频 `Audio`、向量 `Embedding`、路由 `Router`。用户说 video 时传 `ComputerVision`，响应里再筛 video 类模型。
- ChargeItem.Type 对照：推理 `InferencePrompt`+`InferenceCompletion`；批量 `BatchInference*`；上下文缓存 `ContextSessionHit`+`ContextSessionStorage`；精调训练 `Finetune`/`LoraFinetune`；精调推理 `FinetuneInference*`；图生图 `T2ICompletion`/`I2ICompletion`（精调 `FinetuneT2I*`/`FinetuneI2I*`）；视频 `T2V/I2V/V2VCompletion`；3D `To3DCompletion`；低延迟 `FastInference*`。
- 精调训练价格首选 `train finetune pricing --model <model> --type <type>`（按训练方法交叉校验），见 training-and-deploy.md。
- 企业版套餐无权限时，`pricing plans` 对应 6 行 enterprise 填 `AccessDenied`，其余 personal 正常返，是预期行为。
- 音频目录价格与调用能力分开：有返回 ChargeItems 才报价；TTS/ASR 调用、部署、用量统计不由此命令承诺。
