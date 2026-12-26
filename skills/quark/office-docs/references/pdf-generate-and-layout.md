# PDF 生成、排版与原位编辑

> 适用：新建 PDF、reportlab 程序化排版、Markdown/HTML 转 PDF、装饰层叠加、已有 PDF 的原位编辑美化。读取与表单见 `pdf-extract-and-forms.md`。

## 生成链路选择

| 需求 | 链路 | 脚本 / 库 |
| --- | --- | --- |
| 标准文档、纯文本/txt、快速出 PDF | Markdown → PDF 默认链路 | `scripts/md_to_pdf.py` |
| HTML / 网页 → PDF | 浏览器渲染执行 JS；本地 HTML 浏览器不可用回退 mupdf（不执行 JS），URL 不回退 | `scripts/html_to_pdf.py` |
| 目录/页码/页眉页脚/封面/横版/场合化复杂版式 | DOCX 中继：先生成样式化 Word，再高保真转 PDF | 见 `conversion-matrix.md` |
| 程序化精确控制、自定义报表 | reportlab Platypus / Canvas | 见 `src/python-reportlab.md` |
| 在已有 PDF/AI 设计稿上叠加边框、页眉、分区线、角标、页脚 | ReportLab 叠层 + pypdf `merge_page(over=True)` | `scripts/beautify_ai.py` |
| 批量结构化元素生成 | pdfkit `pdf_create`（heading/paragraph/水印/页眉页脚/边距） | `scripts/pdfkit.py pdf_create ...` |

## Markdown / 纯文本 → PDF

```bash
python scripts/md_to_pdf.py <input.md> "<out>/<name>.pdf" [--title 标题] [--font-size 11] [--css 自定义.css] [--engine auto|browser|mupdf]
```

- txt/纯文本：先通读全文整理成结构化 md（只理结构、不改语义），落临时 md 后再调本脚本；不得把纯文本原样塞给脚本。
- 输出保证：文字纯黑、全局左对齐；md 语法完整渲染不残留 `**`；超链接为右上角蓝色上标且可点击；自动优化换页；内嵌字体子集化压缩。
- 跑完即可交付，stdout 的 `pages`/`links`/`engine` 即验收依据，不主动渲染预览；用户要求预览或质疑排版时才渲图。
- `--css` 注入品牌色/个性化版式；`--engine browser` 为 Chromium 高保真档（Type3 字体，WPS/macOS 预览可能先浅后深，建议 Adobe/Chrome 打开），`mupdf` 为轻量档。
- 链路：md→HTML（`markdown` 库）→PDF（PyMuPDF Story `write_with_links`）；缺 `markdown` 时报错退出，`pip install markdown` 即可。

### 排版质量硬保证

- 正文/标题/表格文字一律 `#000`，杜绝发浅；禁止 justify 两端对齐（避免中文词间大块空白）。
- 严禁截图插入 PDF（会产出图片型 PDF，文字不可选不可检索）。
- 标题 h1–h6 字号递减加粗；换页闭环避免标题孤行、表格跨页残片、题注与表体分离。
- 已知取舍：PyMuPDF Story 为跨平台确定性，极复杂 CSS 不保证还原；代码区 CJK 由内置 Droid Sans Fallback 渲染（黑体观感正常，字体与正文不同）。

## HTML / 网页 → PDF

```bash
python scripts/html_to_pdf.py <input.html|URL> "<out>/<name>.pdf" [--engine auto|mupdf|browser] [--css 自定义.css]
```

- 直接转换，不要先转 Markdown；默认保留背景色与背景图，A4 版面，无页眉页脚；需要在 WPS 稳定显示的静态 HTML 用 `--engine mupdf`。

## ReportLab 程序化生成

### 基础与多页

```python
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

doc = SimpleDocTemplate("report.pdf", pagesize=letter)
styles = getSampleStyleSheet()
story = [Paragraph("Report Title", styles["Title"]), Spacer(1, 12),
         Paragraph("正文内容", styles["Normal"]), PageBreak(),
         Paragraph("Page 2", styles["Heading1"])]
doc.build(story)
```

### 上下标坑位

- **不要**用 Unicode 上下标字符（₀₁₂₃₄₅₆₇₈₉、⁰¹²…），内置字体无这些字形，会渲染成实心方块。
- Paragraph 内用 `<sub>` / `<super>` 标签；Canvas 手绘文字则手动调字号与位置。

### 中文字体注册（必须）

reportlab 默认 Helvetica 不含中文，必须先注册字体，否则中文显示方块。TTFont 只认 TTF/TTC（glyf 表），**不能加载 CFF/OTF**；系统字体不可用时保底用内置 CID 字体 `STSong-Light`（宋体外观，无需字体文件）。完整候选列表与动态报表生成器见 `src/python-reportlab.md`。

