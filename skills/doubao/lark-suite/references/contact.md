# 通讯录（contact）

> 什么时候读它：当用户要按姓名/邮箱解析成 open_id、按 open_id 反查姓名/部门/邮箱/状态/签名、搜索可见的机器人/智能体，或修改本人签名/头像/名片背景时读它。

## 本组覆盖

- `lark-contact` — 姓名/邮箱解析 open_id、机器人搜索、本人资料修改

---

## 成员 `lark-contact`

_姓名/邮箱解析 open_id、机器人搜索、本人资料修改_

### 入口说明（原 SKILL.md 正文）

## 选哪个命令

| 想做什么 | 命令 |
|---|---|
| 按姓名 / 邮箱搜员工拿 open_id | ``+search-user``（`lark-contact-search-user.md`） |
| 按关键词搜索当前用户可见的机器人 / 智能体 | ``+search-bot``（`lark-contact-search-bot.md`） |
| 已知 open_id 取他人资料 | `+search-user --user-ids <id>` 或 ``+get-user --user-id <id>``（`lark-contact-get-user.md`） |
| 查看自己 | `+get-user` 或 `+search-user --user-ids me` |
| 修改本人的个签 / 头像 / 名片背景图 | ``+update-self``（`lark-contact-update-self.md`） |
| 查同事的个人状态 / 签名 | `user_profiles batch_query` |

修改本人签名、头像或名片背景图走 `+update-self` 的 Directory 普通员工流程。`user_profiles batch_query` 只用于查询,不要根据旧 Contact 更新接口的字段限制判定无法修改签名。

已知 open_id 只是想发消息 / 排日程,不必经过 contact —— 直接 [`lark-im`](im.md) / [`lark-calendar`](calendar-and-meeting.md)。

### 名字没说清是人还是机器人 / 智能体

- 名字含 bot / agent / AI / 助手 / 机器人 / 智能体 / assistant 等明显特征时,反过来先搜机器人更快
- 不确定的话两边都搜一下

## 典型场景

找张三给他发消息:先搜,确认 open_id,再发:

```bash
lark-cli contact +search-user --query "张三" --has-chatted --as user
lark-cli im +messages-send --user-id ou_xxx --text "Hi!"
```

批量查同事的个人状态 / 个性签名(先用 schema 看参数)。

```bash
lark-cli schema contact.user_profiles.batch_query
lark-cli contact user_profiles batch_query \
  --params '{"user_id_type":"open_id"}' \
  --data '{"user_ids":["ou_xxx","ou_yyy"],"query_option":{"include_personal_status":true,"include_description":true}}'
```

## 搜索机器人 / 智能体

`+search-bot` 使用 user 身份按关键词搜索当前用户可见的机器人,返回 `ou_` 开头的机器人 open_id。参数细节等见 `lark-contact-search-bot.md`。

```bash
lark-cli contact +search-bot --query '会议助手' --as user
lark-cli contact +search-bot --queries '会议助手,日报助手,审批助手' --as user
```

## 注意事项

- **41050 / Permission denied** 受当前身份的可见范围限制(三条命令都可能遇到),按错误响应引导用户解决。
- **跨租户用户**(`is_cross_tenant=true`)多数业务字段为空字符串,这是飞书可见性规则,下游做空值兜底。
- **ID 类型**:`+get-user` 可通过 `--user-id-type` 使用 `open_id`、`union_id` 或 `user_id`;`+search-user` 使用用户 open_id;`+search-bot` 不支持按 ID 查询,它按关键词搜索并返回机器人 open_id。

## 不在本 skill 范围

- 发消息 / 查聊天记录 → [`lark-im`](im.md)
- 排日程 / 邀请会议 → [`lark-calendar`](calendar-and-meeting.md)
- 部门树 / 按部门列员工 / 组织架构 → [`lark-openapi-explorer`](openapi-explorer.md) 查找原生接口

### 源文件 `references/lark-contact-get-user.md`

# +get-user

```bash
# 取自己
lark-cli contact +get-user --as user

# 按 ID 取他人
lark-cli contact +get-user --user-id ou_xxx --as user
…（示例节选，完整参数/结构以命令 --help 与 schema 为准）
# 按 union_id / user_id 取(默认 open_id)
lark-cli contact +get-user --user-id <id> --user-id-type union_id --as user
```

## 注意事项

- **按 ID 取他人请优先用 `+search-user --user-ids <id>`**,字段比本命令多(部门 / 邮箱 / 是否激活等)。本命令只回很少字段。
- 省略 `--user-id` 时默认取自己。

### 源文件 `references/lark-contact-search-bot.md`

# +search-bot

