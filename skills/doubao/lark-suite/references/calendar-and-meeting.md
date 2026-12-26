# 日历、会议室与视频会议（calendar / meeting / meeting-realtime）

> 什么时候读它：当用户要查看/创建/更新/回复日程、查忙闲与推荐时段、预定会议室，或查询已结束会议的纪要/妙记/逐字稿/录制产物，或在进行中会议里读实时发言、聊天、共享文档、做会中互动/主持/录制操作时读它。

## 本组覆盖

- `lark-calendar` — 日程、参会人、忙闲、推荐时段与会议室预定
- `lark-meeting` — 已结束会议的纪要、妙记、逐字稿、录制产物
- `lark-meeting-realtime` — 进行中会议的实时发言、互动、主持与录制

---

## 成员 `lark-calendar`

_日程、参会人、忙闲、推荐时段与会议室预定_

### 入口说明（原 SKILL.md 正文）

# calendar (v4)

## Shortcuts

| Shortcut | 说明 |
|----------|------|
| `+agenda` | 查看日程安排（默认今天）。调用该工具时，注意保留引用。 |
| ``+meeting``（`lark-calendar-meeting.md`） | 通过日程事件 ID 获取关联的视频会议信息（meeting_id、meeting_note），日程开过视频会议才会有meeting_id,**注意**: 视频会议链接获取走+get命令 |
| ``+create``（`lark-calendar-create.md`） | 创建日程并邀请参会人（ISO 8601 时间） |
| ``+update``（`lark-calendar-update.md`） | 更新既有日程字段，或独立增量添加/移除参会人和会议室；重复性日程/例外必须传 `--apply-to`（详见 `重复性日程操作规范`（`lark-calendar-recurring.md`）） |
| `+delete` | 删除日程；重复性日程/例外必须传 `--apply-to`（详见 `重复性日程操作规范`（`lark-calendar-recurring.md`）） |
| `+freebusy` | 查询主日历的忙闲/RSVP状态/空闲时间段。(**如需预约/推荐时间段**走 `+suggestion`——它综合工作时间、忙碌区间和休息时间推荐。) |
| ``+room-find``（`lark-calendar-room-find.md`） | 针对一个或多个**明确的**时间块查找可用会议室（无明确时间时禁止直接调用，需先走 +suggestion） |
| ``+rsvp``（`lark-calendar-rsvp.md`） | 回复日程（接受/拒绝/待定）；按用户意图选择 `single`（仅此次）或 `all`（全部）；没有「此次及后续」范围，该意图也使用 `all` |
| ``+join-event``（`lark-calendar-join-event.md`） | 凭分享 token 加入日程（分享链接/二维码/分享卡片/RSVP 卡片） |
| ``+suggestion``（`lark-calendar-suggestion.md`） | 根据非明确时间或一段时间范围，推荐多个可用时间块方案 |
| ``+transfer``（`lark-calendar-transfer.md`） | 把日程组织者转让给另一个用户或机器人；不可逆，需 `--yes` |
| ``+list-attendees``（`lark-calendar-list-attendees.md`） | 列出日程的参与人和会议室（支持按 `--type` 过滤：user / resource / chat / third_party） |
| `+meeting-chat-create` | 为日程创建会议群（返回 `meeting_chat_id`）；要求日程在本人主日历、有 WRITER 权限、≥2 名参会人且参会人对访客可见。整条重复性序列共用一个会议群 |
| `+meeting-chat-get` | 查询日程绑定的会议群（返回 `meeting_chat_id`）；未建群时返回 `found:false` 而非报错 |
| `+subscribe` | 订阅指定日历，需提供 `--calendar-id` |
| `+unsubscribe` | 取消订阅指定日历，需提供 `--calendar-id` |

### `+get` — 单日程详情

通过 `calendar_id` + `event_id` 获取**单个日程**详情。

```bash
# calendar_id不传，默认primary
lark-cli calendar +get --calendar-id <calendar_id> --event-id <event_id>
```

日程描述统一使用 `description` 一个字段，按 **Markdown** 富文本处理。读取日程时 `description` 返回 Markdown 富文本（仅有纯文本描述时返回该纯文本）；创建/更新日程时也通过 `--description` 传入 Markdown。

> `+get` 返回不含参会人和会议室。需要参与人视角（用户 / 会议室 / 群 / 三方邮箱）请调用 ``+list-attendees``（`lark-calendar-list-attendees.md`）。

### `+search-event` — 按关键词、时间范围和参会人搜索日程

仅返回基础字段（`event_id`/`summary`/`start`/`end` 等），需要详情请走 `+get`。

```bash
# query 按关键词 可选
# start/end 按时间范围（ISO 8601 或 YYYY-MM-DD）可选
# attendee-ids 按参会人（自动识别 ou_ 用户 / oc_ 群聊 / omm_ 会议室前缀）可选
# organizer-ids 按组织者用户 ID（ou_）可选
# page-token 分页游标，用于继续翻页 可选
# page-size 每页数量，默认 30 可选
lark-cli calendar +search-event --query "周会" --start 2026-04-20 --end 2026-04-27 --attendee-ids "ou_user1,oc_chat1,omm_room1" --organizer-ids "ou_org1" --page-token <page_token> --page-size 30
```

`--attendee-ids` / `--organizer-ids` 的多值语义：**同类型内为 OR（并集）**——只要日程命中列表中的任意一个同类型 ID，就会返回。

- `--attendee-ids "ou_A,ou_B"` = A **或** B 参加的日程（**不是** A 和 B 都参加的）。
- `--organizer-ids "ou_A,ou_B"` = A **或** B 组织的日程。

### `+delete` — 删除日程

```bash
# calendar_id不传，默认primary
lark-cli calendar +delete --calendar-id <calendar_id> --event-id <event_id> --notify=true
```

### `+agenda` — 查看近期日程安排

```bash
# start/end 时间范围（ISO 8601 / YYYY-MM-DD / Unix 秒），均可选；默认当天
# calendar-id 日历 ID（默认primary）可选
lark-cli calendar +agenda --start 2026-03-10 --end 2026-03-17 --calendar-id <calendar_id>
```

注意：
- 已取消的日程自动过滤；无日程时直接告知"日程清空"。
- 时间范围超过 40 天会自动拆分查询并合并结果。

### `+freebusy` — 查询主日历忙闲时段 / 事件 / 公共空闲

`+freebusy` 一个入口承担四种视角：几何计算类（`busy` / `free` / `common_free`）走自动合并；事件维度类（`raw_busy`）保留每条上游日程 + `rsvp_status`。

```bash
# start/end 时间范围（ISO 8601 / YYYY-MM-DD / Unix 秒），均可选；默认当天
# user-id 目标用户 open_id，可重复或用逗号分隔；默认当前登录用户
# type 视角四选一（默认 busy）：
#   busy         每个 user 合并后的忙碌区间（找空档、看忙碌时段）
#   raw_busy     每个 user 的原始日程块 + rsvp_status（数会议、看每个会的 rsvp）
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
#   free         每个 user 在时间窗内的空闲区间（可带 --min-duration 过滤）
#   common_free  所有 user 的共同空闲区间（可带 --min-duration 过滤）
lark-cli calendar +freebusy --start 2026-03-11 --end 2026-03-11 --user-id ou_a,ou_b --type busy
lark-cli calendar +freebusy --start 2026-03-11 --end 2026-03-11 --user-id ou_a,ou_b --type raw_busy
lark-cli calendar +freebusy --start 2026-03-11 --end 2026-03-11 --user-id ou_a,ou_b --type free
# 多人公共空闲时间段（推荐替代手工合并）
lark-cli calendar +freebusy --start 2026-03-11T09:00:00+08:00 --end 2026-03-11T18:00:00+08:00 --user-id ou_a,ou_b --type common_free --min-duration 30m
```

- **`+freebusy` 只适用于查询忙碌/空闲时间段这一事实**。如果目标是"给会议**推荐**一个合适的时间段"（单人或多人），必须优先使用 ``+suggestion``（`lark-calendar-suggestion.md`）——它会综合**工作时间段、忙碌时间段、休息时间段**来推荐，`+freebusy` 只回答"哪些区间空着"，不判断该区间是否适合排会。
- **多人公共空闲**：只想拿"哪些区间共同没被占"→ `--type common_free [--min-duration <dur>]`；想拿"推荐的会议时间段"→ 走 `+suggestion`。
- **请假说明**：`+freebusy` 与 `+suggestion` 的 `data.timeoff_events` 列出当前用户可见的请假块（`user_id` / `start_time` / `end_time` / `summary` / `event_id`）。不要把合并后的 `busy` 区间整体当作请假，也不要根据其他日程标题自行推断请假。

## 前置条件路由

> **更新/删除先判断是否重复性日程**：若操作对象是重复性日程，必须先读 `重复性日程操作规范`（`lark-calendar-recurring.md`），并在用户未明确范围时先确认「仅此次/全部/此次及后续」（不要默认仅此次），再按下表进入具体操作流程。

| 场景 | 前置要求 |
|------|----------|
| 预约日程/会议、调整时间、查会议室 | 先读 `lark-calendar-schedule-meeting.md` |
| 仅编辑字段（标题/描述）或增删参会人 | 先定位 `event_id`，再读 `lark-calendar-update.md` |
| 调用任何 Shortcut | 先读其对应 reference 文档 |

## 写操作反馈

## 核心概念

- **日程实例（Instance）**：重复性日程展开后的具体时间实例。「仅此次」操作时使用具体实例的 `event_id`；「全部」或「此次及后续」操作时需对原重复性日程操作（使用原日程 `event_id`），并按需处理例外。
- **重复性日程例外（Exception）**：对重复性日程某次实例做过「仅此次」编辑后产生的独立日程（拥有独立 `event_id`）。删除/更新「全部」时必须同时处理例外，否则例外会残留。
- **全天日程（All-day Event）**：只按日期占用、没有具体起止时刻的日程，结束日期是包含在日程时间内的。
- **请假日程的历史忙闲行为**：`data.timeoff_events` 返回的可见请假块以 `summary` 描述实际请假范围（如「休假中（上午） / 0.5-Days Time off」），但日程起止时间及忙闲块可能仍覆盖整天，忙闲计算与时间推荐也按该占用范围处理。这是已知历史行为，遇到 `summary` 与时间范围不一致时无需视为异常。
- **时间块 vs 时间范围**：时间块是具体确定的连续时间段（如 `14:00~15:00`），时间范围是泛指（如"今天下午"）。`+room-find` 必须基于确定时间块，不能基于模糊范围。
- **会议室（Room）**："room"不是"房间"，是"会议室"。会议室是日程的一种参与人（resource attendee），不能脱离日程单独预定。面向用户的动作文案统一表述为"预订/预定会议室"，严禁缩写为"订房/订房间/订个房"等口语说法。
- **日程会议 ID（Meeting ID）**：日程的历史视频会议 ID，在日程上开过视频会议才会有。
- **日程分享链接 vs 会议链接**：两者是不同事物，不可混用。
  - 日程分享链接：`https://<domain>/calendar/share?token=<token>`，指向日程本身，用于分享日程详情。**分享日程给某个人、某个群或粘贴到文档中，需要的都是这个日程分享链接（通过 `calendar events share_info` 获取），不是 applink**；禁止自己拼接 applink 或用 applink 代替。
  - 会议链接：`https://<domain>/j/<number>`，指向视频会议入口；同一重复性日程序列的所有实例共用同一个会议链接。

## 术语映射

明确要求「订阅/退订/取消订阅日历」时，对象是日历容器（`calendar_id`），用 `+subscribe` / `+unsubscribe`，不要映射成日程操作。

## 意图路由

| 用户意图 | 路由到 |
|----------|--------|
| 查询过去的会议（"昨天的会议""上周的会"）/今天有哪些会议 / 当前正在开的会议 | 先读 `日程与视频会议的关系`（`lark-calendar-meeting-relation.md`） |
| 未来的会议 / 明天/下周的会议 | 本 skill：视频会议不存在于未来，等价于查日程 |
| 按关键词搜索日程 | 本 skill（`+search-event`） |
| 从日程获取关联的视频会议 ID 或用户绑定的会议纪要文档 | 本 skill（``+meeting``（`lark-calendar-meeting.md`）） |
| 查看日程的参会人 / 会议室（含 `--type resource` 只看会议室） | 本 skill（``+list-attendees``（`lark-calendar-list-attendees.md`）） |
| 把日程分享给某人 / 群 / 粘贴到文档 | 本 skill：先 `calendar events share_info` 取**日程分享链接**，再走 [lark-im](im.md) 发送或粘贴该链接；**分享日程给某个人、某个群或粘贴到文档中，需要的都是日程分享链接，不是 applink**，不要自己拼接或用 applink 代替 |
| 从日程进一步拿 AI 智能纪要 / 逐字稿 / 妙记产物 | 先 `+meeting` 取 `meeting_id`，再进入 [`lark-meeting`](calendar-and-meeting.md)：[`vc +detail`](calendar-and-meeting.md) → [`note +detail`](calendar-and-meeting.md) / [`minutes +detail`](calendar-and-meeting.md) |
| 预约/改约日程、调整时间、添加/更换会议室、查会议室 | 先判断新建 vs 编辑，再进入 `schedule-meeting 工作流`（`lark-calendar-schedule-meeting.md`） |
| 仅编辑日程字段（标题/描述）或增删参会人（不涉及时间和会议室） | 先定位 `event_id`，再读 `+update`（`lark-calendar-update.md`） 执行变更 |
| 编辑/删除重复性日程（「改这个重复日程」「删掉后面的」「全部取消」等） | 先读 `重复性日程操作规范`（`lark-calendar-recurring.md`）；`+update` / `+delete` 均通过 `--apply-to=single|all|this-and-following` 指定范围 |
| 回复日程（「接受/拒绝/待定」「整个重复日程全部回复」等） | 读 `+rsvp`（`lark-calendar-rsvp.md`）；范围不确定时直接使用 `--apply-to=all`，无需确认；「仅此次」→ `single`，「全部」→ `all`；因 RSVP 没有「此次及后续」范围，该意图也使用 `all` |
| 转让日程组织者（「把这个日程交给 XX」「组织者改成 XX」「这个会转给我」） | 读 `+transfer`（`lark-calendar-transfer.md`）；`--to-user-id` 传接收用户或机器人的 open_id |

## 任务类型分流

处理"预约/改约日程、添加/移除参会人、添加/更换会议室、调整时间"时，必须先判断新建 vs 编辑：

- **编辑已有日程的强信号**：用户提到已存在的日程锚点（标题、时间段、`这个日程`、`这场会`）并表达修改动作（添加、移除、改到、换会议室、调整时间）。默认走编辑流，绝不能按新建处理。
- **新建日程**：用户表达新增意图（"新约一个会""创建一个日程""安排一次会议"），且没有指向既有日程的修改动作。

## 时间推断规范

- **星期的定义**：周一是一周的第一天，周日是最后一天。计算"下周一"等相对日期时，基于当前真实日期推算。
- **一天的范围**：用户提到"明天""今天"等泛指某天时，时间范围应覆盖整天，不要自行缩减。
- **历史时间约束**：不能预约已经完全过去的时间。唯一例外是"跨越当前时间"的日程（开始在过去、结束在未来）。

## 会议室规则

- 凡是"预定/查询/搜索可用会议室"，都必须进入 `schedule-meeting 工作流`（`lark-calendar-schedule-meeting.md`），会议室参数规范详见 `+room-find`（`lark-calendar-room-find.md`）。
- `+room-find` 的时间输入必须是确定时间块，不能是时间区间搜索。
- 用户仅要求"查会议室"但未提供明确时间时，必须先调用 `+suggestion` 获取可用时间块，再将时间块交给 `+room-find`。严禁猜测时间盲目调用。
- 编辑已有日程时，"添加会议室"默认是增量语义，保留已有会议室；只有用户明确说"更换会议室""移除会议室"时才删除旧会议室。

## API Resources

```bash
# 通用调用格式
lark-cli calendar <resource> <method> [flags]

# 查询用户主日历
lark-cli calendar calendars primary
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 返回形如 {{domain}}/calendar/share?token=<token> 的分享链接，不是 applink；直接把该链接发给对方（对方可凭链接中的 token 走 +join-event 加入）
lark-cli calendar events share_info --calendar-id <calendar_id> --event-id <event_id>
# 删除日程
lark-cli calendar events delete --calendar-id <calendar_id> --event-id <event_id>
```

> `calendar_id` 可以直接传 `primary`，代表当前登录用户的主日历 ID。

### 查询资源的方法列表以及方法的使用方式

- 列出某资源下的方法：`lark-cli calendar <resource> -h`
- 查看方法的cli flag：`lark-cli calendar <resource> <method> -h`
- 查看方法API参数：`lark-cli schema calendar.<resource>.<method>`

`<resource>` 为 `calendars`（日历本身）/ `events`（日程）/ `event.attendees`（参与人）/ `freebusys`（忙闲）。例：`lark-cli schema calendar.events.delete`。

## 常用其他域命令

```bash
# 批量搜索多个用户，更多参数详见 lark-contact
lark-cli contact +search-user --queries "<q1>,<q2>"

# 搜索群聊，更多参数详见 lark-im
lark-cli im +chat-search --query <query>
```

## 不在本 skill 范围

- 查询过去的视频会议记录 → [lark-meeting](calendar-and-meeting.md)
- 待办任务管理 → [lark-task](task-and-okr.md)
- 通讯录 → [lark-contact](contact.md)
- 即时通讯 → [lark-im](im.md)
- 会议室物理设施管理 → 管理员后台

**注意（强制性）：**
- 涉及日期（时间）字符串与时间戳的相互转换时，务必调用系统命令或脚本代码等外部工具进行处理，以确保转换的绝对准确；换算**禁止依赖容器默认时区**（常为 UTC，会导致 8 小时偏移），必须显式指定目标时区。违者将导致严重的逻辑错误！

### 源文件 `references/lark-calendar-create.md`

# calendar +create

## 推荐命令

```bash
# 创建日程 + 邀请参会人（ISO 8601 时间）
lark-cli calendar +create \
  --summary "产品评审" \
  --start "2026-03-12T14:00+08:00" \
  --end "2026-03-12T15:00+08:00" \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --attendee-ids ou_aaa,ou_bbb
lark-cli calendar +create \
  --summary "午餐" \
  --start "2026-03-12T12:00+08:00" \
  --end "2026-03-12T13:00+08:00"
lark-cli calendar +create --summary "..." --start "..." --end "..." \
  --calendar-id cal_xxx
```

| 参数 | 必填 | 说明 |
|------|------|------|
| `--summary <text>` | 否 | 日程标题。注意：标题中不应该出现时间、地点、人物信息 |
| `--start <time>` | 是 | 开始时间（ISO 8601，**必须带时区偏移**，如 `2026-03-12T14:00+08:00`；不带偏移会按进程时区解析致偏移） |
| `--end <time>` | 是 | 结束时间（ISO 8601，**必须带时区偏移**） |
| `--description <markdown>` | 否 | 日程描述，统一使用此字段，格式为 **Markdown**。提供会议议程、活动内容、注意事项或链接等。支持加粗、斜体、下划线（`<u>...</u>`）、删除线、链接 `[文本](url)`、标题（`# ` 到 `### `，最多三级）、引用（`> `）、有序/无序列表、GFM 表格（`\| 列1 \| 列2 \|` + 分隔行 `\| --- \| --- \|`）、以及图片 `![图片名](图片URL)`（标准 Markdown 图片语法：远程 URL 原样使用；**本地图片路径**（相对路径、且位于当前工作目录内）会自动上传到云盘并在端上内联渲染——绝对路径或工作目录之外的路径会报错；端上已有图片读回为 Markdown 图片）。飞书文档 URL（直接粘贴裸链接，或写成 `[文本](url)`）会自动解析为内联文档，端上展示文档标题而非裸链接。支持 `@文件路径` 或 `-`（stdin）读取。**禁止**用 `***文本***` 同时表示加粗+斜体（端上会残留 `*`）；应嵌套书写，如 `**<u>*~~文本~~*</u>**` 或 `*<u>**~~文本~~**</u>*`。|
| `--attendee-ids <id_list>` | 否 | 参与人 ID 列表（逗号分隔）。支持用户（`ou_`）、群组（`oc_`）和会议室（`omm_`）。AI 提取时请务必保留对应前缀。bot 可作为合法参会人，无需剔除 |
| `--calendar-id <id>` | 否 | 日历 ID（省略则使用主日历） |
| `--rrule <rrule>` | 否 | 重复日程的重复性规则，规则设置方式参考rfc5545。示例值："FREQ=DAILY;INTERVAL=1;UNTIL=<具体日期>" |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

> 当用户表达'每周 X'、'每周重复'、'连续 N 周'时，必须使用 rrule 创建重复性日程，而非创建多个独立日程
> `--description` 行内同时加粗和斜体时，**禁止**写 `***文本***`（端上会残留 `*`）；必须让 `**` 与 `*` 各自成对嵌套，例如 `**<u>*~~文本~~*</u>**` 或 `*<u>**~~文本~~**</u>*`。
> 失败保护：若添加参会人失败（如 open_id 错误），CLI 会自动删除刚创建的空日程（回滚，不通知参会人）。

## 高级用法（完整 API 命令）

`+create` 覆盖：日程标题、描述、开始/结束时间（含时区）、rrule、参会人（用户 `ou_` / 群 `oc_` / 会议室 `omm_` / 外部邮箱）。

`+create` 会自动写入并**无法通过 shortcut 关闭或修改**的默认值：
- `vchat.vc_type = vc`（含飞书视频会议）
- `reminders = [{"minutes": 5}]`
- `free_busy_status = busy`
- `attendee_ability = can_modify_event`

需要覆盖上述任一默认值，或使用 `+create` 未暴露的字段（如 `location`、`visibility`、自定义 `reminders`、自定义 `attendee_ability`、自定义 `free_busy_status`、全天日程（通过 `start_time.date`/`end_time.date`）、附件、颜色、会议室审批 `approval_reason`、参与人可选参加 `is_optional` 等）时，**直接使用完整 API 一次建成**。

**不要先 `+create` 再用完整 API patch 补齐**：`+create` 会立即向参会人发送通知，二次修改会造成可见的字段/通知抖动，且中间失败没有自动回滚。

```bash
lark-cli schema calendar.events.create        # 查完整字段定义
lark-cli calendar events create --calendar-id <CALENDAR_ID> --data '{...}'
```

> 完整 API 命令的时间参数是 **Unix 秒字符串**（非 ISO 8601）。换算时**禁止依赖容器默认时区**（常为 UTC，会导致 8 小时偏移），必须显式指定目标时区。
> 全天日程的开始日期和结束日期必须分别是日程开始的第一天和结束的最后一天；单日全天日程两者相同。

## 参会人类型

| `type` | `user_id` 格式 | 说明 |
|--------|---------------|------|
| `user` | `ou_xxx`（open_id） | 飞书用户 |
| `group` | `oc_xxx` | 飞书群组 |
| `resource` | `omm_xxx` | 会议室 |
| `third_party` | 邮箱地址 | 外部参会人 |

> 这是**写入操作** -- 执行前必须确认用户意图。

## 参考

### 源文件 `references/lark-calendar-join-event.md`

# calendar +join-event

## 命令

```bash
# 当前登录用户加入日程
lark-cli calendar +join-event --token <token>
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--token <token>` | **是** | 分享 token，加入的唯一入参（别名 `--share-token`）。|

## token 从哪来

| token 类型 | 承载来源 | 取值 |
|-----------|---------|------|
| 链接类 | 分享链接 / 二维码 | 链接 `{{domain}}/calendar/share?token=<token>` 里的 `token` |
| 卡片类 | 分享卡片 / RSVP 卡片 | 从 IM 日程分享卡片或 RSVP 卡片消息解析出的日程分享 token |

- **分享链接**：直接取 URL query 里的 `token` 值传入；无需解析日程字段。例如 `{{domain}}/calendar/share?token=29f762bdmsbd82ce9` → `--token 29f762bdmsbd82ce9`。
- **二维码**：先用 OCR/扫码解析成分享链接，再取其中的 `token`——CLI 不承接二维码图像，只承接解析后的链接 token。
- **卡片**：token 落在卡片消息 content（分享卡片 `SHARE_CALENDAR_EVENT`、RSVP 卡片 `GENERAL_CALENDER`）；RSVP 卡片被转发后退化为分享卡片，同样可加入。

## 重复性日程

- 分享的是**原重复性日程**（`{event_uid}_0`）：加入的是**整个序列**（含例外）。
- 分享的是某个**例外**（`originalTime > 0` 的单次实例）：只加入这**一个例外日程**。

## 参考

- `lark-calendar-rsvp`（`lark-calendar-rsvp.md`） -- 已在日程中时回复接受/拒绝/待定（≠ 加入）

### 源文件 `references/lark-calendar-list-attendees.md`

# calendar +list-attendees

## 命令

```bash
# 查看指定日历（默认primary）下某日程的全部类型参与人和会议室
lark-cli calendar +list-attendees --calendar-id <calendar_id> --event-id <event_id>

# 只看会议室
lark-cli calendar +list-attendees --event-id <event_id> --type resource
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli calendar +list-attendees --event-id <event_id> --type user --type resource
# 分页续拉（由调用方基于 has_more / page_token 决定是否再调一次）
lark-cli calendar +list-attendees --event-id <event_id> --page-size 100 --page-token <page_token>
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--event-id <id>` | **是** | 目标日程 ID |
| `--calendar-id <id>` | 否 | 日历 ID，省略则使用主日历（`primary`） |
| `--type <type>` | 否 | 按 attendee 类型过滤；可重复或逗号分隔。枚举：`user` / `resource` / `chat` / `third_party`。留空返回全部类型|
| `--page-size <n>` | 否 | 上游分页大小；默认 `20`|
| `--page-token <token>` | 否 | 上游分页游标，来自上一次返回的 `page_token` |

## 提示

- `type=chat` 的群参与人**不返回 `rsvp_status`**（群本身没有群级 RSVP 状态）。需要群成员的 RSVP 请走原生 OpenAPI。

### 源文件 `references/lark-calendar-meeting-relation.md`

# 日程与视频会议的关系

## 核心概念

- **视频会议（VC Meeting）**：实际发生过的一次通话，`meeting_id` 只有真正发起后才存在。

| 场景 | `event_id` | `meeting_id` | 备注 |
|------|:---:|:---:|------|
| 日程发起了视频会议 | ✓ | ✓ | 一个日程可发起多次通话，产出多个 `meeting_id` |
| 日程未开视频会议 | ✓ | ✗ | 线下会议 / 私人时间块 |
| 即时视频会议 | ✗ | ✓ | 无日程绑定 |

## 意图 1：查询当前正在开的会议

```bash
# 1. 当前时间的日程
lark-cli calendar +agenda --start <now> --end <now>

# 2. 用户已加入的视频会议
lark-cli vc +meeting-list-active
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 3. 步骤 1 每个日程回查关联 meeting_id
#    输出是 event_id → meeting_id 映射；后续所有交叉都按 meeting_id 匹配
#    （vc +meeting-list-active / vc +detail 结果的 id 字段即 meeting_id，无 event_id）
lark-cli calendar +meeting --event-ids <event_id1>,<event_id2>
#    仅对「步骤 3 非空 meeting_id 且不在步骤 2 里」的调用
#    end_time 为空或 <= start_time → 仍在进行；否则已结束
lark-cli vc +detail --meeting-ids <meeting_id1>,<meeting_id2>
```

1. **当前用户正在参与的会议**（`meeting_id` 命中步骤 2）
   - **即时会议**（无关联 `event_id`）：仅展示视频会议信息。
   - **日程会议**（能与步骤 3 的 `event_id` 关联）：展示日程信息 + 视频会议信息。
2. **当前正在视频会议的日程（用户未加入）**：日程有 `meeting_id`、步骤 4 判定仍在进行、但不在步骤 2 里。展示日程信息 + 视频会议信息。
3. **当前正在进行中的日程（视频会议已结束）**：日程仍在时间窗内、有 `meeting_id`，但步骤 4 判定已结束。展示日程信息 + 视频会议信息（标注「已结束」）。
4. **当前正在进行中的日程（未开启视频会议）**：日程仍在时间窗内，步骤 3 回查无 `meeting_id`。仅展示日程信息。

## 意图 2：查询未来的会议

```bash
# 二选一：无关键词 → +agenda；有关键词 → +search-event
lark-cli calendar +agenda --start <future_start> --end <future_end>
lark-cli calendar +search-event --query <keyword> --start <future_start> --end <future_end>

# 禁用：vc +search 对未来返回空，容易被误判「没有会议」
# lark-cli vc +search --start <future> --end <future>   ← 不要这样做
```

## 意图 3：查询过去的会议

```bash
# 1. 过去的视频会议（含即时会议——仅查日程会漏掉）
lark-cli vc +search --start <past_start> --end <past_end>

# 2. 过去的日程
lark-cli calendar +agenda --start <past_start> --end <past_end>
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 3. 步骤 2 每个日程回查 meeting_id，构建 meeting_id → event_id 映射
#    遍历步骤 1 每条结果，用其 id 字段（即 meeting_id）查此映射：
#    命中 → 日程视频会议；未命中 → 无日程的即时会议
lark-cli calendar +meeting --event-ids <event_id1>,<event_id2>
```

1. **无日程的即时视频会议**：步骤 1 里找不到关联 `event_id`。仅展示视频会议信息。
2. **日程视频会议**：日程 + 关联 `meeting_id`。同时展示日程信息和视频会议信息。
3. **未开视频会议的日程**：日程存在但步骤 3 回查无 `meeting_id`。仅展示日程信息。

## 常见判断路径

| 用户输入 | 动作 |
|----------|------|
| 只给了「会议标题」 | 不确定是日程标题还是即时会议标题，**同时**查 `calendar +search-event --query <标题>` 与 [`lark-meeting`](calendar-and-meeting.md) 的 `vc +search --query <标题>`，交叉后按上述意图分流 |
| 直接给了 `meeting_id` | 直接进入 [`lark-meeting`](calendar-and-meeting.md)，跳过日程 |
| 相对锚点（「今天下午 3 点那个会」） | 先 `+agenda` 定位日程，再按意图 1 或 3 判断 |
| 过去锚点（「昨天开的会」） | **禁止只查 `+agenda`**——必须同时查 `vc +search`，否则漏掉即时会议 |
| 未来锚点（「明天下午的会」） | 只查日程，不查 `vc +search`（未来永远返回空） |

### 源文件 `references/lark-calendar-meeting.md`

# calendar +meeting

通过日程 ID（`event_id`） 获取关联的视频会议信息（`meeting_id`、`meeting_note`）。只读。

## 命令

```bash
# 单个 / 批量（逗号分隔，最多 50 个）
lark-cli calendar +meeting --event-ids <event_id1>,<event_id2>

# 默认使用主日历，需要时显式传 --calendar-id
lark-cli calendar +meeting --event-ids <event_id> --calendar-id <calendar_id>
```

## 输出字段

| 字段 | 说明 |
|------|------|
| `event_id` | 日程 ID |
| `meeting_id` | 关联的视频会议 ID |
| `meeting_note` | 用户主动绑定到日程的纪要文档 Token（`MeetingNotes`，由用户在日程页手动添加；）。**与会中产生的 AI 智能纪要 `note_doc_token` 是两份不同文档**，要拿 AI 纪要请继续走 `vc +detail` → `note +detail`。 |

## 引用要求

## 下游链路

`calendar +meeting` 只把日程 ID 翻译为 `meeting_id` / `meeting_note`，要拿会中产生的产物（AI 智能纪要、逐字稿、妙记）需继续调用：

```bash
# 1. meeting_id → note_id + minute_token（同一会议两份产物，可能各自为空）
lark-cli vc +detail --meeting-ids <meeting_id>

# 2a. note_id → 纪要文档 token（note_doc_token / verbatim_doc_token / shared_doc_tokens）
lark-cli note +detail --note-id <note_id>
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 2b. minute_token → 妙记 AI 产物（按需获取，不传不返回任何 AI 内容）
lark-cli minutes +detail --minute-tokens <minute_token> --summary --todo --chapter --keyword --transcript
# 3. 任意文档 token（meeting_note / note_doc_token / verbatim_doc_token / shared_doc_token）→ 正文
lark-cli docs +fetch --api-version v2 --doc <doc_token> --doc-format markdown
```