要点：`ParagraphStyle`/`TableStyle`/Canvas 都要显式 `fontName=` 指定注册名，不要 `parent=` 继承默认 Helvetica；TTC 用 `subfontIndex=0`。

## 装饰层叠加（pdf-design-overlay）

`scripts/beautify_ai.py SOURCE OUTPUT_PDF OUTPUT_AI`（单页 A4 设计稿参考实现）。

核心流程：

1. `PdfReader(source)`，从 `page.mediabox` 取宽高，叠层画布必须与原页同尺寸才能对齐。
2. 内存生成叠层：`canvas.Canvas(BytesIO(), pagesize=(w, h))` 逐元素绘制装饰。
3. 无损合并：`source_page.merge_page(overlay_page, over=True)`，原内容流不动。
4. 写出新文件，可顺带 `add_metadata`；可选 `.ai` 直接 `shutil.copyfile(output_pdf, output_ai)`。

无损原则：只叠加、永远 `over=True`，不重绘/覆盖/裁剪原始内容；装饰元素低透明度（`setFillAlpha`/`setStrokeAlpha` 约 0.2–0.8，前后包 `saveState`/`restoreState`）；坐标避开正文与图形主体；绝不覆盖源文件。

- 多页/批量：逐页读各自 mediabox 叠加；批量循环目录 `*.pdf`，按原名加后缀输出到独立目录。
- 中文页眉/页脚：Helvetica 不含 CJK，需 `TTFont` 注册中文字体后 `setFont`。
- 依赖：`pypdf`、`reportlab`。

## 原位编辑已有 PDF（美化/润色/改字）

**动手前必读 `src/inplace-edit.md`。**

两条底线：

1. 先弄清具体改什么；含糊的“美化”先问清方向，不套固定模板。
2. 在原 PDF 上原位编辑，**严禁**解析成 md 重新生成（丢页数/表格样式/引用位置）；仅当用户明确接受重排才走 DOCX 中继。

核心认知：PDF 是绘制指令集合，内容编辑分解为原位原语——抹除原文（redaction，保护图片/表格线画）、重画文字（`TextWriter`/`insert_text`）、加链接（`insert_link`）、加元素（水印/logo）、页面操作（pypdf）。

方法流程：明确需求 → 结构勘察（渲染预览目视；`get_text("dict")` 看 span，`get_drawings()` 看表格线，`get_links()` 看现有链接，用证据定策略）→ 如实核对用户主张 → 分解原语写一次性临时脚本 → 验收（页数与原版一致；关键页渲染目检；逐项核对验收点）。

### 原语速查

| 原语 | API | 要点 |
| --- | --- | --- |
| 抹除原文 | `add_redact_annot(rect, fill=None)` → `apply_redactions(images=PDF_REDACT_IMAGE_NONE, graphics=PDF_REDACT_LINE_ART_NONE)` | 只删文字、保护图片与表格线画；`fill=None` 不留色块 |
| 重画文字 | `fitz.TextWriter(page.rect)` + `append((x, baseline), ch, font, fontsize)` + `write_text(page, color=rgb)`；单点 `insert_text` | 基线 `baseline = y0 + 0.84 * fontsize`；颜色 0–1 浮点三元组 |
| 加链接 | `page.insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": url})` | rect 取重画后字符坐标或原 span bbox |
| 页面操作 | pypdf | 合并/拆分/旋转/裁剪/表单，不动内容 |

重画模式坑位（详见 `src/inplace-edit.md`）：视觉行重组先排序再按 y 合并；表格竖线用 `get_drawings()` 垂直线段识别分组防串列；三档对齐（大空白左对齐、行尾顶右边距 justify、段首顶左边距左对齐、其余居中）；文本清理剥 md 残标记、删 CJK 旁多余空格、拼回断词碎片。

## AI 生成标识

- 内置脚本（`form_fields.py populate`、`annotation_form.py fill`、`add_watermark.py`、`md_to_pdf.py`）已自动添加标识。
- 临时脚本生成/修改 PDF 内容，落盘前调 `from ai_label import add_ai_generated_label; add_ai_generated_label(writer)`；已落盘可传文件路径兜底（幂等）。
- 不需要标识：仅旋转、拆分/提取页面、表单检测/提取、渲图、不改内容的格式转换（含截图合成）。
- 不得用整页透明覆盖层叠加标识，否则正文被一起洗浅。

## 保留的上游原文

- `src/python-reportlab.md`：reportlab 中文字体注册与动态报表生成器
- `src/inplace-edit.md`：原位编辑原语、行重组/对齐/基线/文本清理全模式与坑位
- `src/javascript.md`：pdf-lib / pdfjs-dist 浏览器侧创建编辑
