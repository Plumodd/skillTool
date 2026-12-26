# 认证与配置（auth / config / profile / shared）

> 读它之前：用户卡在登录、鉴权、身份、Profile、默认资源或配置归因问题上。读完仍定位不到，转 `doctor-and-helper.md` 的故障分流。
> 合并来源：`arkcli-shared`（共享执行协议）、`arkcli-auth`、`arkcli-config`、`arkcli-profile`。

## 1. 共享执行协议（所有业务命令前置）

### 事实与交付闸门

- 最终事实必须对应实际返回、已读文档正文或已查看输入；未看图片用“参考图”等中性称呼，不从文件名、display_name 或生成 prompt 推断物体、颜色、人物。
- 查询覆盖范围与返回状态分开报告：截断、分页未完成或只取部分行时，只描述已核对部分；接口行为必须来自真实契约、官方正文或实际界面。
- 生成/创建成功以真实终态和返回的产物/资源 ID 为准；本地保存、附件提交和最终答复分别验收。已完成部分保留交付，未完成项准确列出。

### 排障交付三段式

1. **已验证**：列出本次检查的账号/资源、时间、协议与实际结果，仅披露必要非敏感标识；原请求与本机对照分开。
2. **仍未知**：点明尚未取得的原客户端 URL、模型、时间或错误，说明它使哪条结论不能成立。
3. **下一步**：按现有证据给最短条件分支；没有新请求成本授权时不追加推理测试。

### 调用归因前缀（AI Agent 执行 arkcli 时）

每条业务命令都带单命令环境变量前缀，标记来源并冻结本次 workflow 的 CLI 版本；只给当前命令加，不 `export` 到整个 shell：

```text
ARKCLI_NO_UPDATE_NOTIFIER=1
ARKCLI_CALLER_TYPE=ai_agent
ARKCLI_CALLER_NAME=<agent-id，如 claude-code/codex/opencode；未知用 unknown_agent>
ARKCLI_SKILL_NAME=<当前业务族，如 arkcli-gen>
arkcli <command> ...
```

- `ARKCLI_NO_UPDATE_NOTIFIER=1` 覆盖全部隐式更新活动（缓存读取/刷新、提示、automatic 调度），不阻止用户明确要求的 `arkcli update` / `arkcli update --check`。
- 归因必须落到实际 owning 业务族；不要把 shared 填进 `ARKCLI_SKILL_NAME`。

### 命令选择顺序

1. 先用产品命令 `arkcli <domain> <verb>` 或 `arkcli +<workflow>`。
2. 有对应 reference 先读再执行。
3. 产品命令确实不覆盖，最后才走 `arkcli api`。
4. 读操作优先直接执行；写/删除/切换默认配置前必须确认用户意图。

### 二次确认（human-in-the-loop）

高危操作（删除资源、变更凭证、产生费用）CLI 自动检测环境：TTY 显示 Y/N；非交互返回 `ExitValidation`、`type="requires_confirmation"`。

处理：不要直接报错给用户 → 调用宿主确认能力（hint 从错误 `hint` 字段提取）→ 用户确认后给原命令加 `--yes` 重试；取消则返回“操作已取消”。当前会触发二次确认的命令：`plans personal rotate-apikey`、`plans team rotate-apikey`、`models activate <model-name>`、`profile delete <profile-name>`、`profile project`、`config delete <profile-name>`。

## 2. 认证（auth）

