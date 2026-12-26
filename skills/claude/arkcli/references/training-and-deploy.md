# 训练与部署（train-finetune / datasets / deploy / infer-endpoint / onboard）

> 读它之前：用户要提交/管理精调任务、准备训练数据集、导出训练产物，或创建/复用/管理推理接入点，或端到端把模型接入自己的服务。
> 合并来源：`arkcli-train-finetune`、`arkcli-datasets`、`arkcli-deploy`、`arkcli-infer-endpoint`、`arkcli-onboard`。

## 1. 执行面与凭证（先看）

- `train finetune *`、`dataset *`、`models finetune-config *` 都是**控制面**：用 SSO 派生 STS，先 `arkcli auth status`；控制面命令不消费数据面 `--api-key`/`--base-url`，显式传入会 fail-fast。
- SFT/LoRA/DPO/RL 是训练任务，不是 Agent Plan 模型调用；不转 `+chat`/`+gen`，也不按套餐额度选型。训练费用与能力以 `train finetune pricing` / `capability get` 实时结果为准。
- 本地 `--train-file`/`--validation-file` 由 CLI 自动上传 Ark 托管 TOS；最终请求用 `TosBucket`/`TosPaths`，不要把本地路径直接当后端数据地址。
- 开通/部署/精调/激活模型前先做实名检查（见 auth-and-config.md）。

## 2. 精调训练任务（train finetune，mcj-*）

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli train finetune create` | 创建任务；未指定 `--type` 默认 SFT，未指定方法默认 LoRA |
| `arkcli train finetune list [--mine] [--page-number N] [--page-size 1-100]` | 列出/筛选任务；“我的”必须 `--mine` |
| `arkcli train finetune get <mcj-id>` | 指定任务详情（不切环境、不扫其他任务） |
| `arkcli train finetune pricing --model <name> --type <type> [--billing-method token\|instance]` | 训练价格；instance 须精确 `--model-version` 与 `--type` |
| `arkcli train finetune capability get --model <name> --version <ver>` | 提交前能力/类型校验 |
| `arkcli train finetune metrics --from-step N --to-step M` | 指标曲线；`to-step` 必须严格大于 `from-step` |
| `arkcli train finetune logs <mcj-id> [--output <path>] [--follow]` | 日志；`--follow` 仅活跃任务持续轮询，终态后自动退出 |
| `arkcli train finetune trajectory list <mcj-id> --full` | 完整 rollout trajectory（不存在 `train trajectory` 路径） |
| `arkcli train finetune pause` / `resume` / `stop` / `update` | 任务生命周期；`resume` 可在后端允许时重试 Failed/Terminated |
| `arkcli train finetune download <mcj-id>` | 下载任务实际使用的训练/验证集 |
| `arkcli train finetune artifacts list` / `export` | 指标选 step、导出产物为 custom model |
| `arkcli train finetune resource-group list` | 稳定资源组查询；`allowed=true` 且 `matched=true` 的 ID 才能传 `create --resource-group` |
| `arkcli train finetune sdk login` | 精调 SDK fallback（见下） |

### 纪律

- `mcj-*` 是不透明资源 ID：不按日期片段/后缀单词/哈希格式断言无效，不改写用户给出的 ID。用户要求不切环境只查指定任务时，禁止 `list` 扫描、切 profile/project/region 或查其他账号。
- 提交前以精确模型/版本查 `capability get` 或 `models finetune-config <model> <version> --type <type>`；支持类型为空/未知时停下核对，不暴力枚举 SFT/LoRA/DPO。
- 价格 `--model` 用权威基础模型名，不把带版本拼接 ID 当名称；能力、超参、价格与 create 必须对应同一训练方法。
- DPO/DPO-LoRA 不机械继承 SFT 的数据容错与 shuffle 参数；超参名值按实时 schema，不照抄历史 `dpo_beta`。
- 数据必须是用户提供或明确授权的真实文件、TOS URI、Dataset/preset 引用；占位 bucket/path 只用于说明，不发真实提交。
- `create` 不支持本地 `--dry-run`；在线 `--estimate` 会上传本地训练/验证集，须遵守上传确认；训练 token 估算不含验证集。在线校验、费用估算、真实提交分别报告。
- 全量训练：当前 ArkCLI 不支持对全量产物部署，训练完成后的部署需到控制台完成，创建前提示。
- 手动分页：`--page-number >=1`，`--page-size` 1–100；第 2 页及以后超出 `total_count` 是参数错误，空页不当有效结果。

### SDK Fallback Gate

精调 SDK 是 fallback 不是默认入口。仅当 ArkCLI 无法完成而 SDK 能完成时进入：自定义 grader/rollout plugin、复杂 RL 流程、自定义 job YAML、自定义训练代码、当前 CLI 版本缺能力。先检查当前 `train finetune`、`models finetune-config` 与 `--help` 能否完整表达；命中 fallback 时暂停询问用户，明确确认后才安装 SDK 并继续；拒绝则不安装、不提交。

## 3. 数据集（dataset，ds-* / dsv-*）

独立 Dataset 生命周期；精调工作流中的数据校验与 Dataset 引用由精调链路编排。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli dataset create` | 创建 Dataset 及首个 V1；`--dataset-format` 只接受 `LLMSft`/`LLMPretrain`/`LLMDPO`/`LLMRL`/`EmbeddingSft`/`ImageGenSft`/`VideoGenSft` |
| `arkcli dataset version create` | 为已有 Dataset 新版本 |
| `arkcli dataset list` / `get <id>` / `update <id>` / `delete <id>` | 生命周期 |
| `arkcli dataset validate` | 按目标模型、精确版本、训练类型做服务端校验 |
| `arkcli dataset download` / `dataset version download <id> <Vn\|dsv-*>` | 下载版本 TOS 对象；不覆盖已有文件 |
| `arkcli dataset version list` / `version get <id> <Vn\|dsv-*> [--preview]` | 版本查询；`--preview` 每对象最多 100 KiB |

