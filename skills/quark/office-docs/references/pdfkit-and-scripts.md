# pdfkit 命令族、脚本约定与 Python 库选型

> 适用：批量/脚本化处理、pdfkit 统一命令入口、内置脚本与第三方 Python 库的选择、CLI 补充工具与排障。生成链路见 `pdf-generate-and-layout.md`，转换见 `conversion-matrix.md`。

## pdfkit 统一入口

```bash
python scripts/pdfkit.py help                    # 列出全部命令
python scripts/pdfkit.py <command> help         # 查看某命令详细帮助
python scripts/pdfkit.py <command> --arg value   # 执行命令
```

命令自动从 `scripts/pdfkit/commands/` 发现；扩展命令放在 `scripts/pdfkit-extension/`（可选，缺失即跳过），接口约定：`COMMAND`、`DESCRIPTION`、`PARAMS`、`handler`。

## 命令分组

### 读取与勘察

| 命令 | 用途 |
| --- | --- |
| `detect_type` | 判断 PDF 类型（可填充表单 / 纯文本 / 扫描件 / 图片型 / 加密） |
| `page_count` | 页数 |
| `extract_text` | 提取文字（支持 markdown/json、去链接、脚注、图片目录） |
| `extract_table` | 表格提取（csv/json/markdown；auto/lattice/stream；`--header`） |
| `extract_images` | 提取嵌入图片，按 xref 去重 |
| `search_text` | 全文检索定位 |
| `reading_order` | 阅读顺序重建（多栏/卡片版式） |
| `layout_analyze` | 版面结构分析 |
| `ocr_locate` | 扫描件局部 OCR 与坐标定位 |
| `edit_scanned` | 扫描件图片层编辑 |
| `form_detect` | 表单字段检测 |
| `schema_extract` | 结构/schema 提取 |
| `formula_detect` | 公式识别 |
| `ir_inspect` / `ir_import` / `ir_export` / `ir_modify` / `ir_diff` | 中间表示（IR）结构查看、导入、导出、修改、差异比对 |

### 页面与内容操作

| 命令 | 用途 |
| --- | --- |
| `merge` / `split` | 合并 / 拆分 PDF |
| `rotate` | 旋转页面 |
| `crop` | 裁剪页面 |
| `page_ops` | 通用页面操作 |
| `add_page_numbers` | 页码 |
| `watermark_enhanced` | 增强水印 |
| `overlay_text` | 文字叠加 |
| `redact` | 内容抹除（redaction） |
| `flatten` | 表单/注解拍平 |
| `remove_headers_footers` | 去除页眉页脚 |
| `long_image` | 拼接长图 |
| `to_images` | 页面转图片 |
| `bookmarks` | 书签目录 |

### 安全与签章

| 命令 | 用途 |
| --- | --- |
| `encrypt` / `decrypt` | 加密 / 解密 |
| `pdf_security` | 权限与安全策略 |
| `sign_pdf` | 签章 |
| `form_fill` / `form_fill_annotation` / `form_validate` | 可填充表单填充 / 注解填充 / 校验 |

### 生成与转换

| 命令 | 用途 |
| --- | --- |
| `pdf_create` | 结构化元素生成（标题/段落/水印/页眉页脚/边距） |
| `convert` | 格式转换（docx/pptx/html/images ↔ pdf 等） |
| `pdf_to_word` | PDF 转 Word |
| `compress` | 压缩（screen/ebook/printer/prepress 等质量档） |
| `chunk_pdf` | 分块 |
| `pymupdf_edit` / `smart_edit` / `ai_edit` | PyMuPDF 原位编辑 / 智能编辑 / AI 辅助编辑 |
| `layout_engine` | 排版引擎 |
| `chat_pdf` | 基于文档内容的问答检索 |
| `exec_python` | 在约定沙箱内执行一次性 Python 片段 |

## Python 库选型

| 库 | 许可证 | 适用 | 不要用来做 |
| --- | --- | --- | --- |
| PyMuPDF (`pymupdf`/`fitz`) | AGPL/BSD 见包说明 | 读取、坐标、渲染、页面操作、原位编辑、图片/注解、PDF 生成 | — |
| pypdf | BSD 3-Clause | AcroForm 字段树、加密、底层页面合并/拆分/旋转/修复 | 默认文字提取（Unicode 易出问题） |
| pdfplumber | MIT | 表格识别、视觉区域定位兜底 | 高性能渲染 |
| pypdfium2 | Apache 2.0 | 高级渲染、区域文本提取 | 表单编辑 |
| reportlab | BSD 3-Clause | 程序化新建 PDF、报表、自定义版式 | 加载 CFF/OTF 字体（只认 TTF/TTC） |
| python-docx | MIT | docx 对象模型生成/读取 | 直接改 PDF |
| lxml / defusedxml | BSD/MIT | OOXML 结构级编辑 | — |
| pdf-lib | MIT（JS） | 浏览器/Node 侧创建修改 PDF | 服务端 Python 链路 |
| pdfjs-dist | Apache 2.0（JS） | 浏览器侧解析/渲染 | 服务端批量 |

依赖：`scripts/requirements.txt` 为核心依赖，`scripts/requirements-optional.txt` 为可选增强（OCR、图像、排版等）。**惰性安装**：直接跑，仅在 `ModuleNotFoundError`/`ImportError` 时报哪个装哪个；不要预先全量 `pip install -r`。

## 脚本约定

- 脚本默认路径锚定技能库内；产物落用户工作区，不写回技能目录。
- 保存 `.docx` 必须经 `BytesIO` 缓冲再写盘，避免云文件系统 `seek` 失败。
- 一次性临时脚本放在任务工作区，不塞进技能 `scripts/`。
- 路径参数对用户输入做 `expanduser` 规范化；脚本内引用的技能资源（字体、模板、扩展目录）一律相对 `__file__` 解析，不写绝对路径。

## 系统 CLI 补充（仅 WSL/Linux）

> 下列为外部二进制，非本族声明依赖；Windows 优先用跨平台 Python 脚本，需要时在 WSL 运行。

- **poppler**：`pdftoppm -png -r 300` 批量转高清图；`pdfimages -all` 提取嵌入图片；`pdfimages -list` 列出图片。
- **qpdf**：拆分/合并/线性化/压缩/修复；`qpdf --check` 完整性诊断，`qpdf --repair` 尝试修复，`qpdf --empty --pages` 提取可读页。
- **ghostscript**：AGPL-3.0，商业场景注意许可证限制。

## 排障要点

| 现象 | 处置 |
| --- | --- |
| 加密文档读不出 | `detect_type` 确认；`decrypt --password`；无密码向用户索取 |
| 损坏/结构异常 | qpdf `--check` 诊断；`--repair` 或提取可读页恢复；再失败明确告知 |
| 内存占用高 | 大文档逐页处理，及时 `close()`；用上下文管理器打开文档 |
| 表格识别失败 | 换 `stream` 策略或 pdfplumber；保留坐标人工核对 |
| 命令找不到 | `help` 确认命令名；检查 `commands/` 下模块是否存在、`COMMAND` 是否冲突 |

## 保留的上游原文

- `src/cli-tools.md`：poppler/qpdf 批量脚本示例
- `src/troubleshooting.md`：加密/损坏/内存诊断示例与依赖许可证一览
- `src/javascript.md`：pdf-lib / pdfjs-dist 用法
