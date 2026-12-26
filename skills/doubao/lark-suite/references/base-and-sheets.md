# 多维表格（base）

> 什么时候读它：当用户要搭建台账/进度/项目/订单/客户/排班等多维表格业务，涉及表/字段/记录/视图/表单问卷/仪表盘/自动化工作流/高级权限角色，或拿到 /record/ 记录分享链接时读它。

## 本组覆盖

- `lark-base` — 多维表格：表/字段/记录/视图/表单/仪表盘/工作流/权限

---

## 成员 `lark-base`

_多维表格：表/字段/记录/视图/表单/仪表盘/工作流/权限_

### 入口说明（原 SKILL.md 正文）

# 多维表格（Base）

## 概述

按交付目标选主责 Scene，由它组织依赖、执行和交付。**第一条 `lark-cli base` 命令前读 `CLI 调用契约`（`shared-cli-invocation.md`）及其`命令写法速查`（`shared-cli-invocation.md`）**，参数名、JSON 顶层键、返回键以它为准，不凭记忆拼。SKILL 管边界与分流，Scene 管业务决策与完成条件，Reference 管命令、协议与恢复。

## 使用场景与能力边界

- 用 `lark-cli base +...` shortcut，不用旧聚合式 `+table / +field / +record / +view / +history / +workspace`，不依赖 `lark-cli schema`。`lark-cli api` 只用于尚无类型化命令的仪表盘权限统计开关、全局筛选、按钮绑定，按 `Dashboard 入口`（`dashboard.md`）的专属协议并满足功能开关和资源条件，不作通用回退。
- 只执行经典 Base，不执行 BaseApp／AppMode（不同资源，不混用标识；命令帮助里的应用、页面、应用组件入口也不用）；Scene 与 Reference 不能放宽此边界。
- 只用当前用户身份 `--as user`。凭证、scope 或资源权限不足按实际错误和平台现有授权入口处理，不调未提供的认证命令，不换身份或接口绕过拒绝；Context／SQL 明确拒绝时停止受影响分析。

## 核心概念与对象关系

```text
Base（base_token）
  资源目录 Base Block（资源 ID，可由 Folder 组织）
    Table（table_id，同一业务粒度）：Field（field_id）｜Record（record_id）｜CellValue（结构随字段类型）｜View（view_id，多视图共享底层记录）｜Form（form_id，有效提交创建底表记录）
    Dashboard（dashboard_id，图表、指标卡、视图、文本、交互组件的页面）→ Dashboard Block（block_id，配置与计算结果分别读取）
    Workflow（workflow_id，触发器、动作、分支等节点及连接）｜Docx（目录与正文分别标识，正文走文档工具）
  高级权限 → Role（role_id，成员对表、字段、记录的访问范围）
```

- Link 建记录关系，Formula 按表达式计算，Lookup 按条件从源表取值或聚合（无须先建 Link）；可写边界、计算结果与附件按各自协议。
- Bitable 是 Base 的历史名称，调用路径相同；不凭历史返回字段名判断资源类型，兼容字段见 `Base 返回协议`（`base-commands.md`）。

## Base 定位与读取

操作涉及或可能涉及全表或完整筛选范围时，先确认该范围的行数；超过 1000 行，禁止将全量原始记录读取到本地处理，应使用后端统计或完整条件筛选，具体执行 `共同查询约束`（`query.md`）。

## 模块职责与入口

- `Base`（`base.md`）：定位、创建复制、导入交接、模板、时区、资源目录、交付类别
- `Table`（`table.md`）：建表、读取、复制、维护，逐表数据目标与条数结果，视图交接
- `Field`（`field.md`）／Link：字段选型、选项、关联、派生，变更时保护存量数据
- `Record`（`record.md`）：明细读写、筛选排序、附件、分享、历史、完整性证据
- `View`（`view.md`）：视图生命周期、配置与实际结果
- `Form`（`form.md`）：收集方案、题目、设置、分享、提交，回查底表
- `Dashboard`（`dashboard.md`）：组件配置、数据、布局、交互；按场景入口继续读取配置、排序与样式的专项协议
- `Workflow`（`workflow.md`）：定义、接收人、启停、执行证据，区分定义验证与运行验证
- `Permission`（`permission.md`）：高级权限、角色、成员；普通文件协作者交 Drive
- `Formula／Lookup`（`field-formula-lookup.md`）：计算依赖、表达式或匹配条件、实际值
- `Query`（`query.md`）：Context／SQL、完整性、精度、受控回退；独立分析交付归 Analyze-data
- `Mock`（`mock-data.md`）：样例数量、人员与业务一致；提交与运行验证回 Form／Workflow
- `Analyze-data`（`analyze-data.md`）：口径、查询编排、结论，查询／产物／答复一致
- `Build-system`（`build-system.md`）：业务建模、模块选型、依赖编排、组合交付

## 任务选择

### 写入前路由

第一次写入前按原话命中下表，不因任务简单、命令已知、已读 Reference 或字段已明确而跳过；多目标分别记录产物与主责，共用一份交付清单。`--fields` 数组、表单生成字段、批量脚本也按内容路由，不免除子对象决策；筛选、统计路由也用于只读任务，不改主责、查询选路或写入授权。做不到标 `blocked`，不用近似产物或会话说明替代。

| 触发信号 | 强制路由与完成条件 | 禁止替代 |
|---|---|---|
| 新建、复制、导入 Base，或明确搭建业务系统 | 先读 `Build-system`（`build-system.md`），第一条写命令前登记模块、依赖和`类别目标`（`base.md`）（例外见该节）：普通新建**至少 3 类页面级产物**（数据表、非表格视图、仪表盘、表单、工作流等各算一类；grid 视图不论怎么筛选分组都算数据表类；`table + permission` 只算 2 类）；原话有“每周／按周”时建 `WEEKNUM([日期])` 周次字段并让视图或图表按它分组，只做“本周”筛选不算完成 | 只建一堆表、只交付表+权限或表+工作流都不算系统完成；只列出要做的操作（如“建表并排序、改名”）不构成“只要这些对象”的限定 |
| 本轮创建任意业务表（含 Base 初始表及已有 Base 内新建的登记、收集、事件、下游表） | 逐表交 `Table`（`table.md`） 和 `Mock`（`mock-data.md`），**写第一条记录前读 Mock `开工必读`（`mock-data.md`）**（人员空缺、时间晚于当前、状态与日期矛盾等规则在此）。除原话明确要空表／空模板、指定数量或只保留来源数据外，**每表不少于 5 条（一般 5~10 条）**；下游表受上游状态限制时调整上游样例分布使每表达标 | 不能只给主表写样例或用创建成功代替 Mock；自行推断“以后由用户/表单/流程填写”“正式表保持干净”“让大家自己报名／填写”都不是空表例外；验算公式的 2~4 条不算达标 |
| 创建或修改字段（含 Base／Table 初始 `--fields`、表单生成字段和批量脚本） | 构造字段 JSON 前按 `Field 字段决策`（`field.md`）逐字段登记 `业务语义 → type → style／单位／多值 → 来源`；后续执行缺少必需的字段 ID／定义、部分成功／结果未知或用户明确要求核验时，才定向读 `+field-list` | 字段名和 `type` 不能替代必需的样式、单位、多值和业务粒度 |
| 本轮创建业务表后的条数检查 | 按实际成功项累计本轮 `record_count` 并逐表列出；非例外且不足 5 条继续补写。部分成功／结果未知按 Record 恢复。数据目标随表传给 Form、Workflow 等依赖模块；维护既有表不自动补数据 | 不能把计划写入数或失败批次计入实际条数 |
| 创建或修改自动计算、关联取值、累计、匹配、计数等持续派生字段 | 交 `Field`（`field.md`） → `Formula / Lookup`（`field-formula-lookup.md`），写清来源、结果粒度和定义；业务执行产生的结果交 Workflow。部分成功／结果未知或用户明确要求时核验实际值 | 不能用脚本算一次后填入普通字段冒充持续派生 |
| 只要一个统计答案：计数、排名、Top N、占比、对比、趋势 | 先读 `Analyze-data`（`analyze-data.md`），用 SQL 在完整数据上算，答复数字照抄查询结果；原话点名的类别能对上字段选项时，第一条取数命令（SQL 或 `+record-list`）就只取这些选项 | 不能凭部分记录估算或心算；不能省略筛选边界 |
| 自然语言筛选、Top N、分组、比率、占比或动态时间 | 当前主责先读 `统计口径与条件`（`shared-statistics-rules.md`），把口径对应到实际查询或保存配置及结果 | 不能仅靠名称、文案或另一对象的正确配置证明范围正确 |
| 新建或追加 Dashboard 组件 | 交 `Dashboard`（`dashboard.md`），第一条 `+dashboard-block-create` 前读其`开工必读`（`dashboard.md`）（指标口径在此）；原话里的筛选、分组、排序写进图表组件本身，另建筛选视图只算补充，“出单／单量”用计数；**规划任何组件坐标前完整读 `视觉规范`（`dashboard-visual-standards.md`）（Read 传 `limit: 600`）**（画布 48 列、组件清单决策树、尺寸表、骨架只在此），按它定好每个组件坐标；为凑页面类别补建或顺带建的看板同样适用，不因是补充产物跳过；完成组件配置与布局 | 不能只建组件而漏掉布局操作 |
| 报名、登记、收集、问卷、表单链接，或本轮实际创建表单（包括视图组合中的表单） | 设计底表字段及创建或改题前读 `Form 开工必读`（`form.md`），完成题目属性、实际题序及用户要求的提交设置，再按需交付入口 | 不能以表单创建成功或底表字段代替表单配置完成 |
| 未来触发的提醒、定时、事件触发的通知、自动汇总、状态联动或自动写入 | 交 `Workflow`（`workflow.md`）；第一条 `+workflow-create` 前读其`开工必读`（`workflow.md`）定动作、写入目标和接收人，再按协议写请求体 | 禁止 Base 外 scheduled job（包括平台的定时任务工具，如 `create_cron_job`）；禁止只建字段、视图或发一条即时消息代替未来执行 |
| 角色、字段/记录范围、敏感数据或排他访问 | 交 `Permission`（`permission.md`），第一条 `+role-create` 前读其`开工必读`（`permission.md`）（原话到 table_rule_map 的对照表在此）；生成“允许主体 × 排除主体 × 资源 × 能力”账本并按权限安全流程执行；只为题面出现的角色建角色，只对题面点名的表授权，能力不超过原话（“查看”即 `read_only`，未点名的表不写入角色）；“所有数据表”“其他表保持只读”等集合表述按 Permission 正文展开 | 不自建题面没有的「普通用户」等兜底角色，不借它给未点名的表开放编辑 |
| 只要求当前一次性总结、即时通知或会话内分析 | 即时通知走消息路径，不因“提醒/通知”字样建 Workflow；分析交 Analyze-data；明确要求保存/沉淀才建持久结果 | 不得擅自新增 Workflow、总结表、Helper 表或下游表；一次性但未来执行的任务仍交 Workflow |
| 从外部数据源导入数据到多维表格、将外部数据同步至多维表格，或查找多维表格三方扩展能力（插件能力） | 先读 `插件搜索`（`plugin-search.md`），使用 `+plugin-search` 做全局发现。外部数据导入或同步时，将 `--plugin-types` 指定为 `data_connector`，并优先使用外部产品名作为 `--keyword`；有匹配候选时优先向用户推荐连接器方案，未找到、候选能力不满足或用户明确要求自建时再考虑其他实现路径 | 插件搜索无需先定位、创建或猜测 Base；外部数据导入或同步先搜索连接器候选，再决定是否需要自建；候选不能表述成已安装、已授权或已经完成导入／同步 |

#### 执行前的通用约束

| 约束 | 内容 |
|---|---|
| 取输出 | 取值用 `--jq`；成功 JSON 在 stdout，`Tip:` 和失败 JSON 在 stderr；不用 `2>&1 \| python3 -c 'json.load(...)'` |
| `--jq` 写法 | `+record-list` 配 `--jq` 必须带 `--format json`，此时 `--limit` 为 1～200；jq 对象键写 `{"日期":.[0]}`（加双引号）或英文键，`{日期:.[0]}` 这类裸中文键会被拒；按字段名取列用 `(.data.fields\|index("字段名")) as $i \| .data.data[] \| .[$i]`。`--jq` 报 `cannot iterate over: null` 时：只读命令去掉 `--jq` 重跑一次看真实错误；创建、更新类命令不重跑写入，先用对应的 list 命令查是否已写入，再按返回键速查改取值路径 |
| 写入结果不明 | 解析失败（含 python `JSONDecodeError`／`KeyError`）或超时时写命令多半已成功：先用对应 list／get 回查再决定是否补写，不重发同一批写入 |
| 高风险写入 | `+field-update`、`+field-delete`、`+record-delete`、`+form-questions-delete`、`+dashboard-delete`、`+dashboard-block-delete`、`+role-update`、`+role-member-remove` 带 `--yes`；`+field-update` 用 `--field-id` 定位 |
| 计算字段 | `+field-create`／`+field-update` 的 `formula`／`lookup` 读完 `Formula / Lookup`（`field-formula-lookup.md`） 后带 `--i-have-read-guide` |
| 不存在的命令 | 没有 `+record-update`（改记录用 `+record-batch-update`）、`+permission-*`、`+form-question-list`、`+advperm-get` |
| 复制表 | “复制一张表／表副本”在同一 Base 内 `+table-copy`，不复制整个 Base |

### 对象操作与模块搭建

单项操作与完整模块搭建走同一 Scene 流程，按目标取舍：改表单必填与搭报名表都归 Form，仪表盘补计算字段后仍由 Dashboard 完成交付。从 CLI 帮助或兼容入口直达 Reference 也须完成该 Scene 的前置、授权和业务要求。已有 Base 内补建依赖表或字段不重启系统规划，仍履行新表要求。

### 系统搭建

### 数据分析

1. 总量取全部同单位分量之和（总耗时＝各分项耗时相加）。
2. 类别和范围词先读出字段全部取值，写明纳入与排除。
3. “最高／最多／占比”结论用同一次查询结果核对，“多”按绝对量排序；小结、建议里的合计、占比、缺口、约数也取自本轮查询，写“最／唯一／同时”前用 `ORDER BY` 前两行核对。

## 核心流程：执行与交付

### 执行与协作

- **位置与口径分别检查**：交付物落在用户指定的对象与层级，数值对不代替位置对，不擅换对象。
- **保持业务要求**：条件无命中时如实交付空结果，不放宽条件或造记录凑数；给已有表新增的字段不给存量记录批量填值或设默认值；缺指标时按计算字段流程从真实来源构造并验证，不用近似字段；样例只按已触发的数据规则准备。
- **状态条件正向列出，按字面取值**：“还没开始”只取未开始；先读状态字段全部选项，“未完成／待处理／进行中”写成包含全部未结束选项的条件，不用 `!=` 或只排除一个终态；结束状态通常不止一个。
- **相对时间进筛选并保持动态**：“本周、本月、今年、近 N 天”写进视图、组件或工作流条件，不写死换算日期，名称写“本月”不算；修饰被筛记录的时间词（如“这个月的工资里没发的”，含句首背景时间词）在视图里要有时间条件；结果为空时保留条件，答复说明并另列条件外记录参考。
- **相对日期写法**：仪表盘组件筛选日期直接用 `["CurrentMonth"]` 等关键字；视图只有 `Today`／`Yesterday`／`Tomorrow`，其他范围先建返回文本的辅助公式再筛（本月：`IF(AND(YEAR([日期])=YEAR(TODAY()),MONTH([日期])=MONTH(TODAY())),"是","否")`），写法见 `筛选元组`（`shared-filter-tuple.md`）。
- **视图配置写进视图**：新建看板、日历、甘特视图是空壳，创建后用 `+view-set-group`／`+view-set-timebar` 设分组和起止字段。
- **仪表盘从明细表统计**：普通图表优先以明细表为数据源；组件标题里的范围（渠道、本月、某状态）也写进该组件筛选；拆维度配分组，“各 X 的 A、B”每个指标都按 X 分组（平均值也不用全局指标卡）；点名指标在 `data_config` 都有字段和聚合；比率、合格率、及时率先建公式字段；排名按聚合指标排序。
- **自动化先预检再启用**：新建 Workflow 先 disabled；启用前按 Workflow Scene 用 `+workflow-get` 核对完整定义、条件右值、接收人和外发／写入目标。接收人绑定承载职责的人员字段（用户说“通知我”才用当前用户）；通过后 `+workflow-enable`，异步未终态、部分成功／结果未知或用户明确要求核验时再读状态。
- **写样例数据前先读 `Mock`（`mock-data.md`）**：人员字段空缺、时间晚于当前、状态与日期矛盾、表内少于 5 条都是数据缺陷，这些规则只写在 Mock。
- **派生状态用公式**：由日期、金额、阈值等字段决定的状态（逾期、达标、迟到、金额档位）及可算的金额、余额、人数建公式字段，不建也不留同义手填列。
- **已有实体用关联**：新表字段指向 Base 中已有实体表时建 Link 写对端记录 ID（从源表搬数据直接用源 `record_id`，不转文本）；单号、批次号等业务编号另留独立字段。
- **保护授权与非目标对象**：删除、移除、停用前唯一确认同类型目标和保留项，过 CLI 确认门禁；业务描述不授权删记录。目标不唯一、不存在或不足时报告缺口，不跨类型替代或改非目标资源凑数。检查不扩大写入、启用、触发或外发授权。

### 完成与交付

- 按所属 Scene 定向读取所需对象和范围：后续执行缺少必需 ID／定义、更新或全量覆盖需保护现状、异步任务尚未终态、部分成功／结果未知、删除／权限等安全操作，或用户明确要求核验。
- 多步骤按用户顺序执行；失败项只修该项，恢复读取见所属 Scene。
- 交付时汇总实际对象、入口和数量；未执行、失败、部分成功、结果未知或受阻项分别写明，不以局部成功代替整体。

## 异常恢复与停止条件

- 命令确认、响应解析、参数错误按 `调用与恢复协议`（`shared-cli-invocation.md`）处理；对象与业务异常进所属 Scene，恢复后回原任务。
- 写入结果未知或部分成功：按「写入结果不明」回查，只续做未成功项；异步操作按协议生效条件核验。
- **同一原因只做一次定向修正并检查结果**；仍失败报告具体未完成项，继续不依赖它的工作。切换 Scene、Reference 或工具不重置预算；恢复沿用原交付清单，不删业务条件换成功。
- 恢复后对照原要求：自动更新退为通知、专用输入退为普通文本等降级，原能力仍未完成，不移出清单或标 `verified`。
- 必需文件缺失、版本解析失败、能力不支持或前置不成立时停止受影响操作并说明缺口；路径以当前 Skill 根目录为准，不猜本机路径或复杂请求，不用反复写入探测缺失契约。
- 等待只用工具明确支持的等待／后台机制，不拼 `sleep`，被拒不改用脚本绕过。最终答复用最新实测状态。

### 源文件 `references/base-commands.md`

# Base 生命周期与设置命令

## 命令速查

`+base-get` 读取本体，`+base-create` 新建 Base 并配置初始表，`+base-copy` 复制整个 Base，`+base-update` 只更新时区。表、字段、视图另用各自命令。

## 读取 Base

执行 `+base-get --base-token "<base_token>"`；token 输入限制见 `Base 解析协议`（`base-resolve.md`）。成功后从 `data.base` 读名称、owner、权限、token；下文返回字段均在 `data` 内。本体不含表、字段、记录和模块内容。链接用实际返回的 `url`，不拼接域名。

## 创建 Base 与初始表

```bash
lark-cli base +base-create --name "项目管理" --table-name "任务" --fields '[{"name":"任务名称","type":"text"},{"name":"状态","type":"select","options":[{"name":"待办"},{"name":"完成"}]}]' --as user
```

|参数|规则|
|---|---|
|`--name`|必填；Base 名|
|`--table-name`／`--fields`|分别指定初始表名和字段 JSON 数组；字段对象复用 `字段创建协议`（`field-commands.md`）与`字段定义`（`field-config.md`）；数组应非空，首项成为主字段，须符合`主字段类型约束`（`field-config.md`）；公式主字段按`初始字段协议`（`table-commands.md`）分步配置|
|`--folder-token`|可选；云空间文件夹 token，非 Base 内 `--parent-id`|
|`--time-zone`|可选；创建时区|

同时传 `--table-name` 和 `--fields` 时，CLI 依次创建 Base、建指定 schema 的表、删平台默认表，不保证原子完成。成功返回 `base`、`created`、`table`、`fields`、`default_table_deleted`、`deleted_default_table_id`。

两者都省略时用默认 schema。只传 `--table-name` 时只重命名默认表，字段不变，返回 `table`、`default_table_renamed`、`renamed_default_table_id`。只传 `--fields` 时表名默认 `Table 1`。主字段删除限制见 `字段删除协议`（`field-commands.md`），不能靠删除默认主字段无损改造 schema。

## 复制 Base

```bash
lark-cli base +base-copy --base-token "<源 Base token>" --name "<新 Base 名>" --as user
```

`--base-token` 指源 Base；返回 `base`、`copied`，后续用新 token。仅支持 Base，不接受 BaseApp／应用模式 token；公开模板的 token 来源与预览边界见 `模板协议`（`base-templates.md`）。
默认含内容；仅结构传 `--without-content`。可选 `--name`、`--folder-token`（云空间文件夹）、`--time-zone`。
不得移植 `+table-copy` 的 `--range`／`--wait`；表复制及异步状态见 `Table 复制协议`（`table-commands.md`）。

## 身份与返回

创建／复制从 `base.base_token` 取 token，兼容旧名 `app_token`；该字段名不代表 BaseApp，结合调用、资源类型判断；应用模式 token 不得作经典 Base token。VM 只用 `--as user`。
`permission_grant` 仅可能由上游 bot 创建／复制后尝试授权产生，非 user 必返；缺失不表示失败，不得为此换身份；出现时只述实值，不推断额外授权成功。
替换初始表后，`table` 是业务表，`deleted_default_table_id` 是已删默认表；后续用业务表真实 ID。

## 更新 Base 时区

### 命令与参数

```bash
lark-cli base +base-update --base-token "<base_token>" \
  --time-zone Asia/Shanghai --as user
```

`--base-token` 必填，是 Base Token，不是 Workspace Token；`--time-zone <iana-time-zone>` 必填，如 `Asia/Shanghai`；`--as user` 可选。

### 响应

|证据|含义／限制|
|---|---|
|更新响应|`base.revision`、`base.time_zone`、`updated: true` 表示服务端接受新版本、时区|
|按需读取 `+base-get`|更新响应缺少后续所需字段、结果未知或用户明确要求核验时，读取 backend Base；CLI 不补缺失，缺失不证明写失败|
|已有表单|以 `+form-submission-settings-get` 读取；字段位置与空值含义见 `提交设置协议`（`form-settings.md`）|

缺失的读取字段不能用请求参数或写响应补填。

### 请求协议与限制

`PATCH /open-apis/base/v3/bases/:base_token`

```json
{"time_zone":"Asia/Shanghai"}
```

只提交 `time_zone`，其他设置由服务端保留。backend 按 IANA 时区校验，时区缩写不合法；允许与当前值相同。不要放表、字段或视图参数。`--dry-run` 只检查请求、不调用写接口，不能证明生效。

## 部分成功与未知结果

|故障|状态与恢复|
|---|---|
|`+base-create` 中途失败|前序 API 可能已成功，错误不保证含完整结果；凭真实 ID，以 `+base-get`、`+table-list`、`+field-list` 区分 Base、业务初始表、默认表现状|
|`+base-copy` 超时／丢响应|结果未知，非成功退出不证明副本不存在；有新 token 时以 `+base-get` 读取|
|时区更新丢响应|按“响应”一节读现值；允许同值不等于能从字段缺失判原请求失败|

### 源文件 `references/base-resolve.md`

# Base 资源解析命令

## 输入与命令

`--base-token` 接受真实 Base Token，不能填完整 URL、wiki token、workspace token 或孤立 raw token。`+url-resolve` 接受 URL，不接受孤立 raw token。

| 命令 | 输入与返回约定 |
| --- | --- |
| `lark-cli base +url-resolve --url "<url>" --as user` | 解析 URL 或分享链接，返回 `base_token` 及链接包含的相关对象 ID |
| `lark-cli base +title-resolve --title "<keyword>" --as user` | 按标题关键词定位；`--title` 不超过 30 个字符 |
| `lark-cli drive +search --doc-types bitable --as user` | 搜索用户可访问的 Base；支持最近访问、owner、创建人、时间或类型的筛选与排序 |

最近访问的调用示例；`--mine` 仅列我拥有的，`--created-by-me` 仅列我创建的：

```bash
lark-cli drive +search --doc-types bitable --sort open_time --opened-since 3m --page-size 20 --as user
```

## 文档嵌入标签

| 标签属性 | 命令参数 |
| --- | --- |
| `token` | `--base-token` |
| `table-id` | `--table-id` |
| `view-id` | `--view-id` |

## 返回 ID 与错误

- 后续命令逐字使用本次可信返回的 `base_token` 及任务所需 `table_id` / `view_id` / `record_id` / `form_id` / `dashboard_id` / `workflow_id` 等真实 ID，不手抄、缩写、从上下文记忆改写或混用旧轮次坐标。
- **`NOTEXIST` / `param baseToken is invalid` / `base_token invalid`**：先逐字比对本次参数与最近一次可信 `+url-resolve` 返回，检查是否误用了完整 URL、wiki token 或 workspace token，再判断权限、资源删除或平台异常。输入来自 Wiki 链接且报 not found 时，优先检查 wiki token 与 Base Token 是否混用，不立即改走裸 API。

### 源文件 `references/base-resources.md`

# Base 资源目录命令

## 命令速查

| 命令 | 关键参数 |
|---|---|
| `+base-block-list` | 需要 `base:block:read` |
| `+base-block-create` | 必填 `--name`、`--type`；`--parent-id` 省略则建在根目录 |
| `+base-block-move` | `--block-id`；`--parent-id` 省略则移到根目录；`--before-id`／`--after-id` 定相对位置，互斥 |
| `+base-block-rename` | `--block-id`、`--name` |
| `+base-block-delete` | `--block-id`，带 `--yes` |

所有命令用 `--base-token` 指定 Base。`--parent-id` 是 Base 内 folder ID，不是云空间 folder token，不传字符串 `null`。`--type` 取 `folder`／`table`／`docx`／`dashboard`／`workflow`。

## 资源 ID 与返回
成功响应的 `data` 中，列表返回 `blocks` 和 `total`；写入返回 `block` 及 `created`／`moved`／`renamed`／`deleted` 标记。table、dashboard、workflow 的 `id` 分别用作 `--table-id`、`--dashboard-id`、`--workflow-id`；docx 内容命令用 `docx_token`，目录维护用 block ID；folder 的 `id` 用作 `--parent-id`。Base block 是目录项，Dashboard block 是仪表盘组件，命令和 ID 不混用。

## 内容与删除边界
- 目录创建不收业务字段 schema；内容用 table/field/record/docx/dashboard/workflow 命令。
- 移动 folder 后子资源仍属该 folder。folder 不支持递归删除；先处理非空目录的子资源，其移动或删除服从 Scene 授权范围。

## 读取范围与状态恢复
`+base-block-list` 没有 `--limit`／`--offset`。省略 `--parent-id` 返回全部目录资源；指定时只返回该文件夹的直接子资源。可选 `--type` 在 CLI 本地过滤并重算 `total`。

### 源文件 `references/base-templates.md`

# Base 公开模板命令

模板中心是独立公开 Base 模板库；查询返回模板，`+base-copy` 复制为新 Base。边界与顺序见 `Base 模板流程`（`base.md`）。

## 适用范围与权限

模板中心**不能**用 `drive +search` 找到，`drive +search` 只搜用户可访问的云空间对象。三个查询命令都只读，默认 `--as user`，需 `base:template:read`，不依赖目标 Base 权限。

## 查询命令与分页

|命令|用途|
|---|---|
|`+template-categories`|列出全部公开分类|
|`+template-list`|列出指定分类；不传分类则返回“推荐”类目|
|`+template-search`|按业务关键词搜索|

### 调用参数与示例

`+template-list --category-key <key>`：`key` 必须取自 `categories[].key`，不得自造。`+template-search --keyword "<词>"`：空关键词会被拒绝。

```bash
lark-cli base +template-categories --as user
lark-cli base +template-list --category-key template_center_tab_ai --limit 10 --as user
lark-cli base +template-search --keyword "项目管理" --limit 10 --as user
lark-cli base +template-search --keyword "AI" --limit 10 --offset "<上一页 offset>" --as user
```

### 翻页

`+template-list`、`+template-search` 用游标分页。`--limit` 默认 10、范围 1-100；`--page-size` 为别名。首次不得传 `--offset`，后续原样传前次 `data.offset`；它是不透明游标，不得解析或拼造。

## 复制参数与能力边界

`templates[].token` 传给 `+base-copy --base-token`；`templates[].link` 只供预览，不得替代 token。模板 token 不得用于 `+base-get` 等用户 Base 命令。

链接含 `/app/` 即 BaseApp/应用模板，只能预览，不能用 `+base-copy` 创建；当前 CLI 只复制 Base 模板。

```bash
lark-cli base +base-copy --base-token "<模板 token>" --name "<新 Base 名>" --as user
```

`--name` 指定新 Base 名；省略则沿用模板名。内容范围参数、返回及部分成功处理见 `Base 复制协议`（`base-commands.md`）。

## 返回数据

### TemplateCategory（分类对象）

`+template-categories` 返回 `categories[]`：

|字段|类型|含义|
|---|---|---|
|`key`|string|分类唯一标识；用于 `--category-key`|
|`name`|string|分类展示名|

### Template（模板对象）

`+template-list`/`+template-search` 返回 `templates[]` 及分页字段：

|字段|类型|含义|
|---|---|---|
|`token`|string|Base token、唯一标识；用于复制|
|`name`|string|模板名|
|`introduction`|string|用途、内容结构、适用方向介绍|
|`scenarios`|string[]|适用场景|
|`developer`|string|模板开发者|
|`link`|string|预览链接|
|`created_at`/`updated_at`|string|创建/更新时间|
|`has_more`|boolean|是否有下页|
|`offset`|string|下页游标；无更多时为空字符串|

模板唯一标识必须称 `token`，不得改称 `id` 或 `key`；`key` 是分类标识（`category_key`）。

### 响应示例

```json
{
  "code": 0,
  "data": {
    "has_more": true,
    "offset": "1",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
      "introduction": "", "link": "https://example.com/base/<template_token>",
      "token": "<template_token>", "updated_at": ""
  "msg": ""
}
```

### 源文件 `references/dashboard-block-commands.md`

# 仪表盘组件命令 Reference

## 组件命令范围

| 命令 | 参数与返回 |
|---|---|
| `+dashboard-block-list` | `--base-token`、`--dashboard-id`；返回组件清单和分页信息，组件含 `block_id`、`name`、`type`、`position` |
| `+dashboard-block-get` | 上述参数加 `--block-id`；从 `data.block` 读名称、类型、位置和配置 |
| `+dashboard-block-get-data` | 只需 `--base-token`、`--block-id`，不需要 `--dashboard-id`；返回计算结果，不含组件元数据，按 `结果协议`（`dashboard-chart-result.md`） 解析 |

`data_config` 结构由 `type` 决定，从 `类型入口`（`dashboard-chart-config.md`） 选专属协议。`view` 的详情返回视图引用，用其中的 `tableId`、`viewId` 读记录，见 `视图协议`（`dashboard-view.md`）。坐标的读取与输入见 `布局协议`（`dashboard-layout.md`）。

## 组件列表与分页

`--page-size` 默认 20，取值 1–100；完整枚举用 100。返回 `has_more=true` 时，把本页 `page_token` 传给下一次 `--page-token`，直到 `has_more=false`。用静态 `--jq` 投影时保留这两个分页字段和所需字段；外部名称不拼进 shell 或 JQ 代码。

## 创建、更新与删除

- 创建用 `+dashboard-block-create --base-token --dashboard-id`，必填 `--name`、`--type`。取 ID 加 `--jq '.data.block.block_id'`，不要把 `2>&1` 的输出交给 JSON 解析。本月等范围在 `data_config.filter` 里对日期字段写 `{"field_name":"<日期字段>","operator":"is","value":["CurrentMonth"]}`。配置用 `--data-config` 提交，必填字段按类型协议；位置可选，见 `坐标输入`（`dashboard-layout.md`）。
- 更新用 `+dashboard-block-update`，定位参数再加 `--block-id`；可改 `--name`、`--data-config`、`--linkage`、`--position`。外层 `type` 不可改；倒计时内部模式切换按 `倒计时更新协议`（`dashboard-countdown.md`）。
- 删除用 `+dashboard-block-delete --base-token <base_token> --dashboard-id <dashboard_id> --block-id <block_id> --yes`；`--yes` 是高风险写入的确认参数。

## 多个组件串行读取

```bash
set -euo pipefail
block_ids=("<block_id_1>" "<block_id_2>")
for block_id in "${block_ids[@]}"; do
  lark-cli base +dashboard-block-get --base-token "<base_token>" --dashboard-id "<dashboard_id>" --block-id "$block_id"
  lark-cli base +dashboard-block-get-data --base-token "<base_token>" --block-id "$block_id"
done
```

## text 类型特殊结构

`text` 组件展示富文本，不需要数据源配置（无 `table_name`、`series`、`group_by`、`filter`）。唯一字段 `text` 为必填 string。

支持的 Markdown：`#`、`##`、`###` 一到三级标题；`**加粗**`、`*斜体*`、`~~删除线~~`；`1.` 有序列表、`-` 无序列表。链接、图片、代码块、表格等其他语法都不支持。

### 源文件 `references/dashboard-button-binding.md`

# 仪表盘按钮工作流绑定 Reference

## 对象与入口

用同一 Base 下的 base_token、dashboard_id、block_id 定位 Dashboard 按钮；目标组件必须是 type=button，容器 ID 不能代替组件 ID。表格按钮字段用 +button-rule-bind/get/unbind（参数 table_id、field_id），不适用于仪表盘组件。

## 按钮组件配置

button 组件不需要 table_name、series、count_all，文案用 label。创建用 `--type button --data-config '{"label":"运行工作流"}'`，无需 --no-validate；更新文案只传含 label 的 --data-config，不补数据源或指标。
CLI 不给按钮字段加必填或非空限制，由服务端校验；data_config 仍须是合法 JSON 对象，number_format 仍只限 statistics。

## 绑定接口与请求约定

目标环境须已部署下列 GET/PUT 路由，且当前身份可调用。优先用已发布的类型化命令；版本不确定或返回未知命令时再查 help，元数据未收录时用下面的 API。不猜 +dashboard-button-* 命令，不给字段按钮命令加未声明参数。

```bash
button_rule_path='/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/blocks/<block_id>/button_rule'
lark-cli api GET "$button_rule_path"
lark-cli api PUT "$button_rule_path" --data '{"workflow_id":"wkf_xxx"}'
lark-cli api PUT "$button_rule_path" --data '{"workflow_id":""}'
```

## 查询绑定

```json
{"dashboard_id":"<dashboard_id>","block_id":"<block_id>","bound":true,"target":{"type":"workflow","id":"wkf_xxx"}}
```

| 返回值 | 含义 |
|---|---|
| bound=false，target=null | 未绑定 |
| bound=true，target.type=workflow，target.id 为公开 wkf ID | 已绑定该工作流 |
| bound=true，target.type=unknown，无 id | 旧类型绑定，此接口无法解析目标类型 |

失败、缺字段或其他组合都不能当作未绑定。V2 工作流缺合法公开 ID 时服务端报错，不会降级成 bound=false。
GET 查的是实际 ButtonRule 关系。data_config.workflow_id 是快照值，可能是内部 ID；它不能代替 target.id，内部数字 ID 也不能拼成公开 ID。

## 绑定或更换工作流

workflow_id 必须是当前 Base 中 +workflow-list/get/create 返回的公开 ID：以 wkf 开头、长度大于 3、不含空白。已有绑定时 PUT 会更换关系。只提交 workflow_id，不附加 label、data_config；样式和文本走组件配置。
也可用 `--data @button-rule.json` 或 `--data -` 从文件或 stdin 读同一对象。成功返回 bound=true 和服务端确认的 target。

## 解绑

解绑仍用 PUT，必须保留 workflow_id 键且值为精确的空字符串。省略字段、空请求体、null、数字、空白字符串都会被拒绝。成功返回 bound=false、target=null；重复解绑仍保持未绑定。解绑不删除按钮或工作流。

## 仪表盘按钮的触发器

为仪表盘按钮创建工作流时，触发器用 ButtonTrigger，data 为 `{"button_type":"buttonElement"}`；完整 steps 见 `Workflow schema`（`workflow-schema.md`）。buttonElement 不填 table_name，只提供 time、user、buttonName 等基础属性，没有表格按钮的当前记录字段、recordId、recordLink。

## 技术限制与恢复入口

--dry-run 只核对方法、路径和请求体，不调用服务端，不能证明路由已部署、ID 有效、权限足够或关系已改变。类型化命令依赖上游元数据发布，其响应应保留 bound 和可为 null 的 target，不平铺成 workflow_id。

## 按钮绑定失败恢复

保留已有按钮和工作流 ID，按 CLI 返回的错误、hint、log ID 排查。写入失败或结果不确定时，先 GET 读当前关系再决定是否重试；不重建按钮或工作流，不宣称解绑成功。
权限错误按响应查当前用户的 scope 或资源权限；凭证或 scope 缺失由 agent 平台补齐，不能照抄表格按钮的 base:field:* 权限。

### 源文件 `references/dashboard-chart-config.md`

# 图表与数据组件配置

## 对象与入口

图表联动是与 `data_config` 平级的顶层 `linkage`，通过 `--linkage` 更新。配置同源目标、追加或清除前读取 `图表联动`（`dashboard-linkage.md`）；不得放入 `data_config`。

## 支持的组件类型（`type` 枚举）

| type | 说明 | type | 说明 | type | 说明 |
|---|---|---|---|---|---|
| `column` | 柱状 | `bar` | 条形 | `line` | 折线 |
| `pie` | 饼 | `ring` | 环形 | `area` | 面积 |
| `combo` | 组合 | `scatter` | 散点 | `funnel` | 漏斗 |
| `wordCloud` | 词云 | `radar` | 雷达 | `ranking` | 排行榜 |
| `statistics` | 指标卡 | `pivotTable` | 透视表 | `nps` | NPS 图 |
| `slicer` | 单表单字段离散值切片器 | `countdown` | 固定时间或日期字段倒计时 | `progress` | 数值／日期；嵌套 `progress` 配置，见 `进度图`（`dashboard-progress.md`） |
| `view` | 筛选、分组、排序、可见字段 | `text` | Markdown 文本；见 `配置`（`dashboard-block-commands.md`） | `button` | 按钮；见 `配置`（`dashboard-button-binding.md`） |

## 普通图表 data_config 结构

本节适用普通图表；`pivotTable`、`nps` 见下文专属协议。`slicer`、`view` 无需指标；`view` 不受图表分组数限制。

| 字段 | 类型与规则 |
|---|---|
| `table_name` | 数据表名称，如 `订单表`；不是 `table_id` |
| `series` | `[{"field_name":"金额","rollup":"SUM"}]`；指标，柱状图纵轴／条形图横轴；与 `count_all` 二选一；`rollup`：`SUM` / `MAX` / `MIN` / `AVERAGE` |
| `count_all` | boolean；COUNTA 记录数；与 `series` 二选一；只写顶层 `true`，不存在 `rollup:"COUNT"` |
| `group_by` | `[{"field_name":"状态","mode":"integrated","sort":{...}}]`；第一项为类别，第二项为分组聚合产生的系列；每项必须是对象 |
| `sort` | 顶层指标值排序对象，普通图表与排行榜共用，见`公共排序`（`dashboard-sort.md`） |
| `limit_size` | 可选 1–500；null 清除截取，省略保留 |
| `filter` | `{"conjunction":"and","conditions":[{"field_name","operator","value"}]}`；不是 record-list 的 `logic` 形态；值规则见 `条件协议`（`dashboard-filter-conditions.md`） |

### 字段所属表边界

`series`、`group_by`、`filter.conditions` 的 `field_name` 必须逐字存在于 `table_name` 对应表。不得以 `关联字段.目标字段` 等点号路径跨表，也不得使用其他表的 field ID 或缓存旧 field ID。

### group_by 详细说明

#### mode 枚举

| mode | 规则 |
|---|---|
| `integrated` | 聚合分组；非多值字段默认使用 |
| `enumerated` | 拆分多值独立统计；多选、人员等多值字段默认 |

#### sort 排序

### 筛选字段与操作符

- 构造 `filter` 前必须读取 `字段类型与操作符速查`（`dashboard-filter-conditions.md`）：`conjunction` 取 `and` / `or`；按类型选 `operator`、值形状、日期条件；除 `isEmpty` / `isNotEmpty` 外必须传 `value`。
- `value`：文本/单选为 string，数字为 number，多选/人员为 string[]，复选框为 boolean；日期为 `["ExactDate", Unix 毫秒时间戳]` 或受支持的相对日期关键字，不得传裸时间戳，见 `日期筛选`（`dashboard-filter-conditions.md`）。
- 选项值必须来自字段真实候选值，不得猜测；读取方式见 `字段查找与完整性`（`field-commands.md`）。不存在的选项、空字符串或空数组通常不报错，但组件静默无数据，界面显示筛选项均未勾选。
- 公式字段按返回类型选操作符和值，不按“公式”外层类型套等于条件。

### 时间粒度与范围辅助字段

- 原始日期分组不等于月度分组，不使用未经协议或回读验证的日期粒度参数。月粒度无法稳定保留时，以已创建并回读验证的 `TEXT([日期字段], "YYYY-MM")` 文本公式字段作 `group_by`，按 `group` 升序；它随业务日期计算，不手填当前年月。表达式见 `Formula 表达式`（`field-formula-expression.md`），写后独立 Get 核实际分组绑定该字段及所需聚合。
- 年度 datetime 筛选无法稳定表达时，聚合动态 helper measure `IF(YEAR([日期字段]) = YEAR(TODAY()), [指标字段], "")`；当年返回指标，非当年为空。不得持久化当前四位年份常量或用未经验证的 Formula filter 代替年度范围。
- 周度／每周先建 `WEEKNUM([日期])` 周次字段并分组；“本周”仅为附加筛选，不产生周维度。

### 常用形态示例

字段名逐字取自 `+field-list`。前两行仅用于 `--type statistics`；`column` / `bar` / `pie` / `line` 携带 `number_format` 会被拒。

```json
{"table_name":"订单表","count_all":true,"number_format":{"formatName":"digital","precision":0}}
{"table_name":"订单表","series":[{"field_name":"金额","rollup":"SUM"}],"number_format":{"formatName":"cyn_rounded","precision":2}}
{"table_name":"订单表","count_all":true,"group_by":[{"field_name":"渠道","mode":"integrated"}],"sort":{"type":"value","by":{"type":"count"},"order":"desc"},"filter":{"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":"已完成"}]}}
```

## 更新语义

普通图表按顶层 patch：未传项保留；传入项整体替换；`number_format` 按子字段合并。特殊组件不得套用：倒计时见 `更新协议`（`dashboard-countdown.md`），视图见 `更新协议`（`dashboard-view.md`），`ranking`、`pivotTable` 见下文。

## 专属图表协议

### statistics 指标卡数值格式 number_format（可选）

仅 `statistics` 支持 `data_config.number_format`。不传时服务端补 `{"formatName":"digital"}`，省略 `precision`。其他类型 create 时 CLI 拒绝，`--no-validate` 可跳过；update 无 `--type`，由服务端按现有类型裁决。

| 键 | 规则 |
|---|---|
| `formatName` | 可选 string；精确匹配下列 5 值且区分大小写；不自动转大写，`DIGITAL` 被拒 |
| `precision` | 可选 integer `0..9`；非整数被本地拒绝 |

| 值 | 含义；`precision=2` 示例 |
|---|---|
| `digital` | 千分位、服务端默认；`1,234.56` |
| `digital_without_separator` | 无千分位；`1234.56` |
| `percentage_rounded` | 百分比；`1,234.56%` |
| `cyn_rounded` | 人民币；`¥1,234.56` |
| `dollar_rounded` | 美元；`$1,234.56` |

### ranking 排行榜专属契约

| 键 | 规则 |
|---|---|
| `group_by` | 必填且长度严格为 1；`mode` 仅 `integrated` / `enumerated`；分组不写指标排序；顶层 `sort.type:value`、`order:asc/desc`；create 缺排序时 CLI 生成顶层 `sort:{type:"value",order:"desc"}` |
| `series` / `count_all:true` | 二选一；`series` 长度严格为 1，`rollup` 仅 `SUM` / `MAX` / `MIN` / `AVERAGE` |
| `limit_size` | Top N；整数 `1..500`；create 缺省为 `10` |
| 禁止 | 公开 `ranking` 对象、头像开关 |

```json
{"table_name":"订单表","series":[{"field_name":"金额","rollup":"SUM"}],"group_by":[{"field_name":"负责人","mode":"integrated"}],"sort":{"type":"value","by":{"type":"field","field_name":"金额","rollup":"SUM"},"order":"desc"},"limit_size":10}
```

### nps 评分图专属契约

| 键 | 规则 |
|---|---|
| `group_by` | 必填且长度 1；字段必须是 Base 评分字段；Dashboard 服务端识别其 `Rating` 语义，它不属于通用筛选类型 |
| `series` / `count_all` | 禁止 `series`；`count_all` 可省略且只能为 `true` |
| `category_range` | `[min,detractorMax,passiveMax,max]`；仅 `nps`；可省略，由服务端按 Rating 量程生成；显式传入须长度 4，首尾等于字段最小、最大值 |

```json
{"table_name":"订单表","group_by":[{"field_name":"评分","mode":"integrated"}],"category_range":[0,6,8,10]}
```

### pivotTable 类型特殊结构

使用 `rows` / `columns` / `values`，不用 `series` / `group_by` / `count_all`。Create 必须传 `table_name`；三组缺省为 `[]`；字段名须来自真实表。

```json
{"table_name":"订单表","rows":[{"field_name":"状态","group_type":"RAW"}],
"columns":[{"field_name":"日期","group_type":"DATE_YEAR_MONTH"}],
"values":[{"field_name":"金额","rollup":"SUM","name":"金额合计"}],
"sort":[{"group_ref":{"area":"rows","index":0},"sort_type":"VALUE",
"value_ref":{"area":"values","index":0},"order":"desc"}]}
```

| 键 | 规则 |
|---|---|
| `group_type` | `RAW`、`DATE_YEAR`、`DATE_YEAR_QUARTER`、`DATE_YEAR_MONTH`、`DATE_YEAR_MONTH_DAY`、`DATE_YEAR_WEEK`、`DATE_MONTH_DAY`、`DATE_QUARTER`、`DATE_MONTH`、`DATE_WEEKDAY` |
| `rollup` | `SUM`、`COUNT`、`COUNT_DISTINCT`、`AVERAGE`、`MAX`、`MIN`、`MEDIAN` |
| `field_key` | 稳定标识，不替代 `field_name`；Create 三组只传 `field_name`，禁止 `field_key` |
| `sort` | 数组；可多条字段/指标排序，`[]` 清空；Create 用 `{area,index}` 引用请求数组项；Update 用 `group_field_key` / `value_field_key` 或 `{area,index}`，同一引用位置只能选一种 |
| Update | 顶层局部更新；传入的三组各自整体替换；换 `table_name` 必须显式传三组 |
| `view_name` / `filter` | 互斥；传 `null` 清除对应数据源约束 |

## 约束与本地校验

| 类型 | 必填 | 禁止／限制 |
|---|---|---|
| 普通图表 | `table_name`；`series` / `count_all` 二选一且至少一个 | `group_by` 最多 2 个，每项须有 `field_name` |
| `ranking` / `nps` / `pivotTable` | 按各自专属契约 | 按各自专属契约 |
| `slicer` | `table_name`、恰好一个 `group_by` | 禁止 `series` / `count_all`；见 `契约`（`dashboard-slicer.md`） |
| `countdown` | `fixed/field 专属结构`（`dashboard-countdown.md`） | — |
| `text` | `text` | 禁止 `series`、`count_all`、`group_by`、`filter` |
| `button` | 不要求 `table_name`、`series`、`count_all` | 专属字段由服务端校验 |

公共 `sort`／`limit_size` 的组件范围见`公共排序`（`dashboard-sort.md`）；statistics、slicer、漏斗、词云等不使用该协议。切片器方向使用自身 `order`。创建时非空 `limit_size` 须搭配指标 `sort`；`multi_source` 必须与合法的 `data_sources` 一起配置。

CLI 规范化：`series[].rollup` 转大写（`sum` → `SUM`）；`group_by[].sort.type/order` 转小写；`group` / `view` 缺 `order` 补 `asc`，顶层指标排序必须明确方向。`--no-validate` 时不规范化，原样透传。

本地校验（`--no-validate` 可跳过）：

- `+dashboard-block-create` 轻量校验 `data_config`，聚合错误并给修复动作。
- create、update 拒绝顶层 `timebar`、`card`，包括 `{}` / `null`；`view_type` 和读取行为不变。
- `+dashboard-block-update` 无 `--type`，通常不按类型强校验；检测到透视表字段时校验行列、指标、排序引用。
- update 校验可解析 `filter` 的 `conjunction`、字段引用、`operator`、必需 `value`；与 create 同样拦截非法 `number_format` 子字段。
- `data_config` 必须是合法 JSON 对象，使用 `--no-validate` 也如此；CLI 不改写业务含义。

## 普通图表配置示例

| 形态 | 动作 |
|---|---|
| 柱／条形／散点 | `series` + 一个 `integrated group_by`，表达 Y 指标、X 维度 |
| 饼／环形／词云 | `count_all:true` + 一个分类/文本 `group_by` |
| 折线／面积（月趋势） | `series` + 时间 `group_by`，在 `group_by[0].sort` 写 `{"type":"group","order":"asc"}` |
| 组合／雷达 | 多项 `series` + 一个 `group_by` |
| 限定范围排名 | 用 `value desc`；渠道、状态、时间范围写入本组件 `filter`；另建筛选视图不作用于组件 |
| 各维度比率 | 先建 `IF([状态]="<达标值>",1,0)` 公式字段，以 `AVERAGE` 按维度聚合；计数是记录数，不是比率 |
| 按周汇总 | `count_all:true` + 周次 `group_by`，在 `group_by[0].sort` 写 `{"type":"group","order":"asc"}` |

### 宽表多指标横向对比（多个数值字段本身就是要比较的对象）

```text
对象 | 平均值
字段A | <avg_字段A>
字段B | <avg_字段B>
字段C | <avg_字段C>
```

```json
{"table_name":"平均值汇总","series":[{"field_name":"平均值","rollup":"AVERAGE"}],"group_by":[{"field_name":"对象","mode":"integrated","sort":{"type":"view","order":"asc"}}]}
```

### 漏斗图（流程转化）

- 当前数量：`count_all:true` + 状态 `group_by`。
- 累计数量：使用已准备的阶段汇总表；累计数量字段以 `SUM` 聚合，阶段字段用 `sort:{"type":"view","order":"asc"}` 按行序展示。

### 多表需求与聚合失败的恢复边界

用户明确要求把多张表的数据放进同一个图表（含漏斗图）时，先按 `多数据源协议`（`dashboard-multi-source.md`） 构造 `data_sources`，逐源核对真实表、字段、聚合与阶段／维度。多源不是物理 JOIN，同一阶段能否汇总仍要核对实际结果。不要默认复制记录、新建辅助汇总表或把全部指标改从一张表读取来模拟多源；辅助表只用于源表及已支持的多源聚合确实无法表达的派生口径，不能冒充用户点名的来源。

遇到 `SUM not supported by field` 等拒绝时，核对原字段及公式／查找引用的实际返回类型、单位和目标环境支持的聚合：不因外层是公式就认定非数值，也不因样例像数字就认定可求和。只按错误定位做有界修正并回读；不用 `--no-validate` 绕过服务端限制，不把公式改成手填常量。只有用户要记录数时才可改为 `count_all`，金额不能改成计数。无法保留指定来源与指标口径时，报告受阻的表、字段、聚合及错误，不悄悄删去数据源或宣称完成。进度图不使用普通图表的 `data_sources`，两侧来源遵循进度图协议。

## 常见错误与修复

| 错误／现象 | 修复 |
|---|---|
| `series` 与 `count_all` 同时存在；后端／本地报互斥 | 二选一 |
| 缺 `table_name`；本地报缺必填 | 传表名，不传表 ID |
| `series[].rollup` 枚举非法 | 用 `SUM` / `MAX` / `MIN` / `AVERAGE`；输入不区分大小写，CLI 转大写；计数用 `count_all:true` |
| `group_by` 超 2 个或字段名空 | 保留前 2 个或补 `field_name` |
| 排序枚举非法 | 字段排序 type 只写 group/view，指标排序使用顶层 sort；order 仅 asc/desc |
| `filter` 形态非法 | `conjunction` 用 `and` / `or`；按 `操作符规则`（`dashboard-filter-conditions.md`） 选 `operator`；除 `isEmpty` / `isNotEmpty` 外传 `value` |

### 源文件 `references/dashboard-chart-explanation.md`

# 图表结果的自然语言解释模板

输入是实际配置和已核验结果；模板只是推荐结构，不新增取数、写入或回退权限。

## 模板使用条件

- 占位符只填有证据的字段和数值；没有对应维度、比较或趋势数据时删去该句。必答项缺证据时说明限制，不编造，缺失不当 0。
- 指标含义、时间和筛选范围取自实际配置和返回，不凭图表名称或 alias 推断。合计、占比、组间比较和排名按 `统计口径`（`shared-statistics-rules.md`） 填写；未核验的句子不能当结论。
- 图表基础模板通用：`在 <范围> 内，按 <维度> 统计 <指标及单位>：<项1> 为 <值1>，<项2> 为 <值2>。` 分组图表的项写成“维度1值／维度2值”，词云的项是词。

## 普通二维图表

## 分组聚合图表

## 词云

## 指标卡

- 基础：`当前 <指标及单位> 为 <main_data值>。<当前周期> 为 <comparison_data[0]值>，<对比周期> 为 <comparison_data[1]值>。<简要走势>。`
- 增强：`按 <已确认的比较窗口>，当前周期 <当前值>，对比周期 <基期值>，<升／降／持平及差额>，<基期非零时的变化率>。<趋势范围> 内最高 <日期及峰值>，最低 <日期及低值>，整体 <有序序列支持的走势>。<结论与限制>。`

### 源文件 `references/dashboard-chart-result.md`

# 图表计算结果

## 目录

- [命令与参数](#命令与参数)
- [返回结构总览](#返回结构总览)
- [协议字段说明](#协议字段说明)
- [如何正确解读返回值](#如何正确解读返回值)
- [返回边界与技术限制](#返回边界与技术限制)

## 对象与支持范围

用 `+dashboard-block-get-data` 获取仪表盘图表组件（block）的最终计算结果，即供 AI 消费的图表协议 JSON，而非 block 配置。需读取 `name`、`type`、`layout`、`data_config` 或所属 dashboard 时，先用 `+dashboard-block-get`。

### 支持的图表类型

| 类别 | 类型 |
|---|---|
| 二维图表（11 种） | 柱状图、条形图、折线图、饼图、环形图、面积图、组合图、散点图、漏斗图、雷达图、排行榜 |
| 特殊类型（3 种） | 词云、指标卡（statistics）、透视表（pivotTable） |

## 命令与参数

```bash
lark-cli base +dashboard-block-get-data \
  --base-token bascn***************CtadY \
  --block-id chtxxxxxxxx
```

| 参数 | 必填 | 说明 |
|---|---|---|
| `--base-token <token>` | 是 | 标识目标多维表格的 Base Token |
| `--block-id <id>` | 是 | 目标图表组件的唯一 Block ID |
| `--format <fmt>` | 否 | 输出格式；遵循 CLI 全局输出格式规则 |
| `--dry-run` | 否 | 只预览 API 调用，不执行 |

命令不需要 `--dashboard-id`；`base_token + block_id` 即可定位图表结果。

### dry-run 用途

用以下命令校验 `base_token` / `block_id`、调试 agent 生成的命令，或在自动化测试中确认请求结构：

```bash
lark-cli base +dashboard-block-get-data \
  --base-token bascn_example_token \
  --block-id chtxxxxxxxx \
  --dry-run \
  --format pretty
```

```text
GET /open-apis/base/v3/bases/bascn_example_token/dashboards/blocks/chtxxxxxxxx/data
```

## 返回结构总览

```json
{"ok":true,"identity":"user","data":{"dimensions":[],"measures":[],"main_data":[]}}
```

| 图表类型 | 一定有 | 可能有 |
|---|---|---|
| 二维图表、词云 | `dimensions`、`measures`、`main_data` | 无 |
| 指标卡 | `dimensions`、`measures`、`main_data` | `comparison_data`、`trend_data` |
| 透视表 | `dimensions`、`measures`、`sort`、`result_structure`、`main_data` | 无 |

## 协议字段说明

### 1) `dimensions`

```json
[{"field_name":"状态","alias":"dim_54q25oCB"}]
```

| 字段 | 说明 |
|---|---|
| `field_name` | 维度字段显示名称 |
| `alias` | 在 `main_data` / `trend_data` 中使用的维度 key |

### 2) `measures`

```json
[{"field_name":"Count","aggregation":"count_all","alias":"me_Y291bnRfYWxsX0NvdW50"}]
```

| 字段 | 说明 |
|---|---|
| `field_name` | 被统计字段；`aggregation = count_all` 时固定为 `Count`，表示记录总数 |
| `aggregation` | 聚合方式，常见值：`count_all` / `count` / `sum` / `avg` / `min` / `max` |
| `alias` | 在 `main_data` / `comparison_data` / `trend_data` 中使用的指标 key |

### 3) `main_data`

主结果集。每行是一个对象，key 必须取自 `dimensions` / `measures` 声明的 `alias`，而非字段名。

```json
[{"dim_54q25oCB":{"value":"A"},"me_Y291bnRfYWxsX0NvdW50":{"value":3}}]
```

### 4) `comparison_data`

### 5) `trend_data`

## alias 规则与读取方式

| 对象 | 常见生成规则 |
|---|---|
| 维度 | `dim_` + `base64(field_name)` |
| 指标 | `me_` + `base64(aggregation + "_" + field_name)` |

文中 `dim_xxx`、`me_xxx` 或短 alias 是简化值，不保证与真实值逐字符一致。始终按返回的 `dimensions` / `measures` 声明映射：先用 alias 找字段与聚合，再读数据值，不得猜测 alias。

必需协议字段缺失或 alias 映射失败时，判定核验失败；不得用空数组或零值代替后判为通过。

## 如何正确解读返回值

1. 读 `dimensions`，确认每个 `dim_*` alias 对应的字段。
2. 读 `measures`，确认每个 `me_*` alias 的字段和聚合方式。
3. 读 `main_data` / `comparison_data` / `trend_data`，将 alias 还原成字段和指标后再解释。

## 各图表类型的协议细节

### 一、二维图表

| 项目 | 规则 |
|---|---|
| `dimensions` | 通常 `1~2` 个；不分组时通常 1 个，分组时通常 2 个 |
| `measures` | 指标定义数组 |
| `main_data` | 按维度组合展开；每行表示一个维度值或“主维度 + 分组维度”组合，每个 measure 是该组合的聚合结果 |
| 排行榜 | 复用相同协议，无专属字段；当前产物的条数和顺序由 block 的顶层 `limit_size` 与 `sort` 决定；保持服务端顺序，不得反转或重排 |

排序专项验证按`排序验收用例`（`dashboard-sort.md`）分别检查类别、Product 系列或指标顺序。JSON 请求、配置回读和实际计算／页面是不同层次的证据；成员选取正确、接口返回成功不能代替显示顺序正确。源数据不足或高级排行能力未确认时说明范围，不把观察直接计为产品失败。

```json
{
  "dimensions":[
    {"field_name":"状态","alias":"dim_status"},
    {"field_name":"负责人","alias":"dim_owner"}
  ],
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "main_data":[{"dim_status":{"value":"A"},"dim_owner":{"value":"B"},"me_count":{"value":2}}]
}
```

### 二、词云

结果不是原文列表，通常已结合图表过滤条件、时间范围和数据权限计算完成。用它做关键词排序、热点词解释、按词聚合分析和主题归纳，不得当作逐条文本记录。

### 三、指标卡（statistics）

| 字段 | 规则 |
|---|---|
| `measures` | 有且仅有一个指标 |
| `main_data` | 通常一行；表示卡片主值，如记录总数或字段聚合值；本身不带时间周期概念 |
| `comparison_data` | 可选；依次为当前周期值、对比周期值；表示周期内记录总数或字段聚合值 |
| `trend_data` | 可选；表示一段时间内的指标变化序列 |
| `dimensions` | 可能含同/环比日期字段、趋势日期字段，为趋势或比较提供语义，不作为主分组展示 |

```json
{
  "dimensions":[
    {"field_name":"日期","alias":"dim_date"},
    {"field_name":"日期2","alias":"dim_date2"}
  ],
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "trend_data":[{"dim_date":{"value":"2026-04-24"},"me_count":{"value":2}}]
}
```

### 四、透视表（pivotTable）

## 返回边界与技术限制

| 边界 | 处理 |
|---|---|
| 不返回 block 名称、类型、`layout`、`data_config`、所属 dashboard | 用 `+dashboard-block-get` 获取 |
| 返回图表聚合后的最终结果，而非原始表全量明细 | 按图表过滤、分组、聚合和时间窗口口径解释 |
| alias 只是协议 key | 用 `dimensions` / `measures` 还原 |
| `comparison_data` 不一定有周期标签 | 用组件配置或 UI 上下文精确判断比较窗口 |

## 参考

- `+dashboard-block-get`：获取 block 元数据
- `dashboard-chart-config.md`：`data_config` 结构和组件类型

### 源文件 `references/dashboard-commands.md`

# 仪表盘容器命令 Reference

## 命令范围

| 命令 | 对象与能力 |
|---|---|
| `+dashboard-list` | 列出 Base 内的仪表盘 |
| `+dashboard-create` | 创建仪表盘容器 |
| `+dashboard-get` | 获取仪表盘主题与组件清单；清单含组件 ID、名称和类型，不含坐标 |
| `+dashboard-update` | 修改仪表盘名称等容器配置 |
| `+dashboard-delete` | 删除仪表盘容器 |

### 仪表盘主题映射与推荐风格

主题属于 Dashboard 容器，不是组件背景色或系列配色，只改图表颜色不等于设置容器主题。创建时传 `--theme-style`，已有看板用 `+dashboard-update --theme-style`。

| canonical 值（区分大小写） | 主题名称 | 精准风格词 | 推荐场景／模糊风格 | 底色／重点色参考 |
|---|---|---|---|---|
| `default` | 默认／默认主题 | 默认、常规、普通 | 经典、基础、初始、黑白对比、浅色系 | 浅灰／浅灰 |
| `SimpleBlue` | 明晰／简约蓝 | 明晰、清晰、清爽 | 商务、明亮、冷色调、干净、浅色系 | 白色／白色 |
| `DarkGreen` | 夜览／深绿 | 夜览、夜间模式 | 暗黑模式、深色系、高对比 | 黑色／灰色 |
| `summerBreeze` | 清新／夏日微风 | 清新、淡雅、治愈 | 护眼、自然、环保 | 浅蓝／白色 |
| `simplistic` | 简约／简洁／Simple | 简约、简单、极简 | 高级、中性、克制、浅色系 | 白色／灰色 |
| `energetic` | 活力 | 活力、活泼、热情 | 暖色调、高饱和、阳光 | 橙色或黄色／白色或橙色 |
| `deepDark` | 深邃／深色 | 深邃、深蓝系、暗黑 | 深色系、稳重、深沉 | 深蓝或深灰／黑色 |
| `futuristic` | 未来／未来感 | 未来、科技 | 暗黑模式、深色系、赛博朋克、紫色系 | 暗紫或黑色／紫色或深灰 |

用户给出主题名称或 canonical 值时优先采用；只有模糊风格时按推荐场景选择并说明所选主题，不把“商务”“浅色系”等多义词当唯一枚举。用户笼统说“颜色配得清爽点”且未限定组件时，推荐 `SimpleBlue`，显式落到容器主题，同时保留用户指定的局部配色；只要求某个组件配色时不改全局主题；没有风格要求时不必更换默认主题。底色／重点色只是选型参考，不是额外参数。

```bash
lark-cli base +dashboard-create --as user \
  --base-token '<base_token>' --name '销售看板' --theme-style SimpleBlue
lark-cli base +dashboard-update --as user \
  --base-token '<base_token>' --dashboard-id '<dashboard_id>' --theme-style SimpleBlue
lark-cli base +dashboard-get --as user \
  --base-token '<base_token>' --dashboard-id '<dashboard_id>'
```

## 调用参数与创建示例

容器命令均以 `--base-token` 定位 Base；Get、Update 和 Delete 再用 `--dashboard-id` 定位容器。创建时必填 `--name`，可选 `--theme-style`；更新支持这两个配置参数，省略时保留现状。其他参数与确认要求按精确子命令 `--help`。

```bash
lark-cli base +dashboard-create \
  --base-token "<base_token>" --name "销售趋势与品类对比" --jq '.data.dashboard.dashboard_id'
```

后续组件命令使用创建返回的真实 `dashboard_id`。同名再建会报 `API error: [1]`；创建报错或取到 `null` 时先 `+dashboard-list` 查是否已建，不重建。

### 源文件 `references/dashboard-countdown.md`

# 倒计时

## 对象与入口

复用 +dashboard-block-create（要求完整配置）和 +dashboard-block-update（接受局部配置）。`--type countdown` 是组件类型；data_config.type 是可切换的 fixed / field 模式。

公开字段用 camelCase（非 snake_case）：targetTime、aggregateType、additionalDatasources、tableName、countAll、groupBy、fieldName。CLI 不改字段名、枚举大小写，也不补默认值。

## 创建固定时间倒计时

targetTime 必填，为非负整数毫秒时间戳；0 和过去时间都允许。fixed 不接受 aggregateType、additionalDatasources，null 和空数组也不行。Base 至少要有一张表供底层渲染占位，该表不进公开配置。

创建传 `--type countdown --data-config '{"type":"fixed","targetTime":1798732800000}'`。

## 创建字段倒计时

- aggregateType：必填；MIN 取最早日期，MAX 取最晚日期。
- additionalDatasources：必填，恰好一个数据源；其中 tableName 必填，为真实非空表名。
- countAll / series：二选一；countAll 只能为 true；series 为 1～20 项，每项必填 fieldName 和 rollup（SUM、MAX、MIN、AVERAGE）。
- groupBy：必填，恰好一个；fieldName 必须是日期、创建时间或修改时间字段。mode 可选 integrated / enumerated，省略为 integrated；sort 可选，其中 type 必填（group、value、view），order 可选（asc、desc）。

完整示例（可存为文件后传 `--data-config @countdown.json`）：

```json
{"type":"field","aggregateType":"MIN","additionalDatasources":[{"tableName":"任务表","countAll":true,
 "groupBy":[{"fieldName":"截止时间"}],
 "filter":{"conjunction":"and","conditions":[{"fieldName":"状态","operator":"isNot","value":"已完成"}]}}]}
```

## 更新语义

### 同模式局部更新

- fixed 只传 targetTime：保留其他配置；field 传 targetTime 会被拒绝。
- field 只传 aggregateType：保留数据源、日期字段、指标、筛选。
- 传 additionalDatasources：必须恰好一项，按该对象的字段合并；`[{}]` 不修改。
- 切换指标方式：countAll:true 移除旧 series；非空 series 移除旧 countAll；两者同传、countAll:false 或空 series 都会被拒绝。

### 切换模式与数据源

- 切到 fixed：显式传 `{"type":"fixed","targetTime":...}`。

### 输入保留与提交约束

data_config:{} 不修改配置；省略 data_config 可只改 name 或 position。data_config 不能是 null、数组或其他非对象值。
CLI 原样保留补丁里的省略字段、空对象、null、0、false，由后端结合当前组件校验模式切换、换表完整性和字段引用。更新前先获取配置确认现状，只提交要改的字段。从获取结果里删掉 filter 再提交不能清空筛选，必须显式传 filter:null。

## 获取与写入响应

+dashboard-block-get 的 data.block.data_config 返回当前模式完整配置：fixed 含 type、targetTime；field 含 type、aggregateType、additionalDatasources。创建和更新也返回完整 block，分别附带 data.created:true、data.updated:true。

### 源文件 `references/dashboard-filter-conditions.md`

# 筛选条件

## filter 格式规则

`conditions` 可含多项；`isEmpty`、`isNotEmpty` 省略 `value`，其他操作符必须传 `value`：

```json
{"filter":{"conjunction":"and","conditions":[
{"field_name":"状态","operator":"is","value":"已完成"},
{"field_name":"金额","operator":"isGreater","value":1000},
{"field_name":"日期","operator":"isGreater","value":["ExactDate",1704038400000]},
{"field_name":"日期","operator":"isLess","value":["ExactDate",1735574400000]}]}}
```

## 操作符

### 字段类型与操作符速查

先用 `+field-list` / `+field-get` 确认字段 `type`（canonical 名：`number`、`text`、`select`、`datetime`、`checkbox`、`user`）。

| 字段类型 | 可用操作符 | `value` 类型 |
|---|---|---|
| `text` | is, isNot, contains, doesNotContain, isEmpty, isNotEmpty | string |
| `number` | is, isNot, isGreater, isGreaterEqual, isLess, isLessEqual, isEmpty, isNotEmpty | number |
| `select`（`multiple=false`） | is, isNot, isEmpty, isNotEmpty | string（选项名） |
| `select`（`multiple=true`） | is, isNot, contains, doesNotContain, isEmpty, isNotEmpty | 选多个用 string[]，选单个用 string |
| `datetime` / `created_at` / `updated_at` | is, isGreater, isGreaterEqual, isLess, isLessEqual, isEmpty, isNotEmpty | `["ExactDate", Unix 毫秒时间戳]`，或相对关键字如 `["CurrentWeek"]`、`["CurrentMonth"]` |
| `checkbox` | is | boolean（`true` / `false`） |
| `user` / `created_by` / `updated_by` | is, isNot, isEmpty, isNotEmpty | string 或 string[] 用户 ID（`ou_xxx`） |

## 各字段类型的 value 格式

按上表构造 `value`。不知道用户 `open_id` 时，先运行 `lark-cli contact +search-user --query "<姓名/邮箱/手机号>" --as user` 查 ID。

## 日期筛选

- 绝对日期和区间边界写 `["ExactDate", <Unix 毫秒时间戳>]`，不得传裸时间戳。
- 当前自然周写 `{"field_name":"<日期字段>","operator":"is","value":["CurrentWeek"]}`，当前自然月把值换成 `["CurrentMonth"]`。它们只限定记录范围，不产生按周或按月的分组维度。
- `isEmpty` / `isNotEmpty` 不传 `value`。

## 多条件示例

### 源文件 `references/dashboard-global-filter.md`

# 仪表盘全局筛选 Reference

## 对象与入口

global_filters 保存在 Dashboard 容器上。路径里的 dashboard_id 是容器 ID，不是图表组件的 block_id。全局筛选、组件 data_config.filter、Table View 筛选分别配置。

## 接口条件与请求约定

目标环境须已部署路由，且当前身份可调用。优先用 CLI 已发布的类型化命令；版本不确定或返回未知命令时再查 help，元数据未收录时用 `lark-cli api`。不猜 +dashboard-* 命令，不给 +dashboard-update 加未声明参数。

## 读取配置

```bash
lark-cli api GET '/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/global_filter'
```

GET 不需要请求体或 query 参数。成功时 data 为 `{"dashboard_id":"<dashboard_id>","global_filters":[]}`。
只有请求成功、dashboard_id 与目标一致、global_filters 明确是数组时，才能判断当前配置。[] 表示没有全局筛选；失败、缺字段或 null 都不能当作空配置。GET 报无法完整导出时，按 [全局筛选失败恢复](#全局筛选失败恢复) 处理。

## 设置配置

顶层只能有 global_filters，值为非 null 数组；空 body、{}、null、非数组以及额外的 name、theme 等顶层字段都会被拒绝。api 的 dry-run 只验证请求构造，不代替服务端校验。
PATCH 用数组整体替换当前配置，不按表名合并；不能把 View 的 tuple 筛选转成本接口的条件。表名、字段名、字段类型须与目标 Base 一致。

```json
{"global_filters":[{"table_name":"订单表","filter":{"conjunction":"and","conditions":[{"field_name":"金额","operator":"isGreater","value":1000}]}}]}
```

把上面的请求对象（不是 CLI 的 ok/data 输出）存为 filters.json 后执行；也可用 `--data '<JSON 对象>'` 或 `--data -` 从 stdin 读取：

```bash
lark-cli api PATCH '/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/global_filter' --data @filters.json
```

## 清空配置

明确要清空时提交空数组 `--data '{"global_filters":[]}'`；不用 null、省略字段或空请求体表示清空。

## 返回结构与归一化

GET 和 PATCH 都用标准 ok/data 返回 dashboard_id 和 global_filters。PATCH 返回服务端处理后的配置，值可能被归一化（如 1000 返回为 ["1000"]）。展示或继续编辑时以返回配置为准，不把提交值当结果。

## 全局筛选失败恢复

GET 报 `Global filters cannot be represented completely with the current schema and access permissions` 时，配置无法完整导出，也无法安全备份。不要用 PATCH 或清空来试探修复；先检查字段访问权限，或在仪表盘里调整配置。联调写入用同一 Base 的临时仪表盘，验证后清理。
其他失败按 CLI 返回的错误、提示和 log ID 处理。权限失败时检查当前用户的 scope 或资源权限，凭证或 scope 缺失由 agent 平台补齐；路径未部署和资源不存在要分别核对。失败响应不能证明已设置或已清空。

### 源文件 `references/dashboard-layout.md`

# 仪表盘组件布局 Reference

## 适用范围与布局前置

写 `--layout` 前先用 Read 完整读 `视觉规范`（`dashboard-visual-standards.md`）（传 `limit: 600`），按它选骨架、取 `w/h`、自检硬约束。

## 精确布局：48 列坐标

## 坐标输入与校验

### 全盘坐标 --layout

- `--layout` 只接受数组 `[{"block_id","x","y","w","h"}]`，四个坐标键齐全且为整数；支持 `@file` 和 `-`（stdin）。本地逐项校验范围，不满足就报错并一格不写。
- `--layout` 必须覆盖盘上全部组件。漏组件、写了盘上没有的 `block_id`、同一 `block_id` 出现两次，都会报错列出 ID，一格不写。

### 组件坐标 --position

`--position` 的 `x`、`y`、`w`、`h` 必须齐全且都是数字，显式 `null` 会被拒绝。`position` 整体提交、不逐字段合并，只传 `{"x":6}` 会被本地拒绝。不传时 create 由服务端自动放置，update 保持当前布局。

## 写入与整理行为

`+dashboard-layout` 依次执行：校验坐标范围 → 读现状 → 校验覆盖全部组件 → 一次批量写入坐标有变化的组件（都没变就不写）→ 调用服务端兜底整理 → 输出整盘最终坐标。

兜底整理每次都执行，会填补盘上所有空洞（包括原本就有的），处理重叠和越界；它可能挪动或拉宽你没改的组件，但不决定盘面结构，也不居中或对齐。非空 `tidied_block_ids` 本身不是失败；始终以最终 `layout` 判断布局结果，不得仅为撤销整理结果重复提交。

## 返回结构

`+dashboard-layout` 的 stdout 在 `data` 下，如 `--jq '.data.layout'`：

| 字段 | 含义 |
|---|---|
| `written_block_ids` | 实际写入的组件（坐标与现状不同） |
| `tidied_block_ids` | 被兜底整理挪动的组件，可能包括没改的；stderr 逐个说明从哪移到哪 |
| `layout` | 整理后整盘最终坐标（48 列），是布局结果依据 |
| `grid_cols` | 坐标口径，恒为 48 |

create 成功、带 `--position` 的 update 成功后，stderr 会提示用 `+dashboard-layout` 提交全部坐标。

## 部分成功的含义

## 调用示例

```bash
lark-cli base +dashboard-layout --base-token xxx --dashboard-id blk_xxx \
  --layout '[{"block_id":"<block_a>","x":<x>,"y":<y>,"w":<w>,"h":<h>},{"block_id":"<block_b>","x":<x>,"y":<y>,"w":<w>,"h":<h>}]'
```

## 布局失败恢复

- 批量写入成功、整理失败时，用同一份 `--layout` 重新调用，已一致的组件不会重复写入；不要重建组件，也不要当作零写入。
- 当前 CLI 没有 `+dashboard-layout`（unknown subcommand）或找不到 `lark-cli` 属于环境异常：停下说明，布局项标 `blocked`，不用 `+dashboard-arrange` 或逐个 `--position` 代替。

### 源文件 `references/dashboard-linkage.md`

# 仪表盘图表联动 Reference

## 对象与入口

本期只支持同一 Base、同一仪表盘中数据源相同的组件联动。当前配套版本直接使用 `--linkage`；版本不确定或返回 unknown flag 时再检查 `+dashboard-block-update --help`。Skill 更新不能替代 binary 更新。

## 配置位置

联动是源组件的顶层 linkage，与 data_config 平级。组件固定的 data_config.filter 可以并存，但不能代替点击交互。

## 支持范围与输入

- 源组件：支持 pie、column、bar、line、area、scatter、radar、funnel、combo、ranking、wordCloud；ring 不支持，pivot_table 受更新入口限制也不能发起。源须能由普通 Block Get/Update 定位。
- 目标组件：普通图表、透视表、表格视图、布局内符合条件的子组件可作目标；倒计时、AI 图表、切片器、富文本、按钮、布局容器和源自身不可。
- 同源：实际数据表 ID 集合完全一致，顺序无关；维度、指标、固定筛选可以不同。多数据源时逐个目标比较，集合相交、子集或所有目标的并集都不算。同名表、同名字段不能证明同源；数据源身份、组件存在性和类型由服务端验证。
- 输入：--linkage 支持内联 JSON 和 @file，文件内容就是联动对象，不再包一层 linkage。只允许 target_block_ids，值为数组，最多 100 个非空且不重复的 ID。field_mappings 即使为空也会被拒绝；--no-validate 不跳过这些约束。

## 更新与清空语义

| 请求 | 语义 |
|---|---|
| 省略 --linkage | 保留现有联动和映射 |
| 非空 target_block_ids | 整体替换该源的目标列表，本次无字段映射 |
| `{"target_block_ids":[]}` | 清除该源的联动和字段映射 |
| {}、null、缺目标列表、带 field_mappings | 参数错误 |

## 返回范围与技术限制

- Get 只返回当前图表发起的联动，不返回指向它的反向关系；目标在 data.block.linkage.target_block_ids，清除后通常省略 linkage。
- 历史配置可能带 field_mappings，本期写入不能保留或编辑映射；不能删掉它后把“追加目标”当作等价更新。
- +dashboard-block-get-data 不模拟选择数据点，不能单独证明点击联动生效。

## 调用示例

```bash
lark-cli base +dashboard-block-update --base-token '<base_token>' --dashboard-id '<dashboard_id>' --block-id '<source_block_id>' --linkage '{"target_block_ids":["<target_block_id>"]}'
lark-cli base +dashboard-block-update --base-token '<base_token>' --dashboard-id '<dashboard_id>' --block-id '<source_block_id>' --linkage '{"target_block_ids":[]}'
```

读取用 +dashboard-block-get。占位 ID 须换成真实组件 ID。也可把对象存为 linkage.json，用 --linkage @linkage.json 提交。--dry-run 只验证和预览请求，不访问真实数据源，也不证明部署、权限或联动生效。

## 写入失败与部分成功

更新失败可能已部分写入。先 Get 源组件确认当前状态，再决定是否重试；不把一次错误当成全部未生效，也不盲目重试。

### 源文件 `references/dashboard-multi-source.md`

# Dashboard 多数据源配置

## 发行版前置条件

多源创建及多源切片器需要已包含对应能力的 CLI 发行版和配套服务端。旧 CLI 即使支持其他图表，也可能在本地报缺少 `table_name` 或不支持 `data_sources`；这是发行版能力不匹配，不应改成辅助表或单源来冒充原需求。已有组件仍可先只读查询。需要确认能力时，用下方创建模板的最小配置配合真实子命令的 `--dry-run` 检查本地校验；它不写入数据，也不能证明服务端支持或实际渲染成功。若本地拒绝，报告当前 CLI 版本及错误，停止受影响写入并请求更新发行版，不用 `--no-validate` 绕过。

配套 CLI 在多源创建和更新时均将来源内 `series[].rollup` 转为大写，更新不补创建默认值；本地拒绝相同 Base 写法与表名的重复来源、切片器来源携带 `series/count_all` 和范围外的 `backgroundOpacity`。省略 Base 与显式 Base 的同表判定、字段存在性、权限和跨源兼容性仍由服务端核对；本地校验通过不能证明服务端支持或实际显示效果。

## 字段结构

| 字段 | 类型 | 说明（更新语义见“创建与更新规则”） |
|------|------|------|
| `data_sources` | object[] | 来源数组 |
| `data_sources[].table_name` | string | 必填，当前 Base 的表名；不做全局表名反查，不用于换表 |
| `data_sources[].base_token` | string | 可选，省略时继承命令外层 `--base-token`；必须属于同一 Base，显式跨 Base 不支持 |
| `data_sources[].source_id` | string | 创建时建议省略；更新时使用 Get 返回的来源身份 |
| `data_sources[].series` / `count_all` | array / boolean | 不能同时提供；图表创建时可均省略，服务端默认统计记录总数 |
| `data_sources[].group_by` | object[] | 每源最多一个维度；必填规则见组件表 |
| `data_sources[].filter` | object | 可选筛选条件 |
| `data_sources[].alias` | string | 可选来源系列别名 |
| `multi_source` | object | 可选组件级配置 |

普通图表创建时省略 `group_by`，服务端为每张表独立选择默认类别字段，不生成空分组。柱状图优先单选，其次文本、人员、日期、多选、公式、引用；折线／面积／散点优先日期。需要确定横轴时显式提供 `group_by`；无可用默认字段时必须显式配置。

## 各组件的多源能力

| 组件 | 来源与组件级配置 |
|---|---|
| `column/line/bar/scatter/combo/area/pie/ring/funnel/wordCloud` | 每源记录数或唯一指标、分组和筛选；`multi_source.series_split` 控制汇总／拆系列 |
| `statistics` | 每源记录数或唯一指标；不允许分组或排序；格式用 `multi_source.number_format` 或原生格式，不能混用 |
| `ranking` | 每源恰好一个分组；顶层 `limit_size` 为 1–500；顶层 sort.type:value 并指定来源 |
| `radar` | 每源必须一个分组，使用按记录聚合 |
| `slicer` | 每源恰好一个分组，禁止 `series/count_all`；展示和选择模式放在 `multi_source`，不放顶层 |

## 创建与更新规则

Get 返回每源的 `source_id/base_token/table_name` 和生效配置。后续优先使用返回的 `source_id`，也可用唯一 `table_name`；两者同时提供必须定位同一来源。来源身份是不透明 ID，不按数组下标构造 `src_2`，不假定一定为连续数字。旧配置升级后的身份以最新 Get／更新响应为准。

单源转多源使用 `+dashboard-block-update`，向同一组件提交至少两个来源的完整 `data_sources`，沿用创建时的字段和默认值。先 Get 读取原配置，需要保留原统计口径时，将原表的指标、分组和筛选显式放入对应来源；不要将原扁平字段与 `data_sources` 混传。转换保留组件 ID、名称、布局和未修改的样式，不需要删除或重建。只传 `multi_source` 不能开启多源。

- 未列出的来源和未传字段保持不变；不能通过省略来源删除、通过顺序重排，或隐式新增来源／换表。多源转回单源不支持。
- `series/group_by` 数组整体替换；省略 `group_by` 保留原值，不重新选字段。显式传 `series` 或 `count_all:true` 切换该来源指标方式，均省略则保留原指标，不能套用创建默认计数规则。
- `filter` 对象替换全部条件；`filter:null` 清空；省略保留。表与字段须属于对应来源，各来源仍须符合指标、rollup 和维度一致性约束。
- `multi_source` 按字段更新，不替换来源数组；仅传 `{"multi_source":{"series_split":true}}`、排行榜的 `limit_size` 或切片器选择模式均不改其他来源。指标卡 `number_format` 按子字段合并。

## 可复制模板

```bash
lark-cli base +dashboard-block-create \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --name '多数据源柱状图' --type column \
  --data-config '{"data_sources":[{"table_name":"数据表"},{"table_name":"数据表 副本"}]}'

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +dashboard-block-get \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --block-id '<BLOCK_ID>'
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --block-id '<BLOCK_ID>' \
  --data-config '{"data_sources":[{"table_name":"数据表 副本","group_by":[{"field_name":"文本","mode":"integrated"}]}]}'
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --block-id '<SINGLE_SOURCE_BLOCK_ID>' \
  --data-config '{"data_sources":[{"table_name":"销售表","series":[{"field_name":"销售额","rollup":"SUM"}],"group_by":[{"field_name":"月份"}]},{"table_name":"预算表","series":[{"field_name":"预算额","rollup":"SUM"}],"group_by":[{"field_name":"月份"}]}],"multi_source":{"series_split":true}}'
```

## 使用限制与错误处理

`+dashboard-block-get-data` 读取计算结果，不提供独立的每源计算状态、结果归属或下钻接口。多源配置不支持跨 Base、组件复制、来源增删／重排，以及跨组件大类切换。同大类内的堆积、平滑等子形态使用 `同大类子形态切换`（`dashboard-style.md`） 的 `viewModel.chartKind`，不修改来源配置。

`--linkage` 使用更新请求外层的同源目标列表，不属于 `data_config`，不支持多源字段映射。修改多源配置时保留已有合法联动。

创建请求超时或返回网络错误时，先查询组件列表确认是否已创建，再决定是否重试，避免重复创建。批量创建同一仪表盘的组件须串行执行。

### 源文件 `references/dashboard-permission-statistics.md`

# 仪表盘访问者权限统计协议
## 对象与入口
## 接口条件
路径中的 `dashboard_id` 是 Base 内仪表盘的 block ID，不是内部组件 ID。这是新接口，目标环境必须已部署对应 HTTP 路由并授予调用身份所需权限。
优先用已发布的类型化命令；版本不确定或调用返回未知命令时再查 `--help`。未收录时按下列路径用 `lark-cli api` 联调。不要猜测不存在的 `+dashboard-advperm-*` 命令。
## 读取开关
```bash
lark-cli api GET '/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/adv_perm'
```
成功返回 `ok: true`，值为 `data.is_adv_perm_enable`；仅 false 明确关闭。失败、缺字段或类型错误不得视为 false。
## 设置开关
```bash
lark-cli api PATCH '/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/adv_perm' --data '{"is_adv_perm_enable":true}'
lark-cli api PATCH '/open-apis/base/v3/bases/<base_token>/dashboards/<dashboard_id>/adv_perm' --data '{"is_adv_perm_enable":false}'
```
请求字段必填：开启用 JSON 布尔 `true`，关闭显式传 `false`；不能省略，也不能用字符串 `"false"` 或 `null`。`--dry-run` 只检查请求构造。
## 写入返回与失败含义
## 统计权限开关失败恢复
- Base 高级权限未开：用 `+base-get` 确认；只有用户已授权修改总开关才执行 `+advperm-enable`。
- 身份无权操作：按错误响应检查 scope、资源权限；凭证或 scope 缺失由 agent 平台补齐，保留当前用户身份。
- 租户权益不足：说明服务端权益限制，不反复重试。
- 资源不存在：核对所属 Base、仪表盘 block ID，不用内部组件 ID。

### 源文件 `references/dashboard-progress.md`

# 进度图

## 对象与入口

使用 +dashboard-block-create（提交完整配置）、+dashboard-block-update（只提交变化字段）、+dashboard-block-get（返回完整生效配置）。外层 type 是 progress；data_config.progress.type 是 value 或 date。纯自定义的数值或日期模式也要求 Base 至少有一张表，但不填顶层 table_name。

## 创建数值进度

先用 +table-list、+field-list 确认表名和字段名。current、target 都必填，两侧可以引用不同表和不同筛选，每侧取一种来源：

- 自定义数值：`{"type":"custom","value":100}`，允许有限的 0、负数和小数。
- 字段来源：`{"type":"field","table_name":"订单表"}` 再加 `"count_all":true`（记录数）或 `"series":[{"field_name":"金额","rollup":"SUM"}]`（字段聚合）。

每侧 count_all:true 与 series 二选一；series 恰好一项，rollup 只能是 SUM、MAX、MIN、AVERAGE。记录数不用字段 COUNTA。
field 来源可带 filter，按 `通用筛选规则`（`dashboard-filter-conditions.md`） 写：conjunction 为 and / or，conditions 1～50 项，每个值数组最多 200 项；不支持嵌套筛选、分组、视图范围和额外数据源。创建时不筛选就省略 filter，不接受 `filter:null`。

创建示例：`--type progress --data-config '{"progress":{"type":"value","current":{"type":"field","table_name":"订单表","count_all":true,"filter":{"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":["已完成"]}]}},"target":{"type":"custom","value":100}}}'`。

## 创建日期进度

- current：`{"type":"custom","value":1790000000000}`，或 `{"type":"relative","value":"today"}`（相对值 today / yesterday）。
- target：`{"type":"custom","range":[1789000000000,1791000000000]}`，或 relative 的 month / quarter / year。
- dateFormat：可省略，服务端默认 YYYY-MM-DD；枚举为 YYYY-MM-DD、YYYY/MM/DD、MM-DD、MM/DD/YYYY、DD/MM/YYYY。

两侧可混用相对和自定义时间。时间戳是安全整数毫秒值；range 必须有两个端点且起点小于终点。相对日期保持相对语义。日期进度不支持 field 来源；数值进度聚合日期字段也不会变成日期模式。

## 形状、格式与颜色

```bash
lark-cli base +dashboard-block-create \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --name '半环进度' --type progress --as user \
  --data-config '{"progress":{"type":"value","current":{"type":"custom","value":37.125},"target":{"type":"custom","value":100}},"viewModel":{"rules":{"progress":{"shape":"semiRing","color":"#3366FF","opacity":0.4},"formatInfo":{"formatName":"digital","precision":2,"percentPrecision":1}}}}'
```

`precision` 控制当前／目标数值，`percentPrecision` 控制进度百分比，两者分开设置，均为 0–9 的整数；透明度取 0–1。上例数值为 37.13，进度为 37.1%。格式名支持 `digital/digital_without_separator/scientific/percentage_rounded/cyn_rounded/dollar_rounded`；`percentage_rounded` 把数值本身按百分比显示，见下节，且不能同时指定数值单位。

以下是 `+dashboard-block-update --data-config` 的纯样式补丁，命令还需提供 Base、Dashboard、Block ID 及 `--as user`：

| 场景 | 补丁 |
|---|---|
| 修改形状 | `{"viewModel":{"rules":{"progress":{"shape":"circle"}}}}` |
| 修改百分比精度 | `{"viewModel":{"rules":{"formatInfo":{"percentPrecision":3}}}}` |
| 当前值／目标值文字颜色 | `{"viewModel":{"rules":{"progress":{"curFontColor":"#3366FF","curFontOpacity":0.6,"targetFontColor":"#34C759","targetFontOpacity":1}}}}` |
| 百分比文字颜色 | `{"viewModel":{"rules":{"progress":{"percentFontColor":"#F54A45","percentFontOpacity":1}}}}` |
| 日期范围文字颜色 | `{"viewModel":{"rules":{"progress":{"rangeFontColor":"#8E44AD","rangeFontOpacity":0.6}}}}` |

```json
{"viewModel":{"rules":{"progress":{"isAreaColor":true,"areaType":"percent","colors":[{"range":[0,30],"color":"#F54A45","opacity":1},{"range":[30,70],"color":"#FFC60A","opacity":1},{"range":[70,100],"color":"#34C759","opacity":1}]}}}}
```

百分比区间用 0–100，不归一到 0–1；`opacity` 用 0–1。数值模式也可用 `areaType:number` 按当前绝对值匹配，例如 current=75、target=200 时用范围 `[50,100]`，而不是按 37.5% 匹配。每段起点必须小于终点，区间须有序且不重叠；`colors` 更新时整体替换。切回单色可传 `isAreaColor:false` 并设置 `color/opacity`。

日期进度用原有 `progress.type=date/current/target/dateFormat` 配置数据，也可设置形状、单色／百分比色区间和文字颜色；不支持数值格式、数值单位及 `areaType:number`。

### 百分比格式与进度百分比不是同一项

| 用户要求 | 配置位置与含义 |
|---|---|
| 进度完成率保留一位小数 | `viewModel.rules.formatInfo.percentPrecision:1`；只控制 current / target 得到的进度百分比精度 |
| 当前值／目标值本身显示为百分比 | `viewModel.rules.formatInfo.formatName:"percentage_rounded"`，配合 `precision` 控制数值小数位；输入仍为比例小数 |
| 当前值／目标值是金额、数量 | 保留对应数值格式；不能仅为显示完成率而改为百分比格式 |

```json
{"viewModel":{"rules":{"formatInfo":{"percentPrecision":1}}}}
```

```json
{"viewModel":{"rules":{"formatInfo":{"formatName":"percentage_rounded","precision":1,"percentPrecision":1}}}}
```

响应缺少 `data_config.viewModel.rules.formatInfo`、结果未知或用户明确要求核验时再 `+dashboard-block-get`。日期模式不写这些数值格式字段。

## 局部更新

更新没有外层 `--type`。CLI 不先获取再合并，也不补默认值；服务端根据已有组件判断省略的模式、来源和表。

- target 当前为自定义数值时，改目标值传 `{"progress":{"target":{"value":200000}}}`。
- current 为 field 来源时，传 `{"progress":{"current":{"filter":null}}}` 清空其筛选，保留指标和 target。
- 日期模式下改格式传 `{"progress":{"dateFormat":"YYYY/MM/DD"}}`，两侧保留；日期 target 为 relative 时改范围传 `{"progress":{"target":{"value":"quarter"}}}`。
- `{}`、`{"progress":{}}`、`{"progress":{"current":{}}}` 不改变配置。

### 合并、替换与清空

同来源、同表时：未传 filter 保留原值，传对象整体替换，传 null 清空；即使提交完整对象，省略 filter 也不表示清空。conditions、series、range 都整体替换；空条件和只有一个端点的范围无效。不传 dateFormat 保留原格式，恢复默认须显式传 YYYY-MM-DD。除清空筛选外，不用 null 删除必填配置；未知字段和跨模式字段由服务端拒绝。

## 切换来源、表和模式

- 某侧 field → custom：传 `{"type":"custom","value":200}`。

## 获取与返回结构

用 +dashboard-block-get 读 data.block.data_config.progress；创建和更新的响应也返回当前配置。清空后省略 filter；相对日期不展开为固定日期；隐藏查询和固定值不返回。默认日期格式和筛选值可能被归一化，不一定与输入相同。这里只读配置，不算进度百分比。

## 输入文件与校验选项

创建和更新都支持 `--data-config @config.json`。`--dry-run` 展示实际请求体；`--no-validate` 跳过本地语义校验，但仍检查 JSON 对象语法，服务端也仍会校验。进度图只在 Dashboard 支持，不开放为 BaseApp 页面组件。

### 源文件 `references/dashboard-share.md`

# 仪表盘分享命令 Reference

## 命令与字段

`+dashboard-share-get` 读取状态，`+dashboard-share-update` 更新设置，均使用 `--base-token` 与 `--dashboard-id` 定位。

| 更新参数 | 字段 | 含义与取值 |
|---|---|---|
| `--enabled` | `enabled` | 分享启停，布尔值 |
| `--access-scope` | `access_scope` | 访问范围：`invite`、`tenant`、`anyone` |
| `--show-source` | `settings.show_source` | 是否显示返回源 Base 的入口，布尔值 |

## 更新语义

每次调用必须且只能提供一个更新参数；未提供或同时提供多个会被 CLI 拒绝。修改多个设置需拆成独立调用。未传字段不加入 PATCH 请求，显式 `false` 必须保留，用 `--enabled=false` 或 `--show-source=false` 表达关闭。

```bash
lark-cli base +dashboard-share-get \
  --base-token "<base_token>" --dashboard-id "<dashboard_id>"

lark-cli base +dashboard-share-update \
  --base-token "<base_token>" --dashboard-id "<dashboard_id>" --show-source=false
```

## 返回与核对

### 源文件 `references/dashboard-slicer.md`

# 切片器

## 配置字段

创建用 `+dashboard-block-create --type slicer --data-config '…'`，data_config 必填。公开字段：

| 字段 | 规则 |
|---|---|
| table_name | 创建必填，当前 Base 的表名 |
| group_by | 创建必填，恰好一个含 field_name 的对象；更新时整体替换，仍恰好一个 |
| group_by[0].mode | 可选，integrated / enumerated；更新 group_by 时不继承省略的子字段 |
| filter | 可省略（不筛选）；创建不接受 null |
| displayMode | dropdown（下拉面板）/ tiled（平铺）；用户明确要求时须显式设置，更新省略则保留 |
| selectMode | single / multiple |
| order | asc / desc |

## 创建默认值与示例

创建时 displayMode、selectMode、order 必须一起传或一起省略。全部省略时 CLI 补为 tiled + multiple + asc；只传部分或值非法会报错。更新不补默认值。order 在创建、更新、获取中都用小写，不接受 1/2 或 ASC/DESC。

```json
{"table_name":"订单表","group_by":[{"field_name":"地区"}],"displayMode":"dropdown","selectMode":"multiple","order":"asc"}
```

## 更新语义

用 `+dashboard-block-update --block-id <block_id> --data-config '…'`（照常传 --base-token、--dashboard-id，不传 --type，类型和字段由服务端校验）。displayMode、selectMode、order 可单独传，常用补丁：{"order":"desc"}、{"displayMode":"dropdown"}、{"selectMode":"single"}、{"filter":null}；换表和字段传 {"table_name":"客户表","group_by":[{"field_name":"客户地区"}]}。

- 同表更新时未传字段保留。filter 省略保留、null 清空；传对象则替换全部条件，不追加旧条件；conditions:[] 不能清空。普通图表更新也支持 filter:null。
- 传 {} 不修改配置；省略 --data-config 可只改名称、位置。data_config 为 null、数组或非对象时报错，--no-validate 也一样。
- 联动由服务端保留。表、字段或选择模式改变时清理默认选中项；只改排序、展示、筛选或同字段分组模式时保留。默认选中项、联动列表、字段类型元数据不属于可写 data_config。

## 能力与可写字段限制

- 不接受 `count_all`、`series`、顶层 `sort`、`group_by[].sort` 或内部快照字段；底层固定计数由服务端处理，无需先读再回传。
- 文本、日期、数字字段都可下拉或平铺。日期／数字范围组件或多字段映射的切片器不支持更新数据配置，但可改名称、位置；多数据源创建与更新按 `多数据源配置`（`dashboard-multi-source.md`） 的适用条件执行。BaseApp 不支持 `type=slicer`。

## 返回结构

+dashboard-block-get 和创建、更新响应都返回服务端当前配置，无筛选时省略 filter。范围模式或展示配置不全时可能只返回数据源配置（不代表可更新）；CLI 不补展示默认值。

## 输入文件与校验选项

--no-validate 跳过本地语义校验和默认值处理，原样交服务端校验；JSON 仍须是合法对象。`--data-config @file.json` 与内联 JSON 规则相同；dry-run 与执行用同一份解析后的配置。

### 源文件 `references/dashboard-sort.md`

# Dashboard 公共排序

| 排序对象 | 写入位置 | 倒序含义 |
|---|---|---|
| 类别 Category 字段值 | `group_by[0].sort={type:"group",order:"desc"}` | C → B → A |
| 分组系列 Product 字段值 | `group_by[1].sort={type:"group",order:"desc"}` | R → Q → P（字段含 P/Q/R 时），不按 Amount 排名 |
| 对应分组的记录出现顺序 | `group_by[i].sort={type:"view",order:"asc"|"desc"}` | 保留／反转来源顺序 |
| 类别的指标汇总值 | 顶层 `sort={type:"value",by:{...},order:"desc"}` | 金额从大到小 |

指标排序适用于普通图表和排行榜。单表、单类别、单指标可用 `by:{type:"field",field_name:"Amount",rollup:"SUM"}`，计数用 `by:{type:"count"}`；只有这两种唯一系列场景可省略 by。单表多指标或分组聚合不支持指标排行，仍可按字段值／记录顺序排列。多源 value 排序必须用 `by:{type:"source",source_id:"<最新Get返回值>"}`；来源 ID 不按位置拼接，汇总展示不改变此要求。

## 创建

```json
{"table_name":"Orders","group_by":[{"field_name":"Category"}],"series":[{"field_name":"Amount","rollup":"SUM"}],"sort":{"type":"value","by":{"type":"field","field_name":"Amount","rollup":"SUM"},"order":"desc"},"limit_size":10}
```

## 更新并保留其他配置

```bash
patch=$(lark-cli base +dashboard-block-get --base-token "$BASE" --dashboard-id "$DASHBOARD" --block-id "$BLOCK" --as user --json --jq '
  .data.block.data_config.group_by
  | if length == 2 and .[1].field_name == "Product" then .
    else error("先确认 Category/Product 分组") end
  | .[1].sort = {type:"group",order:"desc"}
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
[ -n "$patch" ] &&
lark-cli base +dashboard-block-update --base-token "$BASE" --dashboard-id "$DASHBOARD" --block-id "$BLOCK" --data-config "$patch" --as user --json
```

## 排序验收用例

回读确认排序归属、方向、来源和未改分组保持一致。专项验证再看面板依据、正／倒序及图表实际顺序；dry-run、保存成功或 Top 1 成员正确不能证明显示顺序，不自行重排 Get-data 结果。

### 源文件 `references/dashboard-style.md`

# Dashboard 自定义样式

通过现有 `--data-config` 提交 `viewModel`（对象）、仅组合图使用的 `overrideViewModel`（对象），不使用 `--style` 或 `data_config.style`。字段结构与 Web 一致，服务端按组件和公开白名单校验；不要直接提交整个 Web Snapshot。

## 配置入口与组件适用范围

| 能力 | 原生配置入口 |
|---|---|
| 主题配色、单色、默认字体颜色 | `viewModel.rules.theme.colorTheme/singleColorTheme/fontColor`；整体字体改色须同时提交下文的组件字体规则 |
| 组件标题文字 | 创建或更新的 `--name` |
| 图表组件标题颜色、加粗、不透明度 | `name_style.color/bold/opacity`，图表透明度取 0–1，写入 Dashboard 组件元数据 |
| 背景颜色、不透明度、模糊度、字体 | `viewModel.rules.plotArea.background/backgroundOpacity/backgroundBlur/font` |
| 图例显隐、定位、背景和字体 | `viewModel.rules.legend.legend`；Web 图例文字颜色用 `legend.colorVisualMap.discreteLegendSpec.labelStyle.color`，主题覆盖在 `theme.override.legends.discreteLegend` |
| 全系列颜色、透明度、线宽、标记大小和形状 | `viewModel.rules.series.all`，使用 `fill/fillOpacity/strokeWidth/size/shape` 等 Web 字段 |
| 数据标签显隐、内容、字体、位置、格式 | `viewModel.rules.series.allDataLabel`；内容用 `detail.keys`，格式用 `formatConfig.formatCode` |
| 坐标轴标题、刻度、范围、标签格式和网格线 | `viewModel.rules.xyAxes.detail.index0/value0/value1`，仅适用有对应坐标轴的组件 |
| 按已保存系列配置 mark 和标签 | `viewModel.rules.series.rules[系列 key].spec/dataLabel` |
| 同大类子形态 | `viewModel.chartKind`，见[下节](#同大类子形态切换) |
| 组合图分类形态与系列值轴 | `overrideViewModel.cartesian.combo.baseType/detail`、`seriesYAxis`，仅适用组合图 |
| 指标卡格式、描述和专用字号 | `viewModel.rules.statistics.formatInfo/description/customFontSizes` |
| 进度形状、颜色和格式 | `viewModel.rules.progress`、`viewModel.rules.formatInfo`，取值与示例见`进度图协议`（`dashboard-progress.md`） |

饼图、雷达图、面积图、漏斗图、词云、排行榜、NPS、倒计时和透视表的专用规则不得塞给其他类型。支持 Web 子形态不等于新增通用 `stack/subtype/axis/palette` 字段，不按常见图表库字段名猜协议。切片器单／多选属于业务配置：单源用 `selectMode`，多源用 `multi_source.selectMode`，不是原生样式字段。

## 同大类子形态切换

`type` 是创建时的组件大类；已有组件切换子形态时，在 `+dashboard-block-update --data-config` 中提交 Web 原生数值 `viewModel.chartKind`（服务端拒绝跨大类值），不传 `--type`，不删除重建。折线平滑还对应 `viewModel.rules.series.all.interpolate:"monotone"`，不是顶层 `smooth` 或 `series[].smooth`。下表为可直接使用的补丁：

| 当前大类 | 目标子形态 | `--data-config` |
|---|---|---|
| `bar` | 百分比堆积条形图 | `{"viewModel":{"chartKind":1116418}}` |
| `line` | 普通直线 | `{"viewModel":{"chartKind":1061124,"rules":{"series":{"all":{"interpolate":"linear"}}}}}` |
| `line` | 平滑折线 | `{"viewModel":{"chartKind":1069828,"rules":{"series":{"all":{"interpolate":"monotone"}}}}}` |
| `area` | 普通面积图 | `{"viewModel":{"chartKind":1052936,"rules":{"series":{"all":{"interpolate":"linear"}}}}}` |
| `area` | 平滑面积图 | `{"viewModel":{"chartKind":1069832,"rules":{"series":{"all":{"interpolate":"monotone"}}}}}` |
| `area` | 平滑堆积面积图 | `{"viewModel":{"chartKind":1070344,"rules":{"series":{"all":{"interpolate":"monotone"}}}}}` |
| `radar` | 普通雷达图 | `{"viewModel":{"chartKind":1441793}}` |
| `radar` | 面积雷达图 | `{"viewModel":{"chartKind":1441796}}` |

服务端切换 `chartKind` 时同步目标子形态的默认系列规则（如平滑插值、雷达面积填充），保留配色和标签等无关样式。`interpolate` 只改变插值，不代替决定堆积、百分比或填充模式的 `chartKind`。其他子形态必须使用已确认的 Web 数值，不枚举猜测整数，也不提交字符串类型名。

```bash
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --block-id '<LINE_BLOCK_ID>' \
  --data-config '{"viewModel":{"chartKind":1069828,"rules":{"series":{"all":{"interpolate":"monotone"}}}}}'
```

## 创建与更新规则

创建时把样式节点与该组件的数据配置放在同一个 `data_config`。更新可只传样式补丁；纯样式更新不回传整份 `data_config`，避免误改指标、筛选及分组。原生节点逐叶合并：未传项保持原值，数组替换，`null` 清除公开覆盖，空对象不清空。`name_style` 按叶子合并，省略保留，叶子 `null` 清除覆盖。根 `viewModel`、`overrideViewModel`、`viewModel.rules` 不能整体清空，也不要清空数据来源或包含数据状态的 `progress/statistics` 整个节点。旧数据协议的合并语义不变。

- 指标卡旧 `number_format` 与原生 `viewModel.rules.statistics.formatInfo` 不能混用。
- 公共范围为主题、绘图区、图例、标签、系列、坐标轴及组件专用样式子集；不支持 Tooltip、Annotation。
- Get 只返回已保存的公开样式覆盖，省略默认 seed 和内部状态，不是主题合成后的完整有效样式。
- `+dashboard-block-get` 对单源和多源组件都可返回 `series_descriptors`（含单源组合图按分组选项拆分的系列），无需额外参数，不要为此先改成多源，也不按数据源数量推断能否查询。每项的 Web 稳定系列 `key` 和可配置的 `storage_paths` 是定向修改的依据。以本次响应为准：字段缺失、为空或不含目标系列，不代表目标不存在或修改成功。查询只读；数据源、指标或分组变化后重新 Get，不沿用旧 key。

## 可复制模板

### 组件标题与背景

标题文字用 `--name`，标题样式用 `name_style`，组件背景用 `viewModel.rules.plotArea`，三者可在一次更新中提交；不是 `viewModel.title` 或 `overrideViewModel.background`：

```bash
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' --block-id '<BLOCK_ID>' \
  --name '2026 年月销售额' \
  --data-config '{"name_style":{"color":"#1D4ED8","bold":true,"opacity":1},"viewModel":{"rules":{"plotArea":{"background":"#EAF3FF","backgroundOpacity":0.85,"backgroundBlur":0}}}}'
```

### 背景不透明度与模糊度的单位

```bash
lark-cli base +dashboard-block-update --as user \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' --block-id '<BLOCK_ID>' \
  --data-config '{"viewModel":{"rules":{"plotArea":{"backgroundOpacity":0.9,"backgroundBlur":0.2}}}}'
```

### 图例与数值标签

柱、条、折线、面积和组合图的图例显隐用 `viewModel.rules.legend.legend.visible`（双层 `legend`），全系列数值标签用 `viewModel.rules.series.allDataLabel.visible`。两个开关相互独立，`true` 开启、`false` 关闭；只改用户点名的开关。创建时把同样的 `viewModel` 与图表数据配置一起放入 `--data-config`。

仅开启图例的 `--data-config`：

```json
{"viewModel":{"rules":{"legend":{"legend":{"visible":true}}}}}
```

```bash
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' --block-id '<BLOCK_ID>' \
  --data-config '{"viewModel":{"rules":{"legend":{"legend":{"visible":true}},"series":{"allDataLabel":{"visible":true,"detail":{"keys":["value"]}}}}}}'
```

同时隐藏图例和数值标签的 `--data-config`：

```json
{"viewModel":{"rules":{"legend":{"legend":{"visible":false}},"series":{"allDataLabel":{"visible":false}}}}}
```

不要使用单层 `rules.legend.visible`、`legend.show/isShow/enabled`、顶层 `showLegend/showDataLabel` 或 `series[].label`。缺省字段、`legend:{}` 或 `legend:null` 都不等于关闭：空对象不清空，`null` 清除覆盖后也不能断言已隐藏。

响应缺少目标路径及布尔值、结果未知或用户明确要求时再 Get。已知路径被拒绝时，核对组件适用类型和具体错误，不循环枚举字段名或靠 `--no-validate` 试探。以上补丁不改指标、维度、组合图形态或系列配色；其他图表的专用标签用各自规则，不套用 XY 标签节点。

### 组件字体颜色与字号

“组件字体”指图表内容文字，不是 Dashboard 组件标题，也不是折线／柱／扇区等图形配色。先按下表识别组件类型再构造补丁；不能只写 `theme.fontColor`，也不能把所有组件的专用节点拼成一个通用补丁。

##### 普通图表的基础映射

| 作用位置 | 颜色字段 | 字号字段 |
|---|---|---|
| 组件字体面板（下文简称 C／S） | C：`theme.fontColor` 与 `plotArea.font.color` | S：`plotArea.font.fontSize`；不存在 `theme.fontSize` |
| 图例文字（L） | `legend.colorVisualMap.discreteLegendSpec.labelStyle.color` | 同一 `labelStyle.fontSize` |
| XY 全系列数值标签（D） | `series.allDataLabel.color` | `series.allDataLabel.fontSize` |
| 坐标轴刻度文字（A） | `xyAxes.detail.<axis>.label.labelColor` | `xyAxes.detail.<axis>.label.labelFontSize` |
| 坐标轴标题文字（A） | `xyAxes.detail.<axis>.title.titleColor` | `xyAxes.detail.<axis>.title.titleFontSize` |

##### 各组件的适用字段与边界

| 组件类型 | 修改组件字体颜色 | 修改组件字号 |
|---|---|---|
| `column/bar/line/area/scatter/combo` | C + L + D + A；已有系列标签独立覆盖按下文处理 | S + L + D + A；已有系列标签独立覆盖按下文处理 |
| `radar` | C + L + D + 实际角度轴／半径轴的 A | S + L + D + 实际轴的 A；不能提交 `value1` |
| `pie/ring` | C + L + `pie.allDataLabel.color` | S + L + `pie.allDataLabel.fontSize`；不要塞入 `xyAxes` |
| `funnel` | C + L + `funnel.seriesRules.baseSeries` 下的 `mainDataLabel.color`、`transformDataLabel.color`、`totalTransformRateMark.color` | S + L + 同三个节点的 `fontSize`；固定 `baseSeries`，不猜 XY 系列 key |
| `statistics` | `theme.fontColor`（指标卡正文颜色）；不必套普通图表 C／D／A | `statistics.customFontSizes.number/title/compareDesc/compareNumber` 依次对应主数值、内部描述、对比描述、对比数值，只更新用户要求的部分 |
| `ranking` | `theme.fontColor` 是正文渲染入口；`plotArea.font.color` 是通用面板值，可一同更新 | 当前 Web 无统一固定字号，公开 `ranking` 规则也无字号字段；仅写 S 不能宣称字号已变 |
| `nps` | `nps.font.color`，不是只写 C；保留 `opacity/blur` | 当前公开 `nps.font` 只有颜色／透明度／模糊度，无 `fontSize`，不承诺固定字号 |
| `progress` | `progress.percentFontColor/curFontColor/targetFontColor/rangeFontColor` 依次对应百分比、当前值、目标值、日期范围文字，按当前模式及用户要求选择 | 当前公开 `progress` 规则无固定字号字段；不猜 `progress.fontSize`，不用 `formatInfo.precision` 代替 |
| `countdown` | `countdown.text.color` 为数字文字，`countdown.desc.color` 为描述；`countdown.block.color` 是数字块背景，不是字体 | 数字与描述随布局自适应，当前公开规则无固定字号字段；不套 S |
| `wordCloud` | 无已确认的通用字体面板映射；`wordClouds.colorTheme` 是词语配色，仅在用户要求改词语配色时使用，不冒充普通文字样式 | 不承诺整体固定字号；`fillingInitialFontSize/fillingDeltaFontSize` 是填充词布局参数，不是所有词语的字号 |
| `pivotTable/slicer` | 公开样式未确认表格／筛选项正文统一改色的映射，不把 C 当作已支持的正文改色 | 未确认正文统一字号映射；仅保存 S 不能证明正文变化，报告能力缺口，不枚举字段 |
| `view/text/button/image/ai_chart` 等 | 不套原生图表字体规则，用各组件已公开的专属协议；缺少入口时说明不支持本项 | 同左，不因其他图表支持字号而扩展到这些组件 |

指标卡 `customFontSizes.title` 是内部文字层，不是 Dashboard 组件外部标题。恢复指标卡自适应字号时清除对应公开覆盖；改单个数值字号时不重写其他层。普通图表字体操作不提交 `name_style` 或 `plotArea.title`：Dashboard 标题样式单独用 `name_style`，服务端会拒绝多数图表的内部 `plotArea.title`。

##### 已有文字覆盖与保留规则

##### XY 示例：深灰色、14px，不动标题和折线颜色

```json
{"viewModel":{"rules":{"theme":{"fontColor":"#333333"},"plotArea":{"font":{"color":"#333333","fontSize":14}},"legend":{"colorVisualMap":{"discreteLegendSpec":{"labelStyle":{"color":"#333333","fontSize":14}}}},"series":{"allDataLabel":{"color":"#333333","fontSize":14}},"xyAxes":{"detail":{"index0":{"label":{"labelColor":"#333333","labelFontSize":14},"title":{"titleColor":"#333333","titleFontSize":14}},"value0":{"label":{"labelColor":"#333333","labelFontSize":14},"title":{"titleColor":"#333333","titleFontSize":14}}}}}}}
```

##### 非 XY 示例

```json
{"viewModel":{"rules":{"theme":{"fontColor":"#FF0000"},"plotArea":{"font":{"color":"#FF0000","fontSize":14}},"legend":{"colorVisualMap":{"discreteLegendSpec":{"labelStyle":{"color":"#FF0000","fontSize":14}}}},"pie":{"allDataLabel":{"color":"#FF0000","fontSize":14}}}}}
```

```json
{"viewModel":{"rules":{"theme":{"fontColor":"#FF0000"},"plotArea":{"font":{"color":"#FF0000","fontSize":14}},"legend":{"colorVisualMap":{"discreteLegendSpec":{"labelStyle":{"color":"#FF0000","fontSize":14}}}},"funnel":{"seriesRules":{"baseSeries":{"mainDataLabel":{"color":"#FF0000","fontSize":14},"transformDataLabel":{"color":"#FF0000","fontSize":14},"totalTransformRateMark":{"color":"#FF0000","fontSize":14}}}}}}}
```

```json
{"viewModel":{"rules":{"theme":{"fontColor":"#FF0000"},"statistics":{"customFontSizes":{"number":26}}}}}
```

```json
{"viewModel":{"rules":{"nps":{"font":{"color":"#FF0000"}}}}}
```

##### 执行与结果边界

目标属性被拒绝或响应不明确时停止并报告，不用加标题样式、改图形颜色或盲猜字段代替。

### 其他样式

```json
{"viewModel":{"rules":{"series":{"all":{"fill":"#3366FF","fillOpacity":0.8}}}}}
```

```bash
lark-cli base +dashboard-block-create \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --name '多表柱状图' --type column \
  --data-config '{"data_sources":[{"table_name":"销售表"},{"table_name":"成本表"}],"viewModel":{"rules":{"theme":{"colorTheme":["#3366FF","#34C759"]},"series":{"allDataLabel":{"visible":true,"detail":{"keys":["value"]}}}}}}'
```

```json
{"viewModel":{"rules":{"statistics":{"formatInfo":{"formatName":"percentage_rounded","precision":2}}}}}
```

组合图默认分类形态用 `{"overrideViewModel":{"cartesian":{"combo":{"baseType":"line"}}}}`。单源和多源组合图按系列调整 `combo.detail`、`seriesYAxis` 或 `series.rules` 前，先用普通 `+dashboard-block-get` 读取 `series_descriptors`，按返回的来源、指标或分组选项身份定位目标项，只按该项的 `storage_paths` 和 `key` 提交。需要改数据配置时先完成该更新再重新查询，不在一次请求中猜尚未生成的 key。

`overrideViewModel.cartesian.combo.detail` 是“稳定系列 key → 形态字符串”的映射，值仅支持 `"column" | "line" | "area" | "scatter"`（柱、线、面积、散点），例如 `{"<查询返回的系列key>":"line"}`；不能写成 `{"<系列key>":{"type":"line"}}`，也不用数字、`bar` 或数组。单项 `null` 只清除该系列的公开覆盖，不表示某种形态。不要与 `viewModel.rules.series.rules.<key>` 的样式对象结构混用。

```bash
lark-cli base +dashboard-block-update --as user \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' --block-id '<BLOCK_ID>' \
  --data-config '{"overrideViewModel":{"cartesian":{"combo":{"detail":{"<GET返回的销售额key>":"column","<GET返回的预算额key>":"line"}}}}}'

```

两项都显式配置，不依赖 `baseType` 推断销售额为柱；只要求改一个系列时只提交那个 key，保留其他覆盖和默认形态。响应缺少目标 `combo.detail.<key>`、结果未知或用户明确要求时再 Get。已知路径被拒绝或目标 key 未返回时报告具体阻塞，不枚举对象／数字等写法试探，不创建辅助表或切换数据源绕过。

2. 重新 Get，从 `series_descriptors` 逐一定位基础版、专业版、企业版；不得用旧分组的 key 或按来源拆分的系列冒充分组选项。
3. 按各项返回的可写路径分别设置 `line/column/line`，不改其他系列、数据源、名称和布局。
4. 响应缺少横轴、组合图分组字段／选项或三个系列形态，结果未知或用户明确要求时再独立 Get。

`source_id`、字段 ID、选项 ID 和显示名称都不能直接当系列 key，不得据此拼接 `dmk-*`，也不用数组下标。`series_descriptors` 缺失、为空、目标身份不明确或缺少所需可写路径时，停止定向写入，保留组件并报告具体缺失项；不靠 `--no-validate`、删图重建、复制源表、增加辅助字段、单源改多源或统一默认形态绕过。默认形态和全系列样式仍可设置，但不能据此声称指定系列已分别设置成功。

```bash
lark-cli base +dashboard-block-update \
  --base-token '<BASE_TOKEN>' --dashboard-id '<DASHBOARD_ID>' \
  --block-id '<BLOCK_ID>' \
  --data-config '{"viewModel":{"rules":{"progress":{"shape":"semiRing"},"formatInfo":{"precision":2,"percentPrecision":1}}}}'
```

## 使用限制

图表组件标题样式用 `name_style`，不是 `plotArea.title.spec`；`bold` 是布尔值，不是 `fontWeight`。既有视图组件协议按本文视图章节使用。Dashboard 不支持自定义组件外边框，不提交 `plotArea.border`；系列 `strokeWidth` 是图形描边，不是组件外边框。

`--no-validate` 仅跳过本地语义校验，不绕过服务端字段校验和权限检查。

### 源文件 `references/dashboard-view.md`

# 视图组件配置与读取

## 对象与入口

`+dashboard-block-create --type view` 创建明细、列表或时间安排。组件属 Dashboard，以 `base_token + dashboard_id + block_id` 管理。业务配置写 `data_config`；外层 `type:view` 是组件类型，`view_type` 是展示类型。

## 创建输入

| 键 | 规则 |
|---|---|
| `table_name` | 必填非空 |
| `view_type` | 必填非空；如 `grid`、`gantt`、`gallery` |
| `filter` | 可选；仪表盘 `conjunction + conditions[]` 对象协议，见 `Dashboard Block 配置`（`dashboard-chart-config.md`） |
| `group_by` | 可选数组；每项含非空 `field_name`，可含 `mode`、`sort:{type,order}` |
| `sort_by` | 可选数组；每项含非空 `field_name`、`order:asc/desc`；保序 |
| `visible_fields` | 可选字段名数组；保序 |

## 创建与更新的约束

- 创建/更新拒绝 `data_config` 顶层 `timebar`、`card`；值为 `{}`/`null` 也报参数错误。读取仍原样输出已有配置；独立数据表视图配置命令不受影响。
- 无需 `series`、`count_all`，拒绝图表指标配置。
- `filter` 沿用仪表盘校验：1～50 条条件，数组值最多 200 项；按真实字段类型填值，不转 `+view-set-filter` tuple 协议。
- `group_by` 将 `mode`、`sort.type/order` 转小写；`sort.type=group/view` 且无 `order` 时补 `asc`。
- CLI 不套用普通图表的两个分组维度上限，也不把数据表视图接口的类型限制或数量上限当作组件限制。
- 以下由服务端校验：`view_type` 支持范围，表和字段解析，展示类型与分组模式枚举，各配置对不同视图类型的适用性。

## 创建示例

### 表格视图

```json
{"table_name":"任务表","view_type":"grid","filter":{"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":"进行中"}]},
"group_by":[{"field_name":"状态","mode":"integrated","sort":{"type":"group","order":"asc"}}],"sort_by":[{"field_name":"截止时间","order":"asc"}],"visible_fields":["任务名称","状态","负责人","截止时间"]}
```
```bash
lark-cli base +dashboard-block-create --base-token BASE_TOKEN --dashboard-id DASHBOARD_ID \
  --name "进行中的任务" --type view --data-config @view.json
```
`--position '{"x":<x>,"y":<y>,"w":<w>,"h":<h>}'`（坐标按视觉规范的组件清单和尺寸表定）指定与 `data_config` 平级的布局属性。

### 甘特图

### 画册

## 更新

```bash
lark-cli base +dashboard-block-update --base-token BASE_TOKEN --dashboard-id DASHBOARD_ID \
  --block-id BLOCK_ID --data-config '{"sort_by":[{"field_name":"截止时间","order":"desc"}]}'
```
- CLI 解析 JSON 对象，检查 `timebar/card`、规范化分组；局部更新不套创建必填项。
- 保留空数组和 `filter:null`；服务端决定其清空、嵌套合并及换表/展示类型后的旧配置处理。
- 只提交待改的可写字段，不回传 GET 结果。旧 `timebar/card` 只核对，不带回，也不传 `null` 清除。

## 返回结构与配置读取

创建、更新响应在 `data.block` 返回。GET 的 `data.block.data_config` 返回 `tableId / viewId / viewType` 等引用；不得假定原样返回 `table_name / view_type / filter / sort_by` 等输入。

响应缺少最终配置、后续操作依赖服务端现状、结果未知或用户明确要求核验时，按引用 ID 读取对应的 `+view-get-filter/sort/group/visible-fields/timebar/card`。

## 读取视图组件数据

```bash
lark-cli base +dashboard-block-get --base-token BASE_TOKEN --dashboard-id DASHBOARD_ID --block-id BLOCK_ID
```
```json
{"tableId":"tbl_example","viewId":"vew_example","viewType":1}
```
`tableId`、`viewId` 必须来自目标组件，不用 `block_id` 或默认视图代替。存量响应中 `tableId` 若是只含一个 ID 的数组，取该值；`viewId` 若是数字，转成字符串。

```bash
lark-cli base +record-list --base-token BASE_TOKEN --table-id tbl_example --view-id vew_example \
  --format ndjson --output ./records.ndjson
```
- 使用组件的 `base_token`。默认省略 `--filter-json`、`--sort-json`、`--field-id`，继承筛选、排序、可见字段；接口还补时间轴、封面、分组所需字段。用户要求额外条件或字段时再显式传入，对应部分会覆盖视图配置。
- 返回视图内记录，不模拟页面布局、分组折叠、仪表盘全局筛选或点击联动。
- 按 stdout 摘要及 manifest 的 `has_more` 判完整性。需要全量且 `has_more=true` 时，用 manifest 的 `next_offset` 作下次 `--offset`，写入另一个 artifact。完整读取见 `Record 分页协议`（`record-read.md`）。
- 视图不存在或不可访问的报错不表示空数据，按 [视图读取失败恢复](#视图读取失败恢复) 处理。
`+dashboard-block-get-data` 只用于图表计算结果；视图组件走上述记录查询。

## 校验与透传选项

- `--no-validate` 跳过本地语义校验、规范化（含 `timebar/card` 检查），仍须合法 JSON 对象。透传不代表服务端支持，不得作为参数报错后的默认重试。
- 内联 JSON、`@file`、dry-run、执行共用同一解析结果。
- `--dry-run` 只验证请求，不证明服务端已部署。

## 视图读取失败恢复

引用缺失或表引用不唯一时，不能构造唯一记录请求；先核对组件详情，不猜数据源。视图不存在或不可访问时，报告读取失败并核对引用、权限；不得去掉 `--view-id` 退回整表，不得把失败当空数据。

### 源文件 `references/dashboard-visual-standards.md`

# Dashboard 视觉规范

## 适用范围与入口

**用户指令优先**：用户明确给出的坐标、行列数、尺寸、顺序具有最高权重；说明与尺寸硬表或默认阅读顺序的偏离，未指定部分仍按本文规划。禁止重叠和越界是任何场景都不能放宽的安全约束。

  - 图形类、饼环、表格类：盘面最底下是表格或透视表时，插在表格上方（并入表格上方最后一行，或占用表格原 `y` 单独成行、表格整体下移），不接在表格下面。
- **定点修改**：只改目标组件坐标，最终坐标以 `+dashboard-layout` 输出为准。
- **任何场景**都不重叠、不越界（`x+w ≤ 48`），布局改动都用 `+dashboard-layout` 提交，不逐个 `+dashboard-block-update --position` 或加 `--no-validate` 绕开。

**为什么每行必须拼满 48**：`+dashboard-layout` 每次提交都会调服务端兜底整理，把所有空位补满、把相邻组件拉宽，且不检查类型尺寸上限。规划时留的空位一定留不住（指标卡 12+12 右侧留空会被拉到 24~36 宽，图表 w=24 右侧留空会被拉到 48）。所以新建看板按下面的配方选列切分，让每一行在类型尺寸内正好拼满。

## 常见组合排版配方

| 组件组合 | 列切分 | 坐标 |
|---|---|---|
| 1 指标卡 + 1 图表 / 饼环 | 补一张同源指标卡，按下面「2 指标卡」一行排 | — |
| 2 指标卡 + 1 图表 | 左 16（卡叠放 7+7）+ 右 32 | 卡 (0,0,16,7)(0,7,16,7)；图 (16,0,32,14) |
| 3 指标卡 + 1 图表 | 左 16（卡叠放 7×3）+ 右 32 | 卡 (0,0,16,7)(0,7,16,7)(0,14,16,7)；图 (16,0,32,21) |
| 2 指标卡 + 1 饼环 | 左 24（卡叠放 9+9）+ 右 24 | 卡 (0,0,24,9)(0,9,24,9)；饼环 (24,0,24,18) |
| 1 指标卡 + 2 图表 | 左 16（卡 + 矮图）+ 右 32 高图 | 卡 (0,0,16,8)；矮图 (0,8,16,14)；高图 (16,0,32,22) |
| 2 指标卡 + 2 图表 | 左 16（卡 6+6 + 矮图）+ 右 32 高图 | 卡 (0,0,16,6)(0,6,16,6)；矮图 (0,12,16,12)；高图 (16,0,32,24) |
| 只有指标卡 | 2 张 24×2；3 张 16×3；4 张 12×4；5 张 16×3 + 24×2 两行；6 张 8×6 或 16×3 两行 | 4 张 (0,0,12,8)(12,0,12,8)(24,0,12,8)(36,0,12,8) |
| 3~4 指标卡 + 2 图表 | 左 12 卡叠放 + 右 36 两图叠放，同高 24 | 卡各 h=8（4 张各 h=6）；图 (12,0,36,12)(12,12,36,12)；含饼环时两栏都改 24 |
| N 指标卡 + 3 图表 | 首行卡等分 48；主图 32 + 右栏两矮图 16 | 主图 (0,8,32,24)；矮图 (32,8,16,12)(32,20,16,12) |
| N 指标卡 + 多图表 + 表格 | 同上，末行表格 48 | 表格 (0,32,48,16)；多 2 张图时中部下方加一行 24+24；多 1 张时与表格同排 32+16 |
| 只有 2 / 3 / 4 图表 | 2 张时补一张同源指标卡按「1 指标卡 + 2 图表」排；主图 32 + 矮图 16×2；左 32（14+14）+ 右 16（12+16） | 4 张 (0,0,32,14)(0,14,32,14)(32,0,16,12)(32,12,16,16) |
| 含漏斗 | 主图 36 + 右栏 12（饼环、漏斗叠放） | 主图 (0,y,36,24)；饼环 (36,y,12,12)；漏斗 (36,y+12,12,12) |

## 坐标体系

### 追加到底部：按实际底边累加

用 `+dashboard-block-list` 读完全部分页，在 CLI 48 列坐标中取 `bottom = max(y+h)`（空看板为 0），新行从 `y = bottom` 开始；不把 `y` 当像素、不乘 4，不混用原生 `api GET` 的 `position`。多行追加时每次从上一行最大 `y+h` 累加，不留安全间距，不用 `120`、`240` 这类与底边无关的大坐标避让。宽高按类型选，不因追加到底部就强制 `w=48`。CLI 提示坐标近似换算时，以 `+dashboard-layout` 返回的最终坐标核对重叠、越界和大空白。

## 布局选型

### 分栏适用条件

新建看板有图表且组件 ≥ 3 个（不计 `text`、`slicer`）时，至少有一个分栏区块；≥ 5 个时必须有。没有图表时指标卡排一行或 2×N，表格整行置底。

### 按组件清单选结构

7. 文本（仅用户要求时才建）h=3，只能是 `y=0,w=48` 的整盘标题，或紧贴所属区块正上方、与区块同宽的子标题；说明文字写在回复里。

## 组件尺寸

**尺寸硬表**：除[单组件例外](#硬约束)明确覆盖的宽度外，每个组件的 `w`、`h` 和宽高关系都必须满足（`⌊⌋` 向下取整）。

| 类别 | `--type` | 宽 w | 高 h | 宽高关系 |
|---|---|---|---|---|
| 点值类 | `statistics` | 8~24 | 6~12 | `h ≤ ⌊1.7w⌋`；不满宽 |
| 点值类 | `progress`、`countdown` | 8~24 | 8~16 | 同上；不作主图 |
| 饼环类 | `pie`、`ring` | 12~24（最多 36） | 12~18 | `w ≤ 2.5h`；最佳 `w:h` 约 1~1.5 |
| 图形类 | `column`、`line`、`area`、`combo`、`scatter` | 12~36 | 12~24 | `w ≤ 4h`，`h ≤ 3.5w` |
| 图形类 | `bar` | 12~36 | 16~24 | 同上 |
| 图形类 | `radar`、`wordCloud`、`nps` | 12~24 | 12~24 | 同上 |
| 图形类 | `funnel` | 8~18 | 12~24 | `w ≤ h` |
| 表格类 | `view`、`pivotTable` | 24~48 | 12~24 | 至少完整显示 2 行数据 |
| 表格类 | `ranking` | 12 或 16 | 12~24 | `w ≤ h`，至少完整显示 2 行 |
| 控件 | `slicer` | 12~48 | 3 | |
| 文本 | `text` | 48 或与所属区块同宽 | 3 | |

`--type` 区分大小写。表外类型按图形类处理。不为铺满把组件拉到超出上表；齐平时只调高或叠加指标卡、调整栏宽。

## 阅读顺序

```text
总标题 → 切片器 → 子标题 → 点值类 → 分析类（图形类、饼环类、排行榜） → 明细类（表格 / 透视表）
```

**按栏判断**：只比较同一栏的组件。同一栏里 A 的类别排在 B 前面时，必须 `A.y < B.y + B.h`；同类之间不限，不同栏之间不比较；满宽组件与每一栏都比较。所以顶部指标卡行在所有图表之上，满宽表格在所有图表之下；侧栏指标卡块只要求在本栏图表之上；子标题在本栏最上方且下面紧跟所属内容。

## 硬约束

在任何场景都满足：**禁止重叠**、**不越界**；用户未明确指定冲突尺寸／顺序的部分还要满足[尺寸硬表](#组件尺寸)和[阅读顺序](#阅读顺序)。新建场景再满足以下整盘约束：

- **每一行拼满 48**：从 `(0,0)` 起排，每条水平带（含最后一行）组件首尾相接，`x` 从 0 到 48，w 之和正好 48；分栏区块按栏分别拼满。拼不满就换配方或列切分，不留空、不靠拉宽凑满。
- **无空洞、垂直紧凑、底部齐平**：每列从 `y=0` 紧密堆叠，各栏底边对齐到 `Y_max = max(y+h)`。
- **面积校验**：`∑(w·h) = 48 × Y_max`，对不上就是有空洞或重叠。

## 分栏对齐算法与常用骨架

## 结构对照示例

示例坐标以组件 id 为键，`type`、`name` 仅供对照；提交 `+dashboard-layout --layout` 时每项只需 `block_id` 与 `x/y/w/h`（见 `全盘坐标协议`（`dashboard-layout.md`））。

反例：「4 指标卡 1×4 + 条形图、饼图各 24 + 满宽表格」几何合法，但组件 ≥ 5 却没有分栏区块，新建看板不能用。

```json
{
  "s1": {"x": 0, "y": 0, "w": 8, "h": 6, "type": "statistics"},
  "s2": {"x": 8, "y": 0, "w": 8, "h": 6, "type": "statistics"},
  "s3": {"x": 0, "y": 6, "w": 8, "h": 6, "type": "statistics"},
  "s4": {"x": 8, "y": 6, "w": 8, "h": 6, "type": "statistics"},
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "t1": {"x": 0, "y": 24, "w": 48, "h": 16, "type": "view"}
}
```

```json
{
  "k1": {"x": 0, "y": 0, "w": 12, "h": 8, "type": "statistics"},
  "k2": {"x": 12, "y": 0, "w": 12, "h": 8, "type": "statistics"},
  "k3": {"x": 24, "y": 0, "w": 12, "h": 8, "type": "statistics"},
  "k4": {"x": 36, "y": 0, "w": 12, "h": 8, "type": "statistics"},
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "rank": {"x": 32, "y": 32, "w": 16, "h": 18, "type": "ranking"}
}
```

## 布局自检流程

### 第一步：整体布局设计

### 第二步：几何调整

### 第三步：提交前自检

- **尺寸硬表**：逐个组件核对 `w`、`h` 和宽高关系。
- **每行拼满 48**：逐行列出 `x`、`w`，首个 `x=0`、首尾相接、末个 `x+w=48`（含最后一行）；再核对面积校验。

### 第四步：提交后自检

以 `+dashboard-layout` 返回的 `layout` 为准，重新核对本次操作适用的尺寸、阅读顺序和铺满规则，不用提交前的规划坐标代替。`tidied_block_ids` 可能包含因历史空洞被移动的未修改组件，非空本身不表示本次规划失败，也不得仅为恢复提交前坐标而重提。新建整盘、整盘重排或本次改动范围的最终坐标违反适用规则时，按配方重新规划再提交一次；第二次仍不合格就停止调整，说明具体偏差并将布局项标 `blocked`。

### 源文件 `references/field-button-binding.md`

# 表格按钮工作流绑定 Reference

## 按钮字段 JSON

```json
{ "type": "button", "name": "按钮", "button_config": { "title": "点击按钮" } }
```

## 工作流绑定命令

绑定 Workflow 时，使用 `+button-rule-bind`；读取绑定关系时，使用 `+button-rule-get`；解除绑定用 `+button-rule-unbind`。

### 源文件 `references/field-commands.md`

# 字段管理命令 Reference

## 目录

- [调用与边界](#调用与边界)；[字段查找与完整性](#字段查找与完整性)；[删除字段与主字段限制](#删除字段与主字段限制)
- [计算字段阅读确认](#计算字段阅读确认)；[创建字段](#base-field-create)；[更新字段](#base-field-update)
- [批量创建部分成功](#批量创建部分成功)；[更新结果异常](#更新结果异常)；[签字字段异常](#签字字段异常)

## 调用与边界

列、查、删字段使用 `+field-list/get/delete/search-options`；均依赖目标表权限。

## 字段查找与完整性

用 `+field-list --base-token <base_token> --table-id <table_id>` 读取 `data.fields` 和 `data.total`。逐页查找时使用兼容参数 `--offset`、`--limit`（上限 300）：

```bash
lark-cli base +field-list \
  --base-token "<base_token>" --table-id "<table_id>" --offset 0 --limit 200 \
  --jq '.data | {total, page_count: (.fields | length), fields: [.fields[] | {id, name, type}]}'
```

- 在返回数据中逐字比对字段名；不得把字段名或其他外部文本拼入 shell/JQ 表达式。
- 找齐目标即停止。仍缺失时，仅当 `page_count > 0` 且 `offset + page_count < total`，才以两者之和作为下一页 `--offset`。
- 遇到空页、offset 未增长或第二次出现同一 offset，停止、报告读取不完整且不重复请求；穷尽分页前不得判定字段不存在。
- 上述投影仅含身份和类型。查配置或选项时读取完整字段详情；`+field-list` 最多返回 50 个选项，完整值域用 `+field-search-options`。

### 计算字段按需读取

`+field-get` 返回字段定义；公式表达式是展示表达式，不含逐条记录的计算结果。用 `+record-list` 读取 Formula / Lookup 实际值；筛选、投影、限制和分页见`记录读取契约`（`record-read.md`）。
定义与实际值分别用于 `Formula / Lookup 按需核验`（`field-formula-lookup.md`）；定义不得替代计算结果。

## 删除字段与主字段限制

`+field-delete` 删除底层字段及已有值。主字段不可删除，服务端返回 `800080207`；不得反复删除主字段来修正初始 schema。

## 计算字段阅读确认

`+field-create` / `+field-update` 的 `type` 为 `formula` 或 `lookup` 时，先完成 `Scene 阅读前置`（`field-formula-lookup.md`），再传隐藏参数 `--i-have-read-guide`；传参不得代替阅读。
缺参时 CLI 拒绝并提示兼容入口 `Formula`（`lark-base-field-formula.md`） / `Lookup`（`lark-base-field-lookup.md`）。该确认不替代更新所需的 `--yes` 或完整定义。

## 创建字段：+field-create

### 参数与接口

| 参数 | 必填 | 值 |
|---|---|---|
| `--base-token` | 是 | `<token>` |
| `--table-id` | 是 | `<id_or_name>` |
| `--json` | 是 | 单个字段对象或字段对象非空数组 |

`POST /open-apis/base/v3/bases/:base_token/tables/:table_id/fields`

### JSON 值规范

- `--json` 顶层直接传单个对象或非空数组，不套 `fields`；每个对象至少含 `name`、`type`，且必须合法。
- 数组按序创建，首个失败即停止且不自动回滚。`created`、`failed`、`not_attempted` 分别表示已创建、失败、未执行项；`hint` 给出修正提示。部分成功按[批量创建恢复](#批量创建部分成功)处理。
- 所有类型均可传纯文本或 Markdown 链接 `description`。要求默认值时传对应 CellValue `default_value`；`datetime` / `user` 动态填充用 `$slot`。完整规则见 `field-config.md`。
- `select`：`multiple` 控制多选；`options` 与 `dynamic_options_source` 分别定义静态和动态来源，二选一且不得同传；JSON、默认值和限制见`选项配置协议`（`field-options.md`）。
- `link`：必传 `link_table`；可传 `bidirectional`、`bidirectional_link_field_name`。
- `formula`：必传 `expression`，见`表达式契约`（`field-formula-expression.md`）。
- `lookup`：必传 `from`、`select`、`where`，见`查找引用契约`（`field-lookup-config.md`）。
- 签字字段没有 `"type":"signature"`；用 `attachment` + `style.type:"signature"`，见`附件字段配置`（`field-config.md`）。接口拒绝该 style 时不得降为普通附件重试，按[签字字段异常](#签字字段异常)处理。

### 调用示例

```bash
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --json '{"name":"金额","type":"number","style":{"type":"currency","precision":2,"currency_code":"CNY"}}'
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" \
  --json '{"name":"状态","type":"select","multiple":false,"options":[{"name":"A","hue":"Blue","lightness":"Lighter"},{"name":"B","hue":"Green","lightness":"Light"},{"name":"C","hue":"Orange"},{"name":"D","hue":"Red"}]}'
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --json '{"name":"负责人","type":"user","multiple":false,"description":"参考[字段约定](https://example.com/field-spec)"}'
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --json '[{"name":"备注","type":"text"},{"name":"金额","type":"number","style":{"type":"currency","precision":2,"currency_code":"CNY"}}]'
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --as user --json '{"name":"关联客户","type":"link","link_table":"客户表","bidirectional":true,"bidirectional_link_field_name":"关联订单"}'
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --as user --i-have-read-guide --json '{"name":"日期状态","type":"formula","expression":"IF(AND([状态]!=\"已完成\",[日期]<TODAY()),\"是\",\"否\")"}'
lark-cli base +field-create --base-token "<base_token>" --table-id "<table_id>" --as user --i-have-read-guide \
  --json '{"name":"客户状态","type":"lookup","from":"客户表","select":"状态","where":{"logic":"and","conditions":[["客户名称","intersects",{"type":"field_ref","field":"关联客户"}]]}}'
```

### 返回重点

- 单对象成功返回 `field`、`created:true`；数组成功返回 `fields`、`total`、`created:true`。

## 更新字段：+field-update

更新一个已有字段。命令以 `PUT` 全量更新；改变类型或关键配置可能影响整列已有数据的解释、展示或可用性，必须传 `--yes`。
用 `--field-id` 定位字段；JSON 的 `name` 不得代替它。Formula / Lookup 同时遵守[计算字段阅读确认](#计算字段阅读确认)。

### 参数与接口

| 参数 | 必填 | 值 |
|---|---|---|
| `--base-token` | 是 | `<token>` |
| `--table-id` | 是 | `<id_or_name>` |
| `--field-id` | 是 | `<id_or_name>` |
| `--json` | 是 | 字段属性对象 |
| `--yes` | 是 | 确认高风险更新 |

`PUT /open-apis/base/v3/bases/:base_token/tables/:table_id/fields/:field_id`

当 `--json.type` 为 `auto_number` 时仍用该 v3 接口。更新规则会默认应用到已有编号；要求修改已有编号时直接执行 `+field-update`，不得添加额外开关或 JSON 参数触发重排。

### JSON 值规范

- 顶层必须直接传对象。`PUT` 是全量配置更新，不得只传片段；至少显式含 `name`、`type` 并补齐该类型关键配置。
- 更新主字段的类型或样式时，目标定义必须符合`主字段类型约束`（`field-config.md`）；整列为空或接受数据损失不能放宽支持范围。
- 所有类型均可传纯文本或 Markdown 链接 `description`。要求默认值时传对应 CellValue `default_value`；传 `null` 清空，省略表示不修改。完整规则见 `field-config.md`。
- `select` 选项形状、来源限制和存量值影响见`选项协议`（`field-options.md`）；`link` 类型与方向限制见`关联字段`（`field-config.md`）；`auto_number` 规则和既有编号重算见`自动编号`（`field-config.md`）。
- 更新签字字段（`attachment` + `style.type:"signature"`）时必须写回 `style`；漏传会按 `plain` 转成普通附件并丢失签字配置。
- 底层 `attachment -> signature` 会清空该列附件值；签字单元格无法通过 API 写回。误降级按[签字字段异常](#签字字段异常)处理。

### 调用示例

```bash
lark-cli base +field-update --base-token "<base_token>" --table-id "<table_id>" --field-id "<field_id>" \
  --json '{"name":"编号","type":"auto_number","style":{"rules":[{"type":"text","text":"TASK-"},{"type":"created_time","date_format":"yyyyMM"},{"type":"text","text":"-"},{"type":"incremental_number","length":4}]}}' --yes
```

### 返回重点

- 返回 `field`、`updated:true`，保存该字段供后续步骤使用。类型转换结果不明确、结果异常或用户明确要求核验时执行 `+field-get`。
- API 判定没有任何变更（no-op）时，命令如实返回该错误。响应类型不匹配或 no-op 按[更新结果异常](#更新结果异常)处理。

## 批量创建部分成功

数组创建在首个失败处停止且不回滚。保留 `created` 项；按 `hint` 修正 `failed` 项，再把它与 `not_attempted` 项按依赖顺序提交；不得重复创建已成功字段。

## 更新结果异常

- 响应 `field.type` 与提交的 `type` 不一致时，标记为待核验的类型不匹配；不得返回完成态或仅按任一类型推断成功。
- no-op 通常表示目标已是期望状态；不得机械重试同一份 `+field-update`。执行 `+field-get` 确认完整状态；发生类型转换时仍须回读并验证完成态，不得以 no-op 代替回读。

## 签字字段异常

- **创建被拒**：使用 `attachment` + `style.type:"signature"`。接口拒绝该 style 时，停止并报告当前环境尚未支持；不得删除 `style` 重试，否则会创建普通附件字段。
- **更新误降级**：漏传 `style` 会按 `plain` 转成普通附件并丢失签字配置。不得再 `PUT` 回 `signature` 自动恢复，因为转换会清空该列附件值。
  不得“新建字段 + 迁移”，因为签字单元格无法通过 API 写回。误降级后停止后续写操作、报告数据风险；恢复方案必须单独验证后再执行。

### 源文件 `references/field-config.md`

# 字段定义 JSON 契约

## 目录

## 适用范围

适用命令：`lark-cli base +field-create`、`lark-cli base +field-update`；用 `--json` 写字段。

## 通用 JSON 规则（必须遵守）

- 字段对象写 `type`、`name`、类型特有字段。所有类型可写 `description`（纯文本或 Markdown 链接）。
- `default_value` 直接传对应 CellValue；仅 `text`、`number`、静态 `select`、`datetime`、`user` 支持。传 `null` 清空；省略则创建时不设置、更新时不修改。
- 禁用旧结构：`field_name`、`property`、`ui_type`、数字枚举 `type`。

## 创建与更新语义

## 字段类型转换

下表不保证任意存量数据保留；目标类型接口限制仍优先。

| 目标 | 已列出的源/转换 | 结果 |
|---|---|---|
| `text` | `number`、`select`、`datetime`、`created_at`、`updated_at`、`location`、`auto_number`、`checkbox` | 留字符串，丢失原类型语义和结构；`location` 仅留 `full_address` |
| `number` | `text`、`number`、`datetime`、`created_at`、`updated_at`、`checkbox` | 留可解析数字；不可解析值变空；丢失文本格式 |
| `datetime` | `text`、`number`、`datetime`、`created_at`、`updated_at` | 留可解析时间字符串和时间戳；不可解析值变空；丢失文本格式 |
| `select` | `text -> select`、`number -> select`、`single select -> multi select` | 仅完全匹配目标选项名的值转成选项；未匹配值丢失 |
| 单值 `select` / `user` / `group_chat` | 对应多值字段改为单值 | 仅留第一个选项、人员或群；顶层 `type` 不变也会丢值 |

- `created_at`、`created_by`、`updated_at`、`updated_by`、`formula`、`lookup` 由系统或计算逻辑生成；转换会改变生成行为，且受目标类型限制。
- `link` 限制见[关联字段](#link-字段)；动态选项来源限制见`选项协议`（`field-options.md`）。可创建不等于可原地转换；help/dry-run 仅验证本地调用形状，不验证平台能力。
- 以下转换未保证支持或保值：其他类型转入 `checkbox`、`user`、`group_chat`、`attachment`、`location`；静态/动态选项来源切换；其他未列出的转换。来源切换先服从选项协议。

## 字段类型速查

所有类型最小必填 `type`、`name`；下表列额外必填和类型特有可选字段。

| 类型 | 额外必填 | 可选 |
|---|---|---|
| `text` | — | `style.type` `default_value` |
| `number` | — | `style` `default_value` |
| `select` | — | 见下文 |
| `datetime` | — | `style.format` `default_value` |
| `created_at` / `updated_at` | — | `style.format` |
| `user` / `group_chat` | — | `multiple`；仅 `user` 支持 `default_value` |
| `created_by` / `updated_by` | — | — |
| `link` | `link_table` | `bidirectional` `bidirectional_link_field_name` |
| `formula` | `expression` | — |
| `lookup` | `from` `select` `where` | `aggregate` |
| `auto_number` | — | `style.rules` |
| `attachment` | — | `style.type`（`plain` / `signature`） |
| `location` / `checkbox` | — | — |
| `button` | `button_config.title` | — |

`select` 配置为 `multiple` + `options` + 静态 `default_value`，或 `multiple` + `dynamic_options_source`；读`选项配置与更新限制`（`field-options.md`）核对 JSON、默认值和更新限制。

## 各类型配置

### `text` 字段

`default_value` 为静态 Markdown 文本；`phone` 须为合法电话号码；`url` 传一个 Markdown 链接或裸 URL；`email` 须为合法邮箱，不得传 Markdown 链接或 `mailto:`。

### `number` 字段

货币、进度、评分均为 `number`。所有样式的 `default_value` 均为静态 JSON number；精度、货币、进度、评分配置均放入 `style`，不得写顶层 `precision` 或混传不同样式字段。

#### `plain`

#### `currency`

`precision` 取 `0..4`、默认 `2`；`currency_code` 必填，如 `CNY`、`USD`、`EUR`。

#### `progress`

`percentage` 默认 `true`；`color` 必填，枚举：`Blue`、`Purple`、`DarkGreen`、`Green`、`Cyan`、`Orange`、`Red`、`Gray`、`WhiteToBlueGradient`、`WhiteToPurpleGradient`、`WhiteToOrangeGradient`、`GreenToRedGradient`、`RedToGreenGradient`、`BlueToPinkGradient`、`PinkToBlueGradient`、`SpectralGradient`。

#### `rating`

- `icon` 默认 `star`；枚举：`star`、`heart`、`thumbsup`、`fire`、`smile`、`lightning`、`flower`、`number`。
- `min` 取 `0..1`，默认 `1`。
- `max` 默认 `5`；常见或已文档化范围 `1..10`，但 CLI 不强制上限 `10`；CLI 接受请求形状不证明平台支持该范围。

### `datetime` 字段

`style.format` 默认 `yyyy/MM/dd`；枚举：`yyyy/MM/dd`、`yyyy/MM/dd HH:mm`、`yyyy/MM/dd HH:mm Z`、`yyyy-MM-dd`、`yyyy-MM-dd HH:mm`、`yyyy-MM-dd HH:mm Z`、`MM-dd`、`MM/dd/yyyy`、`dd/MM/yyyy`。它仅控制前端显示，最多到分钟；底层值仍可保留秒级精度。

### `created_at / updated_at` 字段

系统创建/更新时间；记录写入时只读。`style.format` 默认值和枚举同 `datetime`。

<a id="36-user--group_chat"></a>

### `user / group_chat` 字段

`user.default_value` 为人员 CellValue 数组，元素用 `{"id":"ou_xxx"}` 或 `{"$slot":"current_user"}`；不得猜用户 ID。`group_chat` 不支持默认值。

`{"type":"user","name":"负责人","multiple":true,"default_value":[{"$slot":"current_user"},{"id":"ou_xxx"}]}`

### `created_by / updated_by` 字段

### `link` 字段

- `link_table` 必填；不支持 `multiple`。关联数量由 link CellValue 的记录 ID 对象数组表达，见`关联单元格`（`record-cell-values.md`）；单元格表示当前记录关联到的对侧表记录集合。
- `bidirectional` 默认 `false`；为 `true` 时在被关联表自动创建反向字段；任一侧关系变化同步另一侧对应记录。
- 未指定名称时，`name` 和仅双向使用的 `bidirectional_link_field_name` 写成 `关联<表名>`，不得与任何表同名；同名会使公式 `[名称].[字段]` 按表名解析并取整张表，而非关联记录。
- 关联字段筛选是 Base 前端的 UI-only 属性；OpenAPI 不支持，CLI 无法读取、创建、更新；不得因接口返回缺失判定未配置。

更新限制：`link` 不得与其他类型互转；现有 `link.bidirectional` 不得修改。

### `formula` 字段

`expression` 必填。先完成`计算决策`（`field-formula-lookup.md`），再按`表达式`（`field-formula-expression.md`）和`函数`（`field-formula-functions.md`）构造；初始字段数组与单独创建使用同一入口。

### `lookup` 字段

`from`、`select`、`where` 必填。`aggregate` 默认 `raw_value`（不聚合，返回 `select` 原始值）；枚举 `raw_value`、`sum`、`average`、`counta`、`unique_counta`、`max`、`min`、`unique`。

### `auto_number` 字段

更新时必须显式提交目标 `style.rules`；`+field-update` 会把新规则重新用于已有编号，无需额外参数，不得添加底层实现参数。

`style.rules` 是 `1..9` 条规则：`text` 含 `text`；`incremental_number` 含 `length`（`1..9`）；`created_time` 含 `date_format`，枚举 `yyyyMMdd`、`yyyyMM`、`yyMM`、`MMdd`、`yyyy`、`MM`、`dd`。

### `attachment` 字段

签字单元格只读：写入、替换、清空均无效，签名只能由用户在飞书客户端完成，或经表单提交（`+form-submit` 的 `attachments` 上传用户提供的 PNG 签名，见 `签字题提交`（`form-fill.md`））。不得放入记录写入或调用 `+record-upload-attachment` / `+record-remove-attachment`。
这些操作返回成功，但字段进入 `ignored_fields`，`reason` 为 `SIGNATURE_READONLY`，不得视为写入成功。上传先传媒体再被追加接口忽略，媒体不自动回滚。读取、下载同普通附件。

### `location` 字段

写入必须用 `{lng,lat}`。读回含 `full_address`；筛选和 `location -> text` 转换按 `full_address` 字符串处理；仅公式能访问坐标。

### `checkbox` 字段

## 字段支持与限制

### 主字段类型

主字段即索引列。新建表的 `--fields` 首项，以及已有主字段转换后的目标定义，只允许下表中的类型与样式；不能仅按顶层 `type` 判断。

| 展示类型 | 字段定义 |
|---|---|
| 文本、超链接、条码、电话号码、Email | `type:"text"`；`style.type` 分别为 `plain`、`url`、`barcode`、`phone`、`email`，省略样式默认为 `plain` |
| 日期 | `type:"datetime"` |
| 单选、多选 | `type:"select"`；`multiple` 分别为 `false`、`true` |
| 数字、进度、货币 | `type:"number"`；`style.type` 分别为 `plain`、`progress`、`currency`，省略样式默认为 `plain` |
| 人员 | `type:"user"`；单／多人按业务选型 |
| 公式 | `type:"formula"`；必带 `expression`，不带 `style` |
| 自动编号 | `type:"auto_number"` |
| 地理位置 | `type:"location"` |

评分（`number` + `style.type:"rating"`）、附件、复选框、关联、查找引用、群聊、按钮和系统时间／人员字段不在主字段支持范围。业务需要这些字段时保留原类型作为普通字段，另选符合记录语义的主字段；用户明确指定了不支持的主字段时，说明限制并确认替代方案，不擅自降为文本。

### 暂不支持字段

Object（对象字段）、Stage（流程字段）暂不受 CLI 支持；显示为 `not_support` 并受保护：不得修改、读取内容。

## 易错点

`select` 仅有一个类型；不得写 `single_select` / `multi_select`，用 `multiple` 控制单/多选。

### 源文件 `references/field-contact-enrichment.md`

# 通讯录补全关系 Reference

## 能力与来源限制

从人员字段生成只读通讯录派生列，普通 `+field-create` 不能建立此关系。`source_field` 可传字段 ID 或名称，来源必须是现有的单值 `user`（`multiple: false`）或 `created_by` 字段，不能是另一列 enrichment。

`info_type` 只支持 `department`、`direct_manager`、`employee_number`、`job_title`、`employee_type`、`work_email`。同一张表内，相同来源字段与 `info_type` 的组合只能创建一次。

## JSON 结构与示例

```jsonc
// 一个来源、一个补全项
{"enrichments":[{"source_field":"人员","info_type":"department"}]}
```

```jsonc
// 一个来源批量补全多项；source_field 也可以传 fld... ID
{"enrichments":[
  {"source_field":"fld_people","info_type":"direct_manager"},
  {"source_field":"fld_people","info_type":"work_email"}
]}
```

## 创建与查询命令

命令：+contact-field-enrichment-list / +contact-field-enrichment-create。

```bash
lark-cli base +contact-field-enrichment-create \
  --base-token "<base_token>" \
  --table-id "<table_id>" \
  --json '<上面的 JSON>' \
  --as user
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +contact-field-enrichment-list \
  --base-token "<base_token>" \
  --table-id "<table_id>" \
  --as user
```

## 接口

```
POST /open-apis/base/v3/bases/:base_token/tables/:table_id/contact_field_enrichments
```

```
GET /open-apis/base/v3/bases/:base_token/tables/:table_id/contact_field_enrichments
```

## 返回与技术限制

- 创建返回当前完整关系快照；关系包含来源 `source_field`、补全类型 `info_type` 及生成字段信息，异常信息由 `error_message` 表示。
- 生成列在 enrichment 关系存在期间由系统维护且只读；Record 或 CellValue 写入不能替代派生关系。
- 若返回 `error_message`，表示该关系已停止更新。
- 普通 `+field-update` 使用全量 PUT；仅提交 `type` 和 `name` 不能证明补全关系会被保留。

### 源文件 `references/field-extension.md`

# 字段插件配置与单元格生成 Reference

## 能力与适用范围

字段插件扩展基础字段能力：同行其他单元格更新时触发 LLM 推理，向已有目标字段生成内容；不创建或修改字段 schema。当前公开插件 ID 仅 `builtin_llm_completion`，支持文本、单选、多选、数字、日期目标字段，以 prompt 和字段引用生成内容；也可手动触发异步更新。

| 命令 | 动作 | scope/约束 |
|---|---|---|
| `+field-extension-get` | 读取当前可识别配置 | `base:field:read`，只读 |
| `+field-extension-update` | 安装、更新、清空目标字段自动生成配置 | `base:field:update`，高风险写，必须 `--yes` |
| `+field-extension-update-cells` | 对已配置插件字段发起手动异步更新任务 | `base:record:update`，高风险写，必须 `--yes` |

## 读取插件配置

```bash
lark-cli base +field-extension-get \
  --base-token "<base_token>" --table-id "<table_id>" \
  --field-id "<target_field_id>" --as user
```

## 安装、更新与清空配置

`+field-extension-update --json` 接收插件配置 envelope：

| 字段 | 类型 | 规则 |
|---|---|---|
| `extension_id` | string | 当前公开仅 `builtin_llm_completion` |
| `inputs` | object | 结构由 `extension_id` 决定，不得将一种插件的结构用于所有插件 |
| `inputs.prompt` | PromptSegment[] | `builtin_llm_completion` 的有序 prompt 片段 |
| `prompt[].type` | string | `text`、`field_ref` |
| `prompt[].text` | string | `type=text` 时必填 |
| `prompt[].field` | string | `type=field_ref` 时必填；传当前表字段 ID 或字段名 |

`field_ref` 只能引用当前表其他字段，不得引用目标字段、附件字段或其他不支持字段。

```bash
lark-cli base +field-extension-update \
  --base-token "<base_token>" --table-id "<table_id>" \
  --field-id "<target_field_id>" \
  --json '{"extension_id":"builtin_llm_completion","inputs":{"prompt":[{"type":"text","text":"请根据 "},{"type":"field_ref","field":"状态"},{"type":"text","text":" 输出一句简洁结论。"}]}}' \
  --as user --yes
```

```bash
lark-cli base +field-extension-update \
  --base-token "<base_token>" --table-id "<table_id>" \
  --field-id "<target_field_id>" --json '{}' --as user --yes
```

安装或更新后自动更新强制开启；没有单独关闭自动更新而仅保留手动生成的参数。该命令不返回 `input_schemas`。

## 读取与写配置的返回

- 配置可识别：`.extension_id` 为插件 ID，`.inputs` 为对应配置对象。
- 未配置、无法识别或存量配置无法转换：均可能为 `null`，仅凭该值无法区分原因。
- 读取所得 `field_ref.field` 通常是字段名；名称不可用时可能是字段 ID。

## 触发单元格更新

| 范围 | 参数与语义 |
|---|---|
| `--type column` | 可选 `--view-id`；更新该视图内目标字段单元格，未传时后端使用目标表首视图；不得传 `--record-id` |
| `--type row` | 必须传一个或多个 `--record-id`；仅更新指定记录的目标字段单元格；不得传 `--view-id` |

```bash
lark-cli base +field-extension-update-cells \
  --base-token "<base_token>" --table-id "<table_id>" \
  --field-id "<target_field_id>" --type column \
  --view-id "<view_id>" --as user --yes
```

```bash
lark-cli base +field-extension-update-cells \
  --base-token "<base_token>" --table-id "<table_id>" \
  --field-id "<target_field_id>" --type row \
  --record-id "<record_id_1>" --record-id "<record_id_2>" \
  --as user --yes
```

```json
{"task_id":"<task_id>"}
```

## 权限与适用限制

触发更新任务必须具备管理目标表或目标字段插件的权限，并满足上表 scope；目标字段类型必须属于上述支持范围。

### 源文件 `references/field-formula-expression.md`

# 公式表达式契约

## 目录

## 数据形状：标量与列表

| 语法 | 含义／类型 |
|---|---|
| `[Field]` | 当前行字段值；标量 |
| `[TableName].[Field]` | 目标表该列全部值；列表 |
| `[TableName]` | 整表；表引用，可作 `FILTER`／`COUNTIF` 范围。表名优先于同名字段；同名关联字段会解析为整表，使逐行聚合变成整表聚合 |

- 标量直接运算；列表先用 `SUM()`、`ARRAYJOIN(",")`、`FIRST()`／`LAST()`／`NTH()` 处理。
- `[LinkField].[TargetField]` 返回关联值列表；逐行聚合用 `COUNTA([LinkField])`、`[LinkField].[Field].SUM()`。与表同名时改名，或用 `[Table].FILTER(CurrentValue.[BackLink] = [Key]).[Field].SUM()`／`.[Field].COUNTA()`。
- 表级 `FILTER` 返回记录行；末尾投影字段再聚合，不能将未投影结果包在 `COUNTA(...)` 中。需要核验实际值时见`计算字段按需读取`（`field-commands.md`）。
- `FILTER` 结果列为多值字段（`multiple=true` 的 `select`、`link`）时产生二维数组，必须 `.LISTCOMBINE()`；单值列（`number`、`text`）可省略，添加也不报错：

```text
[Table].FILTER(CurrentValue.[Field] = [Value]).[Tags].LISTCOMBINE()
```

## 数据类型与类型转换

### 字段存储类型

| 类型 | 存储与操作 |
|---|---|
| `number` | 数学运算、比较；拼接时转字符串 |
| `text` | 字符串操作；数字内容可参与数学运算，否则报错 |
| `datetime` | 日期函数、与数字加减；`&` 转默认格式，控制输出先用 `TEXT` |
| `select`（`multiple=true`） | 列表；列表函数、`CONTAIN` |
| `link` | 关联记录；`[LinkField].[Field]` 返回列表 |
| `checkbox` | `TRUE`／`FALSE`；逻辑运算；与数字比较时自动转数字 |

### 隐式类型转换

| 场景 | 结果 |
|---|---|
| 数字 + 小数 | 小数 |
| 日期 ± 数字 | 日期，增减天数；整天用 `+`／`-`，时／分／秒用 `DURATION()` |
| 日期 - 日期 | 可含小数的经过天数；乘 24 得小时 |
| 布尔值与数字比较 | `TRUE=1`、`FALSE=0` |
| `&` | 两端转字符串 |

### 比较时的类型一致性

`>`、`>=`、`<`、`<=`、`=`、`!=` 两端必须同类型；否则显式转换：

| 比较／计算 | 处理 |
|---|---|
| `number` 与 `text` | 用 `VALUE()` 将文本转数字 |
| 日期与日期文本 | 按业务格式解析成同类型日期；只按日相等时统一日期格式；展示字符串不能比较日期先后 |
| `datetime` 按天相等 | 时间部分会使直接 `=` 不等；用 `TEXT([DateA], "YYYY/MM/DD") = TEXT([DateB], "YYYY/MM/DD")` |
| `select`、`user` | 与同类型值或文本比较 |
| `text` 数值聚合 | `SUM`／`AVERAGE`／`MIN`／`MAX` 前用 `VALUE()`；`FILTER` 结果用 `.MAP(VALUE(CurrentValue)).SUM()` |

### 计算类型与导出展示

区分三层证据：`+field-get` 字段及结果类型、表达式形状及元素类型、Record JSON 物理类型。NDJSON 可将 Formula、Lookup、日期导出为字符串；`physical_type=string|null` 或日期文本只说明导出格式，不能证明公式内 Lookup 是文本标量。

- 先得到标量再转换类型。禁止 `TEXT([日期], "YYYY-MM-DD") <= [日期Lookup]` 或用 `FIRST()` 任取多个日期。函数见`日期与列表函数`（`field-formula-functions.md`）；用户明确要求核验或结果异常时再核实际值。

### 条件公式中与结果类型兼容的空分支

数字结果的空分支必须兼容结果类型：

```text
IF([Condition], [NumericExpression], "")
IF([Condition], [NumericExpression], VALUE(""))
```

- `""`（或 `" "`）是已确认写法：数字与空值并存、两个分支都是文本时都可用。
- 需要保持数值结果类型时，`VALUE("")` 是候选写法；类型兼容性与空值结果以实际值为准，定义被接受不等于有效。
- `BLANK()`、`NULL`、`NaN()` 不在支持的函数清单中，不用来构造空值。按需核验及缺少代表数据的处理见 `Scene 按需核验`（`field-formula-lookup.md`）。

#### 空分支异常的定向修正

- 假分支实际返回 `0`、错误，或结果类型被解析为不符合目标的文本：检查保存的表达式与结果类型，在两候选间切换。
- 两分支均为 `null`：先查空分支和类型兼容性；条件、关联遍历、算术已验证时保留，只修正类型问题。

## 运算符

| 类别 | 运算符 | 规则 |
|---|---|---|
| 算术 | `+` `-` `*` `/` `%` | 加减乘除取模；`%` 等价于 `MOD()` |
| 比较 | `>` `>=` `<` `<=` `=` `!=` | 相等用 `=`，不用 `==`；不等用 `!=`，不用 `<>` |
| 逻辑 | `&&` `\|\|` | 与、或；也支持 `AND()`／`OR()` |
| 拼接 | `&` | 非文本转字符串；不用 `+` |

## CurrentValue

`CurrentValue` 是 `FILTER`／`MAP`／`COUNTIF`／`SUMIF` 的当前项，只能在其条件或映射参数内。

| 范围 | 当前项／访问 |
|---|---|
| 表 `[TableName]` | 行；`CurrentValue.[FieldName]` |
| 列 `[TableName].[Field]` | 字段值；`CurrentValue` |
| 多选 `[Tags]`（`select`，`multiple=true`） | 选项；`CurrentValue` |
| `LIST` 列表 | 元素；`CurrentValue` |

列／列表不能用 `CurrentValue.[FieldName]`；条件中的 `[FieldName]` 是公式行值，不是其属性。

## 函数调用约定

| 方式 | 格式 | 规则 |
|---|---|---|
| 函数式 | `FUNC(arg1, arg2)` | 适用于所有函数 |
| 链式 | `arg1.FUNC(arg2)` | 第一个参数移到 `.` 前 |

- 零参数函数 `NOW()`、`TODAY()`、`PI()`、`TRUE()`、`FALSE()` 不能链式调用。
- `SORTBY` 只能链式：`[Table].SORTBY([Table].[SortCol]).[OutputCol]`。排序列写原表列 `[TableName].[Field]`；`FILTER` 结果由引擎对齐记录行。
- `FILTER` 用链式：`[Table].FILTER(condition).[OutputCol]`。

### FILTER / SORTBY 的结果列规则

- 表范围返回表引用，链尾必须 `.[Field]`：`[Orders].FILTER(condition).SORTBY([Orders].[SortCol]).[Customer]`。
- 列／列表范围直接返回列表，无须结果列：`[Orders].[Amount].FILTER(CurrentValue > 100)`。
- 指定结果列后先 `.LISTCOMBINE()` 再链式聚合：`[Orders].FILTER(CurrentValue.[Amount] > 100).[Amount].LISTCOMBINE().SUM()`。

## 关联字段与跨表引用

- `FieldName: Link [target table: X, foreign key: Y]` 表示以字段 Y 为关联键连接目标表 X。
- `[LinkField].[TargetField]` 返回全部关联目标值；可继续 `[LinkA].[LinkB].[Field]`。
- 等价展开：多值关联用 `[TargetTableX].FILTER([LinkField].CONTAIN(CurrentValue.[Y])).[TargetField].LISTCOMBINE()`；单值关联用 `[TargetTableX].FILTER(CurrentValue.[Y] = [LinkField]).[TargetField].LISTCOMBINE()`。
- 目标字段为多值时必须 `.LISTCOMBINE()`；单值时可选。
- 关联列表可能为空；取单值用 `SUM`／`MAX`、`ARRAYJOIN` 或 `FIRST`／`LAST`／`NTH`。
- 跨表查询不在 `FILTER` 内嵌套 `FILTER`，优先用关联字段链式访问。

## 硬性约束

1. `FILTER`／`SUMIF`／`COUNTIF`／`MAP` 不得出现在彼此的条件或映射参数内。禁用 `[Table1].FILTER(CurrentValue.[Col] = [Table2].FILTER(...).[Col])`、`[Table].MAP([Table2].MAP(...))`；链式 `[Table].FILTER(cond1).[Col].FILTER(cond2)` 不算嵌套。
3. 表名、字段名与 `+table-get` 返回值逐字一致，不改名、不加空格。
4. 字符串用双引号 `"`；不支持单引号。
5. 不用 `LOOKUP`；统一改写为 `FILTER`。
6. 请求体必须含 `"type": "formula"`。

## 常见公式模式

### 模式 1～3 的匹配键

- 两端必须为单值。`link`／`DuplexLink`、多选 `select` 是列表；`=` 只匹配完全相同的列表。公式可保存且数字貌似合理，但多关联行会少计。

```text
错误：[Table].COUNTIF(CurrentValue.[LinkField] = [LinkField])
正确：[Table].COUNTIF(CurrentValue.[LinkField].CONTAIN([ScalarKey]))
```

`[ScalarKey]` 是当前行主字段文本、ID 或提取单值的辅助公式，不能用关联字段。也可按 `Scene 选定 Lookup`（`field-formula-lookup.md`），目标表计数后用 `lookup` 带回；详见 `Lookup 配置`（`field-lookup-config.md`）。

| 模式 | 公式／规则 |
|---|---|
| 1 跨表条件计数 | `[TargetTable].COUNTIF(CurrentValue.[MatchField] = [CurrentTableField])` |
| 2 跨表条件求和 | `[TargetTable].FILTER(CurrentValue.[MatchField] = [CurrentTableField]).[NumCol].LISTCOMBINE().SUM()`；仅涉及该列时用 `SUMIF([TargetTable].[NumCol], CurrentValue > 100)` |
| 3 跨表取值 | `[TargetTable].FILTER(CurrentValue.[MatchCol] = [CurrentTableField]).[ReturnCol]` |
| 5 条件文本拼接 | `IF([Condition], "prefix" & [Field] & "suffix", "default text")` |
| 6 日期差 | `DATEDIF([StartDate], [EndDate], "D") & " days"`；`DAYS([EndDate], [StartDate])`；直接相减得保留时间、可含小数的天数；`ROUND(([EndDate]-[StartDate])*24,2)`：同日 09:30 到 12:00 得 2.5 小时 |
| 7 列表元素映射 | `[MultiSelectField].MAP(CurrentValue & " tag")`；`SPLIT([TextField], ",").MAP(TRIM(CurrentValue))` |
| 8 跨表排序 | `[TargetTable].SORTBY([TargetTable].[SortCol],FALSE).[OutputCol]`；筛选后排序：`[TargetTable].FILTER(CurrentValue.[Field]=[Value]).SORTBY([TargetTable].[SortCol]).[OutputCol]`；第二参数 `TRUE` 为升序 |

`COUNTIF` 可用整表，无须列。`SUMIF` 范围必须是数值列；`CurrentValue` 是标量，不能访问 `.[OtherField]`。跨字段条件用表范围 `FILTER`。

#### 多字段匹配与取值

```text
[对方表].FILTER(CurrentValue.[字段A]=[字段A] && CurrentValue.[字段B]=[字段B]).[要带出的字段].FIRST()
[对方表].COUNTIF(CurrentValue.[字段A]=[字段A] && CurrentValue.[字段B]=[字段B])>0
```

### 模式 4：关联字段取值与聚合

```text
SUM([LinkField].[NumField])
[LinkField].[TextField].UNIQUE().ARRAYJOIN(",")
[订单].[金额].FIRST()
[OrderItems].[Product].[ProductName].UNIQUE().ARRAYJOIN(",")
```

## 字段 JSON 示例

外层结构见`字段 JSON`（`field-config.md`）。`expression` 是字符串，公式中的双引号进入 JSON 后转义为 `\"`；不得把表达式当 JSON 对象或数组提交。命令参数与更新语义见`字段命令`（`field-commands.md`）。

```json
{
  "type": "formula",
  "name": "Order Summary",
  "expression": "IF([Orders].COUNTIF(CurrentValue.[CustomerID] = [CustomerID]) >= 1, \"Sold \" & [Orders].COUNTIF(CurrentValue.[CustomerID] = [CustomerID]) & \" orders\", \"No sales records\")"
}
```

## 错误用法汇总

| # | 错误 → 恢复（原因） |
|---|---|
| 1 | `[Table].[Col].MAP([Table2].[Col], CurrentValue + 1)` → `[Table].[Col].MAP(CurrentValue + 1)`（`MAP` 无查找范围参数） |
| 2 | `condition.[Table].FILTER()` → `[Table].FILTER(condition).[ResultCol]`（范围在前；表范围投影列） |
| 3 | `SUMIF([Orders].[Amount], CurrentValue.[Owner]=[Owner])` → `[Orders].FILTER(CurrentValue.[Owner]=[Owner]).[Amount].LISTCOMBINE().SUM()`（列当前项是标量；跨字段用表范围） |
| 4 | `[Orders].FILTER(CurrentValue.[Amount]>100)` → `[Orders].FILTER(CurrentValue.[Amount]>100).[Customer]`（表范围投影列） |
| 5 | `[Table1].FILTER(CurrentValue.[ID]=[Table2].FILTER(...).[ID])` → `[Table1].FILTER(CurrentValue.[ID]=[Key]).[OutputCol]`（禁止互嵌；拆步骤或用关联字段） |
| 6 | `[Table].SORTBY([Table].[Col])` → `[Table].SORTBY([Table].[Col]).[OutputCol]`（末尾投影列） |
| 7 | `[Table].SORTBY([Col]).[OutputCol]` → `[Table].SORTBY([Table].[Col]).[OutputCol]`（排序列带表名） |
| 8 | `CONTAIN([Text],"value")` → `CONTAINTEXT([Text],"value")`（前者匹配列表／多选完整值；文本子串用后者） |
| 9 | `"Date: "&[Date]` → `"Date: "&TEXT([Date],"YYYY-MM-DD")`（直接拼接不报错但用默认格式） |
| 10 | `DAYS([StartDate],[EndDate])` → `DAYS([EndDate],[StartDate])`（第一参数是结束日；结束日较晚时前者为负、后者为正） |
| 11 | `TODAY.DAYS([Date])` → `TODAY().DAYS([Date])`（零参数函数带括号） |
| 12 | `[Table].[Col].FILTER(CurrentValue.[Col]>0)` → `[Table].[Col].FILTER(CurrentValue>0)`（列当前项是标量） |
| 13 | `[Table].FILTER(CurrentValue>100)` → `[Table].FILTER(CurrentValue.[Amount]>100).[Amount]`（表当前项是一行） |
| 14 | 顶层 `CurrentValue+1` → 放入 `MAP`／`FILTER` 等遍历函数（只能在遍历函数内使用） |

### 源文件 `references/field-formula-functions.md`

# 公式函数签名与返回类型

## 逻辑函数

|签名→返回类型|事实|
|---|---|
|`IF(condition, true_val, [false_val])`→分支类型|`condition=TRUE` 返回 `true_val`，否则返回 `false_val`；省略假分支返回 `false`，不是 `null`。|
|`IFS(cond1, val1, cond2, val2, ...)`→分支类型|返回首个 `TRUE` 条件对应值。|
|`SWITCH(expr, match1, result1, [match2, result2, ...], [default])`→分支类型|匹配 `expr` 并返回对应结果。|
|`IFERROR(expr, fallback)`→分支类型|报错时返回 `fallback`。|
|`IFBLANK(expr, fallback)`→分支类型|空时返回 `fallback`；空含 `NULL`、`""`、空列表。|
|`AND(cond1, cond2, ...)`/`OR(cond1, cond2, ...)`/`NOT(condition)`→布尔|全真/任一真/取反。|
|`ISBLANK(value)`→布尔|`NULL`、`""`、`[]` 为真；`0`、`FALSE` 为假。|
|`ISNULL(value)`→布尔|仅 `NULL` 为真；`""`、`[]`、`0`、`FALSE` 为假。|
|`ISERROR(expr)`/`ISNUMBER(value)`→布尔|报错/数字判定。|
|`CONTAIN(search_range, value, ...)`/`CONTAINSALL(search_range, value, ...)`/`CONTAINSONLY(search_range, value, ...)`→布尔|用于列表或多选字段（`select` 且 `multiple=true`）：含指定值/全部/仅含；`CONTAIN` 不匹配文本子串。|
|`TRUE()`/`FALSE()`→布尔|返回 `TRUE`/`FALSE`。|
|`RECORD_ID()`→文本|当前行记录 ID。|
|`RANDOMBETWEEN(min_int, max_int, [keep_updating])`→数字；`RANDOMITEM(list, [keep_updating])`→元素类型|范围内随机整数/随机列表元素。|

### 条件函数组合

`IFS` 参数必须按“条件、结果”成对出现。所有条件都未命中需返回空字符串时，在末尾加 `TRUE(), ""`，不得只加空字符串：

```text
IFS([Value] = 1, "low", [Value] = 2, "medium", [Value] = 3, "high", TRUE(), "")
```

## 数值函数

|签名→返回类型|事实|
|---|---|
|`SUM(val1, val2, ...)`→数字|多个值或列表求和。|
|`AVERAGE(val1, val2, ...)`/`MAX(val1, val2, ...)`/`MIN(val1, val2, ...)`/`MEDIAN(val1, val2, ...)`→数字|平均值/最大值/最小值/中位数。|
|`COUNTA(val1, val2, ...)`→数字|非空值数量。|
|`COUNTIF(data_range, condition)`→数字|统计匹配项。范围可为表（`CurrentValue` 是记录行，用 `CurrentValue.[Field]`）或列（`CurrentValue` 是标量）。|
|`SUMIF(data_range, condition)`→数字|匹配求和；范围必须是数值列；`CurrentValue` 是标量，不得以 `CurrentValue.[Field]` 访问其他字段。跨字段改用 `FILTER` 后 `SUM`。|
|`ROUND(number, digits)`→数字|四舍五入；`digits` 为 1/0/-1 分别表示一位小数/整数/十位。|
|`ROUNDUP(number, digits)`/`ROUNDDOWN(number, digits)`→数字|向远离零/向零舍入；`digits` 同 `ROUND`。|
|`FLOOR(number, [base])`/`CEILING(number, [base])`→数字|向下/向上取 `base` 最近倍数；`base` 默认 1。|
|`ABS(number)`/`INT(number)`→数字/整数|绝对值/截断为整数。|
|`MOD(dividend, divisor)`/`POWER(base, exponent)`/`QUOTIENT(dividend, divisor)`→数字|取模/乘方/整数除法。|
|`VALUE(text)`→数字；`ISODD(number)`→布尔|文本转数字 / 判断奇数。|
|`RANK(value, search_range, [ascending])`→数字|范围排名，默认降序。|
|`SEQUENCE(start, end, [step])`→列表|生成数列。|
|`PI()`→数字|圆周率常量。|
|`SIN/COS/TAN/ASIN/ACOS/ATAN/ATAN2/SINH/COSH/TANH/ASINH/ACOSH/ATANH`；`func(radians_or_value)`→数字|三角、双曲函数；角度用弧度。|

## 文本函数

|签名→返回类型|事实|
|---|---|
|`CONCATENATE(text1, text2, ...)`→文本|连接多个文本，支持列表。|
|`LEN(text)`→数字|字符数。|
|`LEFT(text, [count])`/`RIGHT(text, [count])`→文本|从左/右提取，默认 1 个字符。|
|`MID(text, start, count)`→文本|从中间提取。|
|`FIND(search_val, search_range, [start])`→数字|区分大小写查找子串位置；未找到返回 -1。|
|`REPLACE(text, start, count, new_text)`/`SUBSTITUTE(text, old_text, new_text, [occurrence])`→文本|按位置/内容替换；后者可指定第几次出现。|
|`UPPER(text)`/`LOWER(text)`→文本|转大写/小写。|
|`TRIM(text)`→文本|移除首尾空格。|
|`TEXT(value, format)`→文本|格式化；日期格式：`"YYYY-MM-DD"`、`"YYYY/MM/DD hh:mm:ss"`；数字格式：`"00"`、`"000.00"`。|
|`CONTAINTEXT(text, search_text)`→布尔|判断文本包含子串。|
|`SPLIT(text, delimiter)`→列表；`TODATE(value)`→日期|按分隔符拆分文本 / 日期字符串转日期。|
|`CHAR(number)`→文本|ASCII 码转字符。|
|`FORMAT(template, [val1, val2, ...])`→文本|模板格式化，用 `{1}`、`{2}` 等占位符。|
|`HYPERLINK(url, [display_text])`→超链接；`ENCODEURL(text)`→文本|创建超链接/URL 编码。|
|`REGEXMATCH(text, regex)`→布尔；`REGEXEXTRACT(text, regex)`→列表|判断匹配/提取首个匹配捕获组。|
|`REGEXEXTRACTALL(text, regex)`→二维列表；`REGEXREPLACE(text, regex, replacement)`→文本|提取全部匹配/正则替换。|

## 日期函数

|签名→返回类型|事实|
|---|---|
|`NOW()`/`TODAY()`→日期|当前日期时间/当天零点。|
|`DATE(year, month, day)`→日期|构造日期。|
|`YEAR(date)`/`MONTH(date)`/`DAY(date)`→数字|提取年/月/日。|
|`HOUR(date)`/`MINUTE(date)`/`SECOND(date)`→数字|提取时/分/秒。|
|`WEEKDAY(date, [type])` / `WEEKNUM(date, [type])`→数字|星期序号 / 周序号。|
|`DAYS(end_date, start_date)`→数字|结束减开始的日历日整数差；忽略时分秒，可为负；结束日期在前。|
|`DATEDIF(start_date, end_date, unit)`→数字|非负整天/月/年差；`unit` 为 `"D"`/`"M"`/`"Y"`；开始晚于结束时报错。|
|`DURATION(days, [hours], [minutes], [seconds])`→时长|构造日期运算用时长。|
|`EDATE(date, months)`/`EOMONTH(date, [months])`→日期|指定月数后的日期/月末；后者 `months` 默认 0。|
|`WORKDAY(start_date, days, [holidays])`→日期|指定工作日数后的日期；跳过周末、节假日。|
|`NETWORKDAYS(start_date, end_date, [holidays])`→数字|两日期间工作日数，包含边界。|

## 列表函数

|签名→返回类型|事实|
|---|---|
|`LIST(val1, val2, ...)`→列表|创建列表。|
|`FIRST(list)` / `LAST(list)` / `NTH(list, index)`→标量|首个 / 最后一个 / 指定索引元素；索引从 1 开始。|
|`[Table].FILTER(condition).[ResultCol]` 或 `[Table].[Col].FILTER(condition)`→列表|按条件筛选；表范围必须指定结果列，列/列表无须指定；条件用 `CurrentValue`；多值结果列加 `.LISTCOMBINE()`。|
|`data_range.MAP(mapping_expr)`→列表|逐元素映射；表达式用 `CurrentValue`。|
|`SORT(list, [ascending])`→列表|排序；默认升序（`TRUE`）。|
|`[Table].SORTBY([Table].[SortCol], [ascending]).[OutputCol]`→列表|按列排序后提取输出列；只能链式调用，必须指定输出列。|
|`UNIQUE(list)`→列表；`ARRAYJOIN(list, [delimiter])`→文本|去重 / 连接列表元素；后者默认逗号分隔。|
|`LISTCOMBINE(val1, [val2, ...])` 或 `list.LISTCOMBINE()`→列表|合并值/列表；链式时展平二维数组，用于 `FILTER` 多值结果列。|
|`DISTANCE(location1, location2)`→数字|两地理位置间距离，单位千米。|

## 易混淆函数

- 列表或多选字段用 `[Tags].CONTAIN("Urgent")`，文本子串用 `[Notes].CONTAINTEXT("completed")`；不得用 `CONTAIN` 匹配文本子串，也不得对列表用 `CONTAINTEXT`。
- 满 N 个月等完整周期用 `DATEDIF(start,end,"M")`；不得用 YEAR/MONTH 相减，否则会忽略日边界、提前一个月跨档。
- `DAYS` 只比日历日：`DAYS(TODATE("2026-10-13 12:00"), TODATE("2026-10-13 09:30")) = 0`，`DAYS(TODATE("2026-10-14 00:30"), TODATE("2026-10-13 23:30")) = 1`。
- 跨字段/多步用 `FILTER` 后聚合；仅同列条件可用 `COUNTIF`/`SUMIF` 简写，此时 `[Table].FILTER(cond).[Col].LISTCOMBINE().SUM()` 等价于 `SUMIF([Table].[Col], cond)`。

### 源文件 `references/field-lookup-config.md`

# 查找引用字段契约

## 目录

- [字段结构与逐行匹配](#字段结构与逐行匹配)

## 字段结构与逐行匹配

| 配置项 | JSON 键 | 规则 |
|---|---|---|
| 类型 | `type` | 必填，值为 `"lookup"` |
| 来源表 | `from` | 必填；取数表 |
| 返回字段 | `select` | 必填；来源表字段 |
| 筛选条件 | `where` | 必填；至少一条 |
| 聚合方式 | `aggregate` | 可选；默认 `raw_value` |

对当前表每行执行：按 `where` 筛选来源表 → 读取 `select` → 按 `aggregate` 聚合 → 返回；两表逐行对应时，必须用 `where` 表达关系。

## 硬性约束

1. `where` 始终至少含一条条件。
2. Lookup 是只读计算字段，不得手动设置单元格值。
3. 先创建来源表和引用字段；无需预建关联字段，允许按同义字段匹配。
4. 来源表必须与当前表同属一个多维表格；不支持跨多维表格 Lookup。
5. 修改 `from` 时同时修改 `select`；只改来源表会报错。

## where 筛选条件

条件使用 2 或 3 元素元组 `[field, operator, value?]`；`field` 必须属于 `from` 表，值为常量或当前表字段引用。完整结构：

```json
{
  "type": "lookup", "name": "金额", "from": "订单表", "select": "金额", "aggregate": "sum",
  "where": {"logic": "and", "conditions": [
    ["客户名", "==", {"type": "field_ref", "field": "客户名"}],
    ["状态", "==", {"type": "constant", "value": "已完成"}]
  ]}
}
```

`empty` / `non_empty` 允许二元组 `["状态","empty"]`；值必须为 `null` 或省略。

### 如何确定匹配字段对

关联字段在当前表时，写公式 `[关联字段].[字段]`，不建 Lookup。确需 Lookup 时，用 `+field-get` 确认来源表主字段，不按名称猜；主字段可能是拼接公式。禁止交换两侧：

| 两表关系 | 左侧来源表字段 | 右侧当前表 `field_ref` |
|---|---|---|
| 来源表关联字段指向当前表 | 来源表关联字段 | 当前表主字段 |
| 当前表关联字段指向来源表 | 来源表主字段 | 当前表关联字段 |
| 无关联字段，按同义字段匹配 | 来源表匹配字段 | 当前表对应字段 |

### 值格式

| 来源字段类型 | `constant.value` |
|---|---|
| `text` | 字符串：`"已完成"` |
| `number` | 数字：`100`、`0.8` |
| `datetime` / `created_at` / `updated_at` | `"ExactDate(2025-01-01)"`、`"ExactDate(2025-01-01 09:30)"`、`"Today"`、`"Yesterday"`、`"Tomorrow"` |
| `select`（`multiple=false/true`） | 选项名数组：`["Todo"]`、`["Todo","Done"]` |
| `link` | 记录引用数组：`[{"id":"rec_xxx"},{"id":"rec_yyy"}]` |
| `user` / `created_by` / `updated_by` | 用户引用数组：`[{"id":"ou_xxx"},{"id":"ou_yyy"}]` |
| `checkbox` | `true` / `false` |
| `attachment` / `location` | 仅支持 `empty` / `non_empty`；值为 `null` 或省略 |
| `auto_number` | 不支持常量比较；改用 `field_ref` |
| `formula` / `lookup`（类型明确） | 按实际结果类型 |
| `formula` / `lookup`（类型模糊） | 字符串：`"some text"` |

### 动态字段引用与集合比较

| 字段类型 | 集合元素 |
|---|---|
| `text` | 单个字符串 |
| `number` / `auto_number` / `datetime` | 单个数字 |
| `select`（`multiple=false/true`） | 选项名字符串 |
| `user` / `created_by` / `updated_by` | 用户姓名字符串 |
| `link` | 关联记录主字段的字符串表示 |
| `formula` / `lookup` | 计算结果值 |

### 支持的运算符

| 运算符 | 含义 | 适用字段 |
|---|---|---|
| `==` / `!=` | 相等 / 不相等 | 所有类型 |
| `>` / `>=` / `<` / `<=` | 大于 / 大于等于 / 小于 / 小于等于 | `number`、`datetime` |
| `intersects` / `disjoint` | 交集非空 / 无交集 | 所有类型；`intersects` 常用于 `field_ref` |
| `empty` / `non_empty` | 为空 / 非空 | 所有类型；值为 `null` 或省略 |

`where.logic` 只支持一层 `and` 或 `or`，不支持嵌套；`conditions` 至少一条，空数组会报错。

## 聚合规则

| 枚举 | 含义 | `select` 要求 | 结果 |
|---|---|---|---|
| `sum` | 总额、求和、累计金额 | `number` | 数字 |
| `average` | 平均、均值 | `number` | 数字 |
| `max` | 最大、最晚、最近 | `number` / `datetime` | 与来源相同 |
| `min` | 最小、最早 | `number` / `datetime` | 与来源相同 |
| `counta` | 计数、多少条、总数量 | 任意字段 | 数字 |
| `unique_counta` | 去重计数、多少种 | 待去重字段 | 数字 |
| `unique` | 去重列表、有哪些、不同值 | 待展示字段 | 列表 |
| `raw_value` | 全部、所有值；默认 | 待展示字段 | 列表 |

“涉及哪些类别”用 `unique`；“有多少类别”用 `unique_counta`。枚举只用小写字母和下划线：用 `sum` / `average`，不用 `Sum` / `Average`；计数用 `counta`，不用 `count`。

## 常见配置模式

| 模式（当前表；目标） | `from` / `select` / `aggregate` | `conditions` |
|---|---|---|
| 1 来源表的关联字段指向当前表（客户表；统计订单数） | `订单表` / `订单编号` / `counta` | `[["客户","intersects",{"type":"field_ref","field":"客户名"}]]` |
| 2 当前表的关联字段指向来源表（订单表；引用客户负责人） | `客户表` / `负责人` / 省略 | `[["客户名","intersects",{"type":"field_ref","field":"客户"}]]` |
| 3 无关联字段，按同义字段匹配（客户表；汇总金额） | `订单表` / `金额` / `sum` | `[["客户名","==",{"type":"field_ref","field":"客户名"}]]` |
| 4 动态匹配加固定状态（只汇总当前负责人名下已完成订单） | `订单表` / `金额` / `sum` | `[["负责人","==",{"type":"field_ref","field":"负责人"}],["状态","==",{"type":"constant","value":"已完成"}]]` |
| 5a 固定日期：2025-01-01 起（含当天） | `订单表` / `金额` / `sum` | `[["客户名","==",{"type":"field_ref","field":"客户名"}],["日期",">=",{"type":"constant","value":"ExactDate(2025-01-01)"}]]` |
| 5b 动态当天：“日期”必须是真实发生日期 | `订单表` / `金额` / `sum` | `[["客户名","==",{"type":"field_ref","field":"客户名"}],["日期","==",{"type":"constant","value":"Today"}]]` |

固定范围按指定边界保存，不随运行日期变化；动态当天不得复用固定边界。当天边界按 Base 时区解释。用户明确要求核验或出现范围异常时，核对当天、非当天代表记录；跨日核验时动态范围必须移动，固定范围必须保持。复杂动态范围使用受支持的日期值或等价公式。

## 错误用法汇总

| 错误 | 后果与恢复 |
|---|---|
| 省略 `where` | 每行读取全部来源记录；补表达两表关系的 `where` |
| `{"type":"constant","value":"客户名"}` 表达动态关联 | 改为 `{"type":"field_ref","field":"客户名"}` |
| `{"aggregate":"count"}` | 改为 `{"aggregate":"counta"}` |
| `{"aggregate":"SUM"}` / `{"aggregate":"Sum"}` | 改为小写枚举，如 `sum` / `average` |
| `conditions` 中嵌套 `logic` | 展平成一层，或只用一层 `or` |
| 混淆 Link 与 Lookup | Link 建立可编辑记录关系；Lookup 与 Formula 均为只读计算字段 |
| 条件写成 `{"fieldRef":"状态","operator":"is","value":...}` | 改为元组 `["状态","==",{"type":"constant","value":"已完成"}]` |
| 请求缺少 `type` | 加入 `"type":"lookup"`；请求体必须包含该键值 |
| 用关联字段加公式链式取值（如 `[关联字段].[某列]`）模拟“自动带出”“自动跟过来” | 关联记录要人工挑选或后台维护，不随填写自动匹配；改为查找引用字段，`where` 用 `field_ref` 引用本表填写字段逐行匹配 |

## 约束速查

- 表名和字段名必须与 `+table-get` 输出逐字一致。
- `select` 常量使用选项名。
- `link` / `user` 常量使用 `{id}` 对象数组。

### 源文件 `references/field-options.md`

# 静态选项管理与检索 Reference

## 单选与多选的通用结构

单/多选用 `select`，以 `multiple` 区分，默认 `false`。静态传 `options`，动态传 `dynamic_options_source`，不得同时传。

## 静态选项

| 项 | 规则 |
|---|---|
| `options` | ≤`10000` 项；元素 `{name,hue?,lightness?}`；`name` 必填，无 `id` |
| `hue` | Red、Orange、Yellow、Lime、Green、Turquoise、Wathet、Blue、Carmine、Purple、Gray；默认 Blue |
| `lightness` | Lighter、Light、Standard、Dark、Darker；默认 Lighter |
| `default_value` | 选项名数组；`multiple=false` 也传数组 |

```json
{"type":"select","name":"状态","multiple":false,"default_value":["Todo"],"options":[{"name":"Todo","hue":"Blue","lightness":"Lighter"}]}
```

## 动态选项

不支持 `default_value`。

| 项 | 规则 |
|---|---|
| `dynamic_options_source` | `{table_id,field_id}`；`table_id` 填来源表 id/表名，`field_id` 填来源字段 id/字段名；仅创建支持，更新已有字段时不得传 |
| 引用选项条件、级联筛选条件 | Base 前端支持，属 UI-only；OpenAPI 不支持，CLI 无法读取、创建、更新；不得因接口返回缺失判定未配置 |

```json
{"type":"select","name":"动态状态","multiple":false,"dynamic_options_source":{"table_id":"选项表","field_id":"候选状态"}}
```

## 已有选项变更入口

### 源文件 `references/form-commands.md`

# 表单管理命令与导航

## 适用范围

创建入口的返回只证明表单对象存在；自动带入的题目、必填状态和顺序仍是平台初始值。执行 `+form-create` 前完成 `Form 开工必读`（`form.md`），创建后按其中的配置顺序处理，不以视图数量或记录条数收尾。

## 表单生命周期命令

| 操作 | 命令 |
|---|---|
| 列出、读取表单 | `+form-list` / `+form-get` |
| 创建、更新、删除表单 | `+form-create` / `+form-update` / `+form-delete` |

## 创建语义与初始题目

- `+form-create` 将执行时表内全部表单支持类型的字段转成题目，没有选择初始题目子集的参数；支持类型统一见 `题目创建协议`（`form-questions.md`）。表里已有的电话号码、超链接、签字、公式、查找引用字段也属于支持类型，会被自动带成题目；后续需要调整题型、必填或范围时再用 `+form-questions-list` 取得当前题目。
- `auto_number`、`created_at`、`created_by` 等系统字段不属于支持类型，因此不会自动生成题目；字段类型与定义见 `字段协议`（`field-config.md`）。
- 初始顺序不保证继承底表，题目属性更新也不改题序；用户要求调整收集项、必填、显隐或题序时，按 `可见题目与排序`（`form-questions.md`）读取现状并更新。
- 表的初始字段和平台默认结构见 `Table 创建协议`（`table-commands.md`），表单描述的换行写法见 `描述与换行`（`form-questions.md`）。

## 调用约定

- Form 创建用 `--name`；分享和题目管理保留 `--base-token`、`--table-id`、`--form-id`，`+form-detail` 用 `--share-token`。
- 分享参数、布尔 flag 及更新语义见 `分享协议`（`form-share.md`）；题目移除与底层字段删除的参数区别见 `删除题目协议`（`form-questions.md`）。

## 按操作读取协议

| 操作 | 命令或协议入口 |
|---|---|
| 列出、创建、更新、删除题目 | `+form-questions-list/create/update/delete`；见`题目协议`（`form-questions.md`） |
| 调整可见题目与题序 | `+view-get-visible-fields` / `+view-set-visible-fields`；见`可见题目与排序`（`form-questions.md`） |
| 展示、提交、通知、结果页与抽奖配置 | 见`表单配置协议`（`form-settings.md`） |
| 读取分享表单详情与提交 | `+form-detail` / `+form-submit`；详情见`分享表单详情协议`（`form-fill.md`），提交见`填写与提交协议`（`form-fill.md`） |
| 分享读取与更新、二维码、提交后查询页 | `+form-share-get/update`；见`分享与查询入口协议`（`form-share.md`） |

### 源文件 `references/form-fill.md`

# 分享表单详情与提交协议

## 目录

- [读取表单详情](#读取表单详情form-detail) · [构造提交内容](#构造提交内容) · [提交表单](#提交表单form-submit)

## 职责与阅读依赖

## 操作导航

| 动作 | 入口 |
|---|---|
| 定位表单 | 从分享链接[提取 `share_token`](#提取分享标识share_token) |
| 读取题目、必填、显隐、附件所需 Base token | `+form-detail` |
| 构造普通值、附件、时区 | `fields`、`attachments`、`--timezone` |
| 识别签字题、提交签名图片 | [签字题](#签字题) |
| 提交或预览 | `+form-submit`、`--dry-run` |
| `800004014`、超时或网络错误后判断是否已提交 | [结果不确定时的查询与重试](#结果不确定时的查询与重试) |

## 填写前置与分享标识

### 提交边界、权限与限流

- 仅通过分享模式 `share_token` 填写普通字段、上传本地附件；不接受 `base_token + table_id + view_id` 管理定位。`form_id` 仅用于管理，不得用 Base、table 或 form ID 拼分享链接。
- `+form-submit` 是 `high-risk-write`：传 `--yes`；否则返回 `confirmation_required` 并以非零码退出。`--dry-run` 除外。该 CLI flag 不扩大 Scene 授权。
- 权限：`base:form:update`；有 `attachments` 时还需 `docs:document.media:upload`。限流：单应用 20 QPS、单用户 5 QPS。
- 提交依赖当前有效的 `+form-detail` 结果：核对类型、必填、显隐并取得附件所需 `base_token`；结果仍有效时不重复读取。

### 提取分享标识（share_token）

取分享 URL 路径最后一段作为 `--share-token`：

```text
https://www.example.com/share/base/form/shrbcvST8eZy0vk8zjVZ1CAXNye
```

## 读取表单详情（+form-detail）

只读读取题目结构、必填、显示条件及附件所需 Base token：

```bash
lark-cli base +form-detail --share-token "<share_token>" --format pretty
```

### 详情返回与读取重点

| 字段 | 动作/含义 |
|---|---|
| `base_token` | 有附件时传给 `+form-submit --base-token` |
| `questions[].id` | 题目标识，通常对应字段 ID |
| `questions[].title` | 按真实返回作为提交字段名/题目名 |
| `questions[].type` | 按[普通字段值](#普通字段值fields)构造；`formula` / `lookup` 是只读计算题，不提交值 |
| `questions[].required` | 判断必填 |
| `questions[].filter` | 判断可见性；不提交隐藏题 |

**识别只读计算题**：`type` 为 `formula`（带 `expression`）或 `lookup`（带 `from` / `select` / `where`）的题目由系统计算，填写人不作答；`+form-questions-list` 返回的题目同样按此识别。

**签字题无法从 `+form-detail` 识别**：签字题在这里显示为普通 `attachment`（不带 `style`），与附件题无法区分。需要判断某道附件题是否为签字题时，用 `+form-questions-list` 读取，签字题回显 `{"type":"attachment","style":{"type":"signature"}}`；没有管理权限读不到题目列表时，按题目标题和用户说明判断，并向用户索取签名图片。

### 填写时的显示条件（filter）

```json
{"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":["已确认"]},{"field_name":"金额","operator":"isGreater","value":[1]}]}
```

- `conjunction`：`and` 表示全部满足，`or` 表示任一满足；`field_name` 引用其他题目的 `title`。
- `operator`：`is`、`isNot`、`contains`、`doesNotContain`、`isEmpty`、`isNotEmpty`、`isGreater`、`isGreaterEqual`、`isLess`、`isLessEqual`；`isEmpty` / `isNotEmpty` 不传 `value`。
- 附件题的 filter 仅适用 `isEmpty` / `isNotEmpty`。当前填写值不满足 filter 时视为隐藏，不放入 `--json.fields` 或 `--json.attachments`。

## 构造提交内容

`--json` 为对象，按需包含 `fields` 和 `attachments`。

### 普通字段值（fields）

- 仅提交当前分享表单真实存在、可见、可填写的题目。文本、数字、日期、人员、地理位置复用 `Record CellValue`（`record-cell-values.md`）；Form 单选传字符串，多选传字符串数组。
- 创建/复用题目仅按`题目支持类型`（`form-questions.md`），不得从值示例反推创建能力。公式、Lookup、系统字段不手动填写。
- 公式、查找引用题放进 `fields` 时，网页端提交会静默忽略，CLI 链路会拒绝整次提交，报 `unsupported field type: <类型码>, field name: <题名>`（参数校验类错误，不落库）；遇到时从 `fields` 中去掉这些题目再提交，不要换写法尝试赋值。
- 实际为 Phone 样式的题目按 Phone 规则提交：值必须是至少含一位数字的字符串，可含数字、`+`、`-`、空格和圆括号；失败时保留用户原值，不改写号码或改型重试。普通 `text` 电话字段按普通文本提交。
- 超链接题的值是完整的 URL 字符串，不是对象；非法 URL 会被拒绝。
- 自动编号、公式、查找引用、创建/修改人、创建/修改时间等系统字段或计算题由系统填入，无需也不能手动传入。
- 旧表单或其他入口创建的特殊题型，先按当前详情和服务端能力核实可填写性，再传对应 CellValue。本地 dry-run 或普通记录支持该类型，不证明表单提交支持。
- 不支持的关联收集走`输入与业务关联`（`form.md`）。

```json
{"文本字段":"内容","电话字段":"13800000000","超链接题":"https://example.com","数字字段":12.5,
 "单选字段":"选项A","多选字段":["选项A","选项B"],"时间字段":"2026-04-27 14:30:00",
 "人员字段":[{"id":"ou_<RESOURCE_ID>"}],
 "地理位置字段":{"lng":116.397428,"lat":39.90923}}
```

附件不得放入 `fields`，也不得在其中传 `file_token` 或其他附件格式。

### 附件上传（attachments）

```json
{"attachments":{"附件字段名":["./report.pdf","./photo.png"],"另一个附件字段":["./doc.docx"]}}
```

CLI 依次执行：校验全部文件存在、大小 ≤2GB 且为常规文件；以并发上限 5 上传到 Base Drive Media，并对跨字段重复路径去重；取得 `file_token` 后合并进最终提交。JSON 含 `attachments` 时必须传详情返回的 `--base-token`。

区别于 `Record 附件协议`（`record-attachments.md`）：Record 用独立命令 `+record-upload-attachment`；`+form-submit` 只接收 `attachments` 中的本地路径并自动完成校验、上传、取 Token、合并写入。

### 签字题

签字题（`attachment` + `style.type=signature`）和附件题一样放在 `attachments` 里，值为本地 **PNG** 图片路径数组，CLI 同样先上传、再合并提交（需要 `--base-token`）：

```json
{"attachments":{"本人签字":["./signature.png"]}}
```

- 识别签字题见 [详情返回与读取重点](#详情返回与读取重点)：`+form-detail` 里签字题显示为普通 `attachment`，要用 `+form-questions-list` 确认 `"style":{"type":"signature"}`。
- 只接受 PNG 文件。其他格式或超过张数上限会被服务端拒绝（不落库），但报错可能不直接说明原因；提交前先核对文件格式与张数，被拒时从格式和张数排查，不换写法反复重试。
- 只能使用用户提供的签名图片。用户没有提供时向用户索取；不得自行生成、绘制、合成或伪造签名图片，也不得拿其他图片代替。
- 签字题必填时不传会被拒绝；用户拿不出签名图片时如实报告无法提交，不绕过。
- 这是表单提交口径；记录写入时签字单元格只读，见 `签字附件限制`（`record-attachments.md`）。

### 相对日期与填写人时区（--timezone）

仅在日期题的 `input_range_limit.earliest/latest` 为相对日期 `dynamic`（今天 / 本周一 / 本月初等），且确切知道填写人时区时传 `--timezone`；用 `+form-detail` 或 `+form-questions-list` 判断。`fixed_ms` 为固定日期，不传。

## 提交表单（+form-submit）

### 提交参数与示例

| 参数 | 必填 | 含义 |
|---|---|---|
| `--share-token <token>` | 是 | 分享 URL 路径最后一段 |
| `--base-token <token>` | 有附件时 | 指定附件上传的目标 Base |
| `--json <json>` | 是 | 含 `fields` 和/或 `attachments` 的对象 |
| `--timezone <IANA>` | 否 | 仅用于上述相对日期边界 |
| `--yes` | 是 | 确认高风险写；`--dry-run` 时免传 |
| `--format` | 否 | `json`（默认）/ `pretty` / `table` / `ndjson` / `csv` |
| `--as` | 否 | 本环境仅支持 `user` |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

```bash
lark-cli base +form-submit \
  --share-token "<share_token>" --base-token "<base_token_from_form_detail>" \
  --timezone Asia/Shanghai \
  --json '{"fields":{"状态":"已确认","金额":5,"日期":"2026-09-16 12:00:00"},"attachments":{"附件":["./report.pdf"]}}' \
  --yes
```

预览不执行且无需 `--yes`：

```bash
lark-cli base +form-submit --share-token "<share_token>" --json '{"fields":{"状态":"已确认","金额":5}}' --dry-run
```

### 结果不确定时的查询与重试

1. 先按本次填写的测试标记或能唯一定位该次提交的字段值，用 `+record-search` / `+record-list` 查询表单底表。
2. 已经落库：沿用该记录并在答复中说明，不重复提交。
3. 第一次没读到：间隔几秒再查询一次（带附件时服务端可能仍在落库）；两次都确认没有落库才重试一次，仍失败按实际错误报告。

### 提交返回结构

```json
{"ok":true,"data":{"can_submit_again":true}}
```

### 源文件 `references/form-questions.md`

# 表单题目操作与配置协议

## 目录

## 创建或复用题目（+form-questions-create）

### 创建参数

| 参数 | 必填 | 说明 |
|---|---|---|
| `--base-token <token>` | 是 | Base Token（base_token） |
| `--table-id <id>` | 是 | 数据表 ID |
| `--form-id <id>` | 是 | 表单 ID |
| `--questions <json>` | 是 | 1~10 个问题对象的 JSON 数组 |
| `--format` | 否 | json（默认）\| pretty \| table \| ndjson \| csv |
| `--as` | 否 | 本环境仅支持 user |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

### 创建请求与支持类型

| 边界 | 规则 |
|---|---|
| 基础 `type` | 只填上述小写值；不得填 `Email`、`Currency`、`SingleLink` 等 UI 类型名。`phone`、`url` 是仅用于新建题目的兼容别名，分别展开为 `text` + 对应样式 |
| 专用样式题 | 用户明确要求电话样式时用 `text` + `style.type=phone`；超链接、签字按业务语义使用 `url`、`signature`，写法与约束见对应小节 |
| 已确认不支持的样式 | 文本的 `email`、`barcode`，数字的 `currency`、`progress`；按 [题目样式与数字精度](#题目样式与数字精度) 直接改用普通文本／普通数字收集并说明，不先试探 |
| 基础类型之外的字段 | 已有 `link` 按 `Form Scene`（`form.md`） 复用；`checkbox`、`group_chat`、系统时间／人员、自动编号、按钮等不能通过形态 B 加入表单 |
| 两种请求 | 形态 A 可带字段定义；形态 B 只带字段标识和题目配置，不带 `type/style/options/multiple/name` |

未验证样式视为未知；本地校验通过不代表服务端接受。主档关联见 `Form Scene`（`form.md`）：选择主档对象时复用真实 Link；不得用文本、URL 或独立单选代替记录关系。

#### 形态 A：新建字段题目

在数据表中新建字段，返回的 question `id` 即新字段 `field_id`；显式传 `title` 和 `type`。

| 字段 | 必填 | 规则 |
|---|---|---|
| `title` | 是 | 问题标题（字段名） |
| `type` | 是 | 上述基础类型之一；电话默认 `text`，明确要求电话样式时加 `style.type=phone`（兼容别名 `phone`）；超链接、签字按业务语义使用 `url`、`signature` |
| `description` | 否 | 纯文本或 Markdown 链接，如 `[文本](https://example.com)` |
| `required` | 否 | true/false |
| `option_display_mode` | 否 | 仅 `select`：`0`=下拉，`1`=纵向（默认），`2`=横向 |
| `multiple` | 否 | `select`/`user` 是否多选（bool） |
| `options` | 否 | 仅 `select`：`[{"name":"选项1","hue":"Blue"}]`；hue=`Red/Orange/Yellow/Green/Blue/Purple/Gray` |
| `style` | 否 | 见[样式协议](#题目样式与数字精度) |
| `expression` | `formula` 必填 | 公式表达式，语法与 `+field-create` 的 formula 相同 |
| `from` / `select` / `where` | `lookup` 必填 | 查找引用定义，写法与 `+field-create` 的 lookup 相同 |
| `aggregate` | 否 | `lookup` 的聚合方式，省略默认 `raw_value`，取值与 `+field-create` 的 lookup 相同 |
| `visible_rule` | 否 | 见[显隐条件](#显隐条件visible_rule) |
| `input_range_limit` | 否 | 字数、数值或日期范围，见[输入范围](#输入范围限制input_range_limit)；专用 Phone、超链接、签字、公式、查找引用题不支持 |

#### 形态 B：已有字段题目

把上述基础类型的已有字段加入表单；不建字段、不改记录。表里已有的电话号码、超链接、签字、公式、查找引用字段也可以加入，或把被隐藏的这类题目恢复显示，约束同新建，见「超链接、公式、查找引用、签字题」的共同约束；`Email`、`Barcode`、`Currency`、`Progress` 等不支持的样式不能通过该形态加入。用于恢复 `--keep-field` 移出的题目或补充已有字段。

| 字段 | 必填 | 规则 |
|---|---|---|
| `use_existing_field` | 是 | 固定 `true` |
| `field_id` | 是 | 字段 ID 或字段名，长度 1~100；用 ID 避免同名，长名称用 ID |
| `title` | 否 | 省略时用字段名 |
| `description` | 否 | 同形态 A |
| `required` | 否 | 默认 false |
| `option_display_mode` | 否 | 仅 `select`：`0`/`1`（默认）/`2` |
| `visible_rule` | 否 | 见[显隐条件](#显隐条件visible_rule) |

- strict schema：带 `type`、`style`、`options`、`multiple`、`name` 会被拒绝。
- `options` 是形态 A 的字段选项定义，不是过滤器；形态 B 和更新无选项子集参数。`option_display_mode` 只改展示，`visible_rule` 只改整题显隐，均不限制答案。
- 范围与共享字段保护见 `Form 决策`（`form.md`）。
- 形态 B 需要输入范围时：先加入表单，使用创建响应中的题目 ID，再用 `+form-questions-update` 传 `input_range_limit`，并按[全量覆盖](#全量覆盖与更新基线)带回其他属性；已是成员的题目直接更新。形态 A 的限制随创建一次提交。

### 题目样式与数字精度

| 类型 | `style` | 规则 |
|---|---|---|
| `text` | `{"type":"plain"}` / `phone` / `url` | `plain` 普通文本；`phone` 创建真实电话号码字段，返回统一为 `type:text` + `style.type:phone`；`url` 为超链接题，底层字段为超链接（Url） |
| `number` | `{"type":"plain","precision":0}` 或 `precision:2` | `precision` 是小数位数，按要求选择 |
| `number` 评分 | `{"type":"rating","icon":"star","min":1,"max":5}` | icon=`star/heart/thumbsup/fire/smile/lightning/flower/number` |
| `datetime` | `{"format":"yyyy/MM/dd"}` | format=`yyyy/MM/dd`、`yyyy/MM/dd HH:mm`、`MM-dd`、`MM/dd/yyyy`、`dd/MM/yyyy` |
| `attachment`（签字） | `{"type":"signature"}` | 签字题；不传 `style` 为普通附件题 |

**已确认不支持的样式，新建题目按普通类型收集；已有字段按样式保护处理**：

- 邮箱（`email`）、条码（`barcode`）不能作为表单题目，已有的 `Email` / `Barcode` 字段也不能直接加入表单。用户要求收集这类信息时，直接建不带 `style` 的普通文本题收集，并在答复中说明表单不支持该样式、不做格式校验；不先发请求试探。已有 `Email` / `Barcode` 字段的处理见 `Scene 的样式恢复`（`form.md`）。
- 货币（`currency`）和进度（`progress`）不是表单支持的题型（新建会被拒，`800010529`）。用户要求货币／进度格式时，建 `plain` 数字题（按需设 `precision`），并说明表单里只能按普通数字收集、无法显示货币符号或进度条。已有 `Currency` / `Progress` 字段的处理见 `Scene 的样式恢复`（`form.md`）。

**禁止绕过题型限制**：不要先用 `+field-create` 建出表单不支持的字段（`email` / `barcode` 样式文本、`currency` / `progress` 数字），再加入表单或用 `+form-questions-update` 改标题来绕过；也不要建好题目后再用 `+field-update` 把题目的底层字段改成这些样式。有的表单会把表里新建的字段自动显示成题目，绕过后得到的仍是表单不支持的题型，等同违规交付。

### 电话号码题

用户明确要求的电话号码题**不适用**下方 [样式拒绝后的恢复](#样式拒绝后的恢复)：创建失败时不得静默去掉 style，也不得先把已有 Phone 字段改为 plain 再加入表单。服务端未就绪或返回不支持时，如实报告错误。

专用 Phone 题不支持 `input_range_limit`（字数／位数限制），号码字符由提交链路校验。用户明确要求专用 Phone 且同时要求位数限制时，保留 Phone 样式、不写 `input_range_limit`，并说明该限制无法配置；不得为了加限制改型。普通 `text` 电话题仍按普通文本范围协议处理。

### 超链接、公式、查找引用、签字题

- 写法：`{"type":"text","style":{"type":"url"},"title":"作品链接"}`，或别名 `{"type":"url","title":"作品链接"}`（不传 `style` 时自动展开为 `text` + `url`）。底层字段类型为超链接（Url）。
- 别名 `url` 不能再带非 `url` 的 `style`，例如 `{"type":"url","style":{"type":"plain"}}`：冲突时**整批拒绝**，同批其他合法题目也不会创建，修正后整批重发。
- 题目语义是链接／网址／主页时一律建超链接题。用户的附加要求超链接题做不到时（如字数限制、要提交一个不合法的链接），也**不能为了满足它而改建普通文本题**：照常建超链接题，并说明该要求无法设置／该链接会被拒；要提交不合法链接时，提交前指出并向用户确认，或照提交并如实报告被拒。

- 写法：`{"type":"formula","title":"总价","expression":"[单价]*[数量]"}`。`expression` 语法与 `+field-create` 的 formula 完全相同，写之前读 `公式表达式`（`field-formula-expression.md`）。
- 表达式编译失败返回 `800010221`（validation_error），整批不创建任何字段。
- 表达式引用的字段必须**已存在于表中**。同一批新建的题目不能被本批公式引用：先调用一次创建被引用的题目，再单独调用一次创建公式题。
- 填写人答完被引用的题后，本题据此实时算出并在问卷上显示结果。表达式可引用排在前面的题，包括查找引用题查出的值；需要其他表的数据时，先用查找引用题取回，或在表达式中跨表筛选（如 `[购买记录].FILTER(CurrentValue.[手机号]=[手机号]).[金额].SUM()`）。

- **先确认来源存在**：`from` 指定的来源表或 `select` 字段在 Base 里不存在时，停下来告诉用户并确认来源；不要自行新建来源表，更不要编造示例数据去“凑”出查找结果。只有用户明确要求新建来源表并给出数据时才建。来源表不存在返回 `800030104`，来源表字段不存在返回 `800030201`。
- 写法：`{"type":"lookup","title":"部门负责人","from":"部门表","select":"负责人","where":{"logic":"and","conditions":[["部门名称","==",{"type":"field_ref","field":"所在部门"}]]}}`。`from` / `select` / `where` / `aggregate` 与 `+field-create` 的 lookup 写法完全一致，见 `查找引用配置`（`field-lookup-config.md`）；`aggregate` 可省略，默认 `raw_value`。
- `where` 至少一个条件。条件第一个元素是**来源表**（`from`）的字段；`{"type":"field_ref","field":...}` 引用的是**当前表**的字段，通常是本表单里排在前面的另一道题，填写人答完那道题后，本题据此实时查出值。`empty` / `non_empty` 条件可省略比较值，写成二元组。
- 被 `field_ref` 引用的当前表字段必须**已存在**；同一批新建的题目不能被引用，需先建被引用题，再单独调用一次建查找引用题。

- 写法：`{"type":"attachment","style":{"type":"signature"},"title":"本人签字","required":true}`。
- 填写时签名以 PNG 图片提交，且只能使用用户提供的签名图片，提交方式见 `签字题提交`（`form-fill.md`）。

  - 设 `required:true` 会被拒（`800010541`），`+form-questions-create` 与 `+form-questions-update` 都一样。
  - 不能被其他题目的 `visible_rule` 引用（`800010542`）。
- 签字题被其他题目的 `visible_rule` 引用时，只能用 `empty` / `non_empty`；用 `==` 带值会被拒（`800010506`）。
- 四种题型都不支持 `input_range_limit`，传了会报错。
- 这四种题型及用户明确要求的专用 Phone 题创建被拒时，**如实报告错误码和原因**，按报错修正后重试；不得静默改型，也不得用字段命令绕过表单接口。
- 表单题目接口的业务错误码在 CLI 输出里可能被归一成 `code: 1`，判断原因以 `message` / `hint` 为准；本节写的错误码用于对照服务端日志。

### 样式拒绝后的恢复

| 情形 | 动作 |
|---|---|
| 触发 | 基础类型题目带非默认 `style`，且 schema 或具体错误确认不接受。缺参数、未知属性、权限、超时、网络错误按原原因处理 |
| `number` + `plain` 失败 | 不删 `style`；保留所需 `precision` 并处理实际错误；精度无法满足则报告未完成。用户明确要求的电话、超链接、签字样式不静默回退；`email` / `barcode` / `currency` / `progress` 已确认不支持，默认按普通类型收集 |
| 只有 `invalid_request`、`N issues` 等泛错 | 不足以判定样式不支持；保留错误，核对形态和错误路径；无法定位则报告受阻，不删整批 `style` 试探 |
| 同时出现另一形态的 `use_existing_field` / `field_id` | 这是 union 报错，不据此切换形态；核对本次形态和错误路径 |
| 形态 A 拒绝 | 核请求是否符合原目标类型、样式；不为通过校验删除有业务语义的 `style`。明确能力拒绝则保留缺项并报告未完成；未知／部分成功先回查，不整批重放 |
| 形态 B 拒绝 | 保留原字段 ID、类型与样式，不为补题自动调用 `+field-update` 改成 plain，也不以新建同义字段替代；明确授权的样式修改另交 Field；核成员状态和请求，正确请求仍被明确拒绝则报告该项未完成 |
| 恢复预算 | 仅参数／请求错误按真实原因定向修正并复验，沿用主入口预算；明确能力拒绝不走样式降级或同请求反复重试 |

样式变更授权、能力降低、未完成项见 `Scene`（`form.md`）。

```bash
# 形态 A；同批显隐条件可引用更靠前的新题
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" \
  --questions '[{"type":"select","title":"状态","options":[{"name":"启用","hue":"Blue"}]},{"type":"number","title":"金额","required":true,"visible_rule":{"logic":"and","conditions":[["状态","==","启用"]]},"input_range_limit":{"type":"number_range","min_value":0}}]'
```

更多题型示例（均用 `+form-questions-create`，公共参数同上）：

```bash
# 用户明确要求专用 Phone 时的写法（兼容别名 {"type":"phone","title":"联系电话"}）
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"   --questions '[{"type":"text","style":{"type":"phone"},"title":"联系电话","required":true}]'

# 添加超链接题（text + url 样式；等价别名写法 {"type":"url","title":"作品链接"}）
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"   --questions '[{"type":"text","style":{"type":"url"},"title":"作品链接"}]'
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"   --questions '[{"type":"attachment","style":{"type":"signature"},"title":"本人签字","required":true}]'
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"   --questions '[{"type":"formula","title":"总价","expression":"[单价]*[数量]"}]'
# 添加查找引用题（只读计算题；按本表「所在部门」到「部门表」查出负责人，「所在部门」必须已存在）
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"   --questions '[{"type":"lookup","title":"部门负责人","from":"部门表","select":"负责人","where":{"logic":"and","conditions":[["部门名称","==",{"type":"field_ref","field":"所在部门"}]]}}]'
```

形态 B 的 `--questions` 最小对象：`[{"use_existing_field":true,"field_id":"fldOwner"}]`。

```json
{"ok":true,"data":{"items":[{"id":"q_001","title":"状态","required":true}]}}
```

## 更新题目（+form-questions-update）

参数同创建：`--base-token`、`--table-id`、`--form-id`、`--questions <json>`（最多 10 个）、`--format`、`--as`、`--dry-run`。

### 全量覆盖与更新基线

- 本命令全量覆盖，不是 patch；未带属性回落默认值，空字符串／`null`／空数组写空。
- 更新前用 `+form-questions-list` 读完整配置，将要保留的属性原样带回。只传 `{"id":"q_002","title":"新标题"}` 会清 `description`、使 `required=false`、清 `visible_rule`。
- 仅在用户明确要求时传空值：`description:""` 清描述；`visible_rule:null` 或 `conditions:[]` 清条件；`input_range_limit:null` 清范围。
- 更新不改题序；响应 `questions` 只含本次题目且不代表题序；请求排列不改变实际顺序。题序见[下节](#可见题目与排序)。

### 更新请求与属性默认值

每个对象必须含 `id`，表示目标完整配置。公式、查找引用、签字题的必填与显隐条件限制见本页「超链接、公式、查找引用、签字题」的共同约束。

| 字段 | 必填 | 省略／空值语义 |
|---|---|---|
| `id` | 是 | 问题 ID（field_id），不可修改 |
| `title` | 否 | 省略回落字段名；空串写空标题（若允许）；也是 `+form-submit` 的字段键，保留须带回 |
| `description` | 否 | 纯文本或 Markdown 链接；省略或空串均清空 |
| `required` | 否 | 省略回落 `false` |
| `option_display_mode` | 否 | 仅 `select`：`0`/`1`（默认）/`2`；省略回落默认 |
| `visible_rule` | 否 | 完整 `{logic,conditions}` 覆盖；`null` 或省略均清空 |
| `input_range_limit` | 否 | 完整对象覆盖；`null` 清除；省略不保留 |

```bash
# 读－改－写；带回全部待保留属性
lark-cli base +form-questions-list --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"
lark-cli base +form-questions-update --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" \
  --questions '[{"id":"q_001","title":"真实姓名","description":"请填写真实姓名","required":true,"visible_rule":null}]'
```

## 删除题目（+form-questions-delete）

| 参数 | 结果 |
|---|---|
| 传 `--keep-field` | 只移出表单，保留字段和记录值；可按[形态 B](#形态-b已有字段题目)重新加入 |
| 省略 `--keep-field` | 删除字段及记录值；仍受`主字段删除限制`（`field-commands.md`） |

```bash
lark-cli base +form-questions-delete --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" \
  --question-ids '["<field_id>"]' --keep-field --yes
```

## 可见题目与排序

目标顺序与依赖冲突见 `Scene`（`form.md`）。Form 在 `visible_fields` 接口中作为 View，`--view-id` 传表单 ID；`+view-get-visible-fields` 读、`+view-set-visible-fields` 写同一份 `visible_fields`，数组顺序即题序。没有表单专用排序命令，`+form-questions-update` 也不控制题序，但不能因此说不支持排序。

- 全量写入前用 `+view-get-visible-fields` 取当前列表，结果在 `data.visible_fields`。基线和写入里的字段可能是 ID 也可能是名称：先用可信的 `+field-list` 结果建立 ID ↔ 字段名映射，统一后再构造集合与顺序，不直接混用名称数组和 ID 数组，也不把自定义题目标题当字段名；同名或无法唯一映射时报告受阻。隐藏成员 ID 从题目 list 取，题目列表只对照成员和属性，不证明题序。
- 数组整体覆盖集合和顺序；只传移动题会隐藏其余题。被省略的题仍是成员，写回 `visible_fields` 即恢复，不用 `+form-questions-create` 重加；空列表隐藏全部；写入隐藏成员会重显。
- 已有 Link 可按 `关联流程`（`form.md`） 将原字段 ID 加入完整可见集合并回读；其他非成员先用 `+form-questions-create` 加入表单。
- 数组不能有重复项、不能带首尾空格，二者都被 CLI 本地拒绝（值原样发服务端，不 trim）。
- API 可能强制主字段置首；响应缺少最终顺序、后续操作依赖实际顺序或用户明确要求核验时，读取实际顺序。
- 实际顺序须满足[显隐条件](#显隐条件visible_rule)的前序可见依赖，主字段置首不豁免。
- `+view-set-visible-fields --json` 是输入（string，`{"visible_fields":[...]}`），不带值报 `flag needs an argument`。
- `+form-questions-create`／`+form-questions-update` 的 `--json` 是输出格式简写（bool，等价 `--format json`），传值报错。

```bash
lark-cli base +view-get-visible-fields --base-token "<base_token>" --table-id "<table_id>" --view-id "<form_id>"
lark-cli base +view-set-visible-fields --base-token "<base_token>" --table-id "<table_id>" --view-id "<form_id>" \
  --json '{"visible_fields":["fldC","fldA","fldB"]}'
# 响应缺少最终顺序或用户明确要求时再用 get 命令读取
```

## 题目属性协议

### 描述与换行

题目 `description` 在 JSON 中用 `\n`，不放真实换行。表单描述的 `+form-create`／`+form-update --description` 是裸字符串 flag：引号内 `\n` 是字面量，须传真实换行。

```bash
lark-cli base +form-questions-create --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" \
  --questions '[{"type":"text","title":"备注","description":"第一行\n第二行"}]'
# 正确：真实换行
lark-cli base +form-update --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" --description $'第一行\n第二行'
# 错误：落库成字面量「第一行\n第二行」
lark-cli base +form-update ... --description "第一行\n第二行"
```

提交前按参数类型使用正确换行编码；只有响应或后续读取出现字面 `\n` 时才修正。两种写法不得混用。

### 显隐条件（visible_rule）

以下维护 `visible_rule` 的请求形状。`visible_rule` 决定是否显示，`required` 决定显示后的题目是否必须作答，两项分别按 `Scene 的属性决策`（`form.md`） 确定。

只有业务允许条件不满足时隐藏题目，才能用 `required:true` 加 `visible_rule` 表达“出现时必填”；只要求条件显示不意味着必须作答。若要求题目始终可见、仅在某条件下必填，这个组合不等价：先核对当前入口能否表达该校验，无法表达时如实列出缺口，不能擅自改成隐藏、一直必填或一直选填，也不能用填写声明代替强制校验。

- 结构同视图 `filter`：`{logic?,conditions?}`；但 `field` 引用同表单题目名称或 ID（用 ID 避免重名），不是数据表字段。
- 只能引用排在当前题目前的可见题，不支持循环；引用题必须存在。创建按 `questions` 数组顺序，可引用同批更靠前的新题或已有题；更新按表单实际顺序。
- 更新传完整 `{logic,conditions}` 整体覆盖；保留须原样带回；`null`、省略或空 `conditions` 均使题目始终显示。
- `+form-questions-list` 原样返回每题 `visible_rule`；未设置返回 `null` 或空 `conditions`。

```json
{"logic":"and","conditions":[["q_001","==","启用"],["q_003",">=",1000]]}
```

### 输入范围限制（input_range_limit）

这是与 `required`、`visible_rule` 同级的题目配置，不是字段定义。只适用于普通文本（`text_length`）、普通数字（`number_range`）、日期（`date_range`）题；专用 Phone、超链接、签字、公式、查找引用题不支持。用户对这些题提范围要求时保持原题型并说明限制；普通 `text` 电话题按普通文本处理。形态 A 放同一对象；形态 B [先加入再更新](#形态-b已有字段题目)。清除传 `"input_range_limit":null`。

| type | 参数 | 规则 |
|---|---|---|
| `text_length` | `min_length`?、`max_length`? | 正整数，不接受 0；两侧都有时 `min_length <= max_length` |
| `number_range` | `min_value`?、`max_value`? | 至少一个有限数字；允许 0、负数；两侧有时 `min_value <= max_value` |
| `date_range` | `earliest`?、`latest`? | 至少一个；每侧是 `{"fixed_ms":整数毫秒}` 或 `{"dynamic":{"anchor":...,"offset_days":...}}`，二者互斥 |

未传的一侧边界表示不限制。以下是互相独立的最小 JSON：

```jsonc
{"type":"text_length","min_length":1,"max_length":100}
{"type":"number_range","min_value":0,"max_value":100}
{"type":"date_range","earliest":{"dynamic":{"anchor":"today","offset_days":0}},"latest":{"dynamic":{"anchor":"today","offset_days":7}}}
{"type":"date_range","earliest":{"fixed_ms":1790784000000},"latest":{"fixed_ms":1791302400000}}
```

- 不限的一侧省略键。边界传 `null` 被 CLI 拒绝：`--questions item N.input_range_limit.min_length must be a JSON number, not null`，请求不发出。`null` 只清整个限制。
- 字段名只用 snake_case，不接受别名；`min_length/max_length/min_value/max_value/fixed_ms` 必须是 JSON 数字，不得是字符串。
- `anchor` 仅取 `today/monday/friday/saturday/sunday/month_start/month_end`；`offset_days` 为可正可负的整数天。
- 两边界均为闭区间，`fixed_ms` 填当天 00:00:00，不 +1 天；最晚 9 月 30 日填 9-30 零点。填 10-01 零点或 9-30 23:59:59 都会多放一天；`earliest` 同理。
- 仅用户点名绝对日期时用 `fixed_ms`；“今天起、未来 N 天、本周内”等用随运行日期滚动的 `dynamic`。
- 两端均为 `fixed_ms` 时 CLI 比较先后，`earliest` 晚于 `latest` 会拒绝；一端为 `dynamic` 时不比较。
- `+form-questions-list` 回显限制，未配置返回 `null`；更新前需要保留现有限制、响应缺少最终设置或用户明确要求核验时再读取。
- 更新时，保留限制须原样带回，不能靠省略；仅明确取消时传 `null`；其他属性遵循[全量覆盖](#全量覆盖与更新基线)。

相对日期只用 `anchor` + `offset_days`，不得发明“7 天前”等 anchor：

| 用户说法 | 写法 |
|---|---|
| 今天／昨天／明天 | `{"anchor":"today","offset_days":0}` / `-1` / `1` |
| 7 天前／后 | `{"anchor":"today","offset_days":-7}` / `7` |
| 30 天前／后 | `{"anchor":"today","offset_days":-30}` / `30` |
| 本周一／五／六／日 | `monday/friday/saturday/sunday` + `offset_days:0`；自然周周一始、周日止 |
| 月初／月末 | `month_start/month_end` + `offset_days:0` |

| 产品限制 | 边界 |
|---|---|
| 文本字数 | 最小下限 1，最大上限 100000 |
| 数字范围 | 可负、可小数；缺省一侧即不限 |
| 日期范围 | 只到日，不支持时分秒 |

专用 Phone 题可以更新标题、描述、必填和显隐条件，也可以从隐藏状态恢复；其 `type:text` + `style.type:phone` 由服务端回显，不需要在更新对象里重传。专用 Phone 不支持 `input_range_limit`，普通 `text` 电话题按普通文本更新协议处理。

更新范围时先 list 取得完整题目，再 update（带回 `title/required` 等）。响应缺失、结果未知或用户明确要求核验时再读取。

### 源文件 `references/form-settings.md`

# 表单展示、提交与运行配置

## 职责与阅读依赖
维护表单展示、提交限制、通知、结果页、跳转和抽奖配置。配置目标、授权与完成条件按 `Form Scene`（`form.md`），复用已确定的目标。

### 提交、通知、提交后动作与抽奖的共同前置

用户要求个人次数或提交总量限制时，先用 `+form-submission-settings-get` 取得现值和版本，按下方协议更新。响应缺失、结果未知或用户明确要求时再读取。命令不可用、调用拒绝或结果未知时，沿用 `通用调用与恢复`（`shared-cli-invocation.md`）。

## 填写页展示（+form-display-settings-get / +form-display-settings-update）
用 `+form-display-settings-get` 读取分页方式；用 `+form-display-settings-update` 在所有题目同页连续排列与一页一题间切换。

### 展示范围与前置条件
本组命令只管分页。当前 CLI 不支持主题色和背景；标题和描述用 `+form-update`；题目用 `+form-questions-*`，见`题目创建与属性协议`（`form-questions.md`）。

### 展示配置参数、取值与示例
| 参数 | 适用 | 必填 | 规则 |
|---|---|---|---|
| `--base-token` | 两条命令 | 是 | 表单所属 Base |
| `--table-id` | 两条命令 | 是 | 表单所属 Table |
| `--form-id` | 两条命令 | 是 | 表单 ID |
| `--display-mode` | update | 是 | `traditional`：所有题目同页；`one_question_per_page`：一页一题 |
| `--revision` | update | 否 | 当前版本整数；传入值必须与服务端一致，省略则跳过版本校验 |

```bash
lark-cli base +form-display-settings-get \
  --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"
lark-cli base +form-display-settings-update \
  --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" \
  --display-mode traditional --revision 12
```

不做版本校验时省略 `--revision`，只传 `--display-mode one_question_per_page`（或 `traditional`）。

### 展示配置请求与返回

```json
{"display_mode":"one_question_per_page","revision":13}
```

省略 `--revision` 时请求体完全不发该字段：

```json
{"display_mode":"traditional"}
```

`display_mode` 是字符串；不得在回复、日志或文档透出 SDK 内部数字枚举。使用更新响应中的已保存模式和新 `revision`；响应缺失或用户明确要求时再 Get。

### 展示配置错误与重试
| 情况 | 表现 | 处理 |
|---|---|---|
| `--revision` 与服务端不一致 | conflict | 重新 Get 最新 `revision`，确认无他人并发改动后用新值重试 |
| `--display-mode` 不在枚举内 | 本地拒绝 | 仅用 `traditional` / `one_question_per_page` |
| `--revision` 为负数 | 本地拒绝 | 省略参数以跳过版本校验 |

成功写入会推进 `revision`；旧值重试必然继续 conflict，重试前必须重新读取。

## 提交设置（+form-submission-settings-get / +form-submission-settings-update）
更新前执行共同前置。update 每次只能修改一个顶层组：

| 组 | 规则 |
|---|---|
| `submission_period` | 开启时同时提供开始时间、结束时间和 IANA 时区；更新其他字段时可原样带回已过去的已有开始时间，由服务端最终判断 |
| `user_submit_limit` | 次数 1～999；周期为 `total`、`day`、`week` 或 `month` |
| `total_submit_limit` | 总次数 1～100000 |
| `allow_modify_submission` | 允许或禁止修改已提交记录 |
| `ai_voice_input` | 允许或禁止语音输入 |

题目的日期输入范围约束答案值，`submission_period` 约束表单填写窗口，两者不能互代。

关闭限制时只传该组启停参数，不得携带已停用组的时间、次数或周期。

### 填写有效期与 Base 时区
`submission_period.timezone` 必须等于已取得的 Base 时区，不得替换。空值表示 Base 未设时区：按 `Base 时区流程`（`base.md`）定目标，执行 `+base-update --time-zone <IANA 时区>`；使用更新响应中的时区，缺失时再读取。

## 通知配置（+form-notifications-get / +form-notifications-update）

## 提交结果页与跳转（+form-submit-actions-get / +form-submit-actions-update）

更新前执行共同前置。一次只更新 `result-page` 或 `redirect`。启用结果页时标题必填且最多 12 个字符；启用跳转时只接受 HTTP 或 HTTPS URL。

`--description` 接受文本和 Markdown 链接，对应描述的 `text` / `url`；主动写入不得构造人员 `mention`。省略则保留当前描述（含已有 `mention`），传空字符串则清空；只改标题时不得重写描述。

## 抽奖配置（+form-lottery-get / +form-lottery-action）

更新前执行共同前置。`--agree-lottery-terms` 表示条款已获同意；按 `Scene 的抽奖授权`（`form.md`）核对同意条件后传入。

- `enable`、`update` 必须提交完整 `--config-json`；`update` 还必须带 Get 返回的非负 `version`。
- `probability` 是 0～10000 的整数；`awards` 必须含 1～7 个奖品。
- 每个奖品必须有唯一 `position`，仅限 `0`、`1`、`2`、`3`、`5`、`6`、`7`；数组顺序不决定九宫格位置。
- `enable` 禁止携带 `award_id`。`update` 保留已有奖品时带回 Get 的 `award_id`，新增奖品时省略。
- `disable` 不接受 `--config-json`。
- `relink-winning-table` 可省略 `--config-json`；提供时不得含 `awards`。
- `icon_token`、`winning_table` 是只读信息，不得写回。

### 源文件 `references/form-share.md`

# 表单分享、二维码与查询入口

## 目录

- [分享设置](#分享设置form-share-get--form-share-update)
- [分享二维码](#分享二维码form-share-qrcode-get--form-share-qrcode-download)
- [提交后查询页](#提交后查询页form-query-page-get--form-query-page-create)

## 职责与阅读依赖

## 分享设置（+form-share-get / +form-share-update）

get 读取，update 修改。题目、显隐顺序、布局、二维码分别走 `+form-questions-*`、`+view-set-visible-fields`（见`可见题目与排序`（`form-questions.md`））、`+form-display-settings-*`、`+form-share-qrcode-*`。分享链接从命令响应读取，不得拼 URL。

### 分享设置参数

| 参数 | 命令 | 规则/值 |
|---|---|---|
| `--base-token` | 两条 | 必填；Base；string |
| `--table-id` | 两条 | 必填；Table；string |
| `--form-id` | 两条 | 必填；表单 ID；string |
| `--enabled` | update | 后四项必须且只能传一项；总开关；bool |
| `--access-scope` | update | 同上；`invite` 仅受邀者 / `tenant` 组织成员 / `anyone` 持链接者 |
| `--allow-anonymous` | update | 同上；身份是否匿名；bool |
| `--require-login` | update | 同上；提交前是否登录；bool |

### 登录、匿名与系统创建人

`--allow-anonymous` 与 `--require-login` 独立，改一项不改另一项。只有登录且非匿名提交时，`created_by` 承接真实身份；免登录或匿名提交只记录“访客 12345”类访客身份，不能标识真人。身份收集与自填身份处理见 `Scene 的身份方案`（`form.md`）。

### 分享布尔参数的等号写法

`--enabled`、`--allow-anonymous`、`--require-login` 必须用等号，如 `--enabled=true`、`--require-login=false`。空格形式在请求前报 `positional arguments are not supported (got ["true"]); pass values via flags`（括号显示所传值），不改设置；保留原值移到等号后，不得把 `false` 改成 `true`。非布尔 flag 可用空格或等号。

### 分享设置示例

```bash
lark-cli base +form-share-get --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>"
lark-cli base +form-share-update --base-token "<base_token>" --table-id "<table_id>" --form-id "<form_id>" --enabled=true
```

update 是 PATCH：只发送显式字段，其他字段不变。`enabled`、`access_scope` 在顶层，另两项在 `settings`；以下为独立 JSON，不得合并发送：

```jsonc
{"enabled":true}
{"access_scope":"anyone"}
{"settings":{"allow_anonymous":true}}
{"settings":{"require_login":false}}
```

get 回显分享状态、访问范围、settings 和分享链接。更新响应不含交付所需的 `share_url`、结果未知或用户明确要求核验时再 get。父级 `base --help` 未列命令时，用 `+form-share-get --help`、`+form-share-update --help` 核对，不得据父级帮助判定不存在。

### 分享设置错误与重试

| 情况/表现 | 动作 |
|---|---|
| 多项：`share update accepts exactly one field; do not combine --enabled, --access-scope` | 拆成多条依次执行 |
| 无项：`exactly one share field must be provided` | 补一个待改 flag |
| 布尔空格形式：`positional arguments are not supported (got ["true"])` | 保留原值，改用等号 |
| `--access-scope` 非枚举值；本地拒绝 | 只用 `invite` / `tenant` / `anyone` |

## 分享二维码（+form-share-qrcode-get / +form-share-qrcode-download）

### 二维码前置：分享必须已开启

命令只读，不开启分享；未开启返回 `invalid_request`。先用 share-get 查状态；仅获 `Scene 分享决策`（`form.md`）授权时用 share-update `--enabled=true` 开启。

### 二维码参数与路径限制

| 参数 | 命令 | 规则 |
|---|---|---|
| `--base-token` / `--table-id` / `--form-id` | 两条 | 均必填；Base / Table / 表单 ID |
| `--output` | download | 可选；文件或目录；省略则按返回的 `file_name` 写当前目录，目录则拼 `file_name` |
| `--overwrite` | download | 可选；默认 `false`；覆盖同名文件 |

`--output` 只能位于当前工作目录、`/tmp`、`<用户目录>/files` 内。

### 二维码返回结构

```json
{"share_url":"<validated-url>","file_name":"form-vewForm-qrcode.png","mime_type":"image/png","content_base64":"iVBORw0KGgo..."}
```

```json
{"saved_path":"/tmp/form-qrcode.png","file_name":"form-qrcode.png","mime_type":"image/png","size_bytes":4213,"share_url":"<validated-url>"}
```

### 二维码落盘前的三道校验

1. `mime_type` 必须为 `image/png`。
2. `content_base64` 必须能 Base64 解码。
3. 解码结果必须以 PNG 头 `\x89PNG\r\n\x1a\n` 开头。

### 二维码校验与落盘恢复

| 情况/表现 | 动作 |
|---|---|
| 未开分享：`invalid_request` | 按前置处理；本命令不自动开启 |
| 非法 PNG：`invalid_response`，未写文件 | 重试；连续失败则上报，不得手工拼 base64 落盘 |
| output 越出白名单，未写文件 | 改到当前目录、`/tmp` 或 `<用户目录>/files` |
| `/tmp/qr` 等不存在目录被当作文件，生成无 `.png` 后缀文件 | 先建目录或以分隔符结尾（`/tmp/qr/`）；只有已存在的路径才识别为目录 |
| 同名：`output file <path> already exists`，未写文件 | 默认换 output；仅用户确认替换后加 overwrite。省略 output 时服务端名称重复必冲突，须显式换路径 |
| file provider 不支持独占提交：`cannot commit files exclusively`，未发请求 | 换路径无效；用户同意覆盖则加 overwrite，否则换环境 |
| 权限、磁盘满等本地写入失败，未写文件 | 换可写且空间足的 output 重跑；GET 重发无副作用 |

写盘失败不代表二维码、分享开关或接口权限异常；换 output 重跑 download，不得改用 get 取 base64 自行写盘。

## 提交后查询页（+form-query-page-get / +form-query-page-create）

查询页供提交者回查内容，由查询视图承载，ID 即 `query_view_id`；每表单最多关联一个。get 读取，create 新建或恢复关联。查询页不设置修改提交权限，修改权限用`提交设置`（`form-settings.md`）的 `allow_modify_submission`。

### 查询页参数

| 参数 | 命令 | 规则 |
|---|---|---|
| `--base-token` / `--table-id` / `--form-id` | 两条 | 均必填；Base / Table / 表单 ID |
| `--query-view-id` | create | 可选；省略则发 `{}` 新建，传已有非空 ID 则恢复关联；空串被本地拒绝并提示省略，不发请求 |

### 查询页首次创建与关联恢复

首次尝试前先 get；仅 `configured=false` 且 `query_view_id=null` 时执行无 ID 的 create。`configured=true` 时沿用已有 ID，不重复创建。已尝试且失败时，按[部分成功与未知状态恢复](#查询页部分成功与未知状态恢复)处理：有恢复 ID 就原样带回，不得套用首次创建许可。

### 查询页返回结构

```jsonc
{"query_view_id":"vewQuery","configured":true}
{"query_view_id":null,"configured":false}
{"query_view_id":"vewQuery","configured":true,"reused":false}
```

### 查询页部分成功与未知状态恢复

```text
error.value={"completed_steps":["create"],"failed_step":"associate","query_view_id":"vewQuery"}
```

错误信封无 `data`：服务端 `data` 在错误分支丢弃，这些键从服务端 `data.error.value` 摘入 `hint`。解析 `error.value=` 后的 JSON。

| 字段/枚举 | 含义 |
|---|---|
| `query_view_id` | 已建视图 ID；重试时原样传给 `--query-view-id` |
| `completed_steps` | 已完成步骤列表 |
| `failed_step` | 失败步骤；顺序仅为 `create` 创建、`associate` 关联、`readback` 回读校验 |

| 判定 | 动作 |
|---|---|
| `failed_step=associate` 或 `readback` | 视图已建，必须带 ID 重试 |
| `failed_step=create` 且无 ID | 才能用空 POST 重建 |
| 有 ID、无 `failed_step` | 必须带 ID；恢复标识过长会退化为仅此键，按有无 ID 判定 |
| 超时/网络错误、无服务端错误体，hint 无 `error.value=` | 状态未知，不得空 POST；先 get，如实告知用户，由用户决定。即使 `configured=false` 也不能证明未建，不得自动新建 |

任何情况都不得先删再建。状态未知时仅 get 读现状，首次创建许可不适用。

### 源文件 `references/permission-access-request.md`

# 高级权限访问申请命令

## 申请身份与阅读依赖

## 命令示例

```bash
lark-cli base +advperm-apply --base-token "<base_token>" --message "Please grant access to review this Base" --as user
```

## 提交结果

### 源文件 `references/permission-commands.md`

# 高级权限模式命令

## 适用范围与阅读依赖

## 命令、状态与边界

| 操作 | 命令 | 返回与边界 |
|---|---|---|
| 查询高级权限状态 | `+base-get` | 读取 `data.base.is_advanced` |
| 开启高级权限 | `+advperm-enable` | 调用者必须是 Base 管理员 |
| 关闭高级权限 | `+advperm-disable` | 高风险写入；现有自定义角色会失效 |

### 源文件 `references/permission-role-commands.md`

# 高级权限角色管理命令

## 适用范围与阅读依赖

## 命令与适用范围

|命令|规则|
|---|---|
|`+role-list`|角色摘要|
|`+role-get`|完整配置；更新/删除判断前读取|
|`+role-create`|仅 `custom_role`；先读`配置协议`（`permission-role-config.md`）|
|`+role-update`|按[合并规则](#读取与更新角色)提交|
|`+role-delete`|仅自定义角色|
|`lark-cli drive +member-list/add/remove`|按`系统角色协作者`（`permission-role-members.md`）管理系统编辑者/阅读者|

## 角色 JSON 输入

JSON 输入方式以具体子命令的 `--help` 为准。默认用内联 JSON；只有该命令明确支持时才用文件或 stdin。记录命令的 `@file` 写法不适用于角色命令；`@` 被当作 JSON 字面量拒绝时，先改输入方式再重试。

## 角色读取结果

`+role-list` 含系统/自定义角色摘要，`+role-get` 返回完整配置。list/get/create 的 `data.data` 是字符串化 JSON：jq 用 `fromjson`，Python 用 `json.loads`；不得把包装层/字符串当角色对象。

```bash
--jq '.data.data | fromjson | .base_roles[] | fromjson | {role_id,role_name,role_type}'
```

## 读取与更新角色

先用 `+role-get` 读取当前 `role_name`、`role_type`、权限结构。`+role-update` 必带前两项和 `--yes`；仅传 `table_rule_map` 报 `API error [1]`。

1. 未传的 `base_rule_map`、`table_rule_map`、`dashboard_rule_map`、`docx_rule_map` 等模块不变。
2. `table_rule_map` 按表增量合并：未传表不变；所传 `table_rule_map.<table>` 整体替换，不递归合并。
3. 读取、修改、提交目标表完整 `TableRule`；无需带其他表。

`+role-delete` 仅删自定义角色；系统角色可在权限上限内调整，不可删除。

## 常用示例

数据表、字段、记录、仪表盘、文档、筛选权限见`角色配置协议`（`permission-role-config.md`）。改名用 `+role-update --role-id "<role_id>" --yes`，保留类型：`--json '{"role_name":"负责人","role_type":"custom_role"}'`。

### 从零建角色的命令序列

```bash
lark-cli base +base-get --base-token "<base_token>" --as user --jq '.data.base.is_advanced'
lark-cli base +advperm-enable --base-token "<base_token>" --as user # 仅 is_advanced=false；不收 --yes
lark-cli base +role-create --base-token "<base_token>" --as user \
  --jq '.data.data | fromjson | .role_id' \
  --json '{"role_name":"负责人","role_type":"custom_role","base_rule_map":{"copy":false,"download":false},
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +role-update --base-token "<base_token>" --role-id "<role_id>" --as user --yes \
  --json '{"role_name":"负责人","role_type":"custom_role","table_rule_map":{"客户表":{"perm":"no_perm"}}}'
# 仅用户点名具体人员时添加；当前用户是 Base Owner，不能加入自定义角色（返回 MsgCannotSpread）
# lark-cli base +role-member-add --base-token "<base_token>" --role-id "<role_id>" --user-id "<点名人员的 open_id>" --as user
```

`+role-create` 报 `API error [1]` 的实测原因：
- `table_rule_map`、`dashboard_rule_map` 或 `field_perms` 引用了不存在的表名、看板名、字段名（表要用名字，不用 table_id）；
- `perm` 取了非法值；
- 表项缺 `perm`、`view_rule`、`record_rule`、`field_rule` 中任一项（`read_only` 也要齐全）；
- 角色名与已有角色重复。

提交前用 `+table-list`、`+dashboard-list`、`+field-list` 取真实名字，用 `+role-list` 查重名。实测不会触发：`perm:"manage"`、真实看板的 `dashboard_rule_map`、`specify` 仅列部分字段、省略 `base_rule_map`。

无 `+permission-*`、`+advperm-get`。加成员仅有 `--user-id`/`--department-id`/`--chat-id`；用户点名人员才执行；搭建系统只建角色不加人。

### 源文件 `references/permission-role-config.md`

# 高级权限角色配置契约

## 目录

## 职责与阅读依赖

`+role-create`、`+role-update` 构造 `AdvPermBaseRoleConfig --json`，`+role-get` 读取。先读`JSON 输入`（`permission-role-commands.md`）和`更新语义`（`permission-role-commands.md`），确定默认权限、`field_perms` 目标态。

## 顶层结构 (AdvPermBaseRoleConfig)

```
{"role_name":"角色A","role_type":"custom_role","base_rule_map":{"copy":false,"download":false},"table_rule_map":{},"dashboard_rule_map":{},"docx_rule_map":{}}
```

- 必填：非空 `role_name`(string)、`role_type`(string，[RoleType](#角色类型-roletype))。
- `base_rule_map`(map\<string,bool\>)：Base 级权限；新建必填，更新按需。
- 选填：`table_rule_map`(map\<string,TableRule\>，表名为键)、`dashboard_rule_map`(map\<string,DashboardRule\>，仪表盘名为键)、`docx_rule_map`(map\<string,DocxRule\>，仅单品模式，文档名为键)。

## 角色类型 (RoleType)

- `editor`：系统编辑者；仅 `+role-update`；权限可改，受高级权限能力封顶。
- `reader`：系统阅读者；仅 `+role-update`；任一权限不得超过仅可阅读，不得编辑、新增、删除。
- `custom_role`：自定义角色；`+role-create` 仅支持此值；`+role-update` 支持。

## Base 级权限 (BaseRuleMap)

必填性见[顶层结构](#顶层结构-advpermbaseroleconfig)；更新省略模块即保留，见`更新协议`（`permission-role-commands.md`）。下例非默认值。

```
{"base_rule_map":{"copy":true,"download":false}}
```

## 数据表权限 (TableRule)

普通 `edit` 默认允许新增、删除记录和管理视图，使用下列完整结构。仅明确禁止时才把 `record_operations` 收窄为 `[]` 或 `allow_edit` 设为 `false`。

```
{
  "table_rule_map": {
    "订单表": {
      "perm": "edit",
      "view_rule": {"allow_edit":true,"visibility":{"all_visible":true}},
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

- `manage`（可管理）/`no_perm`（无权限）：后端不要求三项嵌套规则，不得为校验补造；`no_perm` 不得设置视图、记录、字段权限。
- `edit`（可编辑）：三项必须完整，缺一即失败；默认按上例，明确限制才收窄。
- `read_only`（仅可阅读）：三项必须完整；用 `allow_edit:false`、`record_operations:[]`、全部可见、`field_perm_mode:all_read`。

`+role-update` 按`完整单表更新协议`（`permission-role-commands.md`）提交；TableRule 不是递归合并补丁。

### 视图权限 (ViewRule)

```
{"view_rule":{"allow_edit":true,"visibility":{"all_visible":false,"visible_views":["表格视图","看板视图"]}}}
```

`allow_edit`(bool) 允许增删改视图：`edit` 默认 `true`，`read_only` 或明确禁止时为 `false`。`visibility`(object) 必填；其 `all_visible`(bool) 表示是否全部可见，`visible_views`([]string) 填视图名称而非 view ID，且 `all_visible=false` 时至少一个。

`view_rule` 必须含 `allow_edit`、`visibility`，缺一即失败；全部可见也写 `"visibility":{"all_visible":true}`。管理指定视图：`allow_edit:true`、`all_visible:false` 并列出视图。`biz_type=query_form_view` 不得放入 `visible_views`，不能配置可见性。

### 字段权限 (FieldRule)

```
{"field_rule":{"field_perm_mode":"specify","field_perms":{"金额":"edit","日期":"read","状态":"no_perm"},"allow_edit_and_modify_option_fields":[],"allow_edit_and_download_file_fields":[]}}
```

#### 字段类型与同步表限制

- 按字段操作接口返回的真实 `type` 校验，不按名称猜测。
- 系统字段及 `formula`、`lookup`、`auto_number` 只能为 `read` 或 `no_perm`，不得为 `edit` 或 `create`。
- `field_perms` 必须包含除 4 个系统字段外的所有字段。
- 同步表（`is_sync=true`）的字段不得为 `edit` 或 `create`。

#### 选项与附件权限字段

- `allow_edit_and_modify_option_fields` 仅支持 `select`；无获授权字段时必须为 `[]`。
- `allow_edit_and_download_file_fields` 仅在 `field_perm_mode=specify` 时设置；无对应授权时省略。

#### 新增记录与部分字段持续编辑的组合

```
{"perm":"edit","record_rule":{"record_operations":["add"]},"field_rule":{"field_perm_mode":"specify","field_perms":{"状态":"create","金额":"edit","日期":"edit","自动编号":"read"},"allow_edit_and_modify_option_fields":[]}}
```

### 记录权限 (RecordRule)

下例兼作 FilterRuleGroup/FilterRule/Filter 结构；完整 TableRule 仍须满足[必填约束](#数据表权限-tablerule)。

```
{
  "record_rule": {
    "record_operations": ["add"],
    "edit_filter_rule_group": {"conjunction":"and","filter_rules":[{"conjunction":"and","filters":[{"field_name":"状态","operator":"is","filter_values":["完成"]}]}]},
    "other_record_all_read": true
  }
}
```

- `record_operations`([]string)：仅 `TablePerm=edit`；`add`=新增，`delete`=删除。
- `edit_filter_rule_group`(FilterRuleGroup)：可编辑范围；全部记录时为空。
- `other_record_all_read`(bool)：全部可读为 `true`，否则 `false`。
- `read_filter_rule_group`(FilterRuleGroup)：仅阅读与编辑范围不同时设置，且要求 `other_record_all_read=false`。

#### 记录操作与同步表限制

- `perm=read_only` 时，`record_operations` 只能为空。
- 同步表（`is_sync=true`）严禁新增、删除记录。

#### 可读范围字段

阅读与编辑范围相同：不得额外生成 `read_filter_rule_group`，设 `other_record_all_read=false`、`read_filter_rule_group=null`；不同时按上表设置。

### 筛选条件 (FilterRuleGroup)

#### 可筛选字段与条件范围

| 项目 | 范围 |
|---|---|
| 条件含义 | 为本人、等于、不等于、大于、大于等于、小于、小于等于、包含、不包含、为空、非空 |
| 支持类型 | 数字、货币、评分、进度、单选、多选、阶段、人员、创建人，以及结果为这些类型的公式、查找引用 |
| 不支持类型 | 文本、日期、复选框、电话、链接、邮箱、附件、关联字段 |

#### 请求结构与字段

- FilterRuleGroup：必填 `conjunction`(string，`and`/`or`)和 `filter_rules`([]FilterRule)。
- FilterRule：`conjunction`(string，选填 `and`/`or`，默认 `and`)；`filters`([]Filter，必填)。
- Filter 必填：`field_name`(string，仅 `can_filter=true`；当前用户类条件按 API 返回结构)、`operator`(string，见下表)。
- Filter 选填：`field_type`(string，按 `+field-list`/字段接口 `type` 判断；常见 `select`、`user`、`created_by`、`number`、部分 `formula`/`lookup`)；`is_invalid`(bool，条件是否无效)。
- Filter 条件字段：公式/引用必须填 `reference_type`(string)，其他字段不得填；`field_ui_type`(string) 有值时必须填；`filter_values`([]string) 在 `isEmpty`/`isNotEmpty` 和 `user` 时不设置，其他必须设置，选项填 `name`。

#### 字段类型与筛选算子的强约束关系

- `user`/`created_by`：仅用 `contains`，不得用 `is`、`isNot` 等精确匹配；这是当前成员匹配，省略 `filter_values`，不得填姓名或用户 ID；回读可能为 `null`。
- 只有上述类型正确、回读 `is_invalid=false`，且无 `other_record_all_read=true` 或其他全表读取规则覆盖，才能证明当前成员隔离。
- `select`（`multiple=false`）：单一选项等于/不等于必须用 `is`/`isNot` 且只能一个值；匹配多个选项集合必须用 `contains`/`doesNotContain`，多值为“或”。
- `select`（`multiple=true`）：`is`/`isNot` 可填多个选项；`is` 加 A、B 表示同时包含 A 和 B（A&B），不是 A 或 B。
- “包含任一”用 `contains`，或拆成多个 `is` 条件并设 `filter_rules.conjunction=or`。`contains`/`doesNotContain` 多值按任一匹配；“等于 A 或 B”拆成多条条件并用“或”。

#### 百分比字段

#### 筛选字段的 field_perms 权限约束

- 除系统字段外，筛选字段不得遗漏，至少为 `read`；筛选不要求字段只读。
- 当且仅当 `record_operations` 含 `add` 时，筛选字段至少为 `create`，保证新增时可写；仅可阅读不触发此下限。
- 不得取消或降低上述系统下限。`edit` 不是筛选机制强制下限，是否可编辑按权限目标决定；此下限不构成额外授权。

## 仪表盘权限 (DashboardRule)

```
{"dashboard_rule_map":{"数据看板":{"perm":"read_only"},"内部看板":{"perm":"no_perm"}}}
```

## 文档权限 (DocxRule)

```
{"docx_rule_map":{"文档A":{"perm":"edit","allow_download":true},"文档B":{"perm":"read_only"}}}
```

`perm`(string) 必填：`edit`=可编辑，`read_only`=仅可阅读，`no_perm`=无权限。`allow_download`(bool) 选填，表示是否允许下载/导出。

### 源文件 `references/permission-role-members.md`

# 角色成员与系统角色协作者

## 适用范围与阅读依赖

- 自定义：`base +role-member-*` 仅管 `role_type=custom_role`；须开启高级权限，用当前环境用户凭证且为 Base 管理员。
- 系统编辑者／阅读者：Drive/CCM 分享；`drive +member-list/add/remove` 按分享权限处理，无需 Base 管理员或高级权限。

## 自定义角色成员

### 参数与命令示例

`--user-id`、`--department-id`、`--chat-id` 可重复、可组合；每次 1–100 个成员，按类型和 ID 去重。

```
lark-cli base +role-member-list --base-token "<base_token>" --role-id "<role_id>" --page-size 50 --as user
lark-cli base +role-member-add --base-token "<base_token>" --role-id "<role_id>" --user-id "<user_open_id>" --department-id "<department_open_id>" --chat-id "<chat_open_id>" --as user
lark-cli base +role-member-remove --base-token "<base_token>" --role-id "<role_id>" --chat-id "<chat_open_id>" --as user --yes
```

### 返回与分页

检查 `data` 的 `items`、`has_more`、`page_token`，把游标传给下一页 `--page-token`；游标缺失或重复时停止翻页。

### 成员写入结果

- `failed_members` 非空即部分失败（HTTP 可成功）：stdout 为 `ok:false`、退出码非零，保留逐成员结果；其 `result_code` 是处理结果，其他成员可能已写入。
- 被拒绝且无 `failed_members` 时按普通错误处理；成功无内容时 `data` 为 `{}`。
- `+role-member-list` 返回成员清单，`+role-get` 不返回。

## 系统角色协作者

高级权限角色按返回的 `role_type` 判定，不得按显示名。编辑者（Editor）→`--perm edit`；阅读者（Reader）→`--perm view`。

确认目标后，`--member-type`：用户 `openid`、群聊 `openchat`、部门 `opendepartmentid`；部门须用户身份；批量添加至多 10 个同类型 ID，每次移除一个。

```
lark-cli drive +member-list --token "<base_token>" --type bitable --as user
lark-cli drive +member-add --token "<base_token>" --type bitable --member-type openchat --member-id "<chat_open_id>" --perm view --as user --yes
lark-cli drive +member-remove --token "<base_token>" --type bitable --member-type openchat --member-id "<chat_open_id>" --as user --yes
```

部分成功、结果未知、需要确认权限隔离或用户明确要求时，再用 `drive +member-list` 读取。

### Wiki 内 Base 的范围

用 Wiki 节点 token、`--type wiki`。只涉及该 Base 时，列出／添加／移除必须显式传 `--perm-type single_page`；添加／移除默认 `container`，会影响子页面。

参数和错误处理以 lark-drive Skill 中 `drive +member-list`／`+member-add`／`+member-remove` 的说明为准。

### 源文件 `references/permission-role-share.md`

# 系统角色分享授权命令

## 作用与前置条件

## 查询与修改

```bash
lark-cli base +advperm-share-get --base-token "<base_token>" --as user
lark-cli base +advperm-share-update --base-token "<base_token>" --enable-share=false --as user
```

`--enable-share=true` 表示允许分享授权，`--enable-share=false` 表示禁止分享授权。

### 源文件 `references/plugin-search.md`

# Base 插件搜索

使用 `lark-cli base +plugin-search` 在当前用户可见范围内只读搜索已有 Base 插件，并向用户推荐可满足其业务需求的候选。

## 使用边界

- 适用于查找多维表格三方扩展能力（插件能力），包括数据连接器插件、侧边栏插件、字段捷径插件、工作流插件和仪表盘插件。
- 搜索是全局能力发现，不绑定具体 Base，不需要 `base_token`；不要为了搜索先调用 `+url-resolve`、`+title-resolve` 或猜测一个 Base。

## 准备输入

1. 从用户需求中提取与插件能力有关的部分。可以保留理解需求所需的非敏感业务概念、字段含义或脱敏示例，但不要直接带入原始记录值、批量数据、访问凭证、用户信息或其他敏感数据。
2. 根据用户意图选择一个或多个插件类型；无法判断时省略 `--plugin-types`，搜索全部支持类型。
3. 根据需要设置返回数量；`--limit` 表示单次搜索期望返回的最大候选数，范围为 1～20，默认 10。

| 用户意图 | `--plugin-types` |
|---|---|
| 外部系统导入、同步、周期拉取 | `data_connector` |
| 侧边栏插件 | `side_view` |
| 字段捷径插件、公式模板、AI 字段 | `field_shortcut` |
| 工作流或自动化节点插件 | `workflow` |
| 仪表盘插件 | `dashboard_widget` |

## 改写查询

1. **消解指代：** 结合最近一轮与搜索有关的上下文，找出“这个”“刚才那个”“能直接写进字段吗”等表达实际指向的产品、对象或能力。

根据该需求，将 `--plugin-types` 设为 `field_shortcut`。

每条查询必须满足以下约束：

同一业务目标涉及多类能力时，可以为 `--plugin-types` 传入多个类型。彼此独立的需求分别搜索，不把无关需求拼成长查询。

## 执行搜索

```bash
lark-cli base +plugin-search \
  --keyword "<改写后的检索词>" \
  --plugin-types data_connector \
  --limit 10 \
  --as user
```

- 只有一个类型时传单个值；多个类型使用英文逗号分隔或重复 `--plugin-types`。
- 搜索全部类型时省略 `--plugin-types`。
- `--keyword` 传改写后的单条查询，不传整段对话或原始长文本。
- 本 VM 构建只使用 `--as user`；不要切换成其他身份绕过可见范围或权限拒绝。

## 理解和合并结果

```json
{
  "ok": true,
  "identity": "user",
  "data": {
    "partial": true,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
        "plugin_id": "anycross_3025843a23ecadd5",
  }
}
```

| 字段 | 含义 |
|---|---|
| `ok` | 命令是否执行成功。 |
| `identity` | 本次调用使用的身份。 |
| `data` | 插件搜索结果。 |
| `data.partial` | 是否只有部分召回结果可用；`true` 表示至少一路召回失败，`false` 表示本次召回完整。 |
| `data.items` | 服务端已经融合并排序的候选插件数组；数组顺序就是服务端返回顺序。 |
| `data.items[].plugin_id` | 插件标识，用于识别插件以及跨查询结果去重。 |
| `data.items[].plugin_type` | 插件类型，对应请求中的 `--plugin-types` 枚举。 |
| `data.items[].name` | 插件名称。 |
| `data.items[].description` | 插件的简短描述。 |
| `data.items[].developer` | 插件开发者名称。 |
| `data.items[].introduction` | 插件的详细介绍。 |
| `data.items[].is_official` | 是否被标记为官方插件。 |
| `data.items[].is_featured` | 是否被标记为精选插件。 |
| `data.items[].detail_url` | 插件详情页链接，可能为空或缺失。 |

1. 保留每次调用中服务端给出的 `data.items` 顺序，不再排序。
2. 合并多次查询结果时，按 `plugin_id` 去重，并保留插件首次出现时的相对顺序。
3. 向用户推荐候选时，若 `detail_url` 非空，可以将插件名称渲染为该链接，或单独附上“查看详情”；字段缺失或为空时省略，不自行拼接或猜测链接。
4. `data.partial=true` 表示本次结果不完整，但已经返回的候选仍可使用；即使 `data.items` 为空，也不能据此断定没有匹配插件。
5. `data.items` 为空时，可以保留核心产品、对象和动作，去掉次要约束后放宽一次查询；仍为空则停止继续扩写。

### 源文件 `references/query-dsl.md`

# 数据查询 JSON DSL 契约

## 目录

- [限制](#限制)
- [调用与参数](#调用与参数)
- [维度行与记录身份](#维度行与记录身份)
- [坑点](#坑点)

## 职责与前置条件

本页定义 `+data-query` 的 DSL、字段类型、操作符、参数、返回和局部错误诊断。先由 `Query`（`query.md`） 确定选路和结构前置；本页不授权回退或重试。

## 限制

| 项 | 约束 |
|---|---|
| 权限 | 普通多维表格需文档阅读权限；高级权限多维表格需文档管理员的 FA（Full Access）；不足时返回权限错误 |
| 精度 | 数值聚合有精度限制；成功不代表满足精确十进制。复算触发、取数权限由 `Query`（`query.md`） 决定；误差、Decimal 输入、舍入见 `复算方法`（`shared-statistics-rules.md`） |
| 执行端 | 云端执行 `filters`、`dimensions`、`measures`、`sort`、`pagination.limit`；limit 限制云端结果，不是本地分页扫描 |

## 调用与参数

URL 形如 `https://example.feishu.cn/base/<base_token>?table=<block_id>`。`table=` 是 Base 顶层块，可能为数据表、仪表盘、工作流、文件夹或文档，不得直接当数据表 ID。执行：

```bash
lark-cli base +url-resolve --url "<url>" --as user
```

以返回的 `base_token` 作 `--base-token`。仅当 `block_type=table` 时，以 `table_id` 作 `tableId`；其他类型按 `hint.next_step` 处理；仅有中性 `block_id` 时，用 `+base-block-list` 确认类型并选表。

| 参数 | 必填 | 说明 |
|---|---|---|
| `--base-token <token>` | 是 | Base Token（`base_token`） |
| `--dsl <json>` | 是 | LiteQuery Protocol JSON DSL |

## 常用聚合与示例

### 聚合选择与高频限制

- 聚合名只能是 `sum`、`avg`、`min`、`max`、`count`、`count_all`、`distinct_count`，不用 `average`、`distinct count` 等自然语言别名。
- 分类记录数用 `count_all`，包括分类字段为空的记录；字段非空数才用 `count`。状态为 `Done` 和空值各一条时，两组记录数均为 1；`count(状态)` 对空值组为 0，不代表该组无记录。
- 日期字段只支持 `is`、`isEmpty`、`isNotEmpty`、`isGreater`、`isLess`，不用 `isGreaterEqual` / `isLessEqual`。
- 获准全量原始导出时按 `Record 输出契约`（`record-read.md`）：优先 NDJSON；选 JSON 矩阵才用 JSON 分页规则。输出形式不改变选路或回退条件。

### 常用示例

```bash
lark-cli base +data-query --base-token "<base_token>" \
  --dsl '{"datasource":{"type":"table","table":{"tableId":"<table_id>"}},"dimensions":[{"field_name":"状态","alias":"status"}],"measures":[{"field_name":"状态","aggregation":"count_all","alias":"count"}],"shaper":{"format":"flat"}}'
```

```bash
lark-cli base +data-query --base-token "<base_token>" \
  --dsl '{"datasource":{"type":"table","table":{"tableId":"<table_id>"}},"dimensions":[{"field_name":"负责人","alias":"owner"}],"measures":[{"field_name":"金额","aggregation":"sum","alias":"total"}],
  "filters":{"type":1,"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":["Done"]}]},"sort":[{"field_name":"total","order":"desc"}],"pagination":{"limit":10},"shaper":{"format":"flat"}}'
```

```json
{"datasource":{"type":"table","table":{"tableName":"订单表"}},"measures":[{"field_name":"金额","aggregation":"sum","alias":"total"}]}
```

```json
{"datasource":{"type":"table","table":{"tableId":"<table_id>","viewId":"<view_id>"}},"dimensions":[{"field_name":"状态","alias":"status"}]}
```

## API 入参详情

`POST /open-apis/base/v3/bases/:base_token/data/query`；Path 参数 `base_token` 必填。路径不是 `bitable/v1`，用错版本号返回 `[2200] Internal Error`。

### Request Body — DSL 结构

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `datasource` | object | 是 | `type` 固定 `"table"`，含 `table` |
| `datasource.table.tableId` / `tableName` | string | 二选一 | 数据表 ID（如 `tblXXX`）/用户自定义显示名；不得混用 |
| `datasource.table.viewId` | string | 否 | 真实视图 ID；服务端合并筛选并限定记录范围 |
| `dimensions` | Dimension[] | 否* | GROUP BY；项含必填 `field_name:string`、可选 `alias:string` |
| `measures` | Measure[] | 否* | 项含必填 `field_name:string`、`aggregation:string`，可选 `alias:string` |
| `filters` | FilterGroup | 否 | WHERE |
| `sort` | Sort[] | 否 | 项含必填 `field_name:string`（字段名或 alias）、可选 `order`：`"asc"`（默认）/`"desc"` |
| `pagination` | object | 否 | `{"limit":N}`；N 为正整数，最大 5000，超限报错；省略用系统默认值；不支持 offset |
| `shaper` | object | 否 | 可省略；传入时必填 `format:"flat"`，返回扁平对象数组；不猜其他格式 |

### 聚合函数适用字段类型

| 聚合 | 类型/含义 |
|---|---|
| `sum` / `avg` | `number` |
| `min` / `max` | `number`、`datetime` |
| `count` | 全字段；非空值数 |
| `count_all` | 全字段；所有行数 |
| `distinct_count` | 全字段 |

### FilterGroup 与 Condition

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `type` | int | 是 | 固定 `1` |
| `conjunction` | string | 否 | `"and"` / `"or"`，默认 `"and"` |
| `conditions` | Condition[] | 否 | 条件列表 |
| `conditions[].field_name` | string | 是 | 字段名 |
| `conditions[].operator` | string | 是 | 见下列映射 |
| `conditions[].value` | string[] | 是 | 条件值；`isEmpty` / `isNotEmpty` 必须为 `[]` |

### 各字段类型的运算符与 value 格式

| 类型 | 非空运算符；value | 补充约束 |
|---|---|---|
| `text` | `is/isNot/contains/doesNotContain`；`["Hello"]` 仅 1 个；另支持空 | 不支持比较；覆盖 `style.type=plain`（默认）/`phone/url/email/barcode`；url 筛显示名称，不筛 URL |
| `number` | `is/isNot/比较`；`["23.4"]` 仅 1 个合法数字字符串；另支持空 | 覆盖 `plain`（默认）/`currency/progress/rating`；34%=0.34；rating 必须为整数 |
| `auto_number` | `is/isNot/contains/doesNotContain/比较`；`["00001"]` 仅 1 个；另支持空 | — |
| `select` | `is/isNot` 仅 1 个；`contains/doesNotContain` 可多个；另支持空 | 不支持比较；`multiple=false`（默认）为单选，`multiple=true` 为多选 |
| `user` / `created_by` / `updated_by` | `is/isNot/contains/doesNotContain` 均可多个；如 `["ou_aaa","ou_bbb"]`；另支持空 | 不支持比较；使用 `open_id`（`ou_`），接口自动转换 ID |
| `group_chat` | 同 user；如 `["oc_aaa","oc_bbb"]` | 不支持比较 |
| `link` | 同 user；如 `["recAAA","recBBB"]` | 不支持比较；传关联表 `record_id`；`bidirectional=true` 的双向关联规则相同 |
| `location` | `is/isNot/contains/doesNotContain`；full_address 字符串仅 1 个；另支持空 | 不支持比较和经纬度空间筛选；查城市/片区优先 `contains`，避免 `is` 匹配短地址词 |
| `checkbox` | 仅 `is`；`["true"]` / `["false"]` 仅 1 个 | 不支持其他运算符 |
| `attachment` | 仅空 | 不支持其他运算符 |
| `datetime` / `created_at` / `updated_at` | 仅 `is/isEmpty/isNotEmpty/isGreater/isLess`；见下节 | — |
| `formula` / `lookup` | 按结果类型套用本表 | 数字→number；日期→datetime；单选→select |

#### `datetime` / `created_at` / `updated_at`

| 关键字 | 含义；value | 运算符 |
|---|---|---|
| `ExactDate` | 精确日期；`["ExactDate","1773187200000"]`（毫秒时间戳） | `is/isGreater/isLess` |
| `Today` / `Tomorrow` / `Yesterday` | 今天/明天/昨天；如 `["Today"]` | `is/isGreater/isLess` |
| `CurrentWeek` / `LastWeek` / `CurrentMonth` / `LastMonth` | 本周/上周/本月/上月；如 `["CurrentMonth"]` | 仅 `is` |
| `TheLastWeek` / `TheNextWeek` / `TheLastMonth` / `TheNextMonth` | 过去/未来七天、过去/未来三十天；如 `["TheLastWeek"]` | 仅 `is` |

- `ExactDate` 筛选时转为文档时区当天零点，跨时区可能偏移一天；不用“边界减 1 毫秒”猜测修复。
- 连续窗口按文档时区表达，不把 UTC 零点当本地边界。`isGreater` / `isLess` 是开区间；`> start` 且 `< next_start` 不等于 `[start,next_start)`，会排除起始边界记录。
- 本月、上月等受支持的完整日历范围用对应范围关键字和 `is`。
- 仅当所有候选值均为日期粒度零点值时，左边界可外移至前一天零点，右边界保持下一窗口起始日零点；含具体时刻时左移会混入前一天记录，不得套用。
- 日期无 `isGreaterEqual`。未验证等价表达前，不把两个开区间称为完整月份。由 Query 判断等价查询或完整原始值复算路径，否则报告边界限制；SQL 已失败时不得循环回退 SQL。

```json
{"type":1,"conjunction":"and","conditions":[{"field_name":"日期","operator":"isGreater","value":["ExactDate","<前一天文档时区零点毫秒>"]},{"field_name":"日期","operator":"isLess","value":["ExactDate","<下一窗口起始日文档时区零点毫秒>"]}]}
```

## CLI 出参详情

成功响应写 stdout，信封为 `{ok,identity,data}`。失败退出码非零；typed 错误写 stderr，信封为 `{ok:false,identity,error}`，`error` 在顶层。

```json
{"ok":true,"identity":"user","data":{"main_data":[{"status":{"value":"Done"},"count":{"value":1}}]}}
```

```json
{"ok":false,"identity":"user","error":{"type":"api","subtype":"unknown","code":800004006,"message":"...does not exist in table schema","hint":"...","log_id":"..."}}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `ok` | bool | 是否成功 |
| `identity` | string | `user` / `bot` |
| `data.main_data` | []object | 成功结果行；未做输出投影也从此读取 |
| 行的 key | string | DSL alias；省略 alias 时为自动列名 |
| 行的 value | CellValue | `{"value":...}`；展示值（人员名称、选项名称、格式化日期等）或数值 |
| `error` | object | typed 错误：`type/subtype/code/message/hint/log_id` |

### 聚合成功但 measure 为 null

`ok=true` 只表示 DSL 已执行。聚合列 `{"value":null}` 常因字段真实类型或 formula / lookup 结果类型不适用于该聚合，例如对文本化百分比、lookup 文本、附件或关联字段做 `avg` / `sum`。不得立即全量导出或打开 help 试错；依次执行：

1. 用 `+field-list` 确认真实 `type`、`style.type`、formula 表达式、lookup 来源和聚合配置；已读且仍有效时复用。
2. 对照[聚合函数适用字段类型](#聚合函数适用字段类型)：`sum` / `avg` 只用于 number；`min` / `max` 用于 number 或 datetime；计数用 `count` / `count_all` / `distinct_count`。
3. 有语义等价的底层 number 或分子/分母时，记录真实来源和类型；number/progress 用底层比例（34%=0.34），不平均展示文本。

交 `Query`（`query.md`） 决定改写或读取原始记录；不得从成功、null 或相近字段推断零值、业务等价或回退授权。获准后按 `Record 分页与字段映射`（`record-read.md`） 读取。

## 维度行与记录身份

- 只传 `dimensions` 时返回按字段组合去重的维度行，不含 `record_id`，不等于逐条原始记录。
- 聚合或维度查询后需读取逐条记录时，先把业务编号字段作为 dimension，让 `+data-query` 返回可回查的业务 key。
- 超过 `pagination.limit` 或需全量原始记录时，不得把有限结果当全量；按已授权的 `Record 范围与分页`（`record-read.md`） 处理。默认页 Record 只能证明已读范围；云端聚合或本地复算由 Query 决定。

## 坑点

- `field_name` 必须与表中名称精确匹配并区分大小写；不得猜测。先执行 `lark-cli base +field-list --base-token <base_token> --table-id <table_id>`。

## 相关协议

## DSL 日期分段与均值核验

本节仅诊断已获准 DSL 路径，不授权回退或原始记录读取。

- 按 [datetime 边界协议](#datetime--created_at--updated_at) 构造连续日历窗口，使公共边界恰归一个分段。相邻开区间会同时漏掉公共边界；不得因共用分界日就判定无遗漏。分开处理日期零点值例外和含时刻字段。
  检查起点、公共边界、终点和空日期归属；不一致时交 Query 定向修正，证实覆盖前不得作全量结论。
- `avg` 已舍入且 `sum(field)`、`count(field)` 对应相同筛选和有效数值时，用二者之比恢复比较所需均值；count=0 时均值未定义；sum 也舍入时不能恢复原精度。将证据交 Query 判断是否触发完整原始值复算，本节不要求导出。

### 源文件 `references/query-sql.md`

# SQL 结构上下文与只读查询契约

本页只管参数、数据形状、技术限制，不另设口径或回退（归 `Query`（`query.md`））；参数细节以 `--help` 为准。

## +schema-context-get：结构上下文

需要 `base:table:read`：

```bash
lark-cli base +schema-context-get --base-token "<base_token>" --language zh --table-id "<tbl_a>" --table-id "<tbl_b>"
```

| 参数 | 含义 |
| --- | --- |
| `--base-token` | 用 `+url-resolve` 从链接解析；一次一个 Base |
| `--table-id` | 可选、可重复，最多 10 个，只取这些表的 DDL；相关表未知时不传（取整个 Base 后选表），已知时传全相关表 |
| `--language` | zh/en/ja，DDL 注释与报错语言 |

### 返回解读、复用与截断

- 读 `data.content`：每表一段 DDL，列含义看 COMMENT；视图、仪表盘段的 SQL 片段可复用。表名、字段名只用 DDL 里的并加双引号（`"订单"."记录 ID"`），不凭简称或先验猜。
- 用 PRIMARY KEY、UNIQUE、重复值注释、业务粒度区分记录键、实体键、展示属性：记录 ID 唯一不代表不同实体（如多期快照）；实体键不同的同名不合并；名称或少量样例不证明实体身份；未声明 UNIQUE 不证明有重复，无重复提示不证明名称唯一。
- 同任务内 Base、身份、结构未变且相关字段已覆盖就复用 Context；新增数据源、建表、加字段后必须重取。
- 截断时先 +table-list / +field-list 定位候选表，再重复传明确的 --table-id 重取，覆盖所需数据源与关联表，不静默漏表。
- 样例只用来理解字段，不代表值域；状态取值、空值、关联覆盖用只读 SQL 补证据。

## +data-sql-query：只读 SQL 查询

需要 `base:record:read`。SQL 写进允许目录的文件用 `--sql @query.sql`；无单引号的短 SQL 才直接 `--sql '...'`（不在 shell 单引号里用 `\'` 转义）；`--sql -` 读 stdin。CLI 成功后再按 `响应解析协议`（`shared-cli-invocation.md`） 解析。

```bash
lark-cli base +data-sql-query --base-token "<base_token>" --language zh --sql @query.sql
```

| 参数 | 含义 |
| --- | --- |
| `--base-token`、`--language` | 同 Context（`--language` 只影响报错语言） |
| `--sql` | 一条只读 `SELECT` / `WITH ... SELECT`，传法见上 |
| `--timeout-ms` | 可选，只控 SQL 执行阶段超时（毫秒），非整个请求总超时；非正数同不传 |

### 支持的语法与函数

标准 PostgreSQL 语法、单条只读查询；只用下表函数，表外视为不支持（被拒处理见 [返回与错误](#返回与错误)）。字段类型只有 TEXT、DOUBLE PRECISION、BOOLEAN、TIMESTAMP、TEXT[]。

未实现 DECIMAL/NUMERIC；DOUBLE PRECISION 聚合与舍入可能有误差，ROUND 或类型转换不是精度修复。精度复算的许可与方法见 `Query`（`query.md`）、`共享规则`（`shared-statistics-rules.md`）。

| 类别 | 写法 |
| --- | --- |
| 查询结构 | JOIN 只用 INNER/LEFT/RIGHT/CROSS JOIN ... ON；集合运算只用 UNION/UNION ALL；CTE 不递归 |
| 子查询 | 非相关子查询都可用（FROM 派生表、标量、IN/EXISTS）；相关子查询只支持单个等值键的 IN/EXISTS |
| 条件/转换 | CASE、COALESCE、NULLIF、GREATEST/LEAST、BETWEEN、IS [NOT] DISTINCT FROM、IN (...)、CAST/:: |
| 数值 | + - * /、ABS、ROUND、CEIL/FLOOR、MOD/% |
| 文本 | LIKE/ILIKE、\|\|、CONCAT、CONCAT_WS、LOWER/UPPER、TRIM、REPLACE、LENGTH |
| 日期 | '2025-01-01'::timestamp、NOW()/CURRENT_TIMESTAMP、DATE_TRUNC、EXTRACT/DATE_PART、TO_CHAR、± INTERVAL、EXTRACT(EPOCH FROM (a - b)) |
| 数组 | @>、<@、&&、CARDINALITY/ARRAY_LENGTH、下标 arr[1]、ARRAY_TO_STRING、ARRAY[...]、UNNEST（含 WITH ORDINALITY） |
| 聚合 | COUNT/COUNT(DISTINCT)、SUM/AVG/MIN/MAX、FILTER (WHERE ...)、ANY_VALUE、VAR_POP/VAR_SAMP、ARRAY_AGG |
| 窗口 | ROW_NUMBER/RANK/DENSE_RANK、LAG/LEAD、SUM/AVG/MIN/MAX/COUNT ... OVER (PARTITION BY ...)、命名 WINDOW |

### 返回与错误

- `data.columns` 按字母序（非 SELECT 顺序）；`data.rows` 每行「列名 → 值」，按列名取；同名列互相覆盖，表达式列要起别名。
- `data.row_count` 是本次结果行数（截断前），非源记录数或主体数（分组时数的是组，带 LIMIT 只描述该 SQL）；业务计数读显式 `COUNT(*)` / `COUNT(DISTINCT 业务键)` 列。
- `data.truncated` 超行上限（默认 2000）为 true，`rows` 只含前面的行；在 SQL 里聚合、加过滤，或 `ORDER BY "记录 ID" LIMIT 2000 OFFSET n` 翻页，不改原问题范围。

| 返回 | 处理 |
| --- | --- |
| ok=true 且 data.truncated=false | 核对 columns、rows、row_count；执行成功与结论成立分别验证；未截断不证明覆盖完整业务范围 |
| ok=false 且 data.truncated=true | 部分结果只作诊断，按上条补全 |
| stderr 普通失败 | 读实际 `error.message`；带 `建议：` 是编译器拒绝，据此改写，不原样重发；无具体原因先查是否超出 [支持的语法](#支持的语法与函数)，修正、重试、回退按有界恢复 |
| 字段缺失、结构异常、完整性无法确认 | 不下全局结论；失败、缺失、截断不当 0 |

LIMIT 可表达用户要的 TopN，不能把全量问题改成前 N 行；有效查询返回空集如实报“无符合条件的数据”，区别于执行失败。

### 字段来源与结果列

### 示例

```sql
CREATE TABLE "订单" ("记录 ID" TEXT, "订单号" TEXT, "客户" TEXT[], "状态" TEXT, "金额" DOUBLE PRECISION,
  "下单日期" TIMESTAMP, "负责人" TEXT, "负责人 ID" TEXT, "标签" TEXT[], PRIMARY KEY ("记录 ID"), UNIQUE ("订单号"));
COMMENT ON COLUMN "订单"."客户" IS '存放的是关联记录 ID，其关联到表 "客户" 的 "记录 ID" 字段';
COMMENT ON COLUMN "订单"."状态" IS '存储选项名称（待付款、已付款、已取消）';
CREATE TABLE "客户" ("记录 ID" TEXT, "行业" TEXT, PRIMARY KEY ("记录 ID"));
```

```sql
WITH "订单客户" AS (
  SELECT o."记录 ID" AS "订单记录", o."金额", c."客户ID"
  FROM "订单" AS o, UNNEST(o."客户") AS c("客户ID") WHERE o."状态" = '已付款')
SELECT k."行业", COUNT(DISTINCT oc."订单记录") AS "订单数", SUM(oc."金额") AS "金额"
FROM "订单客户" AS oc JOIN "客户" AS k ON k."记录 ID" = oc."客户ID"
GROUP BY k."行业" ORDER BY "金额" DESC;
```

**人员字段**（展示列存姓名，`"<字段> ID"` 伴生列存 user_id）按 user_id 分组或筛选，同名不同 ID 分开，姓名仅展示；**多选字段**（TEXT[]）用数组运算符筛选，按值分组先 UNNEST：

```sql
SELECT "负责人 ID", ANY_VALUE("负责人") AS "负责人", COUNT(*) AS "订单数", SUM("金额") AS "金额"
FROM "订单" GROUP BY "负责人 ID" ORDER BY "金额" DESC;
SELECT "订单号", "标签" FROM "订单" WHERE "标签" @> ARRAY['VIP'];
SELECT u."标签", COUNT(*) AS "订单数" FROM "订单" AS o, UNNEST(o."标签") AS u("标签")
GROUP BY u."标签" ORDER BY "订单数" DESC;
```

### 月趋势与环比

按自然月分桶、用月初日期匹配真实上月，算 2025 年已付款金额环比；`LAG` 只取上一行，月份不连续时不能当“上月金额”。

```sql
WITH "月度" AS (
  SELECT DATE_TRUNC('month', "下单日期") AS "月初", SUM("金额") AS "金额" FROM "订单"
  WHERE "状态" = '已付款' AND "下单日期" >= '2025-01-01'::timestamp AND "下单日期" < '2026-01-01'::timestamp
  GROUP BY 1)
SELECT TO_CHAR(m."月初", 'YYYY-MM') AS "月份", m."金额", p."金额" AS "上月金额",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
FROM "月度" AS m LEFT JOIN "月度" AS p ON p."月初" = m."月初" - INTERVAL '1 month'
ORDER BY m."月初";
```

- 只返回有记录的月份，不补齐全年；缺上月时比较列为 null（只有 1 月、3 月数据时 3 月不能对 1 月算环比）；上月为 0 时保留 0、增长率为 null。本例未读 2024 年 12 月，1 月基期未知；要年初环比单独补基期，主结果仍限目标年度。
- 仅当已证明数据完整且业务定义把无记录月份视为零时才补零，缺失或覆盖未知不补；结果说明月份序列、基期取数、补值依据，“未返回”不等于“没有业务”。

### 源文件 `references/record-attachments.md`

# 记录附件管理命令

## 适用范围与原始文件要求

## 签字附件限制

写入或上传前用 `+field-get` 核对样式：`style.type=signature` 的签字附件单元格只读，不能上传或写入；限制见 `附件字段配置`（`field-config.md`）。这是记录写入口径；表单提交可通过 `+form-submit` 的 `attachments` 上传用户提供的 PNG 签名，见 `签字题提交`（`form-fill.md`）。

## 追加附件

`lark-cli base +record-upload-attachment --record-id <record_id> --field-id <field_id> --file <path>`

可重复 `--file` 一次追加多个附件，不能用普通记录操作接口写附件值。

## 下载附件

`lark-cli base +record-download-attachment --record-id <record_id> --file-token <file_token> --output <dir>`

不传 `--file-token` 时下载整行所有附件，也可重复 `--file-token` 只下载指定附件。Base 附件必须用这个命令下载，用其他下载入口可能失败。

## 删除附件

`lark-cli base +record-remove-attachment --record-id <record_id> --field-id <field_id> --file-token <file_token> --yes`

可重复 `--file-token` 一次删除同一单元格里的多个附件。

### 源文件 `references/record-cell-values.md`

# 记录 CellValue 契约

## 适用范围与通用规则

适用：`lark-cli base +record-upsert`、`lark-cli base +record-batch-create`、`lark-cli base +record-batch-update`。

- 同一 payload 的同一字段只用字段名或字段 ID，不得重复。
- 按实际 `type/style/multiple` 选格式，不得按字段名推断。
- 仅在字段允许时，清空优先传 `null`。

## 只读字段与附件边界

写记录不得写 `auto_number`、`lookup`、`formula`、`created_at`、`updated_at`、`created_by`、`updated_by`。写入不更新它们；返回可能含 `ignored_fields`，reason 为 `READONLY`。该提示只说明对应字段被忽略，不表示其他存储字段未写入。

附件不得作为普通 CellValue 写入；调用方式和签字样式限制见`附件专用协议`（`record-attachments.md`）。

## 文本：text

|`style.type`|值|
|---|---|
|`plain`|Markdown 格式字符串|
|`url`|带 title 的 Markdown 链接，或单独一个链接|
|`phone`|合法电话号码|
|`email`|合法邮箱字符串|

## 数值：number

传 JSON number，不得传带单位或千分位的字符串。货币、百分比、进度、评分等数字字段也传数字；展示格式由字段配置决定。

## 单选与多选：select

单选、多选优先传选项名数组：`multiple=false` 时至多一个选项，`multiple=true` 时可传多个。只传已有选项；不得自动新增或近似替换未知选项。报错所列选项可能不完整，不得视为完整值域。

## 日期时间：datetime

优先传 `YYYY-MM-DD HH:mm:ss` 字符串；不得传“明天上午”等相对时间。

## 复选框：checkbox

只传 JSON boolean `true` 或 `false`；不得传 `"true"`、`"是"`、`1`。

## 人员与群组：user / group_chat

单值、多值均传对象数组，元素至少含 `id`。人员传用户 ID（如 `ou_xxx`），群组传群 ID（如 `oc_xxx`）。

- 不得猜人员 ID；未知 `open_id` 时执行 `lark-cli contact +search-user --query "<姓名/邮箱/手机号>" --as user`。
- 不得猜群组 ID；未知 `chat_id` 时执行 `lark-cli im +chat-search --query "<群名关键词>" --as user`，取结果中的 `oc_xxx`。

### 当前用户身份与人员值

Scene 已确定使用当前用户时，执行 `lark-cli contact +get-user --as user`，不得传 `--user-id`；取 `.data.user.open_id`，构造 `[{"id":"<返回的 open_id>"}]`。单人、多人字段都用对象数组。

## 关联记录：link

传含 `id` 的对象数组；`id` 为目标记录的 `record_id`。不得传记录标题；先用 `+record-list` / `+record-search` 查目标记录 ID。

## 地理位置：location

- 写入：传 `{lng, lat}`；两者均为数字，`lng` 是经度，`lat` 是纬度。不得手动传 `full_address`；平台按坐标解析地址。
- 读取、筛选、转文本：使用 `full_address` 字符串；只有公式能访问坐标。
- 仅有地址文本：先获取或确认坐标再写入；不得把地址文本直接作为 location CellValue。

## 完整示例

```json
{"标题":"Hello, [lark-cli](https://github.com/larksuite/cli)","金额":3000,"完成度":0.65,"单选":["Todo"],"多选":["高优","外部依赖"],
 "日期":"2026-03-24 10:00:00","完成":false,"负责人":[{"id":"ou_123"}],"协作群":[{"id":"oc_123"}],"关联任务":[{"id":"rec_456"}],
 "坐标":{"lng":116.397428,"lat":39.90923}}
```

### 源文件 `references/record-history.md`

# 记录变更历史命令

## 适用范围与前置条件

查询单条记录的变更历史。它返回历史事件，不返回记录当前值，也不支持整表审计扫描。

- `table-id` 和 `record-id` 必须来自同一张表。
- 查询多条记录的历史时串行调用。

## 调用与翻页

- 首次请求不传 `--max-version`。
- 如果返回 `has_more=true`，取返回中的 `next_max_version` 作为下一次请求的 `--max-version`。
- `--page-size` 默认 30，最大 50。

```bash
lark-cli base +record-history-list \
  --base-token "<base_token>" \
  --table-id "<table_id>" \
  --record-id "<record_id>"

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +record-history-list \
  --base-token "<base_token>" \
  --table-id "<table_id>" \
  --record-id "<record_id>" \
  --page-size 30 \
  --max-version "<next_max_version>"
```

## 返回字段与事件范围

- 历史条目通常按版本号降序返回，最新在前。
- 每条历史包含版本号、操作人、操作时间、操作类型和字段变更。

| 返回字段 | 含义 |
| --- | --- |
| `create_time` | 秒级 Unix 时间戳 |
| `field_changes` | 描述字段变更，重点看字段名／字段类型、`before` 和 `after` |
| `activity_type` | 常见值：`create`（创建记录）、`update`（编辑记录）、`delete`（删除记录） |

- 计算字段：`formula`、`lookup`
- 系统字段：自动编号、创建时间、创建人、修改时间、修改人

### 源文件 `references/record-read.md`

# 记录读取、搜索与导出命令

## 目录

- 适用范围与读取权限
- 调用参数与限制
- 使用视图配置
- 关联记录的数据形态
- 解析返回与完整分页

## 适用范围与读取权限

本页规定 `+record-get`、`+record-list`、`+record-search` 的调用、筛选、排序、分页和输出协议；读取需要 `base:record:read`。

## 调用参数与限制

| 命令 | 定位方式与限制 |
| --- | --- |
| `+record-get` | 按已知 `record_id` 直接读取 |
| `+record-list` | 按筛选、排序、投影和数量读取原始记录 |
| `+record-search` | 关键词命中；必须显式传 `--keyword`、`--search-field`；可加 `--filter-json`，用 `--field-id` 投影 |

## 构造筛选、排序与关键词查询

### 字段、筛选、排序与 TopN

- 筛选只用 `--filter-json '<json>'` 或 `--filter-json @file`，排序用 `--sort-json`；字段名完整加引号。
- 用 `--field-id` 做最小投影，`--limit` 控制数量；仪表盘视图组件遵循[使用视图配置](#使用视图配置)的字段规则。
- `filter-json` 与视图筛选同构。字段类型、operator、value 形状不确定，或筛人员、群组、关联、空值、地理位置、Formula / Lookup 时，先读`完整筛选条件协议`（`shared-filter-tuple.md`）。

| 条件 | tuple；语义 |
| --- | --- |
| 文本等于 | `["标题","==","计划"]` |
| 文本不等 | `["状态","!=","已完成"]` |
| 文本包含 / like | `["标题","intersects","紧急"]`；包含目标片段 |
| 数字等于 | `["金额","==",95]` |
| 数字下限 | `["金额",">=",80]` |
| 日期等于 | `["日期","==","ExactDate(2026-06-02)"]`；datetime / created_at / updated_at 用 `ExactDate(...)` |
| 普通日期边界 | tuple operator 优先用 `>` / `<` 加 `ExactDate(...)`，不用 SQL 语法 |
| 选项等于 | `["状态","==",["待处理"]]`；使用选项名数组，单选也写数组 |
| 选项相交 | `["状态","intersects",["待处理","已完成"]]`；多选或命中任一选项 |

`--sort-json` 接受排序数组；数组顺序即优先级，`desc:true` 降序、`desc:false` 升序，最多 10 个条件。TopN 前把限定的类别、状态等写入 filter 或核实视图筛选；结果保留条件列，越界则修正筛选后重取 N 条。

### 关键词搜索与结构化条件

`+record-search` 只做关键词命中；金额、状态、日期、空值、关联字段写入 `--filter-json`。

```bash
lark-cli base +record-search --base-token "<base_token>" --table-id "<table_id>" \
  --keyword 名称 --search-field 名称 \
  --filter-json @filter.json \
  --sort-json '[{"field":"日期","desc":true}]' --field-id 名称 --field-id 状态 --limit 20
```

## 使用视图配置

1. `--filter-json` 覆盖 `--view-id` 保存的 filter JSON。
2. `--sort-json` 覆盖 `--view-id` 保存的 sort config。
3. 未手动传 filter/sort 时，`--view-id` 使用视图保存的 filter/sort。

读取仪表盘视图组件时，默认省略 `--filter-json`、`--sort-json`、`--field-id` 以继承视图；仅按用户要求覆盖相应部分。

## 关联记录的数据形态

- link 单元格通常是关联表 `record_id` 数组，即连接键。
- 已知关联记录 ID 时，在关联表用 `+record-get` 读内容；不用 `+record-search` 搜 link `record_id`。

## 解析返回与完整分页

全量必须完整分页；`+record-list` 串行调用，分页参数以精确命令帮助为准。`has_more=true` 或返回行数等于 page size 均表示可能尚有数据。

### NDJSON：默认格式，文件记录与 manifest

- 默认及最大 limit 均为 10000。文件每行是含 `record_id` 的“字段名 → 值”对象。
- stdout 是顶层 manifest 或精简摘要，不套 `data`、不要求 `ok`。摘要含 `record_file/manifest_file/records_count/has_more`，不保证含 `format/next_offset`；读取 `manifest_file` 取得完整 manifest，检查 `format=ndjson`、分页和字段元数据。
- `has_more=true` 时用 `--offset <next_offset>`，保持查询范围不变并写不同文件。
- NDJSON 不与 `--jq` 混用。

```bash
lark-cli base +record-list --base-token "$BASE_TOKEN" --table-id "$TABLE_ID" \
  --filter-json '{"logic":"and","conditions":[["金额","empty"]]}' \
  --field-id "金额" --limit 1000 --format ndjson --output ./records.ndjson --as user > ./records-manifest.json &&
python3 - "$BASE_TOKEN" "$TABLE_ID" <<'PY'
import json, sys
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
assert (m["base_token"], m["table_id"]) == tuple(sys.argv[1:3]), "wrong source"
ids = {cols[n]["field_id"] for n in required}
assert all(required <= r.keys() and "record_id" in r for r in rows), "row columns missing"
print(len(rows), m["has_more"], m.get("next_offset"))
PY
```

相关 `ignored_fields`、`record_not_found` 表示证据缺失，不得当成真实空值、空表或业务未发生；无关字段被忽略不影响完整返回的目标列。是否允许 null 按任务决定。全量任务继续处理 `has_more/next_offset` 并核验业务条件。业务核验复用实际 `rows`，不得从 manifest 的示例值推断全量。

### JSON：行矩阵与字段映射

- 单页 limit 最大 200。未用 `--jq` 时，成功信封的 `data.data` 是行数组。
- `+record-list --format json` 无 page_token / next_page_token，只用 `--offset` 翻页。`--jq` 只配 JSON，并按表达式结果解析。
- 先以 `data.field_id_list` 建“字段 ID → 列下标”映射；缺 ID 时才以 `data.fields` 映射，并确认字段名唯一。
- 从 `data.data` 取值；不得凭位置或内容认列，不得按 `row["字段名"]` 读行数组。`--field-id` 只减少投影，不是正确映射的前提。

例：`data.fields=["负责人","客户"]`、`data.field_id_list=["f1","f2"]`、`data.data=[["甲","乙"]]`；“客户”ID 为 `f2`，取第 2 列“乙”，不得凭“甲”也像名称而取第 1 列。

仅当任务路径允许全量 Record 导出且选择 JSON 矩阵时，串行调用 `+record-list --format json --limit 200 --offset <n>`；按字段 ID／唯一字段名映射行数组，令 `offset += len(data.data)`，直到 `data.has_more=false`。

### 常用读取写法

```bash
# 数量／抽样：--jq 只配 --format json；每行是数组，列顺序 = data.fields（字段名）= data.field_id_list
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" --as user --format json --limit 200 --jq '.data.data | length'
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" --as user --format json --limit 200 2>/dev/null \
  | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];r=[dict(zip(d['fields'],x)) for x in d['data']];print(len(r),r[:3])"
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" --as user --format json \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" --as user --output ./records.ndjson > ./manifest.json 2>/dev/null \
  && python3 -c "import json; m=json.load(open('manifest.json')); rows=[json.loads(l) for l in open(m['record_file']) if l.strip()]; print(m['records_count'], m['has_more'], rows[:2])"
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" --as user --format json \
  --filter-json '{"logic":"and","conditions":[["状态","intersects",["处理中"]]]}' --sort-json '[{"field":"金额","desc":true}]' --field-id 标题 --field-id 金额 --limit 10
# 写入：单选／多选为选项名数组；人员、关联为 [{"id":...}]；日期带时分；字段名以 +field-list 为准
lark-cli base +record-batch-create --base-token "<base_token>" --table-id "<table_id>" --as user \
  --json '{"create_records":[{"标题":"A","状态":["待处理"],"负责人":[{"id":"ou_xxx"}],"关联客户":[{"id":"recxxx"}],"截止日期":"2026-10-21 08:00:00","数量":3}]}' --jq '.data.record_id_list'
lark-cli base +record-batch-update --base-token "<base_token>" --table-id "<table_id>" --as user \
  --json '{"update_records":{"recxxx":{"状态":["已完成"]}}}'
```

JSON 模式的记录 ID 在 `data.record_id_list`，与 `data.data` 行同序，行内无 `record_id`；不存在 `data.records`、`row.fields`、`total`、`.fields` 对象。默认 manifest 无 `data` 层，不逐行 `json.loads`。jq 对象的中文键必须加引号。

### 完整性与解析检查

- Record 不支持 markdown。不假设总数字段；完整分页后，NDJSON 累计 `records_count`，JSON 累计 `len(data.data)`。
- 必要字段按已确认的 ID／名称与 NDJSON `columns` 或 JSON 字段清单对照。
- `physical_type` 只描述导出形态；Formula / Lookup 计算类型按`计算类型与导出展示`（`field-formula-expression.md`）确认，不从展示字符串反推。
- 数值运算前核对实际 JSON 类型。命令失败、解析失败或文件已存在时，不得把旧文件或后处理失败当成空数据。

### 源文件 `references/record-share.md`

# 记录分享命令

## 命令与限制

使用 `+record-share-link-create` 创建记录分享链接，最多 100 条；具体参数按精确子命令帮助。

### 源文件 `references/record-write.md`

# 记录写入与删除命令

## 适用范围与公共限制

`+record-upsert`、`+record-batch-create`、`+record-batch-update` 写入及 `+record-delete` 删除需要相应权限。构造值前读取 `CellValue 协议`（`record-cell-values.md`）；字段标识、可写类型、选项值依该协议，附件依 `专用协议`（`record-attachments.md`）。

- 写入只用 `--json`，不得生成 `--records` 或外包 `fields`；三个写命令的外层 JSON 各不相同。
- 批量创建、更新每批最多 200 条；同表连续写入必须串行。冲突处理见 `通用恢复`（`shared-cli-invocation.md`）。

## 命令选择与公共参数

|命令|操作；`--json` 形状|
|---|---|
|`+record-upsert`|无 `--record-id` 创建，有则更新；顶层为字段映射|
|`+record-batch-create`|批量创建；`create_records` 为记录字段对象数组|
|`+record-batch-update`|批量更新；`update_records` 为记录 ID 到字段更新对象的映射|
|`+record-delete`|删除明确指定的记录；参数见命令帮助|

写命令均须传 `--base-token <token>`（Base Token）和 `--table-id <id_or_name>`（表 ID 或表名）。其他参数见下文。

## 单条创建或更新：+record-upsert

有 `--record-id <id>` 时一定更新并调用 `PATCH /records/:record_id`；不传时一定创建并调用 `POST /open-apis/base/v3/bases/:base_token/tables/:table_id/records`，不会查重或按业务键 upsert。须传 `--json <body>`：顶层必须是 `Map<FieldNameOrID, CellValue>` JSON object，key 为字段名或字段 ID，value 为该字段 `CellValue`。

```bash
# 创建
lark-cli base +record-upsert --base-token "<base_token>" --table-id "<table_id>" --json '{"状态":["进行中"]}'
# 更新
lark-cli base +record-upsert --base-token "<base_token>" --table-id "<table_id>" --record-id "<record_id>" --json '{"状态":"完成","日期":"2026-03-24 10:00:00"}'
```

## 批量创建：+record-batch-create

用于 CSV/Excel、外部系统批量导入新数据。将每条输入映射为独立字段对象后放入 `create_records`；各记录可提交不同字段。必须传 `--json <body>` JSON 对象，可直接传字符串或用 `@<file_path>` 读文件。

- API：`POST /open-apis/base/v3/bases/:base_token/tables/:table_id/records/batch_create`
- `create_records`：必填 `Array<Map<FieldNameOrID, CellValue>>`，上限见公共限制。

```bash
lark-cli base +record-batch-create --base-token "<base_token>" --table-id "<table_id>" --json '{"create_records":[{"状态":["Open"]},{"状态":["Done"],"金额":20}]}'
lark-cli base +record-batch-create --base-token "<base_token>" --table-id "<table_id>" --json @batch-create.json
```

返回 `record_id_list` 和可选 `ignored_fields`。

## 批量更新：+record-batch-update

必须传 `--json <body>` JSON 对象，可直接传字符串或用 `@<file_path>` 读文件。

- API：`POST /open-apis/base/v3/bases/:base_token/tables/:table_id/records/batch_update`
- `update_records`：必填 `Map<RecordID, Map<FieldNameOrID, CellValue>>`；各记录可更新不同字段，上限见公共限制。

```bash
lark-cli base +record-batch-update --base-token "<base_token>" --table-id "<table_id>" --json '{"update_records":{"<record_id_a>":{"状态":["完成"]},"<record_id_b>":{"金额":20}}}'
lark-cli base +record-batch-update --base-token "<base_token>" --table-id "<table_id>" --json @batch-update.json
```

响应只含可选 `ignored_fields`；无忽略字段时 `data` 是空对象，不返回记录列表。出现忽略字段、结果未知、后续需要实际记录值或用户明确要求核验时，才按请求目标 ID 读取。命令不转换字段/行映射，原样发送；超限会被接口拒绝。`ignored_fields` 边界与含义见 `CellValue`（`record-cell-values.md`）。

## 删除记录：+record-delete

删除明确指定的 `record_id`：`--record-id <id1> --record-id <id2> --yes`（可重复，没有 `--record-ids`）；其他参数按 `+record-delete --help`。命令有 CLI confirmation gate。

## 字段与记录错误

|错误|恢复|
|---|---|
|`1254045` 字段名不存在|重新 `+field-list`，使用真实字段名或字段 ID；核对空格、大小写、跨表字段|
|`1254015` 或日期／人员／超链接格式错误|先用 `+field-list` 确认真实类型，再按 `CellValue`（`record-cell-values.md`） 构造值|
|`ignored_fields` / `READONLY`|所列只读字段未更新，其他字段可能已写入；按 `只读边界`（`record-cell-values.md`） 修正可写字段，不得重试相同 payload|
|`1254104` 超过批量上限|按公共上限拆分；冲突或未知结果按 `通用恢复`（`shared-cli-invocation.md`） 处理|

### 源文件 `references/shared-cli-invocation.md`

# Base 命令调用与恢复约定

## 命令确认

命令或参数不确定时，读取精确子命令 `--help`，确认 Usage 指向该命令；父级帮助退出 0 不证明子命令存在。复用本环境已确认且仍有效的参数信息，不反复探测。

帮助或 dry-run 只验证本地调用，不证明 API 支持。遇到明确的未知字段或能力错误，保留错误并按对应 Reference 核对支持条件；不得猜命令、移植其他命令参数或删减业务约束。
## 参数与输出

Base、表、字段、选项、ID 必须来自本次任务的可信返回；未确认目标时先按 `Base Token 与 ID 解析`定位。
裸字符串 flag（如 `--description`）传真实换行：`$'第一行\n第二行'`；`'...'`、`"..."` 中的 `\n` 会原样落库。JSON 参数（如 `--json`、`--questions`）必须传 `\n` 转义，传真实换行会解析失败。提交前按参数类型构造；出现字面 `\n` 的实际证据时再修正。
### 响应解析

分别保留 stdout、stderr、退出码，不用 2>&1 混入 JSON。普通 JSON 响应先确认退出成功且 ok=true；--jq 等投影结果按表达式解析，不要求原信封。Record NDJSON 按`读取协议`（`record-read.md`）检查 manifest 与完整分页。
按命令契约读取实际层级；不得盲读 data/items/blocks 或把失败当空数据。解析失败只修解析，不重放成功写入；写入结果未知时先按恢复规则确认实际状态。

### 返回键速查

| 命令 | 实际结构 |
|---|---|
| `+base-create` / `+base-get` | `data.base.base_token` / `data.base.is_advanced` |
| `+table-create` / `+table-list` | `data.table.id` / `data.tables[].{id,name}` |
| `+field-create` / `+field-list` | create 只建 1 个字段（单对象或单元素数组）返回 `data.field.{id,name,type}`，建 2 个及以上返回 `data.fields[]`；统一取 ID：`--jq '(.data.fields // [.data.field])[] \| {id,name,type}'`；`data.created` 是布尔。list 读 `data.fields[].{id,name,type}` |
| `+record-list --format json` | `data.{data,fields,field_id_list,record_id_list,has_more}`，`data.data` 每行是数组 |
| `+record-list` 默认 | 顶层 manifest `{records_count,has_more,record_file,manifest_file,columns}`，无 `data` 层 |
| `+record-batch-create` | `data.record_id_list[]` |
| `+view-create` / `+view-list` | `data.views[0].id` / `data.views[]` |
| `+form-create` / `+form-questions-list` | `data.{id,name}` / `data.questions[].{id,title,type,required}` |
| `+dashboard-create` | `data.dashboard.{dashboard_id,name,theme}`，取 ID：`--jq '.data.dashboard.dashboard_id'` |
| `+dashboard-block-create` / `+dashboard-block-list` | `data.block.block_id` / `data.items[].{block_id,name,type,position}` |
| `+dashboard-block-get-data` | `data.dimensions[].alias`；`data.main_data[]` 每项以 alias 为键 `{"<alias>":{"value":...}}`；先 dump 再取 |
| `+dashboard-layout` | `data.layout[]`（整盘最终坐标）、`data.written_block_ids`、`data.tidied_block_ids`、`data.grid_cols` |
| `+role-create` / `+role-get` / `+role-list` | `data.data` 是字符串化 JSON（jq 用 `fromjson`，Python 用 `json.loads`）；`+role-list` 解开后 `base_roles[]` 每项仍是 JSON 字符串，再 `fromjson` 一次 |
| `+workflow-create` / `+workflow-list` / `+workflow-get` | `data.workflow_id` / `data.items[]` / `data.{workflow_id,title,status,steps}` |

### 命令写法速查

只替换以下成功写法中的 ID 和值；语法或版本不确定、调用返回未知命令或 flag 时再查精确子命令 `--help`。+record-batch-create、+view-create 均以 lark-cli base 开头，带 --base-token "$BASE_TOKEN" --table-id "$TABLE_ID" 与 --as user。

| 命令 | 写法、限制与判定 |
|---|---|
| +record-list 数量／抽样 | --format json --limit 200 --jq '.data.data \| length'；--jq 只配 --format json。data.data 行数组与 data.fields、data.field_id_list、data.record_id_list 同序，行内无 record_id。 |
| 按字段名取列 | --jq '(.data.fields\|index("数量")) as $i \| .data.data[] \| .[$i]'；支持完整 jq：as、map、切片、select、join。读法见`记录读取`（`record-read.md`）。 |
| jq 对象键 | 裸中文键会被拒：{日期:.[0]} 报 unexpected token；写 {"日期":.[0]} 或英文键。 |
| +record-list 参数 | 只有 --filter-json、--sort-json、--field-id（可重复）、--view-id、--limit、--offset、--format、--output、--jq；无 --sort/--filter/--fields/--field-ids。 |
| +record-list 全量 | 默认 NDJSON：stdout 是多行 manifest（record_file、records_count、has_more），记录在 record_file 里逐行；manifest 整体 json.load，不套 data 层。只看条数：\| grep -o '"records_count":[0-9]*'。 |
| +record-batch-create | 只有 --json，无 --records/--data：--json '{"create_records":[{"名称":"A","单选":["待处理"],"负责人":[{"id":"ou_xxx"}],"关联表":[{"id":"recxxx"}],"日期":"2026-10-21 08:00:00","数量":3}]}' |
| batch-create 前置／原子性 | 先 +field-list 取字段名和选项列表；选项不够先 +field-update 加。任一条记录出错，整批都不写。 |
| batch-create not_found | 触发：字段名不存在、单选／多选选项不存在、人员 ID 不存在、table_id 不存在；不触发：关联记录 ID 错误、数字写成字符串、日期只到天。 |
| +record-batch-update | --json '{"update_records":{"recxxx":{"状态":["完成"]}}}' |
| +table-create / +base-create --fields | 每项 {"name","type"}，可选 style/options/link_table；无 property/formatter/default_value/date；双向关联必带 bidirectional_link_field_name；select 的 options 每项写 {"name":"选项"}，写成字符串数组会被拒。+table-create 必带 --name 和非空 --fields；--table-name 只属 +base-create。模板见`字段 JSON 模板`（`table-commands.md`）。 |
| +field-create | 只有 --json，一律传数组 '[{...}]'，单字段也包数组；无 --name/--type。formula、lookup 必带 --i-have-read-guide；formula 用 expression 且不收 style；lookup 必带 where。类型与样式按`字段选型`（`field.md`），表单题按 Form Scene；formula 带 style 报 Unrecognized key(s) in object: 'style'。返回结构与取 ID 见上方返回键速查。示例见`创建字段`（`field-commands.md`）。 |
| +field-update | --field-id --yes --json；JSON 是完整字段定义（覆盖写），必带 name 和 type，只传 style、options 或 multiple 会报 Invalid discriminator value；无 --name。 |
| +view-create | --json `'{"name":"<视图名>","type":"kanban"}'`；type=grid/kanban/gallery/calendar/gantt；无 --name/--type，键不是 view_name/view_type。 |
| +view-set-sort/-group/-visible-fields/-timebar | --table-id --view-id 加 --json，依次为 {"sort_config":[{"field":"金额","desc":true}]}、{"group_config":[{"field":"状态","desc":false}]}、{"visible_fields":["标题","状态"]}。 |
| +view-set-filter | --json '{"logic":"and","conditions":[["状态","intersects",["进行中"]]]}'，不包 filter_config 外层。条件写法见`视图筛选`（`view-filter.md`）。 |
| timebar JSON | {"start_time":"开始日期","end_time":"结束日期","title":"标题"}；三项必填，起止只能是日期字段或创建时间。 |
| +form-create | --table-id --name `"<表单名>"`，无 --json；创建前 +view-list 查同名 form。建好后先配完这一份再建别的对象：+form-questions-list 取得完整题目 → +form-questions-update 把有效提交缺不得的输入设必填（备注、补充说明选填）→ +view-set-visible-fields --view-id <form_id> --json '{"visible_fields":["fldC","fldA","fldB"]}' 按填写顺序提交全部题目（平台默认题序不能沿用，整表备注、补充说明放最后）；多份表单逐份执行，细则见 `Form 开工必读`（`form.md`）。 |
| +form-share-update | 必带 --table-id --form-id。每次只带一个设置项，分条依次调用 --enabled=true、--access-scope tenant（invite/tenant/anyone）、--require-login=true；布尔用等号；无 --shared/--json。见`分享设置示例`（`form-share.md`）。 |
| +form-questions-* | 均必带 --table-id --form-id；新表单含全部可用字段。更新：+form-questions-update --questions '[{"id":"fldX","title":"...","required":true}]'，无 --question-id；全量覆盖不是 patch，省略的 description、visible_rule 会被清空，先 +form-questions-list 读完整配置并带回要保留的属性，见`全量覆盖与更新基线`（`form-questions.md`）；它不改题序，题序用 +view-set-visible-fields --view-id <form_id>。 |
| 删除表单题 | +form-questions-delete --question-ids '["fldX"]' --keep-field --yes，≤10 个；`+form-questions-list` 已列出的题目按 id 删除。新加或复用题目的支持范围以`题目协议`（`form-questions.md`）为准。 |
| +dashboard-create | --base-token --name，可选 --theme-style；取 ID：--jq '.data.dashboard.dashboard_id'。同名再建报 API error [1]；创建报错或取到 null 时先 +dashboard-list 查是否已建，不重建。 |
| +dashboard-block-create | 必带 --dashboard-id。先按`Dashboard 开工必读`（`dashboard.md`）写范围、粒度、指标、排序；调用 --name --type --data-config '{...}' --position '{"x":<x>,"y":<y>,"w":<w>,"h":<h>}'（坐标按视觉规范的组件清单和尺寸表定）--jq '.data.block.block_id'。 |
| dashboard create 配置 | 表名放 data_config.table_name；无 --table-id/--json。data_config 形态见`常用形态示例`（`dashboard-chart-config.md`）。 |
| +dashboard-block-list | 必带 --dashboard-id；返回 data.items[]（block_id/name/type/position），不是 data.blocks。 |
| +dashboard-layout | 必带 --dashboard-id 和 --layout '[{"block_id":"<block_id>","x":<x>,"y":<y>,"w":<w>,"h":<h>},...]'（坐标按视觉规范的组件清单和尺寸表定）；坐标只走 --layout，不包 blocks，须含盘上全部组件。get-data 报 API error [1] 时同一组件只重读一次，仍报错就改用 +dashboard-block-get 核对配置并在答复说明，不串 sleep。 |
| +role-create 前置 | 先按`Permission 开工必读`（`permission.md`）逐句映射角色、表、能力、记录范围；+base-get 查 data.base.is_advanced，false 时执行 +advperm-enable（不收 --yes）。 |
| +role-create 调用 | 只有 --json，无 --name；不支持 @file，用 "$(cat f.json)"；取 ID：--jq '.data.data \| fromjson \| .role_id'。 |
| role API error [1] 触发 | table_rule_map/dashboard_rule_map/field_perms 引用不存在的表名、看板名、字段名（表用名称而非 table_id）；非法 perm；表项缺 perm/view_rule/record_rule/field_rule 任一项（read_only 也须全）；角色名重复。 |
| role 不触发 | perm:"manage"、真实看板的 dashboard_rule_map、specify 只列部分字段、省略 base_rule_map。序列见`建角色命令序列`（`permission-role-commands.md`）。 |
| +role-update / +role-list | update：--role-id --yes --json，JSON 必带当前 role_name/role_type；list：--jq '.data.data \| fromjson \| .base_roles[] \| fromjson \| {role_id,role_name,role_type}'。 |
| role member | 仅用户点名具体人员时用 +role-member-add --role-id --user-id ou_xxx，无 --member-ids。Base Owner（当前用户）不能加入自定义角色；返回 errCode:4 MsgCannotSpread 时不重试。 |
| +workflow-create 前置／调用 | 先按`Workflow 开工必读`（`workflow.md`）确定触发、动作、写入目标、接收人（只发通知不算完成）。只有 --json，支持 @file；顶层 `{"client_token":"<唯一>","title":"...","steps":[...]}`。 |
| workflow step／trigger | step 含 id/type/title/next/data，next 是字符串或 null。AddRecordTrigger 必带 table_name、非空 watched_field_name，空值报 Watch Field is empty；SetRecordTrigger 用 `field_watch_info:[{"field_name":"<字段>"}]`。 |
| ReminderTrigger | data 必带 table_name、field_name（日期字段）、unit（MINUTE/HOUR/DAY/WEEK/MONTH）、offset、hour、minute；缺 unit 报 unit 'undefined'。 |
| workflow 条件 | 条件和 filter_info 的 value 都是数组：[{"value_type":"option","value":{"name":"x"}}]。operator 只有 is/isNot/containsAny/doesNotContainAny/containsAll/isEmpty/isNotEmpty/isGreater/isGreaterEqual/isLess/isLessEqual。最小请求体见`创建示例`（`workflow-commands.md`）。 |
## 通用恢复

| 错误 | 动作 |
|---|---|
| exit=127 / binary 不存在 | 暂停业务调用，只做一次路径和 `--version` 复验；仅用工具明确提供的机制恢复，不复制／替换 binary，不改 PATH／软链／加载器。仍失败则报告环境阻塞；恢复后只重试可确认未启动的单条请求。 |
| 文件路径或输入方式被拒 | 使用允许任务目录内的一致 cwd 和相对路径；`@file` / stdin 以精确命令帮助为准；不得靠切目录、软链、复制受限文件绕过校验。 |
| unknown flag / JSON、schema、枚举错误 | 按[命令确认](#命令确认)和对应 Reference，在主入口预算内修正；不得移植其他命令参数或删除用户要求。 |
| 写入 timeout / 502 / 重名 | 先 get/list 核对原目标。已生效则复用；只有确认未生效才重试原请求；仍未知则报告受阻，不改名再建。 |
| `1254291` | 并发写冲突；串行写入，按`主入口等待与重试规则`处理，保持原目标并先确认已完成结果。 |
## 专项错误索引

### 定位与权限

| 错误或条件 | 恢复 |
|---|---|
| `param baseToken is invalid` / `base_token invalid` / `NOTEXIST`；Wiki 链接报 not found | 按 `Base 参数错误`（`base-resolve.md`）核对 token 来源与本次可信返回。 |
| `+base-block-list` 报 `missing_scope(base:block:read)` | 区分非必要目录探测与必需目录权限。 |
| 其他工具打开 `/base/` 链接报无权限、需授权或无法读取 | 回到 Base 读取路径。 |
| `91403` | 无权访问该 Base；按实际错误处理授权。 |
| scope／授权不足；出现 `permission_violations`／`hint` | 保留实际错误与提示，按 Base 恢复入口判断所需权限及平台已有授权方式。 |
### 字段与记录

| 错误或条件 | 含义与恢复 |
|---|---|
| `1254045` | 字段名不存在；按`字段与记录错误`（`record-write.md`）重新核对字段。 |
| `1254015`；日期／人员／超链接格式错误 | 字段值类型或格式不匹配；按`字段与记录错误`（`record-write.md`）核对 schema 与 CellValue。 |
| formula / lookup：`validation_error: validation_error` | 字段名与已有字段重名；先 `+field-list` 查重。 |
| formula / lookup：`compilation failed` | 表达式语法错误，如 `<>` 应改 `!=`；按`公式表达式`（`field-formula-expression.md`）或 `Lookup 配置`（`field-lookup-config.md`）修正。修正请求不能替代计算任务的依赖准备与实际值验证。 |
| `ignored_fields` / `READONLY` | 存在只读字段；按`字段与记录错误`（`record-write.md`）修正写入目标。 |
| `1254104` | 批量超过 200；按`字段与记录错误`（`record-write.md`）分批。 |

### 源文件 `references/shared-filter-tuple.md`

# 记录视图与表单共享筛选契约

## 适用对象

| 对象 | 命令/配置 | 协议 |
|---|---|---|
| 记录 | `+record-list`/`+record-search` 的 `--filter-json` | `读取`（`record-read.md`） |
| 视图 `filter` | `+view-set-filter`/`+view-get-filter` | `视图筛选`（`view-filter.md`） |
| 表单题目 | `+form-questions-create`/`+form-questions-update` 的 `visible_rule` | `题目属性`（`form-questions.md`） |

本协议不适用于 `+data-query`。它的 `--dsl` 使用 LiteQuery `filters` 对象（如 `{"type":1,"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":["有效"]}]}`），不是这里的 tuple `["状态","==","有效"]`；构造时读 `query-dsl.md` 的 FilterGroup/Condition。

## 条件结构与默认值

- 必须传 `{logic?,conditions?}` JSON 对象；`logic` 默认 `and`，优先用 canonical `and`/`or`；`conditions` 默认 `[]`。
- 条件为 `[field,operator,value?]`；`empty`/`non_empty` 可省略 value，写 `[field,"empty"]`/`[field,"non_empty"]`。

```json
{"logic":"and","conditions":[["状态","intersects",["Doing"]]]}
```

## 运算符（operator）

## 条件值（value）

| 类型 | value/约束 |
|---|---|
| `text` | 字符串，如 `["标题","intersects","发布"]` |
| `location` | 仅按 `full_address` 字符串匹配，不支持经纬度；优先 `["位置","intersects","深圳"]`，仅完整地址完全一致时用 `==` |
| `number`/`auto_number` | 数字，如 `["工时",">=",3.5]` |
| `select` | 选项名数组，如 `["Doing","Blocked"]` |
| `user`/`created_by`/`updated_by` | 对象数组：`[{"id":"ou_xxx"}]` |
| `group_chat` | 对象数组：`[{"id":"oc_xxx"}]` |
| `link` | 记录 id 对象数组：`[{"id":"rec_xxx"}]` |
| `checkbox` | 布尔值，如 `["完成","==",true]` |

不得猜人员 `open_id`：`lark-cli contact +search-user --query "<姓名/邮箱/手机号>" --as user`。不得猜群 `chat_id`：`lark-cli im +chat-search --query "<群名关键词>" --as user`，取 `oc_xxx`。

### `datetime` / `created_at` / `updated_at`

- value 用 `ExactDate(2026-01-01)`、`ExactDate(2026-01-01 11:30)` 或相对日期；当前基准仅 `Today`、`Yesterday`、`Tomorrow`。
- 不得发送 `CurrentWeek`、`CurrentMonth` 等周/月关键字；本环境拒绝。
- tuple DSL（View/Record/Form 显隐）与 `+data-query`/Dashboard 对象式 filter 不得互用关键字、operator、value 形状。
- 长期复用本周、本月/今年筛选：用动态 Formula 筛其字符串/数字结果；仅经用户授权时新建/修改辅助字段。结果异常、后续决策依赖实际值或用户明确要求时再读取字段和代表性结果。

- 一次性查询按当前时间算准确区间；固定历史边界用 `ExactDate(...)`。不得把本次固定日期保存为持续更新的视图。边界优先 `>`/`<`，不得假设所有日期场景支持 `>=`/`<=`。

### `formula` / `lookup`

- 先读字段定义和代表性结果，再选同类型的单个字符串或数字；不得猜值试错。
- “是/否”结果传 `"是"`，1/0 结果传 `1`；不得因字段名“是否…”传 `true`，不得把文本结果写成 `["是"]`。
- 多文本结果用 `logic:"or"` 拆成标量条件，不得用数组模拟 select。示例：`["风险说明","intersects","高风险"]`、`["汇总分",">=",80]`。
- 结果无法按支持类型过滤时说明限制；仅经用户授权改变结构时增加返回字符串/数字的辅助 Formula，不得修改无关字段兜底。

## 易错点

- 不得写旧的对象风格：`{"field_name":...,"operator":...}`。
- `user`/`group_chat`/`link` 不得写单个标量；`empty`/`non_empty` 不得塞 value。

### 源文件 `references/shared-statistics-rules.md`

# 统计口径与一致性规则

## 适用范围

各节按动作触发，读本页不改选路、不自动全量取数；回退与复算条件见 `Query`（`query.md`）。权限“以上/以下”按 `权限数值边界`（`permission.md`），不用统计语义覆盖。

## 任务口径与核对

- 原始记录 Top N 先限定候选集再排序截断，返回检验资格所需列，不先取全库前 N 再筛。

## 指标与统计总体

- 指标绑定真实业务字段，注明来源、单位、粒度、时间与筛选范围、空值、分母、权重、舍入规则。问总时间/成本/投入且同一对象并列记录同单位互补环节时，默认取各分量之和并说明构成；只问某环节取单项；计划与实际、预估与实收等替代口径不相加。
- 数字样式不负责单位换算。字段名为“万元／千元”时值按该尺度存，字段名为“元”时按元存；货币样式只改变展示，不能把 `28` 自动解释为 `280000`。单位不明或混合币种会改变结果时先澄清或保留独立单位／币种字段。
- 区分记录数、非空字段数、主体去重数，各指标分别定总体；组内发生率以该组符合定义的全部主体为分母，不因别的指标只覆盖部分主体而缩小；贡献占比按题定总体定分母。
- `sum(分子) / sum(分母)`（总体加权）不同于 `avg(分子_i / 分母_i)`（等权平均）；零分母、缺失值、无有效数值不当零比率或零均值；粒度、分子、分母、权重、空值处理计算前固定，输出时不换。
- 并列权重约定仅用于 [受控回退与对象辅助计算](#受控回退与对象辅助计算)。

## 自然语言条件与字段充分性

1. 改写为可验证的**业务谓词**（如“待收余额 > 0”）；阶段状态、局部状态、流程中间值、语义相邻字段不证明最终业务状态。
2. 用 `+field-list` / `+field-get` 确认字段定义及完整选项；需补实际值域、组合关系或子类数量时，按 `Query 选路`（`query.md`） 使用云端去重／分组统计，只定向读取解释条件必需的明细，完整候选值域不要求导出全部原始行；独立分析改用 Context 和只读 SQL；写入须有授权。
3. 为完整值域建 `值 | Include / Exclude / Unknown | 字段证据` 对账，字段证据直接证明不满足才可 `Exclude`，否则 `Unknown`。
4. `Unknown` 不静默丢弃，不混入已确认命中数、分子或总体：用户明确业务关系且授权结构写入时建可复核的源/派生字段；只读任务保留未知范围、不自动加字段；关系未明确先澄清；补不齐则保留全部候选分组展示；指标依赖未知值时说明范围或先澄清，不给伪精确值。

**业务事件资格不能由相邻维度代替**：渠道、款式、客户、负责人等维度只表示归属；以“有效订单”“已成交”“出单”作统计总体须有订单号、成交状态、有效标记或用户给的等价定义，否则保留 `Unknown`，不把全部明细算进分子或排名。

Few-shot：“定金收一部分的和一分没付的都还没付清”，只有 `定金支付状态=已支付/未支付`。`已支付` 是**阶段状态**，不证明 `全款已结清`；应同时保留未付定金与已付定金待尾款（加“欠款类型/待收金额”字段在一个视图分组，或建两个互补视图），不得只筛 `定金支付状态=未支付`；比例、总额、尾款状态不明时先补总金额/已收金额/尾款状态或澄清，不猜待收金额。

**状态筛选**：按状态类单选 / 多选字段筛选（视图、仪表盘、工作流条件）前，先用 `+field-list` 列出该字段全部选项，逐个判断进行中还是已结束（结束不只成功，空值去留同按语义），按原话正向枚举保留项：“未完成 / 未处理 / 进行中”写 `["状态", "intersects", [全部未结束选项]]`，不得用 `!=` 或 `disjoint` 只排除一个终态。

金额、数量等指标存在流程状态时，先按指标语义确定有效集合再聚合：“全部申请金额”与“已通过／已支付金额”范围不同；草稿、驳回、作废、取消是否排除取决于原话和业务定义，不能默认汇总全表后再用标题宣称有效口径。

## 时间范围与动态配置

- 出现这类词时，提交前确保本轮 Formula、View、Dashboard、Workflow、汇总表和最终回答使用同一动态日期范围；服务端返回与提交不一致或结果矛盾时再查具体对象。
- 用户未要求固定历史区间时，不把运行当天换算成固定 `ExactDate` / 年月边界。全历史聚合后只命名为“本周/年度/本月”不得交付；样例数据恰好在范围内不算通过证据。
- **按周分组不等于本周筛选**：周度序列、按周汇总、周次维度用真实业务日期加稳定周分组（如 Dashboard `DATE_YEAR_WEEK`）或已验证的周次／周起始日字段；`CurrentWeek`／本周只限范围、不产生周维度；两者同时出现分别配置。

### 年度口径不是全历史聚合

“今年、本年度、年度、年底”约束参与计算的记录范围，不只是字段名或展示文案。年度评分、汇总、排名或状态判断必须：

1. 用真实业务日期字段确定记录所属年度。
2. 参与聚合的记录加 `YEAR([日期字段]) = YEAR(TODAY())` 或等价动态年度条件。
4. 提交前核对表达式；结果异常、后续决策依赖实际值或用户明确要求时再读取代表记录。

## 口径保持与对照

- 主查询、修正、补查、复算、回答同一来源、范围、粒度、指标；极值、字段存在、业务习惯只触发复核，不自行排除记录、改分母、缩主指标；改口径须有用户要求、已核验的指定 View/任务范围、字段公式或可信业务定义；歧义会改变结论或与用户明确要求冲突时先澄清。

## 查询、产物与回答一致性

- View 过滤不证明以表为源的图表继承该范围，提交下游对象时显式带上数据源与条件；原始记录分组、排序、预览顺序不等于分组聚合结果。仅在来源分叉、响应缺失、结果矛盾或用户明确要求时读取实际配置或结果。

## 数值展示与精确计算

- 只要求“展示两位小数”不等于要求精确十进制复算；对已完整返回的结果做确定性核验，不授权另行导出原始记录。

### 精确十进制复算方法

1. 用原始十进制文本构造 Decimal 或以十进制解析 JSON 数字（如 `json.loads(raw, parse_float=Decimal)`），不先转 float；确认业务单位与原值小数位后可用整数最小单位；显示两位不证明原值只有两位。
2. 设足够精度，按既定粒度、空值、分母、权重计算，最后显式舍入；十进制四舍五入用 `ROUND_HALF_UP`，不靠语言默认：`Decimal('43.135').quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)` 得 `43.14`（浮点可能得 `43.13`）。
3. 不对已失真的聚合值转 Decimal、加 epsilon、调容差伪装修复；`ROUND` 和本地计算都恢复不了已丢的精度。

## 受控回退与对象辅助计算

仅用于已获准的受控回退与对象辅助计算，不含正常 SQL 成功路径；沿用 [口径保持与对照](#口径保持与对照)。

- 用户表述、字段公式或已确认业务定义指定主口径时以其为主，另一口径仍有业务含义则标为敏感性对照；应并列或对照且实质影响数值或结论的口径不省略、不静默切换；只有数字字段而比率语义未确认时不自行派生。

### 源文件 `references/table-commands.md`

# 数据表生命周期命令

## 管理数据表

| 操作 | 命令 |
|---|---|
| 列出 | `+table-list` |
| 详情 | `+table-get` |
| 创建 | `+table-create` |
| 重命名 | `+table-update` |
| 删除 | `+table-delete` |
| 复制 | `+table-copy` |
| 查询复制状态 | `+table-copy-status` |

命令使用 `--base-token`；已有表通过 `--table-id` 指定，可接受当前 Base 内的表 ID 或名称。创建、重命名和复制使用 `--name` 指定目标名称；`+table-update` 只重命名表，字段变更使用 `字段命令`（`field-commands.md`）。

读取表列表需要 `base:table:read`；`+table-get` 同时读取字段与视图，还需要 `base:field:read` 和 `base:view:read`。删除属于高风险写入，已获相应授权后携带 `--yes`。参数不确定时按主入口读取精确子命令帮助。

## 创建时的初始字段

`+table-create` 的 `--fields` 是必填的非空字段 JSON 数组，元素复用 `字段创建协议`（`field-commands.md`） 和 `字段定义 JSON 契约`（`field-config.md`） 的对象结构；第一个元素成为主字段，类型与样式必须符合`主字段类型约束`（`field-config.md`）。当前 CLI 会拒绝省略、空白、空数组或非对象元素；`--fields` 不接受单个字段对象，也不额外套 `fields` 外层对象。

通过允许默认 schema 的 Base 创建路径，平台可能生成带 `文本`、`单选`、`日期`、`附件` 占位字段的初始表；不能依赖默认结构代替目标 schema，也不能在 `+table-create` 中传空字段获取默认表。主字段的删除限制见 `字段删除协议`（`field-commands.md`），业务主字段选择见 `Table 建表决策`（`table.md`）。

需要公式主字段时，初始 `--fields` 先放文本主字段；建表并准备依赖后，按 `Field 转换规则`（`field.md`）用 `+field-update` 将该主字段改为 `formula`，遵守阅读确认、完整定义与存量保护。普通公式、查找字段建表后用 `+field-create` 新增，不会替换主字段。

```json
[
  {"name":"序号","type":"auto_number"},
  {"name":"提交时间","type":"created_at"}
]
```

业务表的初始字段按实际 schema 构造，不套用上述专用表模板。

可选 `--view` 接受视图 JSON 对象或数组。CLI 先创建表，再逐个创建这些视图；部分成功按 [创建与维护恢复](#创建与维护恢复) 处理。

## 字段 JSON 模板

`+table-create --fields` 与 `+base-create --fields` 同格式。先按 `Field 决策`（`field.md`） 选型，再从下列协议形状取所需项：

```bash
lark-cli base +table-create --base-token "<base_token>" --name "<表名>" --as user --fields '[
  {"name":"标题","type":"text"},
  {"name":"状态","type":"select","options":[{"name":"待处理","hue":"Orange"},{"name":"进行中","hue":"Blue"},{"name":"已完成","hue":"Green"}]},
  {"name":"标签","type":"select","multiple":true,"options":[{"name":"A"},{"name":"B"}]},
  {"name":"数量","type":"number","style":{"type":"plain","precision":0,"thousands_separator":true}},
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  {"name":"创建时间","type":"created_at","style":{"format":"yyyy/MM/dd HH:mm"}}
]'
```

- `style.type`：number 只有 `plain/currency/rating/progress`；text 只有 `plain/phone/url/email/barcode`。默认用普通 number/text；只有用户明确点名专用样式时才配置。首项作为主字段时还须符合`主字段类型约束`（`field-config.md`），不能使用评分样式。`hue` 只有 Red/Orange/Yellow/Lime/Green/Turquoise/Wathet/Blue/Carmine/Purple/Gray。
- 关联字段用 `link_table`（表名或 table_id），不是 `table_id`；字段名写 `关联<表名>`，不与任何表同名。`bidirectional: true` 时必带 `bidirectional_link_field_name: "关联<本表名>"`，否则对端反向字段以本表表名命名，公式会把它当整张表。
- 不支持 `property`、`formatter`、`field_name`+数字 type、`default_value`、`date`；`multiple` 只用于 `select`／`user`（其他类型带了报 `Unrecognized key 'multiple'`）；`link` 必带 `link_table`（缺了报 `invalid_request: Required.`）；`select` 可不带 `options`（空选项表）。公式、查找字段按上文分步配置。
- 返回：`+table-create` 取 `data.table.id`，`+base-create` 取 `data.base.base_token`。

## 复制数据表

`+table-copy` 只在当前 Base 内生成与源表并列的新表；复制整个 Base 使用 `+base-copy`。业务复制范围由 `Scene`（`table.md`） 确定，再按下表映射参数。

| 已确定的复制范围 | 参数与执行语义 |
|---|---|
| 仅结构 | `--range schema`，也是 CLI 默认值；同步返回，不接受等待参数 |
| 结构与记录 | `--range all --wait`；包含记录的复制可能异步执行，`--wait` 在本地等待任务完成。未等待时按返回的任务信息续查 |

`--wait` 只允许用于 `--range all`。`--timeout` 只在包含记录且等待时适用，默认 `5m`，须大于 0 且不超过 `30m`；到达等待时限不取消远端任务，完成判断和续查见下节。

## 复制状态与恢复

- `+table-copy` 和 `+table-copy-status` 返回 `data.table.id`、`data.state` 和 `data.completed`；异步任务另有 `data.task_id`，未完成时可能附带 `next_action`、`next_command`，等待超时另有 `timed_out`。
- `state` 为 `init` / `process` 时任务尚未完成；`state=success` 且 `completed=true` 才表示复制任务完成。用户明确要求复制完整性核验、服务端提示部分成功或结果异常时再读取副本内容；异步完成状态仍必须等待。
- `+table-copy-status --base-token <base_token> --task-id <task_id>` 每次查询一次。任务 ID 原样取自提交返回，不自行构造；沿用提交时的身份。未完成时按返回提示在等待预算内续查，预算耗尽报告当前状态，不无限轮询。
- 等待超时或状态查询失败时，任务可能仍在运行；保留输出中的任务信息，恢复查询而不重新复制。提交阶段网络异常且未取得任务信息时，结果未知，先核对目标表是否已生成，不能自动重提。

## 返回解析

- `+table-list`：读取 `data.tables` 与 `data.total`；兼容分页参数为 `--offset` 和 `--limit`，默认 0 和 300，`limit` 范围 1–300。目标已找到可停止；需要全量列表或判定目标不存在时，从 offset 0 按实际返回条数推进，直到覆盖 total。尚未覆盖 total 却出现空页、offset 不增长或重复时，停止并报告读取不完整，不把单页当全量。
- `+table-get`：读取 `data.table`、`data.fields` 和 `data.views`；它不读取表内记录。创建返回 `data.table`，可能另有字段或所创建视图；重命名返回 `data.table` 和 `data.updated`。真实名称和 ID 取自返回对象，不凭输入推断写入结果。
- 配套的 `+field-list`：读取 `data.fields`，字段键为 `id/name/type`。

不猜 `items/field_id/field_name`，不以空数组掩盖解析失败。

## 创建与维护恢复

- 创建结果未知时先读取现状，结合写前对象、真实返回和目标结构识别本次产物；不能仅凭同名认领表，也不能未确认失败就再次创建。确认已创建则复用其 ID，缺少证据时报告结果未知。
- 带 `--view` 创建时，表已成功但后续视图创建失败，命令仍会报错。读取已生成的表与视图，只补失败步骤，不重跑整次创建。
- 重命名或删除响应丢失时，按写前保存的原表 ID 读取现状，再决定是否仍需执行；不能因旧名称查不到就认定删除成功。读取失败与目标不存在分别处理，身份或权限问题沿用主入口。

### 源文件 `references/view-commands.md`

# 视图生命周期命令

## 适用范围

## 生命周期命令

执行依赖目标表权限，参数以对应子命令的 `--help` 为准。

| 操作 | 命令 | 返回与用途 |
|---|---|---|
| 列出表内视图 | `+view-list` | `data.views`，用于定位或枚举目标表视图 |
| 读取视图详情 | `+view-get` | `data.view`，用于按真实 ID 核对名称与类型 |
| 创建 | `+view-create` | `data.views` 数组 |
| 重命名 | `+view-rename` | 仅更新名称；具体配置使用独立设置命令 |
| 删除 | `+view-delete` | 目标通过 `--view-id` 指定；沿用 CLI confirmation gate |

## 创建名称的传参约束

`+view-create` 的 `--json` 接受单个对象或对象数组，名称与类型放在 `name/type`（如 `{"name":"...","type":"grid"}`），不使用 `--name`、`--view-name` 或 `--view-type`。改名才用 `+view-rename --name`。

## 结果未知时的读取

- 创建结果未知时，先按已返回的 ID 读取；没有 ID 时列出目标表视图，结合名称、类型及调用前现状定位。未确认创建结果前不重复创建，候选不唯一时不能任选一个继续。
- 更新结果未知时，用 `+view-get` 或对应配置 get 检查已保存状态；名称与配置分别读取，不因一种读取成功推断另一种已更新。
- 删除后以成功读取的目标表完整视图列表确认目标 ID 是否仍存在；权限拒绝、网络错误或解析失败不能作为已删除的证据。

### 源文件 `references/view-display.md`

# 视图展示配置命令

## 配置命令索引

| 配置 | 设置 | 读取 | 读取结果 |
|---|---|---|---|
| 筛选 | +view-set-filter | +view-get-filter | data.filter |
| 排序 | +view-set-sort | +view-get-sort | data.sort |
| 分组 | +view-set-group | +view-get-group | data.group |
| 可见字段 | +view-set-visible-fields | +view-get-visible-fields | data.visible_fields |
| 卡片 | +view-set-card | +view-get-card | data.card |
| 时间轴 | +view-set-timebar | +view-get-timebar | data.timebar |

筛选按筛选协议；其余 JSON 形状查对应命令的 `--help`。

## 更新规则

## 按需读取

响应缺少最终配置、后续操作依赖服务端现状、结果未知或用户明确要求核验时，按上表读取对应配置。只有用户要求验证筛选结果或后续决策依赖实际命中记录时，才用同一 Base、表和视图 ID 调 `+record-list --view-id`；参数覆盖和分页见 `Record 读取`（`record-read.md`）。

## 看板视图分组

`kanban` 用 `+view-set-group --json '{"group_config":[{"field":"<分组字段>","desc":false}]}'`，只放 1 个字段。

- 只接受单选、多选、复选框、人员、评分、关联字段。
- 公式、文本、数字、日期、查找引用、创建人等字段会被拒；报错会列出本表可用字段。
- `grid`、`gantt` 分组没有这些限制。

## 分组与汇总边界

`+view-set-group` 只配置分组字段和方向，`+view-get-group` 只读取分组。当前视图命令没有底部或分组 SUM 等聚合的设置和读取命令；分组成功不能证明金额合计已配置。不得猜命令或用未授权 raw API。交付缺口按 `View 决策`（`view.md`） 处理。

## 日历与甘特的时间轴

`calendar`、`gantt` 用 `+view-set-timebar --json '{"start_time":"<开始字段>","end_time":"<结束字段>","title":"<标题字段>"}'`，三个字段都必填。

- 起止只接受日期字段或创建时间；公式日期、更新时间会被拒。

## 配置校验与恢复

字段类型或结构被拒时，按本页限制和命令 `--help` 修正字段引用或请求形状。保存结果异常时重新读取；结果未知按`生命周期恢复`（`view-commands.md`）处理。

### 源文件 `references/view-filter.md`

# 视图筛选配置命令

## 适用范围与前置条件

## 筛选输入协议

`--json` 是 `{logic?, conditions?}` 条件对象；`conditions` 里的 `field` 写表字段名或字段 id。完整结构、operator 和各类型的 value 写法见`共享筛选条件协议`（`shared-filter-tuple.md`）。

## 更新规则

- 更新沿用`公共配置约定`（`view-display.md`）。`logic` 和 `conditions` 共同决定组合语义，不能只提交本次新增的条件而丢掉原有组合。
- 字段优先用真实 id；类型和实际取值以字段定义和记录证据为准。响应缺失、结果未知、后续依赖实际命中或用户明确要求时按`按需读取`（`view-display.md`）处理。

## 设置示例

```bash
lark-cli base +view-set-filter --base-token "<base_token>" --table-id "<table_id>" --view-id "<view_id>" \
  --json '{"logic":"and","conditions":[["状态","intersects",["Doing"]],["负责人","intersects",[{"id":"ou_xxx"}]],["截止时间","empty"]]}'
lark-cli base +view-set-sort --base-token "<base_token>" --table-id "<table_id>" --view-id "<view_id>" \
  --json '{"sort_config":[{"field":"Priority","desc":true}]}'
```

## 清空筛选

## 类型约束与易错点

- 请求结构被拒时，按`条件结构与默认值`（`shared-filter-tuple.md`）核对 tuple，不混用 `+data-query` 的对象协议。
- `formula`、`lookup` 按实际结果类型处理，不按字段名猜值，也不照抄其他字段类型的写法。

### 源文件 `references/workflow-actions.md`

# 工作流普通动作参数契约

## 目录

- 新增记录（AddRecordAction）、更新记录（SetRecordAction）、查找记录（FindRecordAction）

## 新增记录（AddRecordAction）

必填：`table_name`（目标数据表名）；`field_values`（RecordFieldValue[]）。

```json
{"table_name":"订单表","field_values":[
  {"field_name":"客户名称","value":[{"value_type":"text","value":"客户A"}]},
  {"field_name":"金额","value":[{"value_type":"number","value":100}]},
  {"field_name":"创建人","value":[{"value_type":"ref","value":"$.trigger_1.fieldIdxxx"}]}
]}
```

## 更新记录（SetRecordAction）

必填：`table_name`（目标数据表名）；`field_values`（RecordFieldValue[]）。

必填定位：`filter_info`（RecordFilterInfo）与 `ref_info`（RefInfo，引用前置步骤记录）二选一，不得同时缺失或同时非空。

```json
{"table_name":"订单表","max_set_record_num":10,
 "field_values":[{"field_name":"状态","value":[{"value_type":"option","value":{"name":"已完成"}}]}],
 "filter_info":{"conjunction":"and","conditions":[{"field_name":"状态","operator":"is","value":[{"value_type":"option","value":{"name":"待处理"}}]}]}}
```

引用前置触发记录更新：`ref_info` 步骤必须在同一流程前序链中，且记录属于目标表。

```json
{"table_name":"订单表","max_set_record_num":1,
 "field_values":[{"field_name":"状态","value":[{"value_type":"option","value":{"name":"已完成"}}]}],
 "ref_info":{"step_id":"step_trigger"}}
```

## 查找记录（FindRecordAction）

必填：`table_name`（目标数据表名）；`field_names`（检索字段名列表，至少一个）。

必填定位：`filter_info`（RecordFilterInfo）与 `ref_info`（RefInfo）二选一，不得同时缺失或同时非空；省略定位不表示读取全表。

`ref_info.step_id` 必须来自目标表的有效前序记录步骤，不会沿关联字段自动跳表。跨表时，用 `filter_info` 按真实关联值或稳定业务键定位目标，并按业务要求检查 `recordNum`；取得目标表记录后，后续更新才能引用该查找步骤。

`max_set_record_num=1` 仅限制数量，不证明查找唯一或对象正确。完整路径见`跨表唯一定位与更新`（`workflow-examples.md`）。

```jsonc
{"table_name":"客户表","field_names":["客户名称","状态"],
 "should_proceed_when_no_results":true,
 "filter_info":{/* RecordFilterInfo */}}
```

## 应用截图（AppScreenshotAction）

必填 `app_name`（当前 Base 所在 Workspace 内可访问应用的准确名称）、`page_name`（该应用中可访问页面的准确名称）。名称来自用户或已有 `+workflow-get` 配置；目标不明确时先确认，查找失败核对名称、Workspace 和权限。

```json
{"app_name":"销售应用","page_name":"订单看板"}
```

图片输出见 `应用截图输出`（`workflow-outputs.md`）；消息与邮件的使用限制见 `图片与智能总结引用`（`workflow-message-email.md`）。

## 发送消息（LarkMessageAction）

### 参数与约束

| 字段 | 必填 | 说明 |
|------|------|------|
| `receiver` | 是 | ValueInfo[] |
| `send_to_everyone` | 是 | 是否发送给所有人；须与 `receiver` 分别核对，不能只检查指定接收对象而漏看此开关 |
| `title` | 否 | TextRefItem[] 消息标题 |
| `content` | 普通正文时必填 | 有序 text/ref 数组 |
| `attachments` | 否 | 附件引用数组，见 `附件`（`workflow-message-email.md`） |
| `btn_list` | 是 | 按钮列表，不需要时为空数组 |

`ButtonConfig`：`text`（string 按钮文字）；`btn_action`（string：`addRecord` / `setRecord` / `openLink`）；`link`（ValueInfo[]，用于 `openLink`）；`table_name`（string，`addRecord` 必填，先查询真实表名）；`record_values`（RecordFieldValue[]，用于 `addRecord` / `setRecord`）。

### 接收人约束

- 人员、群常量使用 `ValueInfo`（`workflow-values.md`） 的真实身份标识。查人员运行 `lark-cli contact +search-user`；查当前用户运行 `lark-cli contact +get-user`，不传 `--user-id`，读取 `.data.user.open_id`。
- 动态人员接收人须引用普通或系统人员字段，不得改用常量；各执行路径见`人员字段引用`（`workflow-outputs.md`）。关联字段不能作为接收人，须取关联记录的人员字段。
- 不得用公式或查找引用字段作接收人：它们可能通过创建校验，但运行时不发送。
- `receiver` 报 path 不存在时，按 `+field-list` 的字段 ID 修正 `ref` 路径。本轮新建的触发表没有该职责的人员字段时，先加 `{"type":"user"}` 字段并填值，不得改成当前用户的 open_id。

以下示例仅用于已唯一解析的具体人员常量。职责人动态通知按上述约束选择 `ref`，结构见`人员引用示例`（`workflow-outputs.md`），不得沿用固定 `receiver`。

```json
{"receiver":[{"value_type":"user","value":{"id":"ou_xxxx"}}],"send_to_everyone":false,
 "title":[{"value_type":"text","value":"订单通知"}],
 "content":[{"value_type":"text","value":"客户 "},{"value_type":"ref","value":"$.trigger_1.fldCustomerName"},{"value_type":"text","value":" 创建了订单"}],
 "btn_list":[{"text":"查看详情","btn_action":"openLink","link":[{"value_type":"text","value":"https://example.com"}]}]}
```

## 发送邮件（LarkEmailAction）

| data 字段 | 说明 |
|---|---|
| `to` | 收件人数组；邮箱使用 `{"value_type":"text","value":"name@example.com"}`；也支持已解析的 user/group 或合法 ref |
| `cc` / `bcc` | 抄送 / 密送，格式同 `to` |
| `subject` | 主题，text/ref 数组 |
| `content` | 普通正文，有序 text/ref 数组 |
| `attachments` | 附件引用数组，每项均为 `ref`；见 `附件`（`workflow-message-email.md`） |
| `show_source` | **必填 boolean**，是否展示来源；必须显式传 `true` 或 `false`，不能省略或传字符串 |

创建邮件节点时，用户未要求展示来源可显式使用 `show_source:false`；更新时保留完整 GET 中原有布尔值，除非用户要求修改。`--dry-run` 通过不代表服务端接受缺失的必填字段。最小邮件 `data` 示例（收件人须替换为实际解析结果）：

```json
{
  "to": [{"value_type": "text", "value": "name@example.com"}],
  "subject": [{"value_type": "text", "value": "业务通知"}],
  "content": [{"value_type": "text", "value": "请查看本次通知。"}],
  "show_source": false
}
```

## HTTP 请求（HTTPClientAction）

必填：`url`（ValueInfo[]，支持 `text` / `ref` 拼接）。

`raw_body`（ValueInfo[]）仅用于 `body_type=raw`；`form_body`（KeyValue[]）仅用于 `body_type=form-data` 或 `body_type=form-urlencoded`；`response_type` 可为 `none` / `text` / `json`，默认 `json`；`response_value` 是 JSON 字符串形式的响应示例，仅 `response_type=json` 时必填。

```json
{"method":"POST","url":[{"value_type":"text","value":"https://api.example.com/webhook"}],
 "queries":[{"key":"source","value":[{"value_type":"text","value":"workflow"}]}],
 "headers":[{"key":"Content-Type","value":[{"value_type":"text","value":"application/json"}]}],
 "body_type":"raw","raw_body":[{"value_type":"text","value":"{\"record_id\":\""},{"value_type":"ref","value":"$.step_1.recordId"},{"value_type":"text","value":"\"}"}],
 "response_type":"json","response_value":"{\"success\":true,\"message\":\"data fetched successfully\"}"}
```

## 延迟（Delay）

必填：`duration`（延迟分钟数，范围 [1, 120]）。

```json
{"duration":30}
```

## 生成文本（GenerateAiTextAction）

必填：`prompt`（TextRefItem[]，支持 `text` / `ref`）。

```json
{"prompt":[{"value_type":"text","value":"请总结以下内容："},{"value_type":"ref","value":"$.step_1.fieldxxx"}]}
```

## 分析数据（AIAnalysisAction）

必填：`analysis_task`（TextRefItem[]，支持 `text` / `ref` 混排，至少一项有效内容）；`identity_type`（`maker` 固定流程身份 / `triggerPersonal` 流程触发者）。

```json
{"analysis_task":[{"value_type":"text","value":"分析订单趋势"}],
 "analysis_table_names":["订单表","客户表"],"identity_type":"maker",
 "output_instruction":"先给结论"}
```

### 源文件 `references/workflow-ai-agent.md`

# 工作流 AI Agent 节点契约

## 使用范围与依赖

Agent 在运行时理解输入、生成文本或结构化结果，按需调用工具；用 `base +workflow-create/+workflow-update` 创建或更新。

## 节点关系

- 根节点 `AIAgentAction` 的 `data.model` 配模型、`data.memory` 配记忆；不要创建 `AIAgentLLMAction` / `AIAgentMemoryAction` 独立步骤。
- 工具是 `steps` 中的独立步骤，通过根节点 `children.links` 的 `{"kind":"slot","label":"tool","to":"工具步骤ID"}` 挂载。同一工具只挂一个 Agent。
- 主链末节点必须位于 `steps` 数组末尾；工具步骤放在它前面，不能追加到末节点之后。
- 工具步骤没有 `next`；Agent 之后的动作挂在根节点 `next`。工具按需调用，不保证顺序，也不保证都被调用。
- `get` 返回的 `llm/memory` 空链接（`to:""`）可保留；不要填不存在的内部节点 ID。

## 输入与模型

| 字段 | 说明 |
|---|---|
| `prompt` / `system_message` | 输入指令 / 系统设定，text/ref 片段数组；prompt 执行前要有明确内容 |
| `model.name` | 模型 pack ID，如 `doubao_chat_model`；从现有工作流或服务端配置确认，不能凭显示名编造 |
| `model.temperature` / `model.max_token` | 数字 / 正整数；范围和上限随服务端当前模型配置 |
| `model.timeout` | 正整数，单位毫秒，不要填秒数 |
| `model.thinking_mode` | 可选：本地只接受 `auto`（自动／智能匹配）、`quick`（高效执行／即刻执行）、`deep`（探索分析／深入思考）；各模型支持范围由服务端校验 |
| `max_iterations` | 正整数；上限由服务端决定 |
| `enable_streaming_reply` | 布尔，是否流式回复；不替代下游记录或消息动作 |

省略时使用模型默认模式；不要传空字符串或 `null`。不支持所选模式时按错误提示修正或报告限制，不自动替换。

- 新建可运行的 Agent 时显式填写已确认的 `model.name`，不要假定服务端自动选模型。

## 输出配置

| 字段 | 说明 |
|---|---|
| `output_format_type` | `text` / `json` / `form` |
| `json_output` | 结果形状的 JSON 示例字符串，不接受 JSON Schema。字段名、数组结构和标量类型决定下游引用路径 |
| `form_output` | 字段数组，每项 `{name,type,description?}`；type 为 `string/number/boolean/timestamp/fileInfo` |

json 模式必填 `json_output`，form 模式必填非空 `form_output`；不要同时填多种。

## 记忆

## MCP 工具包

只支持下表 5 个 MCP 包。工具步骤类型统一为 `AIAgentMCPAction`，用 `meta.component_id` 选包。

| 能力 | component_id | 常用 tool_list |
|---|---|---|
| 联网搜索 | `search_mcp` | `["web_search"]` |
| 读取 URL | `link_reader_mcp` | `["link_reader"]` |
| 多维表格 | `feishu_base_mcp` | `["add_base_record","update_base_record"]` |
| 飞书用户和云文档 | `openplatform_mcp` | 按需选 `search-user/get-user/search-doc/fetch-doc/create-doc/update-doc/list-docs/fetch-file/get-comments/add-comments` |
| 豆包联网搜索 | `doubao_general_search_mcp` | `["GeneralSearch"]`；可能消耗相应额度 |

- 这 5 个包的工具描述由服务提供，`data.tool_info.description` 不参与编译；调用时机和业务约束写进 Agent 的 `prompt`。
- 上表不是工具全集；服务端用 `GetMCPInfo` 校验真实工具，新增工具只用已确认的真实 key。CLI 没有工具目录查询命令，不要虚构 `+workflow-meta` 等接口。

| MCP data 字段 | 说明 |
|---|---|
| `tool_list` | 工具 key 数组，大小写敏感。省略=服务端默认选择，`[]`=显式空选择；优先显式列出所需工具 |
| `identity_type` | `maker` / `triggerPersonal`。只有按钮、飞书消息触发支持触发人身份；其他触发器用 `maker` |
| `env` | 字符串键值；只设工具需要的项 |

- `openplatform_mcp` 需要运行身份对当前 Base 完成飞书 MCP 授权；报 `UAT is empty` 时提示该身份授权后再运行。CLI 已登录不代表已授权；不要把凭证填进 `env`、prompt、工作流或报告。
- 不支持自定义 MCP、`feishu_doc_mcp`、`doubao_fetch_mcp` 等未列出的包；不要自动换成相近工具，先向用户说明差异。

## 普通 Action 工具

- `FindRecordAction` 查找记录；`AddRecordAction` / `SetRecordAction` 新增 / 修改记录
- `LarkMessageAction` 发飞书消息；`LarkEmailAction` 发飞书邮件（见`节点参数`（`workflow-actions.md`））
- `HTTPClientAction` HTTP 请求；`GenerateAiTextAction` AI 生成文本（注意 `Ai` 大小写）；`AIAnalysisAction` AI 分析
- `APIHubAction` 仅限`已支持的 9 个二方动作`（`workflow-apihub.md`）

`add_base_record`／`update_base_record` 用于新增／更新记录，不能替代记录查询；工具名称和描述不能替代实际读取能力配置。用户明确要求 Agent 时，保留 Agent 根节点。

- 参数必须符合节点协议；不能留空或伪造“AI 自动填写”标记让 Agent 补齐。
- 不要把 Agent 最终输出引用回它自己的工具；要用邮件发送最终结果时，把邮件作为 Agent 之后的普通节点。

## 工具调用说明

```json
{"tool_info":{"description":"需要查询当前库存时调用。"}}
```

- 描述只帮助 Agent 选工具，不替代业务参数、授权，也不强制执行工具。
- `+workflow-update` 提交完整 steps：先 get，保留各工具原有 `tool_info`；传 `{"description":"新说明"}` 替换，传 `null` 清除。省略字段不会保留原描述。空字符串会原样保存，能否启用由服务端校验。
- 只配置 `description`；不要传内部 `AIData/ai_data`、`description_is_user_change` 或 `AIInferList`。`title`、链接 `desc` 和 `meta.op_desc` 不能代替工具描述。

## 输出与引用

| 输出配置 | 下游引用 |
|---|---|
| text | 整体字符串：`$.agent_id` |
| json object | 按示例字段：`$.agent_id.摘要` |
| json 对象内的数组字段 | 输出 `{"items":[{"名称":"文本"}]}` 时，Loop 引用 `$.agent_id.items`，循环内用 `$.loop_id.item.名称` |
| form | 按配置字段名：`$.agent_id.字段名` |

- 顶层 JSON 数组的根引用被识别为 object，不能直接作 Loop 数据源；改用上面的对象包装。
- 不要引用内部 LLM/记忆节点。下游动作优先用 Agent 最终输出，不要假定某个工具一定被调用并引用它的输出。

## 示例：联网整理输入，写入结果表

先查询真实表名和字段 ID，替换示例中的值再提交。每次新建使用新的 `client_token`。

```json
{"client_token":"new-unique-request-id","title":"联网整理后写入结果","steps":[
{"id":"input","type":"AddRecordTrigger","title":"输入","next":"agent","data":{"table_name":"输入表","watched_field_name":"主题"}},
{"id":"agent","type":"AIAgentAction","title":"整理","next":"save","children":{"links":[{"kind":"slot","label":"tool","to":"search"}]},
"data":{"prompt":[{"value_type":"text","value":"联网核实以下主题，输出摘要和来源："},{"value_type":"ref","value":"$.input.fld真实字段ID"}],
"system_message":[{"value_type":"text","value":"只基于查到的结果回答，查询失败明确说明。"}],"model":{"name":"doubao_chat_model"},"max_iterations":5,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
{"id":"search","type":"AIAgentMCPAction","title":"搜索","meta":{"component_id":"search_mcp"},"data":{"tool_list":["web_search"],"identity_type":"maker"}},
{"id":"save","type":"AddRecordAction","title":"保存","data":{"table_name":"结果表","field_values":[{"field_name":"摘要","value":[{"value_type":"ref","value":"$.agent.摘要"}]},{"field_name":"来源","value":[{"value_type":"ref","value":"$.agent.来源"}]}]}}
]}
```

### 源文件 `references/workflow-apihub.md`

# 工作流 APIHub 集成节点契约

## 使用范围与依赖

`APIHubAction` 仅限下列 9 项；不得使用表外 `component_id`、参数、输出，或套用 OpenAPI、MCP 工具、节点捷径。

## 节点公共结构

- 节点用 `type: "APIHubAction"`；`meta.component_id` 取下表标识，参数放 `data.params`。
- `params[].key` 大小写敏感：保留 `endTime`、`userList`，禁改为 `end_time`、`user_list`；每个参数只出现一次。
- `params[].value` 始终为数组，元素为 `{ "value_type": "...", "value": ... }`。
- `meta` 与 `data` 同级。更新前 get 完整工作流，保留节点 `meta` 和连线。
- 作为主链动作时用 `next` 串联；作为 Agent 工具时通过 `slot/tool` 挂载，见 `AI Agent`（`workflow-ai-agent.md`）。
- 可选参数可整项省略；回读的空数组/默认值不表示不支持该字段。
- `CustomAction` 节点捷径协议不同，禁复用其组件标识、表单参数。

## 当前支持的组件

| 能力 | component_id | 必填参数 | 可选参数 |
|---|---|---|---|
| 创建任务 | Automation_Create_Task | rich_summary | collaborator_ids、endTime、rich_description、follower_ids |
| 完成任务 | Automation_Complete_Task | task_id | — |
| 取消完成任务（重启） | Automation_Uncomplete_Task | task_id | — |
| 删除任务 | Automation_Delete_Task | task_id | — |
| 创建日程 | Automation_Create_Schedule | startTime、endTime、calendarId | summary、attendees、description、location、needNotification |
| 删除日程 | Automation_Delete_Schedule | calendarId、eventId | needNotification |
| 创建群组 | Automation_Create_Group | name、userList、owner | description、topBase |
| 添加群成员 | Automation_Add_Group_Member | group、userList | — |
| 移除群成员 | Automation_Delete_Group_Member | group、userList | — |

## 参数值类型

| 参数 | value_type | 值与约束 |
|---|---|---|
| rich_summary、rich_description、summary、name、description、location | text/ref | text：字符串；任务标题、群名称必填 |
| startTime、endTime | date/ref | date：日期时间串，如 `2026-09-30 18:00`；结束须晚于开始；禁用未定义相对时间对象 |
| collaborator_ids、follower_ids、userList、owner | user/ref | user：`{ "id": "ou_...", "name": "..." }`；owner 单选 |
| attendees | user/group/ref | 可含人员或群组 |
| group | group/ref | `{ "id": "oc_...", "name": "..." }`，单选；动态 ref 引建群输出 group/group_chat，禁引文本字段、groupShareLink |
| needNotification、topBase | boolean/ref | JSON true/false，禁字符串 |
| task_id、删除日程的 calendarId/eventId | text/ref | 真实 ID/前置输出；禁名称、URL、臆造 ID |
| 创建日程的 calendarId | 仅 option | `{ "id": "真实日历ID", "name": "日历名称" }`；禁 text、纯 ref |

- 删除日程、删除任务、移除群成员都作用于真实对象，必须明确目标。移除成员不等于解散群。
- `topBase` 表示把当前多维表格加到群顶部标签页。
- 创建任务：`collaborator_ids` 是负责人，`follower_ids` 是关注人，角色不同，可同时填。`endTime`（截止时间）、`rich_description`（描述）用户未要求时可省略。标题、描述可混排常量与前置字段引用。可选参数与 `rich_summary` 同放 `data.params`，人员替换为真实查询结果：

```json
[{"key":"collaborator_ids","value":[{"value_type":"user","value":{"id":"<负责人open_id>","name":"<姓名>"}}]},
{"key":"endTime","value":[{"value_type":"date","value":"2026-09-30 18:30"}]}]
```

## 资源查询与标识

按下表入口查询，ID 取查询结果/工作流输出；只有语法或版本不确定、调用失败时再查相应命令 `--help` 或 `schema`。

| 资源 | 查询入口 | 节点保存内容 |
|---|---|---|
| 人员 | `lark-cli contact +search-user`；当前用户：`contact +get-user` | open_id、名称；禁内部数字 ID |
| 已有群组/成员 | `lark-cli im +chat-search`、`im +chat-members-list` | chat_id、名称 |
| 日历 | `lark-cli calendar calendars primary` / `calendar calendars list` / `calendar calendars search` | 日历 ID、名称 |
| 已有日程 | `lark-cli calendar +search-event` / `calendar +agenda` / `calendar +get` | 日历 ID、日程 ID |
| 已有任务 | `lark-cli task +search` / `task +get-my-tasks` | 任务 ID |

## 输出引用

| 创建节点 | 可引用输出 | 后续用途 |
|---|---|---|
| 创建任务 | `$.<stepId>.taskId`、`$.<stepId>.applink`、`creator`、`createTime` | `task_id` 引 `taskId`；消息/记录的详情链接引 `applink` |
| 创建日程 | `$.<stepId>.calendarId`、`scheduleId`、`meetingUrl`、`creator` | 删除时 `eventId` 引 `scheduleId`，`calendarId` 引同名输出 |
| 创建群组 | `$.<stepId>.group`、`groupShareLink` | 添加/移除成员的 `group` 引群对象 |

- `applink` 是创建任务返回的任务 AppLink，禁用 `taskId` 拼接。
- 其余 6 项无可引用业务输出。禁自拼 `.data`/`.output`/`.result` 层或推测 creator/group 下钻字段；以服务端返回、校验为准。
- `group` 须引群对象。若 `pathType "1"` 不匹配允许类型 `[23, baseGroup, groupList]`：先以 `+field-list` 核对字段类型，再按`群字段`（`field-config.md`）改引群对象；写回按 `RecordFieldValue`（`workflow-values.md`） 构造。类型不匹配≠平台不支持，禁以通知替代群成员变更。

## 记录结果读取

查看工作流写入的记录时，`+record-list` 用 `--format json`；按 `data.fields` 列顺序读 `data.data` 行数组，禁按 `row.fields` 解析。以 `offset` 分页；全量核对须读到 `has_more=false`。

## 示例

### 完整示例：新增记录时创建任务

先查询并替换真实表名、监控字段名；每次创建生成新 `client_token`。示例不设负责人，避免加入未指定的人。

```json
{"client_token":"<唯一值>","title":"新增记录时创建任务","steps":[
{"id":"new_record","type":"AddRecordTrigger","title":"新增记录","data":{"table_name":"订单表","watched_field_name":"状态"},"next":"create_task"},
{"id":"create_task","type":"APIHubAction","title":"创建任务","meta":{"component_id":"Automation_Create_Task"},"data":{"params":[{"key":"rich_summary","value":[{"value_type":"text","value":"处理记录"}]}]}}]}
```

### 源文件 `references/workflow-commands.md`

# 工作流生命周期命令

## 使用说明

步骤请求体按`步骤图结构`（`workflow-schema.md`）构造。`+workflow-list` 读 `data.items`；`+workflow-get` 的 `data` 直接含 `workflow_id`、`title`、`status`、`steps`，没有 `workflow` 外层。`+workflow-create` 成功后默认 `disabled`。

## 更新与启停

`+workflow-update` 是完整替换：以 `+workflow-get` 结果为基线，保留 `title`、`status`、`steps`，复制 `steps` 的全部嵌套内容，只改本次目标路径；不得只按常用字段重拼。

请求体里的 `status` 不切换运行态；启停只用 `+workflow-enable`／`+workflow-disable`。响应缺少状态、结果未知或用户明确要求核验时再 get。更新前读取完整定义以保留未修改步骤；平台返回顺序和只读元数据变化不算业务变更。

## 写入预检

正式 `+workflow-create`／`+workflow-update` 已执行本地校验，正常请求直接提交。仅在用户要求预览、复杂完整替换需要调试或正式请求失败时使用 `--dry-run`；它不调用服务端。`--no-validate` 可跳过本地配置校验，但非法 JSON、非对象顶层、必填命令参数仍检查，服务端校验不受影响。

## 创建并启用示例

```bash
lark-cli base +workflow-create --as user --base-token "<base_token>" --json @workflow.json
lark-cli base +workflow-get --as user --base-token "<base_token>" --workflow-id "<wkf_id>"
lark-cli base +workflow-enable --as user --base-token "<base_token>" --workflow-id "<wkf_id>"
```

## 最小请求体

```bash
lark-cli base +workflow-create --base-token "<base_token>" --as user --json '{
"client_token":"<本次创建唯一，如 wkf-20261021-001>","title":"库存不足提醒","steps":[
{"id":"trigger_1","type":"ChangeRecordTrigger","title":"库存状态变为不足","next":"action_1","data":{"table_name":"商品表","condition_list":[{"conjunction":"and","conditions":[{"field_name":"库存状态","operator":"is","value":[{"value_type":"option","value":{"name":"不足"}}]}]}]}},
{"id":"action_1","type":"LarkMessageAction","title":"通知负责人","next":null,"data":{"receiver":[{"value_type":"ref","value":"$.trigger_1.<负责人字段 fld_id>"}],"send_to_everyone":false,"title":[{"value_type":"text","value":"库存不足"}],"content":[{"value_type":"text","value":"请及时补货"}],"btn_list":[]}}]}'
```

- 顶层键是 `client_token`、`title`、`steps`，不是 `name`、`workflow_name`、`trigger`、`actions`。同一 `client_token` 重提会报 `recommit request`，要换 token。
- 每个 step 必有 `id`、`type`、`title`、`data`；`next` 是字符串或 `null`；分支连线写 `children.links`。`AddRecordTrigger` 的 `data` 必带 `table_name` 和 `watched_field_name`（写主字段名）。
- `condition_list` 是数组。`FindRecordAction`／`SetRecordAction` 的 `filter_info` 写 `{"conjunction":"and","conditions":[...]}`，条件结构同上例；`value` 一律是数组。单选值写 `{"value_type":"option","value":{"name":"x"}}`，文本写 `{"value_type":"text","value":"x"}`。
- 接收人写 `[{"value_type":"ref","value":"$.<step_id>.<fld_id>"}]` 或 `[{"value_type":"user","value":{"id":"ou_xxx"}}]`，不能是字符串。
- 日期常量只有 `today`／`tomorrow`／`yesterday`／`now` 或具体日期；`ReminderTrigger` 的 `field_name` 必须是日期字段；分支条件不引用公式字段。

## 创建幂等与恢复

- 每个独立创建意图生成并随请求体保存一个唯一 `client_token`（如 UUID）；同一意图重试复用原 token。不照抄占位值，不靠换 token 绕过重复拦截。
- `recommit request`、超时或部分失败后：有 ID 先 get；无 ID 在目标 Base list 并回读。已创建就沿用该 ID，不再 create；同名不能证明是同一请求。
- 只有确认未创建且授权仍有效时，才恢复未完成请求。明确校验拒绝且确认未创建时，可修正请求体并生成、保存新 token；超时或重复提交不算确认。
- 无法确认时标记“不确定／未完成”，不换 token 盲建。一般失败按`通用调用恢复`（`shared-cli-invocation.md`）分流，沿用主入口恢复预算。

## 常见错误速查

| 错误 | 原因 → 恢复 |
|---|---|
| path "xxx" does not exist in the output path tree | ref 路径或 stepId 错 → 确认 stepId 在 steps 中；路径以 `$.` 开头并用 fieldId：写 `$.step_1.fldXXX`，不写 `$.step_1.客户名称` |
| recordInfo.conditions must be non-empty | `condition_list` 写成 `[]` → `ChangeRecordTrigger` 必须写非空条件；其他触发器条件可选且本次不需要时写 `null` 或省略；见`触发器协议`（`workflow-triggers.md`） |
| At least one of filter info and ref info is required | 缺定位 → SetRecordAction、FindRecordAction 的 `filter_info` 和 `ref_info` 二选一，另一项写 `null`；两者同时非空也错 |
| client token is empty | 缺 `client_token` → 生成唯一值；重试按上节 |
| valueType 'text' not allowed for fieldType '3' | select 格式错 → 改用 option |
| Undefined Step Type | StepType 不支持 → 用 AddRecordTrigger，不用 CreateRecordTrigger |
| prompt references an unknown reference from step | stepId 不存在 → 引用步骤须在同一 workflow 的 steps |
| [2200] Internal Error | ID 重复或 next/children.links 指向不存在步骤 → ID 唯一；检查引用 |
| 工作流结构不完整 | 缺 children → 按`协议`（`workflow-control-flow.md`）配置 IfElseBranch、SwitchBranch、AIClassificationBranch、Loop；AIAgentAction 工具依 `AI Agent`（`workflow-ai-agent.md`）用 children.links 挂载；Trigger/普通 Action 不设置 |
| recordInfo.stepId ... is not a valid previous record step for table ... | `ref_info` 前序记录不属于目标表或不在可用路径 → 跨表先按关联值或唯一业务键查目标表，再引用查找结果更新，见`跨表定位示例`（`workflow-examples.md`）；不得删写入动作改发通知 |

### 源文件 `references/workflow-control-flow.md`

# 工作流分支与循环契约

## 条件分支（IfElseBranch）

`children.links` 必须含 `if_true`、`if_false`。省略 `next` 或设为 `null`；不得设置公共后继，分支尾部不得指向同一 step ID，必须独立成链。见 `JSON 示例`（`workflow-examples.md`）。

必填 `condition`：OrGroup，结构为 `(A and B) or (C and D)`。

```json
{"condition":{"conjunction":"or","conditions":[{"conjunction":"and","conditions":[{"left_value":{"value_type":"ref","value":"$.step_1.fieldxxx"},"operator":"isGreater","right_value":[{"value_type":"number","value":1000}]}]}]}}
```

## 多路分支（SwitchBranch）

| 字段 | 必填 | 约束 |
|---|---|---|
| `mode` | 否 | `exclusive`：仅执行一个命中分支；`parallel`：执行全部命中分支。默认 `exclusive` |
| `no_match_action` | 否 | 仅 `exclusive`：`classifyToOther`（其他分支）/`fail`（报错终止）；默认前者 |
| `fail_mode` | 否 | 仅 `parallel`：`partialSuccess`（部分成功即继续）/`fail`（任一失败即终止）；默认前者 |
| `match_mode` | 否 | 仅 `parallel`：全不命中时 `noneMatchSkip`（跳过继续）/`noneMatchFail`（报错终止）；默认前者 |
| `child_branch_list` | 是 | BranchItem[]，1-10 项；每项含 string `name`（名称）、OrGroup `condition`（条件） |

```json
{"mode":"exclusive","no_match_action":"classifyToOther","child_branch_list":[{"name":"高优先级",
"condition":{"conjunction":"or","conditions":[{"conjunction":"and","conditions":[{"left_value":{"value_type":"ref","value":"$.step_1.fieldxxx"},"operator":"is","right_value":[{"value_type":"text","value":"P0"}]}]}]}}]}
```

## AI 分类分支（AIClassificationBranch）

| 字段 | 必填 | 约束 |
|---|---|---|
| `classes` | 是 | 至少 2 项，每项必须含 `name`、`desc` |
| `classes[].name` | 是 | 等于普通 `children.links[].desc` |
| `classes[].desc` | 是 | 可为空字符串 |
| `content` | 是 | TextRefItem[]；支持 `text`/`ref` |
| `classification_rule` | 否 | 全局分类规则纯文本 |
| `no_match_action` | 否 | 无匹配：`classifyToOther` 默认分支；`fail` 节点失败；默认前者 |

命中步骤必须写入 `children.links`。普通边写 `kind:"case"`、稳定 `label:"branch_1"`/`"branch_2"`、与 `classes[i].name` 一致的 `desc`；`to` 指向入口 step。
`no_match_action` 为 `classifyToOther` 时必须加默认边 `{"kind":"case","label":"default","desc":"默认分支","to":"step_other_action"}`；为 `fail` 时不得加默认边。

```json
{"classes":[{"name":"Bug","desc":"功能报错、异常、不可用或结果错误"},{"name":"功能建议","desc":"希望新增能力或优化现有功能"}],"content":[{"value_type":"text","value":"请根据反馈内容判断类型："},{"value_type":"ref","value":"$.step_trigger.fldFeedback"}],"classification_rule":"信息不足时判定为无法匹配。"}
```

## 循环（Loop）

`children.links` 必须含指向循环体入口的 `kind:"loop_start"` 边；`next` 指向循环后的节点。`Loop.data` 必须传 `ref`，通常引用 `FindRecordAction.fieldRecords`。

必填 `data`：ValueInfo[]，仅支持一个 `ref`。可选 `loop_mode` 决定单次错误时是否继续：`end` 终止，`continue` 继续；`max_loop_times` 为最大循环次数。

```json
{"loop_mode":"continue","max_loop_times":100,"data":[{"value_type":"ref","value":"$.find_record_stepIdxxx.fieldRecords"}]}
```

### 源文件 `references/workflow-examples.md`

# 工作流完整示例

先读`步骤图结构`（`workflow-schema.md`），再按索引取对应形态的完整示例；涉及具体节点、条件、赋值或引用时继续读对应协议。只列流程、读状态或改名称／文案时不加载示例。
每次独立创建时生成并保存新的 `client_token`，不提交占位符。把 `fld…` 换成 `+field-list` 返回的字段 ID；`ref` 引用 fieldId，不引用字段名。

## 示例索引

| 形态 | 示例 |
| --- | --- |
| 新增触发、消息 | [新增记录触发 + 发送消息](#新增记录触发--发送消息) |
| 条件分支、修改记录 | [条件分支（IfElseBranch）](#条件分支ifelsebranch) |
| 查找、唯一性判断、跨表更新 | [跨表唯一定位与更新](#跨表唯一定位与更新) |
| 多路分支、延时 | [多路分支（SwitchBranch）](#多路分支switchbranch) |
| 定时、查找、循环内分支、消息、AI 文本 | [组合场景](#组合场景定时查找循环分支消息) |
| 按钮、HTTP、新增记录 | [按钮触发 + 调用外部接口 + 写入同步日志](#按钮触发--调用外部接口--写入同步日志) |
| 外部 HTTP 请求触发 | [外部 Webhook 触发通知](#外部-webhook-触发通知) |
| 查找记录后汇总成一条消息 | `多记录消息与正文示例`（`workflow-message-email.md`） |
| AI 分类 | [AI 分类（用户反馈自动分流）](#ai-分类用户反馈自动分流) |
| AI Agent 联网整理 | `workflow-ai-agent.md` |
| APIHub 创建任务 | `workflow-apihub.md` |

## 新增记录触发 + 发送消息

订单表新增记录时给负责人发消息。只有用户说“通知我”时，才把接收人写成当前用户常量 `{"value_type":"user","value":{"id":"<contact +get-user 的 open_id>"}}`。

```json
{
  "client_token": "<唯一 token>", "title": "新订单通知",
  "steps": [
    {"id":"t","type":"AddRecordTrigger","title":"新增订单","next":"m","data":{"table_name":"订单表","watched_field_name":"订单号","condition_list":null}},
    {"id":"m","type":"LarkMessageAction","title":"发送通知","next":null,"data":{
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

## 条件分支（IfElseBranch）

```json
{
  "client_token":"<唯一 token>","title":"金额判断",
  "steps":[
    {"id":"t","type":"AddRecordTrigger","title":"新增订单","next":"b","data":{"table_name":"订单表","watched_field_name":"金额"}},
    {"id":"b","type":"IfElseBranch","title":"判断金额","next":null,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    {"id":"s","type":"SetRecordAction","title":"自动审核","next":null,"data":{"table_name":"订单表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"状态","value":[{"value_type":"option","value":{"name":"已自动审核"}}]}]}}
  ]
}
```

- `children.links` 必须同时含 `if_true`、`if_false`。省略 `next` 或设为 `null`；两个分支尾部不得指向同一 step ID，每个分支维护独立链路。
- `condition` 是 OrGroup 结构（外层 or、内层 and），支持 `(A and B) or (C and D)`。分支内用 `ref_info` 引用触发记录，用 `filter_info` 批量筛选记录。

## 跨表唯一定位与更新

```json
{
  "client_token":"<唯一 token>","title":"唯一定位并回写","status":"disabled",
  "steps":[
    {"id":"t","type":"AddRecordTrigger","title":"新增订单","next":"f","data":{"table_name":"订单表","watched_field_name":"订单号"}},
    {"id":"f","type":"FindRecordAction","title":"按编号查客户","next":"b","data":{"table_name":"客户表","field_names":["客户编号","日期"],"should_proceed_when_no_results":true,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    {"id":"u","type":"SetRecordAction","title":"回写目标日期","next":null,"data":{"table_name":"客户表","max_set_record_num":1,"ref_info":{"step_id":"f"},"field_values":[{"field_name":"日期","value":[{"value_type":"ref","value":"$.t.fldOrderDate"}]}]}},
    {"id":"e","type":"SetRecordAction","title":"记录源异常","next":null,"data":{"table_name":"订单表","max_set_record_num":1,"ref_info":{"step_id":"t"},"field_values":[{"field_name":"定位异常","value":[{"value_type":"text","value":"编号未唯一匹配，目标未更新"}]}]}}
  ]
}
```

- `f.filter_info` 引用源表业务键；`u.ref_info` 必须引用查到的目标记录，不得写成源表触发步骤。`should_proceed_when_no_results: true` 只为让零结果也进入数量判断；两个分支各自结束，异常分支不修改目标表。
- 唯一、无匹配、重复编号三种分支的定义必须完整；仅在用户明确要求 E2E 实测并授权真实副作用时准备样例并触发。分开报告定义保存与实际执行。
- 此例只实现日期回写。若还要求累计字段或状态联动，按真实累计值和业务状态配置计算／动作，覆盖部分完成和全部完成；不得因日期更新成功就声称其他联动已实现。

## 多路分支（SwitchBranch）

```json
{
  "client_token":"<唯一 token>","title":"优先级分流",
  "steps":[
    {"id":"t","type":"AddRecordTrigger","title":"新增订单","next":"b","data":{"table_name":"订单表","watched_field_name":"优先级"}},
    {"id":"b","type":"SwitchBranch","title":"分类","next":null,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    {"id":"p1","type":"SetRecordAction","title":"标记高优先级","next":null,"data":{"table_name":"订单表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"状态","value":[{"value_type":"text","value":"高优先级待处理"}]}]}},
    {"id":"o","type":"SetRecordAction","title":"标记其他","next":null,"data":{"table_name":"订单表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"状态","value":[{"value_type":"text","value":"待分类"}]}]}}
  ]
}
```

- `kind: "case"` 的 `label` 按顺序对应 `child_branch_list` 的条件；`mode: "exclusive"` 表示第一个匹配分支执行后停止。
- `no_match_action: "classifyToOther"` 表示无匹配时走最后一个 `case`（兜底）；`"fail"` 表示无匹配时失败。

## 组合场景（定时+查找+循环+分支+消息）

```json
{
  "client_token":"<唯一 token>","title":"每日分级通知",
  "steps":[
    {"id":"t","type":"TimerTrigger","title":"每天 9 点","next":"f","data":{"rule":"DAILY","start_time":"2025-01-01 09:00","is_never_end":true}},
    {"id":"f","type":"FindRecordAction","title":"查找昨天记录","next":"l","data":{"table_name":"订单表","field_names":["金额","负责人"],"should_proceed_when_no_results":false,
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

- `Loop.data` 中的 `data` 必须传 `ref` 数据源，通常为 `FindRecordAction.fieldRecords`；`children.links` 必须含 `kind: "loop_start"` 并指向循环体；`Loop.next` 指向循环结束后的节点。
- 循环体用 `$.{loopStepId}.item.{fieldId}` 引当前记录字段；用 `$.{loopStepId}.index` 取从 `0` 开始的索引。

## 按钮触发 + 调用外部接口 + 写入同步日志

```json
{
  "client_token":"<唯一 token>","title":"按钮同步",
  "steps":[
    {"id":"t","type":"ButtonTrigger","title":"点击按钮","next":"h","data":{"button_type":"buttonField","table_name":"客户表"}},
    {"id":"h","type":"HTTPClientAction","title":"调用接口","next":"r","data":{
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
      "raw_body":[{"value_type":"text","value":"{\"name\":\""},{"value_type":"ref","value":"$.t.fldCustomer"},{"value_type":"text","value":"\",\"source_record_id\":\""},{"value_type":"ref","value":"$.t.recordId"},{"value_type":"text","value":"\"}"}],
  ]
}
```

- `ButtonTrigger` 用于人工确认后再执行的场景，如同步外部系统、发起审批。`button_type: "buttonField"` 表示按钮挂在记录上，可直接引用当前记录字段和 `recordId`。`raw_body` 用 `text + ref + text` 拼接 JSON。
- `HTTPClientAction` 输出：`response_type=none` 时不可引用；`response_type=text` 时只用 `$.stepId` 引全文；`response_type=json` 时用 `$.stepId.body` 引 body、`$.stepId.body.字段名` 引字段；`$.stepId.status_code` 是 HTTP 状态码。
- 后续只能引用 `response_value` 声明的字段。

## AI 分类（用户反馈自动分流）

```json
{
  "client_token":"<唯一 token>","title":"反馈分类",
  "steps":[
    {"id":"t","type":"AddRecordTrigger","title":"新增反馈","next":"b","data":{"table_name":"反馈表","watched_field_name":"反馈内容"}},
    {"id":"b","type":"AIClassificationBranch","title":"AI 分类","next":null,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    {"id":"s1","type":"SetRecordAction","title":"标记投诉","next":null,"data":{"table_name":"反馈表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"分类","value":[{"value_type":"text","value":"投诉"}]}]}},
    {"id":"s2","type":"SetRecordAction","title":"标记咨询","next":null,"data":{"table_name":"反馈表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"分类","value":[{"value_type":"text","value":"咨询"}]}]}},
    {"id":"s3","type":"SetRecordAction","title":"标记待复核","next":null,"data":{"table_name":"反馈表","ref_info":{"step_id":"t"},"field_values":[{"field_name":"分类","value":[{"value_type":"text","value":"待人工复核"}]}]}}
  ]
}
```

## 外部 Webhook 触发通知

需要限制来源时，将示例 IP `<REDACTED_IP>` 替换为调用方真实公网出口 IPv4；不限制来源时省略 `ip_allow_list`，不要直接使用示例 IP。

```json
{"client_token":"unique-create-request-id","title":"外部事件触发","steps":[{"id":"trigger_webhook","type":"WebhookTrigger","title":"接收外部事件","next":"action_1","data":{"ip_allow_list":["<REDACTED_IP>"],"enable_bearer_check":true,"output_json":"{\"event\":\"string\"}"}},{"id":"action_1","type":"LarkMessageAction","title":"发送通知","next":null,"data":{"receiver":[{"value_type":"user","value":{"id":"ou_owner"}}],"send_to_everyone":false,"title":[{"value_type":"text","value":"外部事件通知"}],"content":[{"value_type":"ref","value":"$.trigger_webhook.body.event"}],"btn_list":[]}}]}
```

### 源文件 `references/workflow-message-email.md`

# 工作流消息与邮件

基础字段、接收人约束和最小示例见 `消息`（`workflow-actions.md`）／`邮件`（`workflow-actions.md`）。按需求或 `+workflow-get` 已有配置读取对应章节；完整更新须保留已有配置，即使本轮只改普通文字。

| 需求或已有配置 | 读取 |
|---|---|
| 标题、列表、样式、整体链接、分隔线；`content_type:rich_text` / `rich_text_content` | [富文本正文](#富文本正文) |
| 仪表盘截图、应用截图、仪表盘智能总结 | [图片与智能总结引用](#图片与智能总结引用) |
| 图片或其他附件 | [附件](#附件) |
| 多记录汇总、表格或列表展示 | [一条消息展示多条记录](#一条消息展示多条记录) |
| 标题背景色、按钮样式、触发 Workflow、修改前序记录、防重复点击或互斥 | [标题背景色与按钮扩展](#标题背景色与按钮扩展) |

## 富文本正文

```json
{"content_type":"rich_text","rich_text_content":[{"type":"paragraph","line_marker_list":[{"type":"heading","level":1}],"value":[{"value_type":"text","value":"状态更新通知","style":{"bold":true,"color":"blue"}}]},{"type":"paragraph","value":[{"value_type":"ref","value":"$.find_1.recordNum"},{"value_type":"link","value":{"text":[{"value_type":"text","value":"查看详情"}],"link":[{"value_type":"ref","value":"$.find_1.firstfieldsRecord.detail_link"}]}}]},{"type":"horizontalLine"},{"type":"paragraph","value":[]}]}
```

- block 为 `paragraph` 或 `horizontalLine`；paragraph 的 value 可以是空数组，保留空段；段内 `\n` 保持用户换行。line_marker_list 可省略。普通/富文本模式切换时仅提交对应的 content 或 rich_text_content，不能同时出现；富文本必须显式 content_type rich_text。
- marker 支持 `heading`（level 1/2/3）、`unorderedList`、`orderedList`；列表 `level` 使用正整数。`orderedList` 只必填 type/level，`order_id` 和 `order` 都可省略。
- `order_id` 区分独立列表；连续列表可省略，同组跨普通段落或其他块继续编号。另起列表使用新的 `order_id`。
- `order` 仅用于序列首项起点（默认 1）；后续项省略则递增，显式值须匹配计算结果，不在中途重启。父序列跨子层继续，重新进入子层时另起子序列。
- 完整更新保留 GET 中的 `order_id` / `order`，只改文本时不重排编号。
- 片段为 text/ref/link；style 仅作用于当前片段，不向相邻片段继承。整行同样式须覆盖行内所有片段，纯文本可合并。支持 bold/italic/strikethrough 布尔及七色 `gray/red/orange/yellow/green/blue/purple`；link 整体只设外层 style，text/link 为非空 text/ref 数组，子项无 style、不嵌套 link、不插入媒体。
- 读取无法表达的存量片段时沿用文字占位或过滤，不能视为保留原始片段。
- 本地与服务端校验、`--no-validate` 和完整更新规则见 `命令契约`（`workflow-commands.md`）。

## 图片与智能总结引用

| 引用 | 消息普通／富文本正文 | 邮件普通／富文本正文 |
|---|---|---|
| 仪表盘截图 | 支持 | 支持 |
| 仪表盘智能总结 | 支持 | 不支持 |
| 应用截图 | 支持 | 不支持；使用 [附件](#附件) |

仪表盘引用须在 `extra_info.dashboard_name` 填准确仪表盘名称，通过 `+dashboard-list` 确认；目标不明确时先澄清。应用截图须引用已有 `AppScreenshotAction`，输入参数见 `应用截图`（`workflow-actions.md`）。这些图片与智能总结引用仅适用于 `ReminderTrigger`、`TimerTrigger`、`ButtonTrigger`。

邮件普通或富文本正文不支持应用截图，提交时明确报错并提示使用 `attachments`。保持正文片段顺序。

## 附件

## 一条消息展示多条记录

消息普通正文 `content` 可引用 `$.<find_step_id>.fieldRecords`，前置节点必须为同一流程中当前消息之前的 `FindRecordAction`。`extra_info.field_name_list` 可省略；提供时须为非空、不重复的字段名数组，按数组顺序展示，省略则使用查找节点已选择的字段。先通过 `+field-list` 核对真实字段名；消息展示可能受条数上限限制，不能承诺任意数量均能完整展示。普通正文按列表展示；富文本记录展示另见 [富文本正文](#富文本正文)。

```json
[
  {"value_type":"text","value":"以下订单需要处理：\n"},
  {"value_type":"ref","value":"$.step_find_orders.fieldRecords","extra_info":{"field_name_list":["客户名称","订单金额","状态"]}}
]
```

- 富文本只有全部记录引用 `$.<find_step_id>.fieldRecords` 可按表格或列表展示：使用 `extra_info.display_type=table/list` 与有序、非空、不重复的 `field_name_list`；省略字段列表时使用查找节点的字段选择。首条记录必须选择具体字段 `$.<find_step_id>.firstfieldsRecord.<field_id>`，字段路径从该节点输出中取得；不能直接插入 `firstfieldsRecord` 整行，即使提供 `field_name_list` 也不支持。用户要求表格时保留 `display_type:"table"`。
- GET 可能为标量字段引用、视图链接和动态链接中的引用附带 `extra_info.table_name` 表名注释和 `extra_info.view_name` 视图名注释，完整更新时原样保留这些字符串注释；`display_type` 和 `field_name_list` 仍仅适用于记录引用。

## 标题背景色与按钮扩展

| data 字段 | 必填 | 说明 |
|---|---|---|
| `title_template_color` | 否 | 标题背景色：`none` / `blue` / `wathet` / `turquoise` / `green` / `yellow` / `orange` / `red` / `carmine` / `violet` / `purple` / `indigo` / `grey`；新建省略时默认 `purple`，`none` 清除背景。普通/富文本正文均支持；完整更新先 GET，再保留回读字段提交完整配置 |
| `button_config` | 否 | 整组按钮的防重复点击模式与互斥配置，字段见下文 |

| 字段 | 类型 | 说明 |
|---|---|---|
| `btn_action` | string | `addRecord` / `setRecord` / `openLink` / `triggerWorkflow` |
| `style` | string | `default` / `primary` / `danger` |
| `workflow_id` | string | `triggerWorkflow` 的目标 Workflow 稳定 ID；须为同一 Base 内兼容消息按钮来源的 `ButtonTrigger`，不支持 `TimerTrigger` 等其他触发器；先 GET 确认，配置时可保持 disabled |
| `record_type` | string | `setRecord` 引用前序记录时必须为 `Ref`；修改触发记录时省略 |
| `record_info` | object | `setRecord` 的前序记录来源：`{"step_id":"<step_id>"}`；来源为 `FindRecordAction` 时还须传 `"type":"firstRecord"`，只修改首条结果 |
| `not_repeat_click` | boolean | 是否启用防重复点击；仅适用于 `addRecord` / `setRecord` / `triggerWorkflow`，`openLink` 不支持启用防重复点击：`true` 被拒绝，`false` 作为关闭状态被忽略 |

`setRecord` 的目标表由记录来源决定。修改触发记录时省略 `record_type` 和 `record_info`；引用前序记录时传 `record_type:"Ref"` 与 `record_info.step_id`，来源可以是可用的记录触发器、新增/修改记录动作或记录循环的当前项。引用查找记录时须额外传 `record_info.type:"firstRecord"`，不能批量修改查找结果全集。来源必须位于当前消息之前，字段赋值使用该来源表的真实字段名。

| 字段 | 类型 | 说明 |
|---|---|---|
| `not_repeat_click_mode` | string | `AllUser`（默认）：点击后对所有人禁用该按钮；`OnlySelf`：仅对点击者禁用。只影响启用了 `not_repeat_click` 的操作按钮 |
| `mutual_exclusion` | boolean | 默认 `false`；`true` 表示整组按钮只允许点击其中一个，须配合 `AllUser` |

仅开启互斥时，才要求至少有一个 `addRecord` / `setRecord` / `triggerWorkflow` 按钮显式设置 `not_repeat_click:true`；单独设置 `OnlySelf` 没有此要求。互斥时，操作按钮的 `not_repeat_click` 不能显式为 `false`，但 `openLink` 的 `false` 会被忽略。更新时保留 GET 中原有的按钮及整组配置；省略 `button_config` 会恢复默认值。

### 源文件 `references/workflow-outputs.md`

# 工作流输出与引用契约

## 目录

## 使用范围与依赖

人员接收人另读本页人员章节和`接收人约束`（`workflow-actions.md`）；查找后循环取关联人员不得只读通用路径或触发器输出。输入按对应协议构造。

## 引用路径格式

```text
$.{stepId}
$.{stepId}.{pathId}
$.{stepId}.{pathId}.{childPathId}
$.{stepId}.{pathId}.{childPathId}.{grandChildPathId}
```

## 字段引用与路径校验

字段路径用真实 field ID，不用展示名。以各表 `+field-list` / `+field-get` 取 ID、类型；`+workflow-get` 的字段 `ref` 仅有 ID，按各表清单映射名称。条件、消息等 `ref` 均用服务端可用路径。

遇 `path does not exist` 或 pathType 不兼容，检查前置 step ID、字段 ID、输出类型，按错误列出的路径修正；不得改用展示名、当前用户或静态文本规避。

## 节点输出能力总览

## 仪表盘引用

| 内容 | ref 的 `value` |
|---|---|
| 仪表盘截图 | `$.dashboard.image` |
| 仪表盘智能总结 | `$.dashboard.aiAnalysis` |

名称配置、正文支持范围与触发器限制见 `图片与智能总结引用`（`workflow-message-email.md`）。

## 触发器节点输出

### 记录触发器（AddRecordTrigger / ChangeRecordTrigger / SetRecordTrigger / ReminderTrigger）

| pathId | 含义 |
|---|---|
| `{fieldId}` | 配置表全部字段或指定字段 ID 的字段值；可下钻属性 |
| `{fieldId}.fieldId` / `{fieldId}.fieldName` | 字段 ID / 字段名 |
| `startTime` | 触发时间戳 |
| `recordId` / `recordLink` | 记录 ID / 记录链接 |
| `recordCreatedUser` / `recordCreatedTime` | 创建者 / 创建时间 |
| `recordModifiedUser` / `recordModifiedTime` | 修改者 / 修改时间 |

### ButtonTrigger（按钮触发器）

| `button_type` | pathId：含义 |
|---|---|
| `buttonField` | `{fieldId}`（配置表全部/指定字段值，可下钻）；`.fieldId` / `.fieldName`（ID / 名称） |
| `buttonField` | `recordId` / `recordLink`（记录 ID / 链接）；`recordCreatedUser`（创建者） |
| `buttonField` | `recordModifiedUser` / `recordModifiedTime`（修改者 / 修改时间） |
| 两者 | `time` / `user` / `buttonName`（触发时间 / 人 / 按钮名） |

### WebhookTrigger（外部请求）

配置 `output_json` 后，使用 `$.<step_id>.body.<field>` 引用请求体字段。URL 与 Bearer Token 为管理凭证，不是业务输出引用；配置与轮换见 `Webhook 触发器`（`workflow-triggers.md`）。

### TimerTrigger（定时触发器）

### LarkMessageTrigger（飞书消息触发器）

| pathId | 含义 |
|---|---|
| `Sender` / `AtUser`；`SenderGroup` | 发送者 / 被 @ 用户；所在群（仅群聊） |
| `MessageSendTime` / `MessageContent` | 发送时间 / 正文 |
| `MessageType` / `MessageID`；`MessageLink` | 类型 / 唯一 ID；链接（仅群聊） |
| `ParentID` / `ThreadID`；`Attachments` | 回复 ID / 话题 ID；附件 |

## 操作节点输出

### AppScreenshotAction（应用截图）

`Image` 是图片类型输出，使用 `$.<step_id>.Image`。节点输入见 `应用截图`（`workflow-actions.md`）；正文、附件支持范围与触发器限制见 `图片与智能总结引用`（`workflow-message-email.md`）。

### FindRecordAction（查找记录）

| pathId | 说明 |
|---|---|
| `fieldRecords` | 全部找到的记录，可供 Loop 遍历或消息正文汇总；见`多记录消息`（`workflow-message-email.md`） |
| `firstfieldsRecord` | 第一条匹配记录 |
| `firstfieldsRecord.{fieldId}` | 首条记录字段值；可下钻属性 |
| `firstfieldsRecord.recordId` | 记录 ID 数组 |
| `fields` | 所有记录某列值；不支持直接引用 |
| `fields.{fieldId}` | 用户选择的字段 |
| `fields.{fieldId}.fieldId` / `fields.{fieldId}.fieldName` | 所选字段的 ID 数组 / 名称数组 |
| `fields.recordId` | 记录 ID 数组 |
| `recordNum` | 找到的记录总数 |

### AddRecordAction（新增记录）

### SetRecordAction（更新记录）

### HTTPClientAction（HTTP 请求）

| `response_type` | 引用与限制 |
|---|---|
| `none` | 无可引用输出 |
| `text` | `$.{stepId}` 引用整个响应文本 |
| `json` | `$.{stepId}.body` 引用整个 JSON body；`$.{stepId}.body.<字段名>` 仅引用 `response_value` 声明字段；`$.{stepId}.status_code` 引用 HTTP 状态码；`response_value` 必填 |

```json
{"id":"step_http_1","type":"HTTPClientAction","data":{"response_type":"json","response_value":"{\"success\":true,\"message\":\"ok\"}"}}
```

其后只能引用 `$.step_http_1.body`、`$.step_http_1.body.success`、`$.step_http_1.body.message`、`$.step_http_1.status_code`；不能引用未声明的 `$.step_http_1.body.data`、`$.step_http_1.body.request_id`。

### GenerateAiTextAction（AI 生成文本）

仅整体引用 `$.{stepId}`，不支持下钻。

### AIAnalysisAction（AI 分析）

结果为 string；仅整体引用 `$.{stepId}`，不支持下钻。

### AIAgentAction

文本模式：`$.{stepId}`；JSON/form：`$.{stepId}.字段名`。JSON 对象数组字段可接 Loop，如 `$.{stepId}.items`；顶层数组不能以根引用接 Loop。配置见 `AI Agent`（`workflow-ai-agent.md`）。不得引用内部 LLM/记忆步骤或假定工具必调用。

### 无输出的操作节点

## 分支节点输出

## 循环节点输出

### Loop（循环）

- 数据源为 `record`（如 FindRecordAction 的 `fieldRecords`）时，`item` 是 `record`：当前记录用 `$.{loopStepId}.item`，字段用 `$.{loopStepId}.item.{fieldId}`，number 索引用 `$.{loopStepId}.index`。
- 数据源为附件、人员等多值字段时，`item` 继承源字段类型并可下钻：当前元素用 `$.{loopStepId}.item`，人员姓名用 `$.{loopStepId}.item.name`，索引用 `$.{loopStepId}.index`。

## 人员字段引用

| 位置与路径 | 引用/动作 |
|---|---|
| 本表人员，记录触发 | `$.<trigger_step>.<person_field_id>` |
| 本表人员，`FindRecordAction + Loop` | `$.<loop_step>.item.<person_field_id>` |
| 关联记录人员，记录触发 | 直接 ref `$.<trigger_step>.<关联字段id>.<目标表人员字段id>` |
| 关联记录人员，`FindRecordAction + Loop` | 不支持沿关联字段直接下钻；按下文查目标表 |

要求唯一目标时，零匹配进缺失分支，多匹配进歧义分支，均不得发给任意首条。姓名不是唯一身份；优先用协议支持的稳定业务键，仅主字段唯一且单关联时用下例。
合法多人关联须遍历真实记录集合，按真实人员 ID 核对范围和重复投递；不能表达集合或去重语义时保留缺口，不得假定未文档化的去重参数。记录存在但人员字段为空仍未就绪。

记录触发直接取关联人员时，将下列属性放入消息动作 `data`，不得单独提交；两个 ID 来自两表的 `+field-list`：

```jsonc
"receiver":[{"value_type":"ref","value":"$.step_trigger.fld客户.fld负责人"}]
```

最小独立查找步骤（之后须判断数量，不得直接发送）：

```jsonc
{
  "id":"f","type":"FindRecordAction","title":"按关联查客户","next":"c",
  "data":{"table_name":"客户表","field_names":["客户名称","负责人"],"should_proceed_when_no_results":false,
    "filter_info":{"conjunction":"and","conditions":[
      {"field_name":"客户名称","operator":"is","value":[{"value_type":"ref","value":"$.loop.item.fld客户"}]}
    ]}}
}
```

## 字段属性下钻

| 字段类型 | 额外属性 `pathId:pathType`；说明 |
|---|---|
| 人员 `user` / `created_by` / `updated_by` | `name:string` 姓名 |
| 日期 `datetime` / `created_at` / `updated_at` | `timestamp:number` 时间戳 |
| 附件 `attachment` | `fileName:string` 文件名；`fileType:string` MIME；`size:number` 字节数；`fileToken:string` token |
| 超链接文本 `text` 且 `style.type=url` | `text:string` 链接文本；`link:string` URL |
| 自动编号 `auto_number` | `sequence:number` 纯数字序号 |
| 关联 `link` | `{fieldId}` 下钻关联表字段；`pathType` 为 `-` |

| 引用 | 结果 |
|---|---|
| `$.{stepId}.{fieldId}` | 字段值 |
| `...fieldId` / `...fieldName` | 字段 ID / 名称，string |
| `...name` / `...unionId` | 人员姓名 / unionId 列表，array\<string>；仅人员字段 |
| `...timestamp` | 时间戳，array\<number>；仅日期字段 |
| `...fileName` / `...fileToken` | 文件名 / Token 列表，array\<string>；仅附件字段 |

### 源文件 `references/workflow-schema.md`

# 工作流步骤图结构契约

## 使用范围与依赖

用于读懂 `+workflow-get` 的 `steps`，或构造 `+workflow-create`／`+workflow-update` 的 `--json` body。只列 Workflow 或读状态时不加载本页。

- 解释或构造步骤时，按实际节点读 `触发器`（`workflow-triggers.md`）、`动作`（`workflow-actions.md`）、`控制流`（`workflow-control-flow.md`）。
- 构造或核验条件、字段赋值、`ref` 时，完整读 `值类型与条件`（`workflow-values.md`），再按 `输出引用`（`workflow-outputs.md`） 读公共路径和实际节点章节；不得只凭骨架构造。

## 步骤结构（WorkflowStep）

```json
{"id":"step_xxx","type":"AddRecordTrigger","title":"监控新订单","next":"step_yyy","data":{}}
```

|字段|类型/必填|契约|
|-|-|-|
|id|string/是|用户自定义的唯一 ID；供 next、children.links[].to 引用|
|type|string/是|下列步骤类型|
|title|string/是|非空；省略/空字符串会被服务端拒绝，dry-run 不能代替此校验|
|children|StepChildren/否|全部分支/循环的子关系边|
|next|string\|null/否|线性后继 ID；null 表示结束；IfElseBranch 不支持公共后继，省略或设 null|
|data|object/是|步骤配置；按 type 读触发器/动作/控制流文档，值与条件见 workflow-values.md|
|meta|object/APIHubAction、AIAgentMCPAction 必填|component_id 指定二方组件/MCP 工具包；见 workflow-apihub.md、workflow-ai-agent.md|

## 子关系与连线

```json
{"links":[{"kind":"if_true","to":"step_4","label":"branch_1","desc":"金额大于1000"}]}
```

|字段|类型/必填|契约|
|-|-|-|
|kind|string/是|if_true/if_false/case/loop_start/slot|
|to|string/是|目标 ID|
|label|string/否|标签，如 branch_1/tool/llm/memory|
|desc|string/否|语义说明，如“状态正常”|

|kind|使用节点与规则|
|-|-|
|if_true/if_false|IfElseBranch 条件真/假跳转|
|case|SwitchBranch/AIClassificationBranch 多路分支；label 选用 branch_1 等中性标签，desc 写语义|
|loop_start|Loop 循环体入口|
|slot|AIAgentAction 工具以 label: tool 挂载；LLM/记忆由根节点配置；回读的空 llm/memory 链接可保留|

## 节点类型索引

### Trigger 类型

| type | 触发时机 |
|-|-|
| `AddRecordTrigger` | 新增记录且关注字段非空 |
| `SetRecordTrigger` | 指定字段发生修改 |
| `ChangeRecordTrigger` | 新增记录，或条件字段修改后满足条件 |
| `TimerTrigger` / `ReminderTrigger` / `ButtonTrigger` | 定时 / 日期提醒 / 按钮点击 |
| `WebhookTrigger` | 外部 HTTP POST 请求触发，见`参数与凭证`（`workflow-triggers.md`） |
| `LarkMessageTrigger` | 接收飞书消息 |

Trigger 不得设置 `children`，用 `next` 串联后继。构造或核验记录触发器时，完整读 `记录触发器对比`（`workflow-triggers.md`），确认事件范围、监听字段及修改前后的条件。

### Action 类型

| type | 说明 |
|-|-|
| `AddRecordAction` / `SetRecordAction` / `FindRecordAction` | 新增 / 更新 / 查找记录 |
| `HTTPClientAction` / `Delay` | HTTP 请求 / 延迟 |
| `LarkMessageAction` / `LarkEmailAction` | 发送飞书消息 / 邮件；邮件见`节点参数`（`workflow-actions.md`） |
| `AppScreenshotAction` | 应用页面截图，见`参数与图片引用`（`workflow-actions.md`） |
| `GenerateAiTextAction` / `AIAnalysisAction` | AI 生成文本 / AI 分析 |
| `APIHubAction` | 当前仅支持飞书任务、日程、群组的 9 个动作，只用 `APIHub 清单`（`workflow-apihub.md`） 所列组件、参数和输出 |
| `AIAgentAction` | AI Agent 根节点，见 `AI Agent`（`workflow-ai-agent.md`） |
| `AIAgentMCPAction` | AI Agent 的 MCP 工具包步骤，必须通过 `slot`／`tool` 挂载 |

### Branch 与 System 类型

### 源文件 `references/workflow-triggers.md`

# 工作流触发器参数契约

## 目录

## 记录触发器对比

| 触发器 | 事件 | 监听 | 修改前条件 | 当前/修改后条件 |
|---|---|---|---|---|
| AddRecordTrigger | 仅新增 | watched_field_name 必填；新增值须非空 | 不支持 | condition_list 可选，筛新增值 |
| SetRecordTrigger | 仅修改 | field_watch_info 必填；任一项匹配即触发 | record_watch_info 可选 | condition_list 可选，筛修改后值 |
| ChangeRecordTrigger | 新增；或条件字段被修改 | 自动监听 condition_list 字段，不监听其他字段 | 不支持 | condition_list 必填，筛新增值或修改后值 |
| Add + Set（两条 Workflow） | 新增；或任意可监听字段修改 | Add 监听指定字段；Set 监听当前环境支持的全部字段 | Set 可选 | 两者均可选；有条件时相同 |

## 记录触发条件

condition_list 为 AndCondition[]：条件组间 OR，组内 conditions 间 AND。只能比较字段与静态值，不能比较两个字段；字段间比较须先用公式字段表达结果，再以结果为条件，公式重算也会触发。

Add、Change、Set、Reminder 的输出见`节点输出`（`workflow-outputs.md`）。

## 新增记录（AddRecordTrigger）

下表及后文参数表中，`*` 表示必填，其余可选。

| 字段 | 约束 |
|---|---|
| table_name* | 监控的数据表名 |
| watched_field_name* | 监控字段名 |
| trigger_control_list | 取值见“记录触发条件” |
| condition_list | 见“记录触发条件” |

```jsonc
{
  "table_name": "订单表",
  "watched_field_name": "状态",
  "trigger_control_list": ["pasteUpdate", "automationBatchUpdate"],
  "condition_list": null /* AndCondition[] | null */
}
```

## 记录满足条件（ChangeRecordTrigger）

| 字段 | 约束 |
|---|---|
| table_name* | 监控的数据表名 |
| trigger_control_list | 取值见“记录触发条件” |
| condition_list* | 不得为空；见“记录触发条件” |

```json
{
  "table_name": "订单表",
  "trigger_control_list": [],
  "condition_list": [{
    "conjunction": "and",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }]
}
```

## 字段修改（SetRecordTrigger）

| 字段 | 约束 |
|---|---|
| table_name* | 监控的数据表名 |
| record_watch_info | 匹配修改前值的记录级过滤对象；不筛选则省略 |
| record_watch_info.conjunction | and / or；默认 and |
| record_watch_info.conditions | 使用记录过滤时必填 FieldCondition[]；不得把数组直接赋给 record_watch_info |
| field_watch_info* | 至少一个监听字段；仅监听变化时每项只填 field_name |
| trigger_control_list | 取值见“记录触发条件” |
| condition_list | 筛修改后值；见“记录触发条件” |

| 字段（类型） | 约束 |
|---|---|
| field_name（string） | 监听字段名 |
| operator（string） | 仅明确要求字段满足条件时填 |
| value（ValueInfo[]） | 触发值 |

```jsonc
{
  "table_name": "订单表",
  "record_watch_info": {
    "conjunction": "and", "conditions": [ /* FieldCondition[] */ ]
  },
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "condition_list": null
}
```

## 定时触发（TimerTrigger）

| 字段 | 约束 |
|---|---|
| rule* | NO_REPEAT / DAILY / WEEKLY / MONTHLY / YEARLY / WORKDAY / CUSTOM |
| start_time | 写入格式 yyyy-MM-dd HH:mm；WEEKLY / MONTHLY 必须显式填写 |
| interval | 仅 CUSTOM；[1,30] |
| unit | 仅 CUSTOM；当前页面可选 DAY / WEEK / MONTH / YEAR |
| sub_unit | WEEKLY：星期数组 0-6；MONTHLY：日期数组 1-31；受回读限制 |
| end_time | 结束时间 |
| is_never_end | 是否永不结束 |

### 回读与排期核对

- `+workflow-get` 把 start_time 渲染为 yyyy/MM/dd HH:mm；分隔符与写入格式不同属预期。
- WEEKLY / MONTHLY 触发日以 start_time 日期为准。换算真实星期或日期后核对，不得只看规则名或 sub_unit；不匹配时修正日期再提交。
- 两类规则的 get 只回读 rule、start_time，不返回 sub_unit、is_never_end。缺失属预期，不得据此重复提交，也不能据此证明多个触发日均生效。

```json
{"rule":"WEEKLY","start_time":"2025-01-06 09:00","sub_unit":[1,3,5],"is_never_end":true}
```

## 日期提醒（ReminderTrigger）

| 字段 | 约束 |
|---|---|
| table_name* | 数据表名 |
| field_name* | 日期字段名；类型必须为 datetime / created_at / formula / lookup |
| unit* | MINUTE / HOUR / DAY / WEEK / MONTH |
| offset* | 触发时间 = 日期字段时间 + offset × unit；负数提前，正数延后；范围见下表 |
| hour* | 0-23；默认 9 |
| minute* | 0-59；默认 0 |
| condition_list | 见“记录触发条件” |

| unit | offset 允许范围 |
|---|---|
| MINUTE | {0, 5, 15, 30, -5, -15, -30} |
| HOUR | [-6, -1] ∪ [1, 6] |
| DAY | [-7, 7] |
| WEEK / MONTH | [-7, -1] ∪ [1, 7] |

```json
{
  "table_name":"项目表", "field_name":"截止日期", "offset":-1,
  "unit":"DAY", "hour":9, "minute":0, "condition_list":null
}
```

## 按钮触发（ButtonTrigger）

| 字段 | 约束 |
|---|---|
| button_type* | buttonField（表格按钮，可操作当前记录数据）/ buttonElement（仪表盘、应用页面按钮，可执行整体操作） |
| table_name | 仅 button_type=buttonField 时填绑定表名 |
| condition_list | 仅 buttonField 可用；只有用户明确要求筛当前记录时才填，规则见“记录触发条件”；否则省略 |

```json
{"button_type":"buttonField","table_name":"订单表"}
```

## 外部 Webhook（WebhookTrigger）

需要限制来源时，将示例 IP `<REDACTED_IP>` 替换为调用方真实公网出口 IPv4；不限制来源时省略 `ip_allow_list`，不要直接使用示例 IP。

```json
{
  "ip_allow_list": ["<REDACTED_IP>"],
  "enable_bearer_check": true,
  "output_json": "{\"order_id\":\"string\",\"amount\":0}"
}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `ip_allow_list` | 否 | 公网 IPv4 白名单，最多 10 项；不限制来源 IP 时省略该字段，不传空数组 |
| `enable_bearer_check` | 否 | 是否要求 `Authorization: Bearer <token>`，默认 `false` |
| `output_json` | 否 | 请求体输出结构的 JSON 字符串；配置后可通过 `$.<step_id>.body.<field>` 引用字段 |
| `reset_bearer_token` | 否 | 仅 `+workflow-update` 可用；设为 `true` 时必须同时设置 `enable_bearer_check=true`，成功后原子轮换 Bearer Token |

`WebhookTrigger` 接收外部 HTTP POST 请求。具备 Base 管理权限时，创建、查询、更新响应会在触发器 `data` 中返回 `webhook_url`；开启 Bearer 校验时还返回 `bearer_token`，关闭时为 `null`。这两个字段只读，构造创建或更新请求时须移除；`+workflow-list` 不返回它们。

- 普通 `+workflow-update` 保留当前 URL 和 Bearer Token；需要轮换时设置 `reset_bearer_token:true` 并保持 `enable_bearer_check:true`。更新失败时旧 Token 保持有效。
- URL 和 Token 只交给用户指定的调用方安全使用；报告和日志中遮蔽这些值，不回填进 Workflow JSON。

## 接收消息（LarkMessageTrigger）

| 字段 | 约束 |
|---|---|
| receive_scene* | group（群聊）/ chat（单聊） |
| receiver* | 来源：user / group / ref；单聊指可与机器人单聊的用户，群聊指接收信息的群组 |
| scope* | at（@提及）/ all（所有消息）；仅群聊有效，单聊不得指定 |
| filter* | MessageFilter |

| 字段（类型） | 约束 |
|---|---|
| conjunction（string） | and 满足全部 / or 满足任一 |
| content_contains（string[]） | 关键词列表 |
| sender_contains（ValueInfo[]） | 筛发送人；仅群聊且群组来源时生效，单聊不得指定 |
| is_new_message（boolean） | 仅新话题消息；仅群聊有效，单聊不得指定 |
| is_message_contain_attachment（boolean） | 是否仅附件消息触发 |

```json
{
  "receive_scene":"group",
  "receiver":[{"value_type":"group","value":{"id":"oc_xxxx","name":"群聊"}}],
  "scope":"all",
  "filter":{
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    "sender_contains":[{"value_type":"user","value":{"id":"ou_xxxx","name":""}}],
  }
}
```

### 源文件 `references/workflow-values.md`

# 工作流值类型、赋值与条件契约

## 使用范围与依赖

## 基础值（ValueInfo）

|value_type|value 类型、约束、示例|
|---|---|
|text|string，如 `"文本"`|
|number|number，如 `100`|
|boolean|boolean，如 `true`|
|date|具体/相对时间 string；值见下|
|option|`{id,name}`，如 `{"id":"opt1","name":"已完成"}`|
|link|`{text,link}`；两项均为 text/ref ValueInfo 数组，如 `{"text":[{"value_type":"text","value":"详情"}],"link":[{"value_type":"ref","value":"$.step_1.fldXXX"}]}`|
|user|`{id,name}`；所有用户 value 的 ID 统一用 CLI 转换的 OpenID `ou_xxxx`|
|group|`{id,name}`；所有群 value 的 ID 统一用 CLI 转换的 ChatID `oc_xxxx`，如 `{"id":"oc_xxx","name":"群名"}`|
|ref|前置节点输出路径 string；格式见`引用路径格式`（`workflow-outputs.md`）|

## 文本拼接与字段赋值
### TextRefItem
### RecordFieldValue
### 字段值构造
按字段类型选 `value_type`：文本 `text`、数字 `number`、单选 `option`（value 写 `{"name":"已完成"}`）、人员 `user`（value 写 `{"id":"ou_xxxx"}`）、引用 `ref`。
### 关联字段赋值

`firstfieldsRecord.recordId` 是`查找节点`（`workflow-outputs.md`）的记录 ID 数组；未经唯一检查不得取首条掩盖重名。

`{"table_name":"订单表","max_set_record_num":1,"ref_info":{"step_id":"submit_trigger"},"field_values":[{"field_name":"关联记录","value":[{"value_type":"ref","value":"$.find_master.firstfieldsRecord.recordId"}]}]}`
ref_info 定位本次记录，field_values 引用查得主档，不得互换。分支、筛选和完整图分别按`控制流`（`workflow-control-flow.md`）、本页条件结构和`步骤图`（`workflow-schema.md`）构造。

授权与业务要求见 `Form Scene`（`form.md`）；当前环境拒绝该引用时报告能力边界，不改用 URL 或名称文本凑成功。

## 条件与记录定位
Workflow 条件用本节对象，不得套用 View 筛选 tuple。记录触发器的监听及修改前后条件位置见`记录触发器对比`（`workflow-triggers.md`）。

### 条件值类型与非空约束
构造 FieldWatchItem、AndCondition、RecordFilterInfo、分支条件前，用 +field-list 查左值真实类型；右值须匹配：

|左值字段|右值 value_type|约束|
|---|---|---|
|number、数值型 formula/lookup|number|非空有限数字；禁 `""`、null、空数组|
|datetime/created_at/updated_at|date|合法日期/受支持相对时间；选日期可用 operator|
|select|option|名称或 ID 来自真实字段配置|
|user/group_chat|user/group 或类型匹配的 ref|禁未解析姓名、角色描述、示例 ID|
|text|text|需右值的 operator 禁空字符串|

阈值丢失可能静默失败：右值保存成空数组或空字符串后，流程可能仍是 enabled 却永远匹配不到记录。创建成功和启用状态都不能代替保存后对完整条件的核对。

### AndCondition（Trigger 过滤条件）与 RecordFilterInfo
### OrGroup（Branch 分支条件）
### `select` 字段多值匹配
不得用多个 is：它们按 OR 处理，不能实现 AND；用 containsAny。Select 条件 value_type 必须为 option；value 可只含真实 name，无需选项 ID。
### RefInfo
`{"step_id":"step_trigger"}`

### 源文件 `scenes/analyze-data.md`

# Base 数据分析

本页定口径、检查结论、回答和交接产物。取数、计算、查询结果检查、回退、截断、精度复算归 `Query`（`query.md`），本页不另设重试；持久对象由对应 Scene 创建。

## 开工必读

- **类别词先对照全部枚举。** 类别词（某几类内容、某类售后、某种状态）先用 `+field-list` 或 SQL 读出字段全部取值，定好纳入、排除再写 SQL，答复说明排除了哪些。比率类结论同时给绝对量。
- **先定统计边界。** 只问两类时第三类不算，“已完成”不含已取消；边界写进 SQL 的 WHERE。修饰对象的词（看过的、买过的、在职的、已交付的）也是边界：读状态类字段全部取值，对得上就写进 WHERE 并在答复说明，对不上就说明没筛。
- **Top N、合计、平均用 SQL 在完整数据上算。** 排名用 `ORDER BY 指标 DESC LIMIT N+1`（最少、后 N 用 `ASC`），答复照抄前 N 行；第 N+1 行与第 N 行指标相同时写明并列条数，按表内原顺序取。不先查长列表再自己挑。
- **状态按原值描述。** “已取消”不写成“被拒绝”，“待处理”不写成“未完成”；合并时写明合并了哪些原值。
- **数字照抄本轮查询结果。** 合计、占比、区间、名单不心算、不估算；自定义分档用 SQL `CASE WHEN` 打档后 `GROUP BY` 档位出个数、合计、平均，答复和写回都取这条结果。
- **答复前对数。** 名称、数量、排名顺序逐个对照查询结果。写“最高、最低、唯一、全表第一”前用同一指标 `ORDER BY` 首行核对；“哪个 X 最多／更多”按绝对量下结论；比率作补充时写明分子、分母。
- **结果要落进 Base 时写回用户给的源 Base**（汇总表或视图），不新建 Base。

## 任务导航与交付选择

| 用户目标 | 处理路径 |
|---|---|
| 查某条记录、筛原始记录、金额最大的 10 条订单 | Record，不走本页 |
| 读取或解释已有图表 | Dashboard，按组件实际配置、结果和模板解释 |
| 计数、求和、平均、分组、聚合 TopN、占比、趋势、对比、多表（含简单单表） | 本页定口径，Query 走 Context → SQL |
| 分析并画图、建看板 | 先分析，再交 Dashboard 建图；明确要图即是交付要求，不需“长期”二字 |
| 只在会话回答、画临时图或不改 Base | 不建持久对象；做不到时说明限制 |
| 持续查看、保存结果或动态计算 | 按下文产物交接选对象 |
| 同时搭系统、分析、出图 | Build-system 登记全部子目标，本页只承接独立分析 |

## 业务问题与分析口径

2. 业务概念绑定到真实表和源字段，不凭简称猜；区分应收/实收、预算/实际、业务日期/创建日期。字段名相近、样例值合理不证明语义等价。
3. 记录指标、粒度、实体键、时间与筛选范围、分母、权重、空值、舍入，并标明每项来自用户要求、可信业务定义还是显式假设，规则见共享统计规则。
6. 主查询、补查、复算、回答用同一口径（来源字段、日期、范围、粒度、分母、权重）；覆盖不足、异常值、结果意外不静默改口径。默认用全量符合条件数据；敏感性对照按共享规则“口径保持与对照”单列。
7. 排除主体、判定短缺的阈值必须来自用户要求或可信业务定义，自提假设只作分列对照。数量少的主体仍在候选集，不排除、不标缺数据；覆盖缺失与业务低值分开说。
8. 只用实际记录；除用户明确要求或业务定义规定估算外，不插补、外推、年化、构造数据。要预测时先答事实，只预测指定目标，分列模型、假设、不确定性；风险排序不等于未来概率；先按组预测再求和与先汇总再预测不互相冒称。
9. 供需、闲置、短缺结论须对应同范围的实际需求与可用资源；单一库存量或申请排名不证明缺口。字段不足只答已证实部分。

## 查询编排与停止条件

把问题、口径、交付需求、工具限制交给 `Query`（`query.md`），结构不足先取结构；Query 返回结果和来源、覆盖、计算、限制证据。

- 结果完整覆盖所需范围与粒度时，Query 可用程序确定性算差额、比例、排序并留输入与公式；不借此导出原始记录，也恢复不了聚合值丢失的精度。

## 结论检查

| 检查项 | 要求 |
|---|---|
| 来源与角色 | 答案列追溯到查询表达式和源字段；别名、列位置、数值合理不算证据；预算与实际、当前与基期、分子与分母角色一致 |
| 数字有依据 | 解读数字也来自已检查结果或确定性计算。分类数量、名单、合计取自同一筛选结果并保留完整条件；不用 `A AND B` 的数量描述 `A`。必答项缺证据就补查或报限制；非必答项省略，不改用定性措辞保留未证明结论 |
| 粒度 | 一个分组对应一个实体；总额守恒、JOIN 行数不变不证明分组和 TopN 正确，合并同名实体会改变排名。复用 Query 实体键检查，不重扫 |
| 断言 | 比较、排序、趋势写明同口径的对象、范围、指标、两侧值，用确定性计算判定，不从另一指标、局部样本或展示值推断。复合结论各条件按完整对比或可信阈值判定，同一对象同时满足才成立，否则分开说明。排名、并列、舍入按共享规则“数值展示与精确计算”；用户明确要求时才按舍入值比较 |
| 汇总语义 | 检查指标可加性、分母、权重 |
| 状态计数 | 总数、已完成、未完成各自绑定结果，仅状态互斥且覆盖总体时可相减；Unknown 不自动归未完成 |
| 表达 | 表格、图表、正文复用已有依据的断言，区分事实、推断、预测、未知原因。榜单取按目标指标排序后的结果，逐项核对名称、数值、顺序，不凭目测另列排名。展示值相同不证明原值相等；精度不足不强判并列或阈值 |

## 产物交接与一致性

| 展示目标 | 交给 | 交付结果 |
|---|---|---|
| 原始记录持续筛选、分组、排序 | View | 已创建或更新的视图及目标配置 |
| 聚合分组值、排名或图形 | Dashboard；明确要汇总表时交 Table / Record | 已创建或更新的对象及目标配置 |
| 表内长期动态计算 | Formula / Lookup | 已创建或更新的字段及目标定义 |

- 汇总表含随源数据变化的值时按 `Field 动态计算规则`（`field.md`），不把一次性算值写进普通字段。
- 查询、产物请求与回答沿用同一口径；响应缺关键字段、结果未知、发现具体矛盾或用户明确要求核验时，交对应 Scene 定向检查与恢复。

## 回答与未完成项

- 输出可读业务值；内部 ID、关联键只用于定位，明确索取才给。缺可读字段交 Query 按原工具限制补取，不猜、不绕过 SQL-only。
- 说明必要的范围、口径、单位、舍入、限制；用了失败回退或精度复算如实说明，不冒称 SQL 成功。
- 有持久对象时同报位置、写入结果、未完成项；分析完成不等于搭建完成。后续记录定位交 Query 关系回查，写入仍按原授权。
- 回答顺序：口径 → 结果明细 → 有证据的解读 → 限制与产物位置；简单问题一句话，不为填模板追加查询。必答占比缺完整分母证据时补证据或标未完成，不用部分结果凑成 100%。

### 源文件 `scenes/base.md`

# Base 与资源管理

## 任务导航

| 用户目标 | 本页路径 |
|---|---|
| 找到或读取已有 Base | [定位已有 Base](#定位已有-base) → [读取 Base](#读取-base) |
| 从零新建 Base | [创建与复制决策](#创建与复制决策) → [创建与复制的顺序](#创建与复制的顺序) |
| 复制 Base 或一张表 | 先按 [复制对象与范围](#复制对象与范围) 判断层级；表进入 `Table`（`table.md`） |
| 把 Excel、CSV、`.base` 导入为 Base | [导入文件并返回 Base](#导入文件并返回-base) |
| 查找公开模板或按模板创建 | [公开模板检索与创建](#公开模板检索与创建) |
| 更新已有 Base 时区 | [更新 Base 时区](#更新-base-时区) |
| 查看、创建、移动、重命名或删除目录资源 | [查询与管理资源目录](#查询与管理资源目录) |

## 前置检查

- 操作已有对象时，先按定位流程取得可信 Base 和对象 ID；本任务已取得且仍有效的返回直接复用。新建 Base 不需要目标 Base；复制前先确认源对象。

## 创建与复制决策

### 复制对象与范围

### 新建来源与初始表

| 目标 | 创建前决策 |
|---|---|
| 定义业务表/字段或从零搭建 | 一次指定初始表名/全部业务字段；先定记录粒度、业务主字段；见 `Table`（`table.md`）、`Field`（`field.md`） |
| 初始表承接本轮表单 | 按 `Form`（`form.md`）定初始字段/题目职责，不得套业务表或平台占位结构 |
| 明确空白/平台默认 | 可用默认初始结构；输入、主字段限制见`创建协议`（`base-commands.md`） |
| 公开模板 | 按下述模板流程选可复制 Base 模板，再按范围复制 |

### 新 Base 的交付计划

类别不足时按 `入口选型`（`build-system.md`） 补方案。首次写入前，在清单里列出“类别 → 业务用途 → 所属表或模块 → 完成条件”，写明还缺哪一类；不能只写“丰富视图”或留作最终建议。补类别不授权擅自启用自动化、配置权限或对外分享。

## 执行与管理

### 定位已有 Base

缺可信坐标时按线索选路；参数、输入限制、ID 映射见`解析协议`（`base-resolve.md`）。

| 线索 | 路径 |
|---|---|
| URL/分享链接 | `+url-resolve`；按返回对象继续。Base/多维表格分享链接不得交文档工具打开 |
| 标题/关键词/不确定名称 | `+title-resolve`；长标题取最有区分度的短关键词，多候选先消歧 |
| 最近访问、owner、创建人、时间、类型 | `drive +search`；取得 URL/token 后按形态解析或读取 Base |
| 文档 `<bitable>`/`<base_refer>` | 按`嵌入标签映射`（`base-resolve.md`）取 Base、表、视图坐标 |

### 读取 Base

本体用 `+base-get`（`协议`（`base-commands.md`））；结构进 `Table`（`table.md`），记录进 `Record`（`record.md`），独立分析进 `Analyze-data`（`analyze-data.md`） 组织 Query 的 Context/SQL。仅需表/记录时不查资源目录。

### 创建与复制的顺序

1. 按方案调用 `+base-create`；复制 Base/公开模板用 `+base-copy`（`复制协议`（`base-commands.md`））；表复制进 `Table`（`table.md`）。

### 导入文件并返回 Base

1. 确认源文件（Excel、CSV、`.base`）、导入目标和保真要求；会产生新 Base 时先完成交付计划，已有计划直接复用。导入交给 Drive 的 `+import`，按 [Drive 导入协议](drive.md) 选择 Base 类型与目标；不用手工建表、写记录代替导入。
2. 导入未完成或结果未知时，按同一导入任务续查状态，遵守恢复预算；确认失败前不重新导入。确认完成并取得可信坐标后继续，只有后续操作需要时才读结构和记录。
3. 用户要求调整字段类型时，交 `Field 更新流程`（`field.md`） 评估转换与数据保护；全量覆盖或转换前读取受影响结构和数据，只有确认安全时才修正，否则保留现状并报告缺口。

### 公开模板检索与创建

1. 检索/分页按`模板协议`（`base-templates.md`）：仅大类方向先 `+template-categories` 后 `+template-list`；有业务词用 `+template-search`。分类不贴切、无合适结果或跨类目时用关键词补查；不必全调。
3. 创建意图/目标明确时按创建决策及顺序执行；命名参数、缺省行为沿用模板协议。

### 更新 Base 时区

对已定位 Base 执行 `+base-update`（`协议`（`base-commands.md`））；不得以创建/复制代替。

### 查询与管理资源目录

- 直接管理资源用 `+base-block-list`；按类型转 Table、Dashboard、Workflow 或文档工具读内容。目录 ID/内容 ID 见`协议`（`base-resources.md`）。
- 创建/移动/重命名/删除按确认目标调用对应目录命令；创建后需配内容则进模块。业务表 schema 先按 Table 创建路径准备，再处理目录位置。

## 完成与交付

### 按操作完成

| 操作 | 通过条件 |
|---|---|
| 定位/读取 | 解析、所需 `+base-get`/模块结果对应目标；多候选不猜；报告可信标识/实际引用 |
| 查模板 | 真实查询所得；理由符合介绍；说明复制限制 |
| 新建 | 取得真实 Base、初始表／字段 ID；后续业务表、关系、记录、Mock、Form 按各 Scene 继续，默认占位表不算业务表 |
| 复制 Base | 等待异步任务完成，复用任务返回的副本坐标；未要求改造时不再逐表对账或读取源／副本 |
| 导入 | 等待任务完成并复用返回坐标；用户明确要求核验导入内容时，再按 Base/Table/Field/Record 读取目标范围 |
| 更新时区 | 执行目标时区更新；结果未知或用户明确要求核验时再 `+base-get` |
| 读/建目录资源 | 读取用 `+base-block-list` 的结果；创建后需继续配置内容时，把返回 ID 交对应模块 |
| 移动/改名 | 执行前确认目标、位置和需保留子资源，再按目标完成操作 |
| 删除 | 完整读取目标位置，确认对象移除、保留资源仍在；读取失败不算成功；底层影响按模块核对 |

### 新 Base 的交付类别

本轮通过新建、复制或导入产生新 Base 时，把类别覆盖加入交付清单。普通新建及没有保真限制的新 Base 至少覆盖 **3 类**页面级模块或视图，用户已点明表名和字段也适用；原样复制、导入的例外见下文。原话含“只要／只需要这些／不要其他／不要新增入口”等排除性表述时按限定交付，不扩建；只列出要做的操作（如“建表并按 X 排序、改名”）不算限定，仍补齐 3 类。记录数为 0 的空模板约束另按 Mock 判断，不被丰富度覆盖。

| 交付物 | 计类 |
|---|---|
| 数据表 | 任意张合计 1 类 |
| 非表格视图 | 按实际 `type`：`kanban`、`gallery`、`calendar`、`gantt` 各 1 类 |
| 仪表盘、表单、工作流、高级权限 | 各 1 类；表单视图并入表单 |
| `grid` 视图 | 筛选、排序、分组、字段显隐、改名均不加类 |
| 空壳/未满足对应模块完成条件 | 不计 |

- 原清单记录真实 ID、所属 Base/表、实际类型和用途。只计完成且未删除者：`{table, kanban, dashboard}`=3，`{table, permission}`=2；3 表、3 `grid`、3 Dashboard 组件均非 3 类。
- 完成/删除模块即更新集合；`pending`、失败、已删、空壳不计。独立 HTML 报告、会话图表、后续建议不计；表单视图/对应表单共算一类。
- 用户要求的产物已达 3 类即可，无需额外补建。没有范围限制或保真例外且不足时，回到交付计划补有业务用途的缺失类别；不反复增加同类对象，不扩大权限、分享或通知来补数。
- 最终按执行清单列实际模块/视图及各视图 `type`，汇总去重集合/数量；列明缺类、未完成模块和结果未知项，不为答复重新列举对象。

## 异常恢复

参数错误按对应 Reference；次数/停止条件见`通用恢复`。恢复后回原交付项，不得缩减目标。

### 创建结果未知与重复对象

| 状态 | 恢复 |
|---|---|
| 对象/本次配置完成 | 复用读取结果，不重复写 |
| Base/目录已建，仅初始结构/后续模块未完 | 原对象只补缺步，不重建完成项 |
| 确认创建未生效 | 在恢复预算内重试原目标 |
| 读取失败、仍未知/不唯一 | 保留证据并报未验证；必要时请用户明确；不改名重建/操作同名候选 |
| 误建重复 Base | 保留已完成配置和数据的对象；确认多余对象无须保留的数据、配置、依赖后按主入口授权清理；无法确认先询问 |

### 定位与权限恢复

- Token/Wiki 报错：按 `ID/参数错误协议`（`base-resolve.md`）核输入。
- 其他工具读取 Base 链接报无权限、需授权或无法读取时，先回到本页 `+url-resolve` 和模块读取路径；只有 lark-base 读取本身也不可用时，才进入授权处理。
- 目录读取缺少 `base:block:read` 时，先判断是否真的需要目录：普通结构和记录直接进入 Table／Record，独立分析进入 Analyze-data；只有必须读取或管理目录资源且无替代路径时，才处理该权限。Context／SQL 自身的权限拒绝仍须处理授权。
- 明确无权访问 Base 时，按实际错误和平台授权入口处理，沿用当前用户身份，不盲目重试，不换身份绕过。

### 源文件 `scenes/build-system.md`

# Base 业务系统搭建

## 开工必读

| 模块 | 必须满足 |
|---|---|
| 表／字段 | 建表前按 `Table 初始结构`（`table.md`）逐字段登记语义、类型、样式／单位／多值和来源，交 Field 决策；已有实体用关联字段 `关联<表名>` 且不与表同名，保留单号、批次等编号；下游双向关联并生成反向字段，不把主档写成文本 |
| 公式 | 行内数、日期／金额决定的状态用公式；周统计建 `WEEKNUM([日期])`；跨表人数／次数建 `COUNTA([关联字段])`，有反向字段后把上游同义手填数改为公式；X 结果带到 Y 时建 `[关联X].[结果字段]`，不用文本。剩余、差额、是否逾期不得手填；不能只建“是否本周”而没有周次字段 |
| 人员 | 原话要通知、审批、处理的角色，在触发表或其关联表各有一个 `{"type":"user"}` 字段；原话约束涉及执行人（如同一执行人不撞时段）时，建执行人字段并逐条填值，按执行人校验，不按任务类别推断 |
| 样例 | 每张新表含 Form 底表、Workflow 下游表有 5～10 条；人员非空；状态、日期、措施一致，待处理有措施 |
| 视图 | 原话的时间、状态、分组、排序全部配置；日历／甘特按记录粒度和浏览目的选择能标识记录的 `title`，其余概览信息放入 `visible_fields`；看板按点名字段分组且与名称一致，不用默认字段 |
| Dashboard | 组件筛选、分组、聚合、排序符合原话；比率用公式，金额不用计数，排名降序；最后调 `+dashboard-layout`，布局不空 |
| Workflow | 触发有业务条件；审批、状态写回、生成记录有写动作；接收人取职责字段，不取当前用户／固定人；不得只提醒 |
| Form | 复用字段，不重建同名字段；区间不重叠；截止时间、名额用提交设置而非说明；他人填写时开分享 |
| 权限 | 只建原话角色、只授权点名表且不扩大编辑；不建兜底角色；“只看自己／本组”先建人员字段，再用记录筛选限定 |

## 任务导航

- 本轮产生新 Base（创建、复制、模板、导入）都先读本页，即使已点明表名和字段；类别下限和保真例外按 `Base 交付类别`（`base.md`）。
- 已有 Base 的明确单模块改动直接进对应 Scene，不扩展其他表、仪表盘或自动化；连续操作仍执行[阶段衔接](#连续操作的阶段衔接)。

## 交付目标与前置检查

| 情形 | 动作与边界 |
|---|---|
| 新 Base | 按 `类别规则及保真例外`（`base.md`） 计算类别并补缺；入口写入清单，不能只计划字段和记录，也不能留成建议 |
| 复制／导入 | 固定对象层级、记录范围、保真；空表、数量 0、指定数量、样例交 Table／Mock 判定，不得因丰富度改写 |
| “记账／台账／清单／库／系统”且无明细 | 建长期结构、样例，不逐笔追问；仅某笔真实数据不足时追问 |
| 分组／排序／排名／汇总／“最后这样看” | 持续看原始记录交 View，持久聚合交 Dashboard，一次总结交消息／Analyze-data；仅明确保存／沉淀／维护时建持久物；查询／会话表格不能替代 |
| 未来／定时／事件触发提醒、通知、执行、联动 | 交 Workflow；当前一次通知交消息；图表／看板交 Dashboard；接收人／外发须授权，周期任务不得改成 Base 外 scheduled job |
| 工具不能闭环 | 报告受阻，再用允许的等价方案或跨模块降级；不把会话图表或外部定时任务冒充 Base 交付物 |

### 写前阶段门禁

| 阶段 | 登记内容 |
|---|---|
| 新 Base | 类别目标；普通新建至少三类；范围／保真例外按 Base |
| 新业务表 | 每表数据来源、数量、分布交 Mock；后建收集／下游表沿用 |
| 自动化 | 触发器、条件、动作、接收人、目标运行态；周期任务／提醒／汇总不得转成 Base 外任务 |
| Form | 题目、属性、分享范围、真实提交／未完成原因 |
| Dashboard | 每指标来源、范围、粒度、结果、布局；新建／追加组件都布局收尾 |
| 权限 | 允许／排除主体、资源、能力、各角色配置结果 |
| 派生字段 | 结果实体、来源、全部匹配条件、输出类型；批量初始字段同样适用 |

### 阶段写入顺序

| 数据来源 | 顺序 |
|---|---|
| 普通业务表 | 结构／真实 ID → Mock → 按实际成功项累计数量、业务值、关系 |
| Form 收集表 | 系统字段 → 题目／业务字段 → 适用真实提交 → 补 Mock → 汇总记录／关系响应；边界归 Form |
| Workflow 下游表 | 结构／流程 → 用户明确要求且已授权时实测、核产出、补样例；否则备 Mock，运行仍未验证 |

失败项只定向修复一次，仍失败标 `blocked`，继续不依赖它的工作。结果未知时先恢复，删除前执行安全检查；启用 Workflow 须先预检。Mock 不能当真实提交或自动化执行的证据。

## 业务建模与模块选择

### 结构与派生保真

来源材料或用户逐项列出结构时，先建立业务模型契约：`实体 → 一条记录的粒度与身份键 → 关系及基数 → 点名字段的语义、单位和来源 → 业务谓词／公式基准 → 点名展示形态`。建表前将来源与目标 schema 逐项对账；同义字段或用户明确允许省略的字段可以合并。写入时记录字段、关系、公式和配置结果。

#### 新建 Base 前的 1:N 建模

先写清每张表“一条记录代表什么、用什么身份区分”，再区分录入事实、持续派生值和执行结果。稳定收集项不塞进备注；多人排期要有执行人字段，任务名称不能代替执行人。

用户要求逐项拍照、填结果或留痕时，建“本次记录 → 明细 → 检查项”的一对多关系，在明细上放该项的结果、附件、处理状态和责任人，不能只在总记录上放一个汇总附件或备注。建不了时标记该证据未完成，不用汇总字段代替。

3. 多条记录复用同一对象身份，且要从对象反查全部历史。

### 系统能力与丰富度

### 展示入口选择

用户点名的入口原样交付：要求 grid 分组视图就保留它，补 kanban 不能替代。两个日期不一定是工期，创建时间不代表日程。

| 依据 | 入口 | 完成条件 |
|---|---|---|
| 状态／阶段／分类单选 | kanban | View 显式设置分组 |
| 日程／事件日期，或排期／工期／时间轴 | calendar 或 gantt | 按 `View 类型决策`（`view.md`）选型，绑定正确起止字段 |
| 图片／附件 | gallery | View 配置实际展示字段 |
| 指标／分组／趋势 | Dashboard | 配置组件 |
| 明确收集需求 | Form | 配题目、适用分享、提交要求 |

补类别时：先接收 `Base 的实际类别与缺口`（`base.md`），按上表选能复用业务字段的入口（优先非表格视图和仪表盘，确有收集需求才用表单），把入口和完成方式追加到清单，由对应 Scene 创建并交回实际对象；不能只加同类入口或留作建议。

### 示例数据（mock）

本轮新建的每张业务表（含收集、登记、事件和 Workflow 下游表）默认不少于 5 条、一般 5～10 条；原话明确要空表、指定数量或保留来源时按原话。下游表条数受上游状态限制时，调整上游样例分布，使每张表都达标。

## 跨模块执行与阶段衔接

1. Table、Field 建表、字段和关系。1:N 先建主表再建流水表，多端关联主档并开双向关联，反向字段名业务可读；参数见 `关联字段协议`（`field-config.md`）。
2. Record、Mock 先写主档并取得真实记录 ID，再写流水；不猜 ID，不用重复文本代替关系。后续缺少必需 ID、部分成功／结果未知或用户明确要求核验时，定向读取关系。
3. Form 收集表按 Form 执行；Workflow 下游样例和实际执行交 Workflow，样例不冒充执行证据。实际触发测试须有用户实测要求和资源、接收人、动作范围授权。每拿到新 `table_id` 就更新 `Table 新表清单`（`table.md`），记录实际创建的表。
4. Formula／Lookup 在源字段就绪后写入定义；部分成功／结果未知或用户明确要求时再读取代表性数据核验，缺少输入时标出未验证分支。

### 连续操作的阶段衔接

新建底表的数据准备不因后续会删除入口而省略；数据目标遵守 `Mock`（`mock-data.md`）。既有表禁止测试写入。

2. 按 Mock 数量准备数据：用户明确要求时执行适用的`真实提交和其余样例写入`（`form.md`），附件按`表单样例准备`（`form.md`）；普通写入交 Record。
3. 按各步实际成功项累计记录数量；部分成功或结果未知时先恢复。明确空表或数量 0 时不写记录，并注明真实提交未实测。
4. 删除表单、视图或题目时只处理原话指定的对象，不顺带删数据表、字段或 Mock 记录；按 `Form 底层字段保护`（`form.md`）和 `View 删除流程`（`view.md`）执行并确认删除结果。

Form 必须真实提交但分享未授权或不可用时：准备可完成的样例，报告提交未验证；创建阶段仍为受阻，不标完成，不进入后续操作，也不自行开启或扩大分享。

## 组合交付

| 检查 | 通过条件 |
|---|---|
| 对象、数量、位置 | 逐项对应清单，位于指定的 Base、表或看板；配置正确不能抵消位置错误 |
| 表、字段、关系、数据 | 写入响应覆盖逐表计划，Mock 数量按成功项累计；1:N 使用返回的真实 ID |
| 计算字段 | 定义写入成功，未覆盖分支已标出 |
| 展示与收集入口 | View 配置、Dashboard 组件、Form 分享与提交操作分别完成；名称或空壳不算完成 |
| 自动化与权限 | Workflow 到达目标运行态，角色的数据与字段权限写入成功；测试运行与静态配置分开 |
| 新 Base 类别 | 从执行清单生成“对象 → `Base 规则中的类别`（`base.md`）”集合，按返回的实际类型去重计数；不足目标就回到入口选型补齐，无法补齐则报告缺口，不得声明完整搭建完成 |
| 跨模块指标 | 按 `一致性规则`（`shared-statistics-rules.md`） 比较同一来源、范围、粒度与指标；不以原始顺序冒充排名 |

## 恢复与交付

- 每张新表按成功写入累计的 `record_count` 及是否达标；注明是样例并报告关联和业务一致性。
- 每个视图的 `type` 和已提交的分组、筛选；仪表盘的组件配置。
- 每条 Workflow 的目标状态（含原话要求的 `disabled`）；未触发不称已送达，不为凑证据擅自启用。
- 表单、权限的结果和 Base 类别计数。
- 未完成、结果未知项和例外，写明原因与影响。待建项不能写成建议后宣称完成；单个看板或某条自动化启用不能代替完整交付。

### 源文件 `scenes/dashboard.md`

# 仪表盘（Dashboard）

## 适用范围与对象关系

## 开工必读

- **看板风格要落到容器主题。** 按 `主题映射与推荐风格`（`dashboard-commands.md`） 选择 `--theme-style`；笼统要求“清爽”推荐 `SimpleBlue`，不能只改组合图颜色。只要求局部配色时不改全局主题。
- **多表来源不能静默缩成单表。** 同一图表点名多张表时，先读 `多表需求与聚合失败的恢复边界`（`dashboard-chart-config.md`）；字段聚合失败不代表可以换源、把金额改计数或新建辅助表代替原要求。
- **进度完成率精度不等于数值百分比格式。** 按 `百分比格式与进度百分比`（`dashboard-progress.md`） 区分 `percentPrecision`、`precision` 和 `formatName`，不能以回执里出现某个关键词代替单位正确。
- **每个组件先写下范围、粒度、指标、排序四项再创建。** 名称不能替代配置。
- **把原话、标题中的范围写进本组件筛选。** 渠道、本月、某状态、某部门都算；按“各／每 X”统计时配置分组。其他组件或视图上的筛选不作用于本组件。
- **判断类主题词先建派生字段。** “周转慢”“滞销”“超期”等先在源表用明细算出判定公式，再按它筛选或聚合，不用库存量、金额等相近指标代替。例如周转慢：`最近出库日期 = [关联出库记录].[出库日期].MAX()`，`是否周转慢 = IF(TODAY()-[最近出库日期]>30,1,0)`。
- **已有 Base 里的业务状态词先找现成定义。** “待处理”“异常”等先 `+view-list`，有同名视图就沿用它的筛选组合；判定涉及多个字段时组合使用，不只取一个状态字段。
- **指标逐个对应到字段和聚合。** 数量、次数、单量用计数，金额、时长用求和；“率”建 0／1 公式取平均，“剩余／还能”建“上限 − 已用”公式，“趋势”按年月分组；不用总量、计划值等相近字段顶替。原话要求放进看板的筛选和分组写进组件本身，另建视图不算。见 [口径](#指标口径与展示单位)。
- **优先用承载明细记录的表做数据源。** 关联表属性先在当前表建公式投影并抽查；跨表点号路径不能作字段。见 [字段核对](#数据源与字段核对)。
- **字段倒序与指标排名是不同需求。** Category 字段排序写 `group_by[0].sort`，Product 分组字段排序写 `group_by[1].sort`。按产品名称倒序不表示按产品金额或类别合计倒序；按`排序意图与验收`（`dashboard-sort.md`）选择配置。柱状图与条形图的类别轴方向相反，不固定用“纵轴值”指代指标。
- **建第一个组件前用 Read 完整读 `视觉规范`（`dashboard-visual-standards.md`）（传 `limit: 600`，`--help` 不能代替），按组件清单选骨架、给每个组件定好 `--position`；全部建完用 `+dashboard-layout` 统一提交。** 见 [统一布局流程](#统一布局流程)。
- **画布是 48 列，不是 24 列。** 同一行各组件 `w` 相加等于 48，左右分栏两侧高度相加相等；行没排满时 `+dashboard-layout` 会把行末组件拉宽，指标卡变宽条、饼图被压扁。结构、尺寸和骨架按 `视觉规范`（`dashboard-visual-standards.md`） 的组件清单决策树、组件尺寸表和常用骨架定，不凭经验套坐标；未读视觉规范不写 `--position`。为凑页面类别补建或顺带建的看板同样先读视觉规范，不因是补充产物省略。

2. 为每个组件写一行口径：数据源表、筛选条件、分组字段、指标字段和聚合、排序。
   - 明确多表参与分析时，逐表列出对应组件、取数字段或记录计数，以及统计粒度。关联派生核对来源、定义和实际值，仅建立关联、添加未被组件引用的公式或在标题中提及来源，不能证明已参与分析。
   - 排名、“从高到低／最多的排前面”在 data_config 顶层设 `"sort":{"type":"value","order":"desc"}`；分组字段自身的顺序仍写 group_by[i].sort，参照`公共排序`（`dashboard-sort.md`）。
   - 收入和支出、有效和作废这类方向或状态，按该字段分系列或加筛选，不混在一个求和里。
   - 剩余量、差额、比率、合格率先在源表建公式字段再引用。“各 Y 的 X 率”建明细 0／1 公式，取平均并按 Y 分组；“A 和 B 的比值”先建公式。
   - “量”用计数或数量字段，不用金额；“分布”先建分段公式再分组。
   - 同一数据源、指标、分组、筛选的组件只建一个；重试后删掉重复的。
3. 准备公式字段或投影，抽查有值。
4. 按口径串行创建组件，`--position` 按已读的视觉规范定，保存返回的组件 ID。创建命令直接用 `--jq` 取 ID，不接 `2>&1 | python3`：

   ```bash
   lark-cli base +dashboard-block-create --base-token '<base_token>' --dashboard-id '<dashboard_id>' \
     --name '<组件名>' --type column --data-config '{"table_name":"订单表","count_all":true,"group_by":[{"field_name":"渠道","mode":"integrated"}]}' \
     --position '{"x":<x>,"y":<y>,"w":<w>,"h":<h>}' --jq '.data.block.block_id'
   ```

   指标卡用 `--type statistics`（没有 `metric`，写 `metric` 报 `API error: [1]`）。`data_config` 只写 `结构表`（`dashboard-chart-config.md`） 里的键：指标用 `series:[{"field_name":"金额","rollup":"SUM"}]` 或 `count_all`，维度用 `group_by`；没有 `metrics`、`dimensions`、`aggregation` 这类写法（`aggregation` 是 `+data-query` 的键）。
   成功时输出即 `block_id`，`Tip:` 提示在 stderr。解析脚本报错（`JSONDecodeError` 等）不代表创建失败；先 `+dashboard-block-list` 确认该组件是否已存在，再决定是否重建。
5. 全部组件写完后必须调用 `+dashboard-layout --layout '[全部组件坐标]'` 收尾，哪怕只有一个组件。它只有 `--layout` 参数，没有 `--json`，也不包 `blocks` 层。先用 `+dashboard-block-list` 读 `data.items[].position`，把全部组件写进去，命令见 `布局调用示例`（`dashboard-layout.md`）。
   搭建任务以配置核对为准，不用 `+dashboard-block-get-data` 读数来判断配置对错：表里数据少或为空时，读数说明不了口径。只在用户要读取、解释图表结果时调用；报 `API error [1]` 时同一组件只重读一次，仍报错就停止重读并在答复说明。不串 `sleep`。
6. 用 `+dashboard-layout` 返回的最终坐标检查无空洞、无重叠、不越界（`x+w≤48`），尺寸和阅读顺序符合 `视觉规范自检`（`dashboard-visual-standards.md`）；不符合就修正坐标重提一次。删除属于安全操作，按目标 ID 确认已不存在且保留对象仍在。

## 任务导航

## 默认组件构成

- **核心指标**：至少两张同源指标卡（记录数、金额合计、平均值等最核心的单值），放在首屏，便于和图表组成分栏。
- **趋势或分布**：有日期字段时加一张趋势图；有状态字段时可加状态分布。
- 补的组件只用当前表已有字段和用户关注的指标，不加与需求无关的组件；后文「不为填满画布增加组件」限制的是这类无关组件，不限制本节的默认构成。

## 统一布局流程

闭环：`metric/source/range/grain → component config → unified layout → final coordinates`。创建成功、名称正确、结果有数都不能替代布局返回的最终坐标。指标、范围、粒度或剩余量、比例、及时率等语义无法确定时，保留原要求并标 `blocked`，不用相近指标凑交付。

| 操作 | 布局要求 |
|---|---|
| 新建整盘或整盘重排且未指定排法 | 无洞、无重叠、不越界、末行铺满、整体底齐，并满足类型尺寸；不能只验证坐标合法 |
| 追加组件 | 保留既有布局和授权范围；底部表格用追加例外，不整盘重排 |
| 定点调整或用户指定布局 | 优先满足指定位置与保留范围；检查局部尺寸、重叠和边界 |

1. 完整枚举现有组件与坐标；本轮刚建的空容器可跳过。
2. 规划任何坐标之前先读 `视觉规范`（`dashboard-visual-standards.md`），**未读视觉规范不要规划坐标**；再完整读 `布局协议`（`dashboard-layout.md`），它只讲 `--layout`／`--position` 的格式与命令行为，不能代替视觉规范。视觉规范用 Read 传 `limit: 600` 一次读完。
3. 在允许范围内规划坐标并自检，范围外组件保留；新组件按规划位置串行创建。用户只说美化、撑满或铺满时自行规划。新增指标卡放进顶部指标行，不放在图表下方；盘底是表格时把新组件插到表格原 `y` 并下移表格，不追加到表格下面；其余追加到底部时按现有最大 `y+h` 逐行累加，不用任意大 `y` 值避让；计算示例及近似坐标处理见 `底部追加规则`（`dashboard-visual-standards.md`）。
4. 用 `+dashboard-layout` 收尾；它每次都调用服务端兜底整理。不再执行 `+dashboard-arrange`，也不逐个改坐标代替。检查返回的最终 `layout`：新建整盘、整盘重排或本次改动组件违反适用的尺寸、结构或阅读顺序时，按视觉规范重排一次；追加或定点调整时，历史空洞可能使未修改组件出现在 `tidied_block_ids`，不得仅为恢复提交前坐标而重提。
5. 按 [布局结果核对](#布局结果核对) 核对返回的最终坐标；复用有效返回，不再次提交。第二次最终结果仍不合格就停止并将布局项标 `blocked`。

## 读取与解读

### 读取现状与计算结果

#### 读取图表结果与完整仪表盘

“全部图表/完整仪表盘”先枚举全部：图表/指标卡读结果，视图读配置/记录，文本读正文，其他读专属配置；文本也属完整内容，失败项单列。多组件在一个 shell 调用内串行读，按 `批量读取示例`（`dashboard-block-commands.md`） 组织；先确认类型支持该命令，不为减少调用裁剪内容。

### 图表结果解读与交付

- `解释模板`（`dashboard-chart-explanation.md`）：读数/简述用基础版；分析/总结/异常/Top N/趋势用增强版，提炼差异、峰谷、结论，不逐条复述。建图又要求分析时，回复必须给解读，不能只给链接。
- 只读解读也遵守 `指标可加性`（`shared-statistics-rules.md`）：新增合计/占比/差额/排名先核范围、粒度再确定性计算；Top N 不含总体分母/全局最低值，均值/比率/去重数不能跨组相加。
- 缺证据只述已证实范围；必答补算交 `Query`（`query.md`） 对象路径后回本页解读，不自动转独立 SQL/导出原始记录。

## 写前决策

### 操作约束

先读 `使用边界`。明确要求图表/看板/Base 可视化就创建 Dashboard，无需“长期”字样，外部图片/文本不能替代。

### 指标、数据源与时间口径

#### 数据源与字段核对

1. 字段所在表能作 `table_name` 且保持粒度→直接用。
2. 否则按 `Formula / Lookup`（`field-formula-lookup.md`） 在当前表投影；默认 Formula，仅明确要求才用 Lookup。确认本地字段，以一次记录查询验证有源值样例行，再用于 Dashboard。

#### 指标口径与展示单位

| 需求 | 口径 |
|---|---|
| 固定总体类别占比 | 类别 `SUM`/计数作分子；图表须按总体算占比，金额柱图只改百分比格式不算 |
| 每月/每部门类别占比 | `denominator_group` 为同年月/部门，分子按类别分；跨月总饼图不能替代。不支持归一化就按共享规则计算并持久展示；不猜百分比堆叠参数，不把 `number_format` 当除法 |
| 计算率（完成率、合格率等） | 按统计单位算分子、分母；仅分子不算率。同记录有二者时建比值公式；更粗粒度重汇总二者，不平均行比率 |
| 0/1 平均 | 仅当每条明细是等权分母单位且覆盖总体；未满足条件的分母写 0，不留空/筛掉；维度率保留分组 |
| 去重、多次参与、权重不同 | 按目标粒度分别算分子分母再相除，遵守分组、范围、去重、零分母规则；辅助表/字段须持续计算，不用一次查询值 |
| 格式 | 不假设继承源样式；区分比例小数和已乘 100 的百分数。普通数值/记录数不用百分比，金额用实际币种；单值率用指标卡，率/占比显示百分比、保留一位小数，见 `number_format`（`dashboard-chart-config.md`） |

#### 时间范围与分组粒度

范围决定记录，分组决定粒度，不互代。首次 Create/Update 前逐项定 `range`、`grain`；时间词不从相邻项继承；现有组件名/配置不能覆盖本次语义。

| 语义 | 决策 |
|---|---|
| 本周 | 动态本周；仅保留另行要求的分组 |
| 按年月、逐月、各月、月度趋势、跨月比较 | 按稳定年月键分组；不用本月筛选代替，不按原始日期分日桶 |
| 本月、当月、当前月 KPI | 动态本月；单值指标卡不加月份分组 |
| 按月份和另一维度 | 同时按年月键和该维度分组，顺序匹配主轴/系列 |
| 本年度 | 保留年度范围；筛选类型不匹配也不能删除 |
| 裸“每月”或“月度” | 要趋势、各月、跨月或时间轴时按年月分组；要本期单值或当月汇总时限定本月；仍不明先澄清。用户要求立即执行或禁止追问时，没带“本月／当月／当前月”的“月度对比／趋势”按完整年月分组，不借相邻交付物的本月范围 |

不得删年度约束换成功或靠名称声称粒度正确。

### 组件类型选择

- 按单字段离散值筛整盘用 `切片器`（`dashboard-slicer.md`）；距指定日期的时间用 `倒计时`（`dashboard-countdown.md`）；用户明确要求的看板文字用 `文本组件`（`dashboard-block-commands.md`）。

源表行序即业务顺序时首次创建即配 `排序`（`dashboard-chart-config.md`）；类型配置从 `类型入口`（`dashboard-chart-config.md`） 进入。

#### helper 汇总表的更新方式

- 长期：按 `派生规则`（`field-formula-lookup.md`） 用 Formula/Lookup 动态算；固定维度/阶段可写普通字段。核对关联、计算和代表结果后接图；一次 `+data-query`/脚本值不算持续更新。
- 明确快照：可写确定性聚合值，但标时点/口径/不自动刷新；无快照要求不得降级。
- 汇总/校验值由 `+data-query` 或可复核程序产生，不心算。无法动态实现就报受阻，不加未授权 Workflow。

#### 宽表多指标对比

比较多个数值字段平均值/评分项时，实体主键不进 `group_by`。多个 `series` 不能以字段名作横轴时，按 helper 建 `指标项`、`平均值` 等列，每字段一条记录，动态计算或明确快照后画柱状图。

#### 漏斗图的当前与累计数量

- 累计数量（“流程转化/从 A 到 B 各环节转化”）是当前及后续阶段的后缀和，仅在单向、无跳阶/回退、记录不删除时成立，否则用状态历史。

### 已有 Dashboard 的冲突检查

## 创建与维护

### 公共写入流程

### 创建仪表盘

简单卡/分布图/趋势图按模板直建；仅调试 JSON、复杂自造配置、参数校验错误时 dry-run，不逐个预演。首组件前规划，写后统一布局。

### 追加组件

### 修改或删除组件

读现状，只备所需更新；换源重核字段。按 `更新限制`（`dashboard-block-commands.md`） 判断原位更新；换类型须获授权后删建，内部模式切换不算换类型。

## 专属功能配置

### 配置与读取视图组件

### 配置全局筛选

### 配置图表联动

点击源图筛目标图用 `联动协议`（`dashboard-linkage.md`）；固定筛选不能替代，按钮另走流程。

3. 提交关系；源或目标换表须重查。响应缺少关系、结果未知或用户明确要求核验时再读取；不能确认同时换表和联动时分步执行。

### 查询、绑定或解绑按钮工作流

### 统计权限与访问控制选择

| 目标 | 路径；不能互代 |
|---|---|
| Base 高级权限开关；角色看板阅读权限 | `Permission`（`permission.md`） |
| 查询/设置跟随访问者统计 | 按 `统计协议`（`dashboard-permission-statistics.md`） 查入口/权限；现状影响决策时先读，响应缺关键字段、结果未知、安全核验或用户明确要求时再读。前置不足时仅获总开关修改授权才进 Permission，不自动开启 |
| 分享设置/链接 | 按 `分享协议`（`dashboard-share.md`） 处理；现状影响决策时先读，响应缺链接、结果未知、安全核验或用户明确要求时再读。给他人查看须交有效链接；地址栏 Base/看板地址不算；受限标 `blocked` |

## 完成与按需核验

### 布局结果核对

按 `返回协议`（`dashboard-layout.md`） 取最终坐标，对照用户要求和视觉规范自检清单核对。CLI 不检查空洞和重叠，服务端整理也不能替代结构检查（同排两张半宽图高 6 和 12，不重叠但短图下有洞）。只读位置不重复调用，规划坐标不算结果。

## 常见异常与恢复

| 异常 | 恢复 |
|---|---|
| 布局输入/写入/整理失败 | `布局恢复`（`dashboard-layout.md`）；仍不符就报未完成，不绕过统一布局 |
| 全局筛选失败 | `筛选恢复`（`dashboard-global-filter.md`） |
| 历史映射/跨表/联动失败 | `限制`（`dashboard-linkage.md`）、`部分成功`（`dashboard-linkage.md`）；需保留不支持映射就报受阻，不复制表/换源/用固定筛选模拟 |
| 按钮绑定失败 | `绑定恢复`（`dashboard-button-binding.md`） |
| 视图引用/记录读取失败 | `视图恢复`（`dashboard-view.md`） |
| 统计权限开关失败 | `统计恢复`（`dashboard-permission-statistics.md`） |
| 组件配置/字段输入错误 | `配置修复`（`dashboard-chart-config.md`） 及专属协议；字段不足回到字段核对 |

### 源文件 `scenes/field-formula-lookup.md`

# 公式与查找引用

## 开工必读

- **`expression` 写在字段 JSON 顶层。** `--json '[{"name":"状态","type":"formula","expression":"IF(...)"}]'`，不包成 `formula:{...}`。
- **先查重名。** 用 `+field-list`。Formula／Lookup 重名时报 `validation_error: validation_error`；Formula 创建不校验引用字段和函数；Lookup 的 `from` 表或 `select` 字段不存在时报 `not_found`。失败后先查是否已建，不换表达式重试。
- **聚合关联记录前确认括号里是关联字段名。** 双向关联不写 `bidirectional_link_field_name` 时，对端反向字段自动以本表表名命名；`[表名].[字段].SUM()`、`COUNTA([表名])` 算的是整张表，每行结果相同。反向字段与表同名时先改名：`+field-update --field-id <id> --yes --json '{"name":"关联<表名>","type":"link","link_table":"<table_id>","bidirectional":true}'`，再写 `[关联<表名>].[字段].SUM()`。公式引用不存在的字段也能创建成功，只是结果为空。
- **关联取值写 `[关联字段].[目标字段]`。** 不写 `[表].[字段].FIRST()`（整表第一条），不以 `[表].FILTER(CONTAIN(...))` 拼匹配；多关联按业务用 `SUM`、`MAX` 聚合。
- **空值用 `ISBLANK`／`IFBLANK` 判断。** `BLANK()`、`NULL` 不在支持的函数清单中，不用来构造空值。
- **同行可计算的量建 Formula。** 如差额、剩余，不建普通字段手填。
- **期限、阈值按明细判断。** “满 N 个月”写 `DATEDIF([开始日期],[判断日期],"M")>=N`；按发生时判断用明细日期，不用 `TODAY()`；“单笔／单次超过 X”逐行判断后汇总，不改成月合计判断。
- **阈值依赖业务基准时先建模来源。** 不同规则须来自对应定义并关联到目标记录；同一结论只保留一个权威来源。完整系统搭建见 `结构与派生保真`（`build-system.md`）。

| 派生量 | 写法 |
| --- | --- |
| 关联记录数 | `COUNTA([关联字段])` |
| 关联字段合计 | `[关联字段].[金额].SUM()` |
| 下次日期 | `[上次日期] + [周期天数]` |
| 差额、剩余 | 两字段相减 |
| 是否超期、及时 | `IF([完成日期] <= [截止日期], "是", "否")` 类判断 |
| 按周汇总 | 先建 `WEEKNUM([日期])` 周次字段，再分组 |

用户明确要求核验或已有结果异常证据时，再用相关记录定位全空、全相同等引用错误。新字段替代旧字段时，用 `+field-delete` 删除或 `+field-update` 修复旧字段，同一含义不留两个。

## 任务导航

| 任务 | 流程 |
| --- | --- |
| 查看、解释或排查 | 确认目标、现有定义 → 按[按需核验](#按需核验)取证 |
| 新增计算、跨表取值或汇总 | 前置检查 → 计算决策 → 准备依赖并按`字段创建`（`field-commands.md`）创建 → 保存返回字段 |
| 调整公式、匹配或聚合 | 读原定义、依赖 → 明确差异 → 按`字段更新`（`field-commands.md`）更新 → 保存返回字段 |
| 用于下游 | 复用返回字段配置下游；显示与触发按[交互目标](#交互式一键判断)分流 |

## 前置检查

### 目标、当前定义与源字段

1. 按 `Field 前置检查`（`field.md`）确认目标、授权、依赖；解释／排查不隐式授权新建字段、修改公式或记录。
2. 复用有效真实结构。缺表身份时用 `+table-list` 定位，以 `+table-get` 读当前表、引用表；按数据表契约解析，读取／解析失败不等于不存在。
3. 更新前取完整原定义；按需以 `+field-list`／`+field-get` 核实源字段、匹配键类型、单／多值形态；遵守 Formula 名称约束和 Lookup 约束。
4. 缺关键源字段或口径时，按 Field 口径规则补齐或澄清。

### 阅读前置

## 计算决策

### 长期结果与字段选型

| 目标 | 类型 |
| --- | --- |
| 建立可编辑关系，由用户选择关联记录 | 关联字段 |
| 当前表计算、条件、文本／日期处理、跨表引用或聚合 | 默认 Formula |
| 用户明确要求查找引用 | Lookup；确定来源、匹配和输出 |

### 来源、匹配关系与筛选范围

构造前写清 `结果所属实体/记录 → 源记录集合 → 全部匹配键与条件 → 输入形态 → 输出类型`。输入区分标量、列表、日期；不得用 NDJSON 字符串推断公式内是文本标量。
先定匹配数量、聚合、空值含义，再比较同类型；不得用无条件 `FIRST()` 或 `TEXT()` 掩盖类型问题。

- 有业务关联字段就沿用其取值或聚合；没有时确认两表中业务含义相同的匹配键，不为计算结果改成人工选择关联。
- 用户指定的全部匹配字段都参与计算，并确定日期粒度、固定条件、记录范围；如“汇总已完成订单金额”须同时包含项目匹配和完成状态筛选，不能只保留一个。
- 结果属于某次订单或事件时，同时限定主体、事件，不按客户合并全部历史。各层汇总保留粒度，下游不得扩大范围。
- Formula 的关联访问、单／多值匹配、多字段条件见`关联与跨表引用`（`field-formula-expression.md`）和`匹配键规则`（`field-formula-expression.md`）；Lookup 的匹配方向与条件见`匹配字段对`（`field-lookup-config.md`）。

### 条件、边界与分支优先级

- 将条件写成可核对规则：80% 还原为 `0.8`；“以上／以下／以内”含边界，“小于／大于／以外”不含边界。
- 保留指定的分支优先级；不得因换函数重排重叠条件。未明确且影响结果时先澄清；仅语义等价时展平嵌套，不强制互斥。

累计、封顶、扣减或重置依赖前一事件时，按主体列出事件顺序、有效增量、截断时点、扣减／重置条件和应保留状态，再选实现。逐次截断丢弃的超额不得在后续扣减时计回；全历史收支求和后统一封顶不等于逐事件计算。

流水或周期归属交系统搭建／Field 准备关系，逐次写回交 Workflow。按协议确认能力；重复处理不得重复累计，不把读取行序当业务顺序，不构造未支持的递归公式。无法表达时按能力缺口交付，不用静态结果冒充持续计算。

### 输出与聚合目标

取“最近／最后一次”时先限主体、范围，再按真实事件时间定位并取目标值；不得分别取时间和状态极值、拼全部状态或任取列表首项。

### 交互式“一键判断”

先区分持续展示与点击动作。持续展示用判断 Formula 配合筛选视图或仪表盘；按原始字段的空值、布尔、枚举筛选，不对自造文案做包含匹配；确需按文案筛选时枚举全部目标状态。

## 执行与提交

1. 按 Field 依赖准备先建表、源字段、关系，再配计算字段；新表数据沿用 Mock。
2. 逐字段把结果实体、源集合、全部匹配条件、输出落实到表达式或 Lookup；批量创建也逐项对应。引用须在当前映射定位；缺源字段交回 Field，不猜近义名称。
3. 新增用 `+field-create`；调整用 `+field-update`，按 Field 更新流程保留字段身份。结果未知或部分成功时进入[异常恢复](#异常恢复)。
4. 保存返回字段供后续引用。后续步骤缺少必需定义或用户明确要求核验时进入[按需核验](#按需核验)；结果异常／未知、部分成功进入[异常恢复](#异常恢复)。

## 按需核验

### 核验范围与完成条件

后续步骤缺少必需定义、结果异常／未知、部分成功或用户明确要求核验时，按目标定向使用 `+field-get`／`+record-list`；只读解释区分定义解读、结果核验。

| 证据 | 通过条件 |
| --- | --- |
| 保存定义 | 字段正确；来源、全部匹配条件、分支优先级、范围、输出与确认内容一致；逐个确认匹配字段名是用户指定业务键，而非同类型相邻字段 |
| 计算结果 | 仅在用户要求结果核验或异常定位时，以条件字段、必要源值和结果对账 |
| 存量、下游 | 按 Field 的迁移与依赖安全检查核对影响；视图、仪表盘、流程保持同一口径 |

定义核验只查目标字段的预期键、日期粒度、状态限制；结果核验只读用户指定或定位异常所需的记录范围，不自动完整分页。

缺代表记录时不得编造记录、改既有表凑核验或重写公式。触发核验时，最终答复区分已核验、证据缺口、实际失败。

### 年度计算检查

### 条件公式的空分支

匹配行返回预期数值，不适用行为空，真实零值仍为零，分支结果类型符合目标；失败进入[异常恢复](#异常恢复)。只聚合符合条件记录时，仪表盘仍设对应筛选；筛选不能替代逐行区分真实零值与不适用空值。

### 跨表匹配与关联聚合

- **多值匹配：**多关联或多选匹配键仅在触发核验时读取多值代表记录，不从单关联结果推断。
- **匹配结果：**触发核验时覆盖匹配、不匹配、多条匹配；同主体多事件时检查串算。最近值核对所选记录身份、事件时间、目标值，并按已定选择／唯一性要求判断。
- **跨表日期：**触发核验时覆盖提前、同日、延迟、空日期、多匹配日期；同日按已定粒度判断。整列全 `0` 或全空不能凭保存成功通过。

仅在触发核验时使用已有记录或授权样例：多键匹配覆盖完全匹配和仅一键不同的反例；主体汇总用金额不同的两个主体查串算，整表 `SUM` 不得冒充主体累计；状态重叠边界确认零值分支不提前命中阈值分支。无代表记录按未验证处理。

## 异常恢复

| 故障 | 恢复 |
| --- | --- |
| 读取失败，创建／更新结果未知、部分成功、类型不一致或 no-op | 按 `Field 恢复`（`field.md`）及命令协议确认现状，再继续 |
| Formula 语法、引用、类型错误 | 按`表达式错误`（`field-formula-expression.md`）定位；空分支异常用`定向诊断`（`field-formula-expression.md`） |
| Lookup 配置错误 | 按`查找引用错误`（`field-lookup-config.md`）处理 |
| 协议不能表达已确认条件 | 说明具体条件和能力缺口，将对应要求标为未完成 |

### 源文件 `scenes/field.md`

# 字段管理

## 开工必读

- `+field-create` 仅有 `--json`，无 `--name/--type/--from/--select`；单字段也传数组 `[{...}]`。只建 1 个字段时返回 `data.field`，2 个及以上返回 `data.fields[]`，统一取 ID：`--jq '(.data.fields // [.data.field])[].id'`；`data.created` 是布尔。字段 JSON 与建表相同，见`示例`（`field-commands.md`）。
- 公式／查找字段先读 `Formula / Lookup`（`field-formula-lookup.md`），再带 `--i-have-read-guide`；公式写在字段对象顶层的 `expression` 键（不包成 `formula:{…}`／`property:{…}`，否则报 `Request validation failed with 2 issues`），formula 不收 `style`，lookup 必带 `where`；不等用 `!=`，`<>` 报 compile failed。
- 公式报 `validation_error: validation_error` = 字段重名；引用不存在的字段、未知函数在创建时不报错。建前 `+field-list` 查重；失败后先查是否已建，不换表达式反复试。
- `+field-update` 用 `--field-id` 并带 `--yes`；改 formula／lookup 时同样带 `--i-have-read-guide`。

## 任务导航

- 查字段：`查找与完整性`（`field-commands.md`）；解释配置时加读对应类型协议。
- 新增字段：`创建命令`（`field-commands.md`）、`字段 JSON`（`field-config.md`）；修改或转换类型：`更新命令`（`field-commands.md`）。
- 选项：`选项协议`（`field-options.md`）；插件：`字段插件`（`field-extension.md`）；通讯录信息列：`补全协议`（`field-contact-enrichment.md`）；删除：`字段命令`（`field-commands.md`）及子命令帮助。
- 按钮字段和工作流绑定读`按钮协议`（`field-button-binding.md`）；流程定义、启停和执行进入 `Workflow`（`workflow.md`）。
- 写记录、上传附件、迁移单元格用 Record。新建 Base / Table 时同时满足 Base、Table、Mock 的对应完成条件；只处理字段时不扩大成整库搭建。

## 前置检查

### 目标与授权

- 确认 Base／Table／字段；可信 ID 直接读，否则查找定位；未读全不得判不存在。
- 目标、操作明确就在授权内执行并带确认参数，写操作不重复确认；歧义、未授权损失／依赖改动先澄清。
- 删除前记目标、保留字段、影响依赖；只删明确且唯一确认字段，禁删其他字段替代。

### 当前配置与存量数据

- 更新前取字段、详情、完整选项；可复用有效可信结果；识别主列、签字、关联、动态选项、系统／计算、通讯录派生列、插件。
- 判断损失／迁移，按记录协议取原值、范围、异常值、多值分布、须保留生成结果；抽样不证明整列空／无损；是否读选项值由选项决策定。
- 只查受影响视图／筛选／分组／排序／公式／Lookup／关联／写入引用并记保留语义；读取不全就留缺口，禁做可能丢数据的转换／迁移。

### 源字段与依赖准备

## 字段决策

### 字段类型选择（含公式、关联）

| 数据语义 | 选型 |
|---|---|
| 状态、类别、优先级、等级 | 单选或多选，不用自由文本 |
| 数值区间分档 | 单选；边界值只能落一个选项，如 `0-2`、`3-5`、`6 及以上` |
| 金额、价格、预算 | `number`；只有用户明确要求货币样式时才配置 `currency`，不默认币种 |
| 完成度、占比 | 进度数字 |
| 评分、星级、满意度 | 评分数字；保留要求的评分语义 |
| 业务日期、长周期起止日 | `datetime`，显示到日 |
| 日内具体时刻 | `datetime`，显式选择含 `HH:mm` 的 `style.format` |
| 电话、手机、邮箱、网址、条码 | `text`；只有用户明确要求对应专用样式时才配置 `phone`／`email`／`url`／`barcode` |
| 负责人、参与人 | 人员；按业务选单／多人 |
| 是非、是否完成 | 复选框 |
| 文件、图片、扫描件、文档 | 附件；上传须传原件，禁用文本摘要替代 |
| 记录编号、单号 | 自动编号 |
| 创建、修改的时间与人 | 系统时间／人员 |
| 地理位置 | 地理位置字段 |

- 先分别确定存储类型、业务单位／尺度、显示样式和计算粒度。字段名与存储值使用同一单位；显示样式不自动换算数值。
- 日期粒度按业务事实选择能保留需求的最粗粒度，不按字段名机械判断；显示格式不改变底层时间值或统计粒度。
- 本任务为表单新建字段时默认使用普通文本／数字，无需另行取得改型同意；用户明确要求专用样式时再按 `题型与样式映射`（`form.md`） 处理，能力不支持则报告缺项。用户既有、历史或来源不明字段改型仍先取得同意。
- 本表内计算用 `formula`：小计（数量×单价）、总分、平均分、是否逾期、是否达标、距到期天数、文本与日期处理。用户说“自动算”“不用手动加”“一眼看出达标与否”时用公式字段。
- 基于已有数据做统计、汇总或派生时用 `formula` / `lookup` 动态计算，不先静态算好再写回普通字段；只有事实录入值才用普通字段。
- 录入时就确定的对应关系用关联字段登记，如订单指向客户。指向 Base 中已有实体表（客户、供应商、人员档案等）时也建关联并写对端记录 ID，不另建同名文本手填。来源数据的单号、批次号、合同号保留原值作独立字段，不改成自动编号或塞进备注；主表与流水表拆分见 `1:N 建模`（`build-system.md`）。
- 展示对方信息时从关联字段派生，不手填。关联字段名避开表名。
- 两表由不同来源各自登记、按字段值对应时，用公式比对用户指定的全部业务键（如付款方、日期、金额）；缺这些字段就在建模时补齐，按天匹配时统一日期口径。对侧没有用户指定的日期字段就先新建，不用签订日期、创建时间等相邻日期顶替。结果带回对应信息或匹配状态，不改成手选关联。写法见`多字段匹配`（`field-formula-expression.md`）。

### 默认值、精度与配色

- 新增状态字段不授权断言历史状态；回填须有本次授权和真实事实，不统一填“未开始”去凑字段或视图条件。

### 业务口径与源字段

### 派生能力选型

- 同行数据的总结／分类／翻译／提取可用 prompt 表达就用字段插件；输出类型须符合能力；先建输出列。
- 部门／直属上级／工号等通讯录属性：用符合来源限制的人员／创建人字段建补全；禁用普通字段／手填模拟。
- 需 Workflow AI 节点就按 Workflow 选型；字段生成不授权额外创建／启用工作流。

### 字段类型变更规则

| 环节 | 规则 |
|---|---|
| 接口 | 按转换限制核对；主字段的目标类型／样式还须符合`主字段类型约束`（`field-config.md`）；接口禁项无数据风险例外。能力不明先查；不支持就说明限制、选支持路径 |
| 存量／语义 | 保值保义就执行已授权转换；会空／截断／重算／丢义，仅损失已明确接受才继续，否则说明并确认；已接受不重问。系统／计算字段还查审计、逻辑、下游引用 |
| 原地例外 | 无保值保证就用客户端操作／新字段迁移。接口支持且满足其一才原地转：整列已验空；新空表初始化；用户接受具体损失（含整列变空）。主列也须空／获损失授权，禁因无法删除而覆盖 |
| 不满足 | 禁原地转；新字段迁移须查可迁移性、授权，禁把须保留计算／联动降为静态复制 |

### 选项变更决策

| 变更 | 执行 |
|---|---|
| 仅新增、调顺序／配色，旧名与含义不变 | 保留配置并普通更新；不扫描／重写记录 |
| 改名、删除、合并，完整检查确认旧值未使用 | 直接更新已授权配置；不做空迁移 |
| 已使用选项改名、删除、合并／变义 | 明确旧→新映射并迁移；未映射旧值不得丢弃 |
| 动态／静态来源切换或修改动态来源 | 按 Reference 接口限制判断，不套静态选项迁移 |

## 执行与迁移

各操作按下节执行并保存返回的字段和 ID。结果异常／未知、部分成功进入异常恢复；用户明确要求核验时定向读取。后续覆盖／删除不得掩盖前错。

### 读取字段

读任务所需列表、完整定义／选项，解释实际类型、样式、来源、限制；只读任务仅报告范围、缺口，不修正建模、迁移、生成插件。

### 创建字段

### 更新字段

### 新建字段并迁移

1. 确认源可读、目标可写、映射明确；留存源定义、范围内记录 ID／原值。签字／系统派生关系不得用普通单元格重建；只迁移授权的记录、依赖、旧列范围。
2. 建目标并复用返回结构，再按 Record 写授权值；无法映射就保留、报告，不以空覆盖。

### 修改已有选项

1. 取完整旧选项、范围内记录 ID／原值，保留映射、不变项；补齐计算依赖。
2. 用 `+field-update` 加新选项，暂留仍被引用的旧选项。
3. 用 `+record-batch-update` 按映射迁移；单／多选形状按选项协议；保留未涉及记录值、多选其他选择。

### 配置或触发字段插件

1. 定位输出字段，按插件读取协议查现状；需新增就先创建并复用返回。
2. 按目标安装、更新／清空配置；遵守写入格式、自动更新协议。不支持目标运行方式就说明限制，不承诺额外模式。
3. 仅明确要求立即生成／刷新时触发；默认精确到指定记录，整列刷新须明确授权。按范围协议核对记录／视图，分别检查配置和生成结果。

### 创建通讯录补全列

1. 按来源限制核对源字段、已有关系，复用符合目标的关系。
3. 保留系统生成列名称、定义，不为美化调用普通字段更新；用户要求改名前确认支持操作能保留关系，技术限制下不能保留就说明。

### 删除字段

按目标与授权执行 `+field-delete`；删除后确认目标不存在、保留字段及依赖仍可用。被拒或结果未知就按限制与恢复处理，不删其他列／改类型绕过。

## 按需核验

### 响应字段与定义核验

- 创建／更新返回的 `field`／`fields` 用于后续步骤和交付记录；触发核验时只补缺失定义。
- 需要核验类型时，电话、邮箱、网址、条码为文本，金额为数字且单位／尺度和公式口径一致；只有用户明确点名专用样式时才核样式。日期时间同时核业务粒度和 `style.format`：纯日期不强加时分，具体时刻须能显示到分钟。

### 结构核验范围

| 范围 | 证据与通过条件 |
|---|---|
| 仅操作已有表字段 | 触发核验时定向核对目标字段及必要保留项，详情按需 get；有可信表 ID 不枚举无关表 |
| 新建／调整 Base / Table | 后续缺必要结构信息或用户明确要求核验时，定向读相关表、字段、关联 |
| 修改关联／影响对侧表 | 核对关联目标、对侧字段、实际关系；按关联建模验两侧 |

### 存量值与依赖检查

- 转换后读完整定义、代表性单元格，核对保留值、已接受损失、目标语义；覆盖已识别异常值；抽样不得宣称整列无损。
- 收缩多值、改编号规则／样式时核对真实数据、影响；替代字段迁移须覆盖授权记录，验证映射、源值保留。
- 涉及视图、看板、筛选、分组、排序、Lookup、公式、写入引用时核对结果；类型正确不等于下游可用。
- 用户明确要求 Formula / Lookup 结果核验，或异常恢复需要定位结果时，按计算字段协议核目标范围。

### 选项迁移检查

### 专项结果检查

| 能力 | 按需读取条件 |
|---|---|
| 字段插件配置 | 响应缺少配置、清空结果未知或用户明确要求核验时，使用 `+field-extension-get` |
| 生成／刷新单元格 | 异步未终态、结果异常／未知或用户明确要求核验时，用 `+record-list` 读取目标记录；注明抽样范围，不称全范围完成 |
| 通讯录补全 | 响应缺少关系／生成列信息、异步未终态、部分成功／结果未知、结果异常或用户明确要求核验时，定向使用 `+contact-field-enrichment-list`／`+record-list`；错误按补全协议解释 |
| 按钮工作流 | 响应缺少绑定结果、结果未知或用户明确要求核验时，使用绑定读取命令；定义、启停和用户要求的真实执行结果按 Workflow 完成条件处理 |

通讯录关系不存在／报错时不得称联动完成，不手填掩盖。关系正常但派生值为空时分别报配置已验证、取值未验证；仅查到源人员真实通讯录信息后解释空值，不凭空值断言未设置组织信息。

### 完成条件

## 异常恢复

重试预算、结果未知时的读取、停止条件沿用通用恢复。

| 故障 | 恢复 |
|---|---|
| 批量创建部分成功 | 按部分成功协议续做，再验新字段、业务要求 |
| 更新结果异常 | 按更新异常协议核实现状；类型不匹配／no-op 不能替代定义、存量依赖核验 |
| 签字字段异常 | 创建被拒／更新误降级时按签字协议停止不安全路径；恢复方案单独验证后再继续 |
| 通讯录补全异常 | 按返回与限制协议定位来源字段／权限；关系不存在时核实最近结构变更，不立即重建；修复后重验；仍受阻就报告联动未完成 |
| 字段插件权限不足 | 按 Base 权限或高级权限角色确认用户权限 |
| 插件生成未完成 | 保留任务 ID、范围、已读结果，不因空值重触发；按工具支持的等待／后台机制续验；无完成证据就报告已提交、未完成范围 |
| 评分范围过大 | 按评分协议核对平台限制；被拒后说明普通数字或进度字段等替代，不静默替换评分语义 |

### 迁移未完成

### 源文件 `scenes/form.md`

# 表单

## 开工必读

- **先定逐题目标，再设计底表字段、创建或改题。** 按 [收集项核对](#共同约束与收集项核对) 确定收集项、提供方和承接位置，分别确定必填／选填（[规则](#必填条件显示与输入范围)：原话点名要填写人提供的字段默认必填）、条件显示及目标题序；创建、修改与报错恢复沿用同一目标。
- **创建后的配置流程（每份表单都做，做完这一份再建别的视图或模块）：** 复用 `+form-create` 返回；全量更新题目前用 `+form-questions-list` 取完整题目基线，全量排序前用 `+view-get-visible-fields` 取完整顺序基线；再补齐题目、设置必填／显隐，并按 [题序目标](#题序目标与依赖) 一次提交全部题目的 [实际题序](#调整题目顺序)，最后完成用户要求的 [提交等设置](#展示与运行配置)和分享。属性与题序的写入次序服从 `显隐依赖`（`form-questions.md`），之后改题须带回要保留的 `visible_rule`。
- 复用表里已有的字段做题目。同名或同义字段存在时用 `+form-questions-create` 的 `use_existing_field` 加 `field_id`，不另建“字段 2”；`+form-questions-update` 只改已在表单里的题，不能加题。样式被拒按 `样式拒绝恢复`（`form-questions.md`） 定向处理，不静默丢题；复用的已有字段保留原 ID、类型、样式、单位和精度，不自动改成普通字段，也不新建同义字段绕过（改已有字段样式先经用户同意）。关联字段不能直接做题目，提交后的关联按 [输入与业务关联](#输入与业务关联) 处理。
- 电话、手机、邮箱默认用普通文本，金额、进度默认用普通数字；只有用户明确要求专用样式时才进入对应能力。链接、签字仍按对应题型；已有专用字段不自动改型，见[样式拒绝后的恢复](#样式拒绝后的恢复)。
- 公式、查找引用题只读。不设必填、不被显示条件引用、提交时不传值；引用的字段须已存在，同批新建的题要分两次创建。
- 「自动带出」「自动跟过来」的值做成题目。用户说填某几项后其他值“自动带出”“自动跟过来”“填一下就行”，指按所填内容从其他表查出或算出的结果（如按手机号显示历史消费）：用查找引用题按本问卷的填写值匹配其他表取回，还需计算再用公式题，一并放进问卷；不声称表单做不到，也不把这类题移出问卷改为后台计算。这类带出不做成关联字段加公式链式取值（如 `[关联字段].[某列]`）——关联记录要人工挑选或后台维护，不会随填写自动匹配，达不到“自动带出”。
- 必须提供的材料设必填。写进说明不算。要求“每个人”“都得”签署的确认、免责类签名题必须必填；只对部分人群的签署（如“想办某业务的人签个名”）不强制必填。
- 截止时间、人数上限、每人提交次数用 `+form-submission-settings-update` 配置，写在标题或说明里不生效。要求提交后通知谁，用 `+form-notifications-update` 开启。
- 移题用 `+form-questions-delete --keep-field`。默认连字段、数据一起删，使引用视图、组件、工作流失效；仅要求删字段时省略 `--keep-field`。
- “其他”放最后。建字段选项时即排好。
- 原话要填写的关联对象补单选题。关联字段不能做题目时，加一道单选题，选项取主档记录名称，提交后按 [输入与业务关联](#输入与业务关联) 建立关联。
- 要他人填写就开分享。从更新响应取得分享状态和链接；响应未返回链接、结果未知或用户明确要求核验时再 `+form-share-get`。
- 命令写法照抄。建表单、题目、分享、设置的命令都必带 `--table-id`，分享和题目命令再带 `--form-id`。`+form-share-update` 每条只能带一个设置项，写法见 `分享设置示例`（`form-share.md`）。改题目属性用 `+form-questions-update`，参数见 `题目操作协议`（`form-questions.md`）；可用题型与限制以 `创建请求与支持类型`（`form-questions.md`） 为准。

## 任务导航

## 前置检查

### 管理路径

- 按 `Base 定位`（`base.md`） 取、复用真实 `base_token`、`table_id`、已有 `form_id`；仅表 ID 缺失／归属不明时 `+table-list`。
- 题目前读 `+form-questions-list` 完整配置；复用字段读 `+field-list` 核 ID、类型；移题前存字段、代表值。排序前读 `+view-get-visible-fields`；题目列表核成员／属性，可见列表核顺序。
- 改展示、提交、通知、结果页、抽奖、分享前，先读对应 Get，保留其他配置和版本号；建查询页前先读关联状态。
- 确认底表是本轮新建还是用户既有表，以及是否明确要求空表、数量 0 或指定记录数；这些条件决定样例和测试提交是否适用。

### 填写路径

按 `分享标识协议`（`form-fill.md`） 从真实链接定位，`+form-detail` 取题。只用当前身份，不取管理权限，不虚构答案。

### 授权与数据保护

- 移除题目前先按 [底层字段保护](#移除题目与底层字段保护) 明确保留对象；不得为对齐题目删除用户既有字段或记录。

## 表单决策

### 底表准备与创建前判断

#### 专用收集表与业务表

仅当“本轮要为这张新表建表单”和“这张表只承接表单提交”同时成立时，才适用 `Base 初始 schema 规则`（`base.md`） 的例外。本轮不建表单、表同时是台账或业务主表、表单只是既有业务表的附带录入口，都不适用。

| 条件 | 初始字段 |
|---|---|
| 同时成立 | 自动编号（序号，主字段）+ 创建时间（提交时间）；创建人按身份规则；作答字段留给题目创建 |
| 任一不成立 | 按 schema 建要求的业务字段，不交付仅有系统字段的空表 |

#### 表单题目来源与底表保护

#### 提交时间与填写人身份

| 用户要求 | 处理 |
|---|---|
| 未点名填写人 | 不因留痕加身份题／创建人；匿名不额外收集 |
| 点名记录填写人（如“记录谁提交的”“预约人”“登记人”“收集提交人姓名”），且未要求免登录或匿名 | 用 `created_by` 系统创建人，采用登录、记名提交；不建手填身份题 |
| 点名且免登录 | 自填一道题，说明身份自填、不可信；未列身份项则不适用 |
| 匿名且可识别填写人 | 先澄清；不取消匿名，不以访客身份冒充真人 |
| 底表有承载填写人身份的字段 | 区分“系统记录实际提交人”和“填写者提供一个人员值”：登录提交人用系统创建人承接，且系统创建人可使用业务名称；普通人员题只表示填写者选择的人员，不能当作实际提交人。后台写入须有可追溯来源；既有字段不删、不改类型，按实际来源说明 |

### 共同约束与收集项核对

- 未要求改名／编号时标题原样，不因排序／美化加序号、必填标记、括号、前后缀。
- 表内已有字段不代表表单已收集。把每个收集项映射到题目或系统字段，标明由填写人输入、系统派生还是管理人员维护；需要作答的每项都要有可见可填题；由系统承接的项（如按[填写人身份](#提交时间与填写人身份)用系统创建人）要有实际配置（如登录记名提交），只凭字段名不算已采集。新建表单不把状态、审核结果等管理字段开放给填写人；用户明确要求收集的其他项不因推断为管理字段而移除。稳定收集项分字段承载，备注留作自由说明。
- 需收集的人员字段也按上述规则核对，隐藏题目前须确认已有可靠取值来源，样例有值不能证明新提交会自动填入。
- 新底表手填题集合 = 作答项。既有表原题不影响命中则保留；要求移出时保护字段。
#### 题型与样式映射

| 收集项语义 | 题型 | 不能做到时 |
|---|---|---|
| 电话、手机、联系电话 | 普通 `text`；明确要求电话样式时用 `text` + `style.type=phone` | 专用样式被拒时如实报告，不静默改型 |
| 链接、网址、主页 | `text` + `style.type=url` | 附加要求（字数限制、非法链接）做不到时保留超链接题型并说明 |
| 签字、签名确认 | `attachment` + `style.type=signature` | 被拒时如实报告，不退成普通附件 |
| 由其他题或其他表自动算出、查出的值 | `formula` / `lookup` 只读计算题 | 被拒时如实报告，不改成让填写人手填；查找引用的来源表不存在时先向用户确认，不自建来源表或编造数据 |
| 邮箱、条码 | 普通 `text` | 用户明确点名专用样式时才按题目协议处理；不支持则如实报告 |
| 金额、进度 | 普通 `number` | 用户明确点名专用样式时才按题目协议处理；已有专用字段见[样式拒绝后的恢复](#样式拒绝后的恢复) |

不得用 `+field-create` / `+field-update` 绕过表单接口：先建不支持的字段再加入表单，或建题后把底层字段改成不支持的样式，得到的仍是不支持的题型。

- 人数、件数、名次、完整年数等离散量用整数；测量值、比例等连续量按用户要求或业务精度。按 `数字字段协议`（`field-config.md`） 显式设精度，不依赖默认值。

| 当前情况 | 动作 |
|---|---|
| 已是可见题 | 复用；属性变化用 `+form-questions-update` |
| 是成员但隐藏 | 恢复可见，不重复创建 |
| 同标题题存在且未要求独立同名题 | 更新已有题，不先建后删；无法定位则澄清 |
| 字段存在但不是成员 | 核真实类型，以已有字段形态加入 |
| 不存在，或明确要独立同名题 | 创建新字段题 |

### 输入与业务关联

文本／单选主档名只是输入，不是记录 ID 的 Link，不能据此称 Formula / Lookup 生效。题目创建、详情读取和提交值分别核对 `各自能力边界`（`form-fill.md`）；不建不支持的 Link 题。

1. 用提交记录、稳定业务键定位并核唯一；可能重名不取首条，不虚构键。
2. 结果分 0／1／多条：仅 1 条写关联；0／多条待匹配并说明，不新建或任选首条；赋值按 `关联字段赋值`（`workflow-values.md`）。
3. 只回写本次提交记录；重复处理保持同一关联，不重复追加；已有不同关联先核冲突，不盲覆。仅需求包含时配置业务键变更后的重匹配。

题型／环境不能回写时保留可完成的收集，报“自动关联/派生计算未验证或受阻”；不以名称文本、URL、手工关联冒充自动链路。

### 必填、条件显示与输入范围

- 先按当前有效需求确定一次有效提交不可缺少的用户输入，设为必填；原话点名要填写人提供的字段默认算这类输入，原话标明选填的除外；不能因用户没有逐题写“必填”就沿用全部选填的默认值。可省略而不影响业务处理的补充说明、明确选填项保持选填；系统生成或后台处理的结果不要求填写人作答。调整题目结构时保留必填要求的适用范围和条件，不把整体必填扩大为每题必填。必填和是否显示分别确定，配置组合及不能等价替代的情形见 `显隐协议`（`form-questions.md`）。
- 要求答完前置题才展示后续题时，前置题排在受控题之前，并按答案配置 `visible_rule`，核对满足与不满足条件的两条路径。若前置条件是外部行为已完成，还须核实当前入口能否取得完成状态；用户勾选声明只证明其自报，不能作为外部行为完成的等价校验。不能实现的部分保留未完成并如实说明。
- 字数／数值／日期范围落实为入口约束；必填、描述、默认值、提醒 Workflow、提交后人工核对均不能代替范围拦截。
- 选择题区分字段完整选项与本入口可填集合。专用字段只定义允许值；复用共享字段时按 `已有字段题目协议`（`form-questions.md`） 判断能否收窄，不删其他用途所需选项。
- 显隐、默认值、描述不等于选项约束；无法表达时报告未完成，不静默更换用户指定的字段。

### 题序目标与依赖

1. **按语义分组**：记录每题的主体／业务环节和语义组，按收集目的分为身份与联系、对象与时间、核心作答、补充说明。同一主体或环节成组，不同主体分开，不按字段类型混排；依附于某个对象的信息紧跟在该对象之后；联系方式不因选填或创建较晚而移至末尾。
2. **按填写流程排序**：身份、对象、时间等前提在核心作答前；同组连续，开始在结束前，因果／显隐前置题在先。仅业务流程或依赖需要时拆组，不无故切走再返回。
3. **补充内容收尾**：备注、说明、意见等自由补充放在相关核心信息后，整表补充放最后，后面不再接主体／对象／业务时间。按业务作用判断，不按必填开关机械排序，核心长文本留在所属组。
4. **先验目标再写入**：逐组核位置；拆组、前提后置、补充后又回到核心信息，须有用户指定或业务／显隐依赖依据，否则先修正再映射字段 ID。只排序现有目标题目，不为排序新增身份题、改标题或必填。

### 展示与运行目标

| 用户要求 | 配置目标 |
|---|---|
| 一页一题／传统表单 | 填写页分页；其他外观先核展示能力边界 |
| 名额／总量、个人次数、截止／起止时间 | 提交总量、个人次数、有效期；不用字段、名称、描述代替 |
| 提交后／定时通知 | 通知配置及接收人、时间 |
| 结果页／跳转 | 提交后动作；只改标题时保留原描述 |
| 抽奖 | 抽奖配置；先取得条款同意 |

### 分享范围

| 维度 | 判定 |
|---|---|
| 开关 | 要填写链接／扫码时开启；仅创建、读设置、索二维码图片不授权开启 |
| 填写人 | 选仅邀请对象、组织内成员、持链接的任何人；仅组织外不特定对象才用最后一项 |
| 登录 | 单独决定；外部填写不等于免登录 |
| 匿名 | 单独决定；免登录不等于匿名，匿名不等于关闭登录 |

## 执行与提交

### 表单读取与维护

- 只读用 `+form-list`／`+form-get`；仅有分享链接则走填写路径。
- 先备底表，再 `+form-create`；存真实 ID，执行 [开工必读的配置流程](#开工必读)，隐藏无需填写的系统派生、后台维护字段并保留底表数据；原话要求自动带出的查找引用／公式题保留在问卷中。
- 删表单前确认目标、保留对象；写后核表单已删且底表、字段、记录保留。后续删除不替代创建阶段的数据与提交结果检查。

### 题目管理

| 操作 | 执行 |
|---|---|
| 创建／复用 | 据前置结果确定建、复用、更新；隐藏成员走可见集合。按 `创建请求与支持类型`（`form-questions.md`） 执行并复用返回对象 ID；局部失败走恢复 |
| 更新 | 用更新前的完整配置，仅改目标；按 `全量覆盖协议`（`form-questions.md`） 构造 `+form-questions-update`；属性更新不改变题序，需另调顺序；显隐依赖先把控制题移到受控题前；误改标题则恢复 |

#### 移除题目与底层字段保护

| 意图 | 边界 |
|---|---|
| 删／移题 | 仅移出表单，保留字段、数据 |
| 仅隐藏，保留成员关系 | 改可见列表 |
| 明确删字段、整列、已有数据 | 才同时删除字段和数据 |
| “删掉”指代不明 | 先澄清，不取更破坏的解释 |

#### 调整题目顺序

题目集合定稿、创建和移除完成后，`+form-questions-update` 不改题序；按[题序目标](#题序目标与依赖)把全部题目字段排好，用 `+view-set-visible-fields --view-id <form_id> --json '{"visible_fields":[...]}'` 整体提交一次，见 `可见题目与排序协议`（`form-questions.md`）。只排序不改成员；隐藏／恢复才改成员。提交前用 `+view-get-visible-fields` 取得全量覆盖所需的当前成员与顺序基线；已有完整可信基线则复用。响应缺少最终顺序、后续操作依赖实际顺序、结果未知或用户明确要求核验时再读取。

### 展示与运行配置

#### 填写有效期与抽奖

- 开有效期前确认 Base 时区；未设置时先按目标时区 `设置 Base 时区`（`base.md`），不擅自用其他时区。取值见 `提交设置协议`（`form-settings.md`）。
- 开抽奖前，用户须阅读并明确同意 [《飞书问卷抽奖管理规范》](https://www.feishu.cn/hc/zh-CN/articles/047445276639-%E9%A3%9E%E4%B9%A6%E9%97%AE%E5%8D%B7%E6%8A%BD%E5%A5%96%E7%AE%A1%E7%90%86%E8%A7%84%E8%8C%83)，再按 `抽奖协议`（`form-settings.md`） 开启；创建授权不代替同意。

### 分享范围与可用填写入口

仅查询时读、报分享设置；修改时复用有效状态，只交差异。响应未返回所需分享链接、结果未知或用户明确要求核验时再 `+form-share-get`。

| 入口 | 执行 |
|---|---|
| 链接／扫码／他人／在线提交 | 题目完成后配置分享并复用返回的真实链接，不以“前端获取”代替；真实提交仅在实际执行后报告 |
| 二维码 | 按分享决策核前置，再按 `二维码协议`（`form-share.md`） 取图。未开分享且仅索图、未授权开启时说明前置，由用户决定。仅要链接不下载；要图须展示／附加，不只报路径；失败走恢复 |
| 提交后查询页 | 仅要求查已提交内容时配置；改题／分享／布局不创建。已有复用，没有则按 `首次创建协议`（`form-share.md`） 执行并保存返回的查询页 ID；结果未知时恢复且不重复创建。要求修改提交时另配、验权限；查询页不代表可修改 |

### 表单样例准备

- 需样例时按 Mock 数量，先 `+form-questions-list` 核题型、必填，再生成与真实填写同形的数据；建表单不重置来源、数量要求。
- Mock 满足必填、选项、附件、显隐；内部管理字段不作外部填写题。

### 填写与提交

1. 复用有效详情；仅用户明确要求填写／提交时，配置变化后重跑 `+form-detail`。
2. 按 `填写协议`（`form-fill.md`） 备真实答案、附件，核必填、显隐；公式、查找引用题不传值；签字题只用用户提供的 PNG 签名图片，未提供先索取，不生成或伪造签名。测试数据先满足新底表条件。
3. 目标、范围清楚且授权后执行 `+form-submit`，保存提交返回；结果未知则恢复。

## 结果检查与按需读取

### 按需读取范围

| 触发场景 | 读取范围与判定 |
|---|---|
| 用户明确核验表单、题目或题序 | 分别用 `+form-get`、`+form-questions-list`、`+view-get-visible-fields` 读取点名对象，核对归属、属性、成员与顺序 |
| 用户明确核验展示、提交、通知、结果页、抽奖或分享设置 | 使用对应 Get，只检查点名设置及必须保留项 |
| 移题保字段、删除表单 | 读取题目／表单及必要字段、代表值，确认目标已移除且保留对象未受损 |
| 关联、迁移或派生安全检查 | 读取提交记录、主档、Link 及必要 Formula／Lookup 结果，按授权范围确认映射与保留值 |
| 提交结果未知 | 按`结果不确定时的查询与重试`（`form-fill.md`）确认是否落库，不直接重提 |

### 新底表样例与真实提交条件

## 异常恢复

| 情况 | 恢复 |
|---|---|
| 题目创建未知／部分成功 | 读字段、题目，识别已完成项 |
| 提交 `800004014`／超时／网络错误 | 结果不确定，按 `查询与重试`（`form-fill.md`） 查询底表确认是否落库，不直接重提；参数校验类错误（`800004006`、`800004025`）表示未落库，按报错修正 |
| 标题误变 | 用原题 ID、原标题恢复；全量覆盖时保留其他目标配置。缺原值先核实、不猜，不当优化交付 |
| 二维码失败 | 按 `恢复协议`（`form-share.md`）；开启仍受原授权，成功后展示／附图 |
| 查询页失败 | 保留对象，按 `未知恢复`（`form-share.md`）；未知则报事实，由用户决定，不删除重建／重复创建 |
| 展示配置错误 | 按 `重试协议`（`form-settings.md`）；并发时核原目标，不覆盖他人改动；恢复后检查目标配置 |

### 样式拒绝后的恢复

样式被拒时按 `恢复协议`（`form-questions.md`） 处理：参数／请求错误定向修正并复验；明确的能力拒绝保留缺项并报告未完成。用户明确要求的 Phone、超链接、签字、公式、查找引用题不静默降级；电话、邮箱默认按普通文本收集，金额默认按普通数字收集。已有专用字段未经用户同意不改型，也不新建同义字段绕过；用户同意后交 Field 执行改型，并重验存量值与视图、筛选、公式、Lookup 等依赖。

### 源文件 `scenes/mock-data.md`

# 示例与测试数据

## 开工必读

- **逐表写 5～10 条。** 覆盖本轮每张新业务表：主档、表单底表、收集表、事件表、Workflow 下游表；以后才产数的表也先写 5 条以上。下游受上游状态限制时调整上游分布；空表、指定数量、保留来源从用户要求。
- **逐字段填值。** 群组、附件、超链接、地理位置、条码、签字、公式、查找、系统字段除外。阶段字段（实际完成时间、审核人、审核意见）把状态设为该阶段后再填；“待处理”视图可暂无命中。
- **逐列逐条填人员。** 非必填、多人、后补列也适用。在写记录的同一条 `+record-batch-create` 里给值；后加的人员或关联列按本轮样例集合补写。未指定人员时用当前用户（`lark-cli contact +get-user --jq '.data.user.open_id'`），同行多个人员列可都填当前用户。
- **统一操作时刻。** 已完成、已发生的时间不得晚于该时刻；计划、预约可在未来。状态与日期一致，已逾期的截止日必须在过去。
- **单选、多选只写已有选项。** 先用 `+field-list` 读取；缺少状态／类别时先用 `+field-update` 增加，否则整批报 `not_found`。
- **先定源值再推结果。** 从同行字段推出数量×单价、合格与否、是否通过、等级；身份证号第 7–14 位对应出生日期，第 17 位奇数为男、偶数为女；姓名文本与人员字段同指一人；不手写公式、查找引用。
- **同行及关联一致。** `当前库存 ≥ 安全库存` 不得写“库存不足”，`截止日 > 今天` 不得写“已逾期”；备注写“迟到”的考勤结果不是“正常”，已到货数量不超过订购数量；完成不晚于今天，结束不早于开始。待处理记录填措施、负责人；改变关联主档状态时同步主档。
- **删除验证记录。** 交付前删除名称含“测试”“占位”的记录。

## 任务导航

| 任务 | 流程与交接 |
|---|---|
| 新业务表 | 按 `Table 新表清单`（`table.md`）逐表登记，再执行本页全部流程 |
| 已授权 Mock／测试数据 | 限授权范围执行；普通写入交 Record，不补造既有事实 |
| 写后新增字段，或改变状态、条件、人员／关联来源 | 重判[字段义务](#字段完整性与数据保护)，补应填、保留应空；不得加记录改变指定数量 |
| 表单底表 | 执行[表单场景交接](#表单场景交接)；真实提交须由用户明确列为目标 |
| Workflow 下游表 | 执行`下游样例与实际执行交接`（`workflow.md`）；Mock 写入不冒充 Workflow 实测 |

## 前置检查

- 用 `+field-list` 枚举字段、选项、可写 `user` 字段，确认主档、关联、人员依赖；按 `Record 字段协议`（`record-cell-values.md`）核对边界，不写只读派生字段。
- 表单数据先读 `Form 样例准备`（`form.md`）；Workflow 下游表先定`样例与实际执行路径`（`workflow.md`）。

## 数据决策

### 数据来源与数量

| 目标 | 条件 | 写入目标 |
|---|---|---|
| 空模板 | “空模板／空表／不填示例／数量 0”或仅复制结构 | 每表最终 `record_count=0`；不得插入后删除以验证公式、表单、工作流。缺少运行证据则记录；仅获授权后在测试副本验证 |
| 指定数量 | 给出条数及比例／状态分布 | 严格按指定数和各组换算数写入；用户要求的真实提交、流程实测计入总量，只补差额；不为默认下限或分支覆盖增行 |
| 保留来源 | 要求原样复制、导入或写入真实明细，且未授权虚构 | 按来源和范围对账；不为凑 5 条混入 Mock，不补造未知值 |
| 默认样例 | 本轮新表，无上述限制和真实明细 | 每表不少于 5 条，一般 5～10 条 |

默认目标覆盖所有适用新表，不得只写主表、脚本所列、最初计划表；“正式表保持干净”不构成空表要求。下游 Mock 不得冒充 Workflow 运行。

### 字段完整性与数据保护

| 义务 | 生成要求 |
|---|---|
| 必需源事实、当前状态必填 | 填业务一致的值；业务主体、已分派负责人不因未处理而豁免 |
| 阶段字段 | 到达该阶段后再填实际时间、实际处理人等；状态不得与值矛盾 |
| 系统派生 | 不写；不手填结果冒充系统计算值 |
| 条件未命中的表单题目 | 按真实路径省略；隐藏不要求清空历史答案，不改既有数据 |
| 一般可选字段 | 除群组、附件、超链接、地理位置、条码、签字外仍填合理样例；“非必填”不构成整列留空理由 |

不得仅凭字段名判断整列或只统计非空。撤销职责不触发补值；未知既有事实不得补造。条件要求附件时准备真实有效附件；上传受阻则留缺口，不造值、不降为选填。

不得使用真实身份证号、手机号、邮箱等敏感个人信息；演示用明显虚构的值。

### 人员字段填值

- 逐条填写可写 `user` 字段；应填真实 ID，单／多人、必填／非必填均不豁免。区分业务主体、计划负责人、实际执行人：按分派填计划负责人；实际审批／验收人仅在事件发生后填。
  姓名、人员字段、主档同指一实体；同一 ID 不配多个虚构姓名。查询失败走[人员与业务数据恢复](#人员与业务数据恢复)，不得空值交付。全部填本人不证明多角色隔离已实测。
- 后增可写人员字段时按本轮样例集合补应填、保留应空。默认填值仅限本页样例，不补既有事实；Workflow 接收人执行`职责接收人规则`（`workflow.md`）。

### 业务不变量与分支覆盖

- **时间**：开始≤结束，先行≤后续；到期日来自明确起算日和周期，不用录入／创建时间等相近字段替代；口径不明则新增明确字段或询问用户。
- **状态与时间（双向）**：核对当前、计划、实际日期。完成须有实际完成时间；计划日期已过而未完成时标逾期、延期或写明例外；逾期／过期／超时的日期不得在未来。日期派生的状态，逐条拿记录日期与固定当前日期比较后反推，不先挑状态再配日期。
- **金额与数量**：已付≤应付，未付额与付款状态一致，数量、单价、小计、总额守恒；取消／作废不得冒充履约。“已满／已完成”等数量断言须有达到阈值的关联记录，不能是 0 或远低于阈值。
- **关联**：流水引用的实体须存在于主档；同一实体跨记录复用同一主档，不以重复文本制造隐式关联；关联对端与本行描述同指一事。
- **手填与派生**：状态、等级、标记须与公式、查找、汇总一致；区间先定下限再定上限。备注／摘要中的结算、完成、附件留存须来自源事实；不得删描述代替必需材料。
- **资源**：同一人员、资源的占用不得冲突；生成时按目标集合逐个检查。
- **分支**：覆盖 Formula、View、Dashboard、Workflow、表单必填校验所需的正常、边界、异常分支，不为覆盖制造矛盾。

## 生成与写入

1. 复用既定目标、日期、字段、身份。空模板、保留来源不生成 Mock；指定数量／比例先分组，后续不得改变总量或分布。
3. 先生成源字段，再推导状态、金额、日期；不得独立随机互相约束的字段。
4. 逐表落实目标；普通写入执行 `Record 创建与更新`（`record.md`），值格式执行 `CellValue 协议`（`record-cell-values.md`）；表单、Workflow 走各自交接。
5. 保存批量响应返回的记录 ID 和数量；部分成功、结果未知或用户明确要求核验时进入[结果检查](#结果检查与按需读取)，失败进入[异常恢复](#异常恢复)。

### 表单场景交接

表单底表 Mock 生成前，按 `Form 样例准备`（`form.md`）核对题目、类型、必填、选项、附件、显示条件，按真实路径准备。

## 结果检查与按需读取

### 数量与字段核验

### 人员与业务核验

### 专项结果与阶段交接

### 逐表报告

## 异常恢复

### 人员与业务数据恢复

- 身份查询失败时按实际错误恢复，不得空值交付；人员漏填或后增人员列时补齐受影响 Mock，保留业务应空值。
- 发现矛盾时补源记录或修正手填值；不得改公式迁就数据或只改展示状态掩盖上游错误。结果未知时按[人员与业务核验](#人员与业务核验)定向确认。

### 写入与专项恢复

### 源文件 `scenes/permission.md`

# 权限

## 开工必读

| 原话 | table_rule_map 配置 |
|---|---|
| 某角色“查看／只能看”A 表 | A 表 perm: read_only |
| 某角色“可编辑／维护”A 表 | A 表 perm: edit，保留新增记录、删除记录和视图编辑；原话明确禁止才收窄。原话未提到的表不写入该角色 |
| 某字段“不能改／只读”，其余可编辑 | 表级 edit 保留新增、删除和视图编辑；只在 field_rule 把该字段设为只读 |
| “只有 X 能改”A 表 | X 对 A 表 edit；其他自定义角色对 A 表至多 read_only |
| “各看各的／只看自己负责的” | read_only+记录范围（人员字段=当前访问者），不升 edit |
| “只能看／管本部门的、关联到自己的” | 按 [记录权限与行级条件](#35-记录权限与行级条件) 在该表 record_rule 加记录范围，不开放全表。条件字段用该表的人员字段；表里没有时先建人员字段或查找关联表的人员字段，对它用 contains（不填值即当前访问者） |
| 某角色“管理／可以管理”A 表 | A 表 perm: manage |
| “敏感 X 按角色控制可见” | 未指定可见者时按职责定并说明；至少落一种角色差异：按敏感标记设记录范围，或敏感字段在 field_perm_mode: specify 下对无权角色设 no_perm |
| 权限精确到列 | 配 field_rule；未点列则选敏感列（证件号、电话、金额），对非主责角色设只读或 no_perm，答复写明限制了哪些列 |
| 某角色需填写 A 表表单 | 不因此给 A 表 edit 或 add |
| 某角色“只能填／只能录入”A 表（直接在表里录入） | A 表 edit，record_operations 只留 add（不给删除），业务字段设 create（只能在新增时填，不能改已有记录），写法见 [3.6.1](#361-新增记录--部分字段可持续编辑) |
| 原话列出 N 类人员 | 每类各建一个自定义角色；不合并、不增造，缺一即未完成 |
| “所有人／大家都能看”A 表 | 每个自定义角色对 A 至少 read_only；Editor／Reader 保持默认并说明 |

提交前按目标与现状检查两个方向：不写原话没有的表或高于原话的能力；edit 表若原话没有禁止，保留默认 record_operations 和 allow_edit。敏感隔离或用户明确要求时按下文核验。

顺序：+base-get 查 is_advanced → 必要时 +advperm-enable → +role-create／+role-update。

- 只有用户点名要把具体人员加入某角色时才用 +role-member-add。搭建系统或只要求建角色、分权限时只建角色，不加人。不把当前用户加进自定义角色：当前用户是 Base Owner，平台拒绝改 Owner 权限，返回 MsgCannotSpread。任何成员返回 MsgCannotSpread 都不重试、不换写法反复加，在答复里说明未加入的人员。
- 角色命令只有 --json，没有 --name；返回的 data.data 是字符串化 JSON。
- 角色 JSON 里的表名、看板名、字段名都用 list 命令返回的真实名字（表不用 table_id）；每张表给完整四件套；perm 只用协议枚举；角色名不能与已有角色重复，否则报 API error [1]。
- 完整序列见 `从零建角色`（`permission-role-commands.md`），记录和字段 JSON 见 `角色配置协议`（`permission-role-config.md`）。

## 任务导航

## 前置检查

### 目标、状态与依赖

- 按 `Base 定位`（`base.md`） 取可信 base_token 及真实角色／成员／表／字段／视图／仪表盘／类型／选项。更新前 +role-get 完整配置，保留未涉及项／原值。
- Base 快照只含本次可信读取及前序已确认对象。规划新建的对象先创建并记录返回的真实对象信息；依赖被本轮改动后更新快照，不把计划名当事实。
首次调用任一角色命令（+role-list、+role-get、+role-create、+role-update、+role-delete）前，按顺序执行：

1. 执行 lark-cli base +base-get --base-token <base_token>，读 data.base.is_advanced。
2. is_advanced=false 时：只读请求只报告该状态；获得高级权限配置授权后才 +advperm-enable。查看设置或成员的请求不算开启授权；写入请求未获开启授权时，停止并说明必须先开启高级权限。
3. 仅 is_advanced=true 或 +advperm-enable 成功后调用角色命令；后续复用该状态。

不得用不受支持的 +advperm-get 探测。高级权限关闭时 +role-list 也可能返回空列表，不能据此推断状态。

### 授权范围与身份边界

- 仅明确要求高级权限／角色配置，或同句有可解析主体+能力+资源时启动；普通协作者／文档分享、Workflow“只要……就……”、普通字段／表单／视图中的“只／仅／所有”不触发。
- 数据敏感或要求按职责限制可见／改／删时才启用配角色；先确认目标、影响和 [角色处理](#角色处理)。全角色读取不授权改未点名系统角色；既有路径破坏隔离则 blocked，不越权收窄。
- 权限配置／成员分配／分享授权独立；未点名人员／用户 ID 不分配成员。高级角色配置／自定义角色成员要求已启用且调用者为 Base 管理员；系统角色协作者走 Drive，不要求两者。
- 所选网关和后端须提供对应路由；多次调用保持主机、环境、应用和身份一致。用读取命令查状态和诊断问题；--dry-run 只预览请求，不能证明部署、权限或写入完成。
- +role-create／+role-delete 仅适用自定义角色；Editor／Reader 等系统角色可在支持范围调整，不可删。
- 更新按 `角色更新合并协议`（`permission-role-commands.md`） 提交；嵌套规则必填条件见 `TableRule 契约`（`permission-role-config.md`）。
- +advperm-disable 使现有自定义角色失效；--yes 前确认 Base／意图。+role-member-remove --yes 撤销该角色带来的访问；先确认角色／成员。
- 访问申请使用申请人身份；不先调管理员角色读取，不换管理员代提。

## 权限决策

确定权限意图后转成 AdvPermBaseRoleConfig，不得用默认值覆盖目标。

### 权限账本、角色与默认值

| 允许主体 | 排除主体 | 资源 | 能力 | 目标状态 | 保留状态 |
|---|---|---|---|---|---|

- 资源：Base、表、字段、记录范围、视图、Dashboard。能力至少拆成阅读、编辑已有值、仅新增时填写、新增／删除记录、复制、下载、视图／表结构管理；“可编辑”不代替其他能力。
- “只让／仅让／只有／仅限 + 角色、人群或可回指人称 + 权限动作”先记角色轴排他和排除主体；字段、记录条件只定范围。角色、表、字段、记录轴同时命中时全部处理。
- 有排他语义时，写后枚举系统角色和全部自定义角色；只读取或只创建被允许角色不能证明隔离成立。
- “本人／本部门／关联到自己”须有真实关系、受支持字段，不等于本人创建；无法表达则报缺口，不用非等价条件缩／扩范围。

### 角色处理

| 类型 | 规则 |
|---|---|
| Owner、Admin、Editor、Reader | 保持平台默认，不改、不收窄、不声称已限制；只有原话点名平台角色才按字面处理，并按 `上限`（`permission-role-config.md`） 校验 |
| 平台生成“普通用户” | +advperm-enable 生成的 custom_role 默认全表可编辑、可复制下载；必须 +role-delete，再按题面从 no_perm 逐个 +role-create。平台未生成时，不自建“普通用户”或兜底角色 |
| 业务角色 | 按题面角色词建；职责／范围不同不合并；排他约束其他自定义角色；启用高级权限后处理平台生成的“普通用户” |

**基线**：新建还是更新，按目标角色本身是否已存在判断，不按是否执行了 +advperm-enable。

- 新建角色从 no_perm 起，只开放明确要求的权限及其平台默认附带能力，不因猜测或常见做法扩展。no_perm 起点不意味着授予 edit 后还要逐项关闭新增、删除和视图管理。
- 更新角色只改本轮约束命中的能力，未涉及项保持现状，不用新建默认值覆盖旧配置。
- 最小权限只约束可访问的表、字段和记录范围；已授权“可以改 A 表”时，编辑权限整体授予，不拆碎其内部操作。
- 某角色对一张表只有读方向动作（看、各看各的、只能看自己的、不能改但可以看）时，该表为 read_only，用 record_rule 收窄；不按业务职责推测升为 edit。
- 字段必须映射真实 +field-list；无法唯一映射时只处理已确认项并澄清，不放宽为 all_edit。角色权限配置本身就是交付物；是否分配成员按授权范围单独判断。

#### 表级 edit 默认能力

| 能力 | 默认 | 关闭条件 |
|---|---|---|
| record_operations.add | 包含 | 明确禁新增，或“只能修改” |
| record_operations.delete | 包含 | 明确禁删除，或“只能新增／只能修改” |
| view_rule.allow_edit | true | 明确禁新增／修改／删除视图 |

用户提出以下任一要求，视为对权限粒度有要求：限定记录范围或字段的可见／可编辑范围；“只能新增”“只能修改”“仅可录入”；直接禁止记录操作或视图操作；“防舞弊”“精细化管控权限”等风控要求。此时只在被点名的维度收窄：字段要求只写 field_rule，行要求只写记录范围，其余默认能力不变。

- 先总括“不能修改数据／只读”，后文又对某表给出编辑例外：例外表按 edit 默认能力处理。
- “只能编辑满足条件的记录”：约束编辑哪些记录，不是删除禁令。
- “某字段只读／不可见”：约束字段范围。

#### 默认关闭项

1. 新建角色：默认携带 base_rule_map，按下表取值。
2. 更新角色且未涉及 Base 级权限：省略 base_rule_map，不写 false 撤销已有复制或下载权限。
3. 更新并明确修改 Base 级权限：先 +role-get 回读，只改用户要求的项。原有 true 保留不算新授权；用户未要求时不把 false 改为 true；明确禁止的项改为 false，其余保持。

| 能力 | 默认 | 开启条件 |
|---|---|---|
| 未提表访问 | no_perm | 明确提表 |
| 仪表盘 | 不配置 | 明确提仪表盘 |
| base_rule_map.copy | false | 明确允许复制 |
| base_rule_map.download | false | 明确允许下载／打印／副本 |

### 实体映射与范围（§1–§2）

2. 去后缀“表／明细表／记录表／情况表／登记表／统计表／汇总表／明细／清单／列表／信息表／数据表／台账”后，A 与 B 或 B 去后缀形相同即同一实体；字段／视图／仪表盘同理，字段还可去“字段／信息／内容”；多命中跳过。
3. 规划项先创建并把返回的真实对象信息写入快照；未完成按依赖处理。仅快照和“本轮将新建”都无近似项时跳过，不写授权／字段／视图／行条件，不虚构。请求用映射后真实表／字段／视图／仪表盘／选项名，不简化、翻译、缩写、修饰，保留空格。
4. 仅“显式点名+属于当前角色+有授权／修改语义”的明确表／仪表盘或唯一指代（当前表／这张表）入选；不按常识、职责、相似名、他角色历史扩展。当前角色未提的兄弟／关联／既有表、字段、视图、仪表盘不出现；不补全／对齐／默认开放，语义路径不明则不写。

#### 字面清单、主题词、范围词

- “管理／维护／处理／负责+A、B、C”等字面清单=§1 映射结果；枚举具体表名（含“等”）仍守清单，不按主题／上下游／关联／互补名／他角色扩展；先映射再收束。
- 仅“管理／维护／处理／负责／对所有+主题词 X”时扫描全部表：含 X 或经后缀／近义映射锚定 X 者全纳入；X 在中尾、复合名、分析／统计／汇总／派生表也纳入；只展开表轴，字段／视图／行条件仍收束。
- 未列字段的范围词（基本信息／反馈内容／评分／状态／明细／备注／说明／薪酬／福利／收入／绩效／考核／资金／财务／金额等）：绑表只查该表，否则查该角色按清单／主题获访问的所有表；逐表只匹配该词，无命中跳过。只纳入同语义层级、直接承载描述的原始采集字段；公式／查找引用／汇总等计算／统计／聚合派生字段归其余；SingleLink／DuplexLink 是原始可录入字段。
- “这张表／这表／该表／此表／它／这”指同角色段落此前最近字面表名，不扩散到他表、范围词、关联表、主题词。表／字段轴先精确匹配，命中即停；否则从概括词抽关键词，对全部表名＋字段名逐个做 包含(token) 子串／正则；命中必纳入，但仍守轴收束／派生排除。

#### 全集与视图

| 原话 | 范围 |
|---|---|
| 所有／全部／每一张数据表 | 快照全部表逐张写，不按业务过滤；仪表盘不动 |
| 所有／全部／全量数据 | 全部表+全部仪表盘；查看／阅读→只读／可见 |
| 所有内容／信息 | 有看板／仪表盘语境→所有数据；否则→所有数据表 |
| 所有／全部+主题 X+数据／内容 | X 同根表+名称 包含(X) 的全部仪表盘；按阅读授权 |
| 其他／其余表保持／设为只读／可查看 | 本轮未处理表逐张 read_only；不得漏／写无权限 |

无表轴全集词时，不得写“所有表／全部数据表／每张表／逐表／所有已授权表／已有权限表／已访问表”或枚举未点名既有表。仅“所有／全部视图”时只绑最近点名表；“只能看默认视图”先映射真实视图，写仅该视图可见、其余隐藏，不得写所有视图可见；视图管理另判。

### 权限维度与默认策略（§3）

| 方向 | 触发词／规则 |
|---|---|
| 正向 | 能／可以／可／具有／拥有／允许／保留／仍可／仍然／继续／保持／维持／沿用／不变；只影响点名实体，保持=维持现状，“保留 X”≠“只保留 X” |
| 否定 | 不能／不可／不允许／禁止／看不到及“X 不可见／不可阅读”等谓语；只影响点名实体 |
| 排他 | 只能／仅可／仅能／只允许／只保留／仅保留／仅显示；其余项按新建／更新分支 |
| 覆盖／反向 | 改为／设为按字面等级；撤销／去掉／解除／取消／放开按 §5 反向规则 |

#### 3.1–3.4 角色、基础操作、表与字段

- 无显式角色名时取角色主体；不得用权限用途／任务动作合成“对象+管理员／审核员”。允许／禁止复制内容、创建副本、导出下载、打印时只列字面操作，保留否定。

| 表目标 | 等级 |
|---|---|
| 看、查看、各看各的、阅读、浏览、访问、查阅、查询内容／记录 | 仅可阅读 |
| 编辑、修改、维护内容／记录 | 可编辑 |
| 明确管理表／字段结构、表配置、权限配置、整表结构 | 可管理 |

- “访问／进入／接触／能看到”默认只读；视图／选项管理、记录增删、基础操作、仪表盘不能单独定可管理。查看／阅读／浏览／访问／查阅／录入／填写／登记／打分／评分／编辑／修改／上报／提交／更新等动作直接定级。
- 职责动词单独作用于表内容：“管理 X”→可管理；“维护／处理／负责 X”→可编辑；同句有具体动作则按动作。阅读表／字段结构、视图／权限配置等元数据→可管理；管理带行条件的记录→可编辑+条件。同表全是阅读→只读；“不能删／改／编辑／更新／新增数据”只强化只读，不反推编辑／另写禁止。

| 原话 | 目标 |
|---|---|
| X、Y 可编辑，其余只读 | X、Y edit；其余 read |
| 所有字段只读 | all_read |
| 仅 X 不可见，其余可编辑 | X no_perm；其余 edit |
| 仅 X、Y 可见，其余可编辑 | X、Y read；其余 edit |
| X 编辑、Y 只读、其余不可见 | X edit；Y read；其余 no_perm |
| 仅编辑／阅读 X，无表级和其余语义 | 只写 X edit／read |
| 所有字段可新增／仅新增时填 | 所有字段 create |
| X 可新增，其余只读 | X create；其余 read |

#### 3.5 记录权限与行级条件

- 新增／删除按 edit 默认；只给编辑范围时阅读范围与之相同，不扩大。结构见 `RecordRule`（`permission-role-config.md`） 和 `同步表限制`（`permission-role-config.md`）。
- 先核对 `可筛选类型和条件`（`permission-role-config.md`）。优先原文同名且类型可用字段；无／不支持才按 §1 换成可验证、严格等价的受支持字段；不能任换人员／创建人、用近似名或跳过行条件配宽表级；无法等价则报隔离未完成。
- “自己／本人／我”先定关系；“属于自己”≠“由自己创建”：自己创建→创建人；自己提交／录入→实际承载该身份的字段，缺失也不换创建人；指派／负责→被指派人／负责人；本部门／关联→组织／关联关系。点名人员字段按实际关系，不把发起人当负责人；裸“自己的记录”复用已确认归属，否则澄清，不猜。
- 当前成员绑定见 `匹配协议`（`permission-role-config.md`）。Link 不可直接过滤；替换前核验结果类型、保存后条件有效、数据关系；无等价表达则未完成。验证“他人创建但归属本人”可见、“本人创建但归属他人”不可见；无代表记录／身份则保留静态边界；表级不能代替本人范围。
- 字段 = 选项A 的选项须来自该字段 optionList，按 §1 映射，不跨字段借值。

##### 3.5.5 数值边界与百分比还原

| 原文 | 条件 |
|---|---|
| 以下／不到／低于／不足／之前／以前 | 小于 N |
| 不超过／不大于／不多于／最多 | 小于等于 N |
| 以上／超过／高于／之后／以后 | 大于 N |
| 不少于／至少／不低于／达到 N 及以上 | 大于等于 N |

#### 3.6 视图权限与表内操作

- 仅明示才写：禁新增／删除记录，禁管理／新增／修改／删除视图，禁管理选项 X，禁下载附件 Y。视图限制须有“视图”宾语；选项／视图管理、记录增删不等于表级管理；各项只写承载表。
- “禁下载附件 X”只限下载；“禁新增／编辑／修改附件（内容／字段）”按字段编辑禁止，不写禁新增／编辑附件。
- 单／多选字段的加／新增／增删／管理／维护／编辑选项，或只许新增／只能加／仅可维护选项，唯一写法是 允许管理选项 {字段名}；不拆成增改删，不跨表，不抬高表级。只有明示才配置；空列表与省略的含义见 `协议`（`permission-role-config.md`）。
- 提具体视图：all_visible=false，清单只含明示可见视图，其余隐藏；未提：all_visible=true。edit 按默认管理视图，read_only 不可管理。按 `ViewRule`（`permission-role-config.md`） 填完整结构，校验名称／非空。

##### 3.6.1 新增记录 + 部分字段可持续编辑

3. 点名可修改字段=edit；其余可录入业务字段=create。
4. 按字段类型／同步表限制排除物理不可写的系统／派生字段。
5. 先映射真实 +field-list；不唯一则澄清，只处理已确认项，不放宽整表或 all_edit。

#### 3.7 仪表盘

### 新建角色分支（§4）

4.2 字段正向授权（降一档）：具体字段带“仅／只／仅能／只能／仅可／只可”，或字段等级低于表级时，先定目标等级 L：阅读为 read，编辑／管理／维护／配置字段为 edit。表级=L，目标字段=L，其余字段降一档（edit→read，read→no_perm）；同等级也写三层。无排他词但有动作动词 + 具体字段／范围词时同样写三层，如 X、Y 可编辑、Z 不可修改→表 edit，X、Y edit，Z 和其余 read。范围词无任何字段命中时只写表级。

4.3 正向后紧邻“其他／其余／别的／剩下的+范围词／类指+不能看／不可见／看不到／不能编辑”，且指同表其余字段时，合并进既有“其余字段”，不触发黑名单／扩散他表；若指另一表／新点名独立字段则走 4.4。

4.4 黑名单：其他具体字段禁止仅收窄目标，不反推／改变表级、其余字段；无正向授权仍 no_perm，不为表达禁止扩权。

| 禁止 | 目标字段 |
|---|---|
| 阅读／可见 | no_perm |
| 编辑／修改／更新／管理／维护字段 | 最高 read；原 no_perm 保持 |

仍写表级／目标／其余三层；有正向授权不得以整表只读／无权限代局部禁止。未绑单表的范围词 deny：承载表=该角色按清单／主题获访问的全部表；逐表只展开原始字段并写三层，表级／其余（含派生）沿用正向等级；无命中仅留表级；不得整表禁用／漏表。

| 需求 | 模板 |
|---|---|
| 部分可编辑，其余明确可看 | 可编辑, 仅可编辑{条件}的记录, 其余记录仅可查看 |
| 部分可编辑，其余隐藏 | 可编辑, 仅可编辑{条件}的记录 |
| 部分编辑、部分查看、其余隐藏 | 可编辑, 仅可编辑{A}的记录, 可查看{B}的记录 |
| 部分查看、其余隐藏 | 仅可阅读, 仅可查看{条件}的记录 |
| 全部编辑／查看 | 可编辑／仅可阅读，不写记录子句 |

仅本角色、本表出现“其他／其余／别的／剩下的记录+只能查看／只能看／仅可查看／仅可阅读／保持可见／还能看”，或“可见全表／全表可见／全部记录可见／能看到全部记录／能看所有记录”时开放其余可读。短语只绑最近一组角色+表+条件、用一次、不跨角色表；否则隐藏。只读范围即使带编辑否定也用部分查看，不抬编辑。

### 更新角色分支（§5）

#### 输出骨架与三层裁定

- 字段／记录／视图／记录增删／视图或选项管理／附件下载均写承载表块；仅原文明示“其他／其余／所有表”才枚举他表；仅有已满足的冗余禁止时不生成表块。
- 先判纯阅读（见下文“表级正向、查看与反向”）。其余需要写入的非冗余子权限变更（含字段隐藏等负向限制），若当前表级为可管理，表块必须以“表权限改为可编辑”开头。
- 每个“角色 + 表”分别读快照生成表块；“所有角色／两个岗位都”等对称措辞不代表当前权限相同，不套同一模板。
- 字段子句依次定①目标、②其余、③表级。X 快照低于表级则取快照，否则 X 当前=表级。仪表盘／基础操作无承载表，按 §3.7／§3.1–3.4。

语序：字段作主题“X 只能看不能改”=负向不能编辑 X，其余不排他隐藏；字段作宾语“只能查看 X”=排他，X=read、其余=no_perm。两类句式的表级都先按纯阅读用 read_only；只有同一角色、同一对象仍有明确有效的编辑要求时，才用编辑承载。第二类句式无论末尾是否带“不能编辑／不能改”，都按纯阅读。

① 目标：正向／排他看→read；编辑→edit；负向不能看→no_perm；不能编辑→最高 read（原 no_perm/read 保持）；改为／设为→字面等级。先判纯阅读；正向且当前≥目标则不写／不进②③；保留不等于排他。

1. 非冗余正向／覆盖／未满足负向：仅改 X，其余逐字段保留；源表 no_perm 时即使表升 edit 也不开其余。
2. 已满足负向：X／其余／表级保持；他授权另算，不从禁止扩权。
3. 排他：其余<X，已更低者保持；只能看 X→其余 no_perm；只能编辑 X→其余最高 read。
5. 白名单+独立黑名单：前者按①，后者只降点名字段，名单外按 1／2；启用字段自定义须显式写其余字段档位。

③ 表级：先判纯阅读；纯禁止／视图操作不因无编辑要求降 read；冗余禁止保持；非冗余子权限承载下限=①②最高级，manage 封顶 edit。

| 当前表级 | 目标 |
|---|---|
| 可管理 | 降可编辑以配子权限，不再更低 |
| 可编辑 | 保持；仅“只能查看 X”且有整表不能编辑信号时降只读 |
| 只读／无权限 | 升至承载下限 |

#### 表级正向、查看与反向

- 查看整表且无编辑动作→只读，可叠字段／视图／记录阅读限制；查看记录／字段且无编辑要求也只读；“在 X 表中”只定位。查看整表且同句编辑字段／选项→不压只读：源 edit/manage 保留，源无权限／只读升 edit，字段走三层。
- 表 edit 只给编辑记录条件时，阅读范围=编辑条件，不补“其余记录可看”；仅本角色本表明示才补，且只绑最近一组、用一次、不跨角色表。
- 反向按字面写入表块并查表级跃迁：撤销字段 X 不可见→X 改可编辑（或原文目标）；解除禁下载附件 Y→允许下载；去掉行条件→移除行条件。

### 冲突、排他、敏感与隔离（§6）

1. 表／字段／记录／视图／选项／基础操作／仪表盘分维度写，禁止不跨维度。
2. 正向访问+子维度收束：先写新建 仅可阅读／可编辑 或更新 表权限改为…；不写“保持原表级”／省略表级；旧高权限仅作冲突判断。
3. 字段≤表级：表只读／无权限则降字段／删子句；确需字段编辑且表有编辑／管理目标则升表至字段最高（manage 封顶 edit）。升表仅承载字段，不开记录增删／视图／选项；不确定则收窄。
4. 排他仅收窄目标资源／能力：“只让 X 新增”仅移除他角色 add，不删字段编辑；“只有 X 看全部数据”给 X 全表+仪表盘，并收窄其他自定义角色同范围。

按密级／是否敏感标记隔离：白名单保留；每个非白名单自定义角色在同表设 record_rule、other_record_all_read=false、按标记过滤的 read_filter_rule_group 并回读；不得仅改一个角色／白名单或将记录过滤写成字段权限。

## 执行与提交

#### 查询状态与角色

#### 开启或关闭高级权限

#### 创建、更新或删除角色

#### 自定义角色成员

按 `成员协议`（`permission-role-members.md`） 查身份、类型和权限；+role-list 取角色 ID，确认 role_type=custom_role；系统角色走下一节，不建自定义替代。

- 按 `写入结果`（`permission-role-members.md`） 查失败成员 result_code；部分成功、结果未知、敏感隔离核验或用户明确要求时再列成员，修因后仅重试未解决者，其他成员可能已生效。
- 移除不撤销全部 Drive/CCM 访问；他角色／分享仍可授权。敏感隔离或用户明确要求时才以受影响身份核验。数量、组合 ID 和去重见 `参数`（`permission-role-members.md`），分页见 `返回`（`permission-role-members.md`）。

#### 系统角色协作者

- 先读授权并保留无关访问；未明确降级不得将 full_access 改 edit／view；移除前确认。结果未知、敏感隔离核验或用户明确要求时再读。
- 需要核验时按 ID／类型／权限／Wiki 范围核对 data.items；移除成功不证明原授权存在。
- Drive 列表≠Web 系统角色精确成员清单；自定义角色匹配／继承／群组／分享开关均影响关系。不得以空 +role-member-list 报系统角色无人，或以 Drive 写成功报 Base 访问生效。
- 精确 Web 关系／实际访问仅在敏感隔离或用户明确要求且有可用身份时核验，否则说明未验；改分享授权／自定义角色成员须有独立意图。

#### 系统角色分享授权

只查用 `+advperm-share-get`；现状影响决策或临时测试需要恢复时先读，再修改。结果未知、安全核验或用户明确要求时再读。见 `协议`（`permission-role-share.md`）。

#### 提交访问申请

以申请人用户身份提交，不先管理员读取／代提；按 `结果`（`permission-access-request.md`） 判状态；管理员处理后权限才变；超时先查申请／通知再重试。

### 配置生成与提交

#### field_perms 构造 SOP

| 步骤 | 动作 |
|---|---|
| 1 定目标 | 用真实全量字段：新建按默认值／§4；更新按逐字段现状／本轮约束。保留新建其余降档、更新未涉及项、排他／否定结果；不靠模糊“继承”，不因表 edit 把全字段重设 edit |
| 2 枚举 | 每个真实字段映射 no_perm／read／create／edit；§3.6.1 未点持续编辑的可写业务字段=create |
| 3 物理限制 | 按 `限制`（`permission-role-config.md`）；不可写字段的可见目标降 read，不可见仍 no_perm |
| 4 筛选字段 | 表 edit 且字段目标 edit 时保持，除非明确降级；作为筛选不强制 read 或 edit |
| 5 筛选依赖 | 按 `最低权限`（`permission-role-config.md`） 校验；与明确不可见冲突则保留未完成，不静默扩权 |

field_perm_mode：整体“所有／全字段”且不管选项→all_edit／all_read；字段有差异或要求选项增删改→specify；仅系统字段物理降级不触发 specify。“仅／只能／部分”沿用已定范围，不重推；再按 `字段协议`（`permission-role-config.md`） 校验枚举／附加操作。

#### 提交前检查与更新协议

1. 核对输入、必填结构、枚举、技术限制；请求逐项对应目标／保留范围。
2. 更新复用有效完整配置，只改目标表 TableRule，按完整单表协议提交；完整结构不授权重置未涉及字段／记录／视图。

## 按需核验

### 角色配置与全角色安全核验

仅原话有“只有／仅限”、互相不可见、保密、隐私或安全等敏感／排他要求时执行。先 +base-get；授权准确且读／写范围分别成立，“看”只授阅读；未授权自定义角色不得访问／增删／复制／下载敏感数据。启用后无“普通用户”、题面角色齐全；新角色无关表 no_perm；完全未提表权限则保持默认。

1. +role-list 枚举全部系统／自定义角色；逐个 +role-get 完整配置。
2. 逐账本核对 perm、record_operations、field_perm_mode、相关 field_perms、record_rule、copy、download；行／字段限制分开核对；空 record_rule／全继承不证隔离。
3. 用已有结构／记录各核一个允许／排除范围；沿关联／反向关联／投影／下游承载查有效性／绕过；无代表记录保留静态边界，不造业务数据。
4. 任一即未完成：允许主体缺目标能力；排除主体仍有禁能；新角色仅许部分字段修改但读取结果为 all_edit；只获“看”但 perm != read_only。
5. 只修获授权且违规的角色／能力，再完整 +role-list／逐角色 +role-get 一次；角色总数须等于按 role_id 去重的成功读取数。后续扩权／删角色／+advperm-disable 不替代本次核验。

## 异常恢复

| 状态 | 恢复 |
|---|---|
| 参数／JSON／枚举失败 | 按 `角色命令`（`permission-role-commands.md`）、`配置协议`（`permission-role-config.md`） 或操作 Reference 定向修正 |
| HTTP 404、非 JSON、环境／身份不匹配 | 核对路由／主机／环境／应用／身份／错误；不据此判状态／写成功 |
| 超时／结果未知 | 先读状态；复用完成项，不重放整批；访问申请先查申请／通知 |
| 成员部分成功 | 查成功／失败者，仅处理未完成项并回读 |
| 写入后安全核验不符 | 只修获授权失败项并复验；系统角色路径不可收窄则 blocked |
| 能力／权限限制 | 报未完成项／缺失证据；不扩范围／换身份绕过 |

### 源文件 `scenes/query.md`

# 查询与计算

## 任务导航与计算模式

| 任务 | 路径与边界 |
|---|---|
| 普通结构、记录查询 | 表与字段读对应模块；已知记录、原始记录筛选、排序、Top/Bottom N 交 `Record`（`record.md`），不用 SQL |
| 独立分析问答 | 接收 Analyze-data 的问题与口径，走 Context → SQL → 查询结果检查（计数、求和、均值、分组、聚合 TopN、趋势、对比、多表）；简单或数据少不是改用 DSL 或本地计算的理由 |
| 对象搭建、维护、写后辅助计算 | 原对象流程内按能力选 DSL、SQL 或允许的程序计算，不必先让 SQL 失败；已有图表按 Dashboard 实际配置和结果判断 |
| 混合任务 | 两类路径分别执行，共享指标一致；查询不授权写入或新建字段、表、View、Dashboard，不代替对象写操作 |

## 前置检查与结构准备

- 接收问题、范围、粒度、指标及实体键、分母、权重、精度；定义不足补业务依据，不靠换工具或回退解歧义；一次性分析默认只读。
- 按 `Base 定位`（`base.md`） 确认可信 Base 与身份；权限被拒处理授权，不换身份、工具或回退绕过。用户限定 SQL-only 等工具时覆盖取数、补查、关系/名称回查（用 SQL 补可读字段，不用 Record）、精度复算，做不到报告限制。
- 独立分析先读结构定相关表，再取或复用覆盖它们及关联表的 Context；表、字段、键以真实结构为准，样例不代表完整值域。缺字段或截断按 `补全协议`（`query-sql.md`） 分批定向补，不用近义字段、不漏表。
- 构造 DSL 前必须取得目标表真实 `+field-list` 核对字段名、类型、计算来源；同身份同表、结构未变的完整结果可复用。
- 指定 View 时读其实际范围与过滤并等价表达；未指定不依赖既有视图，除非已核实其 filter/sort/projection 符合问题；无法等价报告限制，不拿全表冒充。

## 共同查询约束

1. 字段绑定真实来源，投影含输出及解释、关联、回查用的键；别名只标结果列，不把近义字段改名冒充。见 `SQL 字段来源`（`query-sql.md`）、`Record 行矩阵`（`record-read.md`）。
2. 筛选、排序、聚合、限制能云端表达就下推；原始记录 TopN 先对完整范围筛选排序再限制；默认页、本地 jq、自然语言预览不证明全局结论；本地计算仅限 [受控回退](#精度与受控回退)。
3. 要全量就覆盖完整范围，只要样例或 TopN 时写明边界；Context 样例、有限维度行、`has_more=true`、截断结果都非全量。Record 的筛选、排序、JSON/NDJSON 解析与分页按 `读取与完整分页`（`record.md`）；普通日期条件用 `tuple 协议`（`shared-filter-tuple.md`），不混用 SQL 或 DSL 运算符。
4. 指标、日期、范围、空值、分母、权重沿用调用方口径及 `共享统计规则`（`shared-statistics-rules.md`）；修语法、补精度、回退、复算都不静默剔异常、改样本或总体、漏候选、换指标或公式含义。
5. 数值来自确定性查询或程序，输入、公式、单位、分母/权重、精度、舍入可复核，不手工数行、累加、估算。只算所需结果，同范围、兼容粒度的指标与检查合并或复用；`SELECT *` 只用于需全部可见字段的探索；缺必需证据才定向补查，不固定追加 DSL 或重算。
6. Dashboard 视图组件记录默认继承视图配置，覆盖 filter/sort/projection 前读 `视图组件协议`（`dashboard-view.md`），不因最小投影丢掉用户要的展示。
7. 按所选命令的 Reference 解析：SQL 读命名结果列，DSL 读 alias 的 CellValue，Record 按真实字段映射。DSL 日期窗口、分段计数、恢复未舍入均值按 `日期分段与均值核验`（`query-dsl.md`） 查边界与有效数值范围；诊断不扩大取数授权。
8. 操作涉及或可能涉及全表或完整筛选范围内的所有原始记录时，先取得该范围的行数：有明确筛选则统计筛选后的记录数，否则统计全表。使用后端计数或复用有效的同口径计数，不先拉明细数行；规模计数属于操作前辅助查询，可与目标统计合并获取，计数失败不能当成小表。
9. 原始记录数超过 **1000 行**时，不得拉全表到模型或本地逐行判断；使用后端统计，或带完整业务筛选条件的查询，将取回判断的原始记录控制在 **1000 行以内**。不能仅用 `LIMIT` 截断或分页拼回全表绕过，也不能遗漏用户要求处理的数据；无法完整处理时说明限制。此边界约束原始明细取数，**不约束后端聚合结果的行数与分页**；后者沿用对应查询协议。行数不超过阈值仍按既有选路处理，不自动授权本地计算。

## 实体粒度与多表连接

- 每个指标确认事实粒度、唯一业务键、连接基数，连接用元数据声明的关联记录 ID 或已验证业务键（同一标识体系），字段名含 ID/编号 不证明可连接。
- 只有名称时核验名称与实体一一对应，查未匹配和关联放大（事实侧同名多条可属同一实体）；无法消歧报告限制，不合并不同实体。
- 分组、去重、窗口分区按实体键，名称只展示（明确按名称或类别统计除外）；记录键不一定是实体键，名称加评级、地区也不默认唯一；实体 TopN 先按实体键聚合再排序，不合并同名实体后再补编号。
- 不同粒度先各自聚合到共同粒度或按明确的归属/分摊规则；粗粒度金额不随明细行重复求和，`SUM(DISTINCT 金额)` 不等于按事实键去重。证据不足查重复键、未匹配、连接前后对账；总额守恒不代替粒度核验。

<a id="受控回退与对象辅助计算"></a>

## 精度与受控回退

独立分析正常用 SQL。只有能力明确不可用，或按 [有界恢复](#返回证据与有界恢复) 修正、重试后仍失败，才先说明原因再转 DSL 或其他受控计算；精度复算按下表独立触发。对象辅助计算不必先让 SQL 失败。两类都优先用同口径的云端计算，回退期间不因“复杂”跳回已失败的 SQL。

| 原因 | 判定 |
|---|---|
| 精确十进制或已证实的精度问题 | 用户或可信业务规则要求精确十进制、十进制舍入、精确对账，或有证据表明浮点误差可能改变交付值、阈值、排名；不必先报错、返回 null 或试 DSL 聚合 |
| 云端不能表达 | 允许的云端路径表达不了按 key 保留最新/最高记录、跨表存在性等复合计算 |
| 字段聚合不兼容 | 按 `null measure 诊断`（`query-dsl.md`） 确认类型限制，且等价底层数值的云端计算也不行 |

数据少、SQL 复杂、指标是金额、只展示两位小数都不是导出原始记录的理由。200 行是本地处理的默认选路参考，超过先评估云端能力，满足上述条件且能完整、可复核处理时不禁止；Record 单页上限不是任务总量上限。

- 从原始十进制输入按 `精确计算方法`（`shared-statistics-rules.md`） 计算；浮点聚合值转 Decimal、加 epsilon、改容差都不能恢复精度。
- 统计已有公式字段读其原始值，不重算公式、不换指标；原始返回已丢精度就说明限制。
- SQL-only 无法满足精度时报告限制，不用 Record 绕过；取不到完整范围时不声称精确的全局结果。
- 回退后优先用 DSL 下推可表达的过滤、分组、计数、聚合、排序。类型不兼容按其 Reference 诊断；只有语义等价才用底层 number 字段替代计算表达式，不把用户指定指标换成近似字段。

## 查询结果检查

| 检查项 | 通过条件 |
|---|---|
| 执行与覆盖 | 调用与解析成功，分页结束、无未处理截断，条件覆盖原问题；`truncated=false` 不证明范围完整 |
| 来源与实体 | 输出值可追溯到真实表、字段和表达式，最小投影仍含必要键；分组或分区键对应预期实体，连接基数、未匹配项可解释 |
| 计数与空值 | 记录数、非空数、主体去重数各用对应聚合，分组字段空不等于该组无记录（DSL 见 `记录计数`（`query-dsl.md`））；行数、维度行数、页长不是业务计数；空集、无有效值、失败、真实 0 分开 |
| 周期比较 | 环比对真实上一周期、同比对上年同期，上一条有数据的不一定是基期；缺失基期不补 0，零基期不算增长率，见 `月趋势与环比`（`query-sql.md`） |

必需项不能从本次返回确认时按恢复预算定向补证据或返回限制，只报已证明部分。通过后连同结果交回：独立分析交 `Analyze-data`（`analyze-data.md`） 组织结论；对象辅助计算回原 Scene 继续执行，不加载 Analyze-data。

## 返回证据与有界恢复

返回证据：表字段、时间与筛选范围、实体粒度、指标及分母/权重、实际 SQL/DSL 或程序输入与公式、覆盖证明、精度舍入、回退来源、限制。恢复预算沿用 `主入口`，本页不加重试：

| 原因 | 处理 |
|---|---|
| 字段、语法、算子、类型、完整性错误 | 依真实 Context 和错误定向修正一次；可识别的暂时性服务错误重试一次；不猜底层版本、不盲试 |
| 结果截断 | 改投影、聚合或完整分页；不缩小业务总体，不用任意 LIMIT、日期裁剪冒充完整 |
| 修正仍失败或能力不可用 | 按 [受控回退](#精度与受控回退) 选路；回退仍失败、范围无法证明或被拒时返回未完成项，继续不依赖它的子任务 |

### 关系查询与回查

聚合结果不是原始记录，不猜 `record_id`（`DSL 维度行身份`（`query-dsl.md`））。有记录 ID 直接读，有结构化业务 key 精确筛选，仅有展示文本才用关键词搜索；link 与多跳关系按 `Record 回查流程`（`record.md`） 取关联表真实展示字段。独立 SQL 分析不为回查另跑 DSL；定位与写入分别判断授权；回查后交回业务值和定位证据。

### 源文件 `scenes/record.md`

# 记录

## 开工必读

- 读记录先定格式：数量／抽样用 `--format json --limit 200`（可配 `--jq`），全量用默认 NDJSON（stdout 是 manifest，记录在 `record_file`）；写法见 `常用读取写法`（`record-read.md`）。
- 单元格值形态（单选数组、人员／关联 `[{"id":...}]`、日期带时分）见 `CellValue`（`record-cell-values.md`）。`not_found` 实测触发：字段名不存在、单选／多选值不是已有选项、人员 ID 不存在、table_id 不存在；一批一条错整批不写（关联 ID 错、数字写成字符串、日期只到天不报错）。
- 写前需有字段名和选项；已有完整且仍有效的字段响应直接复用，否则用 `+field-list`（也可 `+field-search-options`，值与限制见 `选项值协议`（`record-cell-values.md`））。选项不够先按用户授权和 `字段更新规则`（`field.md`） 加选项再写。
- 没有 `+record-update`，改记录用 `+record-batch-update`。

## 任务导航

| 用户目标 | 流程 |
| --- | --- |
| 定位、筛选、排序、关键词搜索、导出原始记录 | [读取范围](#读取范围与查询边界) → [读取与完整分页](#读取与完整分页) |
| 创建、更新记录 | [写入决策](#写入决策) → [创建与更新](#创建与更新) |
| 删除记录、附件上传/下载/移除、分享链接、单条记录变更历史 | [删除、附件、分享与历史](#删除附件分享与历史) |

## 前置检查

- 确认目标 Base、表、记录范围。更新目标 ID 来自本轮创建响应或本轮定位结果时直接复用；其他来源的 ID 在批量更新前先确认存在，缺 ID 或目标不唯一再定位。写前明确数据来源、目标字段和预期结果；全量覆盖或需要保留现值时再读记录。
- 只读任务不因发现问题自行写入或补数据。删除记录、移除附件前记下目标与保留对象，只动用户明确指定且同类型内唯一确认的资源；业务描述不授权删除。
- 按操作查结构，下载、分享、历史不加载字段协议；读取、筛选、排序前复用有效字段定义，不足时用 `+field-list` 确认真实字段、类型、展示字段、业务 key；输出列绑定真实来源字段，不用近义或值看似合理的字段替代。
- 关联记录先确认目标表、业务唯一键、展示字段，跨表读该表真实字段。附件先确认目标记录与文件范围，上传前按 `附件写入限制`（`record-attachments.md`） 核对字段能力。

## 数据处理决策

### 读取范围与查询边界

- 自然语言筛选、Top N、时间限定先读 `任务口径与核对`（`shared-statistics-rules.md`） 和 `字段充分性`（`shared-statistics-rules.md`），但不因此转入独立 SQL 分析。逐项标 Include / Exclude / Unknown，不把阶段状态当最终状态，不静默丢弃 Unknown。
- 原话中的类别、状态等限定词必须写进 `--filter-json`；表中实际类别多于限定词时筛掉多出的类别。再在云端对完整范围排序后取 N，任意前 N 行不是全局排序结果。返回后逐行核对。

- 看几条、预览、样例只证明已读范围，不推广为全量计数、异常识别或分组结论；读取或导出符合条件的全部原始记录时固定表／视图及筛选范围，完整读取。
- 计数、求和、分组排名等独立分析进 `Analyze-data`（`analyze-data.md`），由 Query 执行。“金额最大的 10 条订单”是记录排序，“销售额最高的 10 个客户”是分组聚合。
- 普通读取不加载 Context/SQL。聚合、分组走已获准的分析路径或对象计算路径。有限返回只有在云端已做完相应处理时才能支撑结论；本地后处理不能扩大证据范围或绕过选路。
- 查询后要写入或视图化，先取得可复核的目标记录 ID 集合，再进 [创建与更新](#创建与更新) 或 `View 配置`（`view.md`）。逐条回查用真实业务 key；分组结果行不是原始记录，不猜记录 ID。

### 写入决策

- 先定新增还是修改，按 `命令选择`（`record-write.md`） 构造；创建不按业务键查重更新。每条更新只含要改的字段，不为统一批量结构改其他字段。
- 按 `可写字段边界`（`record-cell-values.md`） 区分普通存储值、派生结果、附件，走对应路径。
- 复用用户数据与可信记录，既有表不自动补数。本轮新表初始化或补 Mock 必须读 `Mock`（`mock-data.md`），按其数量、人员、业务一致性规则准备，并按实际成功项累计数量。普通事实值（订单金额、Mock 明细）按存储字段写。
- 统计、汇总、派生结果要长期留表并随源数据变化时，必须用 formula / lookup 动态计算，不用 `+data-query` 或程序算静态值写回普通字段；先按 `公式与查找引用`（`field-formula-lookup.md`） 建好字段和依赖再写记录。

## 执行操作

### 读取与完整分页

按 `读取协议`（`record-read.md`） 选定位方式和命令，按 `输出解析与完整分页`（`record-read.md`） 取结果；含关联字段接下节。

### 关联记录与多跳回查

按 `关联数据协议`（`record-read.md`） 取连接键，以候选数最小的事实表为驱动表沿已确认关系读关联表；多跳逐跳建立记录身份与可读字段的映射，输出真实业务信息（连接键不能代替），不凭 ID、自增编号、关联值、字段先验或样本记忆猜测补全。

### 创建与更新

按 `写入协议`（`record-write.md`） 和 `CellValue`（`record-cell-values.md`） 把逐条字段修改组装为请求，遵守批量限制与调用顺序；保存请求、返回、记录身份，按协议区分已写入与未写入。

### 删除、附件、分享与历史

| 操作 | 协议与要求 | 完成条件 |
| --- | --- | --- |
| 删除记录 | `删除协议`（`record-write.md`） | 目标确已删除，保留对象仍可读且语义一致；读取失败或无权访问不证明已删除 |
| 上传、移除附件 | `附件协议`（`record-attachments.md`）；“把文件/文档/附件放进表/记录”默认指保留原文件为附件（docx、pdf、图片等），可另写摘要字段，但文本、URL、文件名、摘要不替代原文件 | 上传后交付返回的附件信息；移除前确认目标和保留附件，移除后按安全协议确认结果 |
| 下载附件 | 同上 | 本地路径存在、大小合理，文件及范围符合要求才说“已下载” |
| 分享 | `分享协议`（`record-share.md`） | 核对提交的记录集合与真实返回链接；要求可访问时在已授权条件下验证，无访问证据只报链接已生成及未验证项 |
| 历史 | `历史协议`（`record-history.md`）；也要当前值时另读记录 | 记录身份与事件覆盖符合请求范围；协议限定的事件不能证明当前值或整表审计完整 |

## 完成与按需核验

- 创建返回的记录 ID 用于后续操作。批量更新返回不含记录或字段结果，沿用写前已确认的目标 ID。后续缺少必需 ID／字段、更新需读取现状、出现 `ignored_fields`、部分成功／结果未知或用户明确要求核验时，只读本轮记录和受影响对象。
- 读取、搜索、导出：字段映射正确，覆盖选定的 [读取范围](#读取范围与查询边界)，输出可追溯到真实表、字段、条件、连接键。
- 更新：按写前已确认的目标 ID 和实际提交继续；返回含义见 `批量更新协议`（`record-write.md`）。
- 创建：按返回的实际成功项累计本轮数量；不把计划数、失败项或表总行数当本次创建数。
- 指定视图交付时由 View 保存配置；只有用户要求核验可见结果时才按视图读取，未命中不因此重复创建或放宽条件。
- 最终报告实际对象、范围、成功数量、未完成项和限制。

## 异常恢复

| 情况 | 恢复 |
| --- | --- |
| 命令成功，解析或后处理失败 | 用本次原始返回修复解析，不重放成功写入；读取或下载失败不拿旧文件当本次结果 |
| 创建、更新或附件变更结果未知 | 先读原目标确认已生效范围；创建没拿到 ID 用本次来源数据和可核实业务键定位；无法确认报告受阻，不再创建或重复追加附件 |
| 写入冲突或部分批次完成 | 保持原目标，核对已完成结果，只处理确认未生效部分，不循环重放整批 |
| 读取值、数量或视图结果不符 | 查记录集合、查询范围、视图筛选、字段来源，只修有证据的失败项，不补造记录、放宽条件、改非目标对象凑数 |
| 字段或类型错误、部分字段未写入 | 见 `字段与记录错误`（`record-write.md`）；先确认已生效内容，创建已成功就更新原记录不重建；只读或派生字段转字段流程，做不到留作未完成项，不能删请求字段了事 |

同一原因只定向修复一次并检查结果，仍失败报告受阻并继续不依赖它的工作；恢复后按原目标和检查范围核验，通用限制见 `主入口恢复协议`。

### 源文件 `scenes/table.md`

# 数据表

## 开工必读
- 建表用 `+table-create --name "<表名>" --fields '[...]'`；只有 `--name`，`--table-name` 属于 `+base-create`。
- `--fields` 每项只能含 `name`、`type` 及该类型的 `style`／`options`／`link_table`。先按 `Field`（`field.md`） 选型，再套 `字段 JSON 模板`（`table-commands.md`）；不得写 `property`、`formatter`、`default_value`、`date`。
- 建表后按 `Formula / Lookup`（`field-formula-lookup.md`） 用 `+field-create` 添加公式、查找字段。
- 用 `--jq '.data.table.id'` 取返回；解析失败先用 `+table-list` 确认是否已建，不得重复创建。

## 任务导航

| 目标 | 路径/依赖 |
|---|---|
| 列出、查看 | 读取数据表；不加载建表、Mock、表单规则 |
| 创建业务表 | 决策→创建；字段进入 `Field`（`field.md`），初始数据进入 `Mock`（`mock-data.md`） |
| 重命名、删除 | 对应小节；删除时保留非目标对象 |
| 复制表 | 复制范围→复制数据表；复制文件进 Base |

## 前置检查
- 按 `Base 定位`（`base.md`） 确认真实 `base_token`，已有表使用可信 `table_id`；缺 ID 或目标不唯一时用 `+table-list` / `+table-get` 定位。
- 写前记录目标名、预期状态和保留对象。复制前读取源表及所需结构和记录；删除前核对同类型唯一目标及受影响的关联、视图等依赖；只读本次相关对象。
- 已授权且目标、范围清楚时直接执行；只读请求不授权写入。只在目标有歧义或要求冲突时澄清；确认参数按调用协议处理。

## 建表与复制决策
### 记录粒度与初始结构
先确定一条记录代表什么、业务主字段是什么、需要哪些关联；再为每个初始字段登记 `字段名 → 业务语义 → type → style／单位／多值 → 来源`，按 `Field 字段决策`（`field.md`）确定定义，`--fields` 批量创建不跳过。初始字段输入和主字段约束见 `创建字段协议`（`table-commands.md`）。新表用于表单时，创建前按 `Form 的专用收集表判断`（`form.md`） 确定它是业务表还是专用收集表，并划分字段和题目的创建职责。

### 复制范围与副本保护
按 `Base 的复制粒度规则`（`base.md`） 确认对象。复制数据表默认保留结构和记录；只有用户明确只要结构才排除记录。除非用户明确要求改造副本，不得合并交付物或修改复制件。

### 数据与展示目标
逐张登记本轮新建业务表：初始表、追加表、收集表、Workflow 下游表，不得因主表完成而漏表。每获新 `table_id` 就更新同一清单：`table_id、用途、数据来源、目标数量与分布或例外依据、实际数量、业务约束、未完成项`。
写前确定 `数据目标`（`mock-data.md`）；Form、Workflow 后建的表继承适用范围，不得丢失空模板或指定数量要求，不另建脱离原交付项的账本。

| 表的来源与目标 | 数据要求 |
|---|---|
| 本轮新建的业务表（含 Base 初始表、已有 Base 内新表） | 保留用户的空表、来源、指定数量要求；其余**每表不少于 5 条（一般 5~10 条）**。建表时登记，源字段、关联、表单题目就绪后写入，按实际成功项累计数量 |
| 原样复制且含记录 | 以源表、复制范围为准；不得为达到新表样例数补写副本 |
| 只复制结构 | 副本保持 0 记录，不自动补样例；用户另有填充或改造要求时照办 |
| 仅读取、重命名、维护既有表 | 不自动补样例 |

搭建或修改 Base 的同一请求要求按字段筛选、分组、排序、排名、汇总或“最后这样看”时，该展示结构就是交付物，必须创建并配置持久 View、Dashboard 或汇总表。分析查询和答复里的表格只用于计算；仅纯查询且未要求改造 Base 可只返回分析结果。

## 执行与维护

### 读取数据表
用 `+table-list` 列出或定位，需详情用 `+table-get`；按返回解析判定读取是否完整。记录内容进 Record，独立统计分析进 Analyze-data，取数、计算交 Query。

### 创建数据表
1. 按初始结构执行 `+table-create`；新 Base 初始表承接 Base 创建流程的结果，不得另建替代表；取得真实 `table_id` 和字段结构后处理依赖。
2. 先准备表和源字段，再按 Field、Formula / Lookup 补关联和计算依赖；专用收集表业务字段按 Form 题目路径准备。
3. 按数据与展示目标准备记录和所需视图、表单或看板；普通写入进 Record，用户明确要求的真实提交进 `Form`（`form.md`）。

### 重命名数据表
对已定位原表执行 `+table-update`；不得以新建、复制、替换表实现重命名。

### 复制数据表
按范围执行 `+table-copy`，参数映射和等待方式见 `复制协议`（`table-commands.md`）；等待复制完成并取得副本 ID 后，再按要求改造。

### 删除数据表
仅对已定位且获授权目标执行 `+table-delete`。目标不存在、数量不足、无法唯一定位时报告缺口；不得删除字段、记录、视图或整个 Base 替代删表。

## 完成与交付

### 按操作完成
| 操作 | 通过条件 |
|---|---|
| 列出、读取 | 表与目标 Base、范围一致；按读取完整性协议读全后才能声明全量或目标不存在 |
| 创建 | 取得真实 `table_id` 和初始字段，供后续数据、计算、视图使用 |
| 重命名 | 目标表名称按要求更新，继续沿用原 `table_id` |
| 复制结构及记录 | 等待复制完成，取得任务返回的副本 ID 和范围 |
| 只复制结构 | 等待复制完成，取得任务返回的副本 ID；不自动补样例 |
| 删除 | 完整表列表无目标 ID，或有该 ID 明确不存在的证据；权限拒绝、网络错误不能证明成功；受影响的保留对象仍可读且语义达标 |

### 逐表数据结果

### 新表视图
只把用户要求或系统计划登记的视图交 `View`（`view.md`）；不因新建或复制表而枚举全部视图，复制件仍遵守副本保护。

## 异常恢复
- 命令失败或结果未知时，按 `创建与维护恢复`（`table-commands.md`） 或同文件的复制状态与恢复核对已生效步骤；结果确定前不得推进依赖操作。
- 表已建但字段、数据、展示未达标时，只修失败项并复验；不得重建整表或删除应保留数据。缺少可信证据时报告受阻。

### 源文件 `scenes/view.md`

# 视图

## 开工必读

- 视图组合包含表单时先交 `Form`（`form.md`），完成题目属性与题序，不以普通视图数量代替。
- 类型与配置分别登记：用户指定时间轴／甘特时用 `gantt`，指定日历／月历时用 `calendar`；未指定时按浏览用途选择，仅修改配置时保留原类型。创建后记录返回的视图 ID；修改前需要保留现状时读取已有类型和配置。

- 把原话、背景句和视图名里的每个限定词各列一条：时间范围、状态集合、分组、排序、显示字段。每条都要配置。
- 新建的看板、日历、甘特视图只是空壳。创建后用 +view-set-group 设分组、+view-set-timebar 设起止字段；平台默认配置不证明目标已完成。
- 日历、甘特按“一条记录代表什么”和用户浏览目的选择 timebar `title`：该字段的实际值须能在概览中标识记录。其余要求直接查看的信息用 +view-set-visible-fields 配置。
- 分组字段须符合视图名称和目标。指定字段不可分组时保留原业务语义并报告缺口；仅自行补充且未指定分组的看板可以选择等价字段，并同步调整名称。
- 状态集合按字面正向列值：“还没开始”只取未开始；“未完成／待处理”包含全部未结束选项（未开始、进行中、已暂停等），不得用 `!=` 只排一个终态。
- 本周、本月须动态。相对日期仅有 `Today`／`Yesterday`／`Tomorrow`；其他范围先建返回“是／否”的辅助公式再筛。本月范例：

```bash
lark-cli base +field-create --base-token '<base_token>' --table-id '<table_id>' --i-have-read-guide \
  --json '{"name":"是否本月","type":"formula","expression":"IF(AND(YEAR([业务日期])=YEAR(TODAY()),MONTH([业务日期])=MONTH(TODAY())),\"是\",\"否\")"}'
lark-cli base +view-set-filter --base-token '<base_token>' --table-id '<table_id>' --view-id '<view_id>' \
  --json '{"logic":"and","conditions":[["是否本月","==","是"],["状态","intersects",["未开始","进行中"]]]}'
```

提交的 filter 必须同时包含时间和状态条件。

- “只显示这些字段”用 +view-set-visible-fields 设为相等、保序的集合。

关键步骤：列出限定词清单 → 创建或定位视图 → 逐项 `+view-set-*` → 完成目标配置。日历、甘特配置 timebar 和 visible fields；单日事件允许起止相等。后续缺少必需 ID／配置、更新需读取现状、部分成功／结果未知、删除安全检查或用户明确要求核验时，定向读取配置或记录。

## 任务导航

| 目标 | 流程 | Reference |
|---|---|---|
| 列视图、读名称／配置 | [前置](#前置检查) → [读取](#读取视图) | `生命周期`（`view-commands.md`）、配置 |
| 创建／交付 | 前置 → [决策](#视图决策) → [配置](#创建与配置) | 生命周期、配置 |
| 修改／清空筛选 | [筛选决策](#筛选与业务分组) → 配置 | `筛选`（`view-filter.md`） |
| 调分组、排序、字段、卡片、时间轴 | 决策 → 配置 | `展示`（`view-display.md`） |
| 仅重命名 | [名称范围](#名称与修改范围) → [重命名](#重命名) | 生命周期 |
| 删除 | 前置 → [删除视图](#删除视图) | 生命周期 |
| 一次性读／搜记录 | 转 `Record`（`record.md`） | 记录读取 |

## 前置检查

### 目标、现状与能力

- 确认 Base、表、视图身份；可信 ID 直接复用，缺 ID、目标不唯一或现有配置影响决策时再定位／读取。修改／删除前记目标、保留项、受影响依赖。
- 决策／解释前取得真实字段定义、必要记录；核对能力后选字段／派生字段。可筛选不等于可分组／作时间轴。
- 类型合规仍须语义正确：起止属同一事件；不得因“创建时间”是日期就代替业务开始时间。

### 数据与计算依赖

- 使用真实记录。命令新建表按 `Mock`（`mock-data.md`） 准备并满足数据目标；复制表按 `Table 副本保护`（`table.md`） 保持范围，不因检查补样例；既有表不得为命中造数或放宽条件。
- 缺指标／动态判断字段时，在授权内按 `Formula / Lookup`（`field-formula-lookup.md`） 建等价计算；复用创建返回后配置。查询／重命名不授权改辅助字段。

## 视图决策

### 选择视图用途与类型

### 将用户要求和名称映射到目标配置

分组、聚合不得互代（如类别分组与各类别金额合计）。按`汇总边界`（`view-display.md`）执行；指定位置不支持就标未完成，不得用 Dashboard 替代。

### 名称与修改范围

- 自定名称须准确；配置不符时在授权内修正，不得改名取消要求。
- 指定名称保留原意；已有名称不授权改其他配置或底表。仅重命名时普通文案只改名；新名增加业务含义时，要求配置则同改，否则说明差异、澄清。不得修复／宣称完成范围外项。

### 筛选与业务分组

- 筛选、状态、统计、Dashboard 共用口径，按`完整候选集`（`shared-statistics-rules.md`）定保留、排除、未知。优先筛原始事实；只能筛公式文案时须覆盖全集。
- 源字段映射类别时，分组字段须输出类别，不得用源值逐项分组或沿用不符名称。

### 持久视图的相对时间

遇`相对时间`（`shared-statistics-rules.md`），区分动态范围和固定历史区间；相关对象用同一业务日期、范围。按`日期协议`（`shared-filter-tuple.md`）表达；需要辅助字段时先完成计算依赖。无法等价则受阻；不得省略时间、改固定日期、加未授权自动化。

## 执行与提交

### 读取视图

### 创建与配置

2. 新建按生命周期创建并记返回对象；修改复用目标。非表格按开工规则显式配置，按类型、目标补展示项。
3. 保存筛选、分组、排序、展示，保留未涉及项。不得以临时查询代替、绕 raw API、交付替代物或只在答复描述。

### 重命名

### 删除视图

按生命周期删除唯一目标。不得删底表、字段、记录（含 Mock）、其他视图。目标不存在／不唯一则报告，不得替代。

## 按需核验与交付

### 按操作完成

### 名称、配置与记录一致性

- 保存配置兑现集合、分组、顺序、展示，不只看非空；动态范围核对条件、依赖表达式；完整清单按字段身份核对集合、顺序。
- 只有要求核验实际可见结果时才按保存范围、顺序读取记录；分别查命中、排除项，适用时做候选子类对账。

按 `Record 解析`（`record-read.md`） 消费记录：先读保存条件，再按视图取数；临时 `--filter-json` 正确不证明保存配置正确。

- **组合筛选**：用记录／授权样例核对命中、时间不符、状态不符；待办类查全部已结束状态，不得只排一种成功状态。Unknown 不得归入待办／终态。
- **样本不足／空结果**：区分无命中、全命中、底表无记录，说明缺失证据。配置正确且范围为空可交付；要求实测却无证据则受阻。底表范围按创建／复制规则处理。
- **时间轴**：有记录则抽样确认结束不早于开始；无样本说明未实测。样例符合不替代保存配置证据。

### 对照目标交付

## 异常恢复

| 问题 | 恢复与边界 |
|---|---|
| 展示配置被拒 | 按`展示协议`（`view-display.md`）核对能力、真实字段和请求；调整后只让受影响证据失效：类型、分组字段或业务语义变化时重核名称，配置变化重读对应配置，记录范围或顺序受影响时重读记录。用户指定项未经确认不得替换；仍失败则报告未完成项 |
| 筛选请求失败 | 按`筛选协议`（`view-filter.md`）修正；业务集合不变 |
| 相对时间无法直接表达 | 回到动态范围决策，判断等价方案 |
| 配置已存但记录范围不符 | 回到筛选、时间决策，核对底表事实、计算依赖；只修已定位项 |
| 创建、更新、删除结果未知 | 按`生命周期恢复`（`view-commands.md`）确认状态，再做未完成操作 |

### 源文件 `scenes/workflow.md`

# 工作流

## 开工必读

- **接收人绑定承载职责的人员字段。** 用户说负责人、审批人、处理人、区域经理、组长时，接收人引用触发记录或查找结果里对应的人员字段；样例数据里该列的取值不影响配置。只有原话说“发我／通知我／本人”才用当前用户；不写死某个人、配置者、Base 创建人或记录创建人。
- **先列“原话角色 → 人员字段”对照再配置。** 例如处理人对应记录的“处理人员”字段（不是派单人），主管对应员工表的“直属上级”字段。角色在关联表上时，接收人写 `{"value_type":"ref","value":"$.<触发步骤>.<关联字段ID>.<人员字段ID>"}`，或先查找记录再引用其人员字段。表里的查找（lookup）类型字段作接收人能通过校验，但不会送达。表里没有承载该职责的人员字段就先建字段，不用“通知管理员再转告”。
- **汇总通知带出明细。** “通知新增了哪些／有哪些待办”时，正文引用查找结果字段或循环逐条发送，不只发数量和链接。`<field_id>` 取自 `+field-list`：`{"value_type":"ref","value":"$.<find_step>.fields.<field_id>"}`。
- **多个异步结果齐备后再通知。** 消息／邮件需等待多个异步回写字段齐备时，触发器或分支条件必须覆盖正文引用的每个必需输出字段，逐项校验非空或完成；监听字段也要覆盖这些必需输出，确保任一字段最后完成或补写时都会重新评估并发送完整通知。
- **业务条件写进触发器或分支。** “结果为不合格时”“金额超过阈值时”“数量低于下限时”要落成条件，不能对所有记录触发。`ChangeRecordTrigger` 的 `condition_list` 不能为空数组；没有条件就换 `AddRecordTrigger` 或补条件。
- **审批、生成单据、更新库存或状态必须有写记录的动作。** 只发通知不算完成；审批要有待审批触发、通知审批人和按结果写回状态。
- **触发类型按原话的时间描述选。** 相对日期字段的提醒（到期前、截止后）用日期提醒；“低于／超过／变为某状态时”用记录变更触发加条件；原话含每天、每周、每月等周期才用定时触发。“上周”是 `lastWeek`（上一个自然周），“最近 7 天”才是 `theLastWeek`。“到了／当天”是 `offset: 0`，“提前 N 天”是 `-N`，“超期”是 `+1` 加未完成条件，不自行提前一天。
- **先 disabled 预检再启用。** 用 `+workflow-get` 核对条件右值、接收人、外发目标和动作字段，再 `+workflow-enable`。

| 原话 | 最少节点 | 反例 |
|---|---|---|
| 通知／提醒某个职责的人 | 接收人引用触发记录或查找结果里该职责的人员字段 | 发给当前用户，正文写“请转告某某” |
| 要创建或完成飞书任务 | 先读 `APIHub 支持组件`（`workflow-apihub.md`），用对应 `APIHubAction` 创建或完成实际任务 | 仅发通知或更新普通记录状态 |
| 派给某人处理并限时 | 新增或修改记录，写入负责人字段和截止时间字段；再通知该负责人字段 | 只发消息说“请某某处理” |
| 完成后更新另一张表（库存、设备状态、余额） | 状态类：查找关联记录 → 修改记录。累计量能用关联公式算出时（如期初 + 入库合计 − 出库合计）优先建公式字段；必须用 Workflow 时写成“查到的当前值 + 变动量” | 只发消息；用变动量覆盖原值；公式已算过的累计又让 Workflow 加一遍 |
| 生成某某单 | 新增记录，带上触发记录的关联和关键字段 | 只发消息说“已生成” |
| 超期升级 | 截止日之后的日期提醒（`"offset": 1`）加“未完成”条件，通知上级字段 | 截止当天提醒，或发给自己 |
| 走审批 | 新记录初始状态为待审批 → 通知审批人字段 → 按结果写回审批状态 | 只通知审批人，状态不变 |

关键步骤：触发 → 条件 → 动作 → 写入目标 → 接收人字段 → 目标状态 → 创建（disabled）→ `+workflow-get` 预检定义与外发目标 → 启用。

| 交付前核对 | 读取 | 通过条件 |
|---|---|---|
| 触发与条件 | `+workflow-get` | 触发类型和业务条件与原话一致，条件右值非空、类型对 |
| 接收人 | 同上，对照 `+field-list` 的字段 ID | 职责类接收人引用真实人员字段；分别通知的人各有一条消息 |
| 业务动作 | 同上 | 审批、回写、生成记录等要求都有对应写入动作和目标表 |
| 外发与副作用 | 同上 | 收件人、Webhook／外部资源、写入目标和凭据交付方式均在授权范围内 |

创建命令只有 `--json`（支持 `@file`）；顶层 `client_token`、`title`、`steps` 缺一即被拒绝。先照 `最小请求体`（`workflow-commands.md`） 写，再按 `步骤图结构`（`workflow-schema.md`） 和示例换节点；条件、接收人、引用的值形态见 `值类型与条件`（`workflow-values.md`）。

## 任务导航

### 写入前路由门禁

- 一次性即时通知按主入口路由走消息。未来／定时／事件触发的提醒、预警、到期前后通知、周期汇总、状态联动、自动生成／更新记录（含一次性未来执行）用 Base Workflow；不得用 Base 外 scheduled job、会话临时定时任务、静态字段、即时消息冒充。
- 写前登记、取证：`trigger → conditions → data source → actions → output contract → recipients → target_status`。无法表达则保留原条件、标 `blocked`，不得建删条件的近似流程。
- `output contract` 登记交付的是数量、名单、明细还是汇总，以及对象集合、必要字段、单条汇总或逐条消息。要求名单时，数量和全表链接不能代替明细；呈现方式不得静默改变。所需聚合或呈现不支持时报告受阻。

### 适用依赖

| 内容 | 唯一维护位置 |
|---|---|
| 命令、返回、默认态、完整更新、dry-run、幂等 | `workflow-commands.md` |
| 步骤图、节点、连线 | `workflow-schema.md`；新建／改结构按 `workflow-examples.md` 示例索引读完整示例 |
| 触发、动作、分支、循环 | `workflow-triggers.md`、`workflow-actions.md`、`workflow-control-flow.md` |
| 条件、赋值、引用 | 完整读 `workflow-values.md`；按公共路径、实际节点读 `workflow-outputs.md` |
| 动态接收人 | `workflow-actions.md` 接收人约束、`workflow-outputs.md` 人员路径；按本表／关联表、触发／查找循环选 |
| 外部 HTTP 请求触发 | `Webhook 参数与凭证`（`workflow-triggers.md`）、`完整示例`（`workflow-examples.md`） |
| 一条消息展示多条查找记录 | `多记录消息与正文示例`（`workflow-message-email.md`）；不要改成 Loop 逐条发送 |
| 消息／邮件富文本、图片与智能总结引用、标题背景色、按钮扩展或附件 | `消息与邮件`（`workflow-message-email.md`）；按需读对应章节，更新 GET 已含相关配置时也须读取并保留 |
| Agent；任务／日程／群 | `workflow-ai-agent.md`；`workflow-apihub.md` |

## 前置检查

### 命令与授权范围

- 命中未来、定时或事件触发的任务时，Workflow 是必交付项；周期任务也在 Workflow 内完成，不能只建字段模拟流程。
- 仅明确要求自动化／修改既有 Workflow 才创建、更新、启用；未来主动提醒且流程不存在时必须创建。字段、公式、视图、Dashboard、说明不能代替自动化，其需求也不授权新增自动化。

### 目标与当前定义

- 确认 Base；可信 Workflow ID 直接 get，缺 ID／归属不明才 list。更新前读全定义、记首次状态，保留未涉节点、参数、连线、引用。
- 只读本次所需表、字段、接收人、外部资源；用 `+base-get`、必要的 `+table-list`、`+field-list`、通讯录／群聊确认 ID、类型，不猜。
- 为每张涉及的表建字段 ID 到名称的映射并校验引用路径，不按顺序、同类型或近义猜字段。
- 新表样例按 `Mock`（`mock-data.md`） 准备；有下游表时必须执行 [样例交接](#下游样例与实际执行交接)。Mock 不授权触发事件；定义配置、运行状态和用户明确要求的实际执行分别记录结果。

### AI Agent 数据与配置准备

- 通过上游引用或已挂载工具接入任务所需的原始内容；对象名称、标识不能代替待分析内容。数据范围、字段和引用须匹配真实表结构。
- MCP 工具读写前确认 Base URL、`table_id`、字段，再写入 prompt／上游输入；表名不代替 `table_id`，不得猜 ID。

### APIHub 资源与参数准备

2. 未指定日历则查当前用户主日历；不得凭同名删日程；移群成员前确认在群内；操作任务前核标题、负责人、状态。
3. 人员优先引用职责字段；仅有姓名先查身份，可新增人员字段存映射，不改姓名字段。无结果／重名走资源异常；多人逐个核，不以部分称全部；只加指定参会对象。
5. 先确认 Base 时区；配置时确定的时间按当前日期、时区定时点；随触发变化则用动态日期来源，不固定配置时值。按参数值类型构造。
6. 跨次触发保存创建动作返回的资源标识，后续引用同一对象；不同触发时机分流程。缺资源只阻塞依赖项。

## 流程决策

### 先确定目标运行态

每个目标 Workflow 记录名称、触发时机／方向、条件、动作、接收人／目标、`workflow_id`（新建待返回）、意图、`target_status`、启用前提。仅本次指定／新建对象进入；其他 disabled Workflow 不授权启用。

| 指令 | `target_status` |
|---|---|
| 启用／恢复 | `enabled` |
| 停用／草稿／预览／暂不启用 | `disabled` |
| 保持启停状态（含修改触发时间但保持状态） | `preserve` |

- “检查通过后启用”：目标 `enabled`，授权检查通过即启用。
- “先检查，等我确认后启用”：仍为 `enabled`；确认前只读／准备，不启用或报达成。

| 意图 | `target_status` |
|---|---|
| 只读／检查／审计／解释 | `none` |
| 既有 Workflow [纯定义编辑](#纯定义编辑例外)，未要求启停 | `preserve`；祈使语气不提升为 `enabled` |
| 其余新增／配置自动化或改变执行行为 | `enabled`；未写“启用”也视为要求生效 |

### 触发器与事件范围

| 要求 | 选择与条件 |
|---|---|
| 新增或条件字段修改后满足阈值 | `ChangeRecordTrigger`；须接受新增、修改后仍满足条件的范围 |
| 从非目标状态变为目标，或 A 变 B | `SetRecordTrigger`；表达字段变化、修改前条件、修改后条件 |
| 到期／截止／逾期／截止后仍未处理 | `ReminderTrigger`，绑定业务日期；“仍未处理”加状态条件 |
| 原话含每天／每周／每月等周期 | `TimerTrigger`；只有原话给周期才用 |
| 新增记录 | `AddRecordTrigger` |
| 指定字段被修改 | `SetRecordTrigger` |
| 新增与任意可监听字段修改 | `AddRecordTrigger` + `SetRecordTrigger` 两条 Workflow |

按触发协议配置。只要求修改时不覆盖新增；目标变化不能只查修改后值；前后条件无法表达时报未完成，不扩大成“当前满足”。阈值／时间到达不得用 `TimerTrigger` + `FindRecordAction` 定时扫描替代，说明频率也不算实现。两个字段之间比较（如当前值 < 下限值）时，按 `记录触发条件`（`workflow-triggers.md`） 建表达同一谓词的派生字段。

### 业务动作与结果要求

指定动作须在执行链；逐项取证：`触发事实 → 条件 → 输入与计算 → 实际动作 → 结果承载位置 → 源记录关联`。审核留痕接收真实结果，限时处理含期限、超期路径；不得合并成通知。

- 更新状态／记录、同步结果配写动作；查询、回写、留痕消费真实结果并关联源对象。通知、发起流程、待处理记录不代表完成；取证须包含输出、源关联和目标结果。
- 自动建任务、日程、群组用 `APIHubAction`；直接调 task/calendar/im 会立即操作资源，不能代替节点。状态字段不代替任务，改状态／隐藏不代替删除；对话搜索／写记录不代替 Workflow Agent 工具。
- 区分已通知、待处理、实际完成、结果确认；不得因通知就标已处理。无法表达的阶段保留缺口。
- 同一规则适用多来源表时，先看触发器能否统一覆盖；否则每表建等价路径，或先写统一事件表。各路径保留来源类型、源关联、条件、目标、接收人；未覆盖者标 `blocked`，不删条件。
- 数值写回区分原值、增量、新值；累计重试不得重复入账。文本／AI 结果须被要求的写入／发送动作引用；“已生成”不代替内容。

### 分支选型

- 二元用 `IfElseBranch`；3 路及以上用 `SwitchBranch`，不得多层嵌套 `IfElseBranch`，建议设“其他”兜底分支。
- `IfElseBranch` 连线限制见 `分支协议`（`workflow-control-flow.md`）。两分支执行相同后续动作时用不同 step ID，核动作、引用、次数、副作用。当前不支持汇合到同一公共步骤：先说明限制，用户接受独立节点后才写入。

### 场景速查表

| 业务目标 | 节点 |
|---|---|
| 生成／总结／改写／提取文本，或生成标签且后续动作相同 | `GenerateAiTextAction` |
| 分析 Base 数据 | `AIAnalysisAction` |
| 明确要求 Agent／智能体，或需附件理解、工具调用、结构化输出 | `AIAgentAction` |
| 按文本语义分类且各类执行不同动作 | `AIClassificationBranch` |

### 接收人、字段与时间条件

登记 `用户指定职责 → 本表或关联表 → 真实人员字段 → 引用路径 → 缺值时的处理`。关联字段只表示记录关系，须沿关系找到人员；相邻字段不能替代。职责／身份不明时标未就绪，不为发送而换人。

按 `人员字段引用`（`workflow-outputs.md`） 绑定。人员字段填值按 Mock 另验；Mock 默认值不得把接收人改成固定本人。

临期、到期、超期、周期截止用真实日期字段、提前量或动态 Formula/Lookup；人工状态不能证明“快到期”。日期边界写进筛选条件，不先查全部再用文案解释；偏移语义见开工必读。

## 执行与启停

### 读取与解释

### 写入前检查

用真实资源构造完整请求；提交前 dry-run，按非空约束校验条件。

### 创建、更新与启停

2. 改触发时间、条件、接收人、动作类型／目标、连线、节点输入、工具配置等执行行为时，若已启用，先 `+workflow-disable`，回读 `disabled` 再 update；无条件流程、最终 `preserve` 也适用。禁止停用且无法安全修改时不写。
3. 保存 `client_token` 等请求标识；更新先登记改变路径、预期值，再按完整替换从原定义构造，留未改内容比较。已吻合时不重复 update。
4. 目标为 `enabled`，或 `preserve` 且首次状态为启用时，新建／临时停用者保持禁用并执行 `+workflow-get`，按定义、专项条件完成启用前预检；仅启用既有流程也预检，不为预检改定义。实触发／业务结果不属预检。
5. 预检、用户前提满足后 enable/disable；`preserve` 恢复首次状态。响应缺少状态、结果未知或用户明确要求核验时再按 ID 读取。

### 纯定义编辑例外

### 实际执行测试

仅用户要求时，在已授权资源、收件人、动作内，设置并回读目标状态后触发、留证。目标 `disabled`，或 `preserve` 且原状态禁用时不得自行启用；获准临时运行则测试后恢复、回读。无授权路径时报未完成。

### 下游样例与实际执行交接

## 启用前预检与按需核验

分记定义预检、目标状态和用户明确要求的实测结果。按真实 ID 逐流程处理，数量不证明对象正确。报告对象、证据、未完成项、限制及 disabled 不触发。

### 完成条件

### 启用前定义预检

逐项核同一目标 ID 的完整 `+workflow-get`：

| 对象 | 内容 |
|---|---|
| 名称与文案 | 名称、描述、消息标题、正文 |
| 输出契约 | 数量／名单／明细／汇总、集合、字段、呈现符合要求；名单正文含对象、字段，不能只验 title/content 或用计数、全表链接 |
| 触发与时间 | 触发器、日期、时刻、周期、星期、间隔、起止时间、提醒偏移 |
| 条件与动作 | 核条件边界；目标表、字段、记录、源关联正确并覆盖业务阶段；`enabled` 只证明状态 |
| 接收人与引用 | 从 `ref` 反查表／字段；动态人员、消息／条件来源正确，群发未扩大；用不同职责数据区分相邻人员字段，样例同人不算证明 |
| 节点与连线 | 用户指定节点在实际执行链，分支和引用正确 |
| 记录触发事件 | 核事件范围、监听字段、前后条件及新增、条件字段修改、其他字段修改覆盖范围 |
| 更新保留项 | 对照更新前定义、允许改变路径；节点 ID、连线、按钮目标、接收人、未涉嵌套配置保持原义，不只比节点数／按钮标题 |

- 逐来源／分支核输入引用、目标赋值：增量不得回写原值，生成内容不得只写完成标记；循环绑定当前对象，不绑固定记录。以已有／授权样例推演新值。
- 名单／明细用至少两条命中、一条排除数据核筛选、引用；另查零结果、超出查找／循环上限，不得静默截断。未运行只报配置、样例推演。
- 独立核接收人：“把名单发我”应发当前用户，不得因样例改发名单对象。

### 状态结果

### 实际执行后置条件

### 条件配置核对

2. 每个业务边界均在条件中，含修改前后筛选和监听字段；View 筛选正确不证明 Workflow 正确。
3. 条件可用 `+record-list --filter-json` 表达且有代表数据时，同口径只读筛选；无数据只验保存条件。当前命中不能证明状态变化范围。

### 定时排期核对

按定时回读协议比较实际触发日与要求，不用示例／无关历史日期代替。回读无法证明则说明限制，不推断生效，不因字段缺失重复提交。

### AI Agent 与 APIHub 专项核对

- AI Agent：定义核模型、输入／数据源、输出、工具、下游消费；用户明确要求实测时查下游输出，同一会话多轮核对记忆；工具调用须有记录、资源变化，模型自称“已搜索”不算。
- APIHub：定义核组件、参数、引用、连线、日历／人员／群目标；用户明确要求实测时核对任务／日程／群结果；解析写回并完整分页。

## 异常恢复

恢复限授权范围，沿用主入口通用恢复的现状确认、解析、单次修复预算；等价字段回退不重置预算。

### 配置不符与停用恢复

定义预检（含条件、排期、节点）或状态回读不符时保持禁用。若已启用，先 `+workflow-disable`，以 `+workflow-list --status disabled`、同 ID 的 `+workflow-get` 确认，再修复、重验；期间不得造真实事件。纯定义编辑只免预停用，不免失败处理。

### 条件保存失败与等价回退

原条件一次定向修复、复验仍失败，只再允许一次等价派生字段回退：用可验证文本／布尔字段表达同一谓词，再验条件／定义。不得重复提交同类失败的数值／日期条件或改事件范围、阈值、时间边界、接收人。

先验派生字段创建、计算；无法等价表达、保存或复验仍失败，仅该 Workflow 项标 `blocked` 并禁用。回退一次，不回原条件循环；继续完成不依赖它的交付物。

### 创建幂等与恢复

### 资源与授权异常

- 资源不可访问／日历不匹配：按原身份修授权，不换对象；Workflow 拒绝时报日历上下文／ID 不匹配，不改 ID。

### 能力不支持与常见错误

命令／节点错误按错误速查修正；APIHub 群引用类型按输出引用协议修正，不据此判能力不支持。调结构回流程决策；修复守预算。

### CLI 兼容入口索引（原 lark-base-*.md 引导页）

- `权限场景流程`（`permission.md`）
- `角色配置协议`（`permission-role-config.md`）
- `角色管理命令`（`permission-role-commands.md`）
- `Dashboard 场景流程`（`dashboard.md`）
- `普通图表配置`（`dashboard-chart-config.md`）
- `排序意图、版本边界与验收`（`dashboard-sort.md`）
- `多数据源配置`（`dashboard-multi-source.md`）
- `自定义样式`（`dashboard-style.md`）
- `筛选条件`（`dashboard-filter-conditions.md`）
- `切片器`（`dashboard-slicer.md`）
- `倒计时`（`dashboard-countdown.md`）
- `进度图`（`dashboard-progress.md`）
- `视图组件`（`dashboard-view.md`）
- `文本组件`（`dashboard-block-commands.md`）
- `按钮`（`dashboard-button-binding.md`）
- `联动协议`（`dashboard-linkage.md`）
- `Dashboard 场景流程`（`dashboard.md`）
- `进度图协议`（`dashboard-progress.md`）
- `Dashboard 场景流程`（`dashboard.md`）
- `视图组件协议`（`dashboard-view.md`）
- `Dashboard 场景流程`（`dashboard.md`）
- `Query 选路`（`query.md`）
- `受控回退与对象辅助计算流程`（`query.md`）
- `DSL 协议`（`query-dsl.md`）
- `插件选型`（`field.md`）与`配置、生成流程`（`field.md`）
- `字段插件协议`（`field-extension.md`）
- `配置与实际结果检查`（`field.md`）
- `公式表达式协议`（`field-formula-expression.md`）
- `支持的公式函数`（`field-formula-functions.md`）
- `查找引用配置协议`（`field-lookup-config.md`）
- `字段任务导航、前置与选型`（`field.md`）
- `字段 JSON 结构与转换行为`（`field-config.md`）
- `字段执行与迁移`（`field.md`）
- `字段按需核验`（`field.md`）
- `角色配置 JSON`（`permission-role-config.md`）
- `权限执行与默认策略`（`permission.md`）
- `读取和增量更新`（`permission-role-commands.md`）
- `View 场景流程`（`view.md`）
- `命令`（`view-commands.md`）
- `显示配置`（`view-display.md`）
- `筛选配置`（`view-filter.md`）
- `Workflow 场景流程`（`workflow.md`）
- `JSON 骨架`（`workflow-schema.md`）
- `完整工作流示例与构造说明`（`workflow-examples.md`）
- `触发器`（`workflow-triggers.md`）
- `动作`（`workflow-actions.md`）
- `控制流`（`workflow-control-flow.md`）
- `值类型与条件`（`workflow-values.md`）
- `输出与引用`（`workflow-outputs.md`）
- `Workflow 场景与目标运行态`（`workflow.md`）
- `Workflow JSON 骨架`（`workflow-schema.md`）
- `完整工作流示例与构造说明`（`workflow-examples.md`）
- `值类型与条件`（`workflow-values.md`）
- `输出与引用`（`workflow-outputs.md`）