- ✅ 用关键词搜索机器人并获取 open_id
- ✅ 一次搜索多个关键词(`--queries`)
- ✅ 在指定群范围内搜索机器人(`--chat-ids`)

## 参数

必须传 `--query` 或 `--queries`。`--chat-ids` 指定搜索范围,`--has-chatted` 筛选已聊过的机器人;两者都不能单独使用。

| Flag | 说明 |
|---|---|
| `--query <text>` | 搜索一个关键词,最多 50 个字符 |
| `--queries <csv>` | 并行搜索多个关键词,最多 20 个;每个最多 50 个字符。不能和 `--query` 一起使用 |
| `--chat-ids <csv>` | 只在指定群内搜索,最多 100 个群;支持群 ID 或群链接 |
| `--has-chatted` | 只返回聊过天的机器人;不需要时不要传此参数 |
| `--page-size <n>` | 返回条数,1–30,默认 20 |

```bash
lark-cli contact +search-bot --query '会议助手' --as user
lark-cli contact +search-bot --query '助手' --has-chatted --as user
lark-cli contact +search-bot --queries '会议助手,日报助手,审批助手' --as user
```

## 输出

| 字段 | 类型 | 说明 | 空值时 |
|---|---|---|---|
| `open_id` | string | 机器人 ID | 始终非空 |
| `name` | string | 机器人名称 | 空字符串 |
| `description` | string | 机器人简介 | 字段省略 |
| `chat_id` | string | 与机器人的单聊 ID | 空字符串 |
| `enable_join_group` | bool | 是否允许加入群聊 | — |
| `is_agent` | bool | 是否是智能体 | — |
| `tenant_id` | string | 租户标识 | 字段省略 |
| `match_segments` | string[] | 命中的文本片段 | 无命中时为 `[]` |

### 没有分页

不支持分页。`has_more=true` 时改用更具体的关键词,或调整搜索范围。

### 多条命中怎么选

```bash
lark-cli contact +search-bot --query '会议助手' \
  --jq '.data.bots[] | select((.description // "") | contains("<功能关键词>"))' --as user
```

## fanout(`--queries`)

- `bots[].matched_query`:该结果对应的关键词
- `queries[]`:每个关键词的执行结果,格式为 `{query, error?, has_more, notice?}`
- `--chat-ids` 和 `--has-chatted` 对所有关键词生效

### 源文件 `references/lark-contact-search-user.md`

# +search-user

## 适用范围

- ✅ 已知姓名 / 邮箱 / 「聊过的人」想找出 open_id
- ✅ 已知一组 open_id 想批量校验或回填字段(`--user-ids`,最多 100,支持 `me`)
- ❌ 已知 open_id 想发消息 → 直接走 `lark-im`,不经过本命令

## 关键 flag

`--query` / `--queries` / `--user-ids` / bool filter 至少传一个。bool filter 显式传 `=false` 会报错——不传等于不过滤。

| Flag | 作用 |
|---|---|
| `--query <text>` | 关键词(姓名 / 邮箱 / 手机号),≤ 50 rune |
| `--queries <csv>` | 多个关键词并行搜,**最多 20 条**;与 `--query` / `--user-ids` 互斥;输出新 shape(见下) |
| `--user-ids <csv>` | open_id 列表,≤ 100;支持 `me` 表示自己;与 `--query` 同传时把搜索范围限定在该集合 |
| `--has-chatted` | 仅搜聊过天的 |
| `--has-enterprise-email` | 仅搜有企业邮箱的 |
| `--exclude-external-users` | 仅搜同租户(排除外部联系人) |
| `--left-organization` | 仅搜已离职的 |
| `--lang <locale>` | 覆盖 `localized_name` 的语种(如 `zh_cn` / `en_us` / `ja_jp`) |
| `--page-size <n>` | 单页大小 1-30,默认 20 |

## 常用例子

```bash
# 按姓名搜,看候选确认是哪个张三
lark-cli contact +search-user --query "张三" --has-chatted

# 按完整邮箱搜(命中通常唯一,适合作后续命令的输入)
lark-cli contact +search-user --query "alice@example.com"
…（节选：仅保留含命令/参数/ID 的行；完整结构以 --help 与 schema 为准）
lark-cli contact +search-user --user-ids me
# 批量回填:已知一组 open_id,取姓名 / 邮箱 / 部门
lark-cli contact +search-user --user-ids "ou_a,ou_b,ou_c" --format json
lark-cli contact +search-user --query "王" --exclude-external-users --has-enterprise-email
# filter-only 枚举:列出所有"聊过天的离职同事"(无关键词)
lark-cli contact +search-user --has-chatted --left-organization
```

