# 原子子命令索引（老词路由表）

> 合并前 26 个 arkcli-* 技能的全部原子命令在此保留。用户说任意旧命令名/旧说法，先在本表定位，再跳对应 reference。
> 分组：`auth-and-config` / `models-and-pricing` / `chat-and-inference` / `training-and-deploy` / `account-and-billing` / `docs-and-examples` / `doctor-and-helper`。

## 旧技能名 → 合并 reference

| 旧技能 | 归属 reference | 合并理由 |
|---|---|---|
| arkcli-auth | auth-and-config.md | 登录、身份、API Key 分池 |
| arkcli-config | auth-and-config.md | 配置归因、更新策略、废弃命令 |
| arkcli-profile | auth-and-config.md | Profile 切面与默认资源 |
| arkcli-shared | auth-and-config.md | 共享执行协议、全局 flags、执行上下文、故障分流 |
| arkcli-models | models-and-pricing.md | 基础模型目录、详情、激活、性能 |
| arkcli-pricing | models-and-pricing.md | 模型/套餐单价目录 |
| arkcli-custommodel | models-and-pricing.md | 自定义模型仓库（cm-*） |
| arkcli-resources | models-and-pricing.md | 当前 Profile 可用资源发现与 Endpoint 解析 |
| arkcli-chat | chat-and-inference.md | 开放式对话与多轮接续 |
| arkcli-gen | chat-and-inference.md | 图片/视频/TTS 生成 |
| arkcli-understand | chat-and-inference.md | 转写/抽取/定位等专项理解 |
| arkcli-agent | chat-and-inference.md | Managed Agent 及其 Session/Skill/Env/File/Memory/Vault |
| arkcli-train-finetune | training-and-deploy.md | 精调训练任务（mcj-*） |
| arkcli-datasets | training-and-deploy.md | 训练/验证数据集（ds-*/dsv-*） |
| arkcli-deploy | training-and-deploy.md | 带护栏接入点创建工作流（+deploy） |
| arkcli-infer-endpoint | training-and-deploy.md | 接入点全生命周期 raw CRUD |
| arkcli-onboard | training-and-deploy.md | 端到端接入向导编排 |
| arkcli-billing | account-and-billing.md | 已结算拆分账单 |
| arkcli-usage | account-and-billing.md | 用量与套餐额度快照 |
| arkcli-plans | account-and-billing.md | 套餐购买/续费/席位/Key 轮换 |
| arkcli-docs | docs-and-examples.md | 官方文档检索与 API 契约 |
| arkcli-code-example | docs-and-examples.md | 多语言 SDK/curl 示例生成 |
| arkcli-api-explorer | docs-and-examples.md | Raw API 兜底（arkcli api） |
| arkcli-doctor | doctor-and-helper.md | 业务侧诊断与错误码 |
| arkcli-helper | doctor-and-helper.md | 本地 Agent 的 Plan/Endpoint/MCP 配置 |
| arkcli-connect | doctor-and-helper.md | 内嵌 Skills 安装到本地 Agent |

## 命令名 → 用途 → reference

### 认证与配置（auth-and-config.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli auth status` | 查看当前认证状态、凭证健康度与 active profile 切面 |
| `arkcli auth whoami` | 当前身份（用户名/IAM 用户 ID/账号 ID） |
| `arkcli auth login` | 交互式选择登录方式 |
| `arkcli auth login volc-sso` | 浏览器 SSO 登录 |
| `arkcli auth login --no-browser` | 无浏览器 SSO Phase 1：取授权 URL 与 pending JSON |
| `arkcli auth login --no-browser --code <码>` | 无浏览器 SSO Phase 2：凭授权码完成登录 |
| `arkcli auth apikey` | 选择普通 API Key 写入 identity store |
| `arkcli auth apikey create` | 创建、验证并保存一把普通 API Key |
| `arkcli auth logout` | 删除本地凭证（破坏性） |
| `arkcli init-volc` | 云开发机/CI 零交互落 platform profile 并设默认 |
| `arkcli config reset` | 删除整个本地配置文件（破坏性） |
| `arkcli config set update.mode automatic\|disabled` | 写更新策略（隐式检查保留，不静默安装） |
| `arkcli config init/list/show/switch/delete` | 旧版 profile 命令（deprecated，0.2.x 删除） |
| `arkcli profile list` | 列出所有 profile（可能同步远端 Key 并回写库存） |
| `arkcli profile show [--profile <name>]` | 查看 profile（可能同步回写 Key） |
| `arkcli profile create --type <type> [--set-default]` | 新建 profile |
| `arkcli profile use <name>` | 切换默认 profile |
| `arkcli profile delete <name>` | 删除单个 profile（写操作） |
| `arkcli profile rename <name>` | 重命名 profile |
| `arkcli profile project [<project-name>]` | 换 active project |
| `arkcli profile set-default --modality <text\|image\|video> <id>` | 写当前 profile 该模态默认资源 |
| `arkcli profile apikey list` | 当前 profile 的 Key 库存 |
| `arkcli profile apikey refresh` | 同步后端 Key（反应式自愈） |
| `arkcli profile apikey use <api-key>` | 选另一把 Key 作 default |
| `arkcli profile models list` / `refresh` | Plan profile 默认模型清单 / 刷新 |
| `arkcli update` / `arkcli update --check` | 显式升级 / 只检查版本 |
| `arkcli exp` | 火山方舟体验入口（人类终端，需用户明确要求） |

