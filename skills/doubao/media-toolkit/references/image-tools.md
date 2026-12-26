# 图片工具：抠图、瘦身、OCR、评估、打码与元信息

> 读它之前：任务对象是现成图片。工具均为同步生命周期，直接返回业务结果；输入限制以各工具实时 schema 为准。

## 1. 工具对照

| 工具 | 用途 | 输入基线 |
|---|---|---|
| `image remove-image-background` | 保留主体、移除背景生成透明图；人像 / 商品 / 通用场景；可加主体描边或裁去多余透明区 | ≤10 MB；png/jpg/jpeg/webp/tiff/bmp/heic；短边 ≤4320，长边 ≤7680 |
| `image slim-image` | AI 质量优先瘦身：缩体积并修复毛刺、彩噪、块效应，增强边缘纹理 | ≤50 MB；jpeg/jpg/png/heic/avif/webp；宽高 ≤10000，最大像素总数 100000 |
| `image image-ocr` | 识别印刷 / 手写文字，返回文本块、位置坐标与置信度 | ≤10 MB；png/jpg/jpeg/webp/tiff/bmp/heic；长边 ≤3840，短边 ≤2160 |
| `image evaluate-image-quality` | 主客观画质与美学评分，用于质量监控、低质筛查、审核、排序、数据清洗 | ≤10 MB；png/jpeg/webp/heic；短边 ≤4320，长边 ≤7680 |
| `image face-blur-image` | 检测所有人脸并马赛克 / 模糊，隐私脱敏 | ≤35 MB；png/jpg/jpeg/webp/avif；最大像素总数 4 亿 |
| `image probe-image-metadata` | 查询 metadata / avghue / alpha / blurhash | ≤35 MB；png/jpg/jpeg/webp；宽高 ≤10000 |

## 2. 背景移除（抠图）

- **场景**：`human` 真人人像；`product` 商品；`general` 不确定分类，或动漫 / 二次元、商标 / Logo、非纯色背景通用物品，也可在 human/product 效果不佳时改用。
- **透明通道**：PNG、WebP 可输出透明背景；JPEG 的透明区域填充为黑色。
- **描边**：`need_contour` 时可设 `contour_color`（十六进制 RGB，默认 #FFFFFF）与 `contour_size`（1–100 px，默认 10）；`need_crop` 裁去多余透明区域。
- 格式纪律：用户未点名输出格式时省略 `output_format`/`format`；用源容器或扩展名补填属于编造；调用成功或被拦截后不得再用编造格式重试。

## 3. 质量优先瘦身

- 用户强调尽量不掉画质、质量优先或高质量缩小体积，且未要求精确体积上限、质量值或格式转换时，优先本工具。
- **能力边界**：不支持指定精确文件大小上限或 quality 数值；不能把"压缩到某个大小""设置某个质量值"改写成没有这些保证的瘦身任务。输入输出均为 JPEG 时体积可能无明显下降，少数情况略微增大；不承诺固定压缩率或必然变小。
- **输出格式**：`original`（默认，保持原格式）/ png / jpeg / webp。
- 只说"压缩"或"变小"且无法判断目标时先澄清；需要精确体积、质量或格式控制的要求超出当前能力，说明边界，不构造不存在的参数或调用清单外压缩工具。
- OCR 等后续工具有尺寸 / 体积限制时，不保证瘦身结果一定满足；确认超限先停止并要求提供符合限制的图片。

## 4. 图片 OCR

- 标准版支持简体中文与英文印刷体通用识别；加强版支持印刷体、手写体及 100+ 语种，支持通用识别与关键词匹配。
- 返回文本块内容、位置坐标与置信度；输入超限时停止，说明原限制并要求提供符合限制的图片，不调用清单外缩放 / 压缩工具。
- 用户明确要求查看图片宽高或文件大小时，用 `probe-image-metadata`，不靠 OCR 结果推断。

## 5. 画质评估

- **版本**：`standard`（默认）/ `professional`。
- **标准版维度**：`standard_evaluate_items` 可选 vqscore、advcolor、blockiness、noise、aesthetic、blur 等；数组参数逗号分隔并整体加引号，填的是维度枚举，不是 URL。
- **参数强制关系**：显式提供 `standard_evaluate_items` 时，`tool_version` 只能为 standard 或省略；不能与 professional 同时提供，该组合会被参数校验拒绝。用户同时要求专业版和自定义标准版维度时，先澄清选专业版固定评分还是标准版指定维度，确认前不提交。
- 评分只作质量参考，不替代人工审核结论，不自动触发修复或重生。

## 6. 人脸打码

- **形状**：`blur_shape` `circle`（默认）/ `rectangle`。
- **马赛克格**：`mosaic_step` 5–100 px，默认 12；越大颗粒越大、脱敏越强。
- **阈值**：`face_detect_thresh` 大于 0 小于 1，默认 0.9；过高漏检，过低误判非人脸区域。
- **输出格式**：png / jpeg / webp，默认 webp。
- 默认覆盖检测到的所有人脸；指定只打某一张脸不在本工具范围。

## 7. 元信息查询

- `info_type`：`metadata`（默认，基本元信息）、`avghue`（主题色）、`alpha`（透明通道分析）、`blurhash`（BlurHash 值）。
- 元信息探测不能保证后端一定处理成功，也不替代目标工具的专属约束。

## 8. 边界

- 本族只处理现成图片；从零生成图、生成式改图归 `creative-image`。
- 图片工具内置输入检查按各自限制判断；清单外的缩放、压缩、格式转换工具不得调用。
- 工具实时参数以 `mediakit-cli image <tool> --schema` 为准。
