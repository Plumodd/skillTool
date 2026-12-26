# 端到端完整示例（示范用）

> 本文件演示从「使用者交素材」到「草稿落盘」的完整链路。示例中的素材、文案、参数均为演示内容，**不是默认值**。

## 场景

使用者要做一条 **9:16 竖屏、20 秒**的商品展示短片，素材已经在自己电脑上：

```
<素材目录>/主图.jpg          产品主图
<素材目录>/细节1.jpg         细节图
<素材目录>/细节2.jpg         细节图
<素材目录>/实拍.mp4          实拍视频（实测 6.4 秒）
<素材目录>/场景.jpg          使用场景图
<素材目录>/旁白1.mp3         自录旁白（实测 4.4 秒）
<素材目录>/旁白2.mp3         自录旁白（实测 5.1 秒）
```

## 第一步：使用者的原始输入

> 「帮我把这几张图和一个实拍视频拼成一条 9:16 的短片，20 秒左右，配字幕。旁白我录了两段，也一起放进去。素材都在 `<素材目录>/` 里。」

## 第二步：素材核对（技能做）

逐条确认「是什么、放哪一镜、放多久」，**不替使用者补素材**：

| # | 素材 | 类型 | 用途 | 时长 |
|---|---|---|---|---|
| 1 | `主图.jpg` | 图片 | 开场主视觉 | 4 秒 |
| 2 | `细节1.jpg` | 图片 | 细节展示 | 4 秒 |
| 3 | `细节2.jpg` | 图片 | 细节展示 | 4 秒 |
| 4 | `实拍.mp4` | 视频 | 实拍段落 | 4 秒（素材 6.4 秒，够用） |
| 5 | `场景.jpg` | 图片 | 使用场景 | 4 秒 |
| — | `旁白1.mp3` | 音频 | 铺在第 1–2 镜 | 4.4 秒 |
| — | `旁白2.mp3` | 音频 | 铺在第 3–4 镜 | 5.1 秒 |

合计 20 秒 = 5 镜 × 4 秒；第 5 镜无旁白，仅字幕 + BGM。

**要确认的两处**（其余已齐）：
1. 第 5 镜的时长（素材够，但使用者没说要几秒）→ 建议 4 秒
2. 字幕文案（使用者没给）→ 问：你自己写，还是我起草？

使用者回复：「第 5 镜 4 秒。字幕你写吧，写完给我看。」

## 第三步：字幕回显待批（授权代笔的必经步骤）

> 我拟的字幕：
> - 第 1 镜：`一件用了就回不去的小物`
> - 第 2 镜：`细节做工，一目了然`
> - 第 3 镜：`握在手里，刚刚好`
> - 第 4 镜：`实拍无滤镜，所见即所得`
> - 第 5 镜：`日常场景，随手就能用`
>
> 可以吗？要改哪一句直接说。

使用者：「可以。」

## 第四步：编译产物

### `storyboard.json`

```json
{
  "aspect_ratio": "9:16",
  "resolution": "720p",
  "title": {"start": 0, "end": 3, "text": "一件用了就回不去的小物"},
  "shots": [
    {"shot_id": 1, "duration": 4, "visual_desc": "产品主图开场",
     "subtitle": {"start": 0, "end": 4, "text": "一件用了就回不去的小物"}},
    {"shot_id": 2, "duration": 4, "visual_desc": "细节图 1",
     "subtitle": {"start": 4, "end": 8, "text": "细节做工，一目了然"}},
    {"shot_id": 3, "duration": 4, "visual_desc": "细节图 2",
     "subtitle": {"start": 8, "end": 12, "text": "握在手里，刚刚好"}},
    {"shot_id": 4, "duration": 4, "visual_desc": "实拍视频段落",
     "subtitle": {"start": 12, "end": 16, "text": "实拍无滤镜，所见即所得"}},
    {"shot_id": 5, "duration": 4, "visual_desc": "使用场景图",
     "subtitle": {"start": 16, "end": 20, "text": "日常场景，随手就能用"}}
  ]
}
```

> 5 镜 × 4 秒 = 20 秒 ✓；字幕时间轴逐镜累加，`subtitle.start` 与镜序严格对齐 ✓

### `materials.json`

本机路径 → 占位 URL（`/` 保留，只编码其余字符）：

