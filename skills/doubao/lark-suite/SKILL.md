---
name: lark-suite
description: 飞书/Lark 一体化工作套件：消息与群聊、邮件、日历与会议室、视频会议与妙记、任务与 OKR、在线文档/知识库/原生 Markdown/画板、多维表格、云空间文件、通讯录、审批、考勤，以及原生 OpenAPI 兜底。当用户提到飞书、Lark、Feishu、发消息、回复消息、群聊、话题群、聊天记录、群成员、交互卡片、表情回复、加急、消息分享链接、邮件、起草邮件、草稿、回复邮件、转发邮件、搜索邮件、邮件文件夹、邮件标签、收信规则、自动回复、邮件模板、日程、日历、会议室、忙闲、推荐时段、视频会议、会议记录、纪要、妙记、逐字稿、录制、会中发言、会议聊天、任务、待办、子任务、任务清单、任务智能体、OKR、目标、关键结果、对齐、指标、进展、云文档、在线文档、豆包文档、知识库、知识空间、Wiki、文档节点、原生 Markdown、画板、多维表格、Base、台账、表单、仪表盘、自动化工作流、高级权限、云空间、云盘、上传下载、文件评论、协作者、权限设置、密级标签、版本历史、导入导出、通讯录、open_id、机器人、智能体、个人签名、审批、审批待办、审批实例、审批评论、考勤、打卡、standup、今日安排时使用。边界：不负责本地 Office docx/pptx 编辑与 PDF 转换（走 word/ppt/pdf 技能）、不负责纯本地 Markdown 文件、不负责录音转写与实时同传（走对应录音/媒体技能）、电子表格表内操作走 sheet 技能；部门树遍历与组织架构图由原生 OpenAPI 兜底处理。
---

# Lark Suite（飞书/Lark 一体化工作族）

覆盖飞书/Lark 各业务域的命令入口、参数契约、坑位与权限回退。先按路由表定位产品，再读对应 reference；命令细节、字段表、示例与恢复规则都在 reference 内，本文件只做入口与分流。

## 鉴权与入口前置

- 调用入口为 `lark-cli`，由运行环境提供；本族不内置、不读写任何凭据（token、cookie、key、`.env`、`auth.json`），所需用户访问令牌由平台注入。
- 身份：除产品 reference 明确标注 bot 身份的命令外，统一带 `--as user`；用户语境中的“我”取当前登录用户的 open_id。
- 先确认能力真实存在：不确定命令时跑 `lark-cli <domain> --help`，以 CLI 真实输出为准；禁止凭用户意图自行拼接 `+<verb>` 或猜测参数名。
- 涉及日期/时间字符串与时间戳互转时，用系统工具显式指定目标时区换算，不依赖容器默认时区。

## 通用调用骨架

1. **选 shortcut**：与任务精确匹配的 `lark-cli <domain> +<verb>` 优先；参数不确定先跑该 shortcut 的 `--help`。
2. **查原生 resource**：没有匹配 shortcut 时，逐级 `lark-cli <domain> -h`、`lark-cli <domain> <resource> -h` 发现方法，再 `lark-cli schema <service>.<resource>.<method>` 查看 `--params` / `--data` 参数结构，不猜字段格式。
3. **裸调兜底**：类型化命令都覆盖不了时，用 `lark-cli api <METHOD> /open-apis/<path> --params '{...}' --data '{...}'`；接口规范必须从官方文档确认，不臆造路径与参数。
4. **读取输出**：成功 JSON 在 stdout，`Tip:` 与失败 JSON 在 stderr；用 `--jq` 做投影；`--dry-run` 只预览请求不落库；列表按需 `--page-all` 自动翻页。
5. **写入确认**：删除、公开权限修改、owner 转移、版本删除/回滚、批量移动/覆盖等高风险写操作，先只读列出候选、目标与方案，用户在本轮明确确认后再执行；发信、提单、审批等场景按对应 reference 的确认规则。

## 跨产品路由表

