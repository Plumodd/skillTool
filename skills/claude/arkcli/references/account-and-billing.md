# 账户与账单（plans / usage / billing）

> 读它之前：用户要查持有/购买/续费套餐、管理席位与 Key 轮换，看 Token/请求用量或套餐额度快照，或查已结算拆分账单。
> 合并来源：`arkcli-plans`、`arkcli-usage`、`arkcli-billing`。

## 0. 四类口径先分清

| 问题 | 入口 | 数据源/时效 | 单位 |
|---|---|---|---|
| 持有哪些套餐、买/续费、席位绑定/分配/轮换 Key | `plans` | 控制面 | 套餐/席位 |
| 用了多少 Token/请求数、套餐用了几成、按模型明细 | `usage` | BFF 推理聚合，5–30 分钟延迟 | Token / 请求数 / 百分比 |
| 模型/套餐目录单价、折扣、免费额度 | `pricing`（见 models-and-pricing.md） | 目录 | 单价 |
| 已发生调用花了多少钱、对账 | `billing` | 火山计费中心拆账，T+1 出账 | CNY 金额 |

动词路由：**列/绑/分/轮换席位 APIKey → plans；用/消耗/还剩多少 → usage；单价 → pricing；已结算金额 → billing。**

## 1. 套餐管理（plans）

