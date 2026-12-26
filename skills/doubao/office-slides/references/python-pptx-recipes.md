# python-pptx 常用配方

> 读它之前：已决定用 python-pptx 本地构建或改版 `.pptx`。脚本依赖 `python-pptx`；缺失时先在任务环境安装。
> 约定：工作目录在任务区，不在技能目录内写文件。

## 1. 打开与保存

```python
from pptx import Presentation
from pptx.util import Inches, Pt, Emu

prs = Presentation()                  # 空白 deck；打开模板用 Presentation("模板.pptx")
prs.slide_width  = Inches(13.333)    # 16:9
prs.slide_height = Inches(7.5)
prs.save("output.pptx")
```

- 打开模板做底包：`Presentation(src)`，在其版式上增改页；不另起空白模板。
- 保存前确认输出目录存在；不覆盖用户原件，先写副本。

## 2. 页面与版式

```python
blank = prs.slide_layouts[6]         # 空白版式（索引随模板不同，先遍历 layouts 确认）
slide = prs.slides.add_slide(blank)
```

- 遍历 `prs.slide_layouts` 按名称找标题/正文版式，不要硬猜索引。
- 复制既有页做新内容页：深拷贝其 slide XML 与关系，沿用占位符与底板。

## 3. 文本框与段落

```python
tb = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1))
tf = tb.text_frame
tf.word_wrap = True
p = tf.paragraphs[0]
p.text = "标题：核心结论"
p.font.size = Pt(28)
p.font.bold = True
p.font.name = "微软雅黑"
```

- 多段：`tf.add_paragraph()`；段内多格式用 `run`：`r = p.add_run(); r.text = ...; r.font...`。
- 沿用原格式换字：直接改占位符/既有文本框的 run 文字，保留其 `rPr`。
- 文本溢出先精简文字，再缩字号/加宽文本框。

## 4. 图片与表格

```python
slide.shapes.add_picture("img.png", Inches(1), Inches(2), width=Inches(4))

rows, cols = 3, 2
table = slide.shapes.add_table(rows, cols, Inches(1), Inches(3), Inches(6), Inches(2)).table
table.cell(0, 0).text = "指标"
```

- 图片只给 `width` 或只给 `height` 时按原比例缩放；两个都给会拉伸变形。
- 表格列宽按内容预留；表头加粗、底色统一。

## 5. 原生图表

```python
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE

chart_data = CategoryChartData()
chart_data.categories = ["Q1", "Q2", "Q3"]
chart_data.add_series("营收", (120, 150, 190))
slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                       Inches(1), Inches(3), Inches(6), Inches(3), chart_data)
```

- 数值来自原始材料；占位图表标注"模拟数据，待替换"。
- 图表类型按数据选：趋势折线、对比柱状、占比饼图、多维雷达；选型原则同 office-sheets 图表表。

## 6. 母版与主题

- `prs.slide_masters` / `slide_layouts` 读母版与版式；主题配色、字体在母版层统一改。
- 不通过手工逐页刷颜色字体复用母版规则。

## 7. 常见坑

- 中文字体要同时设 `font.name` 与东亚字体属性；只设西文名可能导致 CJK 回退。
- `add_textbox` 默认不自动换行，显式 `word_wrap = True`。
- 保存后未重算的图表/公式缓存可能为空，交付前渲染核对。
- 不依赖 python-pptx 保留 think-cell、嵌入对象、宏；这类部件走手术链路原样保留。
