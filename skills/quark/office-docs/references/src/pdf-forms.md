# PDF 表单自动化处理指南

本文档提供完整的 PDF 表单处理工作流程，涵盖可填充表单和非可填充表单两种场景的处理方法。

> **输出路径规范**：所有生成的 JSON、图片、填写后的 PDF 等交付文件必须统一保存到按「技能名/日期/任务名」隔离的 output 目录，统一结构 `<workspace>/pdf/<yyyymmdd>/<task-name>`（`<workspace>` 指 agent 会话工作区，即用户的项目/工作目录，**不是** skill 目录；按当前 shell 选择对应写法）：
>
> ```bash
> # macOS / Linux (bash)
> # TASK_NAME: 用「用户 query 使用的语种」命名, 避免空格及特殊符号(例: 发票填写 / invoice-form-fill)
> TASK_NAME="<按用户 query 语种起的任务名>"
> SKILL_OUT="<workspace>/pdf/$(date +%Y%m%d)/$TASK_NAME"
> mkdir -p "$SKILL_OUT"
> ```
>
> ```powershell
> # Windows (PowerShell)
> $TASK_NAME = "<按用户 query 语种起的任务名>"
> $SKILL_OUT = "<workspace>/pdf/$(Get-Date -Format 'yyyyMMdd')/$TASK_NAME"
> New-Item -ItemType Directory -Force -Path $SKILL_OUT | Out-Null
> ```
>
> 下文所有命令示例中，输出路径一律使用 `"$SKILL_OUT/..."`（需在同一 shell 会话已设置）；其中 `<name>` 表示根据用户 query 确定的有意义的文件名，**尽量用用户 query 语种命名**，不要使用 `output` 等通用名称。

---

## 处理路径决策流程

在开始处理之前，首先需要确定 PDF 文档的类型，这将决定后续的处理流程：

```
开始
  │
  ├─ 运行检测命令：python form_fields.py detect <pdf_file>
  │
  ├─ 检测结果：包含可填充字段？
  │   │
  │   ├─ 是 → 路径 A：可填充表单处理
  │   │        （使用原生表单字段 API）
  │   │
  │   └─ 否 → 路径 B：非可填充表单处理
  │            （使用视觉定位 + 文本注解）
  │
  └─ 结束：生成填写后的 PDF
```

**决策说明**：

- **路径 A（可填充表单）**：PDF 文档内置了交互式表单字段（AcroForm），可以直接通过字段 ID 进行数据填充
- **路径 B（非可填充表单）**：PDF 文档仅包含静态文本和图形，需要通过视觉分析确定填写位置，使用文本注解叠加内容

---

## 路径 A：可填充表单处理流程

适用于包含原生表单字段的 PDF 文档。

### 阶段一：字段检测与信息提取

首先运行检测命令确认表单类型：

```bash
python form_fields.py detect input.pdf
```

如果确认包含可填充字段，使用 inspect 命令提取完整的字段元数据：

```bash
python form_fields.py inspect input.pdf "$SKILL_OUT/<name>_metadata.json"
```

该命令生成的 JSON 文件包含以下结构：

```json
{
  "total_fields": 5,
  "fields": [
    {
      "identifier": "fullName",
      "page_index": 1,
      "boundary": [45.2, 680.5, 210.8, 700.3],
      "field_type": "text",
      "max_length": 50
    },
    {
      "identifier": "citizenStatus",
      "page_index": 1,
      "boundary": [120.5, 540.2, 135.8, 555.7],
      "field_type": "checkbox",
      "selected_state": "Yes",
      "unselected_state": "Off"
    },
    {
      "identifier": "genderChoice",
      "page_index": 1,
      "boundary": [80.3, 480.5, 200.7, 500.2],
      "field_type": "radio_group",
      "available_options": [
        { "option_value": "Male", "region": [85.3, 485.5, 95.8, 495.2] },
        { "option_value": "Female", "region": [120.3, 485.5, 130.8, 495.2] }
      ]
    },
    {
      "identifier": "departmentSelect",
      "page_index": 2,
      "boundary": [150.2, 420.5, 350.8, 440.3],
      "field_type": "choice",
      "dropdown_items": [
        { "item_value": "IT", "display_text": "信息技术部" },
        { "item_value": "HR", "display_text": "人力资源部" },
        { "item_value": "Finance", "display_text": "财务部" }
      ]
    }
  ]
}
```

### 阶段二：视觉参考生成

为了准确理解每个字段的用途，需要生成页面图片作为视觉参考：

```bash
python pdf_imaging.py render input.pdf "$SKILL_OUT/reference_images"
```

