# 任务与 OKR（task / okr）

> 什么时候读它：当用户要建待办任务、拆子任务、组织任务清单、分配成员、传附件、管提醒/评论，或查看/编辑 OKR 周期、目标、关键结果、对齐关系、量化指标与进展记录时读它。

## 本组覆盖

- `lark-task` — 任务、清单、子任务、成员、附件与任务智能体
- `lark-okr` — OKR 周期、目标、KR、对齐、指标与进展

---

## 成员 `lark-task`

_任务、清单、子任务、成员、附件与任务智能体_

### 入口说明（原 SKILL.md 正文）

# task (v2)

## 命令选择与渐进式发现（必读）

执行任何 Task 命令前，必须先确认能力真实存在，禁止根据用户意图自行拼接或猜测 `+<verb>`：

1. 先将用户意图与下方 Shortcut 表精确匹配。只有表中明确列出的 shortcut 才可直接选择；参数不确定时读取对应 reference 或运行该 shortcut 的 `--help`。
2. 没有精确匹配、或无法确认当前版本是否支持时，先运行 `lark-cli task --help`，以当前 CLI 输出的命令列表为准。
3. help 中存在匹配 shortcut 时，使用 help 列出的完整 shortcut token（例如 `+create`）运行 `lark-cli task <shortcut> --help`，再按真实 flag 执行。
4. help 中没有匹配 shortcut 时，不得尝试相似的 `+<verb>`；从 help 中选择原生 resource，运行 `lark-cli task <resource> --help` 确认 method，再运行 `lark-cli schema task.<resource>.<method>` 获取参数结构，最后调用 `lark-cli task <resource> <method> ...`。
5. 遇到 `unknown_subcommand` 时必须停止猜测或尝试变体，回到第 2 步重新发现能力。

shortcut 名称只能来自本 Skill 的 Shortcut 表或 `lark-cli task --help`；原生 resource/method 以逐级 help 为准，参数名、类型和嵌套结构以 method schema 为准。

> - 明确属于“我的任务”时，用 `sections.list` 的 `my_tasks` 归属和 `--as user` 查询，无需填写 `--resource-id`；明确属于某个清单时，用 `tasklist` 归属，并将该清单 GUID 传给 `--resource-id`。
> - 分组操作的流程和 schema-first 示例见 `分组操作参考`（`lark-task-sections.md`）。仅查询分组信息时，无需继续列取组内任务。

> **任务搜索技巧**：先区分用户是否**特地指定使用搜索 skill**，以及是否真的提供了**查询关键字**（例如任务名称、关键词、片段描述）。如果用户特地指定使用搜索 skill，或明确给出了任务查询关键字，则目标是**任务**时优先使用 `+search`。如果用户没有特地指定使用搜索 skill，且意图里没有查询关键字，只有范围条件（例如“今年以来”“已完成”“由我创建”“我关注的”），并且使用 `+search` 与 `+get-related-tasks` / `+get-my-tasks` 都能达到目的时，应优先使用列表型能力，而不是搜索型能力。其中，“与我相关 / 我关注的 / 由我创建”等优先考虑 `+get-related-tasks`；“我负责的 / 分配给我”的列表优先考虑 `+get-my-tasks`。不要把时间范围词（例如“今年以来”）本身误当成 `query` 去走搜索。
> **任务搜索相关性提示**：`+search` 当前不会自动判断搜索结果与搜索发起人的相关性。如果用户明确要求搜索“与我相关”的任务，必须先识别具体关系，获取当前用户的 `open_id`，并显式传入对应的 `--assignee`（负责人）、`--creator`（创建人）或 `--follower`（关注人）过滤条件；不能只依赖 `query` 期待自动返回与当前用户相关的任务。
> **任务清单搜索技巧**：任务清单也遵循同样的判断逻辑。先区分用户是否**特地指定使用搜索 skill**，以及是否真的提供了**清单查询关键字**（例如清单名称、关键词、片段描述）。如果用户特地指定使用搜索 skill，或明确给出了清单查询关键字，则优先使用 `+tasklist-search`。如果用户没有特地指定使用搜索 skill，且意图里没有查询关键字，只有范围条件（例如“由我创建的任务清单”“今年以来创建的清单”），并且使用搜索或原生列取清单都能达到目的时，应优先使用原生 `tasklists.list` 接口列取清单（先 `schema task.tasklists.list`，再 `lark-cli task tasklists list --as user ...`），再按 `creator`、`created_at` 等字段做本地筛选和分页控制。
> **意图区分补充**：像“搜索飞书中今年以来我关注的任务”这类表达，虽然字面带有“搜索”，但如果没有真正的查询关键字，且本质是在限定“与我相关 + 时间范围”，则应优先走 `+get-related-tasks`；像“搜索飞书中由我创建的任务清单”这类表达，如果没有清单关键字，且本质是在限定“清单范围 + 创建者”，则应优先走原生 `tasklists.list` 后筛选，而不是直接走搜索型 shortcut。
> **用户身份识别**：在用户身份（user identity）场景下，如果用户提到了“我”（例如“分配给我”、“由我创建”），请默认获取当前登录用户的 `open_id` 作为对应的参数值。
> - **走 [lark-meeting](calendar-and-meeting.md) 的 `minutes +todo`**（禁止本 skill）：上下文含 **妙记 / 会议纪要 / minute_token / 妙记 URL**（`/minutes/`）；或「在某某妙记里新建/修改待办」「妙记 AI 待办」「会议录制里的待办」。
> - **禁止**：用户要在妙记里加待办时，**不要**调用 `task tasklists list`、`task +create` 或任何 task 命令去「找清单再放任务」。

> **创建/更新注意**：
> 2. 若同时设置了 `start`（开始时间）和 `due`（截止时间），开始时间必须小于或等于截止时间。

> **查询注意**：
> 1. 在输出任务详情时，如果需要渲染负责人、创建人等人员字段，除了展示 `id` (例如 open_id) 外，还必须通过其他方式（例如调用通讯录技能）尝试获取并展示这个人的真实名字，以便用户更容易识别。
> 2. 在输出清单详情时，如果需要渲染 owner、member、角色成员等人员字段，也必须像任务成员展示一样，除了展示 `id` 外，尽量解析并展示对应人员的真实名字。

> 对于 Feishu 的任务 applink（例如 `.../client/todo/task?guid=...`），必须使用 URL query 里的 `guid` 参数作为 task guid。

> 2. 只有清单名称或关键词、没有 GUID/applink 时，才调用一次 `+tasklist-search` 解析目标清单。
> 3. 按原生 API 规则先执行 `lark-cli schema task.tasklists.tasks`，再执行 `lark-cli task tasklists tasks --params '{"tasklist_guid":"<tasklist_guid>"}' --as user`。
> 4. 从清单任务结果中取任务的 `guid`，直接传给 `+update` 或 `+complete`；禁止传客户端展示编号（例如 `t104121`）。这两个 shortcut 也可直接接收包含 `guid=` 的任务 applink。
> 5. `+update` 返回 `updated_fields` 和每个任务的服务端 `confirmed` 字段；`+complete` 返回 `status`、`completed_at`、`already_completed`。这些字段已确认目标状态时，不要例行追加 `tasks get`；仅在服务端未返回所需字段或用户明确要求完整复核时再查询详情。

| Shortcut | 说明 |
|----------|------|
| ``+create``（`lark-task-create.md`） | create a task |
| ``+update``（`lark-task-update.md`） | update task attributes |
| ``+set-ancestor``（`lark-task-set-ancestor.md`） | set or clear a task ancestor |
| ``+comment``（`lark-task-comment.md`） | add a comment to a task |
| ``+complete``（`lark-task-complete.md`） | mark a task as complete |
| ``+reopen``（`lark-task-reopen.md`） | reopen a completed task |
| ``+assign``（`lark-task-assign.md`） | assign or remove task members |
| ``+followers``（`lark-task-followers.md`） | manage task followers |
| ``+reminder``（`lark-task-reminder.md`） | manage task reminders |
| ``+get-my-tasks``（`lark-task-get-my-tasks.md`） | List tasks assigned to me |
| ``+get-related-tasks``（`lark-task-get-related-tasks.md`） | list tasks related to me |
| ``+search``（`lark-task-search.md`） | search tasks |
| ``+upload-attachment``（`lark-task-upload-attachment.md`） | upload a local file as an attachment to a task |
| ``+tasklist-create``（`lark-task-tasklist-create.md`） | create a tasklist and optionally add tasks |
| ``+tasklist-search``（`lark-task-tasklist-search.md`） | search tasklists |
| ``+tasklist-task-add``（`lark-task-tasklist-task-add.md`） | add tasks to a tasklist |
| ``+tasklist-members``（`lark-task-tasklist-members.md`） | manage tasklist members |

## API Resources

### tasks

  - `create` — 创建任务
  - `delete` — 删除任务
  - `get` — 获取任务详情
  - `list` — 列取任务列表
  - `patch` — 更新任务

### tasklists

  - `add_members` — 添加清单成员
  - `create` — 创建清单
  - `delete` — 删除清单
  - `get` — 获取清单详情
  - `list` — 获取清单列表
  - `patch` — 更新清单
  - `remove_members` — 移除清单成员
  - `tasks` — 获取清单任务列表

### subtasks

  - `create` — 创建子任务
  - `list` — 获取任务的子任务列表

### members

  - `add` — 添加任务成员
  - `remove` — 移除任务成员

### sections

  - `create` — 创建自定义分组
  - `delete` — 删除自定义分组
  - `get` — 获取自定义分组详情
  - `list` — 获取自定义分组列表
  - `patch` — 更新自定义分组
  - `tasks` — 获取自定义分组任务列表

### custom_fields

  - `create` — 创建自定义字段
  - `get` — 获取自定义字段详情
  - `patch` — 更新自定义字段
  - `list` — 获取自定义字段列表
  - `add` — 将自定义字段加入资源
  - `remove` — 将自定义字段移出资源

### custom_field_options

  - `create` — 创建自定义字段选项
  - `patch` — 更新自定义字段选项

### agent

  - `update_agent_profile` — 更新任务代理的主页内容数据。
  - `register_agent` — 注册AI 智能体

### agent_task_step_info

  - `append_task_steps` — 写入任务记录。

### comments

  - `create` — 创建评论
  - `delete` — 删除评论
  - `get` — 获取评论详情
  - `list` — 获取评论列表
  - `patch` — 更新评论

## 权限表

| 方法 | 所需 scope |
|------|-----------|
| `tasks.create` | `task:task:write` |
| `tasks.delete` | `task:task:write` |
| `tasks.get` | `task:task:read` |
| `tasks.list` | `task:task:read` |
| `tasks.patch` | `task:task:write` |
| `tasklists.add_members` | `task:tasklist:write` |
| `tasklists.create` | `task:tasklist:write` |
| `tasklists.delete` | `task:tasklist:write` |
| `tasklists.get` | `task:tasklist:read` |
| `tasklists.list` | `task:tasklist:read` |
| `tasklists.patch` | `task:tasklist:write` |
| `tasklists.remove_members` | `task:tasklist:write` |
| `tasklists.tasks` | `task:tasklist:read` |
| `subtasks.create` | `task:task:write` |
| `subtasks.list` | `task:task:read` |
| `members.add` | `task:task:write` |
| `members.remove` | `task:task:write` |
| `sections.create` | `task:section:write` |
| `sections.delete` | `task:section:write` |
| `sections.get` | `task:section:read` |
| `sections.list` | `task:section:read` |
| `sections.patch` | `task:section:write` |
| `sections.tasks` | `task:section:read` |
| `custom_fields.create` | `task:custom_field:write` |
| `custom_fields.get` | `task:custom_field:read` |
| `custom_fields.patch` | `task:custom_field:write` |
| `custom_fields.list` | `task:custom_field:read` |
| `custom_fields.add` | `task:custom_field:write` |
| `custom_fields.remove` | `task:custom_field:write` |
| `custom_field_options.create` | `task:custom_field:write` |
| `custom_field_options.patch` | `task:custom_field:write` |
| `agent.update_agent_profile` | `task:task:write` |
| `agent.register_agent` | `task:task:write` |
| `agent_task_step_info.append_task_steps` | `task:task:write` |
| `comments.create` | `task:comment:write` |
| `comments.delete` | `task:comment:write` |
| `comments.get` | `task:comment:read` |
| `comments.list` | `task:comment:read` |
| `comments.patch` | `task:comment:write` |

### 源文件 `references/lark-task-assign.md`

# task +assign

## Recommended Commands

```bash
# Add an assignee
lark-cli task +assign --task-id "<task_guid>" --add "ou_aaa"

# Add an app assignee
lark-cli task +assign --task-id "<task_guid>" --add "cli_xxx"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli task +assign --task-id "<task_guid>" --remove "ou_old" --add "ou_new"
# Add multiple assignees
lark-cli task +assign --task-id "<task_guid>" --add "ou_aaa,ou_bbb"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to modify. For Feishu task applinks, use the `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |
| `--add <ids>` | No | Comma-separated assignee IDs. Use user `open_id`s like `ou_xxx` for people, or app IDs like `cli_xxx` for apps. |
| `--remove <ids>` | No | Comma-separated assignee IDs. Use user `open_id`s like `ou_xxx` for people, or app IDs like `cli_xxx` for apps. |

## Workflow

### 源文件 `references/lark-task-comment.md`

# task +comment

## Recommended Commands

```bash
# Add a comment
lark-cli task +comment --task-id "<task_guid>" --content "Looks good!"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to comment on. For Feishu task applinks, use the `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |
| `--content <text>` | Yes | The text content of the comment. |

## Workflow

2. Execute `lark-cli task +comment --task-id "..." --content "..."`

### 源文件 `references/lark-task-complete.md`

# task +complete

## Recommended Commands

```bash
# Complete a task
lark-cli task +complete --task-id "<task_guid>"

# A task applink is accepted directly; the CLI extracts its guid query value
lark-cli task +complete --task-id "https://applink.larksuite.com/client/todo/task?guid=<task_guid>"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid-or-applink>` | Yes | Task OpenAPI GUID or a task applink containing `guid=`. Display task IDs such as `t104121` / `suite_entity_num` are rejected. |

## Workflow

3. Read `data.status`, `data.completed_at`, and `data.already_completed` from the result. `already_completed: true` means the shortcut observed an already-completed task and skipped the PATCH.
4. Do not routinely call `task tasks get` when the result already reports `status: done` and a non-zero `completed_at`. Query details only if confirmation fields are absent or the user explicitly asks for a full verification.

### 源文件 `references/lark-task-create.md`

# task +create

## Recommended Commands

```bash
# Create a task with all details
lark-cli task +create \
  --summary "Quarterly Sales Review" \
  --description "Review the sales performance for the last quarter." \
  --assignee "ou_xxx" \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --due "2026-03-25" \
  --tasklist-id "https://applink.larkoffice.com/client/todo/task_list?guid=a4b00000-000-000-000-00000000036c"
lark-cli task +create \
  --summary "Nightly Sync" \
  --assignee "cli_xxx"
lark-cli task +create \
  --summary "Buy milk"
lark-cli task +create \
  --summary "Release v2.0" \
  --due "2026-08-15" \
  --data '{"is_milestone":true}'
# Preview the API call without executing
lark-cli task +create --summary "Test Task" --dry-run
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--summary <text>` | Yes | The title or summary of the task |
| `--description <text>` | No | Detailed description of the task |
| `--assignee <id>` | No | Assignee ID. Use user `open_id` like `ou_xxx` for people, or app ID like `cli_xxx` for apps. |
| `--follower <id>` | No | Follower ID. Use user `open_id` like `ou_xxx` for people, or app ID like `cli_xxx` for apps. |
| `--due <time>` | No | Due date. Supports ISO 8601, `YYYY-MM-DD`, relative time (e.g., `+2d`), or ms timestamp. `YYYY-MM-DD` and relative time will automatically set it as an all-day task. |
| `--tasklist-id <id>` | No | The GUID of the tasklist, or a full AppLink URL (the CLI will automatically extract the `guid` parameter from the URL). |
| `--idempotency-key <key>` | No | Client token to ensure idempotency of the request. |
| `--data <json>` | No | JSON object merged into the task create request for API fields without dedicated flags, such as `{"is_milestone":true}`. Explicit named flags override same-named fields in this object. |
| `--dry-run` | No | Preview the API call (JSON payload) without actually creating the task. |

> **Required:** If `task +create` has no dedicated flag for a field requested by the user, first inspect `lark-cli schema task.tasks.create`, then add that field to `--data` using the exact field name, type, and nesting from the Meta API request-body schema. Do not omit requested fields or guess their JSON shape. Keep fields already supplied through dedicated flags out of `--data`.

Prefer this shortcut over the raw `tasks create` command when `--data` can express the request. Do not assume that other shortcuts support `--data`; check each shortcut's `--help` output first.

## Workflow

   - **Crucial Rule for Assignee**: If the user explicitly or implicitly says "create a task for me" (给我创建一个任务), or "help me create a task" (帮我新建/创建一个任务), you MUST assign the task to the current logged-in user. You can get the current user's `open_id` by executing `lark-cli contact +get-user` first, extracting `.data.user.open_id`, and then passing it to the `--assignee` parameter.
2. Execute `lark-cli task +create --summary "..." ...`
3. Judge success by `ok == true` in the stdout JSON (the success envelope has no `code` field — do not test `code == 0`), then report the result: task ID (`data.guid`) and summary.

```json
{
  "ok": true,
  "identity": "user",
  "data": {
    "guid": "e297d3d0-4b60-4a5f-a4d4-xxxxxxxxxxxx",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

## References

### 源文件 `references/lark-task-followers.md`

# task +followers

## Recommended Commands

```bash
# Add a follower
lark-cli task +followers --task-id "<task_guid>" --add "ou_aaa"

