## Python 生态系统

### pypdfium2 - 高级渲染引擎

pypdfium2 是 Chromium PDFium 引擎的 Python 绑定，提供高性能渲染和精确的页面操作能力。

#### 批量生成缩略图（函数式风格）

```python
from pathlib import Path
from typing import List
import pypdfium2 as pdfium
from concurrent.futures import ProcessPoolExecutor

def render_page_as_thumbnail(page_data: tuple) -> None:
    """渲染单个页面为缩略图"""
    pdf_path, page_idx, output_dir = page_data
    pdf_doc = pdfium.PdfDocument(pdf_path)
    page = pdf_doc[page_idx]

    bitmap = page.render(scale=0.5, rotation=0)
    pil_img = bitmap.to_pil()

    output_path = Path(output_dir) / f"thumb_{page_idx:04d}.png"
    pil_img.save(output_path, optimize=True)

def generate_thumbnails_batch(pdf_path: str, output_dir: str, workers: int = 4) -> List[str]:
    """使用多进程批量生成缩略图"""
    pdf_doc = pdfium.PdfDocument(pdf_path)
    total_pages = len(pdf_doc)

    tasks = [(pdf_path, idx, output_dir) for idx in range(total_pages)]

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    with ProcessPoolExecutor(max_workers=workers) as executor:
        executor.map(render_page_as_thumbnail, tasks)

    return [str(Path(output_dir) / f"thumb_{idx:04d}.png") for idx in range(total_pages)]
```

#### 精确区域文本提取（使用 pathlib）

```python
from pathlib import Path
import pypdfium2 as pdfium

class TextRegionExtractor:
    """基于区域坐标的文本提取器"""

    def __init__(self, pdf_path: Path):
        self.pdf_doc = pdfium.PdfDocument(str(pdf_path))

    def extract_by_bbox(self, page_num: int, bbox: tuple) -> str:
        """
        按边界框提取文本
        bbox: (left, top, right, bottom) 坐标
        """
        page = self.pdf_doc[page_num]
        full_text = page.get_text()

        # 注意：pypdfium2 的文本提取不直接支持 bbox
        # 这里展示基本用法，实际区域提取需要结合坐标计算
        return full_text

    def extract_page_metadata(self, page_num: int) -> dict:
        """提取页面元数据"""
        page = self.pdf_doc[page_num]
        return {
            'width': page.get_width(),
            'height': page.get_height(),
            'rotation': page.get_rotation()
        }

# 使用示例
pdf_file = Path("reports/annual_report.pdf")
extractor = TextRegionExtractor(pdf_file)
metadata = extractor.extract_page_metadata(0)
```

### pdfplumber - 精确数据提取
