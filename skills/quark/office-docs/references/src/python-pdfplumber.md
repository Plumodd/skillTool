pdfplumber 专注于精确的文本和表格提取，提供基于坐标的精细控制能力。

#### 智能表格检测与导出

```python
import json
from pathlib import Path
import pdfplumber

class TableExtractor:
    """智能表格提取器"""

    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path

    def detect_tables(self, page_num: int) -> list:
        """检测页面中的所有表格"""
        with pdfplumber.open(str(self.pdf_path)) as pdf:
            page = pdf.pages[page_num]

            # 使用多策略检测
            tables = page.extract_tables({
                "vertical_strategy": "text",
                "horizontal_strategy": "text",
                "min_words_vertical": 3,
                "min_words_horizontal": 3
            })

            return tables

    def export_tables_to_json(self, output_path: Path) -> None:
        """将所有表格导出为 JSON"""
        all_tables = []

        with pdfplumber.open(str(self.pdf_path)) as pdf:
            for page_idx, page in enumerate(pdf.pages):
                tables = page.extract_tables()

                for table_idx, table in enumerate(tables):
                    table_data = {
                        'page': page_idx + 1,
                        'table_index': table_idx + 1,
                        'rows': table,
                        'row_count': len(table),
                        'col_count': len(table[0]) if table else 0
                    }
                    all_tables.append(table_data)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(all_tables, f, ensure_ascii=False, indent=2)

# 使用示例
extractor = TableExtractor(Path("data/financial_statement.pdf"))
extractor.export_tables_to_json(Path("output/tables.json"))
```

#### 基于视觉的文本区域提取

```python
import pdfplumber
from typing import List, Tuple

def extract_text_regions(pdf_path: str, regions: List[Tuple[int, Tuple[float, float, float, float]]]) -> dict:
    """
    按指定区域提取文本
    regions: [(page_num, (x0, top, x1, bottom)), ...]
    """
    results = {}

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, bbox in regions:
            page = pdf.pages[page_num]
            cropped = page.within_bbox(bbox)
            text = cropped.extract_text()

            results[f"page_{page_num + 1}_region"] = text

    return results

# 使用示例
target_regions = [
    (0, (50, 100, 500, 200)),  # 第1页顶部区域
    (1, (100, 300, 600, 400))  # 第2页中部区域
]
extracted = extract_text_regions("document.pdf", target_regions)
```

### reportlab - 专业排版引擎

reportlab 提供完整的 PDF 创建能力，适合生成复杂的报表和文档。