# Add an app follower
lark-cli task +followers --task-id "<task_guid>" --add "cli_xxx"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Remove a follower
lark-cli task +followers --task-id "<task_guid>" --remove "ou_aaa"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to modify. For Feishu task applinks, use the `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |
| `--add <ids>` | No | Comma-separated follower IDs. Use user `open_id`s like `ou_xxx` for people, or app IDs like `cli_xxx` for apps. |
| `--remove <ids>` | No | Comma-separated follower IDs. Use user `open_id`s like `ou_xxx` for people, or app IDs like `cli_xxx` for apps. |

## Workflow

### 源文件 `references/lark-task-get-my-tasks.md`

# task +get-my-tasks

> 1. If you need to present user fields (assignee, creator, etc.), do not only output the raw `id` (e.g. open_id). Also try to resolve and display the user's real name (e.g. via the contact skill) for readability.

By default, the command will automatically paginate up to 20 times. Use `--page-all` to fetch more (up to 40 pages).

> **Pending vs all tasks:** When `--complete` is not provided, the result contains **both completed and incomplete tasks**.
> For standup / daily-summary / pending-todo scenarios, you **must** pass `--complete=false`; otherwise completed tasks will be surfaced as if they were still pending.

## Recommended Commands

```bash
# Search for a specific task by name
lark-cli task +get-my-tasks --query "Lobster No. 1"

# Get all my tasks, both completed and incomplete (fetches up to 20 pages by default)
lark-cli task +get-my-tasks
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli task +get-my-tasks --complete=false
lark-cli task +get-my-tasks --complete=false --due-end "2026-03-27T23:59:59+08:00"
lark-cli task +get-my-tasks --page-all
lark-cli task +get-my-tasks --page-limit 10
# Resume from a known page token
lark-cli task +get-my-tasks --page-token "pt_xxx"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--query <string>` | No | Search for tasks by summary. Returns exact matches if any; otherwise returns partial matches. |
| `--complete=<bool>` | No | Optional. If not provided, it fetches all tasks (both incomplete and completed). Set to `true` to fetch only completed tasks, or `false` for incomplete tasks. |
| `--created_at <string>` | No | Query tasks created after this time. Supports date: `YYYY-MM-DD`, relative: `-2d`, or ms timestamp. |
| `--due-start <string>` | No | Query tasks with a due date after this time. Supports date: `YYYY-MM-DD`, relative: `-2d`, or ms timestamp. |
| `--due-end <string>` | No | Query tasks with a due date before this time. Supports date: `YYYY-MM-DD`, relative: `-2d`, or ms timestamp. |
| `--page-all` | No | Automatically paginate through all pages (max 40). |
| `--page-limit <int>` | No | Max page limit (default 20). |
| `--page-token <string>` | No | Start from the specified page token (useful for resuming a previous query). |

## Workflow

2. Execute the command. The CLI will automatically loop up to the specified limit (default 20, or 40 with `--page-all`) to fetch records.

### 源文件 `references/lark-task-get-related-tasks.md`

# task +get-related-tasks

> In `+get-related-tasks`, `page_token` is the task `updated_at` cursor in microseconds.
> 1. If the request contains a start/end time boundary (for example, "今年以来", "最近一个月", "从 3 月 1 日开始"), first convert the **start time** boundary to a microsecond `page_token` and query from that token.
> 2. Continue pagination using returned `page_token` until `has_more=false`, but never exceed 40 total page fetches.
> 3. Do NOT default to `--page-all` for time-bounded queries.
> Only use `--page-all` from the beginning when:

## Recommended Commands

```bash
# List all related tasks
lark-cli task +get-related-tasks

# List incomplete related tasks starting from a page token
lark-cli task +get-related-tasks --include-complete=false --page-token "1752730590582902"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Show only tasks created by me
lark-cli task +get-related-tasks --created-by-me
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--include-complete=<bool>` | No | Default behavior includes completed tasks. Set to `false` to keep only incomplete tasks. |
| `--page-all` | No | Automatically paginate through all pages (max 40). |
| `--page-limit <int>` | No | Max page limit (default 20). |
| `--page-token <string>` | No | Start from the specified page token. This token is the task's last update time cursor in microseconds. |
| `--created-by-me` | No | Keep only tasks whose creator is the current user. This is a client-side filter applied after fetching related-task pages. |
| `--followed-by-me` | No | Keep only tasks followed by the current user. This is a client-side filter applied after fetching related-task pages. |

> **Page Token Note:** In `+get-related-tasks`, the `page_token` is a microsecond-level cursor representing the task's last update time. For example, `1752730590582902` should be treated as an updated-at cursor, not a task ID.
> **Pagination Note for Client-side Filters:** When `--created-by-me` or `--followed-by-me` is used, filtering happens locally after each upstream related-task page is fetched. The returned `has_more` and `page_token` still describe the upstream cursor, so later pages may contain more matching tasks, or may contain none.

## Workflow

2. Execute `lark-cli task +get-related-tasks ...`
3. Report the matching tasks and, if present, the next `page_token`.

### 源文件 `references/lark-task-reminder.md`

# task +reminder

> **Priority:** For creating or modifying task reminder times, prioritize using this `+reminder` shortcut over other task update methods. It provides a more reliable and direct way to manage reminders.

## Recommended Commands

```bash
# Set a reminder (e.g., 30 minutes before due)
lark-cli task +reminder --task-id "<task_guid>" --set "30"

# Set a reminder (e.g., 1 hour before due)
lark-cli task +reminder --task-id "<task_guid>" --set "1h"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Remove all reminders
lark-cli task +reminder --task-id "<task_guid>" --remove "true"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to modify. For Feishu task applinks, use the `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |
| `--set <val>` | No | Relative fire minutes before the due time. Supports numbers (e.g., `30`) or units (e.g., `15m`, `1h`, `1d`). |
| `--remove <bool>` | No | If set to `true`, removes all existing reminders from the task. |

## Workflow

### 源文件 `references/lark-task-reopen.md`

# task +reopen

## Recommended Commands

```bash
# Reopen a task
lark-cli task +reopen --task-id "<task_guid>"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to reopen. For Feishu task applinks, use the `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |

## Workflow

### 源文件 `references/lark-task-search.md`

# task +search

Search tasks by keyword and optional filters.

## Recommended Commands

```bash
# Search by keyword
lark-cli task +search --query "test"

# Search incomplete tasks assigned to specific users
lark-cli task +search --assignee "ou_xxx,ou_yyy" --completed=false
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Search by due time range
lark-cli task +search --query "release" --due "-1d,+7d"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--query <string>` | No | Search keyword. If omitted, at least one filter must be provided. |
| `--creator <ids>` | No | Creator open_ids, comma-separated. |
| `--assignee <ids>` | No | Assignee open_ids, comma-separated. |
| `--follower <ids>` | No | Follower open_ids, comma-separated. |
| `--completed=<bool>` | No | Filter by completion state. |
| `--due <range>` | No | Due time range in `start,end` form. Each side supports ISO/date/relative/ms input. |
| `--page-token <string>` | No | Page token for pagination. |
| `--page-all` | No | Automatically paginate through all pages (max 40). |
| `--page-limit <int>` | No | Max page limit (default 20). |

## Workflow

2. Execute `lark-cli task +search ...`
3. Report the matched tasks and include the next `page_token` if more results exist.

### 源文件 `references/lark-task-sections.md`

# task sections

## Scope and Operation Guide

This reference organizes Task `sections` workflows by Catalog method. It currently covers locating sections and listing their tasks. See the `main Skill` for group terminology and ownership routing. The current CLI Catalog/schema is authoritative for parameters, permissions, and response fields.

| User goal | Read |
|----------|----------|
| List sections in a resource or locate a section by name | [sections.list](#sectionslist) |
| List tasks in a selected section | [sections.tasks](#sectionstasks) |

## Shared Rules

1. Follow the main Skill's discovery flow: run `lark-cli task --help` and `lark-cli task sections --help`, confirm the method, and read its schema before executing a native command.
2. Run section commands with `--as user`. Confirm required permissions through the method's help/schema.
3. For queries that support pagination, use `--page-all --page-limit 0` when a complete listing is required. This avoids the default page limit. If the query is interrupted or partially fails, report that results are incomplete; do not conclude that a section or task does not exist.

## sections.list

### Recommended Commands

```bash
lark-cli schema task.sections.list
lark-cli task sections list --resource-type my_tasks --as user --page-all --page-limit 0
```

```bash
lark-cli schema task.sections.list
lark-cli task sections list --resource-type tasklist --resource-id "<tasklist_guid>" --as user --page-all --page-limit 0
```

### Parameters

Read `lark-cli schema task.sections.list` for the full parameter structure. Choose the owning resource as follows:

- "My Tasks": use `my_tasks`; no tasklist GUID or `resource_id` is needed.
- A specific tasklist: use `tasklist` and pass its GUID through `--resource-id`.

### Workflow

3. Match `name` in the returned `items`, and use the selected item's `guid` as `section_guid`. If names are duplicated, show candidate GUIDs and their known ownership so the user can select the target.
4. Report the sections or pass the selected GUID to `sections.tasks` when the user requests their tasks. If a complete listing has no match, report that the section was not found in that resource; do not automatically scan other tasklists.

## sections.tasks

### Recommended Commands

```bash
lark-cli schema task.sections.tasks
lark-cli task sections tasks --section-guid "<section_guid>" --as user --page-all --page-limit 0
```

### Parameters

Read `lark-cli schema task.sections.tasks` for the full parameter structure. Pass the target section's GUID through `--section-guid`.

### Workflow

## Adding Operation Guidance

For each added operation, create a `## sections.<method>` chapter using its Catalog method identifier and update the operation guide. Start with a short description, then use the Task reference convention: **Recommended Commands → Parameters → Workflow**. Keep shared rules at the start of this reference and operation-specific differences in the relevant chapter. Commands must show schema discovery before execution. Use Parameters for operation-specific choices and a schema pointer; leave complete parameter, permission, and response definitions to the schema.

### 源文件 `references/lark-task-set-ancestor.md`

# task +set-ancestor

## Recommended Commands

```bash
# Set a parent task
lark-cli task +set-ancestor --task-id "guid_1" --ancestor-id "guid_2"

# Clear the parent task
lark-cli task +set-ancestor --task-id "guid_1"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid>` | Yes | The task GUID to update. |
| `--ancestor-id <guid>` | No | The parent task GUID. Omit it to clear the ancestor. |

## Workflow

2. Execute `lark-cli task +set-ancestor ...`

### 源文件 `references/lark-task-tasklist-create.md`

# task +tasklist-create

Create a new tasklist, and optionally batch create tasks within it.

## Recommended Commands

```bash
# Create an empty tasklist
lark-cli task +tasklist-create --name "Q1 Goals"

# Create a tasklist and add members
lark-cli task +tasklist-create --name "Project A" --member "ou_xxx,ou_yyy"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Create a tasklist and batch create tasks within it
lark-cli task +tasklist-create --name "Launch Checklist" --data '[{"summary": "Code Review", "assignee": "ou_aaa"}, {"summary": "Deploy", "assignee": "ou_bbb"}]'
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--name <text>` | Yes | The name of the tasklist. |
| `--member <ids>` | No | Comma-separated list of user `open_id`s to add as editors. |
| `--data <json>` | No | JSON array of task definitions to create and add to the tasklist automatically. |

## Workflow

2. Execute the command `lark-cli task +tasklist-create ...`.

### 源文件 `references/lark-task-tasklist-members.md`

# task +tasklist-members

## Recommended Commands

```bash
# Add a member
lark-cli task +tasklist-members --tasklist-id "tl_xxx" --add "ou_aaa"

# Remove a member
lark-cli task +tasklist-members --tasklist-id "tl_xxx" --remove "ou_aaa"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Replace all members exactly
lark-cli task +tasklist-members --tasklist-id "tl_xxx" --set "ou_aaa,ou_bbb"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--tasklist-id <id>` | Yes | The GUID of the tasklist, or a full AppLink URL. |
| `--add <ids>` | No | Comma-separated list of user `open_id`s to add as members. |
| `--remove <ids>` | No | Comma-separated list of user `open_id`s to remove from members. |
| `--set <ids>` | No | Comma-separated list of user `open_id`s to exactly set as members (replaces all existing). |

## Workflow

### 源文件 `references/lark-task-tasklist-search.md`

# task +tasklist-search

Search tasklists by keyword and optional filters.

## Recommended Commands

```bash
# Search by keyword
lark-cli task +tasklist-search --query "测试"

# Search tasklists created by specific users
lark-cli task +tasklist-search --creator "ou_xxx,ou_yyy"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# Search by creation time range
lark-cli task +tasklist-search --query "Q2" --create-time "-30d,+0d"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--query <string>` | No | Search keyword. If omitted, at least one filter must be provided. |
| `--creator <ids>` | No | Creator open_ids, comma-separated. |
| `--create-time <range>` | No | Creation time range in `start,end` form. Each side supports ISO/date/relative/ms input. |
| `--page-token <string>` | No | Page token for pagination. |
| `--page-all` | No | Automatically paginate through all pages (max 40). |
| `--page-limit <int>` | No | Max page limit (default 20). |

## Workflow

2. Execute `lark-cli task +tasklist-search ...`
3. Report the matched tasklists and the next `page_token` if more results exist.

### 源文件 `references/lark-task-tasklist-task-add.md`

# task +tasklist-task-add

## Recommended Commands

```bash
# Add a single task to a tasklist
lark-cli task +tasklist-task-add --tasklist-id "<tasklist_guid>" --task-id "<task_guid>"

# Add multiple tasks to a tasklist
lark-cli task +tasklist-task-add --tasklist-id "<tasklist_guid>" --task-id "<task_guid>,<another_task_guid>,<third_task_guid>"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli task +tasklist-task-add \
  --tasklist-id "<tasklist_guid>" \
  --task-id "<task_guid>" \
  --section-guid "<section_guid>"
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--tasklist-id <guid>` | Yes | The GUID of the tasklist, or a full AppLink URL. |
| `--task-id <guids>` | Yes | Comma-separated list of task GUIDs to add to the tasklist. For Feishu task applinks, use each task's `guid` query parameter, not the `suite_entity_num` / display task ID like `t104121`. |
| `--section-guid <guid>` | No | The GUID of the custom section to add the tasks to. If omitted, tasks will be added to the default section. |

## Workflow

2. Execute the command `lark-cli task +tasklist-task-add ...`.

### 源文件 `references/lark-task-update.md`

# task +update

## Recommended Commands

```bash
# Update task summary
lark-cli task +update --task-id "<task_guid>" --summary "New Summary"

# Update multiple tasks' due dates
lark-cli task +update --task-id "<task_guid>,<another_task_guid>" --due "+2d"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli task +update --task-id "https://applink.larksuite.com/client/todo/task?guid=<task_guid>" --summary "New Summary"
# Update with JSON data
lark-cli task +update --task-id "<task_guid>" --data '{"description": "New description"}'
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--task-id <guid-or-applink>` | Yes | Task OpenAPI GUID or a task applink containing `guid=`. Comma-separated GUIDs/applinks are supported for multiple tasks. Display task IDs such as `t104121` / `suite_entity_num` are rejected. |
| `--summary <text>` | No | New summary/title for the task. |
| `--description <text>` | No | New description for the task. |
| `--due <time>` | No | New due date (supports relative time). |
| `--data <json>` | No | JSON payload for fields to update. |

## Workflow

2. Execute `lark-cli task +update --task-id "..." ...`
3. Read `data.updated_fields` and `data.tasks[].confirmed` from the result and report only the fields confirmed by the server.
4. Do not routinely call `task tasks get` after the update when `confirmed` already contains the required state. Query details only if a required field is absent or the user explicitly asks for a full verification.

### 源文件 `references/lark-task-upload-attachment.md`

# task +upload-attachment

Upload a single local file as an attachment to a task (or any resource type accepted by the Task attachment endpoint). Max file size per upload is **50 MB**. For task agents, use `--resource-type=task_delivery`.

## Recommended Commands

```bash
# Upload a local file as a task attachment (relative path required)
lark-cli task +upload-attachment \
  --resource-id "<task_guid>" \
  --file "./report.pdf"

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli task +upload-attachment \
  --resource-id "https://applink.feishu.cn/client/todo/task?guid=<task_guid>" \
  --file "./note.md"
lark-cli task +upload-attachment \
  --resource-id "<task_guid>" \
  --resource-type task \
  --user-id-type open_id \
  --file "./design.png"
lark-cli task +upload-attachment \
  --resource-id "<UUID>" \
  --file "./飞书.zip" \
  --resource-type task_delivery
```

## Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--resource-id <guid_or_applink>` | Yes | Target resource GUID. Accepts a raw task GUID or a Feishu task applink URL (`.../client/todo/task?guid=...`); the `guid` query parameter is extracted automatically. Do not use `suite_entity_num` / display IDs like `t104121`. |
| `--file <path>` | Yes | Local file path to upload. Must be a relative path within the current working directory; absolute paths and paths escaping the cwd are rejected. Single file only, ≤ 50 MB. |
| `--resource-type <type>` | No | Owning resource type. Defaults to `task`. Use `task_delivery` when uploading to task agents. |
| `--user-id-type <type>` | No | User ID type for the request. Defaults to `open_id`. |

## Workflow

3. Determine if this is a task agent: if yes, add `--resource-type task_delivery`.
4. Execute `lark-cli task +upload-attachment --resource-id "..." --file "..."`.
5. Report the returned attachment record. The output exposes all fields returned by the API (e.g. `guid`, `name`, `size`, `url`, `uploader`, ...); always surface the attachment `guid` and, if present, the `url` so the user can jump to the attachment directly.

## Output

The command returns the single created attachment record as a flat JSON object — every field returned by the API (`guid`, `name`, `size`, `url`, `resource_type`, `resource_id`, `uploader`, ...) is preserved verbatim. Pretty mode also prints a human-readable summary with the resource, file name, size, and attachment GUID.

---

## 成员 `lark-okr`

_OKR 周期、目标、KR、对齐、指标与进展_

### 入口说明（原 SKILL.md 正文）

# okr (v2)

**身份**：OKR 操作统一使用 `--as user`。

## 快速决策