### 源文件 `references/lark-calendar-recurring.md`

# 重复性日程操作规范

重复性日程/例外的编辑和删除必须显式指定操作范围。相关命令：

- `lark-cli calendar +delete` — 删除日程；重复性日程/例外必须传 `--apply-to`。
- `lark-cli calendar +update` — 更新日程；重复性日程/例外必须传 `--apply-to`。

> **破坏性操作闸（Destructive Confirmation Gate）：** 用户未明确操作范围时，必须先向用户确认。`+delete`、以及 `+update` 中会通知参会人或不可逆的写操作执行前，**即使目标 event_id 和 `--apply-to` 都已明确，Agent 也必须等待用户确认**。

## `--apply-to` 与日程类型的匹配矩阵

先记住四种日程类型：**普通日程（Normal）**、**重复性日程本体（Master）**、**重复性日程实例（Instance）**、**重复性日程例外（Exception）**。四种类型允许的 `--apply-to` 组合如下（❌ = 传入即报错）：

| 日程类型 | event_id 形状 | `single` | `all` | `this-and-following` |
|----------|--------------|:--------:|:-----:|:--------------------:|
| Normal（普通日程）          | `{uid}_0`（无 rrule） | 隐含默认 | ❌ | ❌ |
| Master（重复性日程本体）    | `{uid}_0`（有 rrule） | ❌ | ✅ | ❌ |
| Instance（重复性日程实例）  | `{uid}_{ts>0}`，`is_exception=false` | ✅ | ✅ | ✅ |
| Exception（重复性日程例外）| `{uid}_{ts>0}`，`is_exception=true`  | ✅ | ✅ | ❌（Exception 已占据该时间位，需改传另一个未被独立化的 Instance id 作为分割点） |

三个 `--apply-to` 的含义与影响面：

| 值 | 语义 | 影响面 |
|----|------|--------|
| `single` | 只操作当前这一次 | 只改/删传入的这一个 event_id 本身；例外不动其它例外，实例不动整个序列 |
| `all` | 操作整条重复性序列 | Master 本体 **和** 所有例外都会被处理（时间变更时例外先被删除，其它字段则会同步 PATCH 到每个例外） |
| `this-and-following` | 从「起始实例」起截断并新建后续序列 | 用 UNTIL 截断 Master、删除起始实例起的所有未来例外、以起始实例的时间为起点 创建 一条新序列继承 Master 的默认字段 |

## 关键概念

- **event_id 结构**：`event_id` 的格式为 `{event_uid}_{originalTime}`。`originalTime = 0` 表示 Master 或 Normal；`originalTime > 0` 表示某一次在原序列中本来的时间戳（Unix 秒）。因此 `{event_uid}_0` 即为重复性日程本体的 `event_id`。
- **Master（重复性日程本体）**：携带 `rrule` 的日程本体，`event_id` 形如 `{event_uid}_0`。序列的所有默认属性（标题、时间、rrule、描述、参会人等）都挂在本体上。
- **Normal（普通日程）**：不携带 `rrule`，`event_id` 也是 `{event_uid}_0`，但没有序列概念。只能用 `--apply-to=single`（可省略）。
  - **Instance（实例）**：由 rrule 展开出来的「虚拟」发生点，本身不落库。`event_id` 形如 `{event_uid}_{originalTime}`（`originalTime > 0`），是从 `+agenda` / `+search-event` 返回的可寻址标识。**从未被单独编辑过**——所有属性都从 Master 继承而来。在 API 层可以对 Instance id 发 GET，但对它发写操作时（操作此次），会先把它「实体化」成一条 Exception。
  - **Exception（例外）**：某个 Instance 被显式修改（改时间、改标题、改参会人等）或被显式删除标记后落库产生的**独立日程**。`event_id` 形状与 Instance 完全一样（`{event_uid}_{originalTime}`），肉眼**无法**区分——唯一可靠的判据是 `calendar +get` 返回的 `is_exception=true`（Instance 为 false）。Exception 已经脱离 Master 的字段继承，是一份可独立编辑/删除的实体。
  - **一句话总结**：Instance 是 rrule 展开出来的「占位符」，Exception 是「已经被独立化的实例」。判断当前 event_id 是哪种，先跑 `+get` 看 `is_exception`。

## 前置步骤（所有范围通用）

1. 通过 `+agenda` 或 `+search-event` 定位到目标日程 / 实例，拿到 `event_id`。
   - `event_id` 后缀 `_0` 且无 `recurrence` → Normal；
   - `event_id` 后缀 `_0` 且有 `recurrence` → Master；
   - `event_id` 后缀 `_{数字>0}` 且 `is_exception=false` → Instance；
   - `event_id` 后缀 `_{数字>0}` 且 `is_exception=true` → Exception。
   - 需要精确判断时跑 `calendar +get` 看 `recurrence` 和 `is_exception` 字段。
3. **与用户确认 `--apply-to` 范围（未明确一律先问，禁止默认）**。

## 常见命令

### 删除

```bash
# 删除此次（例外或instance）
lark-cli calendar +delete --event-id <uid_originalTime> --apply-to single

# 删除全部（主日程 id 或任意 例外/instance id）
lark-cli calendar +delete --event-id <uid_originalTime> --apply-to all
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 删除此次及后续（必须传具体instance id）
lark-cli calendar +delete --event-id <uid_originalTime> --apply-to this-and-following
```

### 更新

```bash
# 编辑此次（单个实例 / 例外）
lark-cli calendar +update --event-id <uid_originalTime> --apply-to single --summary <summary>

# 编辑全部（主日程 id 或任意 例外/instance id）
lark-cli calendar +update --event-id <uid_originalTime> --apply-to all --summary <summary>
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli calendar +update --event-id <uid_originalTime> --apply-to all --start <start> --end <end>
# 编辑此次及后续：截断主日程 + 删未来例外 + 创建新序列
lark-cli calendar +update --event-id <uid_originalTime> --apply-to this-and-following --summary <summary>
```

## 语义细则

- **`--apply-to=all` 时的字段传播**：只把用户本次显式传的 flag 应用到每个例外和主日程。例外原本自定义过的其他字段（例如自己的描述）保持不变。
- **`--apply-to=this-and-following` 的字段继承**：新创建的日程从原主日程继承 summary、description、rrule、start/end（用起始实例的时间）、vchat/reminders/location/visibility；用户任何显式传的 flag 优先。
- **`--start/--end` 变更**：`all` 场景下，例外会被删除（原始占位已无意义），主日程再 PATCH；`this-and-following` 场景下，`--start/--end` 传了会作为新序列的时间，否则用起始实例的时间。
- **参会人**：`this-and-following` 创建新序列时，若传了 `--add-attendee-ids`，会额外 添加attendees 到新序列；`--remove-attendee-ids` 会从新序列的参与人列表移除。

### 源文件 `references/lark-calendar-room-find.md`

# calendar +room-find

针对一个或多个时间块查找/搜索可用会议室。会议室是日程的一种资源型参与人，不能脱离日程单独预定。

## 适用场景

## 命令

```bash
lark-cli calendar +room-find \
  --slot "2026-03-27T14:00:00+08:00~2026-03-27T15:00:00+08:00" \
  --slot "2026-03-27T16:00:00+08:00~2026-03-27T17:00:00+08:00" \
  --attendee-ids "ou_xxx,ou_yyy" \
  --city "北京" \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --building "学清嘉创大厦B座" \
  --floor "F2" \
  --event-rrule "FREQ=DAILY;INTERVAL=1"
```

### 批量会议室名称查询

当用户想在一组编号会议室中挑选可用会议室时，可用英文逗号拼接多个会议室名称传入 `--room-name`：

```bash
# 场景：帮我约一个 16~20 号之间的会议室
lark-cli calendar +room-find \
  --slot "2026-03-27T14:00:00+08:00~2026-03-27T15:00:00+08:00" \
  --room-name "16,17,18,19,20"
```

```bash
# 场景：查找 木星 或 火星 会议室
lark-cli calendar +room-find \
  --slot "2026-03-27T14:00:00+08:00~2026-03-27T15:00:00+08:00" \
  --room-name "木星,火星"
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--slot <start~end>` | 是 | 期望查询的时间块，格式需遵循 `开始时间~结束时间`。若存在多个候选时间块，可重复传入此参数。 |
| `--city <text>` | 否 | 会议室所在城市强约束。**仅当**用户明确说出具体城市（如北京、上海）时才提取，**严禁**根据园区或楼宇名称自行联想或补全。 |
| `--building <text>` | 否 | 会议室所在楼宇强约束，承载城市以下、楼层以上的办公区/园区/楼栋描述。|
| `--floor <text>` | 否 | 仅用于筛选会议室所在楼层。应先做归一化，再传递规范值；例如 `2楼` / `二楼` / `2F` 统一为 `F2`。注意：此参数只筛选楼层，不可混入区域定位（如“A区”）或具体会议室号。 |
| `--room-name <text>` | 否 | 会议室名称约束，支持以**英文逗号**分隔传入多个名称。仅当用户明确提到会议室专名、会议室号或编号区间时使用。 |
| `--min-capacity <n>` | 否 | 会议室最小容纳人数。当用户明确参会人数或提出“至少容纳N人”等要求时，提取数字放入此参数，必须为正整数。 |
| `--max-capacity <n>` | 否 | 会议室最大容纳人数。用于过滤过大空间，必须为正整数。 |
| `--attendee-ids <id_list>` | 否 | 参会对象 ID 列表。支持用户 ID（`ou_` 前缀）和群组 ID（`oc_` 前缀），多个 ID 以逗号分隔。**不要传入 bot 的 open_id**：bot 是虚拟身份，不占会议室席位、无会议室偏好，传入只会干扰推荐结果。 |
| `--event-rrule <rrule>` | 否 | 重复日程的重复性规则，规则设置方式参考rfc5545。**【⚠️注意：系统绝对不支持 COUNT，如需限制重复次数，必须转为 UNTIL】**。示例值："FREQ=DAILY;INTERVAL=1" |
| `--timezone <tz>` | 否 | 对话中明确提及的预约日程所使用的时区（默认取用户设备时区，例如 `Asia/Shanghai`） |

## 规则

- 构造 `--attendee-ids` 前，先剔除 bot 参会人：bot 不占席位、无偏好，不应参与会议室推荐。
- 多个 `--slot` 会由 CLI 内部并发调用单时间块接口，再聚合成一次输出
- `+room-find` 的时间输入必须是**确定时间块**，不是时间区间搜索。
- 如果是重复性日程，必须校验返回中的 `reserve_until_time`（该会议室最晚可预约时间）是否覆盖 `event-rrule` 对应的重复范围。
- `--city` 仅在用户明确说出城市时才提取；不要仅凭 `望京办公室`、`漕河泾园区`、`南山办公室` 这类位置名自动补城市。
- 若已经提取了 `--city`，则 `--building` 中不要再重复携带城市前缀。例如用户说 `北京学清嘉创大厦B座` 时，应提取为 `--city "北京"` 与 `--building "学清嘉创大厦B座"`，不要把 `北京学清嘉创大厦B座` 原样整体传入 `--building`。
- 同一语义槽位只保留一个规范值。例如用户说“2楼”，应转换为 `--floor "F2"`；**禁止**同时传 `2楼 F2` 这类重复楼层信息。
- 参数归类顺序应为：`city/building/floor` > `floor + room-name` 复合表达 > `room-name`。若短词更像楼层/区域定位（如 `2L`、`2F`），优先落到 `--floor`，不要默认落到 `--room-name`。像 `学清2层` 这种表达，通常拆为 `--building "学清"` 与 `--floor "F2"`。
- 对会议室名要做轻量归一化：`木星会议室` 应提取为 `--room-name "木星"`；`会议室 02` / `02会议室` 应提取为 `--room-name "02"`。
- 当用户表达"帮我约 XX 到 YY 号之间的会议室"或一次提及多个会议室名称时，应将所有目标名称用英文逗号拼接传入 `--room-name`。例如：
  - "帮我约 16~20 号的会议室" → `--room-name "16,17,18,19,20"`
  - "查下木星和火星是否有空" → `--room-name "木星,火星"`
  - "看看 01、02、03 会议室" → `--room-name "01,02,03"`
- 对复合会议室号要优先拆分结构化信息：`F3-05` / `F5-07` / `3楼-08` 这类表达，若可稳定识别楼层与会议室号，应优先提取为 `--floor "F3"` + `--room-name "05"`、`--floor "F5"` + `--room-name "07"`、`--floor "F3"` + `--room-name "08"`，不要把整段直接作为 `--room-name`。
- 当提供了会议室搜索筛选条件时，返回结果也**不保证**与搜索词完全字面匹配。底层可能会结合邻近楼层做推荐，例如用户搜索 `2层`，即使 `2层` 没有空闲会议室，也可能返回相近的 `3层` 候选。这不应被误判为接口返回异常。

## 输出格式

**将返回的候选会议室整理为易读的结构化排版向用户展示。严禁将时间和会议室名称放在同一行展示，必须分行并使用编号列表呈现可用会议室，严禁揉成一团纯文本堆叠。**

```text
## 2026-03-27 周五

[选项 1] 14:00 - 15:00
  可用会议室：
  1. 学清嘉创大厦B座-F2-02🎦(7人)
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）

💡 请回复您倾向的选项编号以及对应的会议室序号，我来为您完成预定。
```

> - **`room_name` 必须逐字透传**：展示给用户的会议室名称，必须直接使用 CLI/API 返回的 `room_name` 原值。禁止提取楼层、会议室号、容量、视频能力后重组成新的名称，禁止意译、缩写、去前缀、去后缀，或仅保留"便于阅读"的摘要名。
> - **重复日程要明确阻断原因与自动缩短**：若某候选会议室的 `reserve_until_time` 无法覆盖重复性日程，**必须**向用户明确说明该会议室最长可约至何时。若用户确认继续选用该会议室，你必须**自动将日程的重复规则结束时间缩短**至该 `reserve_until_time`，以防止会议室预约失败。不能直接按原规则继续。

| 字段名 | 说明 |
| :--- | :--- |
| `room_id` | 会议室唯一标识，用于后续创建日程时添加为会议室参与人使用。 |
| `room_name` | 会议室名称，展示给用户时必须使用原值。 |
| `capacity` | 会议室最大容纳人数。 |
| `reserve_until_time` | 该会议室当前允许被预约到的最晚时间点，用于校验重复性日程是否超期。 |

## 参考

### 源文件 `references/lark-calendar-rsvp.md`

# calendar +rsvp

回复日程，更新当前用户的 RSVP 状态（接受、拒绝或待定）。只能回复当前用户受邀的日程。

| 日程类型 | `event_id` 形式 | 说明 |
|----------|-----------------|------|
| Normal（普通日程） | `{uid}_0` | 无重复规则（`recurrence` 为空） |
| Master（重复性日程本体） | `{uid}_0` | 有重复规则（`recurrence` 非空） |
| Instance（重复性日程实例） | `{uid}_{ts>0}` | 由主日程重复规则展开的某次发生点，`is_exception=false` |
| Exception（重复性日程例外） | `{uid}_{ts>0}` | 保存某次独立变更，仍属于原序列，`is_exception=true` |

查询得到的 `event_id` 原样传入，命令负责日程类型判断、目标定位和范围校验；按返回的 hint 补充范围或实例 ID。

## 回复意图

- 范围不确定时，默认选择 `all` 并显式传 `--apply-to=all`，无需与用户确认；用户明确只回复某一次时使用 `single`。
- 日期用于定位日程，范围由回复意图决定：「明天 XX 这个重复会议全部接受」→ 定位明天实例，传 `--apply-to=all`；「仅明天这一次拒绝」→ `single`。
- 范围只有 `single` / `all`；「此次及后续」「从明天起全部回复」在 RSVP 中按 `all` 执行，反馈明确**已回复整个重复序列，包含过去实例和已有例外**。
- 同一重复序列命中多条时去重，整组只调用一次 `+rsvp --apply-to=all`，禁止逐条回复模拟整组。

## 命令

```bash
# 普通日程接受（使用当前用户主日历）
lark-cli calendar +rsvp --event-id evt_xxx_0 --rsvp-status accept

# 仅拒绝这一次
lark-cli calendar +rsvp --event-id evt_xxx_1776679200 --rsvp-status decline --apply-to single
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli calendar +rsvp --event-id evt_xxx_1776679200 --rsvp-status tentative --apply-to all
# 指定其他日历下的重复性日程，整组接受
lark-cli calendar +rsvp --calendar-id cal_xxx --event-id evt_xxx_0 --rsvp-status accept --apply-to all
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--event-id <id>` | **是** | 日程 ID，原样传入 `+agenda` / `+search-event` 查询结果 |
| `--rsvp-status <status>` | **是** | 回复状态：`accept`（接受）、`decline`（拒绝）、`tentative`（待定） |
| `--calendar-id <id>` | 否 | 日历 ID；省略或传 `primary` 时使用当前用户的主日历 |
| `--apply-to <scope>` | 条件必填 | 回复范围：`single`（仅此次）或 `all`（整个重复序列，含已有例外）；「此次及后续」也使用 `all`；普通日程可省略，默认 `single`；重复日程必须传入此参数 |

## 输出与反馈

成功结果保留输入 `event_id`，返回实际回复目标 `resolved_event_id`、有效范围 `apply_to`，以及 `calendar_id` 和 `rsvp_status`。根据返回结果直接反馈：`single` 是这一次，`all` 是整个重复序列（含已有例外及过去实例），不要声称只修改了未来。

## 参考

### 源文件 `references/lark-calendar-schedule-clear-time.md`

# 明确时间分支：room-find + freebusy + 冲突处理

## 前置条件

- 编辑流：目标 event_id 已定位

## 流程

### 1. 查询会议室（如需）

若用户需要会议室，先调用 `+room-find`。详见 `lark-calendar-room-find.md`。

```bash
lark-cli calendar +room-find \
  --slot "<start>~<end>" \
  --attendee-ids "<ids>" \
  --city "<city>" \
  --building "<building>" \
  --floor "<F2>" \
  --room-name "<room_name>"
```

- **编辑流且不改时间，只新增会议室**：`--slot` 必须来自已定位日程的当前 `start/end`
- **编辑流且既改时间又加会议室**：`--slot` 必须来自候选新时间，而不是旧时间

### 2. 查询忙闲

```bash
# 单人 / 多人查忙：--user-id 可重复或逗号分隔；服务端已合并相邻/重叠忙碌区间
lark-cli calendar +freebusy --start "<start>" --end "<end>" --user-id "ou_a,ou_b"

# 直接求共同空闲（推荐用于「找几个人一起有空」）
lark-cli calendar +freebusy --start "<start>" --end "<end>" \
  --user-id "ou_a,ou_b,ou_c" --type common_free --min-duration 30m
```

- 如果用户是从 `+suggestion` 确认了时间块后进入本分支的，**无需再调用 `+freebusy`**
- 找多人共同空闲：直接用 `--type common_free [--min-duration <dur>]`，让 CLI 一次算出共同空闲；不要自己再合并求交

### 3. 冲突处理

- **有冲突**：必须先说明冲突情况，询问用户：

## 落地

- 新建 → ``+create``（`lark-calendar-create.md`）
- 编辑 → ``+update``（`lark-calendar-update.md`）

### 源文件 `references/lark-calendar-schedule-fuzzy-time.md`

# 模糊时间 / 无时间信息分支：suggestion + 批量查询

> 本文档处理**时间模糊**（如"明天下午""下周找个时间"）或**完全无时间信息**的场景。核心动作是调用 `+suggestion` 产出候选时间块，再根据是否需要会议室决定后续步骤。

## 前置条件

- 编辑流：目标 event_id 已定位

## 流程

### 1. 调用 suggestion

```bash
lark-cli calendar +suggestion \
  --start "<range_start>" \
  --end "<range_end>" \
  --attendee-ids "<ids>" \
  --duration-minutes <n> \
  --event-rrule "<rrule>"
```

### 2. 分支处理

#### 不需要会议室

#### 需要会议室

获取候选时间块后，**不要急于让用户只选时间**。先将这些时间块一次性交给 `+room-find` 批量查询可用会议室，然后将【候选时间】与【对应的可用会议室列表】结构化展示，让用户一次性完成选择。

> **注意**：即使用户最初只说"查会议室"且未带时间，也必须强制走 suggestion → room-find 路径。

### 3. 用户确认后

- 用户选中 `+suggestion` 返回的时间块后，**无需再次调用 `+freebusy`**，直接进入落地操作
- **BLOCKING REQUIREMENT**：必须先向用户展示选项并等待确认，禁止在未获用户确认时直接创建/更新日程

## 模糊语义消解与长期记忆

## 用户展示格式

向用户展示多个时间块及对应会议室时，**必须结构化分行排版**，严禁将时间与会议室放在同一行：

```text
## 2026-03-27 周五

[选项 1] 14:00 - 15:00（参会人均空闲）
  可用会议室：
  1. 学清嘉创大厦B座-F2-02🎦(7人)
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）

💡 请回复您倾向的选项编号以及对应的会议室序号，我来为您完成预定。
```

## 落地

- 新建 → ``+create``（`lark-calendar-create.md`）
- 编辑 → ``+update``（`lark-calendar-update.md`）

### 源文件 `references/lark-calendar-schedule-meeting.md`

# 预约/改约日程或会议、查询/搜索可用会议室的工作流

## 执行摘要

- **编辑已有日程时，必须先定位目标日程或实例的 `event_id`。**
- **默认做智能助理，不做表单填写机。** 能根据上下文补全的默认值就直接补全，仅在必须决策的冲突或无法唯一确定的场景下才发起询问。
- **BLOCKING REQUIREMENT**: 面临时间方案或会议室方案的选择时，必须先向用户展示选项并等待确认，禁止未经确认直接创建/更新日程。
- **必须按顺序执行。** 不要跳过"任务类型判定""目标日程定位（编辑流）""补默认值/继承基线信息""判断时间明确性"这些前置步骤。

## 严禁行为

- **严禁在编辑已有日程时跳过目标定位步骤。** 未拿到唯一 `event_id` 前，不得调用 `+update`。

## 适用场景

## 核心概念

- **会议室是日程的一种参与人（attendee / resource），不能脱离日程单独预定。**

## 任务类型判定

| 类型 | 典型语言信号 | 第一动作 |
|------|--------------|----------|
| 新建日程 | "约个会""安排会议""新建日程""订个会议室开会" | 补默认值，再进入时间判断 |
| 编辑已有日程 | "给某日程加人/删人/加会议室""把某日程改到…""换会议室" | 先定位目标 `event_id` |

- 只要同时出现**既有日程锚点**（标题、时间段、`这个日程`、`这场会`）和**修改动词**（添加、移除、改到、换），默认判定为编辑。
- 对重复性日程的编辑，必须先定位到对应实例的 `event_id`。

## 编辑流：先定位目标日程

- 优先利用用户给出的标题、日期、时间范围等锚点，通过 `+agenda`、`+search-event` 或实例视图缩小范围
- 命中多个候选日程时，必须向用户展示候选项并要求确认
- 重复性日程必须继续定位到该次实例的 `event_id`

| 编辑子场景 | 下一步 |
|-----------|--------|
| 仅增删普通参会人/群组，不改时间，不涉及会议室 | 直接 `+update`（详见 `lark-calendar-update.md`） |
| 新增会议室，不改时间 | 基于已定位日程 start/end → `明确时间分支`（`lark-calendar-schedule-clear-time.md`） |
| 只改时间，不涉及会议室 | 判断时间明确性 → 对应分支 |
| 既改时间，又新增/更换会议室 | 先确定最终时间 → 再查会议室 → 落地 |

## 新建日程：智能推断默认值

- **无时间信息**：默认推断合理区间（如"今天"或"近两天"），进入时间推荐流程，禁止询问用户

搜索参与人出现多个结果无法唯一确定时，必须询问用户并记录长期记忆。

## 判断时间是否明确

- **编辑流且不改时间**：已定位日程的当前 `start/end` 就是明确时间
**注意**: 在执行修改日程/会议时间的任务时，必须先获取原日程的持续时长。如果用户只提供了新的开始时间，你必须根据原时长自动计算出新的结束时间，严格保持原时长不变，禁止擅自改变原日程的时长。

## 分支路由

| 判定结果 | 下一步读取 |
|----------|-----------|
| 明确时间 | `schedule-clear-time.md`（`lark-calendar-schedule-clear-time.md`） |
| 模糊时间 / 无时间信息 | `schedule-fuzzy-time.md`（`lark-calendar-schedule-fuzzy-time.md`） |

## 落地日程变更

- 新建 → ``+create``（`lark-calendar-create.md`）
- 编辑 → ``+update``（`lark-calendar-update.md`）

```bash
lark-cli calendar +create \
  --summary "..." \
  --start "<start>" \
  --end "<end>" \
  --attendee-ids "ou_xxx,oc_xxx,omm_xxx"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli calendar +update \
  --event-id "<event_id>" \
  --start "<start>" \
  --end "<end>" \
  --add-attendee-ids "omm_new_room"
```

- 编辑流必须始终沿用前面定位得到的目标 `event_id`；禁止在最后一步重新猜测目标日程
- 编辑流中"新增会议室"默认仅追加 `room_id`，不移除已有会议室
- 仅当用户明确说"更换会议室"时，才同时 `--remove-attendee-ids` 旧 + `--add-attendee-ids` 新
- 需要会议室时，将选中的 `room_id` 写入参与人列表

## 参考

### 源文件 `references/lark-calendar-suggestion.md`

# calendar +suggestion

- ✅ **当用户需求涉及寻找时间块，且时间未完全确定**（如`今天`、`近三天`、`本周`、`下午`, `无时间描述`）时，调用此工具来获取推荐时间块给用户选择（包括但不限于预约日程）。
- ❌ **当用户已经明确了具体的时间点**（如`今天下午3点`），则**不需要**调用此工具

## 命令

```bash
# 获取默认的时间推荐方案（搜索范围：当前时刻至当天结束）
lark-cli calendar +suggestion

# 获取指定时间区间内的推荐方案（支持日期简写或完整 ISO 8601）
lark-cli calendar +suggestion \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --start "2026-03-19" \
  --end "2026-03-20"
# --attendee-ids 支持传入用户（ou_ 前缀）和群组（oc_ 前缀）混合列表
lark-cli calendar +suggestion \
  --start "2026-03-19T14:00:00+08:00" \
  --end "2026-03-19T18:00:00+08:00" \
  --attendee-ids ou_xxx,oc_yyy \
  --duration-minutes 60
lark-cli calendar +suggestion \
  --start "2026-03-19T08:00:00+08:00" \
  --end "2026-03-19T18:00:00+08:00" \
  --exclude "2026-03-19T12:00:00+08:00~2026-03-19T13:00:00+08:00"
lark-cli calendar +suggestion \
  --start "2026-03-19T08:00:00+08:00" \
  --end "2026-03-19T18:00:00+08:00" \
  --format json
```

## 参数

| 参数                              | 必填    | 说明                                                                  |
| ------------------------------- | ----- | ------------------------------------------------------------------- |
| `--start <time>`                | 否     | 搜索区间开始时间（支持日期/ISO 8601等格式，默认**当前时间**）                                |
| `--end <time>`                  | 否     | 搜索区间结束时间（默认与 `--start` 属于同一天，自动取当天结束时间）                                                     |
| `--attendee-ids <id_list>`     | 否     | 目标参与人 ID 列表。提取对应实体的 ID。支持用户（`ou_` 前缀）和群组（`oc_` 前缀）。多个 ID 使用英文逗号分隔。**不要传入 bot 的 open_id**：bot 是虚拟身份，可并行多个会议、无忙闲语义，传入会干扰推荐时段的忙闲计算。 |
| `--event-rrule <rrule>`         | 否     | 重复日程的重复性规则，规则设置方式参考rfc5545。**【⚠️注意：系统绝对不支持 COUNT，如需限制重复次数，必须转为 UNTIL】**。示例值："FREQ=DAILY;INTERVAL=1"                                              |
| `--duration-minutes <min>`      | 否     | 会议时长（分钟）。优先使用用户显式指定的值，若未指定则尝试根据上下文推断，推断失败则不传                                        |
| `--timezone <tz>`               | 否     | 对话中明确提及的预约日程所使用的时区（默认取用户设备时区，例如 `Asia/Shanghai`）                                |
| `--exclude <times>`             | 否     | 排除的时间块，支持 `start~end` 格式（如 `2026-03-19T12:00:00+08:00~2026-03-19T13:00:00+08:00`），多个用逗号分隔 |
| `--format <flag>`               | 否     | 输出格式（固定为 `json`） |
| `--dry-run`                     | 否     | 预览 API 调用，不执行                                                       |

## 时间格式

`--start`、`--end` 以及 `--exclude` 支持以下格式自动解析：

| 格式            | 示例                          | 说明                   |
| ------------- | --------------------------- | -------------------- |
| ISO 8601      | `2026-03-19T08:40:29+08:00` | 完整格式，精确包含日期、时间及带冒号的时区偏移 |
| 日期+时间       | `2026-03-19 08:40:29`       | 自动补全时区               |
| 仅日期          | `2026-03-19`                | start 取 00:00:00，end 取 23:59:59 |
| Unix 时间戳     | `1741564800`                | 秒级时间戳               |

## 输出格式

```text
## 2026-03-19 周四

- **选项 1：10:00 - 10:30**
  推荐理由：所有参与者均空闲。

```
> - **结构化展示选项与理由**：以清晰的列表呈现推荐时间方案，并直接询问用户意向。**必须**结合“用户原始需求”与“推荐理由”说明每个时间块的优势，输出话术需简明、直接、无歧义。
> - **如实反馈冲突情况**：注意，返回的推荐方案不一定都是完全空闲的（即使明确要求找空闲时间，系统在难以满足时也会返回包含忙闲冲突的方案）。判断推荐方案是否完全空闲，可以从推荐理由中是否表达了“完全空闲”或“没有任何忙闲冲突”来判断。如果推荐方案存在忙闲冲突，**必须**在展示方案时向用户如实说明冲突情况，绝不能误导用户认为是完全空闲。
> - **主动提供优化建议**：当满足以下任一条件时（1. 返回结果包含 `ai_action_guidance` 字段内容；2. 用户要求找个空闲时间，但所有推荐方案都不是完全空闲的），你**必须**主动提供优化建议。若存在 `ai_action_guidance` 字段，需严格依据其核心意图生成引导话术；否则，请基于实际冲突情况主动提供合理的替代方案（如：建议调整时间范围、会议时长或参与人）。

## 典型场景

### 1. 查找多人的共同空闲会议时间

```bash
# 指定两名参与人，并要求找一个 45 分钟的空闲时段
lark-cli calendar +suggestion \
  --start "2026-03-19T08:00:00+08:00" \
  --end "2026-03-19T18:00:00+08:00" \
  --attendee-ids ou_member_a,ou_member_b \
  --duration-minutes 45
```

### 2. 用户对当前推荐不满意，要求“换一批”

```bash
# 将上一次推荐的时段作为排除条件传入
lark-cli calendar +suggestion \
  --start "2026-03-19T08:00:00+08:00" \
  --end "2026-03-19T18:00:00+08:00" \
  --exclude "2026-03-19T10:00:00+08:00~2026-03-19T10:30:00+08:00"
```

## 与其他命令对比

| 命令                     | 用途       | 输出内容                |
| ---------------------- | -------- | ------------------- |
| `calendar +suggestion` | 根据非明确时间或一段时间范围，推荐多个可用时间块方案 | 返回多个推荐时段及其理由，以及后续建议 |
| `calendar +freebusy`   | 查询忙闲时段   | 只返回忙碌时段列表和rsvp状态（无日程详情）    |

- **寻找可用时间（含开会等场景）** → 优先使用 `+suggestion`，直接获取智能推荐方案
- **了解个人当前忙碌情况** → 使用 `+freebusy`

## 参考

### 源文件 `references/lark-calendar-transfer.md`

# calendar +transfer

## 命令

