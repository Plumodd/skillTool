# 接口契约（技能边界 / 数据契约 / 校验规则）

## 1. 这个技能是什么 / 不是什么

**是**：剪映草稿**装配器**。把使用者手上已有的素材（图片 / 视频 / 音频）按分镜与时间轴装配成一份标准剪映草稿工程 —— 排时间轴、算字幕、挂音频轨、定画布尺寸、打包下载。

**不是**：

| 不做的事 | 说明 |
|---|---|
| 不生成画面 | 图片、视频**一律由使用者提供**（本机文件或公网 URL） |
| 不生成音频 | 旁白、BGM 由使用者提供；技能只做挂载 |
| 不评断素材好坏 | 素材是否合适由使用者判断；技能只检查"有没有、能不能装配" |
| 不替使用者决定结构 | 分镜数、每镜时长、字幕文案没有"默认值"，缺就问 |

> **为什么边界这么硬**：技能一旦具备画面 / 声音生成能力，就落入「深度合成」服务类目，需要相应资质；而"把素材装成工程"属于**本地制作与剪辑**范畴。这条边界同时是**功能边界**和**合规边界**，不得为了"好用"而越界。

## 2. 元原则（优先于其余一切条款）

**① 技能只做装配（基础框架）**
只回答三件事：**需要哪些素材、从哪来、怎么拼**。不携带任何创作值：不预置题材、不预置风格、不预置结构、不提供任何替代素材。

**② 素材一律由使用者提供**
画面与音频素材没有"技能自产"这一说。缺素材 → **停下来问**，不得：
- 生成或变造素材
- 拿别的素材顶替
- 为凑满时间轴而重复铺同一条素材（除非使用者明确要求重复使用）

**③ 使用者的修改意见永远优先**
与本技能内任何**非物理规则**冲突时一律以使用者为准 —— 包括推翻本文件的字段定义、校验项与提示语。
**唯一不可协商的是物理限制**（平台 / 服务端 / 剪映做不到的事），那类要如实说明边界，而不是硬做或假装能做。

## 3. 链路产物

| 阶段 | 产物 | 谁产出 | 形态 |
|---|---|---|---|
| 步骤 0 | `user_preferences.json` | 智能体 | 画布比例 / 分辨率 / 字幕开关 / 音频开关（工作记忆） |
| 步骤 1 | `storyboard.json` | 智能体 | 分镜与字幕的时间轴骨架 |
| 步骤 2 | `materials.json` | 智能体 | 每镜对应哪条素材 |
| 步骤 3 | `audio_segments.json`（可选） | 智能体 | 每段音频的时间窗 |
| 步骤 4 | `draft_result.json` | `assemble_draft.py` | `draft_id` + 统计 |
| 步骤 5 | 本机草稿目录 | `download_draft.py` | `draft_content.json` + `assets/` |

**路线 B（全自动出片）另有两条链路**，与上面这条共用同一份 `edit_plan.json`：

| 阶段 | 产物 | 谁产出 | 说明 |
|---|---|---|---|
| B① | `media_index.json` | `ingest_media.py` | 素材遍历 / 分类 / 探测元数据（ffprobe；系统没有时自动用 ffmpeg 解析 `-i` 兜底，字段一致、duration 精度 0.01s，真实后端记在 `probe_backend`） |
| B② | `edit_plan.json` | 智能体 | 剪辑决策（镜头选段与顺序、每镜时长、转场、调色、推拉摇、蒙版、关键帧、字幕、混音） |
| B③ | `<成片>.mp4` | `render_video.py` | 规整 / 拼接 / 烧字幕 / 混音 |
| B④ | 本机草稿目录 | `write_draft.py` | **本地直写**（走 pyJianYingDraft，不经服务端） |

> 两条链路的逐字段说明、转场/滤镜/动画名怎么写、已知坑，见 [full-auto-pipeline.md](full-auto-pipeline.md)。

## 4. storyboard.json 契约