| 用户需求                     | 操作路径                                                                                                                | 参考文档                                                                                                                                                                                                             |
|------------------------------|-------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 查看自己/他人的 OKR          | 获取用户 ID -> `+cycle-list` -> `+cycle-detail` -> 按需查指标/进展记录                                                  | ``cycle-list``（`lark-okr-cycle-list.md`）, ``cycle-detail``（`lark-okr-cycle-detail.md`）, ``indicators``（`lark-okr-indicators.md`）, ``progress-list``（`lark-okr-progress-list.md`） |
| 为自己写一组 OKR             | 优先用 `+batch-create` 创建 Objective/KR 骨架                                                                           | ``batch-create``（`lark-okr-batch-create.md`）, ``contentblock``（`lark-okr-contentblock.md`）                                                                                                         |
| 只新增一条 O 或单条 KR       | 用 `+create`                                                                                                            | ``create``（`lark-okr-create.md`）                                                                                                                                                                            |
| 编辑内容/备注/截止时间       | 用 `+patch`                                                                                                             | ``patch``（`lark-okr-patch.md`）                                                                                                                                                                              |
| 修改 OKR 分数                | 只有用户明确说“分数”“评分”“打分”“score”时才用 `+patch --score`；分数不是进度/完成度                                     | ``patch``（`lark-okr-patch.md`）                                                                                                                                                                              |
| 调整顺序或权重               | 用 `+reorder` / `+weight`                                                                                               | ``reorder``（`lark-okr-reorder.md`）, ``weight``（`lark-okr-weight.md`）                                                                                                                               |
| 更新数字进度/完成度          | 百分比或不带单位数字用 `+indicator-update`；需要改单位/目标值时查指标后用 `indicators patch`                            | ``indicator-update``（`lark-okr-indicator-update.md`）, ``indicators``（`lark-okr-indicators.md`）                                                                                                     |
| 写文字进展                   | 用 `+progress-create`；如果文本和数字都有，百分比或默认单位可使用 `--progress-percent` 统一改，非百分比单位更新量化指标 | ``progress-create``（`lark-okr-progress-create.md`）, ``progress-list``（`lark-okr-progress-list.md`）, ``progress-update``（`lark-okr-progress-update.md`）                                    |
| 对齐目标                     | 直接按对齐关系工作流处理                                                                                                | ``alignments``（`lark-okr-alignments.md`）                                                                                                                                                                    |
| 查询/创建/修改/解决 OKR 评论 | 获取周期下全部评论聚合用 `+comment-detail`，查询单个 O/KR/进展或仅查询周期全局评论用 `+comment-list`；                | ``comment``（`lark-okr-comment-list.md`）, ``comment-create``（`lark-okr-comment-create.md`）, ``comment-solve-reopen``（`lark-okr-comment-solve-reopen.md`）                                   |

分类只在用户明确要求分类，或创建 Objective 返回 `invalid parameters` 且怀疑租户强制开启分类时处理：用 `lark-cli okr categories list --params '{"owner_type":"user","page_size":100}' --as user` 查可用分类，选择语义合适且`enabled=true` 的分类 ID；分类可后续调整，不必停下等待用户确认。

获取当前用户用 `contact +get-user`；按姓名/邮箱查他人用 `contact +search-user`，拿到 `open_id` 后再查 OKR。

```bash
lark-cli contact +search-user --query "张三" --has-chatted --as user
```

```bash
# 查用户周期，再用周期 ID 查详情
lark-cli okr +cycle-list --user-id "ou_xxx" --as user
lark-cli okr +cycle-detail --cycle-id <ID> --as user

# 批量创建 Objective/KR
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +batch-create \
  --cycle-id <ID> \
  --input '[{"text":"提升产品用户体验","notes":"关注核心流程和用户反馈","krs":[{"text":"核心流程满意度达到 4.8 分"}]}]'
lark-cli okr +indicator-update \
  --level key-result \
  --id <ID> \
  --value 75
```

分数和进度不要混用：用户说“进度”“完成度”“当前做到 75%”时，通常是在改量化指标或写进展记录，不是在改 `score`。只有明确要求修改 OKR 分数/评分/打分时，才使用 ``+patch --score``（`lark-okr-patch.md`）；`score` 取值是 0-1，最多一位小数。

## Shortcuts（推荐优先使用）

Shortcut 是对常用操作的高级封装（`lark-cli okr +<verb> [flags]`）。有 Shortcut 的操作优先使用。

| Shortcut                                                         | 说明                                                                                                          |
|------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------|
| ``+cycle-list``（`lark-okr-cycle-list.md`）               | 分页获取特定用户的 OKR 周期列表，可以用 `--time-range` 对当前页后置筛选                                       |
| ``+cycle-detail``（`lark-okr-cycle-detail.md`）           | 获取特定 OKR 中所有目标和关键结果的内容                                                                       |
| ``+create``（`lark-okr-create.md`）                       | 创建单个 Objective（可带备注），或向已有 Objective 新增 KR                                                    |
| ``+progress-list``（`lark-okr-progress-list.md`）         | 分页获取目标或关键结果的进展记录列表                                                                          |
| ``+progress-get``（`lark-okr-progress-get.md`）           | 根据 ID 获取单条 OKR 进展记录                                                                                 |
| ``+progress-create``（`lark-okr-progress-create.md`）     | 为目标或关键结果创建进展记录                                                                                  |
| ``+progress-update``（`lark-okr-progress-update.md`）     | 更新指定 ID 的进展记录内容                                                                                    |
| ``+progress-delete``（`lark-okr-progress-delete.md`）     | 删除指定 ID 的进展记录（不可恢复）                                                                            |
| ``+upload-image``（`lark-okr-image-upload.md`）           | 上传图片用于 OKR 进展记录的富文本内容                                                                         |
| ``+batch-create``（`lark-okr-batch-create.md`）           | 批量创建 Objective（可带备注）和 KR                                                                           |
| ``+reorder``（`lark-okr-reorder.md`）                     | 调整 Objective 或 KR 的顺位                                                                                   |
| ``+weight``（`lark-okr-weight.md`）                       | 调整 Objective 或 KR 的权重                                                                                   |
| ``+indicator-update``（`lark-okr-indicator-update.md`）   | 更新 Objective 或 KR 的当前进度指标。更复杂的量化指标操作见 `量化指标管理`（`lark-okr-indicators.md`） |
| ``+patch``（`lark-okr-patch.md`）                         | 部分更新 Objective 或 KR（content、notes、score、deadline）                                                   |
| ``+comment-detail``（`lark-okr-comment-detail.md`）       | 获取周期下 Cycle/Objective/KeyResult/Progress 的全部评论                                                      |
| ``+comment-list``（`lark-okr-comment-list.md`）           | 分页获取单个 OKR 实体下的评论                                                                                 |
| ``+comment-get``（`lark-okr-comment-get.md`）             | 获取单条评论详情                                                                                              |
| ``+comment-create``（`lark-okr-comment-create.md`）       | 创建新评论或回复已有评论(仅支持 --as user)                                                                    |
| ``+comment-patch``（`lark-okr-comment-patch.md`）         | 修改评论内容(仅支持 --as user)                                                                                |
| ``+comment-delete``（`lark-okr-comment-delete.md`）       | 永久删除单条评论(仅支持 --as user)                                                                            |
| ``+comment-solve``（`lark-okr-comment-solve-reopen.md`）  | 解决评论或划词评论串(仅支持 --as user)                                                                        |
| ``+comment-reopen``（`lark-okr-comment-solve-reopen.md`） | 重新打开评论或划词评论串(仅支持 --as user)                                                                    |

### 创建场景选择

- **单条创建优先用 ``+create``（`lark-okr-create.md`）**：适合创建一个 Objective，或给已有 Objective 增加一个 KR。
- **批量创建用 ``+batch-create``（`lark-okr-batch-create.md`）**：适合一次创建多个 Objective，并可同时附带多个 KR。
- 如果你只需要修改已有 Objective / KR 的内容、备注、分数或截止时间，使用 ``+patch``（`lark-okr-patch.md`）。

## 格式说明

- ``OKR 业务实体``（`lark-okr-entities.md`） 获取 OKR 实体结构，定义和关系，帮助你更好的使用 OKR 功能
- ``ContentBlock 富文本格式``（`lark-okr-contentblock.md`） — Objective/KeyResult/Progress 中 Content/Note
- **强烈建议** 在操作 OKR 前，阅读``OKR 业务实体``（`lark-okr-entities.md`）以了解基础概念

## API Resources

### alignments

- `delete` — 删除对齐关系
- `get` — 获取对齐关系

### categories

- `list` — 批量获取分类

### cycles

- `list` — 批量获取用户周期

### cycle.objectives

- `list` — 批量获取用户周期下的目标

### indicators

- `patch` — 更新量化指标

### key_results

- `delete` — 删除关键结果
- `get` — 获取关键结果
- `patch` — 更新关键结果

### key_result.indicators

- `list` — 获取关键结果的量化指标

### objectives

- `delete` — 删除目标
- `get` — 获取目标
- `key_results_position` — 更新全部关键结果的位置
    - 请求中必须携带对应周期下全部关键结果的 ID，否则会参数校验失败。以传入的关键结果ID顺序重新排列关键结果。
- `key_results_weight` — 更新全部关键结果的权重
    - 类似 `objectives_weight`, 请求中必须同时修改对应目标下全部关键结果的权重，且所有权重值的和必须等于 1 ，否则会参数校验失败。
- `patch` — 更新目标

### objective.alignments

- `create` — 创建对齐关系
    - 对齐不允许对齐自己的目标，且发起对齐的目标和被对齐的目标所在周期时间上必须有重叠，否则会参数校验失败。
- `list` — 批量获取目标下的对齐关系

### objective.indicators

- `list` — 获取目标的量化指标

### objective.key_results

- `list` — 批量获取目标下的关键结果

## 不在本 skill 范围

- 待办任务管理 → 使用 [`lark-task`](task-and-okr.md)
- 日程安排 → 使用 [`lark-calendar`](calendar-and-meeting.md)
- 绩效评估 → 使用 [`lark-openapi-explorer`](openapi-explorer.md) 查找原生接口

### 源文件 `references/lark-okr-alignments.md`

# OKR 对齐关系管理

## 对齐关系说明

每个对齐关系有唯一的 `alignment_id`，用于删除操作。

## 一、查询对齐关系

### 命令

```bash
lark-cli okr objective.alignments list --objective-id "<目标ID>" [flags]
```

### 常用示例

```bash
# 获取目标的所有对齐关系（同时包含对齐和被对齐）
lark-cli okr objective.alignments list \
  --objective-id "<ID>"

# 只查询该目标主动对齐他人的关系
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr objective.alignments list \
  --objective-id "<ID>" \
  --align-type "aligning"
lark-cli okr objective.alignments list \
  --objective-id "<ID>" \
  --align-type "aligned"
lark-cli okr objective.alignments list \
  --objective-id "<ID>" \
  --page-all
```

### 参数

| 参数                   | 必填 | 默认值            | 说明                                                                 |
|----------------------|----|----------------|--------------------------------------------------------------------|
| `--objective-id`     | 是  | —              | 目标 ID                                                              |
| `--align-type`       | 否  | —              | 对齐类型：`aligning`（该目标对齐他人）\| `aligned`（他人对齐该目标）。留空返回全部。 |
| `--user-id-type`     | 否  | `open_id`      | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                    |
| `--page-size`        | 否  | `10`           | 分页大小，最大 100                                                    |
| `--page-all`         | 否  | —              | 自动分页获取全部数据                                                    |

### 返回字段说明

- `items[].id`：对齐关系 ID（删除时需要）
- `items[].from_entity_id`：发起对齐的目标 ID
- `items[].to_entity_id`：被对齐的目标 ID
- `items[].from_owner` / `to_owner`：双方所有者信息

## 二、创建对齐关系

### 命令

```bash
lark-cli okr objective.alignments create --objective-id "<发起对齐的目标ID>" --data '<JSON>'
```

### 常用示例

```bash
# 创建对齐关系：目标 <ID> 对齐到目标 <ID>
lark-cli okr objective.alignments create \
  --objective-id "<ID>" \
  --data '{"to_entity_id":"<ID>","to_entity_type":2}'

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr objective.alignments create \
  --objective-id "<ID>" \
  --data @alignment.json
```

### 参数

| 参数               | 必填 | 说明                                                                 |
|------------------|----|--------------------------------------------------------------------|
| `--objective-id` | 是  | 发起对齐的目标 ID（"我"的目标）                                          |
| `--data`         | 是  | JSON 请求体，格式见下方。支持 `@文件路径` 从文件读取。                           |

### 请求体格式

```json
{
  "to_entity_id": "<ID>",  // 被对齐的目标 ID
  "to_entity_type": 2                     // 固定值 2，表示目标类型
}
```

### 对齐规则

- **禁止自对齐**：不能自己对齐自己
- **周期时间重叠**：两个目标所在周期的时间范围必须有重叠
- **权限要求**：需要对发起对齐的目标有编辑权限

### 返回

成功后返回 `alignment_id`，保存好以便后续删除。

## 三、删除对齐关系

### 命令

```bash
lark-cli okr alignments delete --alignment-id "<对齐关系ID>"
```

### 常用示例

```bash
# 删除指定的对齐关系
lark-cli okr alignments delete \
  --alignment-id "<ID>"
```

### 参数

| 参数               | 必填 | 说明                                   |
|------------------|----|--------------------------------------|
| `--alignment-id` | 是  | 对齐关系 ID（从 list 或 create 返回） |

### 注意事项

- 需要对关联的目标有编辑权限

## 完整工作流示例

### 场景：将目标 A 对齐到目标 B

   ```bash
   lark-cli okr objective.alignments list \
     --objective-id "目标A的ID" \
     --align-type "aligning"
   ```

   ```bash
   lark-cli okr objective.alignments create \
     --objective-id "目标A的ID" \
     --data '{"to_entity_id":"目标B的ID","to_entity_type":2}'
   ```

   ```bash
   lark-cli okr objective.alignments list \
     --objective-id "目标A的ID" \
     --align-type "aligning"
   ```

   ```bash
   lark-cli okr alignments delete \
     --alignment-id "从步骤1返回的alignment_id"
   ```

## 参考

### 源文件 `references/lark-okr-batch-create.md`

# okr +batch-create

## 推荐命令

```bash
# 批量创建 2 个 Objective，各带 2 个 KR。
lark-cli okr +batch-create \
  --cycle-id <ID> \
  --input '[{"text":"提升产品用户体验","mention":["ou_xxxxxxxx"],"notes":"重点关注核心路径体验","krs":[{"text":"页面加载速度提升 50%","mention":["ou_yyyyyyyy"]},{"text":"用户满意度达到 4.8 分"}]},{"text":"拓展新市场份额","krs":[{"text":"新增 10 个城市覆盖"},{"text":"市场份额提升至 25%"}]}]'

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +batch-create \
  --cycle-id <ID> \
  --input @okr_batch.json
lark-cli okr +batch-create \
  --cycle-id <ID> \
  --input @okr_batch.json \
  --dry-run
```
- mention 是可选参数，不需要使用“@”提及其他用户时不传入。
  - 传入的 mention 参数会以 @对应用户的形式，添加在文本后。
- Objective 的 notes / notes_mention 是可选参数，用于创建目标备注；KR 不支持备注。
- Objective 的 category_id 是可选参数；也可以通过 `--category-id` 给所有未显式设置分类的 Objective 指定默认分类。

## 参数

| 参数               | 必填 | 默认值       | 说明                                                         |
|------------------|----|-----------|------------------------------------------------------------|
| `--cycle-id`     | 是  | —         | OKR 周期 ID（int64 类型）                                        |
| `--input`        | 是  | —         | JSON 数组格式的 Objective 列表。支持 `@文件路径` 从文件读取或 `-` 从 stdin 读取。 |
| `--category-id`  | 否  | —         | 默认 Objective 分类 ID。仅用于 input 中未设置 `category_id` 的 Objective。通常不需要传入，见下方“分类提示”。 |
| `--user-id-type` | 否  | `open_id` | mention 中使用的用户 ID 类型：`open_id` \| `union_id` \| `user_id`  |
| `--dry-run`      | 否  | —         | 预览 API 调用而不实际执行                                            |
| `--format`       | 否  | `json`    | 输出格式                                                       |

> **分类提示**：当用户明确要求设置 Objective 分类，或创建 Objective 返回 `invalid parameters` 且怀疑租户强制开启分类时，可以配置 category-id 字段进行创建。先运行 `lark-cli okr categories list --as user` 查看可用分类，然后选择一个语义合适且 `enabled=true` 的分类 ID 作为 `category-id`。分类创建后可以再调整；不必因为分类选择停下等待用户确认。

## 输入格式

```json
[
  {
    "text": "Objective 内容",
    "mention": ["ou_xxxxxxxx", "ou_yyyyyyyy"],
    "notes": "Objective 备注",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    "notes_mention": ["ou_xxxxxxxx"],
    "category_id": "<ID>",
        "mention": ["ou_zzzzzzzz"]
  }
]
```

- `text`：Objective 或 KR 内容，必填。
- `mention`：追加到内容后的用户 mention，可选。
- `notes`：Objective 备注文本，可选，仅 Objective 支持。
- `notes_mention`：追加到 Objective 备注后的用户 mention，可选，仅在 `notes` 存在时有意义。
- `category_id`：Objective 分类 ID，可选；会覆盖命令级 `--category-id`。
- `krs`：当前 Objective 下要创建的 KR 列表，可选。

## 工作流程

1. 使用 `+cycle-list` 获取可用的 OKR 周期 ID
2. 构造 `--input` JSON 数组，包含要创建的 Objective 和 KR
3. 执行 `lark-cli okr +batch-create --cycle-id <id> --input '...'`

## 输出

```json
{
  "ok": true,
  "data": {
    "created": [
      {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
        "objective_id": "<ID>",
        "objective_id": "<ID>",
  }
}
```

## 参考

### 源文件 `references/lark-okr-comment-create.md`

# okr +comment-create

## 推荐命令

```bash
# 在周期下创建实体级评论。
lark-cli okr +comment-create --target-type cycle --target-id <ID> --content '{"text":"进展不错"}'

# 在 Objective 正文中创建指定文本的划词评论。
lark-cli okr +comment-create --target-type objective --target-id <ID> --content '{"text":"请补充数据"}' --selected-text '提升核心接口稳定性'
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +comment-create --target-type objective --target-id <ID> --content '{"text":"请补充数据"}' --select-all
lark-cli okr +comment-create --target-type key_result --target-id <ID> --content '{"text":"已回复"}' --ref-comment-id <ID>
# 使用 richtext 文件作为评论正文。
lark-cli okr +comment-create --target-type progress --target-id <ID> --style richtext --content '@comment.json'
```