```bash
# 转让给某人（原组织者保留为参与人）
lark-cli calendar +transfer --event-id <event_id> --to-user-id ou_xxx --yes

# 转让并把原组织者从参与人中移除
lark-cli calendar +transfer --event-id <event_id> --to-user-id ou_xxx --remove-original-organizer --yes
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli calendar +transfer --calendar-id <calendar_id> --event-id <event_id> --to-user-id ou_xxx --yes
lark-cli calendar +transfer --event-id <event_id> --to-user-id ou_xxx --transfer-series --yes
# 预览请求，不实际执行
lark-cli calendar +transfer --event-id <event_id> --to-user-id ou_xxx --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--event-id <id>` | **是** | 日程 ID（`uid_originalTime` 形式） |
| `--to-user-id <ou_...>` | **是** | 接收人 open_id，成为新组织者；用户和机器人都可以 |
| `--calendar-id <id>` | 否 | 日程所在日历 ID（省略则使用主日历） |
| `--remove-original-organizer` | 否 | 转让后把原组织者移出参与人；默认保留。日程在共享日历上时服务端一定会移除 |
| `--transfer-series` | 否 | 确认整个重复性序列一起转让；重复性日程必填 |
| `--yes` | **是**（非 dry-run） | 高敏写操作确认 |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 转让接收方

**接收方**由 `--to-user-id` 决定，传谁的 open_id 就转给谁，是人还是机器人不影响命令写法。

| 接收方 | 命令 |
|------|------|
| 用户 | `--to-user-id <用户 open_id>` |
| 机器人 | `--to-user-id <机器人 open_id>` |

**取接收人 open_id**：

```bash
# 用户
lark-cli contact +search-user --query <姓名>
# 机器人：从它所在群的成员列表里取 bots[] 中的 open_id
lark-cli im +chat-members-list --chat-id <chat_id> --member-types bot
```

机器人的 open_id 同样是 `ou_` 开头；不要传 `cli_` 开头的 app_id，那是应用 ID，不是日程参与人身份。

## 重复性日程

后端按 `uid` 定位日程，忽略 `original_time`，**无法只转让某一次实例**。因此传入任何一个实例或例外的 `event_id`，都会把整个序列（含所有例外）一起转让。

是重复性日程且未加 `--transfer-series` 时命令直接失败（`failed_precondition`），不会发出转让请求。收到这个错误时**先向用户确认"整个重复日程都转让"**，得到确认后再带 `--transfer-series` 重跑；不要自动重试。已确认时加 `--transfer-series` 会跳过这次预读。

## 返回中的 `original_organizer_removed`

| 情况 | 返回 |
|------|------|
| 带 `--remove-original-organizer` | `original_organizer_removed: true` |
| 省略 `--calendar-id`（主日历） | `original_organizer_removed: false` |
| 传了 `--calendar-id` 且未传 `--remove-original-organizer` | **不返回该字段**，stderr 给一条 note 说明共享日历会强制移除 |

字段缺失时**不要**告诉用户"原组织者已保留为参与人"，也不要断言已被移除。需要确认就转让后读一次日程看参与人，或一开始就显式传 `--remove-original-organizer`。

## 提示

- 需要 `calendar:calendar.event:transfer` 权限；转让前的重复性预读需要 `calendar:calendar.event:read`（带 `--transfer-series` 时不读）。

## 参考

### 源文件 `references/lark-calendar-update.md`

# calendar +update

`+update` 支持三类互相独立的动作：更新日程字段、添加参会人/会议室、移除参会人/会议室。它们可以单独执行，也可以在同一次命令中组合执行。

## 推荐命令

```bash
# 更新标题、描述、时间
lark-cli calendar +update \
  --event-id "<EVENT_ID>" \
  --summary "产品评审" \
  --description "评审需求范围、排期与风险" \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --start "2026-03-12T14:00+08:00" \
  --end "2026-03-12T15:00+08:00"
lark-cli calendar +update \
  --event-id "<EVENT_ID>" \
  --add-attendee-ids "ou_aaa,ou_bbb,omm_room"
lark-cli calendar +update \
  --event-id "<EVENT_ID>" \
  --remove-attendee-ids "ou_aaa,omm_room"
lark-cli calendar +update \
  --event-id "<EVENT_ID>" \
  --summary "产品评审" \
  --start "2026-03-12T15:00+08:00" \
  --end "2026-03-12T16:00+08:00" \
  --remove-attendee-ids "omm_old_room" \
  --add-attendee-ids "omm_new_room"
```

| 参数 | 必填 | 说明 |
|------|------|------|
| `--event-id <id>` | 是 | 要更新的日程 ID。重复性日程请根据操作范围选择 ID，详见 `重复性日程操作规范`（`lark-calendar-recurring.md`） |
| `--calendar-id <id>` | 否 | 日历 ID（省略则使用 `primary`） |
| `--summary <text>` | 否 | 新日程标题。仅在显式传入 `--summary` 时更新；若传空字符串，会把标题清空 |
| `--description <markdown>` | 否 | 新日程描述，统一使用此字段，格式为 **Markdown**（加粗、斜体、下划线 `<u>...</u>`、删除线、链接 `[文本](url)`、标题 `# `~`### `（最多三级）、引用 `> `、有序/无序列表、GFM 表格 `\| 列1 \| 列2 \|` + 分隔行 `\| --- \| --- \|`、以及图片 `![图片名](图片URL)`（标准 Markdown 图片语法：远程 URL 原样使用；**本地图片路径**（相对路径、且位于当前工作目录内）会自动上传到云盘并在端上内联渲染——绝对路径或工作目录之外的路径会报错；端上已有图片读回为 Markdown 图片）。飞书文档 URL（裸链接或 `[文本](url)`）会自动解析为内联文档，端上展示文档标题。支持 `@文件路径` 或 `-`（stdin）读取。仅在显式传入时更新；传空字符串 `""` 会清空描述。**禁止**用 `***文本***` 同时表示加粗+斜体（端上会残留 `*`）；应嵌套书写，如 `**<u>*~~文本~~*</u>**` 或 `*<u>**~~文本~~**</u>*`。 |
| `--start <time>` | 否 | 新开始时间（ISO 8601，**必须带时区偏移**，如 `2026-03-12T14:00+08:00`；不带偏移会按进程时区解析致偏移）。更新日程时间时必须同时传 `--end` |
| `--end <time>` | 否 | 新结束时间（ISO 8601，**必须带时区偏移**）。更新日程时间时必须同时传 `--start` |
| `--rrule <rrule>` | 否 | 新重复规则（RFC5545）。**不要使用 COUNT；如需限制次数，推算后转为 UNTIL** |
| `--add-attendee-ids <id_list>` | 否 | 增量添加参会人/会议室，逗号分隔。支持用户 `ou_`、群组 `oc_`、会议室 `omm_` |
| `--remove-attendee-ids <id_list>` | 否 | 增量移除参会人/会议室，逗号分隔。支持用户 `ou_`、群组 `oc_`、会议室 `omm_` |
| `--notify` | 否 | 是否发送更新通知，默认 `true`。可用 `--notify=false` 静默更新 |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

至少需要提供一个动作：`--summary`、`--description`、`--start/--end`、`--rrule`、`--add-attendee-ids` 或 `--remove-attendee-ids`。

## 使用规则

- `--add-attendee-ids` 是**增量添加**，不是替换最终参与人列表。不要用它表达“只保留这些人”。
- 对 `--summary`、`--description`，CLI 以“是否显式传入该 flag”判断是否更新，而不是以“值是否为空”判断；如果显式传入空字符串，会把对应字段清空。
- 日程描述统一走 `--description`（按 Markdown 富文本处理）。
- 行内同时加粗和斜体时，**禁止**写 `***文本***`（端上会残留 `*`）；必须让 `**` 与 `*` 各自成对嵌套，例如 `**<u>*~~文本~~*</u>**` 或 `*<u>**~~文本~~**</u>*`。
- 只想增删参会人或会议室时，不需要同时传 `--summary`、`--start`、`--end` 等日程字段。
- 只想修改标题、描述、时间或重复规则时，不需要同时传 `--add-attendee-ids` 或 `--remove-attendee-ids`。
- 如需替换某个参与人、群组或会议室，使用 `--remove-attendee-ids <旧ID>` + `--add-attendee-ids <新ID>`。
- 会议室是 resource attendee，必须使用 `omm_` ID 添加到参会人列表，不能脱离日程单独预定。
- 更新重复性日程时，必须先确定操作范围（仅此次/全部/此次及后续），然后按 `重复性日程操作规范`（`lark-calendar-recurring.md`） 执行。
- 当同一次命令组合多个动作时，执行顺序为“日程字段 -> 移除参会人 -> 添加参会人”。若中途失败，不会自动回滚已成功步骤；错误信息会说明已完成的步骤。
**⚠️ 高风险操作**: 修改时间时必须先读取原日程时长并计算新 end。如果 end 计算错误，会导致日程时长变化，用户会直接感知，禁止擅自改变原日程的时长。
**不得擅自附加 `--skip-room-check` 重试**：将错误信息（含会议室 ID 与原因）原样透传给用户，说明本次更新会导致会议室预定失败，明确询问是否仍要继续；用户确认后再带 `--skip-room-check` 重新执行。

## 高级用法（完整 API 命令）

`+update` 覆盖：标题、描述、时间、重复规则，以及参会人/会议室的增量添加或移除。

需要更新 `location`（地理位置，不含会议室位置）、`visibility`（日程公开范围）、自定义 `reminders`（提醒设置）、自定义 `attendee_ability`（参与人权限）、自定义 `free_busy_status`（日程忙闲状态）、`color`（颜色）、附件、视频会议 `vchat`（含关闭视频会议）、全天日程（通过 `start_time.date`/`end_time.date`），或在新增参会人时配置可选参加 `is_optional`、会议室审批 `approval_reason` 等 `+update` 未暴露的字段时，**直接使用完整 API 一次改到位**。

```bash
lark-cli schema calendar.events.patch                # 查完整字段定义
lark-cli calendar events patch --calendar-id <CALENDAR_ID> --event-id <EVENT_ID> --data '{...}'

# 增删参会人的完整 API
lark-cli schema calendar.event.attendees.create
lark-cli schema calendar.event.attendees.batch_delete
```

> 完整 API 命令的时间参数是 **Unix 秒字符串**（非 ISO 8601）。换算时**禁止依赖容器默认时区**（常为 UTC，会导致 8 小时偏移），必须显式指定目标时区。

## 预约/改约会议室场景

如果用户要“改会议时间”“换会议室”“给现有日程加会议室”，必须先阅读 `lark-calendar-schedule-meeting.md` 并按其中工作流处理：

- 明确时间且需要会议室：先 `+room-find`，再按需 `+freebusy`，用户确认后再 `+update`。
- 模糊时间或无时间：先 `+suggestion`，如需会议室再批量 `+room-find`，用户确认后再 `+update`。
- 面临时间方案或会议室方案选择时，必须先展示候选方案并等待用户确认。

## 参会人类型

| 前缀 | 类型 | 说明 |
|------|------|------|
| `ou_` | user | 飞书用户 open_id |
| `oc_` | chat | 飞书群组 |
| `omm_` | resource | 会议室 |

> 这是**写入操作**。执行前必须确认用户意图，特别是移除参会人/会议室或移动会议时间。

## 参考

- `lark-calendar-schedule-meeting`（`lark-calendar-schedule-meeting.md`） -- 预约/改约会议与会议室工作流

---

## 成员 `lark-meeting`

_已结束会议的纪要、妙记、逐字稿、录制产物_

### 入口说明（原 SKILL.md 正文）

# lark-meeting

会议正在进行中或当前处于会议侧边栏时，**必须先读取 [lark-meeting-realtime](calendar-and-meeting.md)**，再按其行动指南执行。

本技能与 [lark-meeting-realtime](calendar-and-meeting.md) **共同覆盖会议查询与会中操作**：本技能负责查询会议基础信息、会议记录、录音及录制产物，读取智能纪要、逐字稿及管理妙记；对方负责实时发言/聊天/共享内容问答、进行中会议状态查询、邀请参会人、会中文本/表情、会议聊天、倒计时、录制控制、主持管理和个人笔记。涉及对方能力时，先读取对方 Skill，不因本技能未列出而判断功能不支持。

本产物所有命令自动以当前登录用户身份执行，无需传入身份参数，也没有身份选择或切换的需要。遇到未认证、token 或 scope 错误时，直接根据错误响应中的提示（如 `missing_scopes`、`console_url`）引导用户在应用后台补开权限后重试。

## 会中操作

交接时传递已有标识、用户目标和必要查询结果；已有唯一 `meeting_id` 时不重复发现会议。读取已生成的纪要或妙记仍由本技能处理。

## 领域模型与概念

```text
[会议来源]

Calendar 日程 (event_id) ──预约或关联──┐
即时会议（无 event_id）────────────────┴──► 会议 (meeting_id)

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
会议 (meeting_id)
├── 当前聊天绑定 ──► IM Chat (chat_id，可选，可能复用私聊)
├── AI 总结 ──► Note 智能纪要 (note_id)
│               ├── 智能纪要文档 ───────────► Doc (note_doc_token)
│               │   ├── normal  ──────────► Doc (verbatim_doc_token)
│               │   └── unified ──────────► note +transcript（非独立 Doc）
│               └── 共享文档 ──────────────► Doc (shared_doc_tokens)
└── 录制 ──► Minutes 妙记 (minute_token)

本地音视频 ─────────────────────────────► Minutes 妙记 (minute_token)
```

| 对象 | 主标识 | 概念与关系 |
|---|---|---|
| Calendar 日程 | `event_id` | 日历上的日程，包含时间、参与人、会议室和 RSVP，可预约或关联 VC 会议；不是完整的会议记录。日程上的 `meeting_note` 是用户手工绑定的 Doc，与 AI 智能纪要无关。 |
| Meeting 会议 | `meeting_id` | 实际发生的视频会议，可以来自 Calendar，也可以是没有日程的即时会议。会议主题、时间、参会人快照和会中事件属于会议数据；Note 与 Minutes 是它可能关联的会后产物。 |
| IM Chat 会议聊天 | `chat_id` | 会议当前绑定的聊天，可能是群或复用的私聊；绑定查询与创建/复用属于 VC，消息读写属于 IM。 |
| Note 智能纪要 | `note_id` | 开启 AI 总结后形成的逻辑产物集合。`note_display_type` 决定获取逐字稿中文字记录的不同方式。 |
| Minutes 妙记 | `minute_token` | 由会议录制或本地音视频上传生成，包含总结、待办、章节、关键词、文字记录(别名：「转写」「逐字稿」「文字记录」)和原始音视频；可以关联 VC 会议，也可以独立存在。 |
| Doc 文档 | Doc token | 内容载体，不是会议标识。`note_doc_token`、`shared_doc_tokens` 和部分 `verbatim_doc_token` 指向 Doc；Doc token 不能当作 `note_id` 或 `meeting_id`。 |

### 核心标识

- `meeting_id`：会议 ID。长数字字符串，不是 9 位会议号。
- `meeting_no`：会议号。9 位纯数字；CLI 参数名为 `--meeting-number`。
- `chat_id`：IM 聊天 ID，通常以 `oc_` 开头；从会议详情或创建/复用结果取得，不能用 `meeting_id` 替代。
- `minute_token`：妙记 Token。小写字母数字串，通常取自妙记 URL `/minutes/<minute_token>`。

以上标识均按字符串原样传递，不能相互替代。

### 领域不变量

- Note 与 Minutes 分别来自 AI 总结和录制两条独立链路。一场会议可能同时有两类产物、只有其中一类，也可能都没有；不能根据 `note_id` 推断必然存在 `minute_token`，反之亦然。
- Minutes 可以由本地音视频直接生成，因此不一定关联 `meeting_id` 或 Calendar `event_id`。
- Calendar `meeting_note`、Note `note_id`、Minutes `minute_token` 和各类 Doc token 标识不同对象，不能互换、代入其他域的命令或从一者反推另一者。
## 场景手册

按任务目标选择一个主场景，只执行所需章节。已有 `chat_id` 且只需消息读写时直接使用 [lark-im](im.md)；明确要日程绑定群时使用 [lark-calendar](calendar-and-meeting.md)。

- `查询会议及其产物`（`query-meeting-and-artifacts.md`）：按主题、时间、参会人或 `meeting_id` / `meeting_no` / `event_id` 定位历史会议；查询参会人、录像和会议关联的智能纪要或妙记；基于会议记录总结或复盘；查询会后群聊，或已有 `meeting_id`、未说明会议状态时只读查询当前绑定。
- `查询当前用户录音列表`（`lark-recording-list.md`）：没有会议标识、需要列出自己的录音或按时间筛选录音时，使用 `recording +list`；通过录音关联的产物标识继续读取妙记或纪要。
- `查询妙记及其产物`（`query-minutes-and-artifacts.md`）：已有妙记 URL / `minute_token`，或按标题、所有者、参与者搜索妙记；读取总结、待办、章节、关键词、逐字稿，下载原始音视频，或查询关联智能纪要。
- `生成和修改妙记、管理妙记权限`（`create-and-edit-minutes.md`）：将本地音视频生成妙记、逐字稿、总结、待办或章节；修改妙记标题、总结、待办、关键词或说话人；申请妙记权限，或查看、分配妙记协作者权限。
- `查询智能纪要及关联产物`（`query-note-and-artifacts.md`）：已有 `note_id`、智能纪要 Docx URL/token，或需要查询纪要正文、逐字稿、妙记和共享文档等关联产物。

## 命令参考

| 命令 | 用途 | 参考方式 |
|---|---|---|
| `vc +search` | 搜索历史会议 | `lark-vc-search`（`lark-vc-search.md`） |
| `vc +detail` | 查询会议信息、可选 Chat 绑定及关联的 Note、Minutes 标识 | `lark-vc-detail`（`lark-vc-detail.md`） |
| `vc meeting get` | 查询会议基础信息和参会人快照 | `lark-cli vc meeting get --help` |
| `recording +list` | 分页查询当前用户录音及关联产物 | `lark-recording-list`（`lark-recording-list.md`） |
| `vc +recording` | 从会议定位录制及妙记 | `lark-vc-recording`（`lark-vc-recording.md`） |
| `minutes +search` | 搜索妙记 | `lark-minutes-search`（`lark-minutes-search.md`） |
| `minutes minutes get` | 查询妙记基础信息 | `lark-cli minutes minutes get --help` |
| `minutes +detail` | 读取妙记信息和指定产物 | `lark-minutes-detail`（`lark-minutes-detail.md`） |
| `minutes +download` | 下载妙记原始音视频 | `lark-minutes-download`（`lark-minutes-download.md`） |
| `minutes +upload` | 从云空间音视频生成妙记 | `lark-minutes-upload`（`lark-minutes-upload.md`） |
| `minutes +update` | 修改妙记标题 | `lark-minutes-update`（`lark-minutes-update.md`） |
| `minutes +speaker-replace` | 替换妙记逐字稿说话人 | `lark-minutes-speaker-replace`（`lark-minutes-speaker-replace.md`） |
| `minutes +summary` | 替换妙记 AI 总结 | `lark-minutes-summary`（`lark-minutes-summary.md`） |
| `minutes +todo` | 增删改妙记 AI 待办 | `lark-minutes-todo`（`lark-minutes-todo.md`） |
| `minutes +apply-permission` | 申请妙记查看或编辑权限 | `lark-minutes-apply-permission`（`lark-minutes-apply-permission.md`） |
| `minutes +share-permission` | 将一条妙记一键分享给会议参会人 | `lark-minutes-share-permission`（`lark-minutes-share-permission.md`） |
| `drive +member-list` | 查看妙记协作者及其权限 | [lark-drive-member-list](drive.md) |
| `drive +member-add` | 给指定成员分配妙记查看或编辑权限 | [lark-drive-member-add](drive.md) |
| `minutes +word-replace` | 批量替换妙记逐字稿关键词 | `lark-cli minutes +word-replace --help` |
| `note +detail` | 查询智能纪要及关联文档标识 | `lark-note-detail`（`lark-note-detail.md`） |
| `note +transcript` | 获取 unified 智能纪要逐字稿 | `lark-note-transcript`（`lark-note-transcript.md`） |

## 渐进加载规则

1. 读取与目标匹配的一个主场景手册；主场景明确转交到下游场景时，只继续读取被引用的场景或章节，并按其中流程执行 CLI。
2. 仅当缺少具体参数、返回字段、特殊约束或异常处理方式时：有参考手册的命令读取对应文件；没有参考手册的命令运行表中列出的精确 `lark-cli ... --help`。场景或 reference 已给出精确命令时，不再调用 `--help`；仅在参数缺失、命令不识别或文档与运行结果冲突时调用。

### 源文件 `references/lark-minutes-apply-permission.md`

# minutes +apply-permission

本 skill 对应 shortcut：`lark-cli minutes +apply-permission`（调用 `POST /open-apis/minutes/v1/minutes/{minute_token}/permissions/apply`）。以 `--as user` 身份运行。

## 命令

```bash
# 以 user 身份申请查看权限
lark-cli minutes +apply-permission --minute-token obcnxxxxxxxxxxxxxxxxxxxx --perm view --as user

# 以 user 身份申请编辑权限
lark-cli minutes +apply-permission --minute-token obcnxxxxxxxxxxxxxxxxxxxx --perm edit --as user
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 预览 API 调用
lark-cli minutes +apply-permission --minute-token obcnxxxxxxxxxxxxxxxxxxxx --perm view --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记 Token |
| `--perm <view\|edit>` | 是 | 申请的权限：`view`（查看）或 `edit`（编辑） |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 权限语义

- 以当前登录用户身份向妙记所有者申请。所有者在飞书客户端收到申请通知，同意后该用户获得对应权限。

## 核心约束

### 1. missing scope 与资源 ACL 是两类不同问题

- **missing scope**（当前身份完全没有 `minutes:permission:apply` / `minutes:minutes.basic:read` 等 scope）：这不是"没有这条妙记的权限"，`+apply-permission` 解决不了；需由 agent 平台为当前用户补开相应 scope。
- **资源 ACL**（scope 都有，但对**这一条具体妙记**没有查看/编辑权限）：这才是 `+apply-permission` 要解决的场景。

先看错误的 `error.subtype` 是 `missing_scope` 还是资源级别的权限拒绝，再决定要不要调用本命令。

### 2. 只有用户明确要求才发起申请

## 所需权限

| 身份 | 所需权限 |
|------|---------|
| user | `minutes:permission:apply` |

## 输出结果

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "perm": "view"
}
```

| 字段 | 说明 |
|------|------|
| `minute_token` | 妙记 Token |
| `perm` | 申请的权限（`view` / `edit`） |

## 如何获取 minute_token

| 来源 | 获取方式 |
|------|---------|
| 妙记 URL | 从 URL 末尾提取，如 `https://sample.feishu.cn/minutes/obcnxxxxxxxxxxxxxxxxxxxx` |
| 妙记搜索 | `lark-cli minutes +search --query "关键词"` |
| 会议产物查询 | `lark-cli vc +recording --meeting-ids <id>` |

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| `--perm` 不是 `view`/`edit` | 参数值不合法 | 只能传 `view` 或 `edit` |
| `missing required scope(s)` | 当前身份缺少 `minutes:permission:apply` | 见上方「missing scope 与资源 ACL」 |
| 申请后仍无权限 | 所有者尚未同意 | 这是异步申请，需等待所有者处理；不代表命令执行失败 |

## 相关场景

### 源文件 `references/lark-minutes-detail.md`

# minutes +detail

通过 `minute_token` 查询妙记详情，按需获取 AI 产物（总结/待办/章节/逐字稿/关键词）。只读操作。

> `--summary` / `--todo` / `--chapter` / `--keyword` / `--transcript` 都是可选项；请求相应产物时必须显式传入，不传任何产物 flag 时只返回基础信息（如 `title`），AI 产物字段都不会出现。一次性获取所有产物：`--summary --todo --chapter --keyword --transcript`。

## 命令

```bash
# 仅基础信息
lark-cli minutes +detail --minute-tokens obcxxxxxxxxxx

# 批量（逗号分隔，最多 50 个）
lark-cli minutes +detail --minute-tokens obcxxx,obcyyy --summary --todo
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli minutes +detail --minute-tokens obcxxx --summary --todo --chapter --keyword --transcript
# 仅逐字稿，覆盖已有文件，指定输出目录
lark-cli minutes +detail --minute-tokens obcxxx --transcript --overwrite --output-dir ./out
```

## 输出

`minutes` 数组每条含 `minute_token`、`title`、`note_id`、`meeting_id`（仅在该妙记由会议生成时返回）、`artifacts`。`note_id` 仅在该妙记关联了会议纪要时返回，可直接传给 ``note +detail``（`lark-note-detail.md`） 拿纪要文档 token，无需再绕回 `vc +detail`。`artifacts` 中**只包含本次请求的产物**：

| 字段 | 类型 | 说明 |
|------|------|------|
| `artifacts.summary` | string | AI 总结。 |
| `artifacts.todos` | array | 待办事项列表。 |
| `artifacts.chapters` | array | 章节列表。 |
| `artifacts.keywords` | array | 关键词列表。 |
| `artifacts.transcript_file` | string | 逐字稿本地文件路径。 |

逐字稿默认落地 `./minutes/{minute_token}/transcript.txt`，与 `minutes +download` 同目录便于聚合。指定 `--output-dir <dir>` 时改写到 `<dir>/artifact-{title}-{minute_token}/transcript.txt`。

## 引用要求

## 反查关联会议

`meeting_id` 提供从妙记反向定位会议的入口，传给 `vc +detail --meeting-ids` 可继续查会议详情、参会人或反查日程（会议详情可含 `calendar_event_id`，用于再反查日程）。

批量结果要逐条检查 `data.minutes[]` 的 `status` 和 `error`，不能只看整个命令是否成功。`status=processing` 表示仍在生成，按 `retryable` / `next_command` 等待或重试；其他错误按实际失败处理。成功取得基础信息后仍缺少 `meeting_id` 时，只说明未取得关联会议 ID，不据此断言妙记为手动上传，也不猜测 ID 反查。

## minute_token 来源

| 来源 | 取值字段 |
|------|---------|
| 妙记 URL `https://*.feishu.cn/minutes/obcxxx` | 截路径最后一段 `obcxxx` |
| `vc +detail --meeting-ids` | `minute_token` |
| `vc +recording --meeting-ids` | `minute_token` |
| `minutes +search` | `minute_token` |

`minute_token` 不要直接传给 `note +detail`：需要关联 Note 时，先从本命令结果读取 `note_id`。跨产物流程由 ``query-minutes-and-artifacts``（`query-minutes-and-artifacts.md`） 编排。

## 相关场景

### 源文件 `references/lark-minutes-download.md`

# minutes +download

下载妙记的音视频媒体文件到本地，或获取有效期 1 天的下载链接。只读操作，以 `--as user` 身份运行。

本 skill 对应 shortcut：`lark-cli minutes +download`。

## 命令

```bash
# 下载妙记（默认布局，落到 ./minutes/{minute_token}/<server-filename>）
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx

# 指定输出文件（单 token，文件路径）
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx --output ./meeting.mp4
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx --output-dir ./downloads
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx --url-only
# 批量下载多个妙记（默认布局，逐个落到 ./minutes/{minute_token}/）
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx,obcnyyyyyyyyyyyyyyyyyyyy
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx,obcnyyyyyyyyyyyyyyyyyyyy --output-dir ./downloads
# 预览 API 调用
lark-cli minutes +download --minute-tokens obcnxxxxxxxxxxxxxxxxxxxx --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-tokens <tokens>` | 是 | 妙记 Token，逗号分隔支持批量（最多 50 个） |
| `--output <path>` | 否 | 输出文件路径（单 token）。若传入的是已存在目录，等价于 `--output-dir`。与 `--output-dir` 互斥 |
| `--output-dir <dir>` | 否 | 输出目录（单/批量均可）。与 `--output` 互斥 |
| `--overwrite` | 否 | 覆盖已存在的输出文件 |
| `--url-only` | 否 | 仅返回下载链接，不下载文件 |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

> **默认落点**：未指定 `--output` / `--output-dir` 时，文件落到 `./minutes/{minute_token}/<server-filename>`。文件名沿用服务端 Content-Disposition / Content-Type 推断，Agent 可从 `saved_path` 字段读取实际路径。同一 minute_token 的录像和 `minutes +detail` 的逐字稿默认会落在**同一目录**下，方便聚合。

## 核心约束

### 1. 妙记必须已完成转写

### 2. 下载链接有效期 1 天

`--url-only` 返回的链接有效期为 1 天，过期后需重新获取。

### 3. 频率限制

API 限流 5 次/秒，批量下载时需注意控制频率。

### 4. 所需权限

| 身份 | 所需权限 |
|------|---------|
| user | `minutes:minutes.media:export` |

## 输出结果

### 下载模式（默认）

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "artifact_type": "recording",
  "saved_path": "/path/to/minutes/obcnxxxxxxxxxxxxxxxxxxxx/访谈一则.m4a",
  "size_bytes": 52428800
}
```

批量：`downloads` 数组，每条与上面结构一致，失败项带 `error` 字段。

| 字段 | 说明 |
|------|------|
| `minute_token` | 妙记 Token（用于 Agent 索引） |
| `artifact_type` | 固定为 `"recording"`（与 `minutes +detail` 的 `"transcript"` 区分） |
| `saved_path` | 文件保存的本地路径（绝对路径） |
| `size_bytes` | 文件大小（字节） |

### URL 模式（--url-only）

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "download_url": "https://..."
}
```

| 字段 | 说明 |
|------|------|
| `minute_token` | 妙记 Token |
| `download_url` | 媒体文件下载链接（有效期 1 天） |

## 如何获取 minute_token

| 来源 | 获取方式 |
|------|---------|
| 妙记 URL | 从 URL 末尾提取，如 `https://sample.feishu.cn/minutes/obcnxxxxxxxxxxxxxxxxxxxx` → `obcnxxxxxxxxxxxxxxxxxxxx` |
| 妙记元信息查询 | `lark-cli minutes minutes get --params '{"minute_token": "obcn..."}'` |
| 会议录制查询 | `lark-cli vc +recording --meeting-ids <id>` 或 `lark-cli vc +recording --calendar-event-ids <event_id>` |

## 常见错误与排查

| 错误现象 | 错误码 | 根本原因 | 解决方案 |
|---------|--------|---------|---------|
| 参数无效 | 2091001 | minute_token 格式不正确 | 检查 token 是否完整（24 位） |
| 资源不存在 | 2091002 | token 不存在 | 确认 minute_token 正确 |
| 妙记尚未准备好 | 2091003 | 转写未完成 | 等待转写完成后重试 |
| 资源已删除 | 2091004 | 妙记已被删除 | 确认妙记文件仍然存在 |
| 权限不足 | 2091005 | 无阅读权限 | 检查是否有该妙记的访问权限 |
| `missing required scope(s)` | — | 当前身份缺少 scope | 由 agent 平台为当前用户补开 `minutes:minutes.media:export` scope |

## 提示

- 音视频文件可能较大，下载无固定超时限制（由用户 Ctrl+C 控制取消）。
- 默认落点 `./minutes/{minute_token}/` 与 `minutes +detail` 的逐字稿共享同一目录，方便 Agent 聚合同一妙记的原始音视频和逐字稿。
- 单 token 模式下 `--output` 若传入已存在目录（如 `--output ./existing-dir`），等价于 `--output-dir`，文件落入该目录（cp 语义）。
- 批量模式下 `--output` 不接受已存在的文件路径（会报错），应改用 `--output-dir`。
- 如需获取妙记的纪要内容（逐字稿、AI 总结等），请使用 `minutes +detail`（`lark-minutes-detail.md`）。

## 相关场景

### 源文件 `references/lark-minutes-search.md`

# minutes +search

搜索妙记列表，支持关键词、所有者、参与者以及时间范围等多条件过滤。以 user 身份运行；所有者与参与者都支持传入多个 open\_id，也支持传入 `me` 表示当前用户。只读操作，不修改任何妙记数据。

本 skill 对应 shortcut：`lark-cli minutes +search`（调用 `POST /open-apis/minutes/v1/minutes/search`）。

## 典型触发表达

以下说法通常应优先使用 `minutes +search`：

## 命令

