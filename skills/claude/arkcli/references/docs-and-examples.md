# 文档与示例（docs / code-example / api-explorer）

> 读它之前：用户要查方舟官方文档/API 契约、生成多语言 SDK/curl 示例，或产品命令确实覆盖不了、需要调已注册的底层 Action。
> 合并来源：`arkcli-docs`、`arkcli-code-example`、`arkcli-api-explorer`。

## 1. 官方文档（docs）

`arkcli docs` 只做一件事：把方舟官方文档变成可引用的事实来源。不是通用搜索引擎，也不是 arkcli 自身用法说明书。

### 命令一览

| 请求 | 首个业务命令 |
|---|---|
| 浏览文档目录，最多 N 条（1–100） | `arkcli docs list --limit N` |
| 目录中按标题/描述/路径关键词筛选 | `arkcli docs list --query "<关键词>" --limit N` |
| 给出 `/docs/...` 路径或文档 URL | `arkcli docs get "<路径或 URL>" --compact`；路径直接支持，不补域名 |
| 列公开 API 契约、接口及标识 | `arkcli docs apis list` |
| 读精确 OpenAPI schema 或必填请求字段 | `docs apis list` → `docs apis spec --id "<返回的 id>"` |
| 搜索官方文档关键词 / 未提供路径的知识检索 | `arkcli docs search "<关键词或问题>" [--top-k N]`（1–50） |

### 两条独立链路

- `search` 走签名 OpenTOP Action（控制面，需登录身份）；`list` 读产品 CDN 已发布目录；`get` 读页面同名 `.md`，旧 snapshot 续读走不可变 CDN Markdown。后端、上线节奏、故障域都不同。
- **搜索失败或零命中不构成“文档里没有这个内容”的证据**：先按 CLI 提示降级 `docs list --query "<原查询>"` 在已发布目录本地过滤。`--query` 只做标题/描述/面包屑/路径子串匹配，不是语义检索；空结果换词或去掉 `--query` 再看完整目录，才能说“当前公开文档未覆盖”。
- 搜到了不等于能打开：搜索索引异步建立，落后于发布/下线；`search` 有结果、`docs get` 返回 `not_found` 是正常状态。
- 续读：snapshot 是不透明完整字符串，必须从上次成功 JSON 原样复制（含末尾字符）；不解码/重建/缩写/补全。`has_more=false` 即读完；只有 `has_more=true` 才用原样 `next_chunk_start` 与 snapshot 续读。
- URL 被拒绝时先读 `error.hint`；保留 `/docs/<slug>` 时优先 `docs list --query "<slug>"` 确认目录，从返回 `url` 重新定位；不改域名、不猜 slug、不把旧 CDN `source_url` 反复传给 `docs get`。

### 事实核对纪律

- 接入教程先列交付清单；每段 SDK 示例按实际读取的 SDK/版本核对 import、调用方法、参数层级、输出字段；必要时委托 `+code-example`。代码示例按需生成，不把“生成文档”自动理解为付费模型写作。
- 错误排查表每行分别核对 HTTP 状态、产品 `error.code` 与适用条件；没有产品错误码来源时只写已核实 HTTP 状态或症状，不用通用 HTTP 名称拼产品 Error.Code。
- 字段与代码保留完整对象层级；`required`/可省略/`default` 是三个不同事实；`oneOf`/`anyOf` 及按 `role` 区分的对象逐分支表述。
- 引用正文用同一次读取返回的文档站 `url`，以标题为链接文字，保留章节锚点；`source_url` 仅用于核对正文/版本取证。
- 模型 ID、版本号列成去重清单，与本轮工具结果或已读官方来源逐项对应；无来源的值删除或换占位，发现无来源值修正后重读文件确认一致。
- CC Switch 图形界面选豆包：定位对应套餐官方 Claude Code「使用 CC Switch」章节，核对 GUI 槽位、专属 Key、Base URL、Model Name；不把通用第三方工具的 `/api/compatible` 当成 Coding/Agent Plan 默认地址。
- 只转换用户已给材料的格式不重新检索；docs 不是不知道用哪个命令时的兜底入口。

## 2. 示例代码（+code-example）

为指定基础模型生成多语言 SDK 调用示例并写入本地文件；数据源 OpenTOP `OpenGetSampleCode`。

### 命令

