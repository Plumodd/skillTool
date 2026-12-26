---
name: office-docs
description: 文档类（PDF / Word / DOCX）全流程处理技能：读取与抽取文字、表格、图片、脚注；生成新建 Word 文档、PDF 排版与套版、图片转文档；编辑修订追踪、批注、表单填写、页面操作；格式转换 docx 与 pdf 互转、图片转 Word/PDF；批量与脚本化处理（pdfkit、Python 库）。触发词：PDF、pdf、docx、Word 文档、Word、公文、修订、批注、表单填写、OCR、扫描件、图片转文档、提取文字、提取表格、加水印、水印、合并拆分、页码、转 Word、转 PDF、扫描增强、图片转 Word、图片转 PDF、套版、套格式、模板填充。边界：不负责 PPT/PPTX 演示文稿编排（交 office-slides）；不负责 Excel/XLSX 表格编排（交 office-sheets）；不处理飞书/豆包在线文档。
---

# Office 文档处理（PDF / Word / DOCX）

面向本地文档文件的读取、生成、编辑、转换与批量脚本化处理。所有脚本默认路径锚定技能库内，产物落到用户工作区，不写回技能目录。

## 路由

| 用户意图 / 信号 | 先做什么 | 参考 |
| --- | --- | --- |
| 提取 PDF 文字、表格、图片、坐标；读取扫描件文字 | 先做输入体检（见下）；文字层用 PyMuPDF，表格先 PyMuPDF 再 pdfplumber 兜底；扫描件走 OCR 降级 | `references/pdf-extract-and-forms.md`、`references/ocr-and-scanned-docs.md` |
| 填写 PDF 表单（可填充 / 不可填充） | `form_fields.py detect` 判定类型；可填充走 inspect→populate，不可填充走视觉定位注解 | `references/pdf-extract-and-forms.md` |
| 新建 Word、Markdown 转 Word、按模板套版、写带目录/参考文献的报告 | 有模板走解包→XML 替换→打包；无模板走 docx-js / md2docx；引用类交付前跑 3 条断言 | `references/docx-authoring.md`、`references/src/md2docx.md` |
| 修订追踪、批注、OOXML 结构编辑、样式诊断 | 法律/学术/政府文档必须走修订追踪；先读 ooxml 手册再解包编辑 | `references/docx-editing-and-redlining.md`、`references/src/ooxml.md` |
| 新建 PDF、reportlab 排版、md/HTML 转 PDF、套版叠加美化、水印/页码/页眉页脚 | 标准文档走 `md_to_pdf.py`；程序化精确控制走 reportlab；装饰叠加走 `beautify_ai.py` | `references/pdf-generate-and-layout.md`、`references/src/python-reportlab.md` |
| 扫描件/文档照片增强、去手写去水印去阴影、裁剪矫正、线稿提取 | 调 `run_scan.py`，按意图选 ability；批量严格串行 | `references/ocr-and-scanned-docs.md` |
| 图片/截图/表格照片转 Word 或 PDF | 先判断是否文档型图片；必要时先 scan 预处理，再 `run_image_transoffice.py` 转换 | `references/image-to-office.md` |
| docx↔pdf、ppt→pdf、doc→docx、pdf→word 等格式转换 | 按转换矩阵选引擎；引擎优先级 MS Office > WPS > LibreOffice，缺失回退截图 | `references/conversion-matrix.md` |
| 批量处理、pdfkit 命令族、Python 库选型与 CLI 工具 | 先查 pdfkit 命令地图；缺依赖按需最小安装；复杂流程拆成内置命令组合 | `references/pdfkit-and-scripts.md` |
| 中文乱码、缺字、方块、字体缺失排查 | 查 CJK 字体回退链与 reportlab/PyMuPDF 字体约束 | `references/fonts-and-cjk.md` |

## 主干流程

### 1. 输入体检（动手前必做）

先判定输入属于哪一类，再选路径；不要拿到文件就直接解析。

| 体检项 | 判定方法 | 处置 |
| --- | --- | --- |
| 扫描件 / 图片型 PDF | `page.get_text("text")` 为空或近乎为空；`to_images` 渲染后目视确认 | 走 OCR 降级（`extract_text --ocr_fallback` / `ocr_locate` / `edit_scanned`）；需要可检索文字层时说明需外部 OCR 后端 |
| 加密 PDF | 命令返回 `encrypted` / `document is encrypted` | 先 `decrypt --password` 解密；用户未提供密码则向用户索取，不要猜内容 |
| 字体缺失 / 乱码 | 提取文字为 CID 乱码、方块、缺字形 | 先换系统 CJK 字体重试；仍异常再按 `fonts-and-cjk.md` 排查；不得在无成功读取结果时猜测原文 |
| 混合型页面（有文字层 + 嵌入图片） | 文字层可读，图片内文字未被提取 | 只提取文字层；图片内文字单独走 OCR，不要混为一谈 |
| 旧版 `.doc` | 后缀为 `.doc` 而非 `.docx` | 先 `doc2docx.py` 转 `.docx` 再进入读取/编辑流程 |

### 2. 工具选择决策表