### 守卫

- `--local` 与 `--tos-uri` 互斥；本地只接受 `.jsonl`，最多 20 个文件；多个 TOS URI 必须同一 bucket，且能被当前身份列举、至少含一个 `.jsonl`。
- 不复用 CLI 上传结果中的 `ds-ds/*` 暂存路径；用已注册版本的 `ark/dataset/<dataset-id>/<dataset-version-id>/` 路径。
- 创建/新增版本先逐个校验；`ValidateDataset.StorageRawLocation.Storage` 不发 AccountID，但 `CreateDatasetVersion.Storage` 必须发当前账号数值型 AccountID；正式版本号以服务端响应 `Version` 为准。任一步失败保留已上传对象/已创建 Dataset，不臆造回滚。
- 删除前先展示版本数、存储路径数、对象数与总字节数，再单独确认。
- 创建/版本/校验/下载/更新/删除支持叶子级 `--dry-run`；只读 list/get 不用；`version get --preview` 是真实只读查询，不是 Client Preview。

## 4. 接入点创建（+deploy，带护栏产品工作流）

普通“创建/新建/部署 Endpoint”的统一首选入口；明确型号创建也由本族接管（含 Retiring 型号）。

### 命令

```text
arkcli +deploy --name <ep-name> --model <model-id> [...]
```

- 整个能力就是一个 `+deploy` 命令加 flag；**没有** `arkcli deploy ...` / `arkcli endpoint create` / `arkcli +deploy create` 等子命令。
- `--name`、`--model` 必填；JSON 类 flag（`--rate-limit`/`--moderation`/`--intelligent-router`/`--tags`）字段名 PascalCase：`Rpm`/`Tpm`/`Strategy`/`Mode`。
- `--set-default <modality>`：部署成功后自动把新 Endpoint 设为 active profile 该模态默认资源；失败仅 stderr warn，不阻断主流程。
- 本工作流依赖在线探测，**不支持 `--dry-run`**；执行前与用户显式确认最终参数。

### 模型澄清与候选

- 用户最终目标仍是创建 Endpoint 时，即使模型 ID 不全也留在本工作流；`models` 只是临时只读候选查询。
- 候选来自本轮实时结构化输出：初次 `models search "<keyword>" --size 10 --format json`；读 `display_name/name/primary_version/lifecycle_status/input_modalities/output_modalities/create_time/update_time`；默认按 `create_time` 倒序。
- 0/1/N 收敛；用户选定前停止，不替选第一项。模型选定不等于授权创建。
- 显式指定型号时保留目标，不按 Published 过滤；Retiring 提示生命周期风险，不单独证明服务端必拒。

### 开通与实名闸门

- 目标基础模型未开通时，`+deploy` 会触发“开通模型”（账号级计费写）。**非 TTY 环境开通被硬拒，`--yes` 也不放行**；返回 `model_activation_required` + console 链接，必须结束本轮把开通（计费）交还真人。严禁自己补 `--yes`/`echo Y`/设 `ARKCLI_ALLOW_HEADLESS_ACTIVATION` 替用户开通。
- 实名前置：第一步先 `auth status` 读 `volc_sso.identity.verified`，`false` 即停并贴实名页等待；不要先试 `+deploy` 撞模型无效/未开通报错再回头查实名。
- 自定义模型 ID（`cm-xxxxx`）创建前先查是否已有引用它且 Running 的 Endpoint；有则直接复用并输出已有 endpoint-id，不建第二个计费资源。