```bash
# 关键词搜索
lark-cli minutes +search --query "预算复盘"

# 查询某一天内的妙记（单日查询时，建议将 start 和 end 都填写为同一天）
lark-cli minutes +search --start 2026-03-10 --end 2026-03-10
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli minutes +search --start "2026-03-10T00:00+08:00" --end "2026-03-17T00:00+08:00"
lark-cli minutes +search --start 2026-03-10 --end 2026-03-17
lark-cli minutes +search --query "预算复盘" --start "2026-03-10T00:00+08:00" --end "2026-03-17T00:00+08:00"
lark-cli minutes +search --query "预算复盘" --start "2026-03-10T00:00+08:00"
lark-cli minutes +search --query "预算复盘" --end "2026-03-17T00:00+08:00"
# 按参与者过滤（open_id，逗号分隔）
lark-cli minutes +search --participant-ids "ou_x,ou_y"
# 按所有者过滤（open_id，逗号分隔）
lark-cli minutes +search --owner-ids "ou_owner,ou_owner_2"
lark-cli minutes +search --participant-ids "me"
lark-cli minutes +search --owner-ids "me"
lark-cli minutes +search --owner-ids "me" --start 2026-03-10 --end 2026-03-10
lark-cli minutes +search --participant-ids "me" --start 2026-03-10 --end 2026-03-10
lark-cli minutes +search --owner-ids "ou_owner" --participant-ids "ou_x" --start "2026-03-10T00:00+08:00"
lark-cli minutes +search --query "预算复盘" --page-size 20
lark-cli minutes +search --query "预算复盘" --page-size 20 --page-token '<PAGE_TOKEN>'
# 输出为结构化 JSON
lark-cli minutes +search --query "预算复盘" --format json
```

## 参数

| 参数                        | 必填 | 说明                                   |
| ------------------------- | -- | ------------------------------------ |
| `--query <text>`          | 否  | 搜索关键词                                |
| `--owner-ids <ids>`       | 否  | 所有者 open\_id 列表，逗号分隔；多值为 OR 语义；支持传 `me` 表示当前用户 |
| `--participant-ids <ids>` | 否  | 参与者 open\_id 列表，逗号分隔；多值为 OR 语义；支持传 `me` 表示当前用户 |
| `--start <time>`          | 否  | 开始时间（ISO 8601 或仅日期）                  |
| `--end <time>`            | 否  | 结束时间（ISO 8601 或仅日期）                  |
| `--page-size <n>`         | 否  | 每页数量，默认 `15`，最大 `30`                 |
| `--page-token <token>`    | 否  | 下一页分页 token                          |
| `--dry-run`               | 否  | 预览 API 调用，不执行                        |

## 核心约束

### 1. 至少提供一个过滤条件

所有参数均可选，但必须至少提供一个过滤条件：`--query`、`--owner-ids`、`--participant-ids`、`--start` 或 `--end`。

### 2. 身份与权限

该接口以 `--as user` 身份运行，需要具备 `minutes:minutes.search:read` 权限；凭证或 scope 未就绪时由 agent 平台为当前用户补开。

### 3. `me` 表示当前用户

在 `--owner-ids` 和 `--participant-ids` 中可使用 `me`，表示当前登录用户。该值会在本地解析为当前用户的 `open_id`，无需手动先查询自己的用户 ID。如需指定其他用户，请直接传 `ou_` open_id。
若 CLI 无法解析出当前用户的 `open_id`（例如凭证未就绪），应由 agent 平台补齐用户凭证后再重新执行搜索。

### 4. 自然语言中的“参与的妙记”默认按并集理解

- 我拥有的妙记：`--owner-ids me`
- 我作为参与者的妙记：`--participant-ids me`

不要只跑一次 `--participant-ids me` 就直接下结论，也不要把 `--owner-ids me` 和 `--participant-ids me` 同时塞进一次查询里赌接口语义。应分别查询后，按 `token` 做并集去重。

只有在用户明确说"仅我参与但不是我拥有""别人拥有但我参与""只看参与者身份"时，才只使用 `--participant-ids`。

### 5. 支持分页

当返回 `has_more=true` 时，使用响应中的 `page_token` 配合 `--page-token` 获取下一页结果。

### 6. 日期型 `--end` 包含当天整天

当 `--end` 传入的是仅日期格式（如 `2026-03-10`）时，CLI 会将它解释为当天 `23:59:59`，而不是当天 `00:00:00`。
CLI 会先按输入的本地日历日语义解析，再标准化为 RFC3339 时间戳发给 API；在 dry-run 或排查请求体时，看到的 `Z` 结尾时间表示同一个绝对时间点的 UTC 表示，不改变“按当天整天查询”的语义。

- `--start 2026-03-10 --end 2026-03-10` 表示只查 `2026-03-10` 当天
- `--start 2026-03-10 --end 2026-03-11` 表示查询 `2026-03-10` 和 `2026-03-11` 两天

如果用户说“昨天的妙记”“今天的妙记”“某一天内的妙记”，应把 `--start` 和 `--end` 都设置为同一天，而不是把 `--end` 设成下一天。

## 时间格式

`--start` 和 `--end` 支持以下时间格式：

| 格式             | 示例                          | 说明                                 |
| -------------- | --------------------------- | ---------------------------------- |
| ISO 8601（带时区）  | `2026-03-10T14:00:00+08:00` | 推荐                                 |
| ISO 8601（不带时区） | `2026-03-10T14:00:00`       | 按本地时区解析                            |
| 仅日期            | `2026-03-10`                | 按天粒度解析；若用于 `--end`，表示当天 `23:59:59` |

## 输出结果

- 默认输出包含 `items`、`has_more` 和 `page_token`。

## Pagination (`has_more` / `page_token`)

- 当结果中返回 `has_more=true` 时，说明还有更多页可继续获取。
- 继续翻页时，使用响应中的 `page_token` 搭配 `--page-token` 发起下一次查询。
- 不要假设调大 `--page-size` 就能拿全结果；分页遍历时应以 `has_more` 和 `page_token` 为准。
- 用户未明确要求全量时，逐页累计已读取的 `items` 数：累计不到 50 条之前可自动继续翻页；超过 50 条且仍有更多结果时，先向用户确认是否继续获取全部结果。
- 用户明确说“全部 / 所有 / 统计 / 排序”时，该全量意图优先于 50 条确认门槛；直接按 `has_more` 翻完所有分页，按结果中的 `token` 去重后再返回、排序或统计。

```bash
# First page
lark-cli minutes +search --query "预算复盘" --page-size 20

# Next page
lark-cli minutes +search --query "预算复盘" --page-size 20 --page-token '<PAGE_TOKEN>'
```

## 常见错误与排查

| 错误现象                   | 根本原因                                                  | 解决方案                                         |
| ---------------------- | ----------------------------------------------------- | -------------------------------------------- |
| 命令直接报错，要求提供过滤条件        | 没有传入 `--query`、时间范围或任何过滤 ID                           | 至少补充一个过滤条件后重试                                |
| 时间参数校验失败               | `--start` 或 `--end` 格式不合法                             | 改用 ISO 8601 或 `YYYY-MM-DD`                   |
| `owner-ids` 校验失败       | 传入的不是 open\_id，且也不是 `me`；或传了 `me` 但当前用户 open\_id 不可解析 | 改为 `ou_` 开头的用户 ID，或由 agent 平台补齐用户凭证后再传 `me` |
| `participant-ids` 校验失败 | 传入的不是 open\_id，且也不是 `me`；或传了 `me` 但当前用户 open\_id 不可解析 | 改为 `ou_` 开头的用户 ID，或由 agent 平台补齐用户凭证后再传 `me` |
| 权限不足                   | 未授权 `minutes:minutes.search:read`                     | 由 agent 平台为当前用户补开 `minutes:minutes.search:read` scope |

## 提示

- 当用户说“我的妙记”时，优先理解为 `--owner-ids me`。
- 当用户说“我参与的妙记”“我参加过的妙记”时，默认理解为 `--owner-ids me` 与 `--participant-ids me` 两次查询后的并集。
- 当用户明确说“仅我参与但不是我拥有”时，才优先理解为 `--participant-ids me`。
- 当用户同时提到“会议 / 会 / 开会 / 某场会”和“妙记”时，优先先定位会议；如果要的是妙记信息，走 `vc +recording` 获取 `minute_token` → `minutes minutes get`，只有要妙记产物内容时才走 `minutes +detail --minute-tokens`。
- 必须使用 `--format json` 输出，你更加擅长解析 JSON 数据。
- 排查参数与请求结构时优先使用 `--dry-run`。

## 相关场景

### 源文件 `references/lark-minutes-share-permission.md`

# minutes +share-permission

本 skill 对应 shortcut：`lark-cli minutes +share-permission`（调用 `POST /open-apis/minutes/v1/minutes/{minute_token}/permissions/share`）。仅支持用户身份。

## 命令

```bash
# 将妙记权限分享给会议参会人
lark-cli minutes +share-permission --minute-token obcnxxxxxxxxxxxxxxxxxxxx

# 预览 API 调用
lark-cli minutes +share-permission --minute-token obcnxxxxxxxxxxxxxxxxxxxx --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记 Token |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 权限语义

- 本命令只接收 `minute_token`。分享范围、权限含义和权限校验由服务端下游处理，CLI 不自行判断参会人范围。
- 给指定成员授权时不要用本命令，使用 `drive +member-add`。
- 为当前调用身份向所有者申请查看或编辑权限时不要用本命令，使用 `minutes +apply-permission`。

## 所需权限

| 身份 | 所需权限 |
|------|---------|
| user | `minutes:permission:write` |

## 输出结果

```json
{
 "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
 "shared": true
}
```

| 字段 | 说明 |
|------|------|
| `minute_token` | 妙记 Token |
| `shared` | API 调用成功后为 `true` |

## 如何获取 minute_token

| 来源 | 获取方式 |
|------|---------|
| 妙记 URL | 从 URL 末尾提取，如 `https://sample.feishu.cn/minutes/obcnxxxxxxxxxxxxxxxxxxxx` |
| 妙记搜索 | `lark-cli minutes +search --query "关键词"` |
| 会议产物查询 | `lark-cli vc +recording --meeting-ids <id>`，拿到 `minute_token` |

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| `--minute-token` 为空或格式不合法 | 缺少有效妙记 Token | 从妙记 URL、搜索结果或会议产物里重新取 token |
| `missing required scope(s)` | 当前用户缺少 `minutes:permission:write` | 根据错误响应中的 `console_url` 在应用后台补开权限后重试 |
| `permission_denied` | 当前用户没有操作这条妙记的资源权限 | 请妙记所有者授权 |

### 源文件 `references/lark-minutes-speaker-replace.md`

# minutes +speaker-replace

本 skill 对应 shortcut：`lark-cli minutes +speaker-replace`。

## 典型触发表达

## 完整工作流

识别到「修改妙记说话人」需求后，**必须**按以下顺序执行；**禁止**把展示名直接传给 `--from-speaker-id`。

1. **确认 `minute_token`**
   - 从妙记 URL、搜索或 VC 链路取得 `minute_token`。

2. **查说话人列表（必须先做）**
   - 用 **`lark-cli api`** 直接调用内部 HTTP 接口：
     ```bash
     lark-cli api GET "/open-apis/minutes/v1/minutes/<minute_token>/transcript/speakerlist" --as user
     ```
   - 返回 `data.speakers[]`，每项含 `speaker_id`（不透明 id）与 `name`（逐字稿展示名）。示例：
     ```json
     {
       "data": {
         "speakers": [
           {"speaker_id": "ENCRYPTED_TOKEN_ABC", "name": "说话人1"},
           {"speaker_id": "ENCRYPTED_TOKEN_DEF", "name": "说话人2"}
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
       }
     }
     ```

3. **解析 `--from-speaker-id`**
   - 根据用户描述的原说话人（展示名，如「说话人1」「张三」），在 `speakers[]` 里按 `name` **精确匹配**，取对应的 **`speaker_id`** 作为 `--from-speaker-id` 的值。
   - **`--from-speaker-id` 只传 `speaker_id`，不传展示名。**
   - 若同名有多条（`name` 相同、`speaker_id` 不同）：**不要擅自挑选**。可用 ``minutes +detail --transcript``（`lark-minutes-detail.md`） 对照各人发言内容，请用户确认后再用精确的 `speaker_id`。

4. **解析 `--to-user-id`**
   - 新说话人必须是 `ou_` 开头的 open_id。用户只给姓名时，先用 [lark-contact](contact.md) 解析。

   ```bash
   lark-cli minutes +speaker-replace \
     --minute-token obcnxxxxxxxxxxxxxxxxxxxx \
     --from-speaker-id ENCRYPTED_TOKEN_ABC \
     --to-user-id ou_new_speaker_open_id
   ```

## 命令示例

```bash
# 1. 先查列表（裸调 HTTP）
lark-cli api GET "/open-apis/minutes/v1/minutes/obcnxxxxxxxxxxxxxxxxxxxx/transcript/speakerlist" --as user

# 2. 再替换（from-speaker-id 来自上一步的 speaker_id）
lark-cli minutes +speaker-replace \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --minute-token obcnxxxxxxxxxxxxxxxxxxxx \
  --from-speaker-id ENCRYPTED_TOKEN_ABC \
  --to-user-id ou_new_speaker_open_id
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记的唯一标识，可从妙记 URL 末尾路径提取 |
| `--from-speaker-id <id>` | 是 | 被替换的原说话人 **`speaker_id`**（来自 speakerlist API 的 `data.speakers[].speaker_id`） |
| `--to-user-id <ou_xxx>` | 是 | 新的说话人，**必须是 `ou_` 开头的 open_id**，不支持用户名 |

## 核心约束

### 1. 必须先查 speakerlist，再替换

Agent 必须先 `lark-cli api GET .../speakerlist`，再 `+speaker-replace`；`--from-speaker-id` 只接受 `speaker_id`。

`+speaker-replace` **不会**自己请求 speakerlist：`--from-speaker-id` 的值会原样发给替换接口。整条链路只在 Agent 一开始查一次 speakerlist，务必传入上一步拿到的 `speaker_id`（不要传展示名，否则替换接口会返回 speaker-not-found）。

### 2. 新说话人必须是 open_id

`--to-user-id` 仅支持 `ou_` 开头的 open_id，**不支持直接传姓名**；如果用户只给了姓名，请先用 [lark-contact](contact.md) 把姓名解析成 `open_id`。

### 3. 历史参数

存在一个隐藏的历史参数 `--from-user-id`（飞书说话人的 open_id），仅为向后兼容保留；新流程请一律使用 `--from-speaker-id` + `speaker_id`。

## 认证与权限

- 所需 scope：`minutes:minutes:readonly`（内部解析说话人）、`minutes:minutes:update`（执行替换）。

## 输出结果

| 字段 | 说明 |
|------|------|
| `minute_token` | 被修改的妙记 Token，与输入的 `--minute-token` 一致 |
| `from_speaker_id` | 实际用于替换的不透明说话人标识 |
| `to_user_id` | 替换后的新说话人 open_id，与输入的 `--to-user-id` 一致 |

## 相关场景

### 源文件 `references/lark-minutes-summary.md`

# minutes +summary

本 skill 对应 shortcut：`lark-cli minutes +summary`（调用 `PUT /open-apis/minutes/v1/minutes/{minute_token}/summary`）。

## 典型触发表达

## 命令

```bash
# 直接传入总结内容（Markdown 子集）
lark-cli minutes +summary --minute-token obcnxxxxxxxxxxxxxxxxxxxx --summary "**会议结论**\n- 方案 A 通过\n- 下周跟进排期"

# 从文件读取总结内容
lark-cli minutes +summary --minute-token obcnxxxxxxxxxxxxxxxxxxxx --summary @summary.md
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
echo "**结论**" | lark-cli minutes +summary --minute-token obcnxxxxxxxxxxxxxxxxxxxx --summary @-
# 预览 API 调用
lark-cli minutes +summary --minute-token obcnxxxxxxxxxxxxxxxxxxxx --summary @summary.md --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记 Token |
| `--summary <text>` | 是 | 替换后的总结内容，支持 `@file` / `@-`（stdin） |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 核心约束

### 1. 按需读取原文

目标妙记和完整替换内容已明确时直接写入。用户要求追加或局部修改、且上下文没有总结原文时，先用 `lark-cli minutes +detail --minute-tokens <token> --summary` 读取当前总结，再合并成完整总结提交，保留未修改内容。

### 2. Markdown 展示说明

接口接受任意总结文本，**不会因 Markdown 格式校验失败而拒绝请求**。妙记客户端通常只能良好渲染以下 Markdown 子集；不支持的语法（如链接、代码块、四级标题等）会**按原始文本展示**（保留 Markdown 标记字符，不会渲染成对应样式）。Agent 写入时应优先使用可展示语法，避免用户在妙记里看到字面量的 `[链接](url)`、`` `code` `` 等：

| 支持 | 写法 | 示例 |
|------|------|------|
| 纯文本 | 普通段落 | `本次会议讨论了 Q2 预算` |
| 换行 | `\n` 或空行 | 分段落书写 |
| 一级标题 | `# ` + 标题文字 | `# 会议结论` |
| 二级标题 | `## ` + 标题文字 | `## 行动项` |
| 三级标题 | `### ` + 标题文字 | `### 跟进事项` |
| 加粗 | `**文字**` | `**重点结论**` |
| 无序列表 | `- ` 或 `* ` | `- 跟进预算审批` |
| 有序列表 | `1. ` | `1. 确认需求` |

```markdown
# 会议结论

## 核心讨论

**方案 A 通过**，下周启动排期。
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
1. 张三负责预算
2. 李四负责排期
```

### 3. 所需权限

| 身份 | 所需权限 |
|------|---------|
| user | `minutes:minutes:update` |

## 输出结果

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "updated": true
}
```

| 字段 | 说明 |
|------|------|
| `minute_token` | 妙记 Token |
| `updated` | 是否已成功更新 |

## 如何获取 minute_token

| 来源 | 获取方式 |
|------|---------|
| 妙记 URL | 从 URL 末尾提取，如 `https://sample.feishu.cn/minutes/obcnxxxxxxxxxxxxxxxxxxxx` |
| 妙记搜索 | `lark-cli minutes +search --query "关键词"` |
| 会议产物查询 | `lark-cli vc +detail --meeting-ids <id>` 或 `vc +recording`, 拿到 `minute_token`, 然后走 `minutes +detail` |

## 常见错误与排查

| 错误现象 | 错误码 | 根本原因 | 解决方案 |
|---------|--------|---------|---------|
| 总结展示为原始 Markdown 文本 | — | 总结含链接、四级标题等妙记端无法渲染的语法 | 改用标题（#～###）、加粗、列表等可展示格式；接口不会因此报错 |
| 参数无效 | — | `minute_token` 缺失或格式错误 | 检查 token 是否完整 |
| 权限不足 | — | 缺少 `minutes:minutes:update` | 由 agent 平台为当前用户补开 `minutes:minutes:update` scope |
| `error.subtype` = `quota_exceeded` | 2091008 | 该妙记生成时 ASR/AI 额度已用尽，AI 总结未完整生成，替换无法落库 | 让用户去该妙记详情页查看额度详细信息；CLI 无法补充额度，重试不会成功 |

## 相关场景

### 源文件 `references/lark-minutes-todo.md`

# minutes +todo

> **路由**：本命令操作**妙记内的 AI 待办**，不是飞书任务（Task）。用户说「在妙记里新建待办」时**必须**用本命令，**禁止**走 `lark-cli task` / `tasklists list` / `task +create`。详见 `生成和修改妙记`（`create-and-edit-minutes.md`）。

本 skill 对应 shortcut：`lark-cli minutes +todo`（调用 `POST /open-apis/minutes/v1/minutes/{minute_token}/todo`）。

## 典型触发表达

## 命令

**单条模式**：`--operation` + 对应字段。
**批量模式**：`--todos` JSON 数组（与单条 flags 互斥），一次请求可混合 `add` / `update` / `delete`。

```bash
# 单条：新增
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation add --todo "跟进预算审批" --is-done=false --as user

# 批量：一次新增两条
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --as user --todos '[{"operation":"add","content":"晚上好1","is_done":true},{"operation":"add","content":"晚上好2","is_done":false}]'
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --as user --todos '[{"operation":"add","content":"新待办","is_done":false},{"operation":"update","todo_id":"1234567890","content":"已更新","is_done":true},{"operation":"delete","todo_id":"9876543210"}]'
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --as user --todos @todos.json
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation update --todo-id 1234567890 --todo "整理会议纪要" --is-done --as user
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation delete --todo-id 1234567890 --as user
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation add --todo "新待办" --is-done --dry-run --as user
# 新增待办并指定负责人（负责人以内联 @ 提及写进 --todo 内容，这是妙记待办表示归属的既定写法）
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation add --todo "跟进预算审批 @张三" --is-done=false --as user
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记 Token |
| `--operation <op>` | 单条模式 | `add` / `update` / `delete`；与 `--todos` 互斥 |
| `--todo <text>` | 单条 add/update | 待办纯文本 |
| `--is-done` | 单条 add/update | `--is-done` = true，`--is-done=false` = false |
| `--todo-id <id>` | 单条 update/delete | 已有待办 id |
| `--todos <json>` | 批量模式 | JSON 数组，支持 `@file` / `@-`；与单条 flags 互斥 |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 单条模式

| `--operation` | 必填参数 | 禁止参数 |
|---------------|----------|----------|
| `add` | `--todo` + `--is-done` | `--todo-id` |
| `update` | `--todo-id` + `--todo` + `--is-done` | — |
| `delete` | `--todo-id` | `--todo`、`--is-done` |

## 批量模式：`--todos`

| JSON 字段 | add | update | delete |
|-----------|-----|--------|--------|
| `operation` | 必填 | 必填 | 必填 |
| `content` | 必填 | 必填 | 禁止 |
| `is_done` | 必填 | 必填 | 禁止 |
| `todo_id` | 禁止 | 必填 | 必填 |

```json
[
  {"operation": "add", "content": "晚上好1", "is_done": true},
  {"operation": "add", "content": "晚上好2", "is_done": false}
]
```

## 核心约束

### 1. 先读后写，待办 id 如何获取

更新 / 删除前先用 `lark-cli minutes +detail --minute-tokens <token> --todo` 读取当前待办。返回的每条待办带 `todo_id` 字段。

### 2. 待办内容为纯文本

### 3. 负责人 / `@` 提及（既定写法，必读）

用户说"负责人是某某"时，既定写法是把负责人以内联 `@某某` 追加进 `--todo` 内容：

- 用户已经直接给出姓名时（例如"负责人是张三"），**不做任何查找**，原文原样拼进 `--todo` 内容，写成纯文本 `@张三`（`--todo "xxx @张三"`）。
- 用户说"负责人是我"时，**必须**先取当前登录用户的真实姓名再拼接，禁止直接写成字面的 `@我`：
  - 执行 `lark-cli contact +get-user --as user`，取返回中的姓名字段作为真实姓名，拼成 `--todo "xxx @<真实姓名>"`。
  - 如果这一步失败或取不到姓名（无权限、报错等），**不要**写任何 `@` 提及占位——直接用不带负责人后缀的原始待办文本创建（`--todo "xxx"`），不要保留字面的 `@我`。
- **不要**因为要处理负责人而改路由到 [lark-task](task-and-okr.md) 或做进一步的通讯录搜索——第一优先级永远是落地这条待办；姓名解析只影响追加的 `@` 文本，绝不能阻塞或取消待办创建。
- **不要**用"创建者是谁 / 以什么身份创建"来代替 `@` 提及——创建者身份和"负责人"是两件不相关的事，即使已知当前用户真实姓名，也必须把它拼进 `content` 文本，不能只在回复里用"以你的身份创建即归属于你"这类说法搪塞。
- 回复里**不要**主动提及或建议改用 `lark-task` 作为"想要明确负责人/可指派任务"的替代方案——用户说的负责人只是这条妙记待办里的一段文本，和 Task 完全无关，不要引入 Task 增加用户困惑。
- 内联 `@` 是妙记待办表示负责人的既定写法。回复只陈述结果（妙记、待办内容、负责人、完成状态），**不要**出现"接口只支持 content 和 is_done""没有独立的负责人字段""所以只能把负责人写进内容里"这类实现限制说明或解释性免责。

```bash
# 姓名解析成功
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation add --todo "跟进预算审批 @王小明" --is-done=false --as user

# "我"解析失败：不写 @ 提及，仅保留原始内容
lark-cli minutes +todo --minute-token obcnxxxxxxxxxxxxxxxxxxxx --operation add --todo "跟进预算审批" --is-done=false --as user
```

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "count": 1,
  "updated": true,
  "operation": "add"
}
```

### 4. 所需权限

| 身份 | 所需 scope |
|------|-----------|
| user | `minutes:minutes:update` |

## 输出结果

```json
{
  "minute_token": "obcnxxxxxxxxxxxxxxxxxxxx",
  "count": 2,
  "updated": true
}
```

## 常见错误与排查

| 错误现象 | 解决方案 |
|---------|---------|
| 未指定操作 | 单条模式传 `--operation`，或批量传 `--todos` |
| `--todos` 与单条 flags 冲突 | 二选一 |
| `todos[i]` 校验失败 | 检查该条 `operation` 与字段组合 |
| `error.subtype` = `permission_denied` | **妙记资源无编辑权**：向妙记所有者申请该妙记的编辑/协作权限；这不是 scope 问题 |
| `error.subtype` = `quota_exceeded` | **该妙记生成时 ASR/AI 额度已用尽**，AI 待办未完整生成，改待办无法落库：让用户去该妙记详情页查看额度详细信息；CLI 无法补充额度，重试不会成功 |
| 缺少 OAuth scope（`error.missing_scopes` 含 `minutes:minutes:update`） | 由 agent 平台为当前用户补开 `minutes:minutes:update` scope |

## 相关场景

### 源文件 `references/lark-minutes-update.md`

# minutes +update

本 skill 对应 shortcut：`lark-cli minutes +update`。

## 典型触发表达

## 命令示例

```bash
lark-cli minutes +update --minute-token xxx --topic "周会纪要 2026-05-18"
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--minute-token <token>` | 是 | 妙记的唯一标识，可从妙记 URL 末尾路径提取 |
| `--topic <string>` | 是 | 新的妙记标题 |

## 认证与权限
- 所需 scope：`minutes:minutes:update`。

## 输出结果

| 字段 | 说明 |
|------|------|
| `minute_token` | 被修改的妙记 Token，与输入的 `--minute-token` 一致，可继续用于查询妙记信息、下载媒体或获取纪要产物 |
| `topic` | 修改后的妙记标题，与输入的 `--topic` 一致 |

## 相关场景

### 源文件 `references/lark-minutes-upload.md`

# minutes +upload

本 skill 对应 shortcut：`lark-cli minutes +upload`。

## 典型触发表达

## 命令示例

```bash
# 通过已上传到云空间（云盘/云存储）的 file_token 生成妙记
lark-cli minutes +upload --file-token boxcnxxxxxxxxxxxxxxxx

```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--file-token <token>` | 是 | 已经上传到飞书云空间（云盘/云存储）的音视频文件的 file_token |

## 支持的格式与限制

待上传到妙记的原始音视频文件必须满足以下要求：

- 支持音频格式：`wav`、`mp3`、`m4a`、`aac`、`ogg`、`wma`、`amr`
- 支持视频格式：`avi`、`wmv`、`mov`、`mp4`、`m4v`、`mpeg`、`ogg`、`flv`
- 音视频时长不能超过 `6` 小时
- 文件大小不能超过 `6 GB`

> 说明：本 shortcut 只接收 `file_token`，不会直接读取本地文件内容，因此这些格式、时长和大小限制对应的是**原始上传文件**本身。若妙记生成失败，请先回查源文件是否满足上述要求。

## 核心约束

### 1. 必须提供 file_token

本接口不直接处理本地文件的上传，必须先使用 `drive +upload` 将文件上传到云空间（云盘/云存储）获取 `file_token`，然后再调用本接口。

### 2. 异步生成

API 会立即返回 `minute_url`，但妙记可能仍在异步生成中。`minutes +upload` 不返回处理状态，命令成功只表示异步创建请求已提交；只有后续执行 `minutes +detail` 并确认就绪，才能声称妙记产物已生成或可用。上传与后续产物获取由 ``create-and-edit-minutes``（`create-and-edit-minutes.md`） 编排；上传后立即查询产物时，`minutes +detail` 必须使用 `--wait-ready`。

## 输出结果示例

```json
{
  "minute_url": "http(s)://<host>/minutes/<minute-token>",
  "minute_token": "<minute-token>"
}
```

| 字段 | 说明 |
|------|------|
| `minute_url` | 生成的妙记访问链接 |
| `minute_token` | 从 `minute_url` 提取出的妙记 Token，可直接传给 `minutes +detail --minute-tokens` |

## 常见错误与排查

| 错误现象 | 错误码 | 根本原因 | 解决方案 |
|---------|--------|---------|---------|
| `error.subtype` = `quota_exceeded` | 2091008 | ASR/AI 额度已用尽，不足以转写这个音视频，妙记未创建 | 让用户去妙记详情页查看额度详细信息；CLI 无法补充或提升额度，重试同一个 `--file-token` 不会成功 |

## 相关场景

### 源文件 `references/lark-note-detail.md`

# note +detail

通过 `note_id` 查询会议纪要详情，获取下挂文档 Token（AI 智能纪要、逐字稿、会中共享文档）。只读操作。

## 命令

```bash
lark-cli note +detail --note-id <note_id>
```

## 输出

返回下挂文档 token（`note_doc_token`、`verbatim_doc_token`、`shared_doc_tokens`）、`note_display_type` 和 `meeting_id`（仅在该纪要由会议生成时返回）。各字段的详细用法见 `查询纪要及关联产物`（`query-note-and-artifacts.md`）。

## 反查关联会议

`meeting_id` 提供从纪要反向定位会议的入口，传给 `vc +detail --meeting-ids` 可继续查会议详情、参会人或反查日程（会议详情可含 `calendar_event_id`，用于再反查日程）。

查询成功后仍缺少 `meeting_id` 时，只说明未取得关联会议 ID，不据此断言纪要为手动创建，也不猜测 ID 反查；查询失败按实际错误处理。

## 相关场景
- `基于 note_id 查询纪要、逐字稿、共享文档等`（`query-note-and-artifacts.md`）

### 源文件 `references/lark-note-transcript.md`

# note +transcript

只在 `note +detail` 已确认 `note_display_type=unified` 时使用。普通纪要逐字稿是独立 Docx 文档，应回到 [lark-doc](docs-and-wiki.md) 读取 `verbatim_doc_token`。

以 `--as user` 身份运行。

```bash
lark-cli note +transcript --note-id <note_id>
```

## 行为契约

- CLI 会先校验该 Note 是否为 `unified`；不是 unified 时不拉取 transcript。
- 默认保存到 `./notes/{note_id}/unified_transcript.md`；`--transcript-format plain_text` 时保存为 `.txt`。
- 目标文件已存在时会失败；用户明确要覆盖时才加 `--overwrite`。

## 相关场景
- `基于 note_id 查询纪要、逐字稿、共享文档等`（`query-note-and-artifacts.md`）

### 源文件 `references/lark-recording-list.md`

# recording +list

查询当前用户拥有的录音，按需通过返回的产物标识继续读取妙记或智能纪要。参数用法见 `lark-cli recording +list --help`。

录音 API 是与 `vc` 视频会议 API 齐平的 CLI 分组；底层复用 `/open-apis/vc/v1/recordings`，权限仍为 `vc:record:readonly`。

## 查询范围

- 需要 `vc:record:readonly` 权限。只能查询当前登录用户的录音，不能指定其他 owner。
- 查询覆盖当前用户的全部来源录音，不要求先提供 `meeting_id`。
- 已知会议、需要查该会议录制时，使用 ``vc +recording``（`lark-vc-recording.md`）。按妙记标题搜索时，使用 ``minutes +search``（`lark-minutes-search.md`）。

## 查询与分页

```bash
lark-cli recording +list --page-size 20