```json
{
  "shots": [
    {"shot_id": 1, "image_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E4%B8%BB%E5%9B%BE.jpg",
     "video_url": null, "fallback": true, "image_engine": "user", "video_engine": "user"},
    {"shot_id": 2, "image_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E7%BB%86%E8%8A%821.jpg",
     "video_url": null, "fallback": true, "image_engine": "user", "video_engine": "user"},
    {"shot_id": 3, "image_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E7%BB%86%E8%8A%822.jpg",
     "video_url": null, "fallback": true, "image_engine": "user", "video_engine": "user"},
    {"shot_id": 4, "image_url": null,
     "video_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E5%AE%9E%E6%8B%8D.mp4",
     "fallback": false, "image_engine": "user", "video_engine": "user"},
    {"shot_id": 5, "image_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E5%9C%BA%E6%99%AF.jpg",
     "video_url": null, "fallback": true, "image_engine": "user", "video_engine": "user"}
  ],
  "image_engine": "user", "video_engine": "user",
  "resolution": "720p", "ratio": "9:16", "fallback_count": 4
}
```

> 第 4 镜有视频 → 走视频轨；其余 4 镜只有图 → 走图片轨（混合模式）。`fallback_count: 4` 即「4 个纯图片镜」。

### `audio_segments.json`

旁白起点取同镜字幕起点；`end` 取实测时长（`旁白1` 4.4 秒、`旁白2` 5.1 秒）：

```json
{"segments": [
  {"shot_id": 1, "audio_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E6%97%81%E7%99%BD1.mp3",
   "start": 0.0, "end": 4.4},
  {"shot_id": 3, "audio_url": "http://local.asset.invalid/__LOCAL__/D%3A/%E7%B4%A0%E6%9D%90/%E6%97%81%E7%99%BD2.mp3",
   "start": 8.0, "end": 13.1}
]}
```

> ⚠️ 第 2 段的 `end` 是 13.1 秒，跨到了第 4 镜（8→12 是第 3 镜，12→16 是第 4 镜）。**这在逐段模式下是允许的**（脚本只检查"不超过总时长"），但会与第 4 镜的字幕重叠。若不想重叠，把旁白换成更短的版本，或把 `end` 压到 12.0 —— 脚本会截断并告警，但**截断不改变语速，听感会突兀**，建议改素材。

### 组装

```bash
<PY> scripts/assemble_draft.py \
  --materials materials.json \
  --storyboard storyboard.json \
  --tts_segments audio_segments.json \
  --tts_enabled true \
  --resolution 720p \
  --output draft_result.json
```

### 下载落盘

```bash
<PY> scripts/download_draft.py --draft_id 202609291236574ea9ccd1
```

## 第五步：回报给使用者的结果

```
草稿ID：202609291236574ea9ccd1
草稿位置：<剪映草稿目录>/202609291236574ea9ccd1
         打开剪映即可看到这个草稿

素材清单：
  第 1 镜  图片  <素材目录>/主图.jpg
  第 2 镜  图片  <素材目录>/细节1.jpg
  第 3 镜  图片  <素材目录>/细节2.jpg
  第 4 镜  视频  <素材目录>/实拍.mp4
  第 5 镜  图片  <素材目录>/场景.jpg
  （草稿 assets\ 内有全部素材副本）

草稿概览：5 镜 ｜ 20 秒 ｜ 视频轨 1 + 图片轨 4 + 字幕轨 5 段 + 标题轨 1 段 + 音频轨 2 段
字幕与字体：已挂字幕轨，思源黑体 SourceHanSansCN-Regular，9:16 字号 11
音频：已挂 2 段旁白；第 5 镜无旁白，需要的话可在剪映里补
配置：本次沿用 9:16 / 720p
```

## 这个示例演示了什么

| 要点 | 体现 |
|---|---|
| **素材全部来自使用者** | 7 条素材，技能一条都没造、没替换 |
| **缺口先问** | 第 5 镜时长、字幕文案各问了一轮 |
| **授权代笔要回显** | 字幕先给出草稿待批，批了才落盘 |
| **混合轨道** | 1 条视频 + 4 条图片，脚本自动分轨 |
| **免上传** | 全部走本机占位 URL，零网络传输 |
| **音频是使用者的** | 技能只算时间窗并挂载，不合成 |
| **越界风险提前暴露** | 示例刻意留了旁白跨镜的例子，说明"不报错"不等于"合适" |