## 批量并行查询 (fanout)

```bash
lark-cli contact +search-user --queries "Alice,Bob,张三"
```

- 每行 user 带 `matched_query`,标识来自哪个 query
- `queries[]` 每个输入一条 `{query, error?, has_more}`,失败的有 `error`

```bash
# bool filter 对每个 query 都生效
lark-cli contact +search-user --queries "Alice,Bob" --has-chatted

# 与 --query / --user-ids 互斥
lark-cli contact +search-user --queries "a" --query "b"   # ❌ exit 2
```

- 重复条目静默去重;全空 csv (`,,,`) 报错

## 同名 disambiguation

```bash
# 用 jq 按部门精筛
lark-cli contact +search-user --query "张三" \
  --jq '.data.users[] | select(.department | contains("<部门关键词>"))'
```

## 注意事项

- **不会自动翻页**。`has_more=true` 表示需要 refine query。
- **`--lang` 只影响输出展示名**,不影响匹配字段。
- **`--query` 与 `--user-ids` 同时设**:`--user-ids` 限定搜索范围,`--query` 在该集合内匹配。

## 输出字段 contract

| 字段 | 类型 | 说明 | 跨租户 |
|---|---|---|---|
| `open_id` | string | 稳定标识,后续命令的输入 | 始终非空 |
| `localized_name` | string | 按 `--lang` / brand 选出的展示名 | 始终非空(兜底为 open_id) |
| `email` | string | 个人邮箱 | 可能为空 |
| `enterprise_email` | string | 企业邮箱 | 可能为空 |
| `is_activated` | bool | 是否已激活飞书账号(未激活也可投递消息,但用户可能看不到) | 可能 false |
| `is_cross_tenant` | bool | 是否跨租户用户(同公司=false,外部联系人=true) | — |
| `p2p_chat_id` | string | 与当前用户的 P2P 会话 ID(`oc_...`);空表示从未私聊过。可作为接受 `--chat-id` 的 IM 命令的输入 | 可能为空 |
| `has_chatted` | bool | `p2p_chat_id != ""` 的派生字段 | — |
| `department` | string | 部门路径,服务端可能用 `-` 拼层级,层级数不固定。**按可子串匹配的字符串处理** | 可能为空 |
| `signature` | string (optional) | 用户个性签名;空时字段不出现 | 可能不出现 |
| `chat_recency_hint` | string | 最近联系的提示文案,仅供展示 | 可能为空 |
| `match_segments` | string[] | 关键词命中的字符串片段,用于高亮展示;无命中则为空数组 | — |

### `--queries` 模式额外字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `query` | string | 该输入 |
| `error` | string (optional) | 失败原因;成功时不出现 |
| `has_more` | bool | 该 query 还有更多结果 |

### 源文件 `references/lark-contact-update-self.md`

# 修改本人签名、头像与名片背景图

`contact +update-self` 仅修改当前身份的个性签名、头像或名片背景图。UAT 用户和使用 AAT 的 Agent Employee 均走 `--as user`，AAT 修改的是智能伙伴自己的资料。不接受他人的 ID 或管理员模式。完整参数见 `lark-cli contact +update-self --help`。

## 只修改用户指定的字段

```bash
lark-cli contact +update-self --description 'Working remotely' --as user
lark-cli contact +update-self --description '' --as user
```

- 本流程调用 `PATCH /open-apis/directory/v1/employees/{当前用户 open_id}`，固定 `user_auth_type=user`。旧 `/contact/v3/users` 的自助更新字段限制不适用于这个流程。
- 企业后台禁止员工编辑的字段会被服务端拒绝。保留原生错误，不切换管理员身份或改用其他接口绕过限制。

## 头像与背景图

```bash
lark-cli contact +update-self --avatar-file ./avatar.png --background-image-file ./background.png
lark-cli contact +update-self --avatar-key img_xxx --dry-run
lark-cli contact +update-self --background-image-key '' --as user
```

- 每种图片的本地文件与已有 image_key 二选一。头像和背景图 key 均来自 `image_type=avatar` 上传，本命令上传文件时自动使用该类型，以获得可在个人名片中显示的图片资源。
- `--background-image-key ''` 恢复默认名片背景，不读取或上传图片；未传该参数则保留当前背景。
- 单个文件必须为非空普通文件，最多 10 MiB；不能把图片 URL 当成本地路径。图片格式与像素限制由服务端校验。`--dry-run` 只预览计划，不读取图片或上传。
- 所有指定文件读取和关闭完成后才开始上传；以最终资料更新结果为准。更新失败后不要自动重试或报告已完成。
