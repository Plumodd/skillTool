---
name: bailian-media-api
description: 使用阿里百炼CLI完成图像生成与编辑、图生视频和语音合成：Qwen-Image参考图海报、Wan或happyhorse视频任务、TTS分段配音、任务查询与结果留档。当用户指定阿里、百炼、通义千问或万相API生成图片、视频、语音，或要求复用既有百炼凭据时使用。触发词：阿里百炼、Bailian、bl image、qwen-image、wan、happyhorse、speech synthesize。
---

# 阿里百炼媒体 API 工作流

用用户已配置的百炼 CLI 完成可复现的图像、视频和语音任务。先确认命令与模型能力，再提交计费请求；不假设本地 OpenAI 兼容连接器拥有图像、视频或语音路由。

## 路由

| 需求 | 入口 | 先核对 |
|---|---|---|
| 文生图、参考图编辑、无字海报 | `bl image generate/edit` | 模型、参考顺序、尺寸、数量、输出目录 |
| 文生视频、首尾帧图生视频 | `bl video generate` | 模型是否支持首尾帧、输入 URL、时长、分辨率、异步任务 |
| 查询既有视频任务 | `bl video task get` | 使用原 `task_id`，不要重复生成 |
| 中文 TTS、分段旁白 | `bl speech synthesize` | 模型与音色匹配、输出文件、实际音频时长 |
| 查模型与音色 | `bl model search`、`bl speech synthesize --list-voices` | 以当前账户和 CLI 返回为准 |

具体命令模板读 `references/commands.md`。新命令或不熟悉的参数先运行 `--help` 或 `--introspect`，不要凭旧经验猜 schema。

## 调用前

1. 用 `bl auth status` 检查既有凭据，不读取、打印或复制完整 API Key。
2. 用 `bl model search --query <关键词> --output json` 确认模型存在与用途。
3. 检查目标子命令帮助；图像、视频、音频能力不能从本地连接器仅有 `/chat/completions` 或 `/video/generations` 推断出来。
4. 用户指定百炼时保留该路由。需要改用其他服务必须先说明，不静默替换后仍声称百炼成功。

## 图像

- 参考图使用重复 `--image` 传入；提示词中的“图1／图2”必须与实际顺序一致。
- 需要严格构图时关闭提示扩写；先单张试跑，再决定是否批量。
- 海报优先生成无字底图，中文标题、署名和标志后期排版。用户要自行 PS 加字时只交付干净 PNG。
- 保存原始 JSON、实际图片、完整提示词与生产记录；记录中删除密钥、账户隐私和无关路径。

## 视频

- 图生视频按当前帮助提供 URL；不要假定所有 `--image` 都接受本地路径。
- 首尾帧模式同时提供首帧与尾帧，并确认模型支持；不把不支持的任务失败写成内容问题。
- 异步创建后保存 `task_id`。超时、断连或结果不明时先 `task get`，不重复创建。
- 余额不足是计费状态，不等于所有模型不可用；记录失败任务与错误，不伪造成品。

## 语音

- 先用 `--list-voices` 查询模型支持的音色，再选定全片统一音色。
- 长旁白逐段生成并测量时长，再交 `edited-video-voiceover` 装配；不要一次合成后猜测每句切点。
- 保存实际返回的模型、音色与文件参数。内置其他 TTS 繁忙不能证明百炼也不可用，反之亦然。

## 硬约束

- 不把 API Key 写进技能、日志、提示词、生产记录或交付文档。
- 默认 `n=1`、并发为 1；未经明确批准不批量提交付费任务。
- 不用 `--dry-run` 的结果冒充真实生成，不把 HTTP 成功当作媒体文件已下载并验收。
- 任务终态、输出 URL、本地文件与错误均按实际记录；失败不补写虚假产物。

## 边界与回退

- 文物数字复原整体编排：`heritage-restoration-film`。
- 时间轴旁白装配：`edited-video-voiceover`。
- 本机 ComfyUI 生成与超分：`local-ai-video-pipeline`。
- 凭据缺失、余额不足或权限不足时说明需要用户处理的事项，不绕过账户限制。
