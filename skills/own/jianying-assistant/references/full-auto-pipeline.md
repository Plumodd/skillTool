# 全自动出片链路（素材进 → AI 剪 → 成片出）

> 并行于原有「草稿生成链路」，互不影响：**同一份 `edit_plan.json` 驱动两路输出** ——
> 可直接发布的 MP4（纯 ffmpeg）+ 可精修的剪映草稿（本地直写）。
> 用户只做两件事：**给素材**、**发布**。
> 落点：`scripts/ingest_media.py`、`scripts/render_video.py`、`scripts/write_draft.py`、`scripts/selftest_draft.py`

---

## 1. 链路

```
素材（本地文件夹 / 上游工作流产物）
  → ① 摄取 ingest_media.py   → media_index.json
  → ② AI 剪辑决策（智能体）  → edit_plan.json          ← 核心：你在这里当剪辑师
  → ③ 规整 + 渲染 render_video.py → 成片.mp4（可直接发布）
  → ④ 直写草稿 write_draft.py     → 剪映草稿（可精修）   ┐ 双交付
                                                        ┘
  → ⑤ 维护 selftest_draft.py（剪映更新后 / 效果不对时用）
```

**为什么渲染用 ffmpeg 而不是剪映**：剪映无官方 API、控件自 7+ 隐藏、UI 自动化违反用户协议；
而 ffmpeg 的 `libass / libx264 / aac / xfade / concat / amix / overlay / zoompan` 全齐。

**ffmpeg 从哪来（2026-10-02 更新 —— 这条链路不再需要人工装 ffmpeg）**
过去要用户自己装发行版并配 PATH，是整条链路唯一的「人工介入点」。现在改由 **pip 的
`imageio-ffmpeg`** 提供（自带全平台预编译 ffmpeg，构建含上述全部能力，wheel≈31MB / 解包≈87MB）：

```bash
<PY> -m pip install imageio-ffmpeg -i https://pypi.tuna.tsinghua.edu.cn/simple --retries 5 --timeout 60
```

探测顺序：**系统 ffprobe** → 系统 ffmpeg 的常见安装目录 → `imageio-ffmpeg` 自带的 ffmpeg。
最后一级**只有 ffmpeg、没有 ffprobe**，此时自动切换解析方式（调用方不需要区分）：

- `ingest_media.py` 解析 `ffmpeg -i` 的 stderr 取元数据 —— 与 ffprobe **逐字段交叉验证通过**
  （宽高 / 帧率 / 编码 / 像素格式 / 音频参数 / 旋转 全部一致），唯一差异是 **duration 精度 0.01s**；
- `render_video.probe_duration()` 同样改为解析 stderr 的 `Duration:` 行。

不会静默降级：真实后端记在 `media_index.json` 的 `probe_backend` 字段，且用 ffmpeg 兜底时
`ingest_media.py` 会往 stderr 打一条 `[WARN]`。

**为什么草稿要「本地直写」而不是走服务端**：服务端产出的是剪映 **5.9 结构**，在本机 11.x 上
**蒙版等高级动作不渲染**（实测）；本地直写按本机剪映代写（见 `draft-maintenance.md`）。

---

## 2. 脚本速查

| 脚本 | 作用 | 关键参数 | 退出码 |
| --- | --- | --- | --- |
| `ingest_media.py` | 遍历素材 → 分类 → 探测元数据（ffprobe；缺则用 ffmpeg 兜底）→ `media_index.json` | `--input`（文件夹或清单） | 2 参数 / 3 既无 ffprobe 也无 ffmpeg / 4 无可用素材 |
| `render_video.py` | 读 `edit_plan.json` → 规整 → 拼接 → 烧字幕 → 混音 → MP4 | `--edit-plan`、`--output`、`--media-index` | 2/3/4/5 |
| `write_draft.py` | 读 `edit_plan.json` + `media_index.json` → 剪映草稿 | `--plan`、`--media-index`、`--draft-root`、`--name`、`--allow-replace`、`--no-advanced` | 2/3/4/5 |
| `selftest_draft.py` | `--make` 生成全动作探针草稿；`--scan` 维护扫描 | `--make` / `--scan`、`--update-state` | 0 干净 / 1 有差异 |

```bash
# 典型一条龙（<PY> = 技能使用的解释器）
<PY> scripts/ingest_media.py     --input "<素材目录>/春日"
# → 智能体读 media_index.json，产出 edit_plan.json（字段契约见本文 §4）
<PY> scripts/render_video.py     --edit-plan edit_plan.json --media-index media_index.json --output 成片.mp4
<PY> scripts/write_draft.py      --plan edit_plan.json --media-index media_index.json --name "春日小猫"
```

