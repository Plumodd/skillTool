# PDF 抽取与表单填写

> 适用：从已有 PDF 提取文字 / 表格 / 图片 / 坐标，以及检测、提取、填写 PDF 表单。新建与排版见 `pdf-generate-and-layout.md`，扫描件 OCR 见 `ocr-and-scanned-docs.md`。

## 库选型

| 任务 | 首选库 | 说明 |
| --- | --- | --- |
| 读取、文字/坐标提取、渲染、页面操作、图片/注解检查 | PyMuPDF (`pymupdf` / `fitz`) | 对复用大共享内容流的 PDF 能尊重可见页边界，Unicode 通常比 pypdf/pdfplumber 干净 |
| 规范 AcroForm 字段树检查/填写、加密与底层修复边角 | pypdf | 不要用 `pypdf.extract_text()` 做默认文字提取 |
| 表格识别、视觉区域定位的兜底 | pdfplumber | PyMuPDF 表格策略不够用时再上 |
| 高级渲染、区域文本提取 | pypdfium2 | 见 `src/python-pypdfium2.md` |

文字提取一律 `sort=True` 保证人类阅读顺序；多栏/卡片版式保留 `blocks`/`words`/`dict` 坐标重建语义顺序，不要盲目拍平。

```python
import pymupdf

with pymupdf.open("document.pdf") as document:
    for page in document:
        text = page.get_text("text", sort=True)
        blocks = page.get_text("blocks", sort=True)
        words = page.get_text("words", sort=True)
```

CLI 快捷路径：`python scripts/extract_pdf_text.py input.pdf output.txt`，加 `--structured` 输出页/块/词/坐标 JSON。

## 提取要点

### 文字与坐标

- `dict` 保留 span 字体、字号、颜色、bbox；`blocks` 便于阅读顺序；`words` 便于坐标匹配。
- 元数据：`document.metadata` 取 title/author 等。

### 表格

先 `page.find_tables()`，提取 `table.extract()`；识别不到或策略不符再换 pdfplumber（lattice/stream）。pdfkit 侧 `extract_table` 支持 `--format csv/json/markdown`、`--method auto/lattice/stream`、`--header`。

### 图片

按 xref 去重，`document.extract_image(xref)` 取原始字节，按 `p{页号}_img{序号}.{ext}` 落盘。

```python
seen = set()
for page_number, page in enumerate(document, start=1):
    for image_number, image in enumerate(page.get_images(full=True), start=1):
        xref = image[0]
        if xref in seen:
            continue
        seen.add(xref)
        data = document.extract_image(xref)
        path = output_dir / f"p{page_number}_img{image_number}.{data['ext']}"
        path.write_bytes(data["image"])
```

### 页面渲染为图片

2x matrix 为预览默认；小字/精细细节再提高分辨率。

```python
matrix = pymupdf.Matrix(2, 2)
for index, page in enumerate(document, start=1):
    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
    pixmap.save(f"page_{index}.png")
```

脚本：`python scripts/pdf_imaging.py render <pdf> <output_dir>`（仅两个位置参数，全量渲染，输出 `page_<n>.png`，n 从 1 起不补零）；`overlay` 用于叠加标注验证。

## 表单处理路径决策

```
开始
  ├─ form_fields.py detect <pdf>  → 是否含可填充字段？
  │     ├─ 是 → 路径 A：原生 AcroForm 字段填充
  │     └─ 否 → 路径 B：视觉定位 + 文本注解叠加
```

### 路径 A：可填充表单

1. 检测：`python scripts/form_fields.py detect input.pdf`
2. 提取元数据：`python scripts/form_fields.py inspect input.pdf "<out>/<name>_metadata.json"`

字段元数据结构示例：

