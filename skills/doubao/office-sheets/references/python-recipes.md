# Python 配方：openpyxl 与 pandas

> 读它之前：决定用 Python 构建/改写 `.xlsx`。依赖 `openpyxl`；数据分析可用 `pandas`。
> 工作目录在任务区，不在技能目录内写文件。

## 1. 新建工作簿

```python
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill

wb = Workbook()
ws = wb.active
ws.title = "明细"
ws.append(["月份", "销售额", "同比增长率"])
ws.append(["1月", 120000, None])
wb.save("report.xlsx")
```

- 表头先写一行；数据逐行 `append`，不跳格拼坐标。
- 样式按区域统一设置：标题加粗、表头底色、对齐方式；跨工作簿复制样式用 `copy()` 分别复制 font/fill/border/alignment。

## 2. 写公式（不写死值）

```python
ws["C2"] = "=B2/B1-1"          # 公式字符串以 = 开头
ws["C2"].number_format = "0.0%"
```

- 跨表引用：`"='2025 销售'!B2"`，Sheet 名含空格/中文用单引号。
- 数组唯一值：`from openpyxl.worksheet.formula import ArrayFormula`。
- 保存后公式缓存可能为空；需要结果值时用 LibreOffice 重算或在 Excel 中打开保存。

## 3. 读取与体检

```python
from openpyxl import load_workbook
wb = load_workbook("src.xlsx")          # 保留公式；不要用 data_only 加载后再保存
ws = wb["明细"]
merged = list(ws.merged_cells.ranges)
```

- `data_only=True` 只用于只读查看缓存值，不用于编辑回写。
- 遍历行列用 `ws.iter_rows(values_only=True)`；按坐标取格 `ws["A1"]`。

## 4. 分组汇总（pandas）

```python
import pandas as pd

pivot = pd.pivot_table(
    df, index=["产品类别"], columns=["地区"], values="销售额",
    aggfunc="sum", margins=True, margins_name="合计",
)
pivot = pivot.reset_index()
```

- 聚合口径按任务：`sum` / `mean` / `median` / `count`；比率重算，不求和。
- MultiIndex 列名展平时保留维度信息，不用去重掩盖冲突。

## 5. 原生图表

```python
from openpyxl.chart import BarChart, Reference

chart = BarChart()
chart.title = "各月销售额"
data = Reference(ws, min_col=2, min_row=1, max_row=ws.max_row)
cats = Reference(ws, min_col=1, min_row=2, max_row=ws.max_row)
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
ws.add_chart(chart, "E2")
```

- 选型见 `charts.md`；图表数据引用明细表的有界范围。
- 图表标题写结论；轴单位在标题或系列名里标明。

## 6. 常见坑

- 编号、证件号写成数字会丢前导零：设文本格式或写字符串。
- 合并单元格只有左上格可写值；取消合并不丢其他格内容。
- 插入/删除行列后，公式与图表引用范围要复核。
- VBA、原生透视表、切片器、外部链接往返后可能丢失；需要保留时先查部件，无保真方案就保留原件说明。
- CSV 导出 utf-8 时带 BOM，避免 Excel 打开中文乱码。