```json
{
  "aspect_ratio": "9:16",
  "title": {"start": 0, "end": 3, "text": "标题"},
  "resolution": "720p",
  "shots": [
    {
      "shot_id": 1,
      "duration": 5,
      "visual_desc": "画面摘要（给人看）",
      "subtitle": {"start": 0, "end": 5, "text": "本镜字幕文案"}
    }
  ]
}
```

### 字段白名单（硬约束）

`assemble_draft.py` 只认下面这些键，**多余的键会被忽略并打印 WARN**：

- 顶层：`theme_type` / `aspect_ratio` / `title` / `tts_enabled` / `generation_mode` / `resolution` / `video_model` / `image_model` / `shots` / `tts_speaker`
- 分镜：`shot_id` / `duration` / `visual_desc` / `video_prompt` / `narration` / `subtitle` / `custom_image`

**本技能实际消费的**：顶层 `aspect_ratio` / `title` / `resolution` / `tts_enabled` / `shots`；分镜 `shot_id` / `duration` / `visual_desc` / `subtitle`。
其余键（`theme_type` / `generation_mode` / `video_model` / `image_model` / `tts_speaker` / `video_prompt` / `narration` / `custom_image`）**保留在白名单里仅为兼容既有文件**，本技能不写、不读。

> 想加自定义元数据 → 写到独立文件（如 `spec.json`），**不要塞进 storyboard**。
> **总时长折算值同样不在白名单内** —— 它是分镜规划的中间量，折算完即丢弃；写进 storyboard 会被 `[WARN]` 忽略。

### 字段说明

- **`aspect_ratio`**：画布比例，支持 `9:16` / `16:9` / `1:1` / `3:4` / `4:3`；非法值回落 `9:16` 并告警
- **`title`**：视频总标题，格式与字幕相同。**使用者没给就不生成标题轨**（不要自动编造）
- **`resolution`**：`480p` / `720p` / `1080p`；缺省 `720p`。优先级：命令行 `--resolution` > storyboard > materials > 默认
- **`duration`**：该镜时长（秒），**必须 > 0**（0 或负数会被组装直接拦下）。**支持逐镜不等长**，总时长取各镜之和
- **`tts_enabled`**：布尔，控制**音频轨开关**（键名保留历史命名）。命令行 `--tts_enabled` 显式给出时优先，否则读这里
- **`visual_desc`**：给人看的画面摘要，用于和核对分镜。脚本不消费它（不在警告范围内，属白名单）
- **`subtitle`**：`{start, end, text}`；`text` 为空则**该镜不生成字幕段**

### 时间轴计算规则

- 第 N 个分镜的 `subtitle.start` = 前 N−1 个分镜 `duration` 之和
- 第 N 个分镜的 `subtitle.end` = `subtitle.start` + 当前分镜 `duration`
- **逐镜读取、支持不等长**（`assemble_draft.py` 按 `shot["duration"]` 逐镜累加）

### 校验规则（产出 storyboard 后立即自检）

- `json.load` 可解析
- `shots` **非空**；`shots[].shot_id` **连续且唯一**（组装会校验，重复/缺失直接报错）
- 每镜有 `duration` / `subtitle`，且 `duration > 0`
- `title` / `subtitle` 必须是**对象**（写成 `null` 或字符串时组装会规整为「无标题 / 无字幕」并告警，不会崩）
- `subtitle.start/end` 与分镜时长严格对齐（第一镜从 0 开始，逐镜累加）
- 使用者提供的字幕文案**逐条对应**分镜，不增不减

## 5. materials.json 契约

```json
{
  "shots": [
    {"shot_id": 1, "image_url": null,
     "video_url": "http://local.asset.invalid/__LOCAL__/D%3A/work/shot1.mp4",
     "fallback": false, "image_engine": "user", "video_engine": "user"},
    {"shot_id": 2, "image_url": "http://local.asset.invalid/__LOCAL__/D%3A/work/shot2.jpg",
     "video_url": null, "fallback": true, "image_engine": "user", "video_engine": "user"}
  ],
  "image_engine": "user", "video_engine": "user",
  "resolution": "720p", "ratio": "9:16", "fallback_count": 1
}
```

**取值形态**：