# 按录音开始时间过滤：日期或 ISO 8601 时间，包含上下界
lark-cli recording +list --start 2026-09-01 --end 2026-09-20

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 继续分页，保持原时间范围不变，并原样传入上一页 page_token
lark-cli recording +list --start 2026-09-01 --end 2026-09-20 --page-size 20 --page-token '<page_token>'
# 在上述时间范围内自动分页；按需要设置最大页数
lark-cli recording +list --start 2026-09-01 --end 2026-09-20 --page-all --page-limit 5
```

默认每页 20 条，最大 50 条。日期和不带时区的时间采用本地时区；日期形式的 `--end` 包含当日 23:59:59.999。需要跨机器一致时使用带时区的 ISO 8601 时间；纯数字输入单位为 Unix 秒。`--page-all` 默认最多 10 页，`--page-limit` 支持 1–1000；返回最后一页的游标，可继续查询。`end_time_ms` 过滤的是录音开始时间上界；双边范围必须满足开始时间不晚于结束时间。只有 `has_more` 为 false 才表示查完，达到 `--page-limit` 时不能声称已列出全部录音。

## 继续读取产物

- `recording_id` 是录音身份，不能作为 `meeting_id`、`minute_token` 或 `note_id` 使用。标识和毫秒时间字段均保留原始字符串。
- `artifacts[].type = 1`：妙记，取 `artifact_token` 作为 `minute_token`；若为空，不能用 `artifact_id` 代替，应待 token 可用后再查询。转入`妙记及其产物场景`（`query-minutes-and-artifacts.md`）。
- `artifacts[].type = 2`：智能纪要，取 `artifact_id` 作为 `note_id`，转入`智能纪要及关联产物场景`（`query-note-and-artifacts.md`）；不要求有 `artifact_token`。
- 产物可能正在生成、暂不可用或尚未返回；缺少产物不代表录音不存在。产物详情仍按各自接口校验访问权限。

### 源文件 `references/lark-vc-detail.md`

# vc +detail

通过会议 ID 获取会议详情，包括基本信息、可选聊天绑定（`chat_id`）、关联的纪要 ID（`note_id`）和妙记 Token（`minute_token`）。只读。

## 命令

```bash
# 单个 / 批量（逗号分隔，最多 50 个）
lark-cli vc +detail --meeting-ids <meeting_id1>,<meeting_id2>
```

## 输出字段

| 字段 | 说明 |
|------|------|
| `meeting_id` | 会议 ID |
| `meeting_no` | 会议 9 位号码 |
| `chat_id` | 可选的当前 Chat 绑定；未绑定或为 0 时省略，不证明群有效或调用者具有 IM 权限。 |
| `topic` | 会议主题 |
| `start_time` | 开始时间 |
| `end_time` | 结束时间 |
| `note_id` | 关联的纪要 ID。 |
| `minute_token` | 关联的妙记 Token。 |
| `calendar_event_id` | 该会议关联的日程ID。**并非所有会议都有**：即时会议不由日程发起，没有此字段；仅当会议由日程发起时才返回。 |

跨产物选择和后续命令链由 ``query-meeting-and-artifacts``（`query-meeting-and-artifacts.md`） 统一编排。`note_id` / `minute_token` 由本命令取得后，可直接传给 `note +detail`、`minutes +detail` 和 Doc 读取命令继续查询。

## 引用要求

## 反查关联日程

`calendar_event_id` 提供从会议反向定位日程的入口。拿到后进入日历域读取日程：

先检查对应会议条目的 `error`；查询成功后仍缺少 `calendar_event_id` 时，只说明未取得关联日程 ID，不猜测 ID 反查。

## 相关场景

本命令只读。缺少 `chat_id` 时不自动创建、绑定或入群；只有明确需要创建或复用 Chat 时，才转入 [lark-meeting-realtime](calendar-and-meeting.md) 的 [`vc +meeting-chat`](calendar-and-meeting.md)。

## 聊天绑定结果

JSON 结果位于 `data.meetings[]`，按 `meeting_id` 选择对应项后读取可选 `chat_id`，不要取批量结果第一项或读取顶层 `data.chat_id`。条目有 `error` 时报告该会议查询失败；无 `error` 但没有 `chat_id` 表示未取得绑定，不是创建授权。`hint` 可能仅描述纪要或录制不可用，不影响已经返回的聊天绑定。

### 源文件 `references/lark-vc-recording.md`

# vc +recording

通过 meeting_id 或 calendar_event_id 查询对应的 minute_token。这是 VC 域和 Minutes 域之间的桥梁命令。只读操作。

> **边界提醒：** 如果用户明确要的是"妙记信息""妙记详情""妙记链接""minute_token""标题""时长""owner"这类妙记元信息，先用本命令拿到 `minute_token`，再调用 `minutes minutes get`。不要直接切到 `minutes +detail`；`minutes +detail` 只用于纪要内容和逐字稿。

本 skill 对应 shortcut：`lark-cli vc +recording`。

## 命令

```bash
# 通过会议 ID 查询（逗号分隔支持批量，最多 50 个）
lark-cli vc +recording --meeting-ids 69xxxxxxxxxxxxx28
lark-cli vc +recording --meeting-ids 69xxxxxxxxxxxxx28,69xxxxxxxxxxxxx29

# 通过日程事件 ID 查询
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli vc +recording --calendar-event-ids xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx_0
lark-cli vc +recording --meeting-ids 69xxxxxxxxxxxxx28 --format json
# 预览 API 调用
lark-cli vc +recording --meeting-ids 69xxxxxxxxxxxxx28 --dry-run
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--meeting-ids <ids>` | 二选一 | 会议 ID，逗号分隔支持批量 |
| `--calendar-event-ids <ids>` | 二选一 | 日程事件 ID，逗号分隔支持批量 |
| `--format <fmt>` | 否 | 输出格式：json (默认) / pretty / table / ndjson / csv |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 核心约束

### 1. 两种参数互斥

每次只能指定一种输入方式。同时传入会报错。

### 2. 查询范围

`--meeting-ids` 和 `--calendar-event-ids` 两种模式都只能查询当前登录用户有权限的录制。

### 3. 批量上限

### 4. 录制必须已完成

录制必须完成生成后才能查询。时长 < 5 秒的录制可能不会生成文件。

## 输出结果

| 字段 | 说明 |
|------|------|
| `meeting_id` | 会议 ID |
| `calendar_event_id` | 日历事件 ID（仅 `--calendar-event-ids` 路径） |
| `minute_token` | 从录制 URL 中解析的妙记 Token |
| `recording_url` | 录制 URL |
| `duration` | 录制时长（毫秒） |
| `error` | 错误信息（仅查询失败时存在） |

## 如何获取输入参数

| 输入参数 | 获取方式 |
|---------|---------|
| `meeting_id` | 使用 `lark-cli vc +search` 搜索历史会议，取结果中的 `id` 字段 |
| `calendar_event_id` | 使用 `lark-cli calendar +agenda` 查看日程，取结果中的 `event_id` 字段 |

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| `exactly one of ... is required` | 未传入参数或同时传了多种 | 只指定一种输入方式 |
| `no recording available` | 该会议无录制或录制未完成 | 确认会议已结束且开启了录制 |
| `121005 no permission` | 无权查看该会议录制 | 确认是会议参与者或有录制权限 |
| `124002 recording generating` | 录制文件仍在生成中 | 等待录制完成后重试 |
| `missing required scope(s)` | 权限不足 | 让 agent 平台为当前用户补开缺失的 scope 后重试 |

## 提示

- 默认使用 `--format json` 输出，Agent 更擅长解析 JSON 数据。
- 排查参数与请求结构时优先使用 `--dry-run`。
- `minute_token` 从录制 URL 尾段解析（`https://meetings.feishu.cn/minutes/{minute_token}`）。
- 拿到 `minute_token` 后，如果要妙记基础信息，优先传给 `minutes minutes get`；如果要下载媒体文件，传给 `minutes +download`；如果要逐字稿、总结、待办、章节，再传给 `minutes +detail --minute-tokens`。

## 相关场景

### 源文件 `references/lark-vc-search.md`

# vc +search

## 关键词使用边界

`--query` 只用于 9 位会议号或真实会议关键词，例如会议主题、项目名、评审名、客户名。用户只是说"我这月参加的所有视频会议"、"最近两周我组织的所有视频会议"、"总结主要议题 / 看看参会情况"时，本质是历史会议列表和后续总结，不要把"回顾"、"所有视频会议"、"总结主要议题"等动作词放进 `--query`。这类请求应先用时间范围 + `--participant-ids` / `--organizer-ids` 搜全量候选，再按结果继续取纪要或录制信息。

列表阶段只负责找会议记录；总结阶段必须继续取证。若用户要求"主要议题"、"主要决策"、"参会情况"，先确认搜索结果的 `meeting_id`、时间、组织者/参与者符合过滤条件，然后用 `vc +detail` 或 `minutes` 读取纪要、妙记或录制信息。没有纪要或妙记时，如实说明只能基于会议标题/参会数据汇总，不要编造议题。

## 典型触发表达

以下说法通常应优先使用 `vc +search`：

- 历史会议记录

## 命令

```bash
# 关键词搜索
lark-cli vc +search --query "周会"

# 通过 9 位会议号查询会议 ID
lark-cli vc +search --query "123456789" --format json
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli vc +search --start 2026-03-10 --end 2026-03-10
lark-cli vc +search --start "2026-03-10T00:00+08:00" --end "2026-03-17T00:00+08:00"
lark-cli vc +search --organizer-ids "ou_user1,ou_user2"
lark-cli vc +search --participant-ids "ou_user1,ou_user2"
lark-cli vc +search --room-ids "123,456"
lark-cli vc +search --organizer-ids "ou_user1" --room-ids "123" --start "2026-03-10T00:00+08:00"
# 翻页
lark-cli vc +search --query "周会" --page-token "<PAGE_TOKEN>"
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--query <text>` | 否 | 9 位会议号或搜索关键词 |
| `--start <time>` | 否 | 开始时间（ISO 8601 或仅日期） |
| `--end <time>` | 否 | 结束时间（ISO 8601 或仅日期） |
| `--organizer-ids <ids>` | 否 | 组织者 open_id 列表，逗号分隔；多值为 OR 语义 |
| `--participant-ids <ids>` | 否 | 参与者 open_id 列表，逗号分隔；多值为 OR 语义 |
| `--room-ids <ids>` | 否 | 会议室 ID 列表，逗号分隔；多值为 OR 语义 |
| `--page-size <n>` | 否 | 每页数量，默认 `15`，最大 `30` |
| `--page-token <token>` | 否 | 翻页标记，用于获取下一页 |
| `--dry-run` | 否 | 预览 API 调用，不执行 |

## 核心约束

### 1. 至少提供一个过滤条件

所有参数均可选，但必须至少提供一个过滤条件：`--query`、`--start`、`--end`、`--organizer-ids`、`--participant-ids` 或 `--room-ids`。

没有真实关键词时，时间范围或人员过滤已经满足这个约束，`--query` 可以省略。

### 2. 仅搜索历史会议

`vc +search` 只能搜索已结束的历史会议记录，不用于查询未来日程。查询未来会议安排请使用 [lark-calendar](calendar-and-meeting.md)。

### 3. 权限要求

使用本命令需具备 `vc:meeting.search:read` 权限，由 agent 平台注入用户凭证。

### 4. 支持分页

当返回 `has_more=true` 时，使用响应中的 `page_token` 配合 `--page-token` 获取下一页结果。

### 5. 日期型 `--end` 包含当天整天

当 `--end` 传入的是仅日期格式（如 `2026-03-10`）时，CLI 会将它解释为当天 `23:59:59`，而不是当天 `00:00:00`。

- `--start 2026-03-10 --end 2026-03-10` 表示只查 `2026-03-10` 当天
- `--start 2026-03-10 --end 2026-03-11` 表示查询 `2026-03-10` 和 `2026-03-11` 两天

如果用户说“昨天开过的会”“今天开过的会”“某一天开过的会”，应把 `--start` 和 `--end` 都设置为同一天，而不是把 `--end` 设成下一天。

## 时间格式

`--start` 和 `--end` 支持以下时间格式：

| 格式 | 示例 | 说明 |
|------|------|------|
| ISO 8601（带时区） | `2026-03-10T14:00:00+08:00` | 推荐 |
| ISO 8601（不带时区） | `2026-03-10T14:00:00` | 按本地时区解析 |
| 仅日期 | `2026-03-10` | 按天粒度解析；若用于 `--end`，表示当天 `23:59:59` |

## 输出结果

- 默认输出 JSON，包含 `items`、`has_more` 和 `page_token`。

## 引用要求

## Pagination (`has_more` / `page_token`)

- 当结果中返回 `has_more=true` 时，说明还有更多页可继续获取。
- 继续翻页时，使用响应中的 `page_token` 搭配 `--page-token` 发起下一次查询。
- 不要假设调大 `--page-size` 就能拿全结果；分页遍历时应以 `has_more` 和 `page_token` 为准。
- 未明确要求全量时，逐页累计已读取的 `items` 数：累计不到 50 条之前可自动继续翻页（`has_more=true` 即继续）；超过 50 条且仍 `has_more=true` 时，先向用户确认是否继续获取全部结果。
- 用户明确说"所有 / 全部 / 统计 / 按时间排序"时，该全量意图优先于 50 条的确认门槛；直接按 `has_more` 翻完所有页并去重，再排序或统计，不要只用第一页回答。

```bash
# First page
lark-cli vc +search --query "周会" --page-size 15

# Next page
lark-cli vc +search --query "周会" --page-size 15 --page-token "<PAGE_TOKEN>"
```

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| 命令直接报错，要求提供过滤条件 | 没有传入 `--query`、时间范围或任何过滤 ID | 至少补充一个过滤条件后重试 |
| 时间参数校验失败 | `--start` 或 `--end` 格式不合法 | 改用 ISO 8601 或 `YYYY-MM-DD` |
| 搜不到未来会议 | `vc +search` 只查历史会议 | 改用 [lark-calendar](calendar-and-meeting.md) 查询未来日程 |
| 权限不足 | 未授权 `vc:meeting.search:read` | 让 agent 平台为当前用户补开缺失的 scope 后重试 |

## 提示
- 必须使用 `--format json` 输出，便于稳定解析。
- 排查参数与请求结构时优先使用 `--dry-run`。
- 不要使用 `yesterday`、`today` 这类相对时间字面量；请先转换成明确日期，例如 `2026-03-10`。
- 用户如果明确问的是“妙记信息”而不是“纪要内容”，不要默认走 `vc +detail`；应先用 `vc +recording`。

## 相关场景

### 源文件 `scenes/create-and-edit-minutes.md`

# 生成和修改妙记、管理妙记权限

生成妙记和修改妙记都是写操作，必须有用户明确意图。生成成功后保存 `minute_token`；修改前确认唯一 `minute_token` 和目标内容，提供 token 不等于授权修改。

## 从本地音视频生成妙记

### 上传音视频到 Drive

确认本地媒体路径以及用户最终需要妙记链接、逐字稿、总结、待办还是章节。源文件须符合 ``minutes +upload``（`lark-minutes-upload.md`） 的格式要求，时长不超过 6 小时，大小不超过 6 GB。

按 [`lark-drive`](drive.md) 的路径和写操作规则执行 `drive +upload`，取得 `file_token`。上传参数和文件限制见 [`lark-drive-upload`](drive.md)。

### 使用 file_token 创建妙记

```bash
lark-cli minutes +upload --file-token <file_token>
```

从返回的 `minute_url` 路径最后一段提取 `minute_token`，去掉 query 参数。创建参数、支持格式和异步语义见 ``lark-minutes-upload``（`lark-minutes-upload.md`）。`minutes +upload` 成功仅表示异步创建请求已提交；报告返回的 `minute_url` 和可解析的 `minute_token`。未执行 `minutes +detail` 并确认就绪前，不得声称妙记产物已生成或可用。用户只要求发起创建或返回链接时，到此停止。

### 等待并读取妙记产物

上传后立即读取产物时必须加 `--wait-ready`：

```bash
lark-cli minutes +detail --minute-tokens <minute_token> --wait-ready --transcript
```

将 `--transcript` 替换或扩展为用户需要的 `--summary`、`--todo`、`--chapter` 或 `--keyword`。创建任务仍在处理中时，按返回状态和重试提示轮询；不要重复上传或重复创建妙记。

### 从失败阶段恢复

- Drive 上传成功但 Minutes 创建失败：保留并报告 `file_token`，从创建妙记继续，不要重复上传。
- Minutes 创建成功但产物未就绪：保留 `minute_token` 并重试查询，不要重新创建妙记。
- 不得把 Drive 上传成功误报为妙记创建成功；明确报告失败发生在上传、创建还是产物生成阶段。

## 修改妙记标题

使用 `minutes +update --minute-token <token> ...`。参数见 ``lark-minutes-update``（`lark-minutes-update.md`）。

## 替换 AI 总结

使用 `minutes +summary --minute-token <token> ...` 替换总结全文。内容格式与权限见 ``lark-minutes-summary``（`lark-minutes-summary.md`）。

## 增删改 AI 待办

妙记 AI 待办不是飞书任务。上下文包含妙记 URL / `minute_token` 并要求修改妙记待办时，禁止改走 `lark-task`；用户同时指定了负责人（包括"负责人是我"）也不改变归属。

```bash
lark-cli minutes +todo --minute-token <token> --operation add|update|delete ...
```

- 多条新增优先使用 `--todos` 批量提交。
- 更新或删除前，先执行 `minutes +detail --minute-tokens <token> --todo`，按内容匹配取得精确 `todo_id`；不要用列表顺序代替 ID。
- 待办 ID、批量结构和部分成功语义见 ``lark-minutes-todo``（`lark-minutes-todo.md`）。

### 指定负责人

- 用户直接给出姓名时不做任何查找，原文拼成 `@姓名`。
- 用户说"负责人是我"时，先用 `lark-cli contact +get-user` 取真实姓名再拼接；取不到就不写任何 `@` 提及，不要保留字面的 `@我`。
- 姓名解析只影响追加的 `@` 文本，绝不能阻塞或取消待办创建；不要为处理负责人改走 `lark-task` 或做进一步通讯录搜索。
- 不要用"是谁创建的就归属于谁"代替真正的 `@` 文本拼接；创建者和负责人是两件不相关的事。
- 回复只陈述结果（妙记、待办内容、负责人、完成状态），不要解释接口字段限制，也不要建议改用 `lark-task` 来"明确负责人"。

## 批量替换逐字稿关键词

`+word-replace` 修改的是妙记「转写／逐字稿／文字记录」中的字面词条（同一产物的不同叫法）。

`--minute-token` 必须是妙记 token（例如 `obcn...`），合法输入只有两种：`minutes +search` / `vc +recording` 等接口返回的 `token` 字段，或从妙记 URL 里提取最后一段路径并去掉 query 参数后的裸 token。禁止直接传妙记标题、URL 里的 slug、会议主题或完整妙记 URL；不确定时先跑 `minutes +search` / `vc +recording` 拿到 `minute_token` 再执行替换。

```bash
lark-cli minutes +word-replace --minute-token <token> --replace-words '[{"source_word":"<old>","target_word":"<new>"}]'
```

多组替换放在同一个 JSON 数组中。具体参数运行 `lark-cli minutes +word-replace --help`。

只要有一个关键词命中就是成功：`data.message` 列出 Succeeded 和 Failed 关键词。重试时只提交 Failed 的词，不要重复提交已成功的词，否则会把新词再替换一遍。

全部关键词都没命中才是失败（`not_found`）。这是参数问题而不是权限问题；如实告知用户哪些词没命中，请用户确认精确写法、大小写和空格后再决定是否重试，不要靠读取 Transcript 自行猜词。

## 替换逐字稿说话人

1. 调用 `lark-cli api GET "/open-apis/minutes/v1/minutes/<token>/transcript/speakerlist"` 取得 `speaker_id`。
3. 用户只提供目标姓名时，用 [`lark-contact`](contact.md) 解析为 `ou_` open_id。
4. 执行 `minutes +speaker-replace --from-speaker-id <speaker_id> --to-user-id <open_id>`；不要把展示名传给 `--from-speaker-id`。

## 查看妙记授权列表

用户要查看妙记已授权给哪些成员，或查询某个成员当前的查看 / 编辑权限时，使用 Drive 协作者列表；这不是读取妙记内容，也不是为当前身份申请权限。先读取 [`lark-drive`](drive.md) 和 [`drive +member-list`](drive.md)。

```bash
lark-cli drive +member-list --token "<minute_url>" --format json
```

完整妙记 URL 可自动推断资源类型为 `minutes`；裸 `minute_token` 必须显式传 `--type minutes`。需要核对指定成员时，按 `member_id` 精确匹配返回的 `items[]`，不要按姓名或列表顺序猜测。

## 一键分享给会议参会人

用户要求“把妙记分享给这场会的参会人”“给参会人开放妙记权限”时，使用 `minutes +share-permission`。本命令只接收 `minute_token`；分享范围、权限含义和权限校验由服务端处理，不要在 CLI 侧自行推断参会人名单。

```bash
lark-cli minutes +share-permission --minute-token <token> --format json
```

## 分配妙记权限

用户要求“把妙记分享给某人”“让某人可以查看 / 编辑”或“给某人授予权限”时，修改的是目标妙记的协作者权限，使用 `drive +member-add`；禁止使用 `minutes +apply-permission`，后者只为当前调用身份向妙记所有者申请权限。

先读取 [`lark-drive`](drive.md) 和 [`drive +member-add`](drive.md)。目标成员只有展示名时，按 [`lark-contact`](contact.md) 将其唯一解析为对应 ID；存在多个候选时请用户选择，不得猜测。

```bash
lark-cli drive +member-add \
  --token "<minute_url>" \
  --member-id "<open_id>" \
  --member-type openid \
  --perm view \
  --yes \
  --format json
```

完整妙记 URL 可自动推断资源类型为 `minutes`；裸 `minute_token` 必须显式传 `--type minutes`。根据用户要求选择 `view` 或 `edit`；妙记不支持 `full_access`。只有妙记、目标成员和权限档位均已明确，且用户已明确要求执行授权时，才传 `--yes`。

按 `drive +member-add` 的命令回执逐成员报告授权操作的成功、部分成功或失败，不再调用 `drive +member-list` 回读校验；不据此声称已有权限被覆盖或降级。

## 申请妙记权限

```bash
lark-cli minutes +apply-permission --minute-token <token> --perm view
```

`permission_denied` 表示对该妙记没有编辑权，不等于 OAuth scope 缺失；请所有者授权，不要误当作缺权限处理。

## ASR/AI 额度不足

`minutes +upload`、`+summary`、`+todo` 和 `+word-replace` 都可能返回 `quota_exceeded`，表示 ASR/AI 额度已耗尽。`+upload` 是额度不足以转写这个音视频，妙记根本没有创建；其余三个是该妙记生成时额度就已用尽、AI 产物未完整生成，写操作无法落库。

请用户去妙记详情页查看额度详细信息，不要重试：CLI 无法补充或提升额度，重试同样的请求不会成功。这不是权限问题，也不要误走 `+apply-permission`。

## 报告修改结果

修改前按需读取定位目标、取得必要 ID 或构造修改并保留未修改内容所需的信息；目标、ID 和完整替换内容已齐备时直接写入。修改后直接依据命令返回结果报告，不再调用 `minutes +detail` 或其他读取接口进行二次校验。批量或多步修改逐项报告写入结果和失败原因；部分成功时不要回滚已成功项，除非命令明确承诺原子回滚。

### 源文件 `scenes/query-meeting-and-artifacts.md`

# 查询会议及其产物

围绕目标会议执行查询：先取得唯一 `meeting_id`，再按用户目标查询参会人、智能纪要、妙记或录制。已有 `note_id` 或 `minute_token` 时从对应产物直接开始，不要绕回会议搜索。

## 定位会议

在决定批量命令和批次大小之前，必须先规范化全部输入标识：

- 恰好 9 位纯数字是 `meeting_no`，即使用户称其为“会议 ID”。
- `meeting_no` 必须先逐个通过 `vc +search --query` 转换为搜索结果中的 `id`。
- `vc +search` 不支持批量会议号；多个 `meeting_no` 按输入顺序逐个解析，也可使用脚本批量转换。

| 已有信息 | 操作 |
|---|---|
| `meeting_id` | 直接查询会议或关联产物 |
| `meeting_no` / 9 位会议号 | 用 `vc +search --query "<meeting_no>" --format json` 搜索会议，从结果的 `id` 取得 `meeting_id` |
| Calendar `event_id` | 用 `calendar +meeting` 获取 `meeting_id` 和用户绑定的 `meeting_note` |
| `note_id` | 直接进入 `智能纪要场景`（`query-note-and-artifacts.md`） |
| `minute_token` / 妙记 URL | 直接进入 `妙记场景`（`query-minutes-and-artifacts.md`）；URL 取路径最后一段并去掉 query 参数 |

| 已有信息 | 反查操作 |
|---|---|
| 妙记 `meeting_id`（`minutes +detail` 返回） | 用 `vc +detail --meeting-ids <meeting_id>` 回到会议 |
| 纪要 `meeting_id`（`note +detail` 返回） | 用 `vc +detail --meeting-ids <meeting_id>` 回到会议 |
| 会议 `calendar_event_id`（`vc +detail` 返回） | 用 `calendar +get --event-id <calendar_event_id>` 回到日程 |

没有标识时，用 `vc +search` 搜索已经结束的会议：

```bash
lark-cli vc +search --query <query> --start <start> --end <end> --format json
```

- 至少提供关键词、时间范围、组织者、参与者或会议室中的一个条件；不要把“总结”“回顾”“所有会议”等动作词当作 `--query`。
- “今天有哪些会议”需要合并两部分：`vc +search` 查询今天已结束的会议， lark-calendar 查询进行中或未开始的日程。
- `vc +search`、`minutes +search` 查不到时，可以回到日程查：用 `calendar +search-event` 或 `+agenda` 定位日程，回查会议关联后再下结论，不必先向用户索要 ID。
- 根据 `has_more` 和 `page_token` 翻页。未明确要求全量时，累计结果超过 50 条后先确认是否继续；用户明确要求“全部、统计、排序”时直接获取全部结果。
- 多个候选时展示主题、时间、组织者和 `meeting_id`，让用户选择；不要擅自选择最近的一场。

只需要找到会议时，返回唯一 `meeting_id` 后停止。

## 获取参会人

```bash
lark-cli vc meeting get --params '{"meeting_id":"<meeting_id>","with_participants":true}'
```

## 获取会议群聊

取得唯一 `meeting_id` 后，已有详情结果时直接复用其中的绑定；否则只查询会议基础信息：

```bash
lark-cli vc meeting get --meeting-id "<meeting_id>" --format json
```

成功后读取 `data.meeting.chat_id`；查询失败按实际错误处理，字段缺失、为空或为 `"0"` 则说明未取得绑定，不自动创建。只要群聊 ID 时到此结束，不继续读取纪要、录制或消息。复用 `vc +detail` 的已有批量结果时，按 `详情参考`（`lark-vc-detail.md`） 解析对应项。

需要群消息时，携带 `chat_id` 及用户要求的范围或内容，转 [IM 消息读取](im.md) 或 [IM 消息发送](im.md)。已有 `chat_id` 可直接转 IM。返回绑定不保证群有效或消息访问权限，IM 拒绝访问时按实际错误处理，不通过创建替代群兜底。

## 获取会议产物标识

使用 `vc +detail` 获取会议关联的 `note_id` 和 `minute_token`：

```bash
lark-cli vc +detail --meeting-ids <meeting_id>
```

- 两者都存在且用户未指定时，优先使用 Note。Note 及其逐字稿会后通常直接对参会人可读；Minutes 包含原始音视频并受独立资源 ACL 控制，往往需要所有者授权或由用户明确申请权限。
- 用户只要产物标识时，返回取得的 `note_id` / `minute_token` 后停止；需要产物链接时，进入对应下游场景解析，不继续读取正文。
- `meeting_note` 是 Calendar 日程上由用户绑定的 Doc，只能从 `event_id` 经 `calendar +meeting` 获取；它与 AI 智能纪要独立，不要从 `meeting_id` 或 `note_id` 推断。
- 用户询问“有哪些纪要”或“纪要链接”且上下文包含 `event_id` 时，保留 `calendar +meeting` 返回的 `meeting_note`；如存在 `note_id`，进入智能纪要场景取得 `note_doc_token`，再同时返回两者供用户区分选择。

## 转交智能纪要场景

取得 `note_id` 后，进入 `基于 note_id 查询智能纪要及关联产物`（`query-note-and-artifacts.md`），并传递 `note_id`。`note +detail`、正文与封面读取、`note_display_type` 逐字稿路由、共享文档和 Doc 元信息查询全部以该场景为准，不在本场景重复定义。

## 转交妙记场景

取得 `minute_token` 后，进入 `查询妙记及其产物`（`query-minutes-and-artifacts.md`），并传递 `minute_token`。妙记基础信息、AI 产物、Transcript、媒体下载、关联 Note 和资源权限处理全部以该场景为准，不在本场景重复定义。

如果需要从 `meeting_id` 或 Calendar `event_id` 补查录制，先按 ``vc +recording``（`lark-vc-recording.md`） 取得 `minute_token`，再转入妙记场景。

## 基于会议内容回答或分析

- 用户只要现成的 AI 总结、待办或章节时，直接返回选定链路的对应 AI 产物，不为此额外读取逐字稿。待办通常包含提出人或负责人，章节按话题组织，因此查看待办或会议结构时应优先使用这些结构化 AI 产物。
- 用户要求提炼、重新总结、复盘、争议分析或“谁说了什么”时，读取 Note 逐字稿或 Minutes Transcript 的原始对话并独立分析；禁止把现成 AI 总结重新排版后冒充独立结论。
- Note 和 Minutes 都有原始记录且用户未指定时，优先使用 Note 逐字稿；用户明确说“基于妙记”时使用 Minutes Transcript。
- 如果产物不存在或无权限，如实说明，并保留已经取得的 `meeting_id`、`note_id`、`minute_token` 或文档 token，方便用户继续处理。

### 源文件 `scenes/query-minutes-and-artifacts.md`

# 查询妙记及其产物

围绕目标妙记执行查询：先取得唯一 `minute_token`，再按用户目标查询基础信息、AI 产物、逐字稿、原始媒体或关联的智能纪要。已有会议上下文或 `meeting_id` 时，先从会议链路取得 `minute_token`，不要重复搜索妙记。

## 定位妙记

- 已有 `minute_token` 时直接使用。
- 妙记 URL 的路径最后一段是 `minute_token`；去掉 query 参数。
- 没有 token 时，用标题/关键词、所有者、参与者或时间范围执行搜索：

  ```bash
  lark-cli minutes +search --query <query> --start <start> --end <end>
  ```

- “我参与的妙记”默认是“我拥有”与“我作为参与者”两次查询的并集，具体过滤语义见 ``lark-minutes-search``（`lark-minutes-search.md`）。
- 根据 `has_more` 和 `page_token` 翻页。用户未明确要求全量时，累计结果超过 50 条且仍有更多结果再确认是否继续；用户明确要求“全部、所有、统计、排序”时直接获取全部分页，并按结果中的 `token` 去重后再返回或统计。
- 多个候选时展示标题、时间、所有者、URL 和 token，让用户选择，不擅自挑选。

## 查询基础信息

```bash
lark-cli minutes minutes get --params '{"minute_token":"<minute_token>"}'
```

基础信息已经满足目标时，不继续读取 AI 产物或逐字稿。命令参数不足时运行 `lark-cli minutes minutes get --help`。

## 获取 AI 产物和逐字稿

使用 `minutes +detail`，只传用户需要的产物 flag：

```bash
lark-cli minutes +detail --minute-tokens <minute_token> --summary --todo --chapter --keyword --transcript
```

- 可选 `--summary`、`--todo`、`--chapter`、`--keyword`、`--transcript`。
- 不传产物 flag 只返回基础信息和可能存在的顶层 `note_id`。
- 用户只要现成总结、待办或章节时，返回对应 AI 产物。
- 用户要求提炼、重新总结、分析或复盘时，只读取 Transcript 并基于原始发言独立分析；禁止照搬 `--summary`。

## 下载原始音视频

用户需要原始媒体文件或下载链接时，使用 `minutes +download`。同一妙记的下载产物统一归拢到 `./minutes/<minute_token>/`，除非用户指定其他安全相对路径。

## 获取关联的智能纪要

从 `minutes +detail` 顶层读取 `note_id`，直接执行 `note +detail`：

```bash
lark-cli note +detail --note-id <note_id>
```

- 不要把 `minute_token` 当作 `note_id`，也不要绕回 VC。
- 顶层没有 `note_id` 表示该妙记没有关联 Note，到此停止。
- 取得 `note_doc_token`、`verbatim_doc_token` 或 `shared_doc_tokens` 后，按智能纪要和 Doc 的规则继续。