在 `"$SKILL_OUT/reference_images"` 目录下会生成每页的 PNG 图片。结合字段元数据 JSON 和这些图片，可以确定每个字段的语义含义。

### 阶段三：准备填写数据

创建填写数据 JSON 文件（保存到 `"$SKILL_OUT/<name>_fill_data.json"`）：

```json
{
  "entries": [
    {
      "field_id": "fullName",
      "target_page": 1,
      "input_value": "张伟",
      "notes": "用户的全名"
    },
    {
      "field_id": "citizenStatus",
      "target_page": 1,
      "input_value": "Yes",
      "notes": "中国公民标识"
    },
    {
      "field_id": "genderChoice",
      "target_page": 1,
      "input_value": "Male",
      "notes": "性别选择"
    },
    {
      "field_id": "departmentSelect",
      "target_page": 2,
      "input_value": "IT",
      "notes": "所属部门"
    }
  ]
}
```

**重要提示**：

- `field_id` 必须与 `field_metadata.json` 中的 `identifier` 完全匹配
- `target_page` 必须与字段的 `page_index` 一致
- 复选框使用 `selected_state` 值表示选中状态
- 单选按钮使用 `available_options` 中的 `option_value`
- 下拉选择框使用 `dropdown_items` 中的 `item_value`

### 阶段四：执行表单填充

使用 populate 命令将数据填充到 PDF：

```bash
python form_fields.py populate input.pdf "$SKILL_OUT/<name>_fill_data.json" "$SKILL_OUT/<name>.pdf"
```

该命令会自动验证字段 ID 的有效性、值的合法性以及页面匹配性。如果遇到错误，请根据错误提示修正填写数据 JSON 后重试。

---

## 路径 B：非可填充表单处理流程

适用于静态 PDF 文档，需要通过视觉定位和文本注解完成填写。

### 准备阶段：视觉素材生成

首先将 PDF 转换为高分辨率图片，用于后续的视觉分析：

```bash
python pdf_imaging.py render static_form.pdf "$SKILL_OUT/visual_analysis"
```

转换完成后，仔细检查每个页面的 PNG 图片，识别所有需要填写数据的区域。对于每个输入区域，需要精确定义两个关键要素：

1. **标签区域（Label Region）**：包含字段说明文本的区域
2. **填写区域（Entry Region）**：实际填写数据的位置

这两个区域的边界框**绝对不能重叠**。填写区域应仅包含数据输入空间，通常位于标签的相邻位置。

**常见布局模式识别**：

**内嵌标签布局**

```
┌────────────────────────────┐
│ 联系电话:                   │
└────────────────────────────┘
```

填写区域应从标签右侧开始，延伸至框的右边缘。

**前置标签布局**

```
电子邮箱: __________________________
```

填写区域应覆盖下划线的完整宽度。

**后置标签布局**

```
_____________________
出生日期
```

填写区域覆盖上划线宽度，常用于日期和签名字段。

**上置标签布局**

```
紧急联系人信息:
__________________________________________
```

填写区域从标签底部延伸至下划线，覆盖完整宽度。

**复选框布局**

```
您是否持有有效驾照？ 是 □  否 □
```

- 定位实际的复选框方块（□）
- 区分标签文本（"是"、"否"）与可点击区域
- 填写区域边界框应仅覆盖小方块，不包含标签文本

### 定位阶段：构建坐标映射文件

创建坐标配置 JSON 文件（保存到 `"$SKILL_OUT/<name>_annotation_config.json"`），定义所有填写区域的坐标信息：

```json
{
  "page_dimensions": [
    {
      "page_num": 1,
      "pixel_width": 1240,
      "pixel_height": 1754
    },
    {
      "page_num": 2,
      "pixel_width": 1240,
      "pixel_height": 1754
    }
  ],
  "field_definitions": [
    {
      "page_num": 1,
      "field_description": "输入申请人的完整姓名",
      "label_text": "申请人姓名",
      "label_region": [25, 120, 90, 138],
      "entry_region": [95, 120, 270, 138],
      "content_config": {
        "display_text": "李明",
        "font_size_px": 14,
        "color_hex": "000000"
      }
    },
    {
      "page_num": 1,
      "field_description": "勾选以确认年满18周岁",
      "label_text": "已满18岁",
      "label_region": [95, 520, 128, 538],
      "entry_region": [135, 525, 150, 540],
      "content_config": {
        "display_text": "✓"
      }
    },
    {
      "page_num": 2,
      "field_description": "填写申请日期",
      "label_text": "申请日期",
      "label_region": [25, 680, 85, 698],
      "entry_region": [90, 680, 250, 698],
      "content_config": {
        "display_text": "2026-03-24",
        "font_size_px": 12,
        "color_hex": "333333"
      }
    }
  ]
}
```