`auth` 是身份/TTY 工作流，全域不注册 `--dry-run`。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli auth status` | 查看当前认证状态（凭证健康度、active_profile 切面、profiles_summary） |
| `arkcli auth whoami` | 当前身份（用户名 / IAM 用户 ID / 账号 ID），脚本与 Skill 用 |
| `arkcli auth login` | 交互式选择登录方式（火山 SSO 浏览器 / 无浏览器） |
| `arkcli auth login volc-sso` | 浏览器 SSO 登录 |
| `arkcli auth login --no-browser` | 无浏览器 SSO Phase 1：打印授权 URL + `authorize_pending` JSON 后退出 |
| `arkcli auth login --no-browser --code <授权码>` | 无浏览器 SSO Phase 2：喂回 base64 授权码完成登录 |
| `arkcli auth apikey` | 选择普通 API Key 并写入 identity store；不代表 Plan 专属/席位 Key 可用 |
| `arkcli auth apikey create` | 创建、验证并保存一把普通 API Key；不输出明文 Key，不处理 Plan 专属/席位 Key |
| `arkcli auth logout` | 删除本地凭证（破坏性，须用户明确提出） |
| `arkcli init-volc` | 云开发机/CI 已注入 `VOLC_INIT_*` 环境变量时，零交互落一个 platform profile 并设为 default |

### 登录流程要点

- 未登录/凭证失效：火山直接执行 `arkcli auth login volc-sso`；执行前一句话告知“检测到未登录，正在启动 SSO 登录，请在浏览器完成授权”，Bash `timeout=600000`。启动失败（无浏览器/`open` 失败/端口占用/超时）不原地重试，把 stderr 贴回请用户手动登录。
- 非 TTY 两段式：Phase 1 跑 `arkcli auth login --no-browser`，把 `authorize_url` 转发用户；授权后回粘 base64 授权码，Phase 2 带 `--no-browser --code <码>`。两段必须同一运行环境（同一 HOME/持久卷）。`--code` 必须连 `--no-browser`。
- 出错恢复：会话过期/无待完成会话 → 重跑 Phase 1；解码失败/state 不匹配/瞬时 token 失败 → pending 仍在盘，TTL 内纠正后直接重试 Phase 2。
- 待授权优先于重新登录：`stage=authorize_pending` 且无 code 时等待；只读 `auth status` 一次，已有有效凭据则恢复原任务。
- AK/SK 登录通道 0.1.16 起暂关；提到 access-key/secret-key 时告知走 SSO。
- 1.0.4 起浏览器 SSO 可借用本机 `volcengine-cli >= 1.0.45` 且已 `ve login` 的登录态；`auth_method="sts"` 是合法登录态。检测失败自动降级原生 OAuth。

### API Key 分池（不要混用）

| Profile 类型 | Key 来源 | 轮换/管理入口 |
|---|---|---|
| `platform` | 普通 API Key 池 | 普通 Key 管理入口 |
| `coding-plan` 个人版 | 与 platform 共用普通 Key 池（无 Coding 专属 Key） | 普通 Key 管理入口 |
| `agent-plan` 个人版 | `Scene=RealAgentPlanPersonal` 专属 Key | `plans personal rotate-apikey` |
| `agent-plan-team` / `coding-plan-team` | 当前 Running 席位 Key | `plans team rotate-apikey` |

- `auth apikey` 只读写普通池；普通池“有 Key”不能证明 Agent Plan/团队席位 Key 可用。
- 只查不切的 Key 列表：`arkcli api apikey.list --params '{"PageSize":100}' --page-all --format json`，不要用交互式 `auth apikey`。
- 当前已选 Key 元信息看 `auth status` 的 `ark_api_key` 字段。
- Key 列表、当前选中 Key、最近有调用的 Key 是三个不同事实；“最近使用”须完整分页并按 `LastAccessTime` 时区取最大值。

### 身份与闸门

- “我的 / my xxx”自指资源过滤：按当前 SSO 子用户身份归集；`--mine` 语义见各业务命令。
- 开通/部署/精调/激活模型前先做实名检查：读 `volc_sso.identity.verified`，`false` 即停并贴实名页等待。
- AK/SK 态能调什么、数据面 API Key 报 401/403/AccessDenied 的恢复，按认证模式边界处理；控制面用 STS，数据面用 API Key。

## 3. Profile 切面管理（profile）

Profile 把 `(type × region × project × owner_trn × api_keys)` 绑成一组；五类 ProfileType：`platform` / `agent-plan` / `agent-plan-team` / `coding-plan` / `coding-plan-team`。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli profile list` | 列出所有 profile（含 type/region/project 切面）；可能同步远端 Key 并回写本地库存 |
| `arkcli profile show [--profile <name>]` | 查看 Profile；同样可能同步回写 Key |
| `arkcli profile create --type <type> [--set-default]` | 新建 profile；只有用户明确要求同时切默认才带 `--set-default` |
| `arkcli profile use <name>` | 切换默认 profile |
| `arkcli profile delete <name>` | 删除单个 profile（写操作，先确认） |
| `arkcli profile rename <name>` | 重命名 |
| `arkcli profile project [<project-name>]` | 换 active project（重选会重派生 platform profile；先复述影响并确认） |
| `arkcli profile set-default --modality <text\|image\|video> <id>` | 写当前 profile 该模态默认资源 |
| `arkcli profile apikey list` | 当前 profile 的 Key 库存（先说明同步影响） |
| `arkcli profile apikey refresh` | 同步后端 Key（反应式自愈：遇 key 失效才跑，不预防性刷新） |
| `arkcli profile apikey use <api-key>` | 选另一个 Key 作 default（必须 ∈ `available_api_keys`） |
| `arkcli profile models list` / `refresh` | Plan profile 默认模型清单 / 刷新 |