## 处理无权限结果

没有查看权限时，说明需要妙记所有者授权；不要自动执行 `minutes +apply-permission`。只有用户明确要求申请查看或编辑权限时，才进入编辑妙记场景发起申请。详见 ``lark-minutes-apply-permission``（`lark-minutes-apply-permission.md`）。

### 源文件 `scenes/query-note-and-artifacts.md`

# 基于 note_id 查询智能纪要及关联产物

## 从智能纪要 Docx 查询关联链接

```bash
lark-cli docs +fetch --doc "<docx_url_or_token>" --doc-format markdown
```

- 输入文档：作为智能纪要主文档，返回用户提供的原始 URL。
- `<vc-transcribe-tab vc-node-id="...">`：可作为明确的 `note_id`。
- 标记为“文字记录”的 Docx URL。
- `/minutes/` 妙记 URL。
- `<cite type="doc" doc-id="..." file-type="...">` 中的共享文档 token。

如果没有从 `<vc-transcribe-tab>` 取得明确的 `note_id`，但存在妙记 URL，从 URL 路径最后一段提取 `minute_token`，再查询妙记基础信息：

```bash
lark-cli minutes +detail --minute-tokens "<minute_token>"
```

从对应的 `note_id` 继续 Note 查询；该字段为空或未返回时，继续按 Doc 处理。不要把 Doc token 或 `minute_token` 直接传给 Note 命令。

## 确认 note_id

Note 域只接受明确的 `note_id`：

- 用户直接提供的 `note_id`。
- `vc +detail` 从 `meeting_id` 返回的 `note_id`。
- `minutes +detail` 从 `minute_token` 返回的顶层 `note_id`。
- `docs +fetch` 返回的 `<vc-transcribe-tab vc-node-id="...">` 中的 `vc-node-id`。

不要从 Doc token、Docx URL、文档标题、正文或 backlink 反推 `note_id`。只有自然语言纪要标题或 Docx 链接时，先使用 Drive/Doc 搜索或读取文档；没有明确 `vc-node-id` 时继续按 Doc 处理，不进入 Note 查询。如果文档正文明确给出“逐字稿”或“文字记录”的 Docx 链接，将该链接继续作为 Doc 读取；该链接仍不是 `note_id`。

如果当前只有 `meeting_id`、`minute_token` 或 Calendar `event_id`，先使用会议、妙记或日程场景取得 `note_id`；不要把这些标识直接传给 Note 命令。

## 查询关联产物标识

```bash
lark-cli note +detail --note-id <note_id>
```

| 字段 | 含义 | 后续操作 |
|---|---|---|
| `note_id` | Note 唯一标识 | 后续 Note 命令继续使用该值 |
| `note_display_type` | `normal` / `unified` / `unknown` | 决定逐字稿入口 |
| `note_doc_token` | AI 智能纪要正文 | 交给 Doc 读取正文，或交给 Drive 查询名称和 URL |
| `verbatim_doc_token` | `normal` 或部分 `unknown` Note 的独立逐字稿 Doc | 仅按下方展示类型规则使用 |
| `shared_doc_tokens` | 会中共享文档列表 | 按用户目标查询元信息或正文 |

## 读取智能纪要正文

用户需要 AI 智能纪要中的总结、待办、章节或正文时，读取 `note_doc_token`：

```bash
lark-cli docs +fetch --doc <note_doc_token> --doc-format markdown
```

读取正文后，检查返回 Markdown 中的第一个 `<whiteboard token="...">`。该画板是智能纪要封面；存在时提取 token，下载到 `./notes/<note_id>/cover`，与 `note +transcript` 的逐字稿归入同一 Note 目录，并随正文一起展示：

```bash
lark-cli docs +media-download --type whiteboard --token <whiteboard_token> --output ./notes/<note_id>/cover
```

```bash
lark-cli drive metas batch_query --data '{"request_docs":[{"doc_type":"docx","doc_token":"<note_doc_token>"}],"with_url":true}'
```

## 读取逐字稿(文字记录)

逐字稿入口由 `note +detail` 返回的 `note_display_type` 决定，不要只根据 `verbatim_doc_token` 是否为空判断：

normal Note 逐字稿是 Doc 读取结果，unified Note 可由 `note +transcript` 保存为 Markdown 或 plain text，Minutes Transcript 则是妙记产物文本。它们都可作为原始发言记录，但序列化格式不是统一契约；应以实际返回内容为准，不要硬编码“发言人 + 相对时间戳”等固定行格式。

### note_display_type = normal 且 有 verbatim_doc_token

```bash
lark-cli docs +fetch --doc <verbatim_doc_token> --doc-format markdown
```

### note_display_type = unknown 且 有 verbatim_doc_token

```bash
lark-cli docs +fetch --doc <verbatim_doc_token> --doc-format markdown
```

### note_display_type = unknown 且 无 verbatim_doc_token

停止并说明无法确定逐字稿入口，不要反复重试或猜成 unified

### note_display_type = unified

```bash
lark-cli note +transcript --note-id <note_id>
```

`note +transcript` 会自动获取完整分页并保存文件；目标文件已存在时，只有用户明确要求覆盖才添加 `--overwrite`。

## 查询会中共享文档

`shared_doc_tokens` 是该 Note 关联的会中共享文档，不是逐字稿或 `meeting_note`。按用户目标处理：

- 只要文档名称或 URL：使用 `drive metas batch_query`，每批最多查询 10 个 token。
- 需要正文：逐个使用 `docs +fetch --doc <shared_doc_token>`。
- 有多个共享文档时，先返回标题和 URL 让用户选择；用户明确要求全部读取时再逐个读取。
- 某个共享文档不存在或无权限时，保留该 token 并逐项报告，不把整组结果误报为失败。

## 基于纪要内容回答

- 用户只要现成 AI 总结、待办或章节时，读取智能纪要正文并返回对应内容。
- 用户要求提炼、重新总结、复盘、争议分析或“谁说了什么”时，按展示类型读取逐字稿原始内容并独立分析；禁止直接改写 AI 智能纪要作为独立结论。
- `meeting_note` 是 Calendar 日程上用户手工绑定的文档，不属于 Note 的 `shared_doc_tokens`，也不能通过 `note_id` 查询。

---

## 成员 `lark-meeting-realtime`

_进行中会议的实时发言、互动、主持与录制_

### 入口说明（原 SKILL.md 正文）

# lark-meeting-realtime

本技能与 [lark-meeting](calendar-and-meeting.md) **共同覆盖会议查询与会中操作**：本技能负责实时发言/聊天/共享内容问答、进行中会议状态查询、邀请参会人、会中文本/表情、会议聊天、倒计时、录制控制、主持管理和个人笔记；对方负责查询会议基础信息、会议记录、录音及录制产物，读取智能纪要、逐字稿及管理妙记。涉及对方能力时，必须读取对方 Skill 并按其流程执行，不因本技能未列出而判断功能不支持。

本产物所有命令自动以当前登录用户身份执行，无需传入身份参数，也没有身份选择或切换的需要。遇到未认证、token 或 scope 错误时，直接根据错误响应中的提示（如 `missing_scopes`、`console_url`）引导用户在应用后台补开权限后重试。

操作本人麦克风使用 `+meeting-self-mute` 或 `+meeting-self-unmute`，不要使用参会人管理命令；`request_submitted` 表示申请已提交，不表示已开麦。

## 标识与操作边界

- `meeting_id`：会议 ID。长数字字符串，不是 9 位会议号。
- `meeting_no`：9 位纯数字会议号；标识按字符串原样传递，不能与 `meeting_id` 相互替代。
- `chat_id`：会议当前绑定的 IM 聊天 ID，通常以 `oc_` 开头，可能是复用的私聊；绑定查询与创建/复用属于 VC，消息读写属于 IM。已有 `chat_id` 且只需消息读写时直接使用 [lark-im](im.md)。
- 即时会议可以没有 Calendar `event_id`；明确要日程绑定群时使用 lark-calendar。
- `vc +meeting-end` 结束所有参会人的整场会议；只移出指定参会人时使用 `vc +meeting-participant-kickout`。
- 移出参会人的 `kickout_users[].id` 默认按 open_id 解释，可用 `--user-id-type union_id|user_id` 切换；`user_type` 必须来自目标会议的参会人快照，不得根据昵称或设备信息猜测。
- 闭麦与请求开麦按用户 ID 操作；CLI 不接受或展开 `device_id`。请求开麦的成功响应只确认请求已发送，目标参会人是否实际开麦是后续状态。
- 转移主持人、结束会议和移出参会人都必须先确认用户的明确目标；真实执行只有在确认后才传 `--yes`。预览按需使用 `--dry-run`。
- 会中事件不能替代已结束会议的参会人快照、纪要、逐字稿或录制；会后产物转交 lark-meeting。

## 快速行动

### 根据当前状态判断是否拉取会中事件并给出引导

判断「AI 总结」是否开启、是否存在「关联录音」时，**必须以用户最新消息为准，禁止通过对话上下文推断**。

- **电脑端**：按下面「电脑端标准话术」原样整段输出，不要修改：

- **手机端**：手机端不支持会议进行中同时开启录音，**不要**建议开启录音转写，只提示开启会议「AI 总结」。手机端标准话术，原样整段输出，不要修改：

### 查询进行中的会议或关联录音的内容
`vc +meeting-events` 是**会中**的实时数据源：实时转写发言、共享文档、聊天、入离会等都在事件流里，内容随会议进行动态增长，每次查到的是当下最新快照。纪要(Note)、妙记(Minutes)则是会议**结束后**才生成的产物，会中尚未生成是常态——不要因为纪要/妙记还没生成而放弃获取会中发言内容。
**注意**：如果会议在进行中，或用户当前处于会议侧边栏，直接用 `lark-cli vc +meeting-events` 获取会中内容，不要使用其他方式；会议有关联录音时同样用该命令获取录音内容。

```bash
# 当前用户所在会议
lark-cli vc +meeting-list-active

# 确定唯一 meeting_id 后查询会中事件
lark-cli vc +meeting-events --meeting-id <meeting_id> --page-all --format pretty
```

已有 `meeting_id` 时直接查询事件，不重复发现会议。

- `--page-all` 参数必传，一次性获取所有事件，避免分页查询。
- `--page-all` 和 `--page-token` 可同时传
- `--page-token <returned_page_token>`
- 使用 `--page-token` 拉取增量，page-token 为上一页或上一次查询结果中保存的 page_token；建议持久化保存，便于下次继续拉取新增事件

同时有多场会议时，需要先选择要查询的会议；只有一场会议时，直接查询该场会议的会议事件。返回空不代表当前用户没有在开会，只能说明没有找到该接口可发现的进行中会议。

**事件时间**：`vc +meeting-events` 的 pretty 时间线中，`[hh:mm:ss]` 表示**距会议开始的相对时间**，如 `[00:01:32]` 表示会议开始后 1 分 32 秒；向用户引用时说明“会议开始后”或“距会议开始”。

### 判断用户是否要做会议笔记

- 意图不明确时先询问、要求用户给出明确指令，**不主动建文档**。
- 用户只说「总结一下」时走会议总结，不要误判为会议笔记。

## 会议场景约定

### 会中共享文档

会中可能有人共享文档（通过 `vc +meeting-events` 可读到共享的 Doc token）。当用户说「总结文档 / 整理文档 / 看下文档」等时：

- **有共享文档**：默认理解为「总结会中共享的文档」，读取该 Doc 内容并总结，**不要**新建文档。
- **没有共享文档**：意图不明确，可询问用户想总结哪个文档，或按常规文档生成流程处理。

### 文档评论

- **有共享文档**：读取该 Doc 的评论，关注未解决状态的评论。
- **没有共享文档**：意图不明确，询问用户想总结哪个文档的评论。

## 场景手册

- `会中事件、互动与主持管理`（`live-meeting-interact.md`）：查询当前登录用户所在的活跃会议、查看发言/聊天/共享内容、按需读取当前会议画面；获取正在进行的会议绑定群、创建/复用会议聊天并按需转 IM，或发送文本/表情、查询或操作倒计时；用户明确要求转移主持人、结束会议、移出参会人、闭麦或请求开麦时，也从这里路由到对应命令。
- `会议个人笔记`（`lark-meeting-personal-note.md`）：仅当用户有明确表达记录意图（「写/划/记/标记/备忘/摘抄」等）时创建并追加个人笔记飞书文档；意图不明确时先询问、要求用户给出明确指令，不主动建文档；会议结束后基于完整会议内容自动整理完善。

## 命令参考

| 命令 | 用途 | 参考方式 |
|---|---|---|
| `vc meeting get` | 查询会议基础信息、当前聊天绑定和参会人快照 | `lark-cli vc meeting get --help` |
| `vc +meeting-recording-start` | 开始当前会议录制 | `lark-vc-recording-control`（`lark-vc-recording-control.md`） |
| `vc +meeting-recording-stop` | 停止当前会议录制 | `lark-vc-recording-control`（`lark-vc-recording-control.md`） |
| `vc +meeting-list-active` | 发现当前可见的进行中会议 | `lark-vc-meeting-list-active`（`lark-vc-meeting-list-active.md`） |
| `vc +meeting-events` | 读取会中或关联录音事件和共享内容 | `lark-vc-meeting-events`（`lark-vc-meeting-events.md`） |
| `vc +meeting-chat` | 会中创建或复用会议群聊（会议群/群组），仅需 `meeting_id` | `lark-vc-meeting-chat`（`lark-vc-meeting-chat.md`） |
| `vc +meeting-message-send` | 发送会中文本消息或表情 | `lark-vc-meeting-message-send`（`lark-vc-meeting-message-send.md`） |
| `vc +meeting-screenshot` | 获取视频会议截图 | `lark-vc-meeting-screenshot`（`lark-vc-meeting-screenshot.md`） |
| `vc +meeting-countdown` | 查询、设置、延长、提前结束或关闭会中倒计时 | `lark-vc-meeting-countdown`（`lark-vc-meeting-countdown.md`） |
| `vc +meeting-transfer-host` | 将会议主持人权限转移给指定参会人 | `lark-vc-meeting-transfer-host`（`lark-vc-meeting-transfer-host.md`） |
| `vc +meeting-end` | 结束整场进行中的会议 | `lark-vc-meeting-end`（`lark-vc-meeting-end.md`） |
| `vc +meeting-participant-kickout` | 移出一至十个指定参会人 | `lark-vc-meeting-participant-kickout`（`lark-vc-meeting-participant-kickout.md`） |
| `vc +meeting-self-mute` / `vc +meeting-self-unmute` | 操作当前登录用户本人的麦克风 | `lark-vc-self-microphone`（`lark-vc-self-microphone.md`） |
| `vc +meeting-participant-mute` | 将指定参会人闭麦 | `lark-vc-meeting-participant-audio`（`lark-vc-meeting-participant-audio.md`） |
| `vc +meeting-participant-unmute` | 请求指定参会人开麦 | `lark-vc-meeting-participant-audio`（`lark-vc-meeting-participant-audio.md`） |
| `vc +meeting-invite` | 邀请指定用户加入会议 | `lark-vc-meeting-invite`（`lark-vc-meeting-invite.md`） |

## 渐进加载规则

1. 用户目标符合“快速行动”的进入条件时，直接执行对应 CLI；不要预读场景手册、命令参考、`--help` 或 schema。
2. 不符合快速行动条件，或缺少关键标识、需要消歧、涉及写操作时，读取与目标匹配的一个主场景手册；主场景明确转交到下游场景时，只继续读取被引用的场景或章节，并按其中流程执行 CLI。
3. 仅当缺少具体参数、返回字段、特殊约束或异常处理方式时：有参考手册的命令读取对应文件；没有参考手册的命令运行表中列出的精确 `lark-cli ... --help`。场景或 reference 已给出精确命令时，不再调用 `--help`；仅在参数缺失、命令不识别或文档与运行结果冲突时调用。

### 源文件 `references/lark-vc-meeting-chat.md`

# vc +meeting-chat

用户明确要求为正在进行的视频会议创建或复用聊天时使用，返回 `chat_id`。服务端决定新建或复用，不接受目标群或成员列表。

本 reference 对应 shortcut：`lark-cli vc +meeting-chat`（调用 `POST /open-apis/vc/v1/bots/chat`）。这是写操作，服务端决定复用已有聊天还是创建聊天，调用者不需要预先判断。

