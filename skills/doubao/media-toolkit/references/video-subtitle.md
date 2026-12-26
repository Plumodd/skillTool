# 字幕识别与擦除

> 读它之前：任务对象是现成视频，目标与语音字幕、画面文字或字幕擦除有关。先分清三类操作：ASR 识别音轨语音、OCR 识别画面文字、擦除还原画面；三者不是同一操作，不可互相替代。

## 1. 工具对照

| 工具 | 识别 / 处理对象 | 生命周期 | 关键输入 |
|---|---|---|---|
| `video asr-subtitles` | 视频音轨中的语音，或独立音频；输出带时间戳字幕文本 | 异步 | `video_url` 或 `audio_url`；语种、内容类型、置信度 / 说话人可选 |
| `video video-ocr` | 画面烧录的字幕 / 文字；输出带时间戳与位置的结构化文本 | 异步 | `video_url`；模式可选 |
| `video erase-video-subtitle-pro` | 画面字幕 / 文本无痕擦除，最大程度还原画面 | 异步 | `video_url`；擦除模式、位置框、时间窗、编码模式可选 |

## 2. ASR 语音转字幕

- **前置探测**：用 `video_url` 时识别对象是音轨语音，不是画面字幕。用户未提供可信音轨信息时，必须先 `probe-video-metadata` 探测同一视频并查终态；仅当 `audio_stream_meta` 表明存在有效音频流才继续。`audio_stream_meta` 为 null、缺失或无法确认时停止，告知用户无可识别音轨或音轨不可确认，请更换含音轨视频或改用 `audio_url` 提交独立音频；不得未确认音轨盲目调用 ASR。
- **素材要求**：语音识别需要真实可读取的音频或视频；`audio_url` 与 `video_url` 均未提供时先索取素材，不发起无素材识别。音频支持 mp3、m4a、wav 等；视频支持 mp4、flv、ts、avi、mov、wmv、mkv 等；时长 ≤3 小时；`video_url` 与 `audio_url` 同时存在时优先 `video_url`。
- **可选参数**：`content_type`（speech 普通说话 / singing 唱歌，留空自动探测）；`language`（cmn-Hans-CN、eng-US、spa-ES、ind-ID，留空自动探测）；`enable_confidence` 返回每段置信度；`enable_speaker_info` 返回说话人标识。布尔参数写成 `--enable-confidence=true` 或裸 `--enable-confidence`，禁止空格传值。
- **输出**：`subtitles[]` 含 `start_time`、`end_time`、`subtitle_text`，可选 `confidence`（0–1）、`speaker`。

## 3. 画面字幕 OCR

- 识别画面中的字幕信息（硬字幕、画面文字），输出带时间戳的结构化文本；与 ASR 区分：ASR 听声音，OCR 看画面。
- `video-ocr` 单文件视频时长不得超过 10 分钟；超出时告知用户无法对整段视频走该定位流程，不发起整段 OCR 任务。
- Detailed 模式返回 `text_location`（像素坐标）与 `text_label`（Subtitle 等），可作为擦除定位依据。

## 4. 精细化字幕擦除

### 4.1 先定位再擦除（推荐工作流）

1. 先向用户确认是否发起 `video-ocr` 的 Detailed 模式定位字幕时间与位置，降低误擦台标、水印、标题等其他画面文字的风险。用户明确要求先 OCR 定位视为已确认；用户明确要求直接擦除或拒绝定位时跳过。
2. OCR 终态结果中筛选 `text_label` 为 `Subtitle` 的条目；用 `start_time`/`end_time` 定时段，用 `text_location` 定字幕框。
3. 像素坐标转归一化比例：画面宽 W、高 H，`top_left_x/W`、`bottom_right_x/W` 为横比，`top_left_y/H`、`bottom_right_y/H` 为纵比，保持 [0,1]；宽高与帧率取自源信息或 `probe-video-metadata`（帧率读 `video_stream_meta.fps`）。描边 / 阴影可在不出画面前提下外留边距。
4. 时间扩边：有效帧率 F，固定扩边帧数 K=6，Δ=K/F 秒；起始 `max(0, start-Δ)`，结束 `min(D, end+Δ)`；取不到有效帧率时不执行依赖帧扩边的精细擦除流程，向用户说明。
5. 相邻 Subtitle 条目、矩形相交或接触、时间间隔 ≤4/F 秒时合并为连续擦除窗；起止取最小 / 最大值，矩形取外接矩形；位置明显变化或间隔超 4/F 秒不合并。
6. 位置贯穿整段用顶层 `--erase-ratio-location`；位置随时间变化用 `--time-segment-filter`（mode `selected`，各段写对应归一化矩形）。分段擦除框不同时传顶层位置框；执行前核对 `end_time > start_time`、右下坐标大于左上、所选区域未覆盖需保留的台标 / 水印 / 标题。

### 4.2 模式与选项

- `mode`：`Subtitle`（默认，擦除字幕文本，默认仅处理画面下半部分；配位置框时只处理自定义框与下半部分交集）；`Text`（擦除字幕及人名、地名等其他文本，不含牌匾等场景文字，默认检测整幅画面）。
- `model_version`：豆包版仅 `v5`；优化 AIGC 视频擦后闪烁、带阴影字幕效果与误擦，并提升速度。
- `output_encode_mode`：`Quality`（默认，高码率，画质好、体积可能更大）；`Size`（保证一定画质下输出码率接近源文件）。
- `subtitle_filter`：按文字高度与水平居中程度辅助判定字幕，避免误擦大标题 / 台标 / 水印；仅 Subtitle 模式生效。
- 擦除框最多 20 个；归一化坐标原点左上，右下 (1,1)。

### 4.3 幂等纪律

- OCR 定位与精细化擦除是两个独立异步任务；首次执行不主动生成 `client_token`。
- 只有用户明确要求某阶段重跑 / 重新发起时，才为该阶段生成新 token；整个流程重发时 OCR 与擦除分别生成不同新 token，不得复用；不得把 OCR 阶段 token 复用于擦除阶段。
- OCR 只提供定位依据，不会自动触发擦除；先检查 OCR 终态结果，再构造擦除参数。

## 5. 边界

- 把已有字幕文件或带时间信息的文本压制到现成视频，属剪辑域，不在本族白名单。
- 本族不恢复剪辑、拼接、混音、合流或滤镜；擦除只处理字幕 / 文本区域还原，不做其他画面修复承诺。
- 工具实时参数以 `mediakit-cli video <tool> --schema` 为准。