---

## 3. `media_index.json` 契约

`ingest_media.py` 产出。`write_draft.py` **只认 `id` 与 `path`**，其余字段供 AI 决策用。

```jsonc
{
  "items": [{
    "id": "v001",              // edit_plan 用它引用素材（必需）
    "type": "video",           // video | image | audio
    "path": "<素材目录>/a.mp4",   // 本机绝对路径，或 http://local.asset.invalid/__LOCAL__/<url编码路径>
    "duration": 5.042,         // 秒
    "width": 720, "height": 1280, "fps": 24.0,
    "vcodec": "h264", "pix_fmt": "yuv420p", "has_audio": false,
    "needs_transcode": false, "transcode_reason": []
  }],
  "summary": { "video_count": 1, "image_count": 1, "audio_count": 1, "total_video_duration": 5.042 }
}
```

顶层另有 `probe_backend`（`"ffprobe"` 或 `"ffmpeg"`）：标明这次是用哪套工具探的。
为 `"ffmpeg"` 时说明系统没装 ffprobe（走的 stderr 解析兜底），此时 **duration 精度为 0.01s**
—— 对本链路（镜头时长按秒级设计）无实质影响，但做逐帧级判断前应知悉。

---

## 4. `edit_plan.json` 契约（AI 剪辑决策的产物）

### 4.1 骨架

```jsonc
{
  "meta": { "title": "春日小猫", "resolution": "720p", "aspect_ratio": "9:16", "fps": 30,
            "style": "温暖治愈" },
  "timeline": [ /* 见 4.2，按顺序累加成时间轴 */ ],
  "transitions": [ { "after_index": 0, "type": "叠化", "duration": 0.5 } ],
  "overlays": [],
  "audio": { "keep_original": true, "original_volume": 1.0,
             "bgm": { "path": "<素材目录>/bgm.mp3", "volume": 0.3, "fade_in": 1.0, "fade_out": 1.0 } },
  "tts":  { "enabled": true, "volume": 1.0,
            "segments": [ { "text": "…", "start": 0.3, "end": 3.7, "audio_path": "…/旁白_1.mp3" } ] },
  "subtitles": [ { "text": "…", "start": 0.3, "end": 2.8, "position": "bottom", "size": "M" } ],
  "titles":    [ { "text": "春日小猫", "start": 0.2, "end": 2.5, "position": "top", "size": "M" } ]
}
```

> **`tts.segments[].audio_path` 必须指向使用者自备的音频文件**（旁白 / 配音）—— 本技能**不合成语音**，`text` 仅供人工对照，不会据它生成音频。
> **时间单位统一用「秒」**（浮点）。脚本内部转微秒。
> `transitions[].after_index` = 加在**第 index 段的出点**（不是"第 index 段之前"）。
> `position` / `size` 是**档位**、不是坐标 —— 详见 §4.4。两者都可省，省了按轨道默认值走。

### 4.2 `timeline[]` 每段可用字段

```jsonc
{
  "index": 0,                  // 建议写，便于对照；脚本按数组顺序处理
  "source_id": "v001",         // 必需，指向 media_index.items[].id
  "src_in": 0.0,               // 入点（秒）；不给则从 0 开始
  "src_out": 3.0,              // 出点（秒）；不给则等于 duration
  "duration": 3.0,             // 该镜头在时间轴上的长度（秒）
  "volume": 0.0,               // 该段原声音量；audio.keep_original=false 时默认 0

  // ── 以下都可选，缺失即不加该动作 ──
  "motion": "zoom_in",          // zoom_in|zoom_out|pan_left|pan_right|pan_up|pan_down|ken_burns
                                // 也可写对象：{"type":"zoom_in","scale_from":1.0,"scale_to":1.2}
  "color":  { "filter": "高清黑白", "intensity": 70 },   // 可简写为字符串 "高清黑白"
  "mask":   { "type": "circle", "size": 0.6, "center_x": 0, "center_y": 0,
              "rotation": 0, "feather": 0, "invert": false },
             // type 支持中文别名：圆形/矩形/线性/镜面/星形/爱心
  "animation": { "type": "渐显", "duration": 0.8 },       // 入场动画；可简写为字符串
  "fade":  { "in": 0.3, "out": 0.3 }                      // **画面**淡入淡出（秒），见下
}
```