| 场景 | 优先用库自带脚本 | 何时手写 Python 库脚本 | 何时用系统 CLI |
| --- | --- | --- | --- |
| 常规读取/提取/表单/水印/页面操作 | 对应 `scripts/` 下现成脚本 | 现成脚本覆盖不到的组合操作 | 一般不用；poppler/qpdf 仅作 WSL/Linux 补充 |
| 程序化生成 PDF / 精确排版 | `pdf_create` / `md_to_pdf.py` | 复杂报表、自定义版式用 reportlab / PyMuPDF | — |
| DOCX 生成 / 套版 / 修订批注 | `md2docx.js`、`document.py`、ooxml 脚本 | 结构级精细编辑走 lxml / Document 库 | soffice 仅用于 DOCX→PDF/图片 |
| 批量、多命令组合 | pdfkit 命令族依次执行 | 内置命令无法组合时再写一次性临时脚本 | — |

依赖遵循惰性安装：直接跑脚本，仅在报 `ModuleNotFoundError` / `ImportError` 时按报错装缺失的那一个包，不要预先 `pip install -r` 全量安装。

### 3. 执行与产出验收

交付前逐项核对：

- 页数 / 段落数 / 表格数与预期一致；原位编辑后页数必须与原版一致。
- 引用类 Word：来源域名未与正文混排；每个含文字段落显式声明对齐；上标编号数与参考文献条目数一致。
- 转换类：输出格式与用户要求一致；未指定格式时保持源文件扩展名。
- 表单填写：字段 ID 与元数据 `identifier` 完全匹配；复选框/单选/下拉取值合法；注解框不与标签区重叠。
- 中文显示正常，无方块、无乱码；图片等比缩放未变形。
- 产物文件名用用户 query 语种起有意义的名字，不用 `output` 之类通用名；同名先改名，严禁覆盖已有文件。

### 4. 失败回退

- 转换引擎退出码 3（`no_conversion_engine` / `all_engines_failed`）：按输出 `install_hint` 补装引擎；PPT 仍失败时回退逐页截图合成 PDF（图片型，文字不可选，需向用户说明）。
- 文字层读取失败：先 `--ocr_fallback`；仍失败 `to_images --dpi 300` 后局部 OCR；再失败明确告知用户该页无法读取，请其粘贴关键内容。
- 脚本一次修复未果：换实现路径（如 python-docx 切到 OOXML 解包编辑），不在同一错误路径反复微调。
- 超范围需求：按「边界与回退」交出对应技能，不在本族硬做。

## 硬约束

- 只读用户输入的文件；产物写用户工作区或 `_inbox`，技能目录保持只读。
- 原位编辑 PDF 严禁「解析成 md 后重新生成」，会丢失页数、表格样式与引用位置；用户明确接受重排时才走 DOCX 中继。
- 修订追踪只标记实际变更文本，未变更部分保留原 `<w:r>` 与 RSID；按 3–10 个相关变更分组逐批实施验证。
- 新建 docx-js：字符串一律用反引号包裹；单串不超 120 字符；不用 `\n` 换行；引用必须上标编号/脚注/括注降级，不得做成行内链接。
- Python 保存 `.docx` 必须经 `BytesIO` 缓冲再写盘，避免 OSS/云文件系统 `seek` 失败。
- 修改了 PDF 内容的产物，最后一页右下角需带「内容由 AI 生成」标识；纯旋转、拆分提取、表单检测、渲图、不改内容的格式转换不需要。
- 批量任务严格串行，禁止并发；单张/单文件一次调用，失败即停并汇总已完成与失败项。
- 不迁、不读凭据（`*.key`、`*.pem`、`token*`、`cookie*`、`.env`、`auth.json`）。

## 边界与回退

- **PPT / PPTX 演示文稿**：幻灯片的新建、排版、美化交 `office-slides`；本族仅在「PPT→PDF」格式转换链路中接收 PPTX。
- **Excel / XLSX 表格**：表格编排、公式、数据处理交 `office-sheets`；图片转 Excel 不在本族范围。
- **在线文档**：飞书/豆包在线文档的读取与编辑交对应在线文档技能，本族只处理本地 `.docx/.pdf/.doc` 文件。
- **图片生成 / 修图 / AIGC**：不做风景、海报、商品图等非文档型图片创作；文档照片的增强预处理走本族 scan，其余图像生成交对应图像技能。
- **论文写作、文案润色、内容创作**：本族只处理文件与格式，不承担写作内容生成。

## 参考

- `references/pdf-extract-and-forms.md` — PDF 文字/表格/图片提取、表单检测与填写流程、字段表与坑位
- `references/pdf-generate-and-layout.md` — 新建 PDF、reportlab、md/HTML→PDF、装饰叠加、原位编辑方法论
- `references/docx-authoring.md` — 从零生成 Word、md→Word、模板套版、引用与样式主题
- `references/docx-editing-and-redlining.md` — 修订追踪、批注、OOXML 结构编辑、读取维度
- `references/ocr-and-scanned-docs.md` — 扫描件判定、OCR 降级、文档图片扫描增强能力清单
- `references/image-to-office.md` — 图片转 Word/PDF 的版面还原、预处理编排与批量规则
- `references/pdfkit-and-scripts.md` — pdfkit 命令地图、可选依赖、Python 库选型、CLI 与排障
- `references/fonts-and-cjk.md` — CJK 字体策略、回退链、缺字排查、字体子集
- `references/conversion-matrix.md` — 各格式转换链路、引擎优先级与回退策略
- `references/src/` — 保留的上游深度手册（OOXML、docx-js、reportlab、pdfplumber/pdfium、原位编辑、pdf 表单等原文）
