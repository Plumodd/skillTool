---
name: media-toolkit
description: 现成音视频与图片素材的后期处理工具箱：视频字幕识别（ASR 语音转字幕、画面 OCR）、字幕擦除、转码与压缩、极智超清、画质增强与画质检测、视频理解与摘要、语义分段、人像/绿幕抠像、人脸打码、暗水印添加与提取、视频元信息查询，以及图片背景移除（抠图）、质量优先瘦身、OCR 文字识别、画质评估、人脸打码与元信息查询。当用户提到字幕、转字幕、听写、视频 OCR、擦字幕、去字幕、去水印、转码、压缩、超清、画质增强、画质检测、视频理解、摘要、标签、语义切片、抠像、抠图、换背景、打码、人脸模糊、图片瘦身、OCR、图片评估、元信息、分辨率码率探测时使用。触发词：字幕、转码、压缩、画质增强、极智超清、去水印、擦字幕、视频理解、摘要、分镜理解、语义分段、抠像、人像抠图、绿幕抠图、打码、马赛克、人脸模糊、图片瘦身、OCR、文字识别、画质评估、VQScore、暗水印、元信息探测。
---

# media-toolkit

现成素材的后期处理入口：判断对象是视频还是图片、目标是哪一类处理，再从封闭白名单选定工具并读取对应参考。本族只做既有素材处理；从零生成图片归 `creative-image`，生成视频归 `creative-video`。

## 第一准则：工具范围封闭（最高优先级）

1. 下方白名单是本族管理的完整工具集合；清单外的 MediaKit 工具不得加载说明、读取参数或执行调用。
2. 名称相似、CLI 能执行、模型已有知识、历史上下文或用户点名，都不能扩展白名单；清单或参考缺失、冲突时停止本族流程，不猜测补回工具。
3. 禁止用 CLI 的领域枚举、全量 `--help` 或领域级 `--help` 发现组外工具；先从白名单选定工具，仅读取该工具的 `--help`、`--schema` 核对参数。
4. 域间流程只能组合本表列出的工具；前置探测、修复与重试同样在白名单内。
5. 需求超出清单时停止本族流程并说明边界；不提交组外调用，不用已允许工具冒充缺失能力。目标不明确时先澄清。

## 路由判断表

| 用户目标 | 工具（白名单） | 生命周期 | 参考 |
|---|---|---|---|
| 语音转字幕 / 听写对白（识别音轨语音，非画面硬字幕） | `video asr-subtitles` | 异步 | `references/video-subtitle.md` |
| 识别画面烧录的字幕 / 文字（OCR，带时间戳） | `video video-ocr` | 异步 | `references/video-subtitle.md` |
| 擦除画面字幕 / 文本，无痕还原画面 | `video erase-video-subtitle-pro` | 异步 | `references/video-subtitle.md` |
| 转码：编码、分辨率、码率、帧率、封装格式转换 | `video transcode-video` | 异步 | `references/video-transcode-quality.md` |
| 低码率主观画质更优的极智超清 | `video martencode-video` | 异步 | `references/video-transcode-quality.md` |
| AI 画质增强：去噪、增晰、修复、超分 | `video enhance-video` | 异步 | `references/video-transcode-quality.md` |
| 画质评分（VQScore）检测 | `video assess-video-quality` | 异步 | `references/video-transcode-quality.md` |
| 视频理解：审核、检索、标签、摘要、分镜理解 | `video video-understand-router` | 异步 | `references/video-understand.md` |
| 长视频按语义切分为独立素材片段 | `video semantic-segment` | 异步 | `references/video-understand.md` |
| 人像主体抠图，透明或纯色背景 | `video matte-portrait-video` | 异步 | `references/video-understand.md` |
| 绿幕 / 纯色背景抠图 | `video matte-greenscreen-video` | 异步 | `references/video-understand.md` |
| 视频人脸打码（马赛克 / 高斯模糊） | `video face-blur-video` | 异步 | `references/video-understand.md` |
| 视频暗水印嵌入 / 提取溯源 | `video add-video-invisible-watermark`、`video extract-video-invisible-watermark` | 异步 | `references/video-understand.md` |
| 视频元信息探测（时长、流、分辨率、编码等） | `video probe-video-metadata` | 异步 | `references/batch-and-limits.md` |
| 图片背景移除（人像 / 商品 / 通用） | `image remove-image-background` | 同步 | `references/image-tools.md` |
| 图片质量优先瘦身（AI 缩体积，修复毛刺彩噪） | `image slim-image` | 同步 | `references/image-tools.md` |
| 图片 OCR：印刷 / 手写文字、坐标与置信度 | `image image-ocr` | 同步 | `references/image-tools.md` |
| 图片画质与美学评分 | `image evaluate-image-quality` | 同步 | `references/image-tools.md` |
| 图片人脸打码 | `image face-blur-image` | 同步 | `references/image-tools.md` |
| 图片元信息 / 主题色 / Alpha / BlurHash | `image probe-image-metadata` | 同步 | `references/image-tools.md` |
| 查询白名单工具返回的真实 `task_id` | `shared query-task` | 同步 | `references/batch-and-limits.md` |