| 素材来源 | 写法 |
|---|---|
| 本机文件 | `http://local.asset.invalid/__LOCAL__/<绝对路径，URL 编码，"/" 保留>` |
| 公网 URL | 原样写入 |

**字段说明**：

- `video_url` / `image_url`：至少有一个非空。**同镜两者都有时走视频轨**（图片轨不加）
- `fallback`：本技能里表示"该镜只有静态图"（无视频素材）。**它不表示失败**，只是形态标记 —— 图片轨本来就是这样装配的
- `image_engine` / `video_engine`：素材来源标记，**统一写 `"user"`**（素材来自使用者）。这两个键会被组装脚本读进 `draft_result.json` 并回报给使用者
- `fallback_count`：实为「纯图片镜数」，供概要统计

### 校验规则

- 可 `json.load`；`shots[].shot_id` 与 storyboard 一一对应（比较时按**字符串**归一化，`1` 与 `"1"` 视为同一条）
- **每一镜至少有一个非空 URL** —— 全空会被组装直接拦下（`RuntimeError`，exit 1）
- 本机路径必须是**占位 URL 形态**，不能裸写 `<素材目录>/shot1.mp4`

## 6. audio_segments.json 契约（步骤 3，可选）

音频**由使用者提供**，本技能只负责挂载。

```json
{"segments": [
  {"shot_id": 1, "audio_url": "http://local.asset.invalid/__LOCAL__/D%3A/work/vo1.mp3",
   "start": 0.0, "end": 4.37},
  {"shot_id": 2, "audio_url": "http://local.asset.invalid/__LOCAL__/D%3A/work/vo2.mp3",
   "start": 5.0, "end": 9.1}
]}
```

- `start` / `end` 单位为**秒**；`start` = 该镜字幕起点（第一镜 0，其后逐镜累加）
- `end` ≤ 该镜结束时间；越界会被截断到总时长并打印 `[WARN]`（**不要依赖截断，宁可先改时长**）
- `audio_url` 亦支持 `url` 作为别名
- 段级 `text` / `audio_duration` 等额外键**会被忽略**，写了不影响

> 兼容形态：也可传一个裸数组 `[{...}, {...}]`（脚本对 `dict` 取 `segments`，对 `list` 直接用）。

**校验点**：可 `json.load`；每段 `end > start`；所有本机音频文件真实存在。

## 7. draft_result.json 契约

```json
{"draft_id": "<DRAFT_ID>", "draft_url": "https://...", "total_duration_seconds": 20,
 "shot_count": 4, "video_count": 3, "image_count": 1, "fallback_count": 1,
 "resolution": "720p", "ratio": "9:16", "tts_enabled": true, "tts_mode": "segments", "tts_segment_count": 4,
 "theme_type": "", "image_engine": "user", "video_engine": "user",
 "image_model": "", "video_model": ""}
```

**校验点**：脚本 **exit 0**；`draft_id` 非空；`total_duration_seconds == sum(shots[].duration)`。

**组装前的硬拦截（直接 exit 1，不产出草稿）**：

| 被拦输入 | 为什么 |
|---|---|
| `shots` 为空 / 0 镜 | 没有分镜就没有任何素材轨，草稿只会是一块全黑画布 |
| 分镜不是对象 | 无法解析 |
| 缺 `shot_id` / `shot_id` 重复 | 素材、字幕、音频三轨都靠它对位，错了会挂到别的镜头 |
| `duration ≤ 0` 或非数字 | 会把时间轴算坏，连带字幕与音轨全部错位 |
| 所有素材 URL 皆空 | 同上，全黑草稿 |
| `480p` 画布配原生素材标记 | 画布与素材分辨率不匹配 |

## 8. 降级策略矩阵