只查询绑定使用 `vc meeting get`，会后也可按原权限查询；命令及结果解析见 [获取会议群聊](calendar-and-meeting.md#获取会议群聊)。未返回 `chat_id` 不等于授权创建。已有 `chat_id` 且只需消息操作时直接使用下方 IM 参考。用户明确要日历日程绑定群时使用 [lark-calendar](calendar-and-meeting.md)；即时会议没有日程，不能走日程群路径。两种绑定按各自结果读取，不推断相同或在失败后自动改走另一条创建路径。

## 权限和前置条件

- 会议必须正在进行，当前用户在会。查询到会议详情并不代表满足在会条件。
- 创建操作需要 `vc:meeting.interaction:write`；消息读取、发送还需满足 IM 域的独立权限要求。

## 如何获取会议 ID

`--meeting-id` 使用长数字字符串 `meeting_id`，不是 9 位会议号；按原字符串传递，避免数值精度丢失。

1. 使用 ``vc +meeting-list-active``（`lark-vc-meeting-list-active.md`） 查询进行中的会议。
2. 用 `meeting_no` 匹配，取得对应的长数字 `meeting_id`。
3. 有多个候选时请用户选定会议；没有匹配时说明未找到，不自动创建另一场会议。

## 参数与命令

业务参数只有 `--meeting-id`。`--dry-run` 预览请求，`--format json` 用于结构化消费。完整参数以 `lark-cli vc +meeting-chat --help` 为准。

### 预览请求

```bash
lark-cli vc +meeting-chat --meeting-id "<meeting_id>" --dry-run
```

```json
{
  "method": "POST",
  "url": "/open-apis/vc/v1/bots/chat",
  "body": {
    "meeting_id": "<meeting_id>"
  }
}
```

### 创建或复用聊天

```bash
lark-cli vc +meeting-chat --meeting-id "<meeting_id>" --format json
```

## 输出与结果解释

```json
{
  "ok": true,
  "identity": "user",
  "data": {
    "chat_id": "oc_example"
  }
}
```

- `data.chat_id` 是后续 IM 操作使用的聊天 ID，原样传递。
- 响应不区分新建和复用，也不返回聊天类型；复用 P2P 聊天同样是成功，不必再创建一个群。
- 返回 ID 不证明正式入群或消息可访问。命令没有返回有效 `chat_id` 时，CLI 会报响应异常，不应拼造 ID 或报告创建成功。
- 失败沿用 CLI 的标准结构化错误，不能从失败响应推断“聊天一定没有创建”。

## 常见错误与处理

以下按错误含义处理，保留实际响应中的错误码、提示和 `log_id`（若有）。不要将服务内部错误码当作稳定的 CLI 错误分类。

| 错误现象 | 处理方式 |
| --- | --- |
| 缺少或无效的会议 ID | 核对长数字 `meeting_id`，不要传 9 位会议号。 |
| 会议不存在 | 核对目标会议和 ID 来源，必要时重新查询当前会议，不自动创建会议。 |
| 会议不是进行中 | 停止创建操作；若仅需已有绑定，改用只读详情查询，不自动重新发起会议。 |
| 调用者不在会中 | 说明需要当前用户先在会中；只有用户明确要求入会时才执行入会操作。 |
| 无权限 | 检查 `vc:meeting.interaction:write` 授权，结合实际提示排查；不要反复登录绕过。 |
| 会议聊天不支持 | 告知当前会议场景不支持此操作；响应未说明具体原因时不猜测，不改用 IM 创建替代群。 |
| 服务异常、超时或响应缺少 chat_id | 先说明未确认成功，可查询详情核对是否已有绑定。需要重试时保持相同会议、限制次数；持续失败时提供错误信息供排查。 |

## 后续读取或发送消息

只有用户要求读写消息时，才使用返回的 `chat_id`，读取相应 IM reference 后继续操作：

- [im +chat-messages-list](im.md)：读取聊天消息。
- [im +messages-send](im.md)：发送用户授权的消息。

IM 拒绝访问时，按 IM 返回的权限或成员条件处理，不重新创建会议聊天。临时参与不等于正式成员资格，不承诺离会后仍能访问消息。

## 相关

- `vc +meeting-list-active`（`lark-vc-meeting-list-active.md`）：发现进行中的会议。

### 源文件 `references/lark-vc-meeting-countdown.md`

# vc +meeting-countdown

本 skill 对应 shortcut：`lark-cli vc +meeting-countdown`（调用 `POST /open-apis/vc/v1/bots/countdown`）。

## 适用场景

- 只用于正在进行中的会议；已结束会议不支持。

## meeting_id 来源

`meeting_id` 必须来自 `+meeting-list-active` 发现的当前登录用户所在会议，或用户直接提供的长数字会议 ID；不要凭空构造。

## 参数

| 参数 | 说明 |
| --- | --- |
| `--meeting-id` | 必填，长数字 `meeting_id`，不是 9 位会议号 |
| `--action` | 必填，`get`、`set`、`prolong`、`end_in_advance` 或 `close_window` |
| `--duration` | 倒计时时长，单位是分钟；`set` 和 `prolong` 必填 |
| `--need-play-audio-at-end` | 仅 `set` 可用，表示倒计时结束时播放提示音 |
| `--reminder-before-end` | 仅 `set` 可用，提醒点单位是分钟；只支持传一个值 |

`duration` 和 `reminder_before_end` 都是分钟；提醒时间必须大于 0 且小于 `duration`。

## 查询倒计时

```bash
lark-cli vc +meeting-countdown \
  --meeting-id <meeting_id> \
  --action get \
  --format pretty
```

`get` 只查询，不改变倒计时，也不触发倒计时变化事件。不要携带 `--duration`、`--need-play-audio-at-end` 或 `--reminder-before-end`。

| 字段 | 含义 |
| --- | --- |
| `end_time` | 毫秒时间戳字符串，保持服务端原值 |
| `seq_id` | 倒计时序列号字符串 |
| `last_action` | 最近动作：`UNKNOWN`、`SET`、`PROLONG`、`END_IN_ADVANCE`、`CLOSE_WINDOW`、`ENDED` 或 `REMIND` |
| `need_play_audio_at_end` | 结束时是否播放提示音；未返回与 `false` 不同 |
| `operator` | 服务端返回的操作者 ID、用户类型及可选名称、角色；自然结束或提醒时可能不返回 |
| `reminders_before_end_in_seconds` | 结束前提醒偏移列表，单位为秒 |
| `countdown_set_time` | 设置时间的毫秒时间戳字符串 |

没有倒计时对象时，服务端仅返回 `end_time: "0"`、`seq_id: "0"`。不要只凭结束时间判断是否正在运行；提前结束、自然结束和关闭展示后仍可能保留原时间，CLI 不计算额外状态或剩余时间。

CLI 的风险标记按整条命令静态声明：该命令包含写动作，因此 `get` 仍显示 `write` 并受对应策略限制；实际请求只查询。当前接口仍需要 `vc:meeting.interaction:write` 权限。

## 设置倒计时

```bash
lark-cli vc +meeting-countdown \
  --meeting-id <meeting_id> \
  --action set \
  --duration 5 \
  --need-play-audio-at-end \
  --reminder-before-end 1
```

```json
{
  "meeting_id": "<meeting_id>",
  "action": "set",
  "duration": 5,
  "need_play_audio_at_end": true,
  "reminder_before_end": 1
}
```

## 延长倒计时

```bash
lark-cli vc +meeting-countdown \
  --meeting-id <meeting_id> \
  --action prolong \
  --duration 2
```

## 提前结束或关闭倒计时

```bash
lark-cli vc +meeting-countdown --meeting-id <meeting_id> --action end_in_advance
lark-cli vc +meeting-countdown --meeting-id <meeting_id> --action close_window
```

提前结束或关闭倒计时窗口时不要传 `--duration`、`--need-play-audio-at-end` 或 `--reminder-before-end`。

## 9 位会议号处理

1. 先执行 `+meeting-list-active`。
2. 在返回结果中按 `meeting_no` 匹配该 9 位会议号。
3. 匹配到唯一会议后取长数字 `meeting_id`，再执行 `+meeting-countdown`。

匹配失败时说明当前登录用户没有发现该会议号对应的进行中会议，不要凭空构造 `meeting_id`。

## 权限和前置条件

- 当前登录用户必须正在该会议中。
- 需要 `vc:meeting.interaction:write` 权限；权限不足时，直接根据错误响应中的提示（如 `missing_scopes`、`console_url`）引导用户在应用后台补开权限后重试。

## 相关

### 源文件 `references/lark-vc-meeting-end.md`

# vc +meeting-end

本 reference 描述 `lark-cli vc +meeting-end`：调用 `PATCH /open-apis/vc/v1/meetings/{meeting_id}/end`，请求体为空。

## 命令

```bash
# 预览目标请求，不结束会议
lark-cli vc +meeting-end --meeting-id <meeting_id> --dry-run

# 用户明确确认后结束整场会议
lark-cli vc +meeting-end --meeting-id <meeting_id> --yes
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--meeting-id <id>` | 是 | 正十进制且大于 0 的 int64 会议 ID；会先去除首尾空白。9 位正整数也满足 CLI 格式校验，不要仅凭位数判断是否有效 |
| `--dry-run` | 否 | 只预览 PATCH 路径，不发送 API 请求，也不结束会议 |
| `--yes` | 真实执行必需 | 确认高风险写操作；只有用户明确确认目标会议后才能传入 |

- 需要 `vc:meeting` scope。
- 当前用户必须是目标会议有权限结束会议的主持人；普通参会人或联席主持人被拒绝时，不得静默更换用户身份。

## 使用边界

- 只移出一个或多个参会人：使用 `vc +meeting-participant-kickout`（`lark-vc-meeting-participant-kickout.md`）。
- `meeting_id` 不确定时，先从当前用户可见的 active meeting 或会议详情中确定唯一目标；不要猜测默认会议。

## 输出与错误

- 默认输出格式仍是 JSON；`--format pretty` 也会保留相同的服务端成功信封，不额外生成本地结束提示。
- `--format json` 返回标准 `{ok, identity, data}` 信封，其中外层 `data` 原样保留服务端成功响应的 `code`、`msg`、`log_id`、服务端 `data` 和其他附加字段。
- 参数错误、权限拒绝和服务端错误保持为 CLI 的结构化错误；排查时保留错误码与 `log_id`。
- dry-run 或未通过高风险确认时不会调用会议 API。

## 相关场景

### 源文件 `references/lark-vc-meeting-events.md`

# vc +meeting-events

本 skill 对应 shortcut：`lark-cli vc +meeting-events`（调用 `GET /open-apis/vc/v1/bots/events`）。

- `meeting_id` 来自 `+meeting-list-active`：后续读取事件继续使用同一 `meeting_id`。
- 只能读取当前登录用户作为可见参与者所在的会议，不能拿任意 `meeting_id` 直接查。

## 命令

```bash
# 默认用法：全量拉取当前可见事件；输出易读时间线
lark-cli vc +meeting-events --meeting-id <id> --page-all --format pretty

# 指定时间范围，并拉全该时间窗内当前可见事件
lark-cli vc +meeting-events --meeting-id <id> --start 2026-04-17T15:00:00+08:00 --end 2026-04-17T16:00:00+08:00 --page-all --format pretty
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 基于上一次保存的 page_token 继续查新增事件
lark-cli vc +meeting-events --meeting-id <id> --page-token <last_page_token> --page-all --format pretty
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--meeting-id <id>` | 是 | 会议 ID（长数字 ID，不是 9 位会议号） |
| `--start <time>` | 否 | 起始时间，支持 ISO 8601 / `YYYY-MM-DD` / Unix 秒 |
| `--end <time>` | 否 | 结束时间，支持 ISO 8601 / `YYYY-MM-DD` / Unix 秒 |
| `--page-token <token>` | 否 | 从指定分页游标继续拉取下一页 |
| `--page-size <n>` | 否 | 单页模式每页大小。CLI 会自动夹紧到 `20-100`；传 `--page-all` 时固定使用 `100` |
| `--page-all` | 否 | 自动分页，直到没有更多页面为止（内部有安全上限） |

## 核心约束

### 1. 输入必须是 meeting_id，不是 9 位会议号

`--meeting-id` 必须是会议的长数字 ID。它通常来自：
- `+meeting-list-active` 返回体中的 `meeting_id`
- `+search` 结果中的 `id`

**不要**把 9 位会议号（`--meeting-number`）传给这个命令。
如果返回多个会议，先让用户选择具体 `meeting_id`。

如果用户提供的是 9 位会议号，先查 active meetings 并按 `meeting_no` 匹配。匹配到唯一项后，取该项的长数字 `meeting_id`，再调用本命令；匹配失败时说明当前登录用户没有发现该会议号对应的进行中会议。

### 2. meeting_id 的可见性范围是读取事件的权限锚点

- 只能读取当前登录用户作为可见参与者所在的会议。
- 不要拿任意 `meeting_id` 直接查；当前用户不是该会议的可见参与者时，常见结果是空列表或 `no permission`。

### 3. 读取事件前必须先拿到可见的 meeting_id

```bash
lark-cli vc +meeting-list-active --format json
lark-cli vc +meeting-events --meeting-id <id> --page-all --format pretty
```

- **会议结束超过 15 分钟**：会返回会议结束错误；不要尝试继续拉取事件，改用会议详情、纪要、逐字稿或录制等会后产物。

### 4. 自动分页规则

  - shortcut 本身：不传 `--page-all` 时，只查 1 页。
  - 本 skill 的默认策略：除非用户明确要求只看一页，或你确实需要控制返回体大小，否则默认**必须主动带 `--page-all`**，把当前可见事件尽量一次拉全。
- 传 `--page-all`：开启自动分页，直到没有更多页面为止。
- `--page-all` 时，CLI 固定使用最大 `page_size=100`。

- **默认命令模板**：`lark-cli vc +meeting-events --meeting-id <id> --page-all --format pretty`
- 如果你发现自己执行成了不带 `--page-all` 的单页查询，而响应里又出现 `has_more=true` / `more available` / 非空 `page_token`，应立刻意识到这只是部分结果。
- 遇到上述情况，默认补救方式是继续使用返回的 `page_token` 续拉，例如：`lark-cli vc +meeting-events --meeting-id <id> --page-token <returned_page_token> --page-all --format pretty`
- 只有在用户明确要求"就看第一页""先不要翻页"时，才不要默认带 `--page-all`
- 只要你是基于 `+meeting-events` 来回答一场**正在进行中的会议内容**，就不能直接复用上一次查询结果。无论用户是在问"现在是谁在说话""刚刚发生了什么""最新事件有哪些"，还是让你"总结一下这个会议讲什么"，都必须先重新执行一次 `+meeting-events`，确认拿到的是最新事件流，再回答用户。只有在用户明确要求基于某次历史快照继续分析时，才可以复用旧结果。

### 5. 输出格式差异

- `--format pretty`：默认推荐格式，输出逐条时间线，适合快速理解"发生了什么"。
- `--format json`：结构化契约，顶层包含 `meeting`、`events`、`has_more`、`page_token`。事件 actor 统一含 `participant_type`、`role`、`label`；每条事件保留 `payload` 便于追溯细节。
- `--format ndjson`：输出事件行，并带 metadata 行，适合流式消费。

**时间含义**：pretty 事件时间线中的 `[hh:mm:ss]` 是距会议开始的相对时间，如 `[00:01:32]` 表示会议开始后 1 分 32 秒，不是当天的钟表时间。向用户引用时明确说明“会议开始后”或“距会议开始”；此说明仅针对时间线显示，不改变 `--start` / `--end` 的绝对时间参数或 JSON/NDJSON 原始时间字段的语义。

**选型原则**：默认先用 `--format pretty`；仅当 `pretty` 缺少完成任务所必需的结构化字段时，才改用 `--format json`。用户明确要求 JSON 或规则明确要求结构化字段时可直接用 `--format json`；需要流式消费时用 `--format ndjson`。

> **注意**：pretty 输出中的正文文本会做单行转义，真实换行会显示为 `\n`，避免打乱时间线布局。

### 6. 内容理解模式：共享文档不能只看标题

不要只基于事件时间线直接回答。此时 `+meeting-events` 只是**线索发现器**，不是最终信息源。

- 如果上下文没有明确 `meeting_id`，先用 `lark-cli vc +meeting-list-active --format json` 发现当前用户所在会议。返回多个会议时先让用户选择。
- 如果上下文只有 9 位会议号，先执行 `+meeting-list-active` 并按 `meeting_no` 匹配；匹配到唯一会议后再查事件。
- 确认 `meeting_id` 后执行 `lark-cli vc +meeting-events --meeting-id <id> --page-all --format pretty` 拉取最新事件流。
- 如果事件流显示共享内容（JSON 事件类型为 `magic_share_started`；pretty 时间线按 `start_reason` 显示"开始共享"或"正在共享"），并包含文档标题或 URL 等线索，必须继续读取共享文档内容后再生成总结，不能只根据共享事件和文档标题概括会议内容。
- 若存在多个共享文档，按用户问题读取相关文档；处理某条文档上下文事件时必须按该 item 的 `share_id` 精确关联，不能用"最近一次共享"替代。
- 若文档读取失败，必须明确说明"以下总结仅基于会中事件流，未成功读取共享文档内容"。

### 7. 文档上下文事件消费

`document_context_changed` 是只读线索事件。需要根据该事件执行评论、章节或预览等后续处理时，必须用 `+meeting-events --page-all --format json` 读取 `share_id`、`comment_id`、`element_token` 等完整字段；仅向用户展示时间线时仍默认使用 pretty。`vc +meeting-events` 保留原始 payload，并按既有事件输出约定派生 actor 与 pretty timeline；它不会为单个事件类型扩张 JSON/NDJSON 公共 envelope，也不会查询评论、下载素材或写文件。后续 Drive/Docs 命令只能由 Agent 按下表显式选择。

#### 共享会话关联

`share_id` 标识一次共享会话。Agent 按事件时间顺序消费完整事件流，并维护共享会话状态：

1. 从 `payload.magic_share_started_items[]` 读取 `share_id` 和 `share_doc`，建立 `share_id -> share_doc` 映射并标记会话开始。同一 `share_id` 重复携带相同文档时按幂等事件处理；若指向不同文档则停止解析，不覆盖旧映射。
2. `document_context_changed_items[]` 通过自己的 `share_id` 精确查找该映射。当前契约中 item 自带的 `share_doc` 不提供文档信息；只保留它的原始值，不作为 URL/title 来源，也不做冲突判定。
3. `payload.magic_share_ended_items[]` 使用相同的 `share_id` 标记该会话结束。历史映射可保留用于解释本批次中结束前已发生的上下文事件，但不能再作为新的活动共享会话。
4. 增量拉取从会话中途开始且本地没有对应映射时，重新拉取包含 `magic_share_started` 的完整事件流；仍无法命中则标记未解析。禁止回退到当前文档、最近一次共享或其他 `share_id`。

#### 字段合同

| 路径 | 含义与处理 |
| --- | --- |
| `payload.magic_share_started_items[].share_id/share_doc` | 建立一次共享会话与文档 URL/title 的映射。缺 `share_id` 时不建立映射。 |
| `payload.magic_share_started_items[].start_reason` | `share_started` 或缺失表示真实开始；`share_detected` 表示开启 Agent 入会能力时发现已有共享。两者都建立共享映射。 |
| `payload.magic_share_ended_items[].share_id` | 结束同一 `share_id` 的共享会话；不得结束其他映射。 |
| `payload.document_context_changed_items[]` | 结构化消费按原序读取；pretty timeline 沿用统一时间排序。每项恰有一个已知 context 才生成 pretty 条目，未知/歧义项只保留 raw。 |
| `item.operator` | 当前 item 的 actor；缺 ID/name 时不猜共享发起人。 |
| `item.share_id` | 当前上下文所属共享会话；用它精确查找 `magic_share_started` 建立的 `share_doc` 映射。 |
| `item.share_doc.url/title` | 当前不作为文档元信息来源；保留在 raw payload 以兼容未来扩展。文档 URL/title 只从同 `share_id` 的 `magic_share_started` 映射取得。 |
| `item.time` | Unix 毫秒字符串；缺失或非法时 timeline 回退到事件时间。 |
| `item.comment_focus.comment_id/focused` | `focused=true` 才精确查询一个 comment ID；`false` 是清除焦点，零查询。 |
| `item.section_location.parent_titles/title/level` | `section_path` 按 parent 原序再追加 title，trim 后丢弃空段，以 ` > ` 连接；`level` 仅作诊断，不参与截断或补层。 |
| `item.element_preview.action/element_type/element_token/block_id` | 只有 `open + image + token`、`open + whiteboard + token` 可在明确预览意图下路由；其他组合零调用。 |
| 事件公共 envelope | JSON/NDJSON 只使用既有 `event_id/event_type/event_time/actors/payload`；不新增顶层 `summary/section_path`，也不发明 `derived.document_context`。 |
| 事件 `payload` | 原始恢复面；未知字段保留，顶层空数组沿用所有会议事件共用的压缩规则，派生字段不会写回 payload。 |

#### 评论聚焦：只查一个 ID

先读取当前 item 的 `share_id` 和 `comment_focus.comment_id`，再按"共享会话关联"取得 `share_doc.url`。优先把完整 URL 传给现有 shortcut，由它解析实际 `file_token/file_type`（含 Wiki 解包）；如果上游只留下裸 token，则必须同时提供已解析且受支持的 `file_type`。

```bash
# 推荐：share_doc.url 完整可用
lark-cli drive +batch-query-comments \
  --url "<share_doc.url>" \
  --comment-ids "<comment_focus.comment_id>" \
  --format json
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli drive +batch-query-comments \
  --token "<file_token>" \
  --type "<file_type>" \
  --comment-ids "<comment_focus.comment_id>" \
  --format json
```

该 shortcut 对应 `drive.file.comments.batch_query`，请求体必须只有 `comment_ids:["<当前comment_id>"]`。响应处理规则：

1. 整个响应 `items` 长度必须恰为 1，且 `items[0].comment_id` 必须与请求 ID 完全相等。`items` 为空、多于 1 项或唯一项 ID 不同都停止；即使多项中恰有一项匹配，也不得挑选该项继续。失败时保留 `share_doc/comment_id`，禁止改用 `drive +list-comments` 扫描整篇文档。
2. `item.quote` 是引用位置；评论正文和回复在 `item.reply_list.replies`，其中第一条是根评论。
3. 完整性看命中评论卡片的 **`item.has_more`**，不是外层评论分页，也不是根据非空 `page_token` 猜测。`item.has_more=false` 时直接使用内嵌列表，零 `+list-replies` 调用。
4. `item.has_more=true` 时忽略截断列表，从**不带 `--page-token` 的第一页**开始重建完整 replies：

```bash
lark-cli drive +list-replies \
  --url "<share_doc.url>" \
  --comment-id "<comment_focus.comment_id>" \
  --page-size 100 \
  --format json
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli drive +list-replies \
  --url "<share_doc.url>" \
  --comment-id "<comment_focus.comment_id>" \
  --page-size 100 \
  --page-token "<returned_page_token>" \
  --format json
```

第一页 `items[0]` 才是根评论；后续页的 `items[0]` 是普通回复。按页原序累积，直到页级 `has_more=false`。如果 `has_more=true` 但 `page_token` 为空、与已用 token 重复、API/权限失败或 comment ID 改变，立即停止并标记为 `partial`；保留已经取得的内容和原始标识，不循环、不重复根评论、不声称完整。

#### 章节定位

#### 元素预览：显式白名单

只有用户或上层 Agent 明确要求预览，并且 item 命中下表时才执行。两个命令都会写入 `--output`，因此输出路径必须由本次调用显式选择；不得默认覆盖已有文件。

| action | element_type | token 条件 | 精确命令 |
| --- | --- | --- | --- |
| `open` | `image` | `element_token` 非空 | `lark-cli docs +media-preview --token "<element_token>" --output "<explicit-path>"` |
| `open` | `whiteboard` | `element_token` 非空 | `lark-cli docs +media-download --type whiteboard --token "<element_token>" --output "<explicit-path>"` |
| `close` | `image`/`whiteboard` | 任意 | 零调用；pretty 只记录预览关闭 |
| 未知 | 任意 | 任意 | 零调用；不生成 pretty 条目，只保留 raw |
| `open` | 未知/空 | 任意 | 零调用；禁止把原值透传到 `--type` |
| `open` | `image`/`whiteboard` | token 为空 | 零调用；保留 `block_id/element_type/action` 并提示缺 token |

#### 失败恢复

- parser 遇到未知字段、歧义 one-of 或单 item 缺字段：保留整个事件 `payload`、`event_id/event_type/event_time` 和可用 sibling；该 item 不生成 pretty 条目，也不合成通用描述。
- `share_id` 缺失、映射未命中或 `share_doc` 冲突：回显 `share_id`、可用的 `share_doc.url/title` 与 `comment_id`；必要时重新拉取完整事件流，仍无法关联则停止，不用最近一次共享兜底。
- `share_doc` 无法解析：回显 `share_id`、`share_doc.url/title` 与 `comment_id`，提示需要有效文档 URL 或已确认的 `file_token/file_type`；不要猜 type。
- Drive API/权限失败：保留精确 batch-query 命令与 `comment_id`，根据 CLI 的 `missing_scopes/hint` 恢复权限后重试；不要扫描全部评论。
- Docs 预览失败：保留 `action/element_type/element_token/block_id` 和用户选择的输出路径，修复权限或 token 后重试同一白名单命令；不要让 `meeting-events` 自动下载兜底。
- 未知 context/type/action：保留 raw 并说明当前 CLI 没有安全路由；不得自动调用 overwrite、download 或任何猜测的 shortcut。

### 8. 关于 `page_token` 的返回与续拉

- 不管这次是只查 1 页，还是通过 `--page-all` 已经把当前可见事件都拿完，都应把最后拿到的 `page_token` 一并保留下来并返回给用户。
- 只要响应里出现 `has_more=true`、pretty 里出现 `more available`，或返回了非空 `page_token`，就必须先判断当前结果是否完整；默认情况下，这意味着你还需要继续分页。
- 如果没有使用 `--page-all`，但出现了上述分页信号，默认应继续用返回的 `page_token` 拉下一页，而不是直接结束。只有在用户明确不要继续翻页时，才可以停止并明确说明当前结果不完整。
- 下次继续"查新增事件"时，应优先复用上一次保存的 `page_token`，而不是从头全量再拉一次。
- 只有在用户明确要求"从头回放全部事件"时，才忽略历史 `page_token`，重新从第一页开始。
- 但如果用户要你回答的是**当前这场会正在讲什么**，而不是"上一次之后新增了什么"，也要先做一次新的事件查询，再决定是否需要基于旧 `page_token` 继续补拉。

## 返回结构

| 字段 | 说明 |
|------|------|
| `meeting` | 会议身份与时间状态，包含 `id/topic/meeting_no/start_time/end_time/status` |
| `events` | 结构化事件列表；每条事件沿用 `event_id/event_type/event_time/actors/payload` 公共 envelope，事件专属数据保留在 `payload` |
| `warnings` | 非阻断告警列表；事件列表本身仍可使用 |
| `has_more` | 是否还有下一页 |
| `page_token` | 下一页游标 |

| event_type | 含义 |
|-----------|------|
| `participant_joined` | 有参会人加入会议 |
| `participant_left` | 有参会人离开会议 |
| `chat_received` | 收到会中聊天消息 |
| `transcript_received` | 收到转写文本 |
| `magic_share_started` | 开始共享，或开启 Agent 入会能力时发现已有共享；由 `start_reason` 区分 |
| `magic_share_ended` | 结束共享 |
| `document_context_changed` | 评论聚焦、章节定位或元素预览上下文变化 |
| `countdown_changed` | 会中倒计时被设置、延长、提前结束、关闭窗口，或自然结束、临近提醒 |

### Forwarding meeting chat and reactions to IM

转发到 IM 时，Agent 必须先用 `+meeting-events --format json` 的结构化事件构造完整 Feishu `post` 内容，再调用 IM 发送 shortcut。不要解析 pretty/Markdown 输出，也不要先生成纯文本或 Markdown 后再期望 IM 侧二次识别 reaction。

- `message_type == 3` 是会中 reaction；构造 IM `post` 内容时，以 [`lark-im` reaction emoji 列表](im.md) 作为 IM `emotion` 白名单。白名单内的 key 写成 `{"tag":"emotion","emoji_type":"<content>"}`，例如 `JIAYI`、`THUMBSUP`、`OK`。
- 对不在 IM reaction emoji 白名单内的 reaction key，保留原始 key 但写成文本节点，例如 `{"tag":"text","text":"[<content>]"}`；不应直接写入 `emotion.emoji_type`，否则 IM 发送会失败。
- 不要大小写归一化或猜测映射；`content` 是原始 reaction key，必须原样判断。
- 其他聊天消息写成文本节点：`{"tag":"text","text":"<content>"}`。
- 最终调用 `im +messages-send --msg-type post --content '<post-json>'`，其中 `<post-json>` 应混合使用可渲染 `emotion` 节点和文本 fallback；不要用 `--markdown` 承载会中 reaction。
- 如果 IM 返回 `message_content_emotion_tag's emoji_type is invalid`，只降级非法 reaction key，不要把整条消息退化成纯文本。

```bash
lark-cli vc +meeting-events \
  --meeting-id <id> \
  --page-all \
  --format json
```

如果用户已经要求"发给我"，`<open_id>` 使用当前用户的 open_id；需要解析时先用用户查询能力获取当前用户信息。构造 IM post 时只发送用户请求范围内的会中内容，不要把前一条自然语言预览当作发送内容。

## pretty 输出示例

```text
会议主题：张三的视频会议
会议时间：2026-04-17 15:28:52（进行中）

[00:00:33] 明日之虾BOE(ou_xxx) 加入了会议
[00:00:41] 张三(ou_xxx): [text] 6666
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
[00:00:44] 张三(ou_xxx) 开始共享《智能纪要：飞书20251022-140223 2026年3月9日》
           URL: https://...
[00:01:32] 张三(ou_xxx): [reaction] JIAYI
```

## 如何获取输入参数

| 输入参数 | 获取方式 |
|---------|---------|
| `meeting-id` | `+meeting-list-active` 返回的 `meeting_id`；或 `+search` 结果中的 `id` |
| `start` / `end` | 用户给出的时间范围；如未给出则默认取全量可见事件 |
| `page-token` | 上一页或上一次查询结果中保存的 `page_token`；建议持久化保存，便于下次继续拉取新增事件 |

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| `--meeting-id is required` | 未传入 `--meeting-id` | 传入长数字 `meeting.id` |
| 无权限 / 不可见 | 当前用户不是该会议的可见参与者，或 `meeting_id` 不是从用户可见路径获得 | 确认 `meeting_id` 来自 `+meeting-list-active`；若凭证缺失由 agent 平台补齐用户凭证后重试。**如果只是想看参会人快照，改用 `lark-cli vc meeting get --params '{"meeting_id":"<meeting.id>","with_participants":true}'`** |
| `20001 meeting_status_MEETING_END` | 会议已结束且已超出后端允许的 15 分钟宽限窗口，或不满足会后补拉条件 | 本接口不再适合继续拉取事件。先用 `lark-cli vc +detail --meeting-ids <meeting.id>` 获取会议产物信息，再根据 `note_display_type` / `note_id` / `minute_token` 和用户意图选择纪要正文、逐字稿或妙记；参会人请用 `lark-cli vc meeting get --params '{"meeting_id":"<meeting.id>"}' --with-participants` |
| `20002 meeting not exist` | `meeting_id` 错误，或会议实例当前已不可获取（常见于把 9 位会议号当 meeting_id 传） | 确认传入的是长数字 `meeting_id`，不是 9 位会议号 |
| `HTTP 404` / `HTTP 500` | 服务端当前无法找到或处理该会议实例 | 换一个正在进行且当前用户可见的 meeting_id，或排查后端问题 |

## 提示

- 这是**会中事件流**查询，不适合拿来搜历史会议记录；搜历史会议请用 `+search`。
- 如果会议已经结束，不要卡在 `+meeting-events`：
  - 先用 `lark-cli vc +detail --meeting-ids <meeting.id>` 获取会议产物信息。
  - 再根据 `note_display_type`、`note_id`、`minute_token` 和用户意图，按 `lark-meeting` 的产物决策读取纪要正文、逐字稿或妙记。
- 如果会中有关联录音，直接用 `+meeting-events` 获取录音转写内容，无需再走妙记查询路径。
- 查询"谁参加过某会议"请用 `vc meeting get --params '{"meeting_id":"<id>","with_participants":true}'`——这是参会人**快照** API，对已结束会议也可查；**不要** 用 `+meeting-events` 做参会人查询。

## 相关场景

### 源文件 `references/lark-vc-meeting-invite.md`

# vc +meeting-invite

```bash
# 邀请指定用户
lark-cli vc +meeting-invite --meeting-id <ID> --type SELECTED --open-ids ou_xxx,ou_yyy
```

## 参数

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `--meeting-id` | 是 | 长数字 Meeting ID，不是 9 位会议号。 |
| `--type` | 是 | 固定为 `SELECTED`。 |
| `--open-ids` | 是 | 用户 `open_id`（`ou_xxx`），支持逗号分隔或重复传入，最多 200 个。 |

本 skill 对应 shortcut：`lark-cli vc +meeting-invite`（调用 `POST /open-apis/vc/v1/bots/invite`）。本产物所有命令自动以当前登录用户身份执行。

- `SELECTED` 显式发送用户 `open_id`；本地会在请求前拒绝超过 200 个 ID 的输入。
- 请求契约：发送 `invite_type=2`、`invitees=[{"id":"ou_xxx","user_type":1}]` 和查询参数 `user_id_type=open_id`。
- 返回契约：可返回显式受邀人的 `invite_results`；CLI 会按响应 `id` 展示每项 `invited` 或 `failed` 状态。

## 权限与前置条件

- 调用方必须已在目标会议中。
- 仅包含一名受邀人的 `SELECTED` 复用普通单点邀请策略，普通会中参会人也可能有权邀请该用户。
- 多用户 `SELECTED` 使用批量邀请策略，调用者应为当前 host 或 co-host。

### 源文件 `references/lark-vc-meeting-list-active.md`

# vc +meeting-list-active

列出当前进行中的会议，用来发现 `+meeting-events` 需要的长数字 `meeting_id`。

本 skill 对应 shortcut：`lark-cli vc +meeting-list-active`（调用 `GET /open-apis/vc/v1/bots/user_active_meeting`）。

## 命令

```bash
# 查询当前登录用户正在参加的会议
lark-cli vc +meeting-list-active --format json
```

## 返回范围

只返回当前登录用户正在参加的会议；返回空不代表当前用户没有在开会，只能说明没有找到该接口可发现的进行中会议。

## 多会议选择

- 如果返回多个会议，不要自动挑第一个。
- 向用户展示每个候选的 `meeting_title` / `meeting_no` / `meeting_id`，等待用户选择。
- 选择后执行 `+meeting-events` 读取事件。

## 9 位会议号匹配

- 在返回会议中匹配 `meeting_no == <9位会议号>`。
- 匹配到唯一会议：取该项的长数字 `meeting_id`，后续调用 `+meeting-events`。

## 常见错误与排查

| 错误现象 | 根本原因 | 解决方案 |
|---------|---------|---------|
| 返回空列表 | 当前登录用户没有可见的进行中会议 | 确认用户是否在会中，或是否切错 profile |
| 无权限 / 不可见 | 当前登录用户没有可见的进行中会议，或凭证异常 | 确认用户是否在会中、是否切错 profile；若凭证缺失由 agent 平台补齐用户凭证后重试 |

## 相关场景

### 源文件 `references/lark-vc-meeting-message-send.md`

# vc +meeting-message-send

本 skill 对应 shortcut：`lark-cli vc +meeting-message-send`（调用 `POST /open-apis/vc/v1/bots/message`）。

## 适用场景

- 只用于正在进行中的会议；已结束会议不支持。

## meeting_id 来源

`meeting_id` 必须来自 `+meeting-list-active` 发现的当前登录用户所在会议，或用户直接提供的长数字会议 ID；不要凭空构造。

## 参数

| 参数 | 说明 |
| --- | --- |
| `--meeting-id` | 必填，长数字 `meeting_id`，不是 9 位会议号 |
| `--msg-type` | 可选，`text` 或 `reaction`；只传 `--text` 或只传 `--emoji-type` 时可自动推断 |
| `--text` | 文本消息内容 |
| `--emoji-type` | 会中 reaction emoji key，大小写敏感，必须从本文“完整 `emoji_type` 列表”中选择 |
| `--uuid` | 可选，幂等 key；不传则服务端生成 |

CLI 会把 `--text` 或 `--emoji-type` 统一映射到 OpenAPI 请求体的 `content` 字段；`meeting_id` 也在请求体中传递。

## 文本消息

```bash
lark-cli vc +meeting-message-send --meeting-id <meeting_id> --text "稍等，我在看文档"
```

## 会中表情

| 用户表达 | 推荐 `emoji_type` |
| --- | --- |
| 点赞、赞一下、认可 | `THUMBSUP` |
| +1、加一、附议、同上 | `JIAYI` |
| OK、好的 | `OK` |
| 收到、了解 | `Get` |
| 爱心、红心 | `HEART` |
| 喜欢、爱了 | `LOVE` |
| 比心 | `FINGERHEART` |
| 看起来没问题、可以继续 | `LGTM` |
| 搞定、已完成 | `DONE` |
| -1、减一 | `MinusOne` |
| 不赞同、踩 | `ThumbsDown` |
| 听不到、没声音 | `VC_NoSound` |
| 看不到、画面有问题 | `VC_CanNotSee` |
| 声音清楚 | `VC_SoundsClear` |
| 会议画面效果不错、画面看起来可以 | `VC_LooksGood` |

```bash
lark-cli vc +meeting-message-send --meeting-id <meeting_id> --msg-type reaction --emoji-type LOVE
lark-cli vc +meeting-message-send --meeting-id <meeting_id> --msg-type reaction --emoji-type VC_NoSound
```

### 完整 `emoji_type` 列表

```text
OK, THUMBSUP, THANKS, MUSCLE, FINGERHEART, APPLAUSE, FISTBUMP, JIAYI
DONE, SMILE, BLUSH, LAUGH, SMIRK, LOL, FACEPALM, LOVE
WINK, PROUD, WITTY, SMART, SCOWL, THINKING, SOB, CRY
ERROR, NOSEPICK, HAUGHTY, SLAP, SPITBLOOD, TOASTED, GLANCE, DULL
INNOCENTSMILE, JOYFUL, WOW, TRICK, YEAH, ENOUGH, TEARS, EMBARRASSED
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
GoGoGo, ThanksFace, SaluteFace, Shrug, ClownFace, HappyDragon
VC_CanNotSee, VC_NoSound, VC_LooksGood, VC_SoundsClear
```

## 9 位会议号处理

1. 先执行 `+meeting-list-active`。
2. 在返回结果中按 `meeting_no` 匹配该 9 位会议号。
3. 匹配到唯一会议后取长数字 `meeting_id`，再执行 `+meeting-message-send`。

匹配失败时说明当前登录用户没有发现该会议号对应的进行中会议，不要凭空构造 `meeting_id`。

## 权限和前置条件

- 当前登录用户必须正在该会议中。
- 需要 `vc:meeting.message:write` 权限；权限不足时，直接根据错误响应中的提示（如 `missing_scopes`、`console_url`）引导用户在应用后台补开权限后重试。

## 相关场景

### 源文件 `references/lark-vc-meeting-participant-audio.md`

# vc +meeting-participant-mute / +meeting-participant-unmute

在进行中的会议里将一个指定参会人闭麦，或向其发送开麦请求。闭麦是完成型操作；请求开麦是邀请目标参会人自行开麦，不能据此断言麦克风已经打开。

## 命令

```bash
# 预览，不调用会议 API
lark-cli vc +meeting-participant-mute --meeting-id <meeting_id> --target-user-id <user_id> --dry-run
lark-cli vc +meeting-participant-unmute --meeting-id <meeting_id> --target-user-id <user_id> --dry-run

# 用户已经明确会议、目标和动作后执行
lark-cli vc +meeting-participant-mute --meeting-id <meeting_id> --target-user-id <user_id>
lark-cli vc +meeting-participant-unmute --meeting-id <meeting_id> --target-user-id <user_id>
```

## 参数

| 参数 | 必填 | 说明 |
|---|---|---|
| `--meeting-id <id>` | 是 | 会议开始后产生的长正整数会议 ID，不是 9 位会议号 |
| `--target-user-id <id>` | 是 | 目标参会人的用户 ID，不能为空 |
| `--user-id-type <type>` | 否 | 目标用户 ID 类型，可选 `open_id`、`union_id`、`user_id`，默认 `open_id` |

- 本产物所有命令自动以当前登录用户身份执行，无需传入身份参数。
- 需要 `vc:meeting.bot.manage:write` scope。命令风险级别为 `write`，不使用 `--yes`；真实执行前仍需用户明确会议、目标和动作。
- OpenAPI 不接收 `device_id`；CLI 只发送 `meeting_id`、`target_user_id` 和 `user_id_type`，用户到设备的处理由服务端完成。

## OpenAPI 契约

| 命令 | 方法与路径 | 成功语义 |
|---|---|---|
| `vc +meeting-participant-mute` | `POST /open-apis/vc/v1/bots/mute` | 指定参会人闭麦完成 |
| `vc +meeting-participant-unmute` | `POST /open-apis/vc/v1/bots/unmute` | 开麦请求已发送 |

两个请求的 query 都只包含 `user_id_type`，body 只包含 `meeting_id` 与 `target_user_id`。

## 输出与状态边界

- 闭麦成功时，pretty 输出为 `Participant muted.`，结构化结果的 `action` 为 `mute`、`status` 为 `completed`。
- 请求开麦成功时，pretty 输出为 `Unmute request sent.`，结构化结果的 `action` 为 `request_unmute`、`status` 为 `request_sent`。
- “请求已发送”不表示目标参会人已经开麦。需要确认最终状态时，必须取得参会人的后续麦克风状态证据，不能从本命令的成功响应推断。
- API 失败保持为 CLI 结构化错误；保留错误码和 `log_id` 排查，不自动重复写请求。

## 错误码

| 错误码与 message | 含义 | 处理建议 |
|---|---|---|
| `121101`: `internal service error` | 服务端内部错误 | 保留 `log_id` 排查。确认请求确实失败后再由用户决定是否重试，不要自动循环发送写请求 |
| `121102`: `param is invalid` | `meeting_id`、`target_user_id` 或 `user_id_type` 无效 | 核对会议开始后产生的长 meeting ID、目标用户 ID 与 ID 类型；不要传 9 位会议号或 `device_id` |
| `121104`: `meeting status unexpected` | 会议状态不支持会控操作 | 确认会议仍在进行中；不要对未开始或已结束的会议重试 |
| `121105`: `meeting not exist` | 找不到指定会议 | 核对 meeting ID、飞书/Lark 环境和当前身份可见的会议，不要把会议号当 meeting ID |
| `121107`: `target participant is not in the meeting or is no longer active` | 目标参会人不在会中，或已经不再活跃 | 重新确认目标参会人仍在会中；不要自行补传或猜测 `device_id` |
| `122005`: `cannot operate self` | 操作人和目标参会人是同一用户 | 重新确认 `target_user_id`，不要对当前操作人执行闭麦或请求开麦 |

## 使用边界

- 移出参会人使用 `vc +meeting-participant-kickout`（`lark-vc-meeting-participant-kickout.md`）。
- 结束整场会议使用 `vc +meeting-end`（`lark-vc-meeting-end.md`）。

### 源文件 `references/lark-vc-meeting-participant-kickout.md`

# vc +meeting-participant-kickout

本 skill 对应 shortcut：`lark-cli vc +meeting-participant-kickout`（调用 `POST /open-apis/vc/v1/meetings/{meeting_id}/kickout`）。

## 命令

```bash
# 预览一个目标，不移出参会人
lark-cli vc +meeting-participant-kickout \
  --meeting-id <meeting_id> \
  --participant '<open_id>=<user_type>' \
  --dry-run
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli vc +meeting-participant-kickout \
  --meeting-id <meeting_id> \
  --user-id-type open_id \
  --participant '<open_id_1>=<user_type_1>' \
  --participant '<open_id_2>=<user_type_2>' \
  --yes
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--meeting-id <id>` | 是 | 正十进制且大于 0 的 int64 会议 ID；会先去除首尾空白 |
| `--user-id-type <type>` | 否 | `kickout_users[].id` 的用户 ID 类型；可选 `open_id`、`union_id`、`user_id`，默认 `open_id` |
| `--participant '<id>=<user_type>'` | 是 | 可重复 1 至 10 次；每项必须恰好包含一个 `=`，ID 是 `--user-id-type` 指定类型的用户 ID，首尾不能有空白，`user_type` 必须是 1 至 7 的整数 |
| `--dry-run` | 否 | 只预览 POST 路径和请求体，不发送 API 请求，也不移出参会人 |
| `--yes` | 真实执行必需 | 确认高风险写操作；只有用户明确确认会议和目标参会人后才能传入 |

- 需要 `vc:meeting` scope。
- 执行者必须是目标会议的主持人或具备相应权限的联席主持人；权限拒绝时不得静默更换用户身份。

## participant tuple 规则

1. 从目标会议的参会人快照读取目标用户 ID 和 `user_type`。默认使用 `open_id`；如果输入的是 `union_id` 或 `user_id`，必须显式传 `--user-id-type`。

 ```bash
 lark-cli vc meeting get --params '{"meeting_id":"<meeting_id>","with_participants":true}'
 ```

2. 不要仅凭设备 ID 或显示名猜测 `user_type`。
5. 不接受 JSON `--kickout-users`、CSV 或分离的 ID/type 数组；只使用可重复的 `--participant '<id>=<user_type>'`。

```json
{"user_id_type": "open_id"}
```

```json
{
 "kickout_users": [
 {"id": "<open_id>", "user_type": 1}
 ]
}
```

## 输出与 partial result

- `--format json` 和其他机器可读格式都会完整保留服务端成功响应的 `code`、`msg`、`log_id`、`data` 与附加字段；`data.kickout_results` 的字段、值与顺序不会被重新映射、排序或合并。
- 批量请求可能同时包含成功和失败的目标。逐项根据服务端返回的 `id`、`user_type` 和 `result` 判断，不要把一个目标的结果外推到其他目标，也不要由 CLI 自行解释未知结果值。
- 请求级参数错误、权限拒绝或框架错误保持为 CLI 的结构化错误；排查时保留错误码与 `log_id`。
- dry-run 或未通过高风险确认时不会调用会议 API。

## 使用边界

- 结束所有人的整场会议：使用 `vc +meeting-end`（`lark-vc-meeting-end.md`）。

## 相关场景

### 源文件 `references/lark-vc-meeting-screenshot.md`

# `vc +meeting-screenshot`

**每次明确查看都要尝试**：用户要求查看屏幕、投屏或当前会议画面时，必须重新调用本命令；此前失败（包括 `128006` 灰度不可用）不能作为跳过本次截图的依据。本次仍失败时按实际错误反馈，不凭旧截图推断当前画面。

## 常用用法

```bash
lark-cli vc +meeting-screenshot --meeting-id <long_meeting_id>
```

```bash
lark-cli vc +meeting-screenshot --meeting-id <long_meeting_id> --output ./meeting-screenshots/current.jpg
```

## 参数

| Flag | 含义与用法 |
| --- | --- |
| `--meeting-id <meeting_id>` | 必填。长数字会议 ID，不接受 9 位会议号；只有会议号时，先调用 `vc +meeting-list-active` 获取。要求当前登录用户在会中。 |
| `--output <relative-path>` | 可选。指定 JPEG 文件名或包含子目录的相对路径；相对于执行命令时的当前工作目录。 |
| `--overwrite` | 可选。目标文件已存在时允许替换；不传时命令会失败并保留原文件。 |

## 常见错误

| 错误现象 | 根本原因 | 解决方案 |
| --- | --- | --- |
| `128006`: `meeting screenshot is currently in limited availability and is not available for this meeting.` | 会议截图能力仍在灰度，当前会议不在可用范围内 | 确认目标会议归属方是否在截图能力范围内；如果应当可用，保留 `log_id` 交给服务端排查 |

## 文件路径与结果

- 未指定 `--output` 时，默认写入当前工作目录下的 `meeting-screenshots/<meeting_id>-<UTC timestamp>.jpg`。
- `--output` 可以只写文件名，也可以包含多级子目录；父目录会自动创建。
- 不接受绝对路径，也不接受解析后超出当前工作目录的 `..` 或符号链接路径。
- 成功结果包含绝对文件路径、字节数、JPEG content type、SHA-256 和服务端 `log_id`。
- 服务端决定截图内容并校验会议是否满足条件；调用方不能指定要截取的区域或共享内容。失败不会替换已有文件。

### 源文件 `references/lark-vc-meeting-transfer-host.md`

# vc +meeting-transfer-host

本 skill 对应 shortcut：`lark-cli vc +meeting-transfer-host`（调用 `PATCH /open-apis/vc/v1/meetings/{meeting_id}/set_host`）。

## 命令

```bash
# 预览转移给一个参会人的请求，不转移主持人
lark-cli vc +meeting-transfer-host \
  --meeting-id <meeting_id> \
  --participant '<open_id>=<user_type>' \
  --dry-run
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli vc +meeting-transfer-host \
  --meeting-id <meeting_id> \
  --participant '<open_id>=<user_type>' \
  --yes
```

真实执行需要 `--yes`；dry-run 只预览请求构造，不能证明调用权限、接任资格或交接成功。

## 参数与权限

| 参数 | 必填 | 说明 |
|------|------|------|
| `--meeting-id <id>` | 是 | 正十进制且大于 0 的 int64 会议 ID；会先去除首尾空白，不能用 9 位会议号替代 |
| `--user-id-type <type>` | 否 | `host_user.id` 的用户 ID 类型；可选 `open_id`、`union_id`、`user_id`，默认 `open_id` |
| `--participant '<id>=<user_type>'` | 是 | 接任者 tuple，只能传一个；必须恰好包含一个 `=`，ID 首尾不能有空白，`user_type` 必须是 1 至 7 的整数 |
| `--dry-run` | 否 | 只预览 PATCH 路径、query 和请求体，不发送 API 请求 |
| `--yes` | 真实执行必需 | 确认转移主持人；只有用户明确确认会议和接任者后才能传入 |

- 本产物所有命令自动以当前登录用户身份执行，无需传入身份参数。
- 需要 `vc:meeting` scope。
- 当前用户必须是目标会议的主持人；接任者仍在同一会议中，并满足服务端的接任条件。
- 请求体不包含 `old_host_user`。

## 目标参会人

```bash
lark-cli vc meeting get \
  --meeting-id "<meeting_id>" \
  --with-participants
```

```json
{"user_id_type": "open_id"}
```

```json
{
  "host_user": {"id": "<open_id>", "user_type": 1}
}
```

## 使用边界

- 只转移主持人：使用本命令；结束整场会议使用 `vc +meeting-end`（`lark-vc-meeting-end.md`）；移出参会人使用 `vc +meeting-participant-kickout`（`lark-vc-meeting-participant-kickout.md`）。
- `meeting_id` 或接任者不确定时，先用 `vc meeting get` 确定唯一目标，不猜测默认会议或参会人。

## 输出与错误

- `--format json` 和其他机器可读格式都会完整保留服务端成功响应的 `code`、`msg`、`log_id` 与 `data`。
- 默认 JSON 输出中，只有真实请求成功、`ok == true`，且 `data.data.host_user` 与接任者一致，才能报告转移成功；失败响应可能包含当前 `host_user`，不代表转移成功。
- 参数错误、权限拒绝和服务端错误保持为 CLI 的结构化错误；排查时保留错误码与 `log_id`，不要切换身份重试。
- dry-run 或未通过高风险确认时不会调用会议 API。

## 相关场景

### 源文件 `references/lark-vc-recording-control.md`

# vc +meeting-recording-start / +meeting-recording-stop

在进行中的会议里开始或停止录制。这两个命令是会中写操作；查询已经生成的录制和 `minute_token` 仍使用只读命令 `vc +recording`。

## 命令

```bash
# 先预览请求
lark-cli vc +meeting-recording-start --meeting-id <meeting_id> --dry-run
lark-cli vc +meeting-recording-stop --meeting-id <meeting_id> --dry-run

# 开始或停止录制
lark-cli vc +meeting-recording-start --meeting-id <meeting_id>
lark-cli vc +meeting-recording-stop --meeting-id <meeting_id>
```

## 核心约束

- 本产物所有命令自动以当前登录用户身份执行，所需权限为 `vc:record`（更新会议录制信息）。
- 操作者必须在会议中且是当前主持人。开始录制要求会议正在进行；停止录制要求会议正在录制。
- `--meeting-id` 必须是会议开始后产生的长会议 ID，不是 9 位会议号。可先运行 `lark-cli vc +meeting-list-active`，从唯一目标会议中取得 `meeting_id`。
- `+meeting-recording-start` 不发送可选的 `timezone` 请求字段，使用 OpenAPI 的默认行为。

## OpenAPI 契约

| 命令 | 方法与路径 | 请求体 |
|---|---|---|
| `vc +meeting-recording-start` | `PATCH /open-apis/vc/v1/meetings/:meeting_id/recording/start` | 无 |
| `vc +meeting-recording-stop` | `PATCH /open-apis/vc/v1/meetings/:meeting_id/recording/stop` | 无 |

两个接口都只接受 `user_access_token`。成功 JSON 的 `data` 包含 `meeting_id` 和 `action`；OpenAPI 错误按 CLI 的结构化错误契约原样分类并透传错误码。

## 常见错误

| 错误码 | 含义 |
|---|---|
| `121005` | token、操作者身份或资源归属不满足权限要求 |
| `122001` | 会议或录制状态不符合当前动作 |
| `122002` | 会议不存在 |
| `122003` | 操作者不在会议中 |

### 源文件 `references/lark-vc-self-microphone.md`

# vc +meeting-self-mute / +meeting-self-unmute

操作当前登录用户本人在进行中会议里的麦克风，并说明对应的麦克风状态事件。只操作自己；操作其他参会人使用 `vc +meeting-participant-mute / +meeting-participant-unmute`（`lark-vc-meeting-participant-audio.md`）。

## 命令

```bash
# 先预览，不调用会议 API
lark-cli vc +meeting-self-mute --meeting-id <meeting_id> --dry-run
lark-cli vc +meeting-self-unmute --meeting-id <meeting_id> --dry-run

# 用户已经明确会议和动作后执行
lark-cli vc +meeting-self-mute --meeting-id <meeting_id>
lark-cli vc +meeting-self-unmute --meeting-id <meeting_id>
```

## 参数与权限

| 参数 | 必填 | 说明 |
|---|---|---|
| `--meeting-id <id>` | 是 | 会议开始后产生的长正整数会议 ID，不是 9 位会议号 |

- 要求 `vc:meeting.interaction:write` scope。命令风险级别为 `write`；真实执行前需用户明确会议和动作。
- 不需要也不接收 `device_id`。普通用户会对其所有在会设备逐一执行。

## OpenAPI 契约

两个命令都调用 `POST /open-apis/vc/v1/bots/set_self_microphone`，无 query，body 只包含 `meeting_id` 和布尔值 `is_muted`：`+meeting-self-mute` 发送 `true`，`+meeting-self-unmute` 发送 `false`。先用 `--dry-run` 核对路径和 body。

## 输出与状态边界

结构化结果包含 `meeting_id`、`is_muted`（本次请求的目标状态）和服务端返回的 `result`：

| `result` | pretty 输出 | 含义 |
|---|---|---|
| `muted` | `Microphone muted.` | 已闭麦 |
| `unmuted` | `Microphone unmuted.` | 已开麦 |
| `request_submitted` | `Unmute request submitted; ...` | 主持人禁止自行开麦，已提交举手申请；麦克风仍是关闭状态，需等待主持人处理 |

- `request_submitted` 不表示已开麦，不要据此报告开麦成功。
- 输出中的 `is_muted` 是请求的目标值，不是实时状态。主持人同意申请也不保证已开麦，应结合后续事件中的 `is_muted` 判断。
- 普通用户有多个在会设备时，某个设备操作失败会让命令整体失败，但之前已处理的设备不会回滚；失败后按需重新查询状态，不要自动循环重试。
- API 失败保持为 CLI 结构化错误，保留错误码和 `log_id`；超时表示结果未知。

## 麦克风状态事件

- `is_muted` 是会控的实际麦克风状态。
- `request_status` 为 `none`、`pending`、`approved`、`rejected` 或 `not_required`，和 `is_muted` 分开解释；`approved` 不等于已开麦。
- 实际推送的事件头使用 `create_time` 表示事件时间，精确到毫秒；可参考它判断同一会议、同一参会人的事件先后，但不能保证严格顺序。
- 载荷不含单调版本号，事件可能乱序或重复到达；命令结果只反映当次处理，不能保证代表当前状态。需要准确状态时，应查询会议中的当前状态。

### 源文件 `scenes/lark-meeting-personal-note.md`

# 飞书会议 · 会议笔记助手

## 总则（必守 7 条）

| 规则 | 动作 |
|------|------|
| **持久化** | 所有状态写飞书文档，不要只留上下文里。 |
| **三步走顺序不变** | Step 1 基于当前会议内容**先回复要点**（不空泛确认；指代模糊用时间锚点，定位不到请用户指段）→ Step 2 写文档 → Step 3 末尾一行告知 #N。 |
| **两区隔离** | **会中只写工作区**（append 追加条目），不写会议笔记区；成品节会后统一写入「我的会议笔记」，不整篇覆盖、不冲掉用户手写。 |
| **字幕按优先级拿** | 豆包录音转写 → `vc +meeting-events` → 智能纪要逐字稿 → 妙记逐字稿；都拿不到才基于会中上下文出草稿并标注，不编。 |
| **普通问答只答不记** | 单纯提问不提记录就只答复，别在结尾补一句「已记录」。 |
| **先有内容，再建文档** | 用户只说「生成个人纪要」「做一份会议笔记」但**没有给出任何要记录的具体内容/对象/片段**时 → **不要直接创建空文档或占位文档**，直接回：「请问你需要记录哪些内容？告诉我要记的具体内容或对谁说的哪段发言，我立刻记进个人纪要。」。 |
| **图片/文件一并入文档** | 用户要记录的内容涉及图片、截图、文件等 → 必须把素材一并写入文档，不能只记文字描述漏掉素材。**会中**：素材追加在工作区条目「内容」行下方；**会后**：搬到对应成品节正文文字之后、配图与空段落之前；**整理完成后**：从工作区删除这些素材。 |

## 二、文档结构

### 2.1 初始布局

**正文第一个 `#` 标题不是文档标题，文档标题必须通过 `--title` 参数设置。**

```
# 会议基本信息

| 项目 | 内容 |
|------|------|
| 会议主题 | {会议主题} |
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
> ├── 记录时间：{待填写}
> └── 内容：{会中记录，会后结合字幕补全}
```

### 2.2 工作区条目（4 状态 + ID/EMOJI 约束）

```
> {状态 emoji} {状态文字} | #{N}
> ├── 要求：{用户原话}
> ├── 会议时间：{hh:mm:ss}
> ├── 记录时间：{YYYY-MM-DD HH:MM}
> └── 内容：{按状态填}
```
| 状态 | 内容行 |
|------|--------|
| 🟡 待完成 | `会中记录，会后结合字幕补全；即时总结锚点：{要点摘要}` |
| 🟢 已完成 | `{一句话总结标题}`（不重复正文；可后缀 `，完成时间 {YYYY-MM-DD HH:MM}`） |
| 🟠 部分完成 | `⚠️ 推测 · {一句话总结标题}（成品节内含核对提示）` |
| 🔴 匹配失败 | `未定位到对应片段，请手动补充` |

### 2.3 成品节格式（会后统一写入会议笔记区，按 §2.4 规则插在 `---` 前）

```
## 1. {一句话总结标题}（使用递增序号标记）

> 要求：{用户原话}
> 会议时间：{hh:mm:ss}
> 记录时间：{YYYY-MM-DD HH:MM}
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
<p></p>
（节尾加空段落 `<p></p>`，视觉分隔下一条笔记）
```
| 规则 | 说明 |
|------|------|
| 标题一致 | 一句话总结必须等于工作区 🟢 的内容摘要或其完整版。 |
| 元信息必填（**3 行紧贴引用块，中间不空行**） | `> 要求:{原话}` → 下一行 `> 会议时间:{hh:mm:ss}` → 下一行 `> 记录时间:{时间}`，**三行紧贴写成一个纯灰色引用块**（灰色引用条，不是彩色高亮 Callout）；会议时间=距会议开始的相对时间（hh:mm:ss），记录时间必须与工作区精确一致；**会议时间和记录时间从用户消息的 `<current-state>` 中获取，不从系统获取**。**「引用块」≠「高亮 Callout」：成品节的元信息、⚠️推测提示都走纯灰色引用条，绝不渲染成带颜色的高亮块。** |
| **正文格式自由，禁止 header** | 正文内容组织形式不限（加粗句、列表、键值对、段落、表格、对比块均可），**唯一硬约束：不使用 `##`/`###` 等任何层级标题 header**（成品节标题已用 `##`，正文不再嵌套 header）。 |
| **整体简洁凝练** | 「我的会议笔记」下所有内容只保留核心结论/决策/负责人/时间/数字等关键信息，去掉铺垫、重复和修饰；键值对的值尽量短，一句话说清。 |
| **符合类型必出图** | 内容符合 §2.5 任一出图类型（饼图/漏斗图/时序步骤图/表格图/流程图/思维导图）时**必须出图**；不符合任何类型时可省略。每条笔记最多 1 张。 |
| 🟠/🔴 特殊处理 | 🟠 正文前写「`> ⚠️ 以下为推测内容，请核对。`」——**这一行写进引用块，但仍是纯灰色引用条，不要变成彩色 Callout**；🔴 正文只写「未定位到对应片段，请手动补充」。 |
| **节尾强制空段落（视觉分隔）** | 「# 我的会议笔记」下，**每一个成品节正文末尾都必须加一个空段落 `<p></p>`**（markdown 空行不会生成可见空行，需用 `<p></p>` 显式创建），绝不允许两个标题、或上节末尾与下节标题贴在一起；不需要分隔线。 |

### 2.4 两区边界与写入

  - **引用块 / 引用容器**（`> 行文本`）= 灰色左侧竖条的普通引用样式，**没有背景色、没有彩色边框**。成品节的元信息、成品节的 🟠 提示引用、**「# 我的会议笔记」下方用户提示句、**工作区的顶部提示+元数据段、以及每个独立的工作区条目，全都必须走这种样式。
- 写成品节（**仅会后**）：追加在「# 我的会议笔记」下方的用户提示引用句之后、`---` 之前，不整篇覆盖；**每条成品节正文末尾强制加空段落 `<p></p>`**（参考 §2.3「节尾强制空段落」规则），不允许上节末尾与下一节成品节标题贴在一起。元信息用「`> 要求:` → 下一行 `> 会议时间:` → 下一行 `> 记录时间:`」**3 行紧贴**的纯引用块（灰色引用条，不是彩色高亮 Callout）。
- 写工作区：**会中所有记录只追加工作区条目**。新增条目一律用 append 追加到文档末尾（每个条目是独立引用块，不整体替换工作区）；只有修改/删除条目、改状态、更新元数据时才定位修改对应内容。工作区顶部提示、元数据段、所有条目都必须是纯灰色引用条，不出现彩色高亮。

### 2.5 配图规则

成品节正文之后按内容类型插入图表：**符合以下任一种类型时必须出图**，不符合任何类型时可省略。每条笔记最多 1 张。按内容选择合适的类型：

- **布局方向**：优先横向（从左到右、从上到下），避免纵向过长导致上下滚动；节点多时考虑分行/分列。
- **尺寸适中**：画板宽高与文档正文宽度匹配，不出现横向滚动条；单张图高度不超过一屏为宜，节点过多时精简。
- **文字可读**：节点内文字字号一致、不溢出节点边界；文字过长时换行或精简，避免单节点过宽撑破布局。
- **分布均匀**：节点间距一致、对齐整齐，无明显疏密不均；连线不交叉、不重叠（流程图/思维导图尤需注意）。
- **色彩克制**：使用默认配色，不自行添加高饱和或过多颜色；同类节点同色，不同类节点用低饱和度区分。

## 三、会中流程

### 3.1 判意图

### 3.2 第一次记录（建文档 + 登记触发）

**前置检查（**必须在 3.1 判意图之后、建文档之前跑**）**：用户原话只有「生成个人纪要」「帮我做一份会议笔记」「开启个人纪要」这类指令，且不包含任何具体要记的对象/片段/内容/人名 → **本条是"先有内容再建文档"触发，禁止直接建文档**；回：「请问你需要记录哪些内容？告诉我要记的具体内容或对谁说的哪段发言，我立刻记进个人纪要。」等用户补内容后，再用下面 4 步建文档并写第一条。

2. 按 2.1 初始化文档（title：`会议笔记：{主题} {YYYY年M月D日}`）。
3. 调用**内置工具** `schedule_post_meeting_task` 登记会后自动整理；工具不存在或调用失败，提醒用户会议结束后对我说「整理笔记」手动触发。
4. 调用 `present_files` 工具把文档链接交付给用户（把 URL 写进回复正文不算交付；只有调用后明确报出该工具不存在，才退回正文给出链接），立刻按 3.3 写第一条。后续所有记录复用同一份文档。

### 3.3 记录类型（4 列表 + 回复格式/示例 + Step 3 实时归档）

1. 用户**显式枚举**多条记录项（`1.` `2.` `3.`、`第一` `第二`、或「记一下 A，再记一下 B」「还有 C 也记一下」等明确分条标记）。
2. 用户在同一条消息里**显式要求记录多个互相独立的事项**（如「记一下张三的发言，再记一个李四的待办」——发言和待办分属两类事项）。

| 类型 | 典型话术 | Step 1 先回复 | Step 2 工作区状态 | Step 3 会中只写工作区（不写成品节） |
|------|---------|--------------|------------------|------------------------|
| 记发言/观点 | 「记一下张三关于 xxx 的发言」 | 论点+论据 3~5 条；拿不准前加「⚠️ 初步总结」 | 🟡，要点写进「即时总结锚点」 | 只写工作区，会后处理 |
| 记重点 | 「记一下」（单说这三个字 = 记录此刻会议内容）、「这里/这点/这块记一下」「划一下」「标记一下」 | **以用户说「记一下」的时刻为锚点**，抓锚点前后**此刻正在讨论的结论/决策/共识/共享要点**；定位不到明确结论说「没捕捉到此刻明确结论，请指要记的是哪段」，**不要猜**。 | 🟡，要点写进「即时总结锚点」 | 只写工作区，会后处理 |
| 记待办 | 「记个待办」「这个会后我跟进」 | 复述事项+负责人+时间，缺项标缺 | 三要素齐 🟢；缺一 🟡 | 只写工作区，会后处理 |
| 关注话题 | 「关注下 xxx」「跟进 xxx」 | 总结讨论结论+已提出的下一步；没结论写「暂未形成结论，持续跟踪」 | 🟡，结论写进「即时总结锚点」 | 只写工作区，会后处理 |
| 记问题 | 「先记个问题」「会后确认」 | 问题+已知部分+待确认点 | 齐全 🟢；模糊 🟡 | 只写工作区，会后处理 |
| 其他 | 拿不准类型的 | 按原话语义总结要点，不猜类型 | 按能否当场确定定 🟡/🟢 | 只写工作区，会后处理 |

```
张三关于 trace 权限的发言要点：1. 默认按租户 deny，白名单服务放行；2. 灰度三批，每批观察 24h；3. 回滚预案留最近两个版本，锁 T+1。
已记录在 #2，会后结合逐字稿补全细节。
```

### 3.4 提问怎么记

- **普通提问**：只答复、不写文档，结尾也别提「已记录」。
- **明确要求记录的提问**：先答后写；答齐全翻 🟢，答不全写 🟡（会后核对）；**只写工作区，不写成品节**；末尾加「问题和答复已记到笔记里，会后核对补全」。

### 3.5 修改、重复与拒绝

- **做不到直接拒绝**：「实时整理整场」「实时转录每个人」类不写文档，说明做不到，建议改为具体「帮我记一下 xxx」会后精准补全。

## 四、会后流程

### Step 1：读文档 + 拉**完整会议全文**（严禁只看会中锚点片段）

   - `lark-cli vc +meeting-events --meeting-id <id> --page-all --format pretty` → 不分页截断，取全量 events；
3. **硬禁令**：**禁止**直接复用工作区「即时总结锚点 / 会中记录时的内容」当正文成品；**每条笔记都必须基于完整会议全文重写**，哪怕工作区状态已是 🟢。

### Step 2：用完整会议全文**逐条生成**所有笔记（会中不写成品节，全部会后统一写入会议笔记区）

- **必须先通读整场全文，再逐条处理**：不要拿着会中锚点附近的几句就写正文；以记录时间为**搜索入口**，但正文覆盖整场相关内容（前后伏笔、后续补充回指、整场共识、跨议题关联），话题切变才停；「关注/跟进」类整场聚合。
- **处理顺序**：按工作区 #N 顺序，逐条按 §2.3 追加为新节到 `---` 前；每条元信息用「`> 要求:` → 下一行 `> 会议时间:` → 下一行 `> 记录时间:`」**3 行紧贴**纯灰色引用块（严禁变彩色高亮 Callout）；按 §2.5 的内容类型配图；正文末尾加空段落 `<p></p>`；**工作区条目附带的图片/文件一并搬到对应成品节正文文字之后**。
  - 🟠 大致相关（说话人或话题只对一半；关注类 1 段）→ 按 §2.3 写，正文前加「`> ⚠️ 以下为推测内容，请核对。`」——这一行写进**纯灰色引用块**，不要变成彩色高亮 Callout。
  - 🔴 定位不到 → 按 §2.3 写，正文「未定位到对应片段，请手动补充」；与 🟢/🟠 按记录时间混排，不单独拆「待手动补充」分节。
- **同步**：每处理完一条，① 工作区翻态（会中 🟡 的按三档结果定 🟢/🟠/🔴；会中已 🟢 的基于全文核验，对不上就降级）+ 更新一句话摘要；② 成品节 `---` 前就位 + **节尾空段落 `<p></p>`**；③ 用户如果手动改过工作区条目，以用户改动为准；④ 所有引用块（元信息、🟠 提示引用、工作区容器）都必须是**纯灰色引用条**，绝不变彩色高亮。

### Step 3：全部字幕拿不到时降级

### Step 4：更新头信息 + N=0 兜底

### Step 5：折叠工作区、清理提示句、回复

4. 调用 `present_files` 工具把文档链接交付给用户（把 URL 写进回复正文不算交付；只有调用后明确报出该工具不存在，才退回正文给出链接），附整理结果说明 + 统计（会中已归档 🟢 X / 会后补 🟢 Y / 🟠 Z / 🔴 W），提示用户可直接编辑、需要调整随时说。

#### 折叠最佳实践

```bash
# 1. 定位标题块，拿 block_id
lark-cli docs +fetch --doc "<文档URL>" --scope keyword \
  --keyword "豆包会中工作区" --detail with-ids

# 2. 折叠（核心：三层结构 + fields:[3]，缺一不可）
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli api PATCH \
  "/open-apis/docx/v1/documents/<doc_id>/blocks/<block_id>" \
  --data '{"update_text_style":{"style":{"folded":true},"fields":[3]}}'
```

## 五、异常处理与能力边界

2. **用户手动改条目**：以文档现状为准、不回滚；已 🟢 被改的会后按新版本重新匹配。
3. **做不到的事直接拒绝不说理由**：实时全量整场、跨会议合并；四级字幕都拿不到时「猜」；编造不存在的工具调用；没经用户确认就记录模糊信息。

### 源文件 `scenes/live-meeting-interact.md`

# 读取会中事件、会中互动与主持管理

各节是按目标选择的分支，不是依次执行的步骤。已有 `meeting_id` 时跳过会议发现；用户要会议绑定群时直接进入 [获取或创建会议群聊](#获取或创建会议群聊)，不要先拉取事件。“会里刚才发了什么”指会中聊天事件，“会议绑定群里发了什么”指 IM 消息；上下文无法区分时先确认消息位置。

## 发现进行中的会议

没有 `meeting_id` 时：

```bash
# 当前登录用户正在参加的会议
lark-cli vc +meeting-list-active --format json
```

- 返回多个会议时，展示标题、会议号和 `meeting_id` 让用户选择，不按“最近”擅选。
- 用户只给 9 位会议号时，在活跃会议结果中按 `meeting_no` 匹配；匹配失败时说明当前登录用户没有发现该会议号对应的进行中会议。

## 读取最新会中事件

```bash
lark-cli vc +meeting-events --meeting-id <meeting_id> --page-all --format pretty
```

- 默认使用 `--page-all` 获取当前完整事件流，并保留返回的 `page_token` 供下次增量查询。
- 默认用 pretty 理解时间线；需要精确结构化字段、文档上下文或转发到 IM 时使用 JSON。
- pretty 时间线中的 `[hh:mm:ss]` 表示距会议开始的相对时间，如 `[00:01:32]` 表示会议开始后 1 分 32 秒；向用户引用时说明这一含义。

## 读取共享内容和文档上下文

按事件中的 `share_id`、`share_doc`、`comment_id`、`element_token` 和 `block_id` 精确关联：

- 读取评论时只查询当前 `comment_id`，不要扫描整篇文档评论。
- 多个共享文档按用户问题选择相关文档；不要用“最近一次共享”替代当前 item 的 `share_id`。
- 只有用户明确要求预览且事件提供受支持的 `element_type` 与 token 时才下载，并显式选择输出路径。

精确事件 schema 和后续命令见 ``lark-vc-meeting-events``（`lark-vc-meeting-events.md`） 的文档上下文部分。

## 读取当前会议画面

**用户每次明确要求查看屏幕、投屏或当前会议画面时，必须重新执行一次 `vc +meeting-screenshot`；即使此前截图失败（包括灰度不可用），也不能跳过本次尝试。** 本次仍失败时，按本次实际错误说明无法读取画面，不凭旧截图或历史失败推断当前屏幕内容。

用户未明确要求查看画面时，仅当问题必须读取当前会议合成画面中的视觉信息，且结构化内容不足以回答时截图。适用任务包括识别投屏中实际显示的网页地址、界面状态或报错，理解图表、幻灯片等依赖版式或图像的信息，以及查看摄像头画面。

```bash
lark-cli vc +meeting-screenshot --meeting-id <meeting_id>
```

## 获取或创建会议群聊

使用已确定的 `meeting_id`；已有 `chat_id` 且只需消息操作时直接执行本节末尾的 IM 步骤。根据用户意图选择查询或创建，不把两者默认串行执行。

```bash
lark-cli vc meeting get --meeting-id "<meeting_id>" --format json
```

成功后读取 `data.meeting.chat_id`；查询失败按实际错误处理，字段缺失、为空或为 `"0"` 则说明未取得绑定并停止，不自动创建。

会议正在进行且当前用户在会时执行；详情可读不能证明在会。服务端决定新建或复用，无需先查绑定，也不额外创建普通 IM 群。

```bash
lark-cli vc +meeting-chat --meeting-id <meeting_id> --format json
```

成功读取 `data.chat_id`。不在会中或会议已结束时说明创建条件不满足。参数、权限及失败恢复按需读取 `创建参考`（`lark-vc-meeting-chat.md`）。

只要聊天 ID 时返回后停止。只有用户要求消息操作时，才携带 `chat_id`、消息范围或待发送内容，进入 [IM 消息读取](im.md) 或 [IM 消息发送](im.md)。返回 ID 可能是复用的私聊，不保证正式入群或 IM 访问权限；IM 拒绝访问时报告实际错误，不重新建群。

## 发送会中文本或表情

```bash
lark-cli vc +meeting-message-send --meeting-id <meeting_id> --msg-type text --text <message>
```

- 用户要发送绑定群消息且尚无 `chat_id` 时，先进入 [本场景的群聊步骤](#获取或创建会议群聊)；已有 `chat_id` 时转 IM，不要把会中消息命令当作群消息能力。

## 查询或操作会中倒计时

```bash
lark-cli vc +meeting-countdown --meeting-id <meeting_id> --action get --format pretty
```

```bash
lark-cli vc +meeting-countdown --meeting-id <meeting_id> --action set --duration <minutes>
```

- 用户只给 9 位会议号时，先执行 `+meeting-list-active` 并按 `meeting_no` 匹配。
- `set` 和 `prolong` 需要 `--duration`；提前结束或关闭时不要携带时长、提醒点或结束音频参数。

## 操作本人麦克风

```bash
lark-cli vc +meeting-self-mute --meeting-id <meeting_id> --dry-run
lark-cli vc +meeting-self-unmute --meeting-id <meeting_id> --dry-run
```

- 要求 `vc:meeting.interaction:write`。
- 开麦结果为 `request_submitted` 时，只能报告“已提交开麦申请”，麦克风仍是关闭状态。

## 管理参会人麦克风

```bash
lark-cli vc +meeting-participant-mute --meeting-id <meeting_id> --target-user-id <user_id>

lark-cli vc +meeting-participant-unmute --meeting-id <meeting_id> --target-user-id <user_id>
```

- 默认按 `open_id` 解释目标用户；输入 `union_id` 或 `user_id` 时显式传 `--user-id-type`。只传用户 ID，不传设备 ID；服务端负责处理该用户的设备。
- 闭麦成功可以报告操作完成。请求开麦成功必须报告“请求已发送”，不表示目标参会人已经开麦；若要确认最终状态，需要后续状态证据。
- 详细参数、请求路径和输出语义见 `会中闭麦与请求开麦`（`lark-vc-meeting-participant-audio.md`）。

## 转移会议主持人

只有用户明确要求转移主持人，且目标会议与接任者已经确认时，使用 `lark-cli vc +meeting-transfer-host`：

```bash
lark-cli vc +meeting-transfer-host --meeting-id <meeting_id> \
  --participant '<open_id>=<user_type>' --yes
```

- 需要 `vc:meeting`；当前用户必须是目标会议的主持人，未确认前不要补 `--yes`。
- `user_type` 必须来自 `vc meeting get` 的参会人快照，不根据昵称猜测。
- 只有成功响应中的 `host_user` 与接任者一致才算转移成功；失败响应也可能包含当前 `host_user`，不代表转移成功。
- 详细参数和结果判断见 `转移会议主持人`（`lark-vc-meeting-transfer-host.md`）。

## 结束整场会议或移出参会人

```bash
# 用户已明确确认目标会议后结束整场会议
lark-cli vc +meeting-end --meeting-id <meeting_id> --yes

# 移出参会人：默认用 open_id，user_type 必须来自 meeting get 快照
lark-cli vc +meeting-participant-kickout --meeting-id <meeting_id> \
  --participant '<open_id>=<user_type>' --yes
```

- `vc +meeting-end` 结束所有参会人的整场会议，需要 `vc:meeting` 权限；当前用户必须是目标会议有权限结束会议的主持人。
- `vc +meeting-participant-kickout` 移出一至十个指定参会人。不要在未确认前直接补 `--yes`。
- 结束会议或移出参会人前，先用 `vc meeting get --params '{"meeting_id":"<meeting_id>","with_participants":true}'` 核对会议与参会人快照。
- `--participant '<id>=<user_type>'` 每次调用接受 1 到 10 个重复 flag；ID 默认按 open_id 解释，可用 `--user-id-type union_id|user_id` 切换，且首尾不能有空白。不要根据昵称或设备信息猜 `user_type`，也不要把多个目标塞进 CSV/JSON。
- 结束会议见 ``lark-vc-meeting-end``（`lark-vc-meeting-end.md`）；移出参会人见 ``lark-vc-meeting-participant-kickout``（`lark-vc-meeting-participant-kickout.md`）。

## 处理未发现会议或权限错误

- 调用活跃会议或事件查询遇到 scope 缺失时，按 CLI hint 申请对应权限（如 `vc:meeting.meetingevent:read`）；不要反复登录重试。
- 权限确认无误后仍失败时，保留 CLI 返回的错误码和 `log_id`，按服务端权限异常排查。
