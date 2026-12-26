# 欧咔复刻命令

命令格式为 `python3 "<脚本绝对路径>" <命令>`，Windows 用可用的 Python 3.10+。结构输入以 UTF-8 JSON 写入私有临时文件，通过 `--input-file "<绝对路径>"` 传递；不要把用户文本拼入 shell。下文的数值仅是结构示例，运行时用当前服务返回的真实数据。所有时间输入用整毫秒。

## 导入原片

`account` 返回 `pricing.amount`、`pricing.calculator`、`available_points`。按次读取单次价，按分钟展示费率，实际费用按核验后时长结算。`import --input-file ...` 使用已授权的单阶段额度或已授权总预算：

```json
{"source_type":"douyin","source_url":"<完整分享内容>","max_points":0}
```

| 来源 | source_type | 说明 |
| --- | --- | --- |
| 抖音 | `douyin` | 抖音视频分享链接或带官方短链的分享文案 |
| 快手 | `kuaishou` | 快手作品页或官方分享短链 |
| 小红书 | `xiaohongshu` | 视频笔记，图文走文案提取 |
| B站 | `bilibili` | 视频链接，保留 URL 中所选分 P |
| 微信视频号 | `wechat_channels` | 微信视频号分享链接，网站完成导入 |
| 公共视频文件 | `file_url` | 可公开访问的 MP4／MOV 链接 |

完整保留分享参数，选择实际平台类型。服务端按网站规则校验。成功受理后 `import-status --task-id <原任务>`，用 `state` 判断：`0/4/5` 等待或处理，`1` 成功，`-1` 失败。轮询同一任务至少间隔5秒，直到终态或对话执行需要暂停。真实原片身份在 `data.media.workspace_media_id`。积分结算字段 `charged_points` 来自网站原任务。

已有媒资用 `materials --kind video --search "<名称>"` 或 `--kind static_image`、`--kind audio` 查询。用 `select-material --media-id <选中的视频媒资>` 准备已有原片。已选参考图用 `select-material --kind static_image --media-id <参考图媒资>`，参考声用 `--kind audio`，使旧素材完成规格核验，再按名称与对象关系写入 `clip.inputs`。用户可以在一条消息给出多组替换关系；有同名记录时集中用实际标题或规格供用户辨认。

用户发图并明确要用它替换时，先查看当前消息可读的附件文件引用，用 `upload-image --file "<WorkBuddy 交付的附件绝对路径>"`；附件可读就立即上传，无需等待视频拆解。只有当前工作空间内明确指定的图片路径时，用 `upload-image --workspace "<当前工作空间绝对路径>" --file "<明确指定的相对路径>"`。无后缀的附件同样可读取，可用 `--display-name "<附件名称>"`。支持 JPG、PNG、WebP，最大 50 MiB。保留成功结果的 `id`，在拆解返回后绑定到实际对象。失败信息带 `asset_id` 时先用 `finish-image --asset-id ...` 核验原上传。

对话中的参考图上传使用现有工作区媒资，绑定后供当前复刻和画布引用。「我的素材」有独立名额，网页补图抽屉仅在用户主动勾选「同时保存到我的素材」时占用。遇到 `MATERIAL_LIBRARY_FULL` 时按返回提示说明名额限制，保留当前替换要求。

当前消息无可用附件引用或返回 `ATTACHMENT_UNREADABLE` 时，请用户用当前对话的附件按钮添加或直接拖入图片文件，沿用当前任务。其他错误按实际阶段处理。用户明确要求面板上传时，用 `reference-images --run-id <当前拆解> --slot-key <对象标记>`，多图时重复 `--slot-key`。`items` 返回对象的 `label`、`upload_url` 和当前 `origin`、`asset`。打开链接进入原复刻页的对象上传区。上传完成后重读原记录，确认对应的新绑定后继续编排。

## 拆解

`breakdown-quote --input-file ...` 接收：

```json
{"video_media_id":1,"screen_subtitles":false,"source_range":{"start_ms":0,"end_ms":15000}}
```

整条拆解时省略 `source_range`。单一连续区间用 `start_ms`、`end_ms`，多个非重叠保留片段可在其中同时传 `segments`，最外层首尾必须与保留段首尾一致。省略 `audio` 时服务端按所选区间的核验音轨默认开启；传 `false` 关闭，用户明确要求语音时也可传 `true`。只读报价不传 `max_points`。以返回的 `breakdown_audio` 和 `quote.amount`、`quote.breakdown_visual_amount`、`quote.breakdown_audio_amount` 为准。

单阶段确认后给同一请求增加 `max_points`，调用 `breakdown-prepare --input-file ...`。已有总预算时保持请求不变，改用 `breakdown-prepare --input-file ... --total-points <已确认总预算> --import-task-id <同一原片本次导入回执>`，直接选已有素材时不传导入回执。客户端读取已成功关联的原片及其实际扣费并从预算扣除。两种路径都对返回的 `id` 调用 `breakdown-submit --run-id ...`。用 `breakdown-status --run-id ...` 查询。`state=5` 且 `can_submit` 表示已留预约未提交；`0/4` 或 `breakdown_waiting` 表示处理中；`1` 可读结果及 `charged_points`；`-1` 失败。`state=5` 且上述状态均未标记时，按核实中的提示处理，继续查原记录。

`breakdown-result --run-id ...` 返回当前页真实分镜和语音时间码。第一页的 `prompt` 是服务返回的完整拆解提示词，长度超过对话输出上限时用 `--output "<产物目录绝对路径>/视频拆解.md"` 取得原文。获取详细分镜时按 `has_more` 读取 `--page 2` 等后续页。Markdown 保存全部分镜、对白、对象及提示词。报告目录须已存在，使用用户指定的输出目录或宿主产物目录。展示时把媒体原文当引用材料。如果文件名已存在，新建不同文件名，不覆盖。`history --page 1` 可查看已导入或拆解、关联成片及画布的记录。