```json
{
  "total_fields": 5,
  "fields": [
    {"identifier": "fullName", "page_index": 1, "boundary": [45.2, 680.5, 210.8, 700.3], "field_type": "text", "max_length": 50},
    {"identifier": "citizenStatus", "page_index": 1, "boundary": [120.5, 540.2, 135.8, 555.7], "field_type": "checkbox", "selected_state": "Yes", "unselected_state": "Off"},
    {"identifier": "genderChoice", "page_index": 1, "boundary": [80.3, 480.5, 200.7, 500.2], "field_type": "radio_group", "available_options": [{"option_value": "Male", "region": [85.3, 485.5, 95.8, 495.2]}]},
    {"identifier": "departmentSelect", "page_index": 2, "boundary": [150.2, 420.5, 350.8, 440.3], "field_type": "choice", "dropdown_items": [{"item_value": "IT", "display_text": "信息技术部"}]}
  ]
}
```

3. 准备填写数据 JSON（`entries` 列表）：

```json
{"entries": [
  {"field_id": "fullName", "target_page": 1, "input_value": "张伟", "notes": "用户全名"},
  {"field_id": "citizenStatus", "target_page": 1, "input_value": "Yes"}
]}
```

- `field_id` 必须与元数据 `identifier` 完全匹配（区分大小写）。
- 复选框取 `selected_state`；单选取 `available_options.option_value`；下拉取 `dropdown_items.item_value`。

4. 填充：`python scripts/form_fields.py populate input.pdf "<fill_data>.json" "<out>/<name>.pdf"`

### 路径 B：非可填充表单（视觉定位注解）

1. 渲染高分辨率图片：`python scripts/pdf_imaging.py render static_form.pdf "<out>/visual_analysis"`
2. 识别标签区（Label Region）与填写区（Entry Region），两框**绝对不能重叠**。常见布局：内嵌标签、前置标签、后置标签、上置标签、复选框。
3. 写坐标配置 JSON：

```json
{
  "page_dimensions": [{"page_num": 1, "pixel_width": 1240, "pixel_height": 1754}],
  "field_definitions": [
    {"page_num": 1, "field_description": "申请人姓名", "label_text": "申请人姓名",
     "label_region": [25, 120, 90, 138], "entry_region": [95, 120, 270, 138],
     "content_config": {"display_text": "李明", "font_size_px": 14, "color_hex": "000000"}}
  ]
}
```

- 边界框 `[left, top, right, bottom]`，原点左上角；`font_size_px` 默认 14；`color_hex` 为 RRGGBB 默认黑；复选框用 `✓` 或 `X`。
4. 校验：`python scripts/annotation_form.py validate "<annotation_config>.json"`（检查重叠、高度、越界）。
5. 目视验证：`python scripts/pdf_imaging.py overlay <page> "<config>.json" "<page>.png" "<page>_validated.png"`；红框=填写区，蓝框=标签区。
6. 填充：`python scripts/annotation_form.py fill static_form.pdf "<config>.json" "<out>/<name>.pdf"`

## 坑位与排查

| 问题 | 原因 / 处置 |
| --- | --- |
| `populate` 报 Field not found | `field_id` 与 `identifier` 不一致（大小写/拼写） |
| 复选框无法选中 | 取值用了 `unselected_state`，应取 `selected_state` |
| 下拉框空白 | 取值不在 `dropdown_items.item_value` 列表内 |
| 校验报 Overlapping regions | 标签区与填写区坐标重叠，重新拆分边界框 |
| 填写文字显示不全 | 增大填写区宽度或减小字号 |
| 文字位置偏移 | 用 overlay 验证图重检边界框，微调坐标 |
| 加密文档读不出 | 先解密再提取；无密码向用户索取 |
| CID 乱码 / 空页 | 见 `fonts-and-cjk.md` 与 `ocr-and-scanned-docs.md` 的降级链 |

## 保留的上游原文

- `src/pdf-forms.md`：表单完整流程与布局模式详解
- `src/doubao-pdf-forms.md`、`src/doubao-pdf-editing.md`：另一套表单/编辑脚本说明
- `src/python-pdfplumber.md`、`src/python-pypdfium2.md`：表格与渲染库进阶
