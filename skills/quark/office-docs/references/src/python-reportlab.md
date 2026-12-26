## 中文字体支持（重要）

reportlab 默认使用 Helvetica 字体，**不支持中文字符**。如果 PDF 中包含中文内容，必须注册中文字体，否则中文会显示为方块（□）。

### 字体选型约束

- 本 skill 在 `scripts/fonts/` 自带 **AlibabaPuHuiTi-Regular.otf / Bold.otf**（阿里巴巴普惠体，集团自有字体可商用）。它是 **CFF/OTF**，仅 **PyMuPDF（fitz）** 支持（`md_to_pdf.py`、`ai_label.py` 均用它）；**reportlab 的 TTFont 只认 TTF/TTC（glyf 表），不能加载这两个 OTF**。
- 因此 reportlab 链路的中文字体策略：**系统 TTF/TTC 黑体 → reportlab 内置 CID 字体（STSong-Light，无需字体文件，跨平台保底）**。

```python
import platform
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont


def register_chinese_font() -> str:
    """注册中文字体，返回已注册的字体名称。"""
    system = platform.system()
    if system == "Darwin":
        candidates = [
            ("/System/Library/Fonts/PingFang.ttc", "PingFang", 0),
            ("/System/Library/Fonts/STHeiti Medium.ttc", "STHeiti", 0),
        ]
    elif system == "Windows":
        candidates = [
            ("C:/Windows/Fonts/msyh.ttc", "MicrosoftYaHei", 0),
            ("C:/Windows/Fonts/simsun.ttc", "SimSun", 0),
        ]
    else:
        candidates = [
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "NotoSansCJK", 0),
            ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", "WQYMicroHei", 0),
            ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "WQYZenHei", 0),
        ]

    for font_path, font_name, subfont_index in candidates:
        try:
            pdfmetrics.registerFont(
                TTFont(font_name, font_path, subfontIndex=subfont_index)
            )
            return font_name
        except Exception:
            continue

    # 保底：reportlab 内置 CID 字体，无需任何字体文件（外观为宋体）
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"
```

> 若需要黑体观感且系统字体不可用，优先改用 PyMuPDF（`fitz.Font(fontfile=...)` 支持自带普惠体 OTF）生成，而不是降级 reportlab 宋体。

### 使用要点

1. **ParagraphStyle 中指定字体**：使用 `fontName=chinese_font` 而非 `parent=self.styles['Normal']`（parent 会继承默认的 Helvetica）
2. **TableStyle 中指定字体**：`('FONTNAME', (0, 0), (-1, -1), chinese_font)`
3. **Canvas 直接绘制**：`canvas.setFont(chinese_font, 12)`
4. **TTC 字体集合**：使用 `subfontIndex=0` 参数指定子字体索引

### 完整示例

```python
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import ParagraphStyle

chinese_font = register_chinese_font()

style = ParagraphStyle(
    name='ChineseBody',
    fontName=chinese_font,  # 关键：指定中文字体
    fontSize=12,
    leading=18,
)

doc = SimpleDocTemplate("output.pdf", pagesize=A4)
doc.build([Paragraph("这是中文内容测试", style)])
```

---

#### 动态报表生成器（面向对象设计）

```python
from dataclasses import dataclass
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

@dataclass
class ReportSection:
    """报表章节数据类"""
    title: str
    data: list
    has_header: bool = True

class PdfReportGenerator:
    """PDF 报表生成器"""

    def __init__(self, output_path: str, page_size=A4):
        self.doc = SimpleDocTemplate(output_path, pagesize=page_size)
        self.styles = getSampleStyleSheet()
        self.elements = []

    def add_title(self, title: str, level: int = 1) -> None:
        """添加标题"""
        style_name = f'Heading{level}'
        title_para = Paragraph(title, self.styles[style_name])
        self.elements.append(title_para)
        self.elements.append(Spacer(1, 12))

    def add_table(self, section: ReportSection) -> None:
        """添加表格章节"""
        if section.has_header:
            table = Table(section.data)

            # 应用样式
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ECF0F1')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ]))
        else:
            table = Table(section.data)

        self.elements.append(table)
        self.elements.append(Spacer(1, 12))

    def build(self) -> None:
        """生成 PDF"""
        self.doc.build(self.elements)

# 使用示例
generator = PdfReportGenerator("reports/quarterly_review.pdf")
generator.add_title("2024年第一季度业务回顾")

sales_section = ReportSection(
    title="销售数据",
    data=[
        ['产品线', '一月', '二月', '三月', '总计'],
        ['电子产品', '¥450,000', '¥520,000', '¥480,000', '¥1,450,000'],
        ['家居用品', '¥320,000', '¥350,000', '¥380,000', '¥1,050,000'],
        ['服装', '¥280,000', '¥310,000', '¥340,000', '¥930,000']
    ]
)

generator.add_title("销售业绩", level=2)
generator.add_table(sales_section)
generator.build()
```
