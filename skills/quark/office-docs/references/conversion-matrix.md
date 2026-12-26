# 格式转换矩阵

> 适用：docx ↔ pdf、ppt → pdf、doc → docx、pdf → word、图片 → 文档等链路选择、引擎优先级与失败回退。各生成链路见 `pdf-generate-and-layout.md`、`docx-authoring.md`。

## 转换矩阵

| 源 → 目标 | 首选脚本 / 链路 | 说明与回退 |
| --- | --- | --- |
| Markdown / 纯文本 → PDF | `scripts/md_to_pdf.py` | txt 先整理为结构化 md；见 `pdf-generate-and-layout.md` |
| HTML / 网页 → PDF | `scripts/html_to_pdf.py` | 默认浏览器渲染执行 JS；本地 HTML 浏览器不可用回退 mupdf（不执行 JS），URL 不回退 |
| DOCX → PDF | `scripts/doc_to_pdf.py convert <docx> <pdf>` | 引擎探测与降级在脚本内，只调用一次 |
| PPTX → PDF | `scripts/ppt_to_pdf.py convert <pptx> <pdf>` | 同上；仍失败回退逐页截图合成（图片型 PDF，需说明） |
| 旧版 `.doc` → `.docx` | `scripts/doc2docx.py` | 先转 docx 再进入读取/编辑；探测 soffice 候选 |
| 通用文档转换编排 | `scripts/office_convert.py`、`scripts/converter.py` | 多格式统一转换层；容器目录自动拷入拷出 |
| PDF → Word | pdfkit `pdf_to_word` | 版式复杂时结果为近似还原，需人工核对 |
| PDF → 图片 | `scripts/pdf_imaging.py render` / pdfkit `to_images` | 2x 预览默认，细节页提分辨率 |
| 图片 → Word / PDF | `scripts/run_image_transoffice.py` | 见 `image-to-office.md`；图片转 Excel 归 `office-sheets` |
| DOCX ↔ DOCX 规范清洗 | `scripts/converter.py` | 统一转换层 |

## 引擎优先级（Office 文档 → PDF）

脚本内按以下顺序探测，找到即用；不重复重试、不手动换引擎、不预先跑 `detect`，也不会关闭已打开的 Office：

| 平台 | 优先级 |
| --- | --- |
| macOS | Word 容器 → WPS → LibreOffice |
| Windows | Word COM → WPS → LibreOffice |
| Linux | LibreOffice（soffice headless） |

引擎对字体表异常的文档可能报 success 但结果异常；交付前按验收清单核对页数、文字量、图片数。

## 输出与验收

成功输出 PDF 绝对路径 + 一行 JSON：

```json
{"status": "ok", "engine": "word_mac", "output": "/abs/out.pdf", "pages": 19, "text_chars": 5887, "images": 32}
```

- `pages` / `text_chars` / `images` 即验收依据，不再用 PyMuPDF 复核。
- 用户未指定格式时保持源文件扩展名；用户明确要 Word 时才一并交付 Word，否则只交付 PDF。

## 失败回退

| 退出码 / 现象 | 含义 | 处置 |
| --- | --- | --- |
| 退出码 3 `no_conversion_engine` | 未找到任何转换引擎 | 按输出 `install_hint` 补装 Word/WPS/LibreOffice |
| 退出码 3 `all_engines_failed` | 各引擎均转换失败 | 补装/修复引擎后重试；仍失败按下方 PPT 截图回退 |
| PPT 无可用引擎且无屏幕操作能力 | 无法本地转 PDF | 请用户手动导出 PDF，不要伪造成功 |
| PPT 截图回退 | 逐页截图 `_work/screenshots/slide-N.png`，再 `from-images` 合成 | 交付时明确说明是**图片型 PDF**（文字不可选、不可检索） |
| 字体表异常导致 PDF 文字发浅/缺失 | 源文档字体问题 | 按 `fonts-and-cjk.md` 换系统字体重转 |

## DOCX 中继（高级排版需求）

需要目录、页码、页眉页脚、封面、横版或场合化风格时：

1. 纯文本先整理为结构化 md；
2. 按 `docx-authoring.md` 生成样式化 `.docx`（商务类微软雅黑配蓝灰标题；学术/合同/公文用宋体加 Times New Roman）；
3. `doc_to_pdf.py convert` 转 PDF；只交付 PDF，用户明确要 Word 时才一并交付。

## 边界

- **PPT 演示文稿的新建/排版/美化**归 `office-slides`；本族只在 PPTX → PDF 转换链路接收 PPTX。
- **Excel 表格编排**归 `office-sheets`；本族不交付 xlsx。
- 在线文档（飞书/豆包）不走本地转换链路。