**坐标系统说明**：

- 边界框格式：`[left, top, right, bottom]`（像素坐标）
- 原点位于图片左上角
- `font_size_px` 默认值为 14
- `color_hex` 格式为 RRGGBB，默认值为 "000000"（黑色）
- 复选框使用 "✓" 或 "X" 表示选中状态

### 校验阶段：边界框验证

#### 自动化验证

运行验证命令检查边界框的合法性：

```bash
python annotation_form.py validate "$SKILL_OUT/<name>_annotation_config.json"
```

该命令会检测以下问题：

- 标签区域与填写区域是否存在重叠
- 填写区域的高度是否足够容纳文本
- 坐标值是否超出页面边界

如果发现错误，请根据提示调整坐标配置 JSON 中的边界框坐标，然后重新验证，直到所有检查通过。

#### 可视化验证

**关键步骤：必须进行人工视觉检查**

为每页生成验证标注图片：

```bash
python pdf_imaging.py overlay 1 "$SKILL_OUT/<name>_annotation_config.json" "$SKILL_OUT/visual_analysis/page_1.png" "$SKILL_OUT/visual_analysis/page_1_validated.png"
```

验证图片中：

- **红色矩形**：标记填写区域（entry_region）
- **蓝色矩形**：标记标签区域（label_region）

**检查清单**：

- ✓ 红色矩形必须完全覆盖填写空间，不包含任何标签文本
- ✓ 蓝色矩形必须完整包含标签文字
- ✓ 对于复选框：红色矩形应精确居中在复选框方块上
- ✓ 两个矩形之间不能有任何重叠

如果发现任何定位不准确的情况，请修改坐标配置 JSON，重新生成验证图片，重复此过程直到边界框完全精确。

### 生成阶段：创建填写后的文档

所有验证通过后，使用注解填充命令生成最终 PDF：

```bash
python annotation_form.py fill static_form.pdf "$SKILL_OUT/<name>_annotation_config.json" "$SKILL_OUT/<name>.pdf"
```

该命令会根据坐标配置 JSON 中的定义，在 PDF 上创建文本注解，将填写内容精确放置在指定位置。

---

## 命令速查表

### 可填充表单处理

```bash
# 先按文首「输出路径规范」设置好 $SKILL_OUT（bash / PowerShell 各自写法见上）

# 检测表单类型
python form_fields.py detect <pdf_file>

# 提取字段元数据
python form_fields.py inspect <pdf_file> "$SKILL_OUT/<name>_metadata.json"

# 生成视觉参考图片
python pdf_imaging.py render <pdf_file> "$SKILL_OUT/reference_images"

# 填充表单数据
python form_fields.py populate <pdf_file> "$SKILL_OUT/<name>_fill_data.json" "$SKILL_OUT/<name>.pdf"
```

### 非可填充表单处理

```bash
# 先按文首「输出路径规范」设置好 $SKILL_OUT（bash / PowerShell 各自写法见上）

# 生成视觉分析图片
python pdf_imaging.py render <pdf_file> "$SKILL_OUT/visual_analysis"

# 验证边界框配置
python annotation_form.py validate "$SKILL_OUT/<name>_annotation_config.json"

# 生成验证标注图片
python pdf_imaging.py overlay <page_num> "$SKILL_OUT/<name>_annotation_config.json" "$SKILL_OUT/visual_analysis/page_<n>.png" "$SKILL_OUT/visual_analysis/page_<n>_validated.png"

# 执行注解填充
python annotation_form.py fill <pdf_file> "$SKILL_OUT/<name>_annotation_config.json" "$SKILL_OUT/<name>.pdf"
```

---

## 故障排查

### 可填充表单常见问题

**问题**：`populate` 命令报告 "Field not found"
**解决**：检查 `fill_data.json` 中的 `field_id` 是否与 `field_metadata.json` 中的 `identifier` 完全一致（区分大小写）

**问题**：复选框无法选中
**解决**：确认使用的值是 `selected_state` 而非 `unselected_state`

**问题**：下拉选择框显示空白
**解决**：验证使用的值存在于 `dropdown_items` 列表的 `item_value` 中

### 非可填充表单常见问题

**问题**：验证命令报告 "Overlapping regions detected"
**解决**：调整 `annotation_config.json` 中的边界框坐标，确保标签区域和填写区域完全不重叠

**问题**：填写后的文字显示不完整
**解决**：增大填写区域的宽度或减小字体大小

**问题**：文字位置偏移
**解决**：使用验证标注图片重新检查边界框定位，微调坐标值