### 模型与计价（models-and-pricing.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli models list` | 列公共基础模型目录（分页/筛选） |
| `arkcli models search "<keyword>"` | 按名称/家族/能力/模态检索候选 |
| `arkcli models get <model-id> [--version <ver>]` | 单模型详情：模态、参数、API 支持、计价、生命周期 |
| `arkcli models activate <model-name>` | 开通/激活模型服务（计费写动作） |
| `arkcli models performance rank` | TTFT/TPOT 性能排行 |
| `arkcli models performance trend` | 延迟趋势对比 |
| `arkcli models performance input-length` | 输入长度对比 |
| `arkcli models finetune-config <model> <version> --type <type>` | 按版本校验精调能力与超参 |
| `arkcli models custommodel list [--mine] [--search <kw>]` | 列自定义模型（cm-*） |
| `arkcli models custommodel get <cm-id>` | 自定义模型详情与产物形态 |
| `arkcli models custommodel upload` | 从 TOS 导入权重 |
| `arkcli models custommodel update <cm-id>` | 改名/改描述 |
| `arkcli models custommodel delete <cm-id>` | 删除自定义模型（先查引用） |
| `arkcli models custommodel available-quantizations <cm-id>` | 查可用量化模式 |
| `arkcli models custommodel quantize <cm-id> --quantization <mode>` | 提交量化任务（产物为新 cm-*） |
| `arkcli resources list --modality <text\|image\|video>` | 当前/指定 profile 可见资源与兼容性 |
| `arkcli resources resolve <endpoint-id>` | 权威解析 Endpoint 绑定模型、模态、候选工作流、region |
| `arkcli pricing models [--model <id>]` | 基础模型结算单价目录 |
| `arkcli pricing plans [--edition enterprise]` | AgentPlan/CodingPlan 套餐订阅价 |