两类 ARK 套餐：Agent Plan（`agent-plan`/`agent-plan-team`，档位 small/medium/large/max）；Coding Plan（`coding-plan`/`coding-plan-team`，档位 lite/pro）。personal 一个账号一份订阅；team 按席位（SeatID）粒度，每个席位绑一个子用户。

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli plans get` | 持有哪些套餐 + 状态（Effective/Running）；不回答“用了多少” |
| `arkcli plans buy` | 下单买套餐（个人/团队）；计费写操作，协议闸门见下 |
| `arkcli plans renew` | 续费已有套餐；不重选档位，团队版从当前席位清单选 `--seat-ids` |
| `arkcli plans model-list --plan <plan>` | 套餐文本/路由模型清单 |
| `arkcli plans model-apply` | 应用套餐模型选择（`auto` 是控制台路由选项，不能写进客户端 Model Name） |
| `arkcli plans harness-status` | 只读查看本机 Agent 上 Agent Plan 内置 MCP（豆包搜索/dataPro/OpenViking）安装与 Key 就绪状态 |
| `arkcli plans personal rotate-apikey` | 个人版专属 Key 轮换 |
| `arkcli plans team seat-list` | 列出席位 |
| `arkcli plans team seat-assign` | 给员工分配席位 |
| `arkcli plans team rotate-apikey` | 团队席位 Key 轮换 |

### Key 来源矩阵

| Profile | 资源单位 | Key 来源 | 数据面 Base URL |
|---|---|---|---|
| `agent-plan` 个人版 | 个人订阅 | `Scene=RealAgentPlanPersonal` 专属 Key | `/api/plan/v3` |
| `coding-plan` 个人版 | 个人订阅 | 与 platform 共用普通 Key 池（无专属 Key） | `/api/coding/v3` |
| `agent-plan-team` | 企业席位 | 当前 Running 席位 Key | `/api/plan/v3` |
| `coding-plan-team` | 企业席位 | 当前 Running 席位 Key | `/api/coding/v3` |

### 购买逐步收参

1. 先问套餐家族：Agent Plan 还是 Coding Plan。
2. 再问版本与档位：只列已选家族的个人版档位及一个企业/团队入口。
3. 选企业/团队后单问档位 `--type`，再单问席位数 `--quantity`。
4. 最后问时长 `--duration`（1/3/6/12 月快捷，接受 1–12 其他合法整数）。

当前轮只问顺序中第一个未知决策；不泄露后续层选项名/合法值/flag。档位说明当前价格、典型场景与关键限制，按 buy reference 核对来源；未知价格/权益标未确认。

### 协议闸门（buy / renew 强制）

`plans buy`/`plans renew` 是计费写操作，加 `--yes` 才真扣款。不传 `--yes`/`--estimate` 时返回：

```json
{ "status": "agreement_required", "agreements": [{"title":"...","url":"..."}], "next_step": "arkcli plans buy ... --yes" }
```

顺序：① 第一次调用不带 `--yes` 拿 `agreements`；② 逐条展示每条协议 title 与 url；③ 等用户明确表达已阅读并同意全部协议（“好/嗯”不算）；④ 确认后加 `--yes` 重跑 `next_step`。`--estimate` 是在线询价路径，不下单也不需协议确认；真下单时仍先看协议。

### 失败重入与边界

- `payment_failed` + Order ID：订单已落库。复述 Order ID，引导到 console 补付或取消；不重新收参，不重跑 buy/renew，不用 billing 出账记录代替支付重入点。
- `ProductStockNotEnough`：库存不足，不是参数错误；不重试、不重问已确认参数、不换档拆单，交付控制台处理入口。transport error 同样保留本轮参数。
- 超时/连接中断不能证明“未下单、未扣款”：保留错误与已有订单/席位 ID，先核对订单状态，不自动重放计费写操作。
- Token 额度包/资源包不是 Agent Plan/Coding Plan，归 platform 按量产品（见 auth-and-config.md）。
- `plans get` 只回答持有状态；套餐用量/额度在 usage。`profiles_summary.api_key_count=0` 只说明本地库存，不证明服务端无专属 Key。
- 套餐模型清单是文本/路由模型，不是图片/视频完整目录；问生图模型用 `resources list --profile <完整名> --modality image`。`ark-code-latest` 是套餐路由别名，不是 `ep-xxx`。
- 第三方客户端 404 排障：保留实际被拒 model 字符串，核对最终 URL、协议、Key 所属套餐与 model 字段；清单缺席不能推出公共模型全局下线。

## 2. 用量与额度（usage）

### 命令一览

| 命令 | 说明 |
|---|---|
| `arkcli usage stats --start <YYYY-MM-DD> [--end <date>] [--mine] [--mine-by model\|endpoint\|apikey] [--by ...]` | 平台 Token/请求数推理用量（日级聚合，5–30 分钟延迟） |
| `arkcli usage plan [--product <sku>] [--all]` | 订阅套餐 quota 快照（用了几成/几号刷新） |
| `arkcli usage plan-details --start <date> [--product <agent-plan\|agent-plan-team>]` | Agent Plan 按模型/套餐内外时间序列明细 |
| `arkcli usage balance --type free-quota\|media-asset\|plan` | 余额视角：免费推理额度 / 素材库容量 / 套餐余额 |
| `arkcli usage seats --product <plan> [--with-usage]` | 团队席位用量 admin 视角（每个 seat 用了多少/百分比） |

### 分流纪律

- 已发生用量折算人民币/实际花费/应付账单 → 先读 billing；目录单价/每 Token 单价 → pricing；明确要求按单价估算预算时才组合 usage 与 pricing，结果标“估算”。
- Coding Plan / Coding Plan Team 不提供按模型明细：只跑 `usage plan --product coding-plan`（团队 `coding-plan-team`）给 quota 快照并说明边界；禁止改跑 `usage stats` 把 platform/Endpoint Token 冒充套餐按模型明细。本轮执行完即停止，不主动补 platform 用量。
- `stats`/`plan-details` 必带 `--start`，没有 CLI 默认“近 7 天”；按用户时间词补齐 `--start/--end`，无日期说明按今天查。长窗口按 reference 限制分片，边界不重叠。
- 身份核对用 `auth whoami --format json`；普通查询不调用可能同步/回写 Key 的 `profile show/list/keys list`。订阅属于账号/子用户，不由 active profile.type 决定；platform profile 不等于没有套餐。
- `stats` 顶层 `totals` 是本次全部返回记录合计；点名模型/品牌时按实际身份筛选后重新合计，不把混合模型合计归给目标模型。
- 套餐逐项以 `items[].product/edition/tier/seat_id` 标识，按 `periods[].label/used/total/percent/reset_at` 交付；只有同周期同单位真实 `used/total` 才算余量。Coding Plan 仅有百分比缺 `used/total` 时只展示已有百分比与重置时间，不推算绝对额度。
- 限额报错（`AccountQuotaExceeded` 等）：保留原错误码/时间/套餐；`usage plan` 查当前快照。原重置时刻已过去只说明那次窗口已过；当前快照未耗尽只证明本轮所查身份/套餐额度状态。恢复建议按 `product/edition` 区分；Agent Plan 超额后付费是有资格/开通/计费条件的选项，Coding Plan 不自动继承。
- 空结果三分：命令失败 / 成功但空 / 有 records 合计为零，互不代替。核对日期时区、聚合延迟、口径、身份、Project/过滤；近期记录未进聚合不代表调用未发生。Volc 个人平台统计成功为空或 CLI 明确本人无 Endpoint 时，保留原条件改查 `--mine --mine-by=apikey`。
- 语音模型（TTS/ASR/配音/朗读/音色/实时语音，`doubao-seed-tts-*`/`doubao-seed-asr-*`/`seedasr-*`）当前不支持用量/费用查询；只 `models search` 发现。
- per-request 零延迟用量看推理命令返回的 `.usage` 字段；usage 是离线/准实时分析入口，不做实时预算监控/限流/告警。

## 3. 拆分账单（billing）

### 命令

```text
arkcli billing list --start <YYYY-MM> [--end <YYYY-MM>] [--mine] [--mine-by=endpoint|apikey]
                     [--endpoint <ep-...>] [--apikey <ark-...>] [--product ark_subscription]
                     [--split-dim endpoint|apikey] [--interval day|detail] [--day <YYYY-MM-DD>]