> ⚠️ **`fade` 是「画面」淡化，不是音频淡化** —— 这条踩过坑，务必分清：
>
> | 想要的 | 该写什么 | 落到草稿的哪里 |
> |---|---|---|
> | 画面淡入/淡出 | 段级 `"fade": {"in":..,"out":..}` | 入场动画「渐显」+ 出场动画「渐隐」（剪映动画面板可见可改） |
> | 同段已有入场动画时的"画面淡入" | 同上，脚本**自动**退化 | `common_keyframes` 里的不透明度关键帧（alpha 0→1） |
> | **声音**淡入/淡出（BGM） | `audio.bgm.fade_in` / `fade_out` | `materials.audio_fades` |
>
> 画面淡入/淡出**各不超过该段时长的 45%**，超了按上限收窄并告警。
> 实现见 `scripts/write_draft.py: apply_visual_fade()`。
> ❌ **不要**用 `pyJianYingDraft` 的 `VideoSegment.add_fade` 做画面淡化：它是**音频**淡化
> （docstring 原文「仅对有音轨的视频片段有效」），画面上不会有任何变化。

**字段容错**（脚本会告警但不崩）：
- 未知 `motion` / 滤镜名 / 转场名 / 蒙版类型 → 跳过该动作 + 明确告警，其余照写；
- 取用范围超出素材实际长度 → 自动收窄并告警（**不会**让整条链路崩掉）；
- 同轨时间重叠（标题与首条字幕同时出现是常见情况）→ 脚本已把标题与字幕分到两条轨。

### 4.3 转场 / 动画 / 滤镜名怎么写

写**剪映展示名**（脚本内置常见英文别名兜底）：

| 类别 | 可直接用的名 | 别名 |
| --- | --- | --- |
| 转场 | `叠化`、`闪白`、`黑场`、`向左擦除`… （剪映共 451 种） | `fade`→叠化、`white_flash`→闪白 |
| 入场动画 | `渐显`、`放大`、`缩小`、`向左滑动`…（153 种） | `fade_in`→渐显、`zoom_in`→放大 |
| 滤镜 | `高清黑白`、`GR正片`、`INS暗`…（1042 种） | `bw`/`grayscale`→高清黑白 |

> 名称**必须与剪映展示名一致**，未匹配的动作不会生效 —— 所以脚本对未匹配一律告警。

### 4.4 标题 / 字幕的**位置与字号**（档位制）

**为什么给档位而不是坐标**：平台安全区（顶部/底部被 UI 遮掉多少）是**会随版本变的外部
知识**，让模型去记坐标必然记错；档位把它收敛成「这段字放上/中/下」，坐标换算留在
`scripts/style_tables.py`，平台改规则时只改一处。

| 字段 | 取值 | 默认 | 含义 |
| --- | --- | --- | --- |
| `position` | `top` / `center` / `bottom` | 标题 `top`、字幕 `bottom` | 文字块**垂直中心**落点，**按画面比例取**（见下表） |
| `size` | `S` / `M` / `L` | `M` | 相对该比例**基准字号** ×0.8 / ×1.0 / ×1.25 |
| `font_size` | 数值 | — | 直接给绝对字号，优先级高于 `size`（旧字段，保留兼容） |

- 接受中英文别名：`上`/`顶部`/`upper`/`head` → `top`；`中`/`居中`/`middle` → `center`；
  `下`/`底部`/`lower` → `bottom`；`小`/`大` → `S`/`L`。**无法识别时静默回退默认值**，不报错。
- **落点按画面比例取**（2026-10-02 起，不再四比例共用一套）：

  | 比例 | `top` | `center` | `bottom` |
  | --- | --- | --- | --- |
  | 9:16 竖屏 | 25% | 50% | 75% |
  | 16:9 横屏 / 4:3 | 22% | 50% | 85% |
  | 1:1 方形 | 27% | 50% | 80% |
  | 3:4 | 22% | 50% | 80% |
  | 4:5 | 30% | 50% | 82% |

  依据：竖屏底部叠着平台 UI（禁区 14~25%）→ 文案 75%；横屏底部只有点一下才出现的
  播放器控件（5~8%）→ 文案可到 85%；方形是 Meta 官方「文字落 15~85%、避底部 20%」；
  3:4 是小红书官方「上下各留 10%」。**底部禁区不是跨比例通用的**，故四比例不共用一套值
  （旧实现 `20%/75%` 一套走天下，导致非竖屏文案一律偏高 3~13 个点）。认不出的比例
  回落竖屏口径。

  > 📌 2026-10-02 裁决：**3:4 从 30%/82% 改为 22%/80%** —— 原标题值取自小红书**封面图文**
  > 的标题位（静态排版），视频 hook 标题应更贴上部（对齐 16:9）；原 82% 在双行时块底
  > 88.8%，离 90% 红线仅 1.3 个点。同源的 **4:5 未改**（用户只指定 3:4），两值现已不同。
  > **1:1 的 80% 经核算会超 Meta「避底 20%」红线 3 个点（双行 6.8 点），用户决定维持原状。**
