# 转码、超清、增强与检测

> 读它之前：任务是现成视频的编码 / 封装转换、低码率超清、画质增强、画质评分或暗水印。先按目标选工具；各工具完整参数以实时 `--schema` 为准。

## 1. 工具对照

| 工具 | 用途 | 生命周期 | 关键档位 |
|---|---|---|---|
| `video transcode-video` | 编码格式、分辨率、码率、I 帧间隔、封装格式转换 | 异步 | 编码 h264/h265；封装 MP4/FLV/MPEGTS；crf/abr/cbr |
| `video martencode-video` | 极智超清：转码时按场景 / 动作 / 内容 / 纹理选最优编码参数，较低码率输出主观画质更优 | 异步 | 缩放模式同转码 |
| `video enhance-video` | AI 去噪、色彩增强、增晰、瑕疵修复、超分 | 异步 | standard / professional；scene 预设；natural / hd |
| `video assess-video-quality` | VQScore 画质评分（公网可访问视频） | 异步 | 评分结果 |
| `video add-video-invisible-watermark` | 不影响观感地嵌入数字信息，版权保护 / 泄露溯源 / 真实性校验 | 异步 | low / normal / high 强度 |
| `video extract-video-invisible-watermark` | 从已嵌水印视频解析还原数字信息；多次嵌入可提取全部 | 异步 | 分辨率最高 4K |

## 2. 转码要点

- **编码**：`video.codec` 支持 h264、h265（默认 h264）。
- **码率模式**：`crf`（默认，尽量保持 crf 指定视觉质量，以 bitrate_kbps 限瞬时码率）、`abr`（平均码率贴近目标，适合控制文件大小）、`cbr`（每秒严格恒定码率，适合带宽稳定的流媒体）。`bitrate_crf` 范围 0–51，越小画质越高、体积越大，0 无损；`bitrate_kbps` 10–50000。
- **缩放**：`scale_type` 0 跟随片源不缩放（最高 8K）；1 按短边 / 长边（最高 4K）；2 按宽 / 高（最高 4K）。`scale_mode`：0 不上采（源大于目标缩小，小于保持原尺寸）；1 拉伸上采（可能变形）；2 补黑边上采（等比缩入目标框，黑边填充）。
- **帧率**：`fps` 1–240；`fps_mode` vfr（fps 为最高帧率）/ cfr（强制恒定）。未提供 fps 时遵循原片帧率并忽略 fps_mode。
- **HDR**：`is_hdr_to_sdr` true 转 SDR，false 保留 HDR。
- **音频**：不传 audio 时音频用 aac 编码，其他参数跟随源文件；音频编码当前仅 aac；响度均衡 `volume_method=2Pass` 时三个响度参数必填。
- **封装**：MP4、FLV、MPEGTS；`metadata_keep_tags` / `metadata_add_tags` 对 MPEGTS 无效。
- **输入**：mp4、mov、mkv、flv、ts、avi、wmv 等；本地路径与公网 URL。

## 3. 极智超清

- 在转码链路内做场景自适应编码优化；缩放模式与转码一致（不上采 / 拉伸 / 补黑边）。
- 目标是"较低码率 + 主观画质更优"，降低带宽成本；不等同于 AI 超分或增强，需要增晰 / 修复时选 `enhance-video`。

## 4. 画质增强

- **版本**：`standard`（默认，兼顾速度与画质，内置十余种高频增强算法，适合分发场景）；`professional`（极致画质，三十余种深度 AI 算法，适合影视级制作；支持 `bit_depth` 8/10/12/16 与 prores/ffv1/exr 编码）。
- **场景预设**（仅 standard）：`common` 通用；`ugc` 修复多次压缩 / 传输造成的模糊、块效应、色带；`short_series` 人像增强与细节强化；`aigc` 大模型低分辨率视频超分并重绘细节；`old_film` 老片修复（时域去噪、划痕、闪烁、色偏）。
- **风格**：`hd`（默认，锐利清晰）；`natural`（降低增强强度，锐化痕迹更少）。
- **目标规格**：`resolution` 240p–8k，与 `resolution_limit`（短边像素 128–4320）互斥；`fps` 15–120，建议不超原片 4 倍；`bitrate_level` low/medium/high；同时指定 bitrate 与 bitrate_level 时仅 bitrate 生效。
- **输入限制**：建议单文件 ≤10 GB；分辨率最高 2K，长边 360–2560，短边 360–1440。专业版 16bit 任务单任务串行，处理时间可能较长；prores/ffv1/exr 不支持指定码率。

## 5. 画质检测

- `assess-video-quality` 返回 VQScore 评分；用于质量监控、低质筛查、审核、排序与数据清洗。
- 输入需公网可访问；异步任务，查终态取评分。检测不替代人工审片，不自动触发增强或修复。

## 6. 暗水印

- 嵌入强度：`low` 低强度；`normal` 标准（画质与抗攻击平衡，默认）；`high` 抗攻击更强，对画面潜在影响更大。
- 提取可还原同一视频中多次嵌入的全部水印信息；提取输入分辨率最高 4K。
- 水印数字信息由调用方提供；不在产物或日志中写入鉴权值。

## 7. 输出与交付

- 异步工具返回 `task_id`，用 `shared query-task` 查终态；成功终态的 `video_url` 为有效期 24 小时的 HTTPS 临时下载链接，只作产物引用交付，不外发裸链接。
- 转码 / 超清终态通常返回时长、分辨率、编码与输出链接；增强终态返回时长、帧率、分辨率、实际版本与输出链接。
- 不把输入素材地址、任务 ID 或推测地址当作产物；多步处理用前一步真实输出地址作为下一步输入。
