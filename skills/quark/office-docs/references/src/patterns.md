## 实战模式

### 批处理管道

#### Python 批量处理框架

```python
from pathlib import Path
from typing import Callable, Optional
import logging
from concurrent.futures import ThreadPoolExecutor

class PdfBatchProcessor:
    """PDF 批量处理框架"""

    def __init__(
        self,
        input_dir: Path,
        output_dir: Path,
        max_workers: int = 4
    ):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers

        # 配置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def process_file(
        self,
        pdf_path: Path,
        processor: Callable[[Path, Path], Optional[Path]]
    ) -> Optional[Path]:
        """处理单个文件"""
        try:
            output_path = processor(pdf_path, self.output_dir)
            self.logger.info(f"成功处理: {pdf_path.name}")
            return output_path
        except Exception as e:
            self.logger.error(f"处理失败 {pdf_path.name}: {str(e)}")
            return None

    def run_batch(
        self,
        processor: Callable[[Path, Path], Optional[Path]],
        pattern: str = "*.pdf"
    ) -> list:
        """批量运行处理"""
        pdf_files = list(self.input_dir.glob(pattern))

        if not pdf_files:
            self.logger.warning(f"未找到匹配的文件: {pattern}")
            return []

        self.logger.info(f"找到 {len(pdf_files)} 个文件待处理")

        self.output_dir.mkdir(parents=True, exist_ok=True)

        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [
                executor.submit(self.process_file, pdf_file, processor)
                for pdf_file in pdf_files
            ]

            for future in futures:
                result = future.result()
                if result:
                    results.append(result)

        self.logger.info(f"批量处理完成，成功 {len(results)} 个")
        return results

# 使用示例：批量提取文本
def extract_text_processor(pdf_path: Path, output_dir: Path) -> Path:
    """文本提取处理器"""
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    text = "\n".join([page.extract_text() for page in reader.pages])

    output_path = output_dir / f"{pdf_path.stem}.txt"
    output_path.write_text(text, encoding='utf-8')

    return output_path

# 执行批处理
processor = PdfBatchProcessor(
    Path("input/pdfs"),
    Path("output/texts")
)
results = processor.run_batch(extract_text_processor)
```

### 大文件分片处理

#### 分块处理框架

```python
from pathlib import Path
from typing import Generator
from pypdf import PdfReader, PdfWriter

class PdfChunkProcessor:
    """大文件分片处理器"""

    def __init__(self, chunk_size: int = 50):
        self.chunk_size = chunk_size

    def create_chunks(
        self,
        pdf_path: Path,
        output_dir: Path
    ) -> Generator[Path, None, None]:
        """
        将大 PDF 分片为多个小文件
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        reader = PdfReader(str(pdf_path))
        total_pages = len(reader.pages)

        base_name = pdf_path.stem

        for start_idx in range(0, total_pages, self.chunk_size):
            end_idx = min(start_idx + self.chunk_size, total_pages)

            chunk_writer = PdfWriter()

            for page_idx in range(start_idx, end_idx):
                chunk_writer.add_page(reader.pages[page_idx])

            chunk_number = start_idx // self.chunk_size + 1
            chunk_path = output_dir / f"{base_name}_chunk_{chunk_number:03d}.pdf"

            with open(chunk_path, 'wb') as f:
                chunk_writer.write(f)

            yield chunk_path

    def process_chunks(
        self,
        pdf_path: Path,
        output_dir: Path,
        processor: Callable[[Path], None]
    ) -> list:
        """
        处理所有分片
        """
        results = []

        for chunk_path in self.create_chunks(pdf_path, output_dir):
            try:
                result = processor(chunk_path)
                results.append(result)
            except Exception as e:
                print(f"处理分片失败 {chunk_path}: {str(e)}")

        return results

# 使用示例：分块提取文本
def process_chunk_text(chunk_path: Path) -> str:
    """处理单个分片"""
    reader = PdfReader(str(chunk_path))
    text = "\n".join([page.extract_text() for page in reader.pages])
    return text

processor = PdfChunkProcessor(chunk_size=30)
results = processor.process_chunks(
    Path("large_document.pdf"),
    Path("chunks"),
    process_chunk_text
)
```