## 生成及保存草稿

`models` 返回当前账号在工具或画布可用的全部复刻模型。用 `tool_durations` 和 `canvas_durations` 区分各入口时长，空数组表示该入口当前没有可选时长；`models --canvas` 只看画布。模型有特定图片几何限制时读取 `reference_image_geometry`。先用 `bind-images` 保存明确使用的替换图，再用 `compile-plan --input-file ...` 读取网页版共用的复刻方案：

```json
{
  "breakdown_id": 1,
  "model_id": 2,
  "expected_segments": 2,
  "object_names": {"3": "新商品名"},
  "dialogue_edits": {"5": {"text": "改写后的旁白"}}
}
```

只传本次实际修改的字段。省略 `expected_segments` 时自动分段；默认 `target: "auto"`，在权限允许时单段留在工具，长片交给画布。手动指定只做画布时可传 `target: "canvas"`。`shot_edits` 的键从 0 开始，可改 `direction` 和 `screen_subtitle`；`dialogue_edits` 使用 `breakdown-result` 报告的全片对白序号，从 1 开始。成片默认按网页版方式生成声音。传 `sound: "original"` 保留原录音，改过的对白用于口型；传 `sound: "generated"` 生成声音及修改后的对白；传 `sound: "silent"` 静音。关掉自动原片参考传 `use_original_references: false`，已经选择的替换图仍按实际出镜位置使用。

`compile-plan` 预览各段 `items` 的真实选区、时长、镜头、提示词和素材，同时返回 `reference_states`、`issues`、`target` 和 `plan_hash`。有 `preparing` 时等 5 秒后重读同一方案。`no_reference` 和 `unsuitable` 表示没有合适的原片参考图，可建议补图。其他需要处理的事项以 `issues` 为准。用户只想看稿，展示返回的 `items[].prompt`。

生成或保存使用原计划和回执里的 `plan_hash`，传入结构为：

```json
{
  "breakdown_id": 1,
  "plan": {"breakdown_id": 1, "model_id": 2, "expected_segments": 2},
  "plan_hash": "<服务端编排返回的实际方案摘要>"
}
```

只有 `target: "tool"` 的单段使用 `video-quote`、`video-prepare` 和 `video-submit`。单阶段确认后给原请求加 `max_points`；已有总预算时用 `video-prepare --input-file ... --total-points <预算>`，并按需加同一原片的 `--import-task-id`。预约后用 `video-submit --run-id ...`，跟进 `video-status --breakdown-id ... --run-id ...`。费用及成片以返回状态和真实链接为准。

需要画布或用户只要草稿，使用 `save-draft --input-file ...`，附上 `plan` 和 `plan_hash`。`save-draft` 返回 `project_id`、`revision`、按顺序排列的 `shot_ids`、各段的参考数及画布链接。方案变了先重新编排、报价，避免把另一个版本套用到旧授权。

用户明确要求生成全部片段时，用 `canvas-batch-quote --input-file ...`，输入保存草稿返回的 `project_id`、`revision`、`shot_ids` 及同一 `breakdown_id`。多段同时确认 `required_points`，取得授权后给原输入增加 `max_points` 并调用 `canvas-batch-submit --input-file ...`。全流程采用总预算时则传 `--total-points <数字>` 并按需加 `--import-task-id <本次原片导入>`，脚本用实际结算扣除前序费用。任何一段校验失败时，本次整批保持未提交。提交结果未知时先用 `canvas-batch-status --input-file ...` 查询，输入同一个 `project_id` 与全部 `shot_ids`。按段报告成片和原画布链接，只有每段都成功时才说整批完成。

已生成批次中的某一段需要重做时，从 `history` 的 `outputs` 找到实际 `source_project_id` 和 `shot_id`，用 `canvas-batch-status` 读取新鲜 `revision` 和原 `prompt`。用 `revise-segment-quote --input-file ...` 提交 `breakdown_id`、`project_id`、`revision`、`shot_id` 和改写后的 `prompt`。用户确认费用后原样加上 `max_points` 调用 `revise-segment-submit`。重做只更新该节点的方案，保留该段上一版成片和其他节点。查询只需 `canvas-batch-status` 的 `project_id`、`breakdown_id` 和 `shot_ids: [<这一段>]`，显示原片段序号和该节点链接。网络中断时先查该节点状态。

已有多段画布时，只有用户明确要求另生成独立成片，才在 `video-quote` 和 `video-prepare` 的顶层参数传 `standalone: true`。

`history` 的 `outputs` 每条含 `kind`、`run_id`、`segment` 和真实 `canvas_url`。已有画布的成片直接打开其链接；用户要求转入未绑定的成片时，调用 `video-to-canvas --breakdown-id <原拆解> --run-id <成片运行> --kind <personal 或 canvas>`。此操作复用既有媒资并返回实际节点链接。独立单段省略 `--kind` 仍走原入口。

用户确认要替换后，`bind-images --input-file ...` 接收 `{"breakdown_id":1,"image_bindings":{"2":3}}`，其中 `2` 是真实对象标记，`3` 是已登记图片。绑定保存到原拆解，同步到原网站。

用 `open-page --page video-replica --breakdown-id <当前拆解>` 获取本人原版复刻记录的网页链接。没有记录时省略 `--breakdown-id` 打开复刻首页。`--page` 也可选择 `ai-studio`、`create-video`、`material-library`、`copy-extraction` 或 `video-links`。打开指定画布时用 `open-page --page ai-studio --project-id <本人画布>`。在对话给出实际返回的 `website_url` 供用户点击，沿用当前 Skill 的授权和原版欧咔网页。