| 场景 | 行为 | 使用者体验 |
|---|---|---|
| 未装剪映 / 探测不到草稿目录 | 导出到 `./capcut_draft_output/<draft_id>/`，`status=success_degraded`，**exit 0** | 草稿完整可用；装好剪映后 `--target_dir` 重新落盘即可 |
| 下载有文件失败 | 判 `error` 并给出 `success_count` / `failure_count` | 可重跑步骤 5；不静默交付残缺草稿 |
| 本机占位素材原件丢失 | 该素材记 error 日志，保留占位 | 跨机场景需改用公网 URL 或把原件拷到同路径 |
| 音频段越界 | 截断到总时长并打印 `[WARN]` | 草稿仍可用，但要回查段时长 |
| 标题时间窗非法 | 跳过标题轨并告警 | 草稿无标题，其余正常 |
| 未提供音频 | 跳过音频轨 | 字幕承载信息；旁白/BGM 可在剪映里加 |
| 无任何素材 / 0 镜 | **直接报错退出** | 提示补素材再组装 |
| 服务端 429 / 限流 | 重试 1 次后仍失败则报错 | 提示稍后重试 |

## 9. 已知限制（不修，登记备查）

1. **占位 URL 跨机不可用** —— 见 [technical-rules.md](technical-rules.md) §8。
2. **字幕位置与字号走「档位」**：颜色 / 对齐 / 字体是环境变量；位置用 `position`（`top`/`center`/`bottom`，落点**按画面比例取**：9:16 → 25%/50%/75%，16:9·4:3 → 22%/50%/85%，1:1 → 27%/50%/80%，3:4 → 22%/50%/80%，4:5 → 30%/50%/82%）、字号用 `size`（`S`/`M`/`L` → 基准 ×0.8 / ×1.0 / ×1.25），逐条写在 `edit_plan.json` 里。基准字号与档位取值在 `scripts/style_tables.py`（无环境变量可调）。
3. **显示时长以 `duration` 为准，不读素材实测时长**：素材比 `duration` 短会在该镜尾部露黑底 —— 脚本不校验这一点（见 [technical-rules.md](technical-rules.md) §4）。
4. **`visual_desc` 不参与装配**，仅作核对信息；写错不会影响草稿。
5. **白名单里的历史键不参与装配**：`video_prompt` / `narration` / `custom_image` / `theme_type` 等留着只为兼容旧文件，本技能不写也不读。
6. **画面淡入淡出不是 `add_fade`**：`pyJianYingDraft` 的 `VideoSegment.add_fade` 是**音频**淡化（写 `materials.audio_fades`），对画面毫无作用。画面淡化走入场「渐显」/出场「渐隐」动画；同段已指定入场动画时，淡入淡出**都**退化为 alpha 关键帧 —— 已封在 `write_draft.py` 的 `apply_visual_fade` 里，别绕开它直接调 `add_fade`。
7. **本地直写草稿受剪映版本影响**：`write_draft.py` 按剪映 11.x 结构直写，剪映升级可能使个别动作失效（表现为"草稿能打开但某效果没生效"）；此时跑 `scripts/selftest_draft.py --scan` 定位，处置流程见 [draft-maintenance.md](draft-maintenance.md)。

## 10. 使用示例

### 示例 1：素材齐全，零询问（常态）
- 输入：「这 5 张图 + 2 段视频，按我给的文案排成 9:16 竖屏，每镜 5 秒，配字幕」
- 处理：素材与文案都有 → 输出素材核对表 → **直接开工** → 组装取 `draft_id` → 自动落盘

### 示例 2：缺素材
- 输入：「帮我做个产品介绍的短视频」
- 处理：**没有素材** → 先问「有哪几条图片 / 视频素材？本机路径或链接发我」→ **不进入组装**
- 产出：素材清单询问（≤1 轮 ≤4 题）

### 示例 3：授权代笔字幕
- 输入：「素材给你了，字幕你看着写」
- 处理：命中授权 → 起草字幕并**回显待批**：「第 1 镜『…』/ 第 2 镜『…』，可以吗？」→ 批了才写 `storyboard.json`

### 示例 4：带自备旁白
- 输入：「这 3 个 mp3 是我录的旁白，按顺序配上」
- 处理：用 mutagen 实测各段时长 → 写 `audio_segments.json`（`start` 取同镜字幕起点）→ 组装时传 `--tts_segments`

### 示例 5：中途更换配置
- 输入：「比例改 16:9」
- 处理：直接改 `user_preferences.json` 的 `aspect_ratio`，**无需询问**；回显新配置，下次沿用