```text
arkcli +code-example --model <name> [--version <ver>] [--language python|go|java|node|curl]
                     [--output-dir <dir>] [--format json]
```

- `--model` 必填，基础模型名或合并 ID（`doubao-seedream-5-0-260128`）；`--version` 可选，不传时 CLI 按“合并 ID 拆版本 → ArkModels 匹配 → GetFoundationModel PrimaryVersion”回退，都拿不到才报错要求显式传。
- `--language` 默认全部；`shell` 是 `curl` 别名。`--output-dir` 默认 `./ark-examples/<model>`。
- 结构化 JSON 条目含 `language`/`io_type`/`install`/`code`；本地文件按 IO 任务类型分子目录、同类型下按语言分文件，带安装步骤的语言把安装命令写进文件头注释。
- 0.1.17 起旧版 `--endpoint-id` 已移除：按基础模型取码，不再按接入点 ID 取码；指向某 EP 时，生成后把代码里 `model="..."` 手动改成 `ep-xxx`。
- 教程代码事实核对：以真实返回条目的 `install`/`language`/`io_type`/`code` 为依据；换 SDK 包/版本、图片视频方法、响应字段、错误码须另核对该版本源码或官方文档。
- 示例文件可能填入当前 Key：提交教程前把 Key、Token、签名 URL 等真实凭证替换为占位符并检查附件；不回显未脱敏生成条目。
- 语音模型（TTS/ASR/配音/朗读/播客/音色/实时语音）没有 arkcli 示例代码路径；`ModelVersion required` 不代表“补版本就能生成”，说明当前不支持语音示例代码。

### 内置模板资产

`assets/demo-code/` 留存最小可改模板：`examples.json`（语言 × 任务类型清单）、`python.py`（OpenAI SDK 文本对话）、`go/main.go`（volcengine-go-sdk Responses）。模板中模型 ID 用带版本合并 ID，`$ARK_API_KEY` 由环境变量提供，不写真实 Key。

## 3. Raw API Explorer（arkcli api）

**只有现有产品命令和业务 skill 确实不覆盖时才进入**；禁止把 `arkcli api` 当默认入口。

### 执行顺序

1. 先判断目标是否已有产品入口：`arkcli <domain> --help`，优先转对应业务 skill。
2. 认证/配置问题不导向 `api`：先转 auth/config。
3. 枚举已注册 Action（无参等价 list）：`arkcli api --list`。
4. 定位契约与必填字段（禁止猜 JSON）：查同版本 reference/官方契约；仓库可用时查 `internal/apis/<domain>/` req/resp 结构体；安装态无源码不得声称已检查。同一 Action 因 `MissingParameter`/`InvalidParameter` 连续失败两次且错误没给确定值时，停止换相近字段名试错，不循环枚举 `Scene`/`Type`/`BizType`。
5. 先用叶子命令 Client Preview 核对 descriptor 与 payload：`arkcli api <action> --params '{...}' --dry-run`；Preview 纯本地，不登录、不请求后端、不证明权限/配额/资源存在。
6. 只读优先；写操作 Preview 后仍须二次确认，去掉 `--dry-run` 执行。payload 自身 `"DryRun":true` 是后端字段；未加 CLI `--dry-run` 仍会发真实网络请求。
7. 输出默认 `--transform '<gjson path>'` 提取关键字段；`--debug` 仅排障打开。

### 常见错误

| 现象 | 原因 / 处理 |
|---|---|
| `unknown action "..."` | Action 未注册或拼写错误；先 `api --list`，再确认是否已注册 |
| `invalid --params JSON: ...` | JSON 不合法；必要时把 JSON 放文件再 shell 展开传入 |
| `api list mode has no request to preview` | 对 `api --list` 用了 `--dry-run`；list 本身纯本地枚举，移除 flag |
| 输出字段与预期不一致 | 猜了契约；先读 api reference 与 req/resp |

### 边界

- `api --list` 只列二进制本地注册的 Action，不是公开 API 目录，不提供完整 OpenAPI schema；公开目录转 `docs apis list/spec`。
- 不要因某个 Action 存在就反推新顶层 skill 或 `cmd/` 命令；只有升级为稳定产品能力才补 `shortcuts/`。
- 查询 API Key 先读认证 Key 查询契约：list 只定位元数据，授权导出才用真实 `Id` 调 `apikey.get_raw`，不默认回显明文或轮换。