```

### 口径与范围

- 每条 `billing list` 必带 `--start <YYYY-MM>`（账期是月份，不是 usage 的日级参数）；跨月加 `--end`（闭区间，最多 24 个月）。T+1 及当期未出账部分必须披露；月初查完整账期时查前一个月。
- “我的调用花了多少”按本人 Key 归属：`--mine --mine-by=apikey`；“我部署的接入点花了多少”用 `--mine --mine-by=endpoint`（可能含他人调用费用）；只说“我花了多少”未点名资源时按本人 Key 归属解释并在开头说明口径。
- “整个账号花了多少”才用账号查询；Project 筛选按实际上下文，不擅自清空 Project/换 Profile/换身份。
- 订阅类账单显式 `--product ark_subscription`（默认查询不含）。
- `--mine` 按 IAM 子用户过滤资源，不等于 `PayerID`；`--mine-by` 决定资源维度。CLI 默认 `endpoint`，不是“本人调用消费”的同义词。

### 交付纪律

- 返回数组是 `items` 不是 `Items`；`--output FILE` 后从文件读完整记录，stdout 的 `items:null` 只是摘要。先校验退出状态、`returned`、`total_records`、`partial_failures`、`is_truncated`。
- `is_truncated=true` 停下问用户，不自动决策：报 `total_records` 与 `partial_failures[*].total`，给出四条出路——全量明细 `--output FILE`（cap 放宽到 300k 行）；只要总金额 `--split-dim`；缩到单资源 `--endpoint`/`--apikey`；强行流进 stdout `--page-limit=N`。**永远不要 sum items 当总额**。
- `--limit/--offset` 在 fan-out 时是 per-fan-out 各 N 行；`partial_failures` 标 `reason="windowed sample"`。
- 金额是 CNY 字符串，JSON 数字精度有损；加和/比较用 decimal 库，不用 `parseFloat`。
- `Count` 与同行 `Unit`/`ChargeItemCode`/`ConfigurationCode` 绑定（如“326.7 千 Token”才换算 326,700 Token）；金额、视频计量、Token、请求次数分别呈现。
- 只有日期、模型/产品、资源归属、单位、已出账覆盖都相同才逐项对账；否则分列推理统计与已结算金额，披露延迟/范围差异。未出账部分可给有来源估算，清楚标成估算。
- 汇总一次本地计算：完整返回落盘后同一份记录用于总量/Top N/其余项/比例；请求数精确整数，金额十进制运算后统一舍入；输出前断言总量 = 已展示分组 + 其余项之和。
- 保留 stderr：首次查询与结论查询不加 `2>/dev/null`；scope 提示、软截断 WARN、部分失败原因可能只在 stderr。