```bash
# 写入前预览创建评论的 URL、参数和请求体。
lark-cli okr +comment-create --target-type progress --target-id <ID> --content '{"text":"进展不错"}' --dry-run
```

## 常用表述

- 划词评论: 指 Objective/KeyResult 下的划词评论。需要注意，Objective/KeyResult 下不能创建实体级评论（必须携带 selected-text 或 select-all）。若用户没有特别指定需评论的段落，使用 --select-all

## 参数

| 参数             | 必填 | 默认值  | 说明                                                                                                          |
|------------------|------|---------|---------------------------------------------------------------------------------------------------------------|
| --target-type    | 是   | —       | cycle、progress、objective 或 key_result。                                                                    |
| --target-id      | 是   | —       | 评论对象 ID，int64 正整数。                                                                                   |
| --content        | 是   | —       | 评论正文；输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON），支持 @文件路径。 |
| --selected-text  | 否   | —       | Objective/KeyResult 新建划词时的完整纯文本。                                                                  |
| --select-all     | 否   | false   | Objective/KeyResult 划词时选择全文。                                                                          |
| --ref-comment-id | 否   | —       | 回复 Progress/Cycle 评论，或将 Objective/KeyResult 评论挂入已有划词串。                                       |
| --style          | 否   | simple  | 输入/输出风格：simple 或 richtext。                                                                           |
| --user-id-type   | 否   | open_id | open_id、union_id、user_id 或 user_key。                                                                      |
| --dry-run        | 否   | —       | 预览 API 调用而不实际执行。                                                                                   |
| --format         | 否   | json    | 输出格式。                                                                                                    |

## 评论场景参数组合

| 场景                           | target-type             | 必须传                                                        | 不能传                                                |
|--------------------------------|-------------------------|---------------------------------------------------------------|-------------------------------------------------------|
| 创建周期/进展实体级评论        | cycle 或 progress       | `--content`                                                   | `--selected-text`、`--select-all`、`--ref-comment-id` |
| 回复周期/进展已有评论          | cycle 或 progress       | `--content`、`--ref-comment-id`                               | `--selected-text`、`--select-all`                     |
| 创建 Objective/KR 划词评论     | objective 或 key_result | `--content`，并在 `--selected-text` / `--select-all` 中二选一 | `--ref-comment-id`                                    |
| 追加到 Objective/KR 划词评论串 | objective 或 key_result | `--content`、`--ref-comment-id`                               | `--selected-text`、`--select-all`                     |

## 工作流程

1. 确定评论 target：使用 `+cycle-detail`（`lark-okr-cycle-detail.md`） 获取 Objective/KeyResult ID，使用 `+progress-list`（`lark-okr-progress-list.md`） 获取 Progress ID；已有评论串时使用 `+comment-list`（`lark-okr-comment-list.md`） 或 `+comment-get`（`lark-okr-comment-get.md`） 获取 comment-id。
   - objective/key_result：在 selected-text、select-all、ref-comment-id 中选择且只能选择一个；selected-text 和 select-all 互斥，二者也都和 ref-comment-id 互斥。
3. 准备 content：content 是业务必填，通常建议使用 simple 格式，需要精确控制 @用户的位置时，可以使用 richtext 格式，参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）
4. 执行命令；真实写入前可以先使用 --dry-run 检查 URL、query 和 body。

## 输出

```json
{
  "comment_id": "<ID>",
  "selection_id": "<ID>"
}
```

- comment_id 是新评论 ID。
- selection_id 只在创建划词评论时返回，用于识别评论串。
- 创建接口不直接返回完整 Comment；需要详情时使用 `+comment-get`（`lark-okr-comment-get.md`）。

## 注意事项

- Objective/KeyResult 的 ref-comment-id 只用于定位已有划词串，不会在新评论的 ref_comment_id 字段建立引用关系。
- `--ref-comment-id` 必须传评论实体自身的 `id`，不能传 `selection.id`。`selection.id` 只用于识别同一个划词评论串；如果要回复某个划词串，应先从 +comment-list 或 +comment-detail 中找到该串内任意一条 Comment 的 `id`，再将这个 `id` 传给 `--ref-comment-id`。
- 评论的 content 不支持 docs/images 字段，建议使用 simple 格式填写

## 参考

- `okr +comment-list`（`lark-okr-comment-list.md`） — 查询已有评论和 selection.id
- `okr +comment-get`（`lark-okr-comment-get.md`） — 获取评论详情
- `okr +comment-solve / +comment-reopen`（`lark-okr-comment-solve-reopen.md`） — 管理评论状态

### 源文件 `references/lark-okr-comment-delete.md`

# okr +comment-delete

## 功能简介

删除一条特定评论。本 shortcut 为高风险接口，删除的评论不可找回，如果只是暂时结束讨论，可使用 +comment-solve。只支持 user 身份。

## 推荐命令
```bash
# 预览删除请求，不实际执行永久删除。
lark-cli okr +comment-delete --comment-id <ID> --dry-run
# 确认删除目标后，执行不可恢复的删除操作。
lark-cli okr +comment-delete --comment-id <ID> --yes
```

## 参数

| 参数         | 必填         | 默认值 | 说明                                                        |
|--------------|--------------|--------|-------------------------------------------------------------|
| --comment-id | 是           | —      | 要删除的评论 ID，int64 正整数。建议先由 +comment-get 核对。 |
| --yes        | 真实执行时是 | —      | 确认 high-risk-write 操作。--dry-run 时不需要。             |
| --dry-run    | 否           | —      | 预览 API 调用而不实际执行。                                 |
| --format     | 否           | json   | 输出格式。                                                  |

## 工作流程

1. 使用 `+comment-list`（`lark-okr-comment-list.md`）、`+comment-detail`（`lark-okr-comment-detail.md`） 或 `+comment-get`（`lark-okr-comment-get.md`） 定位并确认 comment-id。
2. 判断是否真的需要删除：解决评论使用 `+comment-solve`（`lark-okr-comment-solve-reopen.md`），删除只用于永久移除内容。
3. 先执行带 --dry-run 的命令检查 URL 和 comment-id。
4. 向用户明确说明删除不可恢复；得到确认后，在原始命令末尾追加 --yes 执行。
5. 根据 deleted=true 和返回的 comment_id 确认结果。

## 输出

```json
{
  "deleted": true,
  "comment_id": "<ID>"
}
```

## 注意事项

- 删除后不能使用 +comment-reopen 恢复；暂时关闭讨论应使用 +comment-solve。
- 该命令不需要 style，因为接口没有返回 Comment 正文。

## 参考

- `okr +comment-get`（`lark-okr-comment-get.md`） — 删除前核对评论
- `okr +comment-solve / +comment-reopen`（`lark-okr-comment-solve-reopen.md`） — 暂时解决和恢复评论

### 源文件 `references/lark-okr-comment-detail.md`

# okr +comment-detail

## 推荐命令

```bash
# 获取指定周期下所有 Cycle、Objective、KeyResult 和 Progress 的评论。
lark-cli okr +comment-detail --cycle-id <ID>

# 获取原始 ContentBlock 格式的评论正文。
lark-cli okr +comment-detail --cycle-id <ID> --style richtext
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 预览聚合查询的 API 调用，不实际执行。
lark-cli okr +comment-detail --cycle-id <ID> --dry-run
```

## 参数

| 参数       | 必填 | 默认值 | 说明                                                                                       |
|------------|------|--------|--------------------------------------------------------------------------------------------|
| --cycle-id | 是   | —      | OKR 周期 ID，int64 正整数，可从 +cycle-list 获取。                                         |
| --style    | 否   | simple | simple 返回半纯文本格式，不涉及字体/颜色等信息时推荐使用；richtext 返回原始 ContentBlock。 |
| --dry-run  | 否   | —      | 预览聚合查询而不实际执行。                                                                 |
| --format   | 否   | json   | 输出格式。                                                                                 |

## 工作流程

1. 使用 +cycle-list 获取周期 ID；如果用户已经提供周期 ID，直接使用。
2. 执行 +comment-detail --cycle-id "..."。shortcut 会依次获取周期下的 Objective、每个 Objective 下的 KeyResult、每个 Objective/KeyResult 下的 Progress，以及四类对象的评论。
3. 评论接口自动处理分页；对象读取和评论读取使用有界并发。任一底层请求失败时整体返回错误，不返回静默不完整结果。

## 输出

```json
{
  "cycle_id": "<ID>",
  "comments": {
    "<ID>": `
      [
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
          "target": {"target_type": "objective", "target_id": "<ID>"},
          "commentator_id": "ou_xxx",
  "style": "simple"
}
```

- comments 第一层 key 是 target_id；value 是评论串数组；每个评论串是评论数组。
- 评论时间戳会转换为可读日期时间；selection、状态和引用字段会保留。
- `comments` 会为周期遍历到的每个 target 保留一个 target_id key；即使该对象没有评论，对应 value 也会是空的评论串数组。

## 注意事项

- +comment-detail 不接受 department-id-type，该接口参数由 shortcut 忽略。

## 参考

- [okr +cycle-detail`（`lark-okr-cycle-detail.md`） — 获取周期下的 Objective 和 KeyResult
- `okr +progress-list`（`lark-okr-progress-list.md`） — 获取 Objective 或 KeyResult 下的 Progress

### 源文件 `references/lark-okr-comment-get.md`

# okr +comment-get

## 推荐命令

```bash
# 获取一条评论的简化正文和元数据。
lark-cli okr +comment-get --comment-id <ID>

# 获取原始 ContentBlock 格式的评论正文。
lark-cli okr +comment-get --comment-id <ID> --style richtext
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 预览获取评论的 API 调用，不实际执行。
lark-cli okr +comment-get --comment-id <ID> --dry-run
```

## 参数

| 参数           | 必填 | 默认值  | 说明                                                                                   |
|----------------|------|---------|----------------------------------------------------------------------------------------|
| --comment-id   | 是   | —       | 评论 ID，int64 正整数。                                                                |
| --user-id-type | 否   | open_id | open_id、union_id、user_id 或 user_key。                                               |
| --style        | 否   | simple  | simple 返回半纯文本格式，不涉及字体/颜色等信息时推荐使用；richtext 返回 ContentBlock。 |
| --dry-run      | 否   | —       | 预览 API 调用而不实际执行。                                                            |
| --format       | 否   | json    | 输出格式。                                                                             |

## 工作流程

1. 如果只有目标 ID，先用 `+comment-list`（`lark-okr-comment-list.md`） 或 `+comment-detail`（`lark-okr-comment-detail.md`） 定位 comment-id。
2. 执行 +comment-get --comment-id "..."。
3. 根据后续操作检查 selection、status 和 ref_comment_id：selection.id 表示划词评论，status 为 solved 表示已解决，ref_comment_id 表示引用关系。

## 输出

```json
{
  "comment": {
    "id": "<ID>",
    "target": {"target_type": "progress", "target_id": "<ID>"},
    "commentator_id": "ou_xxx",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    "ref_comment_id": "<ID>"
  "style": "simple"
}
```

selection、solver_id、solved_time 和 ref_comment_id 按接口是否返回保留。

## 注意事项

- 解决或重新打开请使用 `+comment-solve / +comment-reopen`（`lark-okr-comment-solve-reopen.md`）。

## 参考

- `OKR 实体定义`（`lark-okr-entities.md`） — Comment 字段与评论串规则
- `okr +comment-list`（`lark-okr-comment-list.md`） — 查询目标下的评论

### 源文件 `references/lark-okr-comment-list.md`

# okr +comment-list

分页获取单个 Cycle、Objective、KeyResult 或 Progress 下的评论。查询整个周期下所有评论时可使用 `+comment-detail`（`lark-okr-comment-detail.md`）。

## 推荐命令

```bash
# 获取 Objective 下的第一页评论。
lark-cli okr +comment-list --target-type objective --target-id <ID>

# 使用上一页 token 获取 Progress 下的下一页评论。
lark-cli okr +comment-list --target-type progress --target-id <ID> --page-size 100 --page-token "<ID>"
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 以 richtext 输出 KeyResult 评论，但是仅预览请求，不实际获取。
lark-cli okr +comment-list --target-type key_result --target-id <ID> --style richtext --dry-run
```

## 参数

| 参数           | 必填 | 默认值  | 说明                                                                                   |
|----------------|------|---------|----------------------------------------------------------------------------------------|
| --target-type  | 是   | —       | cycle、objective、key_result 或 progress。                                             |
| --target-id    | 是   | —       | 评论对象 ID，int64 正整数。                                                            |
| --page-size    | 否   | 100     | 每页数量，范围 1-100。                                                                 |
| --page-token   | 否   | ""      | 上一次响应中的 token；首页不传。                                                       |
| --user-id-type | 否   | open_id | open_id、union_id、user_id 或 user_key。                                               |
| --style        | 否   | simple  | simple 返回半纯文本格式，不涉及字体/颜色等信息时推荐使用；richtext 返回 ContentBlock。 |
| --dry-run      | 否   | —       | 预览 API 调用而不实际执行。                                                            |
| --format       | 否   | json    | 输出格式。                                                                             |

## 工作流程

2. 如果缺少 ID，使用 `+cycle-list`（`lark-okr-cycle-list.md`）、`+cycle-detail`（`lark-okr-cycle-detail.md`） 或 `+progress-list`（`lark-okr-progress-list.md`） 获取。
3. 执行 +comment-list --target-type "..." --target-id "..."。
4. has_more 为 true 且 page_token 非空时，将 page_token 原样作为下一次调用的 --page-token；不要自行解析或修改 token。

## 输出