| 用户意图 / 信号 | 先做 | 参考 |
|---|---|---|
| 发消息、回复消息、查/搜聊天记录、建群/话题群、群成员、聊天文件、表情回复、加急、消息分享快照、Feed 置顶/分组、交互卡片 | `lark-cli im ...` | `references/im.md` |
| 起草邮件、存草稿、发送/回复/回复全部/转发、查阅/搜索邮件、文件夹/标签、收件人搜索、收信规则、自动回复、签名、模板、撤回、投递状态、邮件分享到群 | `lark-cli mail ...` | `references/mail.md` |
| 查看/创建/更新/回复日程、参会人、忙闲与推荐时段、预定会议室；已结束会议的纪要/妙记/逐字稿/录制产物；进行中会议的实时发言、聊天、共享文档、会中互动与主持录制 | `lark-cli calendar ...` / `vc ...` / `minutes ...` | `references/calendar-and-meeting.md` |
| 建待办任务、子任务、任务清单、分配成员、附件、提醒/评论；查看/编辑 OKR 周期、目标、关键结果、对齐关系、量化指标、进展记录 | `lark-cli task ...` / `okr ...` | `references/task-and-okr.md` |
| 读写在线文档、按体裁创作、历史版本、插入素材、思维笔记；知识空间/成员/节点层级；Drive 原生 `.md` 的创建/读取/patch/overwrite/diff；画板导出与编辑（Mermaid/PlantUML/SVG/DSL） | `lark-cli docs ...` / `wiki ...` / `markdown ...` / `whiteboard ...` | `references/docs-and-wiki.md` |
| 多维表格：表/字段/记录/视图/表单问卷/仪表盘/自动化工作流/高级权限角色；`/record/` 记录分享链接解析 | `lark-cli base ...` | `references/base-and-sheets.md` |
| 云盘文件/文件夹、上传下载、复制移动删除、标题与元数据、评论与 reaction、协作者/公开权限/密级标签、版本历史、本地文件导入导出、Drive 文件读为 Markdown、云空间 URL 类型与 token 识别 | `lark-cli drive ...` | `references/drive.md` |
| 姓名/邮箱解析 open_id、open_id 反查资料、搜索可见机器人/智能体、修改本人签名/头像/名片背景 | `lark-cli contact ...` | `references/contact.md` |
| 审批待办/已办/实例、搜索审批定义、查看定义详情、发起审批实例、审批评论的查询/创建/回复/编辑/删除 | `lark-cli approval ...` | `references/approval.md` |
| 查询本人考勤打卡记录 | `lark-cli attendance ...` | `references/attendance.md` |
| 现有命令与 reference 都覆盖不了，需从官方文档库挖掘原生 OpenAPI 并裸调 | `lark-cli api ...` + 文档检索 | `references/openapi-explorer.md` |
| 汇总指定日期的日程与未完成待办（开工摘要、standup、今日安排），编排日程与任务并做冲突检测排序 | 组合 `calendar +agenda` 与 `task +get-my-tasks` | `references/workflow-recipes.md` |

## 失败与权限回退

- `missing_scope`、`permission denied`、`not found`、`invalid_parameters`：停止重试，按返回 hint 核对目标对象、身份与可见范围；缺权限走平台现有授权入口，不换身份、不绕拒绝。
- `rate_limit`、`server_error`、临时网络错误：有限退避重试；同一原因只做一次定向修复并检查结果。
- 写入结果不明、超时或部分成功：先 get/list 回查已生效范围，只续做未生效部分，不循环重放整批写入。
- 前置对象不存在就报“未找到 X”，不伪造 `message_id` / `token` / `guid`，也不新建对象顶替查询不到的目标。
- 只读任务不因发现问题自行写入或补数据；业务描述不授权删除、不扩大授权范围。

## 边界与邻居

- 本地 Office `.docx` 写作/修改、PDF 转 Word、Word 模板成稿 → `word` 技能；`.pptx` / slides 本地编辑 → `ppt` 技能；电子表格（sheets）表内单元格、公式、样式 → `sheet` 技能。
- 纯本地 Markdown 文件读写不触发本族；本族只处理飞书云空间中作为普通文件存储的原生 `.md`。
- 录音开启、录音转写、实时同传 → 对应录音/媒体技能，不在本族。
- 部门树遍历、按部门列员工、组织架构图 → 由 `references/openapi-explorer.md` 挖原生接口处理。
- `/page/<token>` 为妙搭应用，不是飞书云文档；`/record/` 记录分享链接走 base 域解析。

## 参考

- `references/im.md` — 消息、群聊、话题、卡片、表情、置顶与分组
- `references/mail.md` — 邮件草稿、收发、回复转发、规则、模板与回执
- `references/calendar-and-meeting.md` — 日程、会议室、忙闲，会议纪要/妙记/录制与会中实时互动
- `references/task-and-okr.md` — 任务/清单/子任务/成员/附件，OKR 周期/目标/KR/对齐/指标
- `references/docs-and-wiki.md` — 在线文档、知识库、原生 Markdown、画板
- `references/base-and-sheets.md` — 多维表格表/字段/记录/视图/表单/仪表盘/工作流/权限
- `references/drive.md` — 云盘文件、评论、协作者与权限、导入导出、版本
- `references/contact.md` — 通讯录解析、机器人搜索、本人资料修改
- `references/approval.md` — 审批待办/实例/定义/评论
- `references/attendance.md` — 本人考勤打卡记录
- `references/openapi-explorer.md` — 未封装原生 OpenAPI 的文档挖掘与 api 裸调兜底
- `references/workflow-recipes.md` — 日程 + 未完成待办摘要编排配方