### 硬状态机

- **切 Profile**：先 `profile list --format json` 拿本轮完整同源列表 → 按 name/type/region/project 权威字段筛选并 0/1/N 消歧 → 唯一且意图明确后 `profile use <name>` → 再 `profile show` 核验，结果与目标一致才称切换成功。
- **换默认资源**：没给 ID 先定 modality，跑一次 `resources list --modality <m>` 取真实候选 → 复述目标 profile/modality/精确 ID → `profile set-default`（不自行加 `--skip-verify`）→ 只读核验新 default。
- `--profile X` 真切身份：内部用 X 的 token/UserID 打控制面，不是 active=A 打完再写到 B。
- 只读核对身份/默认资源不是 Profile 管理；用户没明确要求管理时，不执行 `profile show/list/keys list`。

### 额度包归属

Token 额度包/资源包/预付费抵扣包仍是 platform 按量产品，沿用 `type=platform` profile 与 `/api/v3`；价格、市场名、Token 数量都不是 ProfileType 判据。

## 4. 配置归因与排障（config）

### 解析优先级（从高到低）

- Profile 选择：`--profile` flag > `ARK_PROFILE` 环境变量 > `config.yaml` 的 `default_profile` > 第一个 `type=platform` 的 profile > `"default"` sentinel。
- API Key：`--api-key` > `ARK_API_KEY` > profile > 同 identity store > 产品 `.env` 兼容值。
- Base URL：`--base-url` > `ARK_BASE_URL` > profile 自定义值 > 按 Profile Region/Type 派生 > 默认值。
- Region/Project 由所选 Profile 持有；`ARK_REGION` / `ARK_PROJECT_NAME` 不再覆盖运行时。

### 命令一览

| 命令 | 状态 | 说明 |
|---|---|---|
| `arkcli config reset` | 活跃 | 删除整个本地配置文件（破坏性，先确认）；不清理 `.env` token 与 identity store，清凭证用 `auth logout` |
| `arkcli config set update.mode automatic\|disabled` | 活跃 | 写更新策略；`disabled` 保留隐式版本检查与提示，不静默安装 |
| `arkcli profile create/list/show/use/delete` | 活跃 | Profile 管理，替代旧 config 子命令 |
| `arkcli config init/list/show/switch/delete` | deprecated | 0.1.16 起标记废弃，0.2.x 删除；排障时识别但不引导使用 |

### 配置排障顺序

1. `auth status --format json`、`auth whoami --format json` 看当前身份/Profile 摘要。
2. 默认模型与路由：`resources list --modality <text|image|video> --format json`。
3. 怀疑覆盖混乱时按上面优先级归因，明确“谁覆盖了谁”，不直接猜测。
4. 数据面用 `--base-url` 必须同时显式提供 `--api-key`；无 Profile 的 stateless 模式两者成对提供。
5. 需要切 profile 再 `profile use <name>`；配置问题排除后回到原始业务任务。

## 5. 临时执行上下文（stateless 数据面）

用户临时给 `--profile` / `--api-key` / `--base-url` / Endpoint / 模型名时，先判资源再判凭证，不按 Key 文本形态猜套餐类型。