### 示例代码落盘

`+deploy` 创建成功后自动把多语言调用示例写到 `./ark-examples/<ep-id>/`（best-effort，取不到只软提示）；按基础模型名另出一份用 `+code-example`（见 docs-and-examples.md）。

## 5. 接入点全生命周期（infer endpoint，raw CRUD）

**正向触发**：用户明确要求脚本化/CI/无护栏/原始 raw CRUD 创建 Endpoint；以及对**已有** Endpoint 的获取、列表、启动、停止、删除、更新、滚动升级。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli infer endpoint create` | 原始 CRUD 创建；flag 集是 `+deploy` 子集，差别在“有没有工作流护栏”；`--billing-method` 当前只支持 `token` |
| `arkcli infer endpoint list [--mine --page-all --page-size 100]` | 列表；“我的接入点”必须 `--mine --page-all`（服务端 `sys:ark:createdBy` 过滤） |
| `arkcli infer endpoint get <id>` | 详情 |
| `arkcli infer endpoint start` / `stop` | 启停 |
| `arkcli infer endpoint update <id>` | 更新 |
| `arkcli infer endpoint delete <id>` | 删除 |
| `arkcli infer endpoint rolling create / get / list / cancel / rollback` | 滚动升级 |
| `arkcli infer endpoint ptu rolling ...` / `seamless-rolling ...` | PTU 滚动 / 无缝滚动 |
| `arkcli infer endpoint router rolling get / set` | 路由滚动 |

### 边界与纪律

- `infer endpoint create` 不含 `+deploy` 的自定义模型复用检查（避免重复计费）；实名前置 foundation 路径同样触发 `EnsureModelAvailable`。
- 已有 `Id` 后不要再 `+deploy` 二次部署；要调用示例转 `+code-example`。
- “我的接入点”为空的三级恢复：① `--mine` 成功且 `.TotalCount==0`/`.Items==[]` 才进下一层；② 按 usage stats 查当前 Key 用过的 EP，逐个 `get` 保留 `--status`/`--model`，NotFound 单列“历史调用过、当前不可见”；③ 第二层也空，询问是否查账号全量，授权后取消 `--mine` 并标注范围。鉴权/权限/网络/参数错误及分页不完整不能当空结果。
- NotFound 排障：不按 ID 长度/形状/其他 ID 猜缺后缀。先 `infer endpoint list --page-all` 本地匹配前缀唯一真实 ID；再用 usage stats 核对历史用量。当前列表有唯一完整 ID → 复述真实 ID；列表无记录但历史有 → “曾经有调用，当前不可见”；两处都无 → “未找到”，建议核对原始 ID/profile/region，禁止为继续任务创建 Endpoint、切 profile 或走 Raw API。
- 语音模型（TTS/ASR/配音/播客/音色/实时语音交互，`*-tts-*`/`*-asr-*`/`seedasr-*`）不是 Endpoint create 目标，raw CRUD 也不绕过；只转 models 做广场发现。

## 6. 端到端接入向导（onboard）

意图级目标：“我想在 app/服务里用豆包”“怎么把方舟模型接进来”“帮我接入 XX 模型”，但不含 deploy/部署关键词。本向导只编排顺序与分支，私有命令细节归各 owning skill。

```text
Step 0  认证 + 实名闸门（auth-and-config.md）
Step 1  选模型：models search/get；命中语音模型即停，只说明广场可搜边界
Step 2  查是否已有可复用 Endpoint：infer endpoint list --mine
          ├─ 有 EP 且【绑定目标模型/版本】+【状态可用】→ 复用其 endpoint-id，跳 Step 4
          └─ 无匹配 EP → Step 3
Step 3  创建 Endpoint：+deploy（唯一写操作，只读核对 + 确认；不支持 --dry-run）
Step 4  (可选) 生成调用示例：+code-example；版本覆盖不全时降级控制台示例页
Step 5  回执：endpoint-id + 一句话“怎么在代码里用它”
```

- Step 2 必查但只复用“匹配”的：别的模型的 EP 不算匹配；多个匹配用结构化选择展示 ID/绑定模型/版本/状态/名称，选定后不重查同一批。
- 已明确说“部署/创建 endpoint/deploy” → 直接走 `+deploy`；只想试效果/问一句/出一张图 → `+chat`/`+gen`；只看示例代码且已知模型名 → `+code-example`。
- 离线/`--help` 验证模式：用户禁止远端查询时跳过 Step 1 实际查询；`--help` 模式只验证命令选择，不执行创建/部署/登录/真实资源查询。