```json
{
  "comments": `
    [
      {
        "id": "<ID>",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
        "target": {"target_type": "objective", "target_id": "<ID>"},
        "commentator_id": "ou_xxx",
  "page_token": "<ID>",
  "style": "simple"
}
```

## 注意事项

- 只对当前页内的评论进行评论串分组；如果同一评论串跨越分页边界，需结合相邻页自行合并，或使用 +comment-detail 获取整个周期的聚合结果。

## 参考

- [okr +comment-detail`（`lark-okr-comment-detail.md`） — 聚合获取周期评论
- `okr +cycle-detail`（`lark-okr-cycle-detail.md`） — 获取 Objective 和 KeyResult ID
- `okr +progress-list`（`lark-okr-progress-list.md`） — 获取 Progress ID

### 源文件 `references/lark-okr-comment-patch.md`

# okr +comment-patch

`--content` 是业务必填项：OpenAPI schema 中该字段可能表现为可选，但实际修改评论必须提供非空正文。

## 推荐命令

```bash
# 使用 simple 风格修改评论正文。
lark-cli okr +comment-patch --comment-id <ID> --content '{"text":"更新后的评论"}'

# 使用 richtext 文件修改评论正文。
lark-cli okr +comment-patch --comment-id <ID> --style richtext --content '@comment.json'
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 写入前预览修改评论的 API 调用，不实际执行。
lark-cli okr +comment-patch --comment-id <ID> --content '{"text":"预览更新"}' --dry-run
```

## 参数

| 参数           | 必填 | 默认值  | 说明                                                                                                                          |
|----------------|------|---------|-------------------------------------------------------------------------------------------------------------------------------|
| --comment-id   | 是   | —       | 评论 ID，int64 正整数；可从 `+comment-list`（`lark-okr-comment-list.md`） 或 `+comment-detail`（`lark-okr-comment-detail.md`） 获取。 |
| --content      | 是   | —       | 新正文；输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON），支持 @文件路径。                   |
| --style        | 否   | simple  | 输入/输出风格：simple 或 richtext。                                                                                           |
| --user-id-type | 否   | open_id | open_id、union_id、user_id 或 user_key。                                                                                      |
| --dry-run      | 否   | —       | 预览 API 调用而不实际执行。                                                                                                   |
| --format       | 否   | json    | 输出格式。                                                                                                                    |

## 工作流程

1. 使用 `+comment-list`（`lark-okr-comment-list.md`）、`+comment-detail`（`lark-okr-comment-detail.md`） 或 `+comment-get`（`lark-okr-comment-get.md`） 确认 comment-id 和目标评论。
3. 执行 +comment-patch；真实写入前用 --dry-run 检查请求。
4. 如果要解决或重新打开评论，不要使用 patch，改用 `+comment-solve`（`lark-okr-comment-solve-reopen.md`） 或 `+comment-reopen`（`lark-okr-comment-solve-reopen.md`）。

## 输出

```json
{
  "comment": {
    "id": "<ID>",
    "target": {"target_type": "progress", "target_id": "<ID>"},
    "commentator_id": "ou_xxx",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "style": "simple"
}
```

## 注意事项

- patch 不会改变评论的 target、selection、ref_comment_id 或 status。
- simple 输入不支持 docs/images；需要富文本元素时使用 richtext。
- 空正文不允许提交；如需删除评论，请使用 `+comment-delete`（`lark-okr-comment-delete.md`），删除不可恢复。

## 参考

- `OKR 实体定义`（`lark-okr-entities.md`） — Comment 字段与评论串规则
- `okr +comment-get`（`lark-okr-comment-get.md`） — 获取更新前后的评论
- `okr +comment-delete`（`lark-okr-comment-delete.md`） — 永久删除评论

### 源文件 `references/lark-okr-comment-solve-reopen.md`

# okr +comment-solve / +comment-reopen

## 推荐命令

```bash
# 解决实体级评论或整个划词评论串。
lark-cli okr +comment-solve --comment-id <ID>

# 重新打开已解决的实体级评论或划词评论串。
lark-cli okr +comment-reopen --comment-id <ID>
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 预览解决评论的状态变更请求，不实际执行。
lark-cli okr +comment-solve --comment-id <ID> --dry-run
```

## 参数

| 参数           | 必填 | 默认值  | 说明                                                                                  |
|----------------|------|---------|---------------------------------------------------------------------------------------|
| --comment-id   | 是   | —       | 评论 ID，int64 正整数。可从 +comment-list、+comment-detail 或 +comment-get 获取。     |
| --user-id-type | 否   | open_id | open_id、union_id、user_id 或 user_key。                                              |
| --style        | 否   | simple  | affected_comments 的正文风格：simple（SemiPlainContent）或 richtext（ContentBlock）。 |
| --dry-run      | 否   | —       | 预览 API 调用而不实际执行。                                                           |
| --format       | 否   | json    | 输出格式。                                                                            |

## 工作流程

1. 使用 `+comment-list`（`lark-okr-comment-list.md`）、`+comment-detail`（`lark-okr-comment-detail.md`） 或 `+comment-get`（`lark-okr-comment-get.md`） 获取并确认 comment-id。
2. 检查评论是否属于划词串：如果返回有 selection.id，solve/reopen 会影响同一 selection.id 下的全部评论。
3. 根据用户动作选择 +comment-solve 或 +comment-reopen；先用 --dry-run 检查目标接口。

## 输出

```json
{
  "affected_comments": `
    {
      "id": "<ID>",
      "target": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
        "target_id": "<ID>"
      "commentator_id": "ou_xxx",
  "style": "simple"
}
```

- +comment-solve 成功后 affected_comments 的 status 通常为 solved；+comment-reopen 成功后通常为 open。
- simple 风格返回 SemiPlainContent；richtext 风格返回 ContentBlock。

## 注意事项

- 划词评论按评论串解决/重开，但 [+comment-delete`（`lark-okr-comment-delete.md`） 仍然只删除单条评论。
- 解决不是删除，之后可以用 +comment-reopen 恢复；删除后不可恢复。

## 参考

- `okr +comment-get`（`lark-okr-comment-get.md`） — 获取状态和 selection.id
- `okr +comment-delete`（`lark-okr-comment-delete.md`） — 永久删除单条评论

### 源文件 `references/lark-okr-contentblock.md`

# OKR ContentBlock 富文本格式

## 两种输入输出风格

OKR shortcuts 支持 `--style` 标志控制 content/notes 字段的输入输出格式：

| `--style` 值  | 说明                                                                 | 适用场景                     |
|--------------|--------------------------------------------------------------------|--------------------------|
| `simple`（默认） | 半纯文本格式 `SemiPlainContent`，简化的 JSON 结构，仅包含 text、mention、docs、images | 大多数场景，简单易用               |
| `richtext`   | 原始 `ContentBlock` 富文本格式，完整的块结构和样式信息                                | 需要精确控制@提及用户位置、包含图片/文档链接时 |

**重要**：输入时严格根据 `--style` 值验证格式，不会自动检测。输出时读操作（如 `+cycle-detail`、`+progress-get`）根据 `--style` 返回对应格式。

## ContentBlock 结构概览

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
              "user_id": "ou_xxx"
            "file_token": "file_xxx",
  ]
}
```

## 类型定义

### ContentBlock

| 字段       | 类型                      | 说明      |
|----------|-------------------------|---------|
| `blocks` | `ContentBlockElement[]` | 内容块元素数组 |

### ContentBlockElement

| 字段                   | 类型                 | 说明                                         |
|----------------------|--------------------|--------------------------------------------|
| `block_element_type` | `BlockElementType` | 块类型：`paragraph` \| `gallery`               |
| `paragraph`          | `ContentParagraph` | 段落内容（当 `block_element_type="paragraph"` 时） |
| `gallery`            | `ContentGallery`   | 图库内容（当 `block_element_type="gallery"` 时）   |

### ContentParagraph

| 字段         | 类型                          | 说明          |
|------------|-----------------------------|-------------|
| `style`    | `ContentParagraphStyle`     | 段落样式（列表类型等） |
| `elements` | `ContentParagraphElement[]` | 段落内元素数组     |

### ContentParagraphElement

| 字段                       | 类型                     | 说明                                        |
|--------------------------|------------------------|-------------------------------------------|
| `paragraph_element_type` | `ParagraphElementType` | 元素类型：`textRun` \| `docsLink` \| `mention` |
| `text_run`               | `ContentTextRun`       | 文本内容                                      |
| `docs_link`              | `ContentDocsLink`      | 飞书文档链接                                    |
| `mention`                | `ContentMention`       | 用户提及                                      |

### ContentTextRun

| 字段      | 类型                 | 说明   |
|---------|--------------------|------|
| `text`  | `string`           | 文本内容 |
| `style` | `ContentTextStyle` | 文本样式 |

### ContentTextStyle

| 字段               | 类型             | 说明    |
|------------------|----------------|-------|
| `bold`           | `boolean`      | 是否粗体  |
| `strike_through` | `boolean`      | 是否删除线 |
| `back_color`     | `ContentColor` | 背景颜色  |
| `text_color`     | `ContentColor` | 文字颜色  |
| `link`           | `ContentLink`  | 链接    |

### ContentColor

| 字段      | 类型        | 说明           |
|---------|-----------|--------------|
| `red`   | `int32`   | 红色通道 (0-255) |
| `green` | `int32`   | 绿色通道 (0-255) |
| `blue`  | `int32`   | 蓝色通道 (0-255) |
| `alpha` | `float64` | 透明度 (0-1)    |

### ContentParagraphStyle

| 字段     | 类型            | 说明   |
|--------|---------------|------|
| `list` | `ContentList` | 列表样式 |

### ContentList

| 字段             | 类型         | 说明                                                                  |
|----------------|------------|---------------------------------------------------------------------|
| `list_type`    | `ListType` | 列表类型：`bullet` \| `number` \| `checkBox` \| `checkedBox` \| `indent` |
| `indent_level` | `int32`    | 缩进层级                                                                |
| `number`       | `int32`    | 序号（当 `list_type="number"` 时）                                        |

### ContentGallery

由于 OKR 应用中进展页面的布局排版限制，一个 ContentGallery 元素中**仅可放置一个图片元素**，需要插入多张图片时需使用多个 ContentGallery 元素

| 字段       | 类型                   | 说明    |
|----------|----------------------|-------|
| `images` | `ContentImageItem[]` | 图片项数组 |

### ContentImageItem

| 字段           | 类型        | 说明       |
|--------------|-----------|----------|
| `file_token` | `string`  | 文件 token |
| `src`        | `string`  | 图片 URL   |
| `width`      | `float64` | 宽度       |
| `height`     | `float64` | 高度       |

> **如何获取 `file_token`？** 使用 ``+upload-image``（`lark-okr-image-upload.md`） 命令上传本地图片，返回的 `file_token` 可用于构建 `ContentGallery` 图片块。

### ContentDocsLink

| 字段      | 类型       | 说明     |
|---------|----------|--------|
| `url`   | `string` | 链接 URL |
| `title` | `string` | 链接标题   |

### ContentMention

| 字段        | 类型       | 说明    |
|-----------|----------|-------|
| `user_id` | `string` | 用户 ID |

### ContentLink

| 字段    | 类型       | 说明     |
|-------|----------|--------|
| `url` | `string` | 链接 URL |

## SemiPlainContent 半纯文本格式

### 结构

```json
{
  "text": "任务一 @{ou_zhangsan} ，任务二 @{ou_lisi} ",
  "mention": ["ou_zhangsan", "ou_lisi"],
  "docs": [
    {
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

### 类型定义

| 字段        | 类型               | 说明                                                                                                        |
|-----------|------------------|-----------------------------------------------------------------------------------------------------------|
| `text`    | `string`         | 纯文本内容（必填，不能为空）。**输出时**包含 ` @{userID} ` 占位符以保留提及的位置上下文；**输入时** `@{...}` 占位符会被自动 strip 掉，只识别 `mention` 字段内容 |
| `mention` | `string[]`       | 用户 ID 列表（可选），与 text 中的 `@{userID}` 占位符一一对应，输入时按顺序转换为 mention 元素**置于文本末尾**                                 |
| `docs`    | `SemiPlainDoc[]` | 文档列表（仅输出时包含，输入时 simple 风格不支持）                                                                             |
| `images`  | `string[]`       | 图片 URL 列表（仅输出时包含，输入时 simple 风格不支持）                                                                        |

### SemiPlainDoc

| 字段      | 类型       | 说明     |
|---------|----------|--------|
| `title` | `string` | 文档标题   |
| `url`   | `string` | 文档 URL |

### 双向转换说明

- **ContentBlock → SemiPlainContent**（输出时）：提取纯文本、提及用户、文档链接和图片 URL，丢弃格式信息（粗体、列表、颜色等）。**提及的位置信息通过 ` @{userID} ` 占位符保留在 text 中**，同时 userID 也会被收集到 mention 数组中
- **SemiPlainContent → ContentBlock**（输入时）：自动 strip 掉 text 中的 `@{...}` 占位符，然后将 text 和 mention 合并为单个段落，mention 按顺序附加在文本末尾。docs 和 images 在输入时被忽略（simple 风格不支持）

## 使用示例

### 示例 0：--style simple 半纯文本格式

```json
{
  "text": "提升用户满意度",
  "mention": ["ou_123"]
}
```

```bash
lark-cli okr +patch --level objective --style simple --target-id 123 --content '{"text":"提升用户满意度","mention":["ou_123"]}'
```

### 示例 1：简单文本段落（richtext 风格）

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

### 示例 2：带格式的文本段落

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

### 示例 3：带列表的段落

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

### 示例 4：带用户提及和图片（仅进展记录支持）的段落

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
              "user_id": "ou_example_user"
            "file_token": "img_example_token",
  ]
}
```

### 源文件 `references/lark-okr-create.md`

# okr +create

创建单个 OKR 目标（Objective）或关键结果（Key Result）。这是单条写入场景的首选 shortcut；如果需要一次创建多个 Objective 及其 KR，可使用 ``+batch-create``（`lark-okr-batch-create.md`）。

## 推荐命令

```bash
# 在指定周期下创建一个 Objective（默认 simple 风格）
lark-cli okr +create \
  --level objective \
  --cycle-id <ID> \
  --content '{"text":"提升北极星指标","mention":["ou_xxxxxxxx"]}' \
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  --notes '{"text":"重点关注活跃用户和转化漏斗"}'
lark-cli okr +create \
  --level key-result \
  --objective-id <ID> \
  --content '{"text":"季度留存率提升到 45%"}'
lark-cli okr +create \
  --level objective \
  --cycle-id <ID> \
  --style richtext \
  --content '{"blocks":[{"block_element_type":"paragraph","paragraph":{"elements":[{"paragraph_element_type":"textRun","text_run":{"text":"建立跨部门协作机制"}}]}}]}'
lark-cli okr +create \
  --level key-result \
  --objective-id <ID> \
  --content '{"text":"完成 3 次核心流程优化"}' \
  --dry-run
```

## 参数

| 参数               | 必填 | 默认值       | 说明                                                                                                                 |
|------------------|----|-----------|--------------------------------------------------------------------------------------------------------------------|
| `--level`        | 是  | —         | 创建层级：`objective`（创建目标）\| `key-result`（在已有目标下创建 KR）                                                                 |
| `--cycle-id`     | 条件 | —         | OKR 周期 ID（int64 类型）。当 `--level=objective` 时**必填**。                                                                 |
| `--objective-id` | 条件 | —         | Objective ID（int64 类型）。当 `--level=key-result` 时**必填**。                                                             |
| `--style`        | 否  | `simple`  | 内容输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。 |
| `--content`      | 是  | —         | 内容。根据 `--style` 指定格式。支持 `@文件路径` 从文件读取或 `-` 从 stdin 读取。                                                             |
| `--notes`        | 否  | —         | Objective 备注，仅 `--level=objective` 支持。根据 `--style` 指定格式，支持 `@文件路径` 或 `-` 从 stdin 读取。                               |
| `--category-id`  | 否  | —         | Objective 分类 ID，仅 `--level=objective` 支持。通常不需要传入，见下方“分类提示”。                                                        |
| `--user-id-type` | 否  | `open_id` | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`。影响 mention 中用户 ID 的解释方式。                                             |
| `--dry-run`      | 否  | —         | 预览 API 调用而不实际执行。                                                                                                   |
| `--format`       | 否  | `json`    | 输出格式。                                                                                                              |

> **分类提示**：当用户明确要求设置 Objective 分类，或创建 Objective 返回 `invalid parameters` 且怀疑租户强制开启分类时，可以配置 --category-id 参数进行创建。先运行 `lark-cli okr categories list --as user` 查看可用分类，然后选择一个语义合适且 `enabled=true` 的分类 ID 作为 `--category-id`。分类创建后可以再调整；不必因为分类选择停下等待用户确认。

## 输入格式

### `--style simple`（默认）

推荐大多数创建场景使用 `simple` 风格。`--content` 和 `--notes` 都使用 `SemiPlainContent` JSON：

```json
{
  "text": "提升北极星指标",
  "mention": ["ou_xxxxxxxx"]
}
```

- `text` 必填，且不能为空白字符串
- `mention` 可选；如果传入，数组中的每个用户 ID 都不能为空字符串
- `--notes` 仅适用于 Objective；创建 KR 时传 `--notes` 会报错
- 同一条命令只有一个 flag 可以使用 `-` 读取 stdin；如果 `--content -`，`--notes` 请使用内联 JSON 或 `@文件路径`

### `--style richtext`

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  ]
}
```

- `blocks` 至少需要有一个非空段落或图片块
- 不能传空 `blocks`，也不能传只有空段落元素的内容

## 工作流程

1. 如果要创建 Objective，先使用 `+cycle-list` 获取目标周期的 `cycle_id`。
2. 如果要给已有 Objective 新增 KR，先通过 `+cycle-detail` 或其他 OKR 查询命令拿到 `objective_id`。
   - **推荐**：`simple`，适合普通文本和 mention。
   - 需要复杂富文本时：`richtext`。
4. 执行 `lark-cli okr +create ...`。
   - 创建 Objective 时返回新的 `objective_id`
   - 创建 KR 时返回新的 `key_result_id`，并附带父 `objective_id`

## Dry-run 对应接口

- `--level=objective`：
  - `POST /open-apis/okr/v2/cycles/:cycle_id/objectives`
- `--level=key-result`：
  - `POST /open-apis/okr/v2/objectives/:objective_id/key_results`

## 输出

### 创建 Objective 成功

```json
{
  "level": "objective",
  "objective_id": "<ID>"
}
```

### 创建 KR 成功

```json
{
  "level": "key-result",
  "objective_id": "<ID>",
  "key_result_id": "<ID>"
}
```

## 常见错误与处理

- `--level=objective` 但未传 `--cycle-id`
- `--level=key-result` 但未传 `--objective-id`
- `--content` 为空、不是合法 JSON，或内容结构为空
  - 按 `--style` 对应格式修正输入
- 在 `simple` 风格中传了 `docs` 或 `images`
  - 改用 `--style richtext`，或移除这些字段

## 何时用 +create，何时用 +batch-create

| 命令 | 适用场景 |
|------|----------|
| `+create` | 创建单个 Objective，或向已有 Objective 新增单个 KR |
| `+batch-create` | 一次创建多个 Objective，并可同时为每个 Objective 创建多个 KR |

## 参考

- `ContentBlock 格式`（`lark-okr-contentblock.md`） -- content/notes 字段的另一种输入风格，支持完整富文本格式
- `okr +batch-create`（`lark-okr-batch-create.md`） -- 批量创建多个 Objective / KR

### 源文件 `references/lark-okr-cycle-detail.md`

# okr +cycle-detail

## 推荐命令

```bash
# 列出指定周期的目标和关键结果（默认 simple 风格，半纯文本格式，推荐使用，更简洁）
lark-cli okr +cycle-detail --cycle-id <ID>