### 对话与推理（chat-and-inference.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli +chat --model <id> "<prompt>"` | 开放式对话（Responses API） |
| `arkcli +chat --stream` | 流式输出（thinking + response 两段） |
| `arkcli +chat --instructions` | 系统级指令 |
| `arkcli +chat --input @file` | 多模态本地文件（图/视/音/通用文件） |
| `arkcli +chat --store --previous-response-id <id>` | 持久化 + 多轮接续 |
| `arkcli +chat --tools web_search` / `--tools-file` | 联网检索 / 自定义 function Tools |
| `arkcli +chat --text-format json_object\|json_schema` | 合法 JSON / Schema 强约束 |
| `arkcli chat get <response-id>` | 取已持久化 response |
| `arkcli chat list-input-items <id>` | 列 response 输入项 |
| `arkcli chat delete <id>` | 删除 response |
| `arkcli +gen --model <id> --modality image\|video "<prompt>"` | 图片/视频生成 |
| `arkcli +gen --modality audio <text>` | Agent Plan TTS 语音合成 |
| `arkcli +gen --input first_frame:@...` / `last_frame:@...` / `reference_image:@...` / `reference_video:@...` | 视频输入角色绑定 |
| `arkcli gen get <task-id> [--open]` | 轮询异步生成任务并下载成品 |
| `arkcli gen list` | 生成任务历史 |
| `arkcli gen delete <task-id>` | 删除生成任务 |
| `arkcli gen gallery list` / `clean` | 素材库浏览 / 清理 |
| `arkcli +understand image-caption` | 图片描述 / OCR |
| `arkcli +understand image-grounding` | 视觉定位 bbox + confidence |
| `arkcli +understand image-gui` | GUI 截图 → 可执行操作序列 |
| `arkcli +understand doc-extract` | 文档按 schema 抽取结构化 JSON |
| `arkcli +understand video-summary` | 视频总结（overall/segment/chapter） |
| `arkcli +understand video-qa` | 视频问答（画面+音频+时间轴） |
| `arkcli +understand vau` | 音视频联合理解 |
| `arkcli +understand asr` | 语音转写纯文本 |
| `arkcli +understand asr-align` | 字幕打轴（默认 SRT） |
| `arkcli +understand asr-speakers` | 多说话人转写 |
| `arkcli +understand ast` | 语音翻译 |
| `arkcli +understand meeting-minutes` | 会议纪要结构化 markdown |
| `arkcli agent activate` | 仅开通 MA 服务（火山） |
| `arkcli agent agent create / get / list / update` | Managed Agent 生命周期 |
| `arkcli +new-agent --fork <agent-id>` | 复制已有 Agent 改名/局部覆盖 |
| `arkcli agent model list [--usage agent\|tool\|vision]` | 选主模型 / 工具绑定模型 |
| `arkcli agent model config <foundation-model-name>` | 查模型运行参数 |
| `arkcli agent skill list --source custom\|ark\|all` | Skill 列表 |
| `arkcli agent skill create --zip <file>` | 本地 zip 创建 Skill |
| `arkcli agent skill github scan / import` | GitHub 扫描 / 导入 Skill |
| `arkcli agent skill update / delete / download / set-protection` | Skill 维护 |
| `arkcli agent env create / list` | 环境创建/列表 |
| `arkcli agent env work list / get / stats / stop` | 环境工作负载 |
| `arkcli agent session create / get / list / upgrade / compact` | Agent 会话管理 |
| `arkcli agent session resources add <sid> --path <file>` | 会话挂载资源 |
| `arkcli agent session threads list` | 会话线程列表 |
| `arkcli +new session` | 新建会话对话 |
| `arkcli agent events send` / `stream` / `+tail` | 会话事件发送/跟随/尾部跟踪 |
| `arkcli agent file upload / list / wait` | Files 上传/列表/等待 |
| `arkcli agent memory-store list` | 记忆库列表 |
| `arkcli agent memory-store memories list` | 记忆条目列表 |
| `arkcli agent dream create / list / get / cancel / wait` | Dream 任务 |
| `arkcli agent vault create / list` | Vault 管理 |
| `arkcli agent vault credentials create` | Vault 凭证 |
| `arkcli agent vault oauth-flow create` / `env-oauth-flow create` / `oauth-provider list` | MCP OAuth 流程 |
| `arkcli +debug <session-id>` | 会话诊断导出 |
| `arkcli +export <session-id>` | 会话导出 |

### 训练与部署（training-and-deploy.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli train finetune create` | 创建精调任务（默认 SFT/LoRA） |
| `arkcli train finetune list [--mine]` | 列出/筛选精调任务 |
| `arkcli train finetune get <mcj-id>` | 指定任务详情 |
| `arkcli train finetune pricing --model <name> --type <type>` | 训练价格 |
| `arkcli train finetune capability get --model <name> --version <ver>` | 提交前能力/类型校验 |
| `arkcli train finetune metrics` | 指标曲线 |
| `arkcli train finetune logs <mcj-id> [--follow]` | 任务日志 |
| `arkcli train finetune trajectory list <mcj-id> --full` | 完整 rollout trajectory |
| `arkcli train finetune pause / resume / stop / update` | 任务生命周期 |
| `arkcli train finetune download <mcj-id>` | 下载任务实际使用的数据集 |
| `arkcli train finetune artifacts list / export` | 指标选 step、导出产物为 custom model |
| `arkcli train finetune resource-group list` | 稳定资源组查询 |
| `arkcli train finetune sdk login` | 精调 SDK fallback 登录 |
| `arkcli dataset create` | 创建 Dataset 及首个版本 |
| `arkcli dataset version create` | 为已有 Dataset 新版本 |
| `arkcli dataset list / get / update / delete` | Dataset 生命周期 |
| `arkcli dataset validate` | 按模型/版本/类型服务端校验 |
| `arkcli dataset download` | 下载版本 TOS 对象 |
| `arkcli dataset version list / get <id> <Vn\|dsv-*>` | 版本查询（`--preview` 抽样） |
| `arkcli +deploy --name <ep> --model <id>` | 带护栏创建接入点（唯一工作流入口） |
| `arkcli infer endpoint create` | 脚本化/无护栏 raw CRUD 创建接入点 |
| `arkcli infer endpoint list [--mine]` | 接入点列表 |
| `arkcli infer endpoint get <id>` | 接入点详情 |
| `arkcli infer endpoint start / stop` | 启停接入点 |
| `arkcli infer endpoint update <id>` | 更新接入点 |
| `arkcli infer endpoint delete <id>` | 删除接入点 |
| `arkcli infer endpoint rolling create / get / list / cancel / rollback` | 滚动升级 |
| `arkcli infer endpoint ptu rolling ...` | PTU 滚动 |
| `arkcli infer endpoint seamless-rolling ...` | 无缝滚动 |
| `arkcli infer endpoint router rolling get / set` | 路由滚动 |
| （onboard 向导） | 编排：认证→选模型→复用/创建 Endpoint→示例代码→回执，无独立叶子命令 |