### 五类 Profile × 三模态（数据面 / 凭证 / 资源）

| Profile | text（Chat/Understand） | image（Gen） | video（Gen） |
|---|---|---|---|
| Agent Plan | agent_plan / Plan Key / 模型名 | agent_plan / Plan Key / 模型名 | agent_plan / Plan Key / 模型名 |
| Agent Plan Team | agent_plan / 席位 Key / 模型名 | agent_plan / 席位 Key / 模型名 | agent_plan / 席位 Key / 模型名 |
| Coding Plan | coding_plan / 后付费 Key / 模型名 | platform / 后付费 Key / Endpoint | platform / 后付费 Key / Endpoint |
| Coding Plan Team | coding_plan / 席位 Key / 模型名 | platform / 后付费 Key / Endpoint | platform / 后付费 Key / Endpoint |
| Platform | platform / 后付费 Key / Endpoint | platform / 后付费 Key / Endpoint | platform / 后付费 Key / Endpoint |

### 组合规则

- 什么都不传：用 active/显式 profile 完整上下文与 default 资源。
- 只给模型名：按所选 profile lane 执行；模型名不能代替 platform Endpoint。
- 只给 Endpoint：需要 paygo 凭证，当前/显式 profile 兼容才可用，否则请求前拒绝。
- 只给 API Key + 模型名：Key 能唯一匹配本地某个 profile 才推导 lane；否则报歧义，要求补 Base URL/Endpoint 或选 profile。
- Endpoint + API Key：从 Endpoint 权威 region 派生 platform Base URL；本次 stateless，profile 不参与连接。
- 只给 Base URL（无 Key）：拒绝；绝不把 profile 保存的 Key 发往用户覆盖的 URL。
- platform Base URL + 模型名：拒绝，platform lane 必须用 `ep-...`。
- 所有临时覆盖只作用当前进程，不改 active profile、default、Key 列表或配置文件。

### Endpoint 决定工作流

只给 `ep-...` 时先 `arkcli resources resolve <endpoint-id> --format json`，消费 `supported_workflows`（chat/understand/gen）、`generation_modality`、`requires_user_intent`、`resource_region`、`resolution_warnings`；不从 ID 或绑定模型名的 `seedream`/`seedance` 子串猜模态。元数据 `unknown` 时请用户明确工作流或补 `--modality`。

## 6. 全局 flags 速查

| Flag | 作用 |
|---|---|
| `--profile` | 选择本次持久上下文 |
| `--api-key` / `--base-url` | 仅覆盖本次数据面调用 |
| `--env` | 控制面环境 `prod` / `stg` |
| `--format` | 输出格式 |
| `--transform` | 输出路径提取 |
| `--page-all` / `--page-limit` / `--page-delay` | 翻页 |
| `--debug` | 调试信息到 stderr |

`--dry-run` 不是全局 flag；只由支持 Client Preview 的叶子命令注册。预览不读在线元数据、不调 API、不刷凭证；在线依赖标 `unresolved`、`fidelity=partial`。

## 7. 故障分流

1. 认证问题 → `auth status`；控制面鉴权错误转 `auth login`；数据面 Key 错误按 API Key 模式恢复。
2. profile/Base URL/Region/Key/Project 覆盖混乱 → 先 `auth status`/`whoami`，再按配置归因链路；需要切 profile 用 `profile use`。
3. 参数问题 → 先读叶子命令 `--help` 与对应 reference，不猜字段。
4. 资源名不确定 → 走对应只读查询（`models search` / `resources list` / `infer endpoint list`）。
5. 产品命令覆盖不足 → 先 `arkcli <domain> --help`，再看 reference，最后才 `arkcli api`。

## 8. 版本与更新

- 版本检查与显式升级按需执行；隐式更新被 `ARKCLI_NO_UPDATE_NOTIFIER=1` 冻结。
- `config set update.mode automatic|disabled` 管理静默自动安装；`disabled` 保留版本检查与提示，显式 `arkcli update` / `arkcli update --check` 始终可用。
- 长期锁版：先 `config set update.mode disabled`，再装精确版本。