# 列出指定周期的目标和关键结果（richtext 风格，原始 ContentBlock JSON）
lark-cli okr +cycle-detail --cycle-id <ID> --style richtext
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 预览 API 调用而不实际执行
lark-cli okr +cycle-detail --cycle-id <ID> --dry-run
```

## 参数

| 参数           | 必填 | 默认值      | 说明                                                                                                                          |
|--------------|----|----------|-----------------------------------------------------------------------------------------------------------------------------|
| `--cycle-id` | 是  | —        | OKR 周期 ID（int64 类型）。从 `+cycle-list` 获取。                                                                                     |
| `--style`    | 否  | `simple` | 输出风格：`simple`（半纯文本格式，不涉及字体/颜色等信息时推荐使用） \| `richtext`（原始 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。 |
| `--dry-run`  | 否  | —        | 预览 API 调用而不实际执行。                                                                                                            |
| `--format`   | 否  | `json`   | 输出格式。                                                                                                                       |

## 工作流程

1. 使用 `lark-cli okr +cycle-list` 获取 OKR 周期 ID。
2. 执行 `lark-cli okr +cycle-detail --cycle-id "123456"`。

## 输出

```json
{
  "cycle_id": "<ID>",
  "objectives": [
    {
      "id": "<ID>",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
        "user_id": "ou_xxx"
      "cycle_id": "<ID>",
      "category_id": "cat_456",
            "user_id": "ou_xxx"
          "objective_id": "<ID>",
  "total": 1
}
```

其中，content 和 notes 字段格式由 `--style` 控制：
- `--style simple`（默认）：`SemiPlainContent` 对象，包含 `text`、`mention`、`docs` 字段
- `--style richtext`：JSON 字符串，为 OKR ContentBlock 富文本格式

## 参考

### 源文件 `references/lark-okr-cycle-list.md`

# okr +cycle-list

## 推荐命令

```bash
# 获取用户周期第一页 (默认页大小为 100 按时间倒序排列，一般不用翻页)
lark-cli okr +cycle-list --user-id "ou_xxx"

# 获取下一页
lark-cli okr +cycle-list --user-id "ou_xxx" --page-size 100 --page-token "<ID>"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +cycle-list --user-id "xxx" --user-id-type user_id
lark-cli okr +cycle-list --user-id "ou_xxx" --time-range "2025-01--2025-06"
# 预览 API 调用而不实际执行
lark-cli okr +cycle-list --user-id "ou_xxx" --dry-run
```

## 参数

| 参数               | 必填 | 默认值       | 说明                                                               |
|------------------|----|-----------|------------------------------------------------------------------|
| `--user-id`      | 是  | —         | OKR 所有者的用户 ID                                                    |
| `--user-id-type` | 否  | `open_id` | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                    |
| `--time-range`   | 否  | —         | 后置筛选条件：先按 `--page-size`/`--page-token` 请求一页，再在本地保留与该时间范围重叠的周期。格式：`YYYY-MM--YYYY-MM`（例如 `2025-01--2025-06`）。 |
| `--page-size`    | 否  | `100`     | 每页数量，范围 `1-100`。                                               |
| `--page-token`   | 否  | `""`      | 上一次响应中的 `page_token`，留空表示第一页。                            |
| `--dry-run`      | 否  | —         | 预览 API 调用而不实际执行。                                                 |
| `--format`       | 否  | `json`    | 输出格式。                                                            |

## 工作流程

1. 获取目标用户的 `open_id`（或其他 ID 类型）。如果用户说"我的 OKR 周期"，先通过 `lark-cli contact +get-user` 获取当前用户的
2. 执行 `lark-cli okr +cycle-list --user-id "ou_xxx" --page-size 100`，可选择使用 `--time-range`。
3. 如果响应中 `has_more=true`，继续用返回的 `page_token` 调用下一页。

`--time-range` 是后置筛选条件，不会改变服务端分页窗口。也就是说，命令会先获取指定页，再过滤该页中的周期；如果需要完整时间范围结果，需要按 `has_more`/`page_token` 逐页拉取并合并。

## 输出

```json
{
  "cycles": [
    {
      "id": "<ID>",
      "start_time": "2025-01-01 00:00:00",
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
  "page_token": "<ID>",
  ]
}
```

- `id` 是这个周期的 ID，你通常需要用它在之后使用 `okr +cycle-detail` 获取 OKR 内容详情
- `has_more` 和 `page_token` 用于外部控制翻页；`has_more=true` 时，用 `--page-token` 原样传入本次返回的 `page_token` 获取下一页。
- `start_time` `end_time` 是周期的起止时间，总是从某个月1日开始，直到此月或之后某月的最后一日结束。
- `cycle_status` 为周期状态值，参见下文。
- `current_active_cycles` 是当前生效的周期列表，不过根据用户的周期设置，可能会出现为空的场景。

### 周期状态值

| 值         | 说明       |
|-----------|----------|
| `default` | 默认状态 (0) |
| `normal`  | 生效 (1)   |
| `invalid` | 失效 (2)   |
| `hidden`  | 隐藏 (3)   |

## 参考

### 源文件 `references/lark-okr-entities.md`

# OKR 实体定义

本文档描述飞书 OKR API (`/open-apis/okr/v2`) 中涉及的核心实体及其字段定义。

## 实体关系概览

```
Cycle (用户周期)
  └── Objective (目标)
        ├── KeyResult (关键结果)
        │     └── Indicator (指标)
        │     └── list<Progress> (进展记录列表)
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
Alignment (对齐关系): Objective ↔ Objective
Category (分类): Objective 的分组标签
```

## Owner (所有者)

| 字段           | 类型       | 必填 | 说明                                            |
|--------------|----------|----|-----------------------------------------------|
| `owner_type` | `string` | 是  | 所有者类型，通常为 `"user"`。                           |
| `user_id`    | `string` | 否  | 员工 ID，类型由请求参数 `user_id_type` 决定（默认 `open_id`） |

## Cycle (用户周期)

| 字段                | 类型        | 必填 | 说明                                         |
|-------------------|-----------|----|--------------------------------------------|
| `id`              | `string`  | 是  | 用户周期 ID                                    |
| `create_time`     | `string`  | 是  | 创建时间                                       |
| `update_time`     | `string`  | 是  | 更新时间                                       |
| `tenant_cycle_id` | `string`  | 是  | 租户周期 ID（同一周期在不同用户下有不同的用户周期 ID，但租户周期 ID 相同） |
| `owner`           | `Owner`   | 是  | 所有者                                        |
| `start_time`      | `string`  | 是  | 周期开始时间。总是从某月1日开始                           |
| `end_time`        | `string`  | 是  | 周期结束时间。到某月最后一日结束                           |
| `cycle_status`    | `integer` | 否  | 周期状态，见下表                                   |
| `score`           | `number`  | 否  | 周期分数，范围 [0, 1]，支持一位小数                      |

### 常用术语

  注意：时间重叠是判断当前周期的首要且必须的硬性条件，绝对不能仅仅根据 cycle_status == 1 去判断。
- **所有者**: 绝大多数所有者都是用户，少部分租户启用了“团队OKR”功能，所有者可能是部门。用户身份下，只能编辑所有者为当前用户的

### 周期状态 (cycle_status)

| 值 | 常量名       | 说明          |
|---|-----------|-------------|
| 0 | `default` | 默认状态        |
| 1 | `normal`  | 生效中         |
| 2 | `invalid` | 已失效（通常仍可填写） |
| 3 | `hidden`  | 已隐藏（不可见）    |

> **SHORTCUT：** `okr +cycle-list` `lark-okr-cycle-list.md` 获取用户的周期列表，可按时间筛选

## Objective (目标)

| 字段            | 类型             | 必填 | 说明                                                      |
|---------------|----------------|----|---------------------------------------------------------|
| `id`          | `string`       | 是  | 目标 ID                                                   |
| `create_time` | `string`       | 是  | 创建时间，毫秒时间戳，shortcut 会将其解析为日期时间                          |
| `update_time` | `string`       | 是  | 更新时间，毫秒时间戳，shortcut 会将其解析为日期时间                          |
| `owner`       | `Owner`        | 是  | 所有者                                                     |
| `cycle_id`    | `string`       | 是  | 所属用户周期 ID                                               |
| `position`    | `integer`      | 是  | 排序序号，从 1 开始，范围 [1, 100]                                 |
| `content`     | `ContentBlock` | 否  | 目标内容（富文本），见 `ContentBlock 定义`（`lark-okr-contentblock.md`） |
| `score`       | `number`       | 否  | 目标分数，范围 [0, 1]，支持一位小数                                   |
| `notes`       | `ContentBlock` | 否  | 目标备注（富文本），见 `ContentBlock 定义`（`lark-okr-contentblock.md`） |
| `weight`      | `number`       | 否  | 目标权重，范围 [0, 1]，支持三位小数                                   |
| `deadline`    | `string`       | 否  | 截止时间，毫秒时间戳，shortcut 会将其解析为日期时间                          |
| `category_id` | `string`       | 否  | 所属分类 ID                                                 |

> - `okr +cycle-detail` `lark-okr-cycle-detail.md` 获取某个用户周期下的全部目标和关键结果。时间相关的字段会以日期时间格式解析

## KeyResult (关键结果)

| 字段             | 类型             | 必填 | 说明                                                        |
|----------------|----------------|----|-----------------------------------------------------------|
| `id`           | `string`       | 是  | 关键结果 ID                                                   |
| `create_time`  | `string`       | 是  | 创建时间，毫秒时间戳                                                |
| `update_time`  | `string`       | 是  | 修改时间，毫秒时间戳                                                |
| `owner`        | `Owner`        | 是  | 所有者                                                       |
| `objective_id` | `string`       | 是  | 所属目标 ID                                                   |
| `position`     | `integer`      | 是  | 排序序号，从 1 开始，范围 [1, 100]                                   |
| `content`      | `ContentBlock` | 否  | 关键结果内容（富文本），见 `ContentBlock 定义`（`lark-okr-contentblock.md`） |
| `score`        | `number`       | 否  | 关键结果分数，范围 [0, 1]，支持一位小数                                   |
| `weight`       | `number`       | 否  | 权重，范围 [0, 1]，支持三位小数                                       |
| `deadline`     | `string`       | 否  | 截止时间，毫秒时间戳                                                |

## Progress (进展记录)

| 字段              | 类型             | 必填 | 说明                                                      |
|-----------------|----------------|----|---------------------------------------------------------|
| `progress_id`   | `string`       | 是  | 进展记录 ID（int64，正整数）                                      |
| `modify_time`   | `string`       | 是  | 最后修改时间，毫秒时间戳，shortcut 会将其解析为日期时间                        |
| `content`       | `ContentBlock` | 否  | 进展内容（富文本），见 `ContentBlock 定义`（`lark-okr-contentblock.md`） |
| `progress_rate` | `ProgressRate` | 否  | 进度率，包含百分比和状态                                            |

### ProgressRate (进度率)

| 字段        | 类型       | 必填 | 说明                                                                                                                           |
|-----------|----------|----|------------------------------------------------------------------------------------------------------------------------------|
| `percent` | `number` | 否  | 进度百分比，范围 [-99999999999, 99999999999]。百分比的取值通常在 0-100，但允许超过此范围，以表示超额完成或负增长等情况。挂载的目标或关键结果的量化指标不使用百分比单位时，以这个字段更新当前值。系统内最多保留两位小数 |
| `status`  | `string` | 否  | 进度状态，shortcut 返回可读字符串，见下表                                                                                                    |

### 进度状态 (progress_rate.status)

| 值         | 常量名 | 说明    |
|-----------|-----|-------|
| `normal`  | 正常  | 进展正常  |
| `overdue` | 逾期  | 进展逾期  |
| `done`    | 已完成 | 进展已完成 |

### 创建进展记录时的参数

| 字段              | 类型             | 必填 | 说明                                                      |
|-----------------|----------------|----|---------------------------------------------------------|
| `content`       | `ContentBlock` | 是  | 进展内容（富文本），见 `ContentBlock 定义`（`lark-okr-contentblock.md`） |
| `target_id`     | `string`       | 是  | 目标 ID 或关键结果 ID                                          |
| `target_type`   | `integer`      | 是  | 目标类型：`2`=目标（Objective），`3`=关键结果（KeyResult）              |
| `progress_rate` | `ProgressRate` | 否  | 进度率，可设置 `percent` 和 `status`                            |
| `source_title`  | `string`       | 否  | 来源标题，用于在 OKR 界面中显示进展来源                                  |
| `source_url`    | `string`       | 否  | 来源 URL，用于在 OKR 界面中显示进展来源链接                              |

> - `okr +progress-get` `lark-okr-progress-get.md` 获取单条进展记录
> - `okr +progress-create` `lark-okr-progress-create.md` 为目标或关键结果创建进展记录
> - `okr +progress-update` `lark-okr-progress-update.md` 更新进展记录内容
> - `okr +progress-delete` `lark-okr-progress-delete.md` 删除进展记录
> - `okr +progress-list` `lark-okr-progress-list.md` 获取目标/关键结果下的进展记录

## Comment (评论)

- **划词评论**：附着在 Objective 或 KeyResult 的正文选区上，带有 `selection`。同一个 `selection.id`

### Comment 字段

| 字段               | 类型                 | 必填 | 说明                                                                                            |
|------------------|--------------------|----|-----------------------------------------------------------------------------------------------|
| `id`             | `string`           | 是  | 评论 ID，int64 正整数。                                                                              |
| `target`         | `CommentTarget`    | 是  | 评论挂载对象，包含 `target_type` 和 `target_id`。类型为 `cycle`、`progress`、`objective` 或 `key_result`。      |
| `commentator_id` | `string`           | 是  | 评论者 ID，返回 ID 类型由请求参数 `user_id_type` 决定。                                                       |
| `status`         | `string`           | 是  | 评论状态：`open`（打开）或 `solved`（已解决）。                                                               |
| `create_time`    | `string`           | 是  | 创建时间；                                                                                         |
| `update_time`    | `string`           | 是  | 最后更新时间；                                                                                       |
| `content`        | `ContentBlock`     | 否  | 评论正文，见 `ContentBlock 定义`（`lark-okr-contentblock.md`）。                                           |
| `solver_id`      | `string`           | 否  | 解决评论的用户 ID。                                                                                   |
| `solved_time`    | `string`           | 否  | 评论解决时间，毫秒时间戳。                                                                                 |
| `ref_comment_id` | `string`           | 否  | 被引用评论 ID。Progress/Cycle 等实体级评论可用它表示回复关系；Objective/KeyResult 的划词评论创建时可用它定位已有划词串，但新评论本身不建立引用关系。 |
| `selection`      | `CommentSelection` | 否  | 划词信息。实体级评论为空；划词评论包含 selection ID 和可选的选区文本。                                                    |

### CommentTarget (评论目标)

| 字段            | 类型       | 必填 | 说明                                             |
|---------------|----------|----|------------------------------------------------|
| `target_type` | `string` | 是  | `cycle`、`progress`、`objective` 或 `key_result`。 |
| `target_id`   | `string` | 是  | 对应 Cycle、Progress、Objective 或 KeyResult 的 ID。  |

### CommentSelection (划词信息)

| 字段              | 类型       | 必填 | 说明                          |
|-----------------|----------|----|-----------------------------|
| `id`            | `string` | 是  | 划词 ID。同一 `id` 下的评论属于同一个评论串。 |
| `selected_text` | `string` | 否  | 划词锚定的正文文字。                  |

### 评论创建与状态规则

- Cycle/Progress 创建实体级评论时不传 `selected_text`；可以通过 `ref_comment_id` 回复已有评论。
- Objective/KeyResult 创建划词评论时，`selected_text` 与 `ref_comment_id` 二选一：前者新建划词，后者将评论挂入被引用评论所属的已有划词串。shortcut
  另外提供 `--select-all` 替代 `selected_text` 以选中 O/KR 内的全部内容。
- `solve` / `reopen` 的请求参数是单条评论 ID。对实体级评论只影响该评论；对划词评论会影响整条评论串。
- `delete` 永久删除指定评论，不会连带删除同一评论串的其他评论，且删除后不可找回。

> - `okr +comment-detail` `lark-okr-comment-detail.md` 获取周期下全部对象的评论并按评论串整理
> - `okr +comment-list` `lark-okr-comment-list.md` 分页获取单个评论目标下的评论
> - `okr +comment-get` `lark-okr-comment-get.md` 获取单条评论
> - `okr +comment-create` `lark-okr-comment-create.md` 创建评论、回复或挂入已有划词串
> - `okr +comment-patch` `lark-okr-comment-patch.md` 修改评论正文
> - `okr +comment-delete` `lark-okr-comment-delete.md` 永久删除单条评论
> - `okr +comment-solve` `lark-okr-comment-solve-reopen.md` 解决评论/评论串
> - `okr +comment-reopen` `lark-okr-comment-solve-reopen.md` 重新打开评论/评论串

## Indicator (指标)

| 字段                             | 类型              | 必填 | 说明                                 |
|--------------------------------|-----------------|----|------------------------------------|
| `id`                           | `string`        | 是  | 指标 ID                              |
| `create_time`                  | `string`        | 是  | 创建时间，毫秒时间戳                         |
| `update_time`                  | `string`        | 是  | 更新时间，毫秒时间戳                         |
| `owner`                        | `Owner`         | 是  | 所有者                                |
| `entity_type`                  | `integer`       | 是  | 所属实体类型：`2`=目标，`3`=关键结果             |
| `entity_id`                    | `string`        | 是  | 所属实体 ID                            |
| `indicator_status`             | `integer`       | 是  | 指标状态，见下表                           |
| `status_calculate_type`        | `integer`       | 是  | 状态计算方式，见下表                         |
| `start_value`                  | `number`        | 否  | 起始值，范围 [-99999999999, 99999999999] |
| `target_value`                 | `number`        | 否  | 目标值，范围 [-99999999999, 99999999999] |
| `current_value`                | `number`        | 否  | 当前值，范围 [-99999999999, 99999999999] |
| `current_value_calculate_type` | `integer`       | 否  | 当前值计算方式，见下表                        |
| `unit`                         | `IndicatorUnit` | 否  | 指标单位                               |

### 修改指南

- **进度值**: 一般指 `current_value`，单位未提及时通常用百分制计算。

### 指标状态 (indicator_status)

| 值  | 说明  |
|----|-----|
| -1 | 未定义 |
| 0  | 正常  |
| 1  | 有风险 |
| 2  | 已延期 |

### 状态计算方式 (status_calculate_type)

| 值 | 说明              | 适用范围    |
|---|-----------------|---------|
| 0 | 手动更新            | 目标、关键结果 |
| 1 | 基于进度和当前时间自动更新   | 目标、关键结果 |
| 2 | 基于风险最高的关键结果状态更新 | 仅目标     |

### 当前值计算方式 (current_value_calculate_type)

| 值 | 说明            | 适用范围    |
|---|---------------|---------|
| 0 | 手动更新          | 目标、关键结果 |
| 1 | 基于关键结果进度自动更新  | 仅目标     |
| 2 | 基于拆解的关键结果进度更新 | 仅关键结果   |

### IndicatorUnit (指标单位)

| 字段           | 类型        | 必填 | 说明                                                                          |
|--------------|-----------|----|-----------------------------------------------------------------------------|
| `unit_type`  | `integer` | 是  | 单位类型：`0`=公共，`1`=自定义                                                         |
| `unit_value` | `string`  | 是  | 单位值。公共类型可选：`PERCENT`(百分比)、`NONE`(无单位)、`YUAN`(元)、`DOLLAR`(美元)；自定义类型字符长度不超过 5 |

## Alignment (对齐关系)

| 字段                 | 类型        | 必填 | 说明                    |
|--------------------|-----------|----|-----------------------|
| `id`               | `string`  | 是  | 对齐 ID                 |
| `create_time`      | `string`  | 是  | 创建时间，毫秒时间戳            |
| `update_time`      | `string`  | 是  | 更新时间，毫秒时间戳            |
| `from_owner`       | `Owner`   | 是  | 发起对齐的所有者              |
| `to_owner`         | `Owner`   | 是  | 被对齐的所有者               |
| `from_entity_type` | `integer` | 是  | 发起对齐的实体类型，固定为 `2`（目标） |
| `from_entity_id`   | `string`  | 是  | 发起对齐的实体 ID            |
| `to_entity_type`   | `integer` | 是  | 被对齐的实体类型，固定为 `2`（目标）  |
| `to_entity_id`     | `string`  | 是  | 被对齐的实体 ID             |

## Category (分类)

| 字段              | 类型             | 必填 | 说明                                                          |
|-----------------|----------------|----|-------------------------------------------------------------|
| `id`            | `string`       | 是  | 分类 ID                                                       |
| `create_time`   | `string`       | 是  | 创建时间，毫秒时间戳                                                  |
| `update_time`   | `string`       | 是  | 更新时间，毫秒时间戳                                                  |
| `category_type` | `string`       | 是  | 分类类型：`"person"`=个人，`"team"`=团队                              |
| `enabled`       | `boolean`      | 是  | 是否启用                                                        |
| `color`         | `string`       | 是  | 颜色标识：`blue`、`purple`、`wathet`、`turquoise`、`indigo`、`orange` |
| `name`          | `CategoryName` | 是  | 多语言名称                                                       |

### CategoryName (分类名称)

| 字段   | 类型       | 必填 | 说明  |
|------|----------|----|-----|
| `zh` | `string` | 否  | 中文名 |
| `en` | `string` | 否  | 英文名 |
| `ja` | `string` | 否  | 日文名 |

## 通用请求参数

| 参数                   | 位置      | 必填 | 默认值                    | 说明                                               |
|----------------------|---------|----|------------------------|--------------------------------------------------|
| `user_id_type`       | `query` | 否  | `"open_id"`            | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`    |
| `department_id_type` | `query` | 否  | `"open_department_id"` | 部门 ID 类型：`open_department_id` \| `department_id` |
| `page_size`          | `query` | 否  | `10`                   | 分页大小，最大 100                                      |
| `page_token`         | `query` | 否  | `""`                   | 分页键，首页传空串                                        |

## 权限 Scope 说明

| Scope                          | 权限类型 | 说明           |
|--------------------------------|------|--------------|
| `okr:okr.content:readonly`     | 读    | 读取 OKR 内容    |
| `okr:okr.content:writeonly`    | 写    | 写入/删除 OKR 内容 |
| `okr:okr.period:readonly`      | 读    | 读取 OKR 周期    |
| `okr:okr.progress:readonly`    | 读    | 读取进展记录       |
| `okr:okr.progress:writeonly`   | 写    | 创建/更新进展记录    |
| `okr:okr.progress:delete`      | 写    | 删除进展记录       |
| `okr:okr.progress.file:upload` | 写    | 上传进展记录图片附件   |
| `okr:okr.setting:read`         | 读    | 读取 OKR 设置    |

## 参考

- `OKR ContentBlock 富文本格式`（`lark-okr-contentblock.md`） — content/notes 字段的富文本结构定义
- `okr +cycle-list`（`lark-okr-cycle-list.md`） — 列出用户 OKR 周期
- `okr +cycle-detail`（`lark-okr-cycle-detail.md`） — 获取周期下的目标与关键结果
- `okr +progress-get`（`lark-okr-progress-get.md`） — 获取进展记录
- `okr +progress-create`（`lark-okr-progress-create.md`） — 创建进展记录
- `okr +progress-update`（`lark-okr-progress-update.md`） — 更新进展记录
- `okr +progress-delete`（`lark-okr-progress-delete.md`） — 删除进展记录

### 源文件 `references/lark-okr-image-upload.md`

# okr +upload-image

## 推荐命令

```bash
# 上传图片用于目标的进展记录
lark-cli okr +upload-image \
  --file ./progress_screenshot.png \
  --target-id <ID> \
  --target-type objective
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +upload-image \
  --file ./chart.jpg \
  --target-id <ID> \
  --target-type key_result
```

## 参数

| 参数              | 必填 | 默认值 | 说明                                    |
|-----------------|----|-----|---------------------------------------|
| `--file`        | 是  | —   | 本地图片路径。**必须使用相对路径**（如 `./photo.png`）。 |
| `--target-id`   | 是  | —   | 目标 ID 或关键结果 ID（int64 类型，正整数）          |
| `--target-type` | 是  | —   | 目标类型：`objective` \| `key_result`      |
| `--dry-run`     | 否  | —   | 预览 API 调用而不实际执行。                      |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取目标或关键结果的 ID。
3. 执行 `lark-cli okr +upload-image --file ./image.png --target-id "..." --target-type objective`。
4. 获取返回的 `file_token`，用于构建 ContentBlock 中的图片内容。

## 输出

```json
{
  "file_token": "example-file-token",
  "url": "https://example.larksuite.com/download?file_token=example-file-token",
  "file_name": "screenshot.png",
  "size": 102400
}
```

- `file_token` — 用于在 ContentBlock 的 `ContentGallery` 中引用图片
- `url` — 图片的访问 URL
- `file_name` — 上传的文件名
- `size` — 文件大小（字节）

## 在进展记录中使用上传的图片

上传图片后，将返回的 `file_token` 用于构建 ContentBlock 的图库块：

```json
{
  "blocks": [
    {
      "block_element_type": "paragraph",
      "paragraph": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
            "file_token": "example-file-token",
  ]
}
```

```bash
lark-cli okr +progress-create \
  --content @content_with_image.json \
  --target-id <ID> \
  --target-type objective
```

## 安全限制

- `--file` 参数**必须使用相对路径**（如 `./photo.png` 或 `images/photo.png`），不支持绝对路径
- 图片文件必须存在于当前工作目录或其子目录中
- 不支持符号链接指向目录外的文件

## 参考

- `lark-okr-progress-create`（`lark-okr-progress-create.md`） -- 创建进展记录
- `lark-okr-progress-update`（`lark-okr-progress-update.md`） -- 更新进展记录

### 源文件 `references/lark-okr-indicator-update.md`

# okr +indicator-update

> - 目标指标：`lark-cli okr objective.indicators list --objective-id <id>`
> - KR 指标：`lark-cli okr key_result.indicators list --key-result-id <id>`

## 推荐命令

```bash
# 更新 Objective 的指标值
lark-cli okr +indicator-update \
  --level objective \
  --id <ID> \
  --value 75.5
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +indicator-update \
  --level key-result \
  --id <ID> \
  --value 100
```

## 参数

| 参数         | 必填 | 默认值    | 说明                                                                 |
|------------|----|--------|--------------------------------------------------------------------|
| `--level`  | 是  | —      | 操作层级：`objective`（更新目标指标）\| `key-result`（更新 KR 指标） |
| `--id`     | 是  | —      | 目标 ID 或 KR ID（int64 类型）                                       |
| `--value`  | 是  | —      | 新的指标当前值（数字，范围：-99999999999 到 99999999999）              |
| `--dry-run`| 否  | —      | 预览 API 调用而不实际执行                                            |
| `--format` | 否  | `json` | 输出格式                                                             |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取目标 ID 或 KR ID。
2. 如需查看当前指标值，使用 `objective.indicators list` 或 `key_result.indicators list` 查询。
3. 执行 `+indicator-update` 指定层级、ID 和新值。
  使用 +indicator-update 为默认初始进度设置当前值会将该量化指标配置为默认的百分比模式。若用户不希望将指标设置为百分比，请使用原生 API 详细设置，参考 `lark-okr-indicators.md`

## 输出

### JSON 格式

```json
{
  "ok": true,
  "data": {
    "indicator_id": "<ID>",
    "current_value": 75.5,
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
    "target_id": "<ID>"
  }
}
```

### 字段说明

| 字段             | 类型     | 说明                     |
|----------------|--------|------------------------|
| `indicator_id` | string | 被更新的指标 ID            |
| `current_value`| number | 更新后的指标当前值           |
| `level`        | string | 操作层级：`objective` / `key-result` |
| `target_id`    | string | 目标或 KR 的 ID            |

## 注意事项
- 仅更新 `current_value` 字段，`unit`、`start_value`、`target_value` 等其他字段保持不变
  - 若需要这些字段进行修改，使用原生接口 indicators.patch
- 指标的 `current_value_calculate_type` 必须为「手动更新」才能通过此命令修改。

## 参考

- [OKR 指标更新 API](https://open.feishu.cn/api-explorer?from=op_doc_tab&apiName=patch&project=okr&resource=okr.indicator&version=v2)
- `lark-okr-progress-create.md` — 创建进度记录
- `lark-okr-cycle-detail.md` — 查询周期详情获取 ID

### 源文件 `references/lark-okr-indicators.md`

# OKR 量化指标管理

> **快速更新当前值：** 如果只需要更新指标的当前值，推荐使用 shortcut ``okr +indicator-update``（`lark-okr-indicator-update.md`），无需手动查询指标 ID。

## 指标字段说明

| 字段                          | 类型   | 说明                                                                 |
|-----------------------------|------|--------------------------------------------------------------------|
| `id`                        | string | 指标 ID（更新时需要）                                                     |
| `entity_id` / `entity_type` | string/int | 所属实体 ID 和类型（2=目标，3=关键结果）                                   |
| `current_value`             | number | 当前值                                                                 |
| `target_value`              | number | 目标值                                                                 |
| `start_value`               | number | 起始值                                                                 |
| `indicator_status`          | int    | 状态：-1=未定义，0=正常，1=有风险，2=已延期                                   |
| `status_calculate_type`     | int    | 状态计算方式：0=手动更新，1=基于进度和当前时间自动更新，2=基于风险最高的 KR 状态更新       |
| `current_value_calculate_type` | int | 当前值计算方式：0=手动更新，1=基于 KR 进度自动更新（目标），2=基于拆解 KR 进度更新（KR） |
| `unit`                      | object | 单位，包含 `unit_type`（0=公共，1=自定义）和 `unit_value`（如 PERCENT、YUAN 等）       |
| `owner`                     | object | 所有者                                                                 |

## 一、查询目标的量化指标

### 命令

```bash
lark-cli okr objective.indicators list --objective-id "<目标ID>" [flags]
```

### 常用示例

```bash
# 获取目标的量化指标
lark-cli okr objective.indicators list \
  --objective-id <ID>

# 指定用户 ID 类型
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr objective.indicators list \
  --objective-id <ID> \
  --user-id-type "user_id"
```

### 参数

| 参数                   | 必填 | 默认值            | 说明                                                  |
|----------------------|----|----------------|-----------------------------------------------------|
| `--objective-id`     | 是  | —              | 目标 ID                                               |
| `--user-id-type`     | 否  | `open_id`      | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`     |
| `--department-id-type` | 否 | `open_department_id` | 部门 ID 类型：`open_department_id` \| `department_id` |

### 返回

```json
{
   "ok": true,
   "identity": "user",
   "data": {
      "indicator": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
         "entity_id": "<ID>",// 指标挂载的 Objective/KR id
            "user_id": "ou_xxx"
   }
}
```
```json
{
   "ok": true,
   "identity": "user",
   "data": {
      "indicator": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
         "entity_id": "<ID>",
            "user_id": "ou_xxx"
   }
}
```

## 二、查询关键结果的量化指标

### 命令

```bash
lark-cli okr key_result.indicators list --key-result-id "<关键结果ID>" [flags]
```

### 常用示例

```bash
# 获取关键结果的量化指标
lark-cli okr key_result.indicators list \
  --key-result-id "<ID>"
```

### 参数

| 参数                   | 必填 | 默认值            | 说明                                                  |
|----------------------|----|----------------|-----------------------------------------------------|
| `--key-result-id`    | 是  | —              | 关键结果 ID                                            |
| `--user-id-type`     | 否  | `open_id`      | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`     |
| `--department-id-type` | 否 | `open_department_id` | 部门 ID 类型：`open_department_id` \| `department_id` |

### 返回

## 三、更新量化指标

### 命令

```bash
lark-cli okr indicators patch --indicator-id "<指标ID>" --data '<JSON>'
```

### 常用示例

```bash
# 更新指标的当前值（手动更新方式）
lark-cli okr indicators patch \
  --indicator-id "ind-123" \
  --data '{"current_value": 75.5, "current_value_calculate_type": 0}'

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr indicators patch \
  --indicator-id "ind-123" \
  --data '{"indicator_status": 1, "status_calculate_type": 0}'
lark-cli okr indicators patch \
  --indicator-id "ind-456" \
  --data '{
lark-cli okr indicators patch \
  --indicator-id "ind-123" \
  --data @indicator_update.json
```

### 参数

| 参数               | 必填 | 说明                                                                 |
|------------------|----|--------------------------------------------------------------------|
| `--indicator-id` | 是  | 指标 ID（从 list 接口获取）                                             |
| `--data`         | 是  | JSON 请求体，包含要更新的字段。支持 `@文件路径` 从文件读取。                        |
| `--user-id-type` | 否  | 用户 ID 类型                                                           |

### 请求体字段

| 字段                          | 类型   | 适用实体 | 说明                                                                 |
|-----------------------------|------|------|--------------------------------------------------------------------|
| `current_value`             | number | 全部   | 当前值，范围 -99999999999 到 99999999999                                  |
| `current_value_calculate_type` | int  | 全部   | 当前值计算方式：0=手动，1=基于 KR 进度（目标），2=基于拆解 KR 进度（KR）              |
| `indicator_status`          | int    | 全部   | 状态：-1=未定义，0=正常，1=有风险，2=已延期。仅 `status_calculate_type=0` 时可修改      |
| `status_calculate_type`     | int    | 全部   | 状态计算方式：0=手动，1=自动（进度+时间），2=自动（最高风险 KR）。目标支持 0/1/2，KR 支持 0/1 |
| `start_value`               | number | KR    | 起始值。目标不支持修改                                                   |
| `target_value`              | number | KR    | 目标值。目标不支持修改；有承接记录的 KR 不支持修改                                  |
| `unit`                      | object | KR    | 单位。目标不支持修改；有承接记录的 KR 不支持修改                                  |

### 单位 (`unit`) 格式

```json
{
  "unit": {
    "unit_type": 0,              // 0=公共单位，1=自定义单位
    "unit_value": "PERCENT"      // 公共单位枚举：PERCENT、NONE、YUAN、DOLLAR；自定义单位：最长5字符
  }
}
```

### 限制说明

- **目标指标**：不支持修改 `start_value`、`target_value`、`unit`
- **关键结果指标**：有承接记录的 KR 不支持修改 `target_value`、`unit`
- **自动计算的指标**：`current_value_calculate_type != 0` 时，不能手动修改 `current_value`
- **自动状态的指标**：`status_calculate_type != 0` 时，不能手动修改 `indicator_status`

## 完整工作流示例

### 场景：更新关键结果的指标当前值和状态

1. **查询关键结果的指标**（获取 `indicator_id` 和当前配置）
   ```bash
   lark-cli okr key_result.indicators list \
     --key-result-id <ID>
   ```

   - `current_value_calculate_type` 为 0（手动更新）才能修改 `current_value`
   - `status_calculate_type` 为 0（手动更新）才能修改 `indicator_status`

   ```bash
   lark-cli okr indicators patch \
     --indicator-id "ind-123" \
     --data '{"current_value":65.0,"current_value_calculate_type":0,"indicator_status":1,"status_calculate_type":0}'
   ```

   ```bash
   lark-cli okr key_result.indicators list \
     --key-result-id <ID>
   ```

### 场景：修改关键结果指标的目标值和单位

```bash
# 1. 查询获取 indicator_id
lark-cli okr key_result.indicators list --key-result-id <ID>

# 2. 更新目标值和单位
lark-cli okr indicators patch \
  --indicator-id <ID> \
  --data '{"target_value":500,"unit":{"unit_type":0,"unit_value":"YUAN"}}'
```

## 参考

- `okr +indicator-update`（`lark-okr-indicator-update.md`） -- 快捷更新指标当前值（推荐）

### 源文件 `references/lark-okr-patch.md`

# okr +patch

## 推荐命令

```bash
# 更新目标的 content（默认 simple 风格，半纯文本格式）
lark-cli okr +patch \
  --level objective \
  --target-id <ID> \
  --content '{"text":"更新后的目标内容","mention":["ou_123"]}'
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +patch \
  --level key-result \
  --target-id <ID> \
  --score 0.7
lark-cli okr +patch \
  --level objective \
  --target-id <ID> \
  --style richtext \
  --content '{"blocks":[{"block_element_type":"paragraph","paragraph":{"elements":[{"paragraph_element_type":"textRun","text_run":{"text":"更新后的目标内容"}}]}}]}' \
  --notes '{"blocks":[{"block_element_type":"paragraph","paragraph":{"elements":[{"paragraph_element_type":"textRun","text_run":{"text":"更新后的备注"}}]}}]}' \
  --score 0.5 \
  --deadline 1735776000000
lark-cli okr +patch \
  --level objective \
  --target-id <ID> \
  --content '{"text":"测试更新"}' \
  --dry-run
```

## 参数

| 参数             | 必填 | 默认值       | 说明                                                                                                                                   |
|----------------|----|-----------|--------------------------------------------------------------------------------------------------------------------------------------|
| `--level`      | 是  | —         | 更新级别：`objective`（目标） \| `key-result`（关键结果）                                                                                    |
| `--target-id`  | 是  | —         | 目标 ID 或关键结果 ID（int64 类型，正整数）                                                                                                         |
| `--style`      | 否  | `simple`  | 输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`） 了解两种格式。          |
| `--content`    | 否¹ | —         | 内容。根据 `--style` 指定格式。支持 `@文件路径` 从文件读取。                                                                                                |
| `--notes`      | 否¹ | —         | 备注（仅 `--level=objective` 时支持）。根据 `--style` 指定格式。支持 `@文件路径` 从文件读取。                                                                           |
| `--score`      | 否¹ | —         | 分数值，0-1 之间，最多一位小数（如 0.5、1.0）。                                                                                                            |
| `--deadline`   | 否¹ | —         | 截止时间，毫秒级时间戳（如 1735776000000）。                                                                                                      |
| `--user-id-type` | 否  | `open_id` | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                                                                                        |
| `--dry-run`    | 否  | —         | 预览 API 调用而不实际执行。                                                                                                                     |
| `--format`     | 否  | `json`    | 输出格式。                                                                                                                                |

> ¹ 至少需要提供 `--content`、`--notes`、`--score`、`--deadline` 中的一个字段。

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取目标或关键结果的 ID。
2. 确定要更新的字段：
     - **推荐**：使用 `simple` 风格（默认），构造 SemiPlainContent JSON：`{"text":"内容","mention":["ou_xxx"]}`
     - 如需复杂格式：使用 `richtext` 风格，构造 ContentBlock JSON。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。
3. 执行 `lark-cli okr +patch --level objective --target-id "..." --content "..."`。
4. 报告结果：更新的级别、目标 ID、以及哪些字段被更新。

## 输出

```json
{
  "level": "objective",
  "target_id": "<ID>",
  "patched": {
    "content": true,
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

## 注意事项

- **`--notes` 仅适用于目标**：关键结果（key-result）不支持 notes 字段，使用时会报错。
- **score 格式**：必须在 0-1 之间，且最多一位小数（如 0.5 正确，0.51 错误）。
- **严格验证**：输入格式严格根据 `--style` 值验证，不会自动检测。使用 ContentBlock JSON 时必须指定 `--style richtext`。
- **simple 风格输入限制**：simple 风格的输入不支持 `docs` 和 `images` 字段，如需包含文档或图片请使用 `richtext` 风格。

## 关于 1001001 错误

有时，当你涉及修改目标或关键结果的分数时，即使输入的参数完全正确， +patch 也会返回 1001001 错误(invalid parameters)。
这可能是因为在用户的租户设置中停用了目标/关键结果的分数功能，或禁用了目标分数的手动计算。此时可以先去掉 --score 参数再修改，并向用户确认是否启用了对应的功能。

## 参考

### 源文件 `references/lark-okr-progress-create.md`

# okr +progress-create

## 推荐命令

```bash
# 为目标创建进展记录（默认 simple 风格，半纯文本格式）
lark-cli okr +progress-create \
  --content '{"text":"本周完成了核心模块开发","mention":["ou_123"]}' \
  --target-id <ID> \
  --target-type objective
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +progress-create \
  --content '{"blocks":[{"block_element_type":"paragraph","paragraph":{"elements":[{"paragraph_element_type":"textRun","text_run":{"text":"指标已达到 80%"}}]}}]}' \
  --style richtext \
  --target-id <ID> \
  --target-type key_result \
  --progress-percent 80 \
  --progress-status done
lark-cli okr +progress-create \
  --content @progress_content.json \
  --target-id <ID> \
  --target-type objective
```

## 参数

| 参数                   | 必填 | 默认值                   | 说明                                                                                                                                   |
|----------------------|----|-----------------------|--------------------------------------------------------------------------------------------------------------------------------------|
| `--content`          | 是  | —                     | 进展内容。根据 `--style` 指定格式：`simple` 风格为 SemiPlainContent JSON，`richtext` 风格为 ContentBlock JSON。支持 `@文件路径` 从文件读取。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。 |
| `--style`            | 否  | `simple`              | 输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`） 了解两种格式。          |
| `--target-id`        | 是  | —                     | 目标 ID 或关键结果 ID（int64 类型，正整数）                                                                                                         |
| `--target-type`      | 是  | —                     | 目标类型：`objective` \| `key_result`                                                                                                     |
| `--progress-percent` | 否  | —                     | 进度百分比(-99999999999 - 99999999999)。百分比的取值通常在 0-100，但允许超过此范围，以表示超额完成或负增长等情况。挂载的目标或关键结果的量化指标不使用百分比单位时，以这个字段更新当前值。系统内最多保留两位小数            |
| `--progress-status`  | 否  | —                     | 进度状态：`normal`（正常） \| `overdue`（逾期） \| `done`（已完成）。仅在指定 `--progress-percent` 时生效。                                                     |
| `--source-title`     | 否  | `created by lark-cli` | 来源标题，用于在 OKR 界面中显示进展来源                                                                                                               |
| `--source-url`       | 否  | 根据品牌自动生成              | 来源 URL，用于在 OKR 界面中显示进展来源链接，通常可以填写 OKR 编写信息来源的文档链接等。飞书品牌默认为 `https://open.feishu.cn/app`, Lark 品牌默认为 `https://open.larksuite.com/app` |
| `--user-id-type`     | 否  | `open_id`             | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                                                                                        |
| `--dry-run`          | 否  | —                     | 预览 API 调用而不实际执行。                                                                                                                     |
| `--format`           | 否  | `json`                | 输出格式。                                                                                                                                |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取目标或关键结果的 ID。
   - **推荐**：使用 `simple` 风格（默认），构造 SemiPlainContent JSON：`{"text":"内容","mention":["ou_xxx"]}`，mention 中提及的用户会统一连接在文本末尾。
   - 如需复杂格式：使用 `richtext` 风格，构造 ContentBlock JSON。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。若需要插入图片/飞书文档或复杂文本格式，则必须使用 richtext 风格
3. 执行 `lark-cli okr +progress-create --content "..." --target-id "..." --target-type objective`。
4. 报告结果：新创建的进展记录 ID、修改时间等。

## 输出

```json
{
  "progress": {
    "progress_id": "<ID>",
    "modify_time": "2025-01-15 10:30:00",
    "content": "{...}",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

- `content` 字段是 JSON 字符串，为 OKR ContentBlock
- `progress_rate.status` 返回可读字符串：`normal`（正常）、`overdue`（逾期）、`done`（已完成）。

## 参考

### 源文件 `references/lark-okr-progress-delete.md`

# okr +progress-delete

## 推荐命令

```bash
# 删除指定 ID 的进展记录
lark-cli okr +progress-delete --progress-id <ID>

# 预览 API 调用而不实际执行
lark-cli okr +progress-delete --progress-id <ID> --dry-run
```

## 参数

| 参数              | 必填 | 默认值    | 说明                    |
|-----------------|----|--------|-----------------------|
| `--progress-id` | 是  | —      | 进展记录 ID（int64 类型，正整数） |
| `--dry-run`     | 否  | —      | 预览 API 调用而不实际执行。      |
| `--format`      | 否  | `json` | 输出格式。                 |

## 工作流程

1. 使用 `+progress-get` 确认要删除的进展记录 ID 和内容。
2. 执行 `lark-cli okr +progress-delete --progress-id "<ID>"`。
3. 报告结果：已删除的进展记录 ID。

> **注意**：此操作不可恢复，建议在删除前先用 `+progress-get` 确认记录内容。

## 输出

```json
{
  "deleted": true,
  "progress_id": "<ID>"
}
```

## 参考

### 源文件 `references/lark-okr-progress-get.md`

# okr +progress-get

## 推荐命令

```bash
# 获取指定 ID 的进展记录（默认 simple 风格，半纯文本格式）
lark-cli okr +progress-get --progress-id <ID>

# 获取指定 ID 的进展记录（richtext 风格，原始 ContentBlock JSON）
lark-cli okr +progress-get --progress-id <ID> --style richtext
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +progress-get --progress-id <ID> --user-id-type open_id
# 预览 API 调用而不实际执行
lark-cli okr +progress-get --progress-id <ID> --dry-run
```

## 参数

| 参数               | 必填 | 默认值         | 说明                                                                 |
|------------------|----|-------------|--------------------------------------------------------------------|
| `--progress-id`  | 是  | —           | 进展记录 ID（int64 类型，正整数）                                               |
| `--style`        | 否  | `simple`    | 输出风格：`simple`（半纯文本 SemiPlainContent，推荐） \| `richtext`（原始 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。 |
| `--user-id-type` | 否  | `open_id`   | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                           |
| `--dry-run`      | 否  | —           | 预览 API 调用而不实际执行。                                                        |
| `--format`       | 否  | `json`      | 输出格式。                                                                     |

## 工作流程

1. 获取目标进展记录的 ID。可通过 `+cycle-detail` 获取目标和关键结果后，从中获取进展记录 ID。
2. 执行 `lark-cli okr +progress-get --progress-id "<ID>"`。
3. 报告结果：进展记录的 ID、修改时间、进度百分比和内容。

## 输出

返回 JSON，`content` 字段格式由 `--style` 控制：

### `--style simple`（默认）输出示例：

```json
{
  "progress": {
    "progress_id": "<ID>",
    "modify_time": "2025-01-15 10:30:00",
    "content": {
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
      "text": "已完成 80% 的开发工作 @{ou_zhangsan} ",
      "mention": ["ou_zhangsan"],
  "style": "simple"
}
```

### `--style richtext` 输出示例：

```json
{
  "progress": {
    "progress_id": "<ID>",
    "modify_time": "2025-01-15 10:30:00",
    "content": "{\"blocks\":[{\"block_element_type\":\"paragraph\",\"paragraph\":{\"elements\":[{\"paragraph_element_type\":\"textRun\",\"text_run\":{\"text\":\"已完成 80% 的开发工作 \"}},{\"paragraph_element_type\":\"mention\",\"mention\":{\"user_id\":\"ou_zhangsan\"}}]}}]}",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  "style": "richtext"
}
```

- `content` 字段格式由 `--style` 控制：
  - `--style simple`（默认）：`SemiPlainContent` 对象，包含 `text`、`mention`、`docs`、`images` 字段。`text` 中包含 `@{userID}` 占位符用于标识 mention 位置。
  - `--style richtext`：JSON 字符串，为 OKR ContentBlock 富文本格式
- `progress_rate.status` 返回可读字符串：`normal`（正常）、`overdue`（逾期）、`done`（已完成）。

## 参考

### 源文件 `references/lark-okr-progress-list.md`

# okr +progress-list

## 推荐命令

```bash
# 获取目标进展记录第一页 (默认页大小为 100，一般不用翻页)
lark-cli okr +progress-list \
  --target-id <ID> \
  --target-type objective

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +progress-list \
  --target-id <ID> \
  --target-type objective \
  --page-size 100 \
  --page-token "<ID>"
lark-cli okr +progress-list \
  --target-id <ID> \
  --target-type key_result
```

## 参数

| 参数                    | 必填 | 默认值             | 说明                                             |
|-------------------------|----|--------------------|--------------------------------------------------|
| `--target-id`           | 是  | —                  | 目标 ID 或关键结果 ID（int64 类型，正整数）       |
| `--target-type`         | 是  | —                  | 目标类型：`objective` \| `key_result`            |
| `--user-id-type`        | 否  | `open_id`          | 用户 ID 类型：`open_id` \| `union_id` \| `user_id` |
| `--department-id-type`  | 否  | `open_department_id` | 部门 ID 类型：`department_id` \| `open_department_id` |
| `--page-size`           | 否  | `100`              | 每页数量，范围 `1-100`。                           |
| `--page-token`          | 否  | `""`               | 上一次响应中的 `page_token`，留空表示第一页。        |
| `--dry-run`             | 否  | —                  | 预览 API 调用而不实际执行。                       |
| `--format`              | 否  | `json`             | 输出格式。                                        |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取目标或关键结果的 ID。
2. 执行 `lark-cli okr +progress-list --target-id "..." --target-type objective --page-size 100`。
3. 如果响应中 `has_more=true`，继续用返回的 `page_token` 调用下一页。
4. 获取该目标或关键结果下的进展记录列表。

## 输出

```json
{
  "progress_list": `lark-okr-contentblock.md` 了解详细信息。
- `progress_rate.status` 返回可读字符串：`normal`（正常）、`overdue`（逾期）、`done`（已完成）。

## 与 +progress-get 的区别

| 命令             | 用途                               | API 版本 |
|------------------|------------------------------------|----------|
| `+progress-list` | 分页获取某个目标/关键结果的进展记录 | v2       |
| `+progress-get`  | 根据进展记录 ID 获取单条记录        | v1       |

`+progress-list` 返回的 `progress_list` 数组中每条记录的结构与 `+progress-get` 返回的 `progress` 结构相同。

## 参考

- `lark-okr-progress-get`（`lark-okr-progress-get.md`） -- 根据 ID 获取单条进展记录
- `lark-okr-progress-create`（`lark-okr-progress-create.md`） -- 创建进展记录

### 源文件 `references/lark-okr-progress-update.md`

# okr +progress-update

## 推荐命令

```bash
# 更新进展记录内容（默认 simple 风格，半纯文本格式）
lark-cli okr +progress-update \
  --progress-id <ID> \
  --content '{"text":"更新后的进展内容","mention":["ou_123"]}'

…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +progress-update \
  --progress-id <ID> \
  --content '{"blocks":[{"block_element_type":"paragraph","paragraph":{"elements":[{"paragraph_element_type":"textRun","text_run":{"text":"进度已更新至 90%"}}]}}]}' \
  --style richtext \
  --progress-percent 90 \
  --progress-status normal
lark-cli okr +progress-update \
  --progress-id <ID> \
  --content @updated_progress.json
lark-cli okr +progress-update \
  --progress-id <ID> \
  --content '{"text":"test"}' \
  --dry-run
```

## 参数

| 参数                   | 必填 | 默认值       | 说明                                                                                                             |
|----------------------|----|-----------|----------------------------------------------------------------------------------------------------------------|
| `--progress-id`      | 是  | —         | 进展记录 ID（int64 类型，正整数）                                                                                          |
| `--content`          | 是  | —         | 进展内容。根据 `--style` 指定格式：`simple` 风格为 SemiPlainContent JSON，`richtext` 风格为 ContentBlock JSON。支持 `@文件路径` 从文件读取。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。 |
| `--style`            | 否  | `simple`  | 输入风格：`simple`（半纯文本 JSON，推荐） \| `richtext`（完整 ContentBlock JSON）。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`） 了解两种格式。          |
| `--progress-percent` | 否  | —         | 进度百分比(-99999999999 - 99999999999)。百分比的取值通常在 0-100，但允许超过此范围，以表示超额完成或负增长等情况。挂载的目标或关键结果的量化指标不使用百分比单位时，以这个字段更新当前值。系统内最多保留两位小数 |
| `--progress-status`  | 否  | —         | 进度状态：`normal`（正常） \| `overdue`（逾期） \| `done`（已完成）。仅在指定 `--progress-percent` 时生效。                               |
| `--user-id-type`     | 否  | `open_id` | 用户 ID 类型：`open_id` \| `union_id` \| `user_id`                                                                  |
| `--dry-run`          | 否  | —         | 预览 API 调用而不实际执行。                                                                                               |
| `--format`           | 否  | `json`    | 输出格式。                                                                                                          |

## 工作流程

1. 使用 `+progress-get` 获取要更新的进展记录的 ID 和当前内容。
   - **推荐**：使用 `simple` 风格（默认），构造 SemiPlainContent JSON：`{"text":"内容","mention":["ou_xxx"]}`，mention 中提及的用户会统一连接在文本末尾。
   - 如需复杂格式：使用 `richtext` 风格，构造 ContentBlock JSON。请参考 `ContentBlock 格式`（`lark-okr-contentblock.md`）。若需要插入图片/飞书文档或复杂文本格式，则必须使用 richtext 风格
3. 执行 `lark-cli okr +progress-update --progress-id "..." --content "..."`。
4. 报告结果：更新后的进展记录 ID、修改时间、进度百分比等。

## 输出

```json
{
  "progress": {
    "progress_id": "<ID>",
    "modify_time": "2025-01-15 14:30:00",
    "content": "{...}",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

- `content` 字段是 JSON 字符串，为 OKR ContentBlock
- `progress_rate.status` 返回可读字符串：`normal`（正常）、`overdue`（逾期）、`done`（已完成）。

## 参考

### 源文件 `references/lark-okr-reorder.md`

# okr +reorder

## 推荐命令

```bash
# 调整 Objective 顺位
lark-cli okr +reorder \
  --cycle-id <ID> \
  --level objective \
  --ops '[
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
# 调整 KR 顺位（需指定 --objective-id）
lark-cli okr +reorder \
  --cycle-id <ID> \
  --level key-result \
  --objective-id <ID> \
  --ops '[
lark-cli okr +reorder \
  --cycle-id <ID> \
  --level objective \
  --ops @reorder_ops.json
```

## 参数

| 参数               | 必填 | 默认值    | 说明                                                      |
|------------------|----|--------|---------------------------------------------------------|
| `--level`        | 是  | —      | 调整层级：`objective`（调整周期下目标顺序）\| `key-result`（调整目标下 KR 顺序） |
| `--cycle-id`     | 是  | —      | OKR 周期 ID（int64 类型）。                                    |
| `--objective-id` | 条件 | —      | 目标 ID。当 `--level=key-result` 时**必填**，用于定位父目标。           |
| `--ops`          | 是  | —      | JSON 数组格式的顺位调整操作。支持 `@文件路径` 或 `@-` 从 stdin 读取。          |
| `--dry-run`      | 否  | —      | 预览 API 调用而不实际执行                                         |
| `--format`       | 否  | `json` | 输出格式                                                    |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取周期 ID、目标 ID 和 KR ID。
2. 构造 `--ops` JSON 数组，指定要调整的 ID 和新 position，执行命令。
3. 返回调整后的完整顺序。

## 输出

```json
{
  "ok": true,
  "data": {
    "level": "objective",
    "cycle_id": "<ID>",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

## 参考

### 源文件 `references/lark-okr-weight.md`

# okr +weight

## 推荐命令

```bash
# 调整 Objective 权重（部分指定，剩余自动分配）
lark-cli okr +weight \
  --cycle-id <ID> \
  --level objective \
  --weights '[
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli okr +weight \
  --cycle-id <ID> \
  --level key-result \
  --objective-id <ID> \
  --weights '[
lark-cli okr +weight \
  --cycle-id <ID> \
  --level objective \
  --weights @weights.json
```

参数限制: 请求中的权重保留三位小数，分配的所有权重和不能大于 1 (小于等于 1 是允许的)。

### 权重归一化

- 在使用 +weight shortcut 分配 OKR 权重时，已分配的总权重不得超过 1。

## 参数

| 参数               | 必填 | 默认值    | 说明                                                                  |
|------------------|----|--------|---------------------------------------------------------------------|
| `--level`        | 是  | —      | 调整层级：`objective`（调整周期下目标权重）\| `key-result`（调整目标下 KR 权重）             |
| `--cycle-id`     | 是  | —      | OKR 周期 ID（int64 类型）                                                 |
| `--objective-id` | 条件 | —      | 目标 ID。当 `--level=key-result` 时**必填**，用于定位父目标。                       |
| `--weights`      | 是  | —      | JSON 数组格式的权重分配。支持 `@文件路径` 或 `@-` 从 stdin 读取。权重保留三位小数，分配的所有权重和不能大于 1 |
| `--dry-run`      | 否  | —      | 预览 API 调用而不实际执行                                                     |
| `--format`       | 否  | `json` | 输出格式                                                                |

## 工作流程

1. 使用 `+cycle-list` 和 `+cycle-detail` 获取周期 ID、目标 ID、KR ID 和当前权重。
2. 构造 `--weights` JSON 数组，指定要调整的 ID 和权重，执行命令。
3. 返回调整后的完整权重列表。

## 输出

```json
{
  "ok": true,
  "data": {
    "level": "objective",
    "cycle_id": "<ID>",
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
  }
}
```

## 关于 1001001 错误

有时，即使输入的参数完全正确， +weight 也会返回 1001001 错误。这是因为你的租户设置中，不一定开启了目标或关键结果的设置权重功能。

## 参考