- ⚠️ 百分比是**文字块中心**；行业常说的「字幕基线落在 70~80%」指的是**底边**，两者差
  半个字高（字高 6% 时约 3%）—— 跟行业数据对照前先换算，别直接拿 70~80% 比 75%。
- 落点已双向核验：草稿侧读 `draft_info.json` 的 `clip.transform.y`、渲染侧抽帧量近白
  像素包围盒，四比例各项偏差 ≤0.62%（见 `_test_text_position.py`）。

**两条路都吃同一套档位**（2026-10-02 起统一）：

| 路线 | 位置怎么落 | 字号怎么落 |
| --- | --- | --- |
| `write_draft.py`（草稿） | `transform_y`（单位 = 半个画布高） | 基准字号表 × `size` 倍数 |
| `render_video.py`（MP4） | ASS 内联 `\an5\pos(x,y)` 逐条覆盖 | 目标**字形高**：字幕 6%、标题 8% 画面高 |

⚠️ **服务端路（`assemble_draft.py`）整片只支持一档位置**：它的 `add_captions` 一次调用
只吃一个 `transform_y`。字幕里出现多档时会取**多数档**并打印告警；要逐段不同位置必须走
`write_draft.py`。

**选档位的经验规则**（给 AI 的决策依据，不是硬约束）：
- 主体（人脸/产品）在画面上半部 → 字幕 `bottom`（默认，最不容易压主体）
- 主体在下半部（俯拍产品、桌面平铺）→ 字幕 `top`
- 主体满屏居中（特写、空镜）→ `center`
- **同一场景内尽量保持同一档**：字幕忽上忽下比位置不完美更难看
- 文案长（约 >12 字）→ `size` 降 `S`，免得一行顶到两侧；短强调句可用 `L`

---

## 5. 双交付的关系

| | `render_video.py`（MP4） | `write_draft.py`（草稿） |
| --- | --- | --- |
| 产物 | H.264 + AAC + faststart，可直接发布 | 剪映草稿目录，可打开精修 |
| 依赖 | 纯 ffmpeg | 剪映版本（结构随代变化） |
| 字幕 | **烧录进画面**（不可再改） | 文字（剪映里可编辑） |
| 特殊能力 | 卡点、Ken Burns、精确混音 | 蒙版、关键帧、入场动画、镜头级滤镜 |
| 坏了怎么办 | 基本不会 | 见 `draft-maintenance.md` §5 兜底 |

**同一份 `edit_plan.json` 两边都能吃** —— 不要在两条路之间维护两份不同的计划。

---

## 6. 已知坑（都踩过）

| 坑 | 现象 | 规避 |
| --- | --- | --- |
| 时间单位 | 草稿里每段变成几微秒（JSON 看不出，剪映里全是 0 秒） | 一律走 `write_draft._us()`；`trange()` 的**数字**参数是微秒，字符串 `"3s"` 才是秒 |
| ffmpeg 参数顺序 | `Option vf cannot be applied to input url` | 所有 `-i` 必须集中在最前，输出选项放后面 |
| 素材超出时长 | `ValueError: 截取的素材时间范围…超出了素材时长` | 已在 `write_draft` 内做收窄 + 告警 |
| 同轨重叠 | `SegmentOverlap` | 标题 / 字幕分轨 |
| 蒙版旧结构 | 剪映 11.x 里不渲染 | 必须 `common_mask` + `enable_video_mask`（见 `draft-maintenance.md`） |

---

## 7. 与原有链路的关系

- `scripts/assemble_draft.py`（服务端路）**保持原样**，作为并行分支：服务端可用时基础动作仍能跑。
- 两条路消费同一份 `edit_plan.json`，但服务端路产出 5.9 结构 —— **要蒙版/关键帧等本机生效的动作，走 `write_draft.py`**。
- `references/interface-contract.md` 里的素材契约（含 `__LOCAL__` 免上传占位）对两条路都适用。