### 账户与账单（account-and-billing.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli plans get` | 持有哪些套餐 + 状态 |
| `arkcli plans buy` | 下单买套餐（计费写操作，协议闸门） |
| `arkcli plans renew` | 续费已有套餐 |
| `arkcli plans model-list --plan <plan>` | 套餐文本/路由模型清单 |
| `arkcli plans model-apply` | 应用套餐模型选择 |
| `arkcli plans harness-status` | 只读查看本机 Harness MCP 安装与 Key 就绪 |
| `arkcli plans personal rotate-apikey` | 个人版专属 Key 轮换 |
| `arkcli plans team seat-list` | 团队席位列表 |
| `arkcli plans team seat-assign` | 给员工分配席位 |
| `arkcli plans team rotate-apikey` | 团队席位 Key 轮换 |
| `arkcli usage stats --start <date>` | 平台 Token/请求数推理用量 |
| `arkcli usage plan [--product <sku>]` | 订阅套餐 quota 快照 |
| `arkcli usage plan-details --start <date>` | Agent Plan 按模型/套餐内外明细 |
| `arkcli usage balance --type free-quota\|media-asset\|plan` | 免费额度/素材库/套餐余额 |
| `arkcli usage seats --product <plan>` | 团队席位用量 admin 视角 |
| `arkcli billing list --start <YYYY-MM>` | 已结算拆分账单 |

### 文档与示例（docs-and-examples.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli docs list [--query <kw>] [--limit N]` | 浏览/筛选官方文档目录 |
| `arkcli docs get "<路径或 URL>" --compact` | 读官方文档正文 |
| `arkcli docs apis list` | 列公开 API 契约与标识 |
| `arkcli docs apis spec --id <id>` | 读精确 OpenAPI schema/必填字段 |
| `arkcli docs search "<关键词>"` | 官方文档语义检索 |
| `arkcli +code-example --model <name>` | 生成多语言 SDK/curl 示例并落盘 |
| `arkcli api --list` | 枚举本地注册的底层 Action |
| `arkcli api <action> --params '{...}'` | 调已注册底层 Action（兜底，非默认入口） |

### 诊断与本地接入（doctor-and-helper.md）

| 命令 | 一句话用途 |
|---|---|
| `arkcli doctor cli` | CLI 版本/登录态/配置/解析链路/环境诊断 |
| `arkcli doctor account` | 账号、实名、套餐权益、Key 健康诊断 |
| `arkcli doctor infer-endpoint <ep-id>` | 单接入点状态/绑定模型/慢与报错诊断 |
| `arkcli doctor model <name-or-id>` | 模型可用性/版本/生命周期/参数核对 |
| `arkcli doctor error <code>` | 产品错误码解析与隔离步骤 |
| `arkcli doctor metrics` | 模型/接入点延迟、吞吐、TTFT/TPOT 指标 |
| `arkcli doctor report` | 打包可复核上下文提交官方排障 |
| `arkcli doctor media <path\|url\|tos>` | 图片/音频/视频来源可读性验证 |
| `arkcli helper list` | 支持的本地 Agent 与安装/配置状态 |
| `arkcli helper configure <harness>` | 改 model/provider（Plan model / Platform endpoint） |
| `arkcli helper mcp [target]` | 只配 Harness MCP 工具，不改 model |
| `arkcli helper supabase` | 装 byted-supabase-cli + skill + 注入登录态 |
| `arkcli helper reset <harness>` | 完整回滚 ArkCLI 注入项 |
| `arkcli +connect list` | 内嵌 Skills 安装状态 |
| `arkcli +connect install <skill-name>` | 安装内嵌 Skill 到本地 Agent |
| `arkcli +connect uninstall <skill-name>` | 移除内嵌 Skill |
| `arkcli +connect info <skill-name>` | 查看内嵌 Skill 说明与目标 |
