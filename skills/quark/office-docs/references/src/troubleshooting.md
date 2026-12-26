## 排障手册

> ⚠️ **平台提示**：下文部分诊断脚本为 **macOS / Linux / WSL** 下的 Bash + `qpdf` 示例（含 `grep`/`2>&1`/`$()`/`[ -f ]` 等）。Windows 上请在 **WSL** 中执行，或优先用本 skill 的跨平台 Python 脚本与 `pypdf` 完成检测/修复；纯 Python 示例（如下面的加密文档处理）跨平台可直接用。

### 常见问题诊断

#### 加密文档处理

```python
from pypdf import PdfReader
from typing import Optional

class EncryptedPdfHandler:
    """加密 PDF 处理器"""

    def try_decrypt(
        self,
        pdf_path: str,
        passwords: list
    ) -> Optional[PdfReader]:
        """
        尝试使用多个密码解密
        """
        for password in passwords:
            try:
                reader = PdfReader(pdf_path)

                if reader.is_encrypted:
                    success = reader.decrypt(password)
                    if success:
                        return reader
                else:
                    return reader

            except Exception:
                continue

        return None

# 使用示例
handler = EncryptedPdfHandler()
common_passwords = ["", "123456", "password", "admin"]

reader = handler.try_decrypt("encrypted.pdf", common_passwords)
if reader:
    print("解密成功")
else:
    print("所有密码尝试失败")
```

#### 损坏文件修复

```bash
#!/bin/bash

# PDF 损坏诊断与修复脚本

PDF_FILE="$1"

if [ -z "$PDF_FILE" ]; then
    echo "用法: $0 pdf_file"
    exit 1
fi

echo "=== PDF 损坏诊断 ==="
echo "文件: $PDF_FILE"
echo ""

# 检查文件完整性
echo "1. 检查文件完整性..."
if qpdf --check "$PDF_FILE" 2>&1 | grep -q "No errors"; then
    echo "   ✓ 文件结构正常"
else
    echo "   ✗ 检测到错误"
fi

# 尝试修复
echo ""
echo "2. 尝试自动修复..."
if qpdf --repair "$PDF_FILE" repaired.pdf 2>&1; then
    echo "   ✓ 修复成功: repaired.pdf"
else
    echo "   ✗ 修复失败"
fi

# 提取可读页面
echo ""
echo "3. 尝试提取可读页面..."
qpdf --empty --pages "$PDF_FILE" 1-z -- recovered.pdf 2>&1

if [ -f "recovered.pdf" ]; then
    recovered_pages=$(qpdf --show-n-pages recovered.pdf)
    echo "   ✓ 恢复 $recovered_pages 页: recovered.pdf"
else
    echo "   ✗ 恢复失败"
fi
```

### 性能问题排查

#### 内存使用监控

```python
import psutil
import time
from contextlib import contextmanager

@contextmanager
def memory_monitor(operation_name: str):
    """内存使用监控上下文"""
    process = psutil.Process()
    start_memory = process.memory_info().rss / 1024 / 1024  # MB

    print(f"[{operation_name}] 开始，当前内存: {start_memory:.2f} MB")
    start_time = time.time()

    try:
        yield
    finally:
        end_memory = process.memory_info().rss / 1024 / 1024
        elapsed = time.time() - start_time

        memory_delta = end_memory - start_memory
        print(f"[{operation_name}] 完成")
        print(f"  耗时: {elapsed:.2f} 秒")
        print(f"  内存变化: {memory_delta:+.2f} MB")
        print(f"  最终内存: {end_memory:.2f} MB")

# 使用示例
with memory_monitor("处理大型 PDF"):
    # 执行 PDF 处理操作
    pass
```

## 依赖许可一览

### Python 库

| 库名称     | 许可证类型   | 商业使用 | 修改限制       |
| ---------- | ------------ | -------- | -------------- |
| pypdf      | BSD 3-Clause | ✓        | 需保留版权声明 |
| pdfplumber | MIT          | ✓        | 需保留版权声明 |
| pypdfium2  | Apache 2.0   | ✓        | 需保留版权声明 |
| reportlab  | BSD 3-Clause | ✓        | 需保留版权声明 |
| PyPDF2     | BSD 3-Clause | ✓        | 需保留版权声明 |

### JavaScript 库

| 库名称     | 许可证类型 | 商业使用 | 修改限制       |
| ---------- | ---------- | -------- | -------------- |
| pdf-lib    | MIT        | ✓        | 需保留版权声明 |
| pdfjs-dist | Apache 2.0 | ✓        | 需保留版权声明 |

### 命令行工具

| 工具名称      | 许可证类型 | 商业使用 | 修改限制       |
| ------------- | ---------- | -------- | -------------- |
| poppler-utils | GPL-2.0    | ✓        | 需开源衍生作品 |
| qpdf          | Apache 2.0 | ✓        | 需保留版权声明 |
| ghostscript   | AGPL-3.0   | ✗        | 需开源衍生作品 |