只说明媒体类型、未说明处理目标时先澄清；一个请求含多个阶段时按实际目标选工具，只组合清单内能力。语音转字幕、画面字幕读取、字幕擦除、字幕压制不是同一操作。

## 工作顺序

1. 按对象与目标从路由表选定工具；对象或目标不明先澄清。
2. 读取对应参考文件，再读取该工具实时 `--help` / `--schema` 核对当前合同。
3. 必填参数来自用户真实输入；可选参数仅在用户明确提供或可从意图准确确定时填写；不能准确确定时省略，确属必需先澄清；不伪造 URL、文件、枚举或业务参数。
4. 限制依赖时长、分辨率、大小、封装、编码、码率、采样率或声道而用户未提供可信元信息时，先用 `probe-video-metadata` 探测并逐项比对；超限或不兼容时停止并要求调整输入，不盲目调用。
5. 异步工具返回 `task_id` 后用 `shared query-task` 查终态；成功终态的真实媒体结果才可交付。

## 输入规格与限制（基线）

各工具完整限制以其参考与实时 schema 为准；常见基线：

- **视频输入**：mp4、flv、ts、avi、mov、wmv、mkv 等主流格式；支持本地文件路径与公网 HTTP/HTTPS URL；单个视频时长通常 ≤2 小时（ASR ≤3 小时）；增强输入建议单文件 ≤10 GB、分辨率最高 2K。
- **图片输入**：OCR 长边 ≤3840 px、短边 ≤2160 px、单张 ≤10 MB；元信息探测宽高 ≤10000 px、建议 ≤35 MB；格式按工具枚举。
- **媒体输入适配**：业务参数需要公网可访问媒体而用户仅给本机路径时，由 CLI 的 Cloud 输入适配器处理上传，无需新增上传命令或参数。
- **产物交付**：必须使用本次 CLI 成功结果中真实、可消费的输出链接；同步结果直接读输出字段，异步先查原任务；不得把输入地址、任务 ID、示例或推测地址当作产物。多步骤处理中，后续操作直接使用前一步真实输出地址作为输入，不先下载为本地文件。

## 批量与并发

- 本族不内置并发编排；单批处理数量、并发上限按宿主与后端规则执行，不在参考外假设批量额度。
- 同一请求的多阶段处理串行推进：前一步成功取得真实输出地址后，再进入下一步；未成功终态不向下传产物。
- 幂等：异步任务首次提交默认不传 `client_token`；因网络超时 / 响应丢失重试同一提交时复用原 token；任务已有结果后用户要求"重跑"必须生成新 token；新对话重发且参数齐全时生成新 token，参数不足先澄清。已有 `task_id` 且未完成时只查询原任务，不重新提交。
- 完整批量、轮询与并发约定见 `references/batch-and-limits.md`。

## 失败回退

- **输入超限 / 格式不兼容**：停止并说明原限制，要求用户更换或调整输入；不调用清单外的缩放 / 压缩工具，不承诺瘦身一定满足后续工具限制。
- **任务失败 / 取消**：按错误信息处理，不重复轮询同一失败任务；参数问题修正后按幂等规则用新 token 重新提交。
- **工具缺失或鉴权不可用**：停止执行并说明；不在命令、配置或输出中写入鉴权值。
- **需求超白名单**：停止本族流程并说明不支持；不先用无关探测或邻近工具冒充。
- 常见错误分类与处置见 `references/troubleshooting.md`。

## 边界

- **归本族**：现成视频 / 图片的识别、擦除、转码、增强、检测、理解、分段、抠像、打码、水印、元信息与质量优先瘦身。
- **归 `creative-image`**：从零生成位图 / 矢量图、生成式改图、参考融合。
- **归 `creative-video`**：文生 / 图生视频、分镜与短剧规划、运镜与配音设计。
- **不归本族**：音频转码、人声与背景声分离、人声片段定位（音频域）；把字幕文件压制到现成视频（剪辑域）；剪辑、拼接、混音、合流、滤镜；文档类 PDF、PPT、表格制作。
- 本族不读取、不保存凭据；用户当场提供的文件与网址是唯一允许的外部输入。

## 参考

- `references/video-subtitle.md` — ASR 语音转字幕、画面 OCR、字幕擦除
- `references/video-transcode-quality.md` — 转码、极智超清、画质增强、画质检测、暗水印
- `references/video-understand.md` — 视频理解、语义分段、抠像、人脸打码
- `references/image-tools.md` — 图片抠图、瘦身、OCR、评估、打码、元信息
- `references/batch-and-limits.md` — 输入规格、异步轮询、幂等、批量并发与交付约定
- `references/troubleshooting.md` — 错误分类、回退策略与边界澄清
