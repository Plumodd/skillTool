## 命令行工具集

> ⚠️ **平台与依赖提示**：本文示例为 **macOS / Linux / WSL** 下的 Bash 脚本，依赖外部二进制（poppler 的 `pdftoppm`/`pdfimages`、`qpdf`）及 `mkdir -p`/`rm -f`/`du`/`wc`/`for` 等 shell 语法，均非本 skill 声明的依赖（本 skill 「无系统级二进制依赖」）。
>
> - **Windows：**优先用本 skill 的跨平台 Python 脚本（`scripts/pdf_imaging.py`、`scripts/form_fields.py` 等）完成渲图/拆合/提取；确需 poppler/qpdf 时在 **WSL** 中运行下列脚本，不要直接拷进 PowerShell。
> - 下列 Bash 脚本仅作为 Linux/WSL 环境的补充参考。

### poppler 套件

Poppler 提供一系列强大的命令行工具，用于 PDF 处理和转换。

#### 批量转换为高分辨率图片

```bash
#!/bin/bash

# 批量转换 PDF 为高分辨率 PNG 图片
# 使用方法: ./convert_to_images.sh input_directory output_directory

INPUT_DIR="${1:-./pdfs}"
OUTPUT_DIR="${2:-./images}"

# 创建输出目录
mkdir -p "$OUTPUT_DIR"

# 遍历所有 PDF 文件
for pdf_file in "$INPUT_DIR"/*.pdf; do
    if [ -f "$pdf_file" ]; then
        # 获取文件名（不含扩展名）
        base_name=$(basename "$pdf_file" .pdf)

        # 创建子目录
        output_subdir="$OUTPUT_DIR/$base_name"
        mkdir -p "$output_subdir"

        # 转换为 300 DPI 的 PNG 图片
        echo "正在转换: $pdf_file"
        pdftoppm -png -r 300 "$pdf_file" "$output_subdir/page"

        echo "完成: $output_subdir/"
    fi
done

echo "批量转换完成"
```

#### 提取嵌入的图片资源

```bash
#!/bin/bash

# 提取 PDF 中嵌入的所有图片
# 使用方法: ./extract_images.sh document.pdf output_folder

PDF_FILE="$1"
OUTPUT_DIR="${2:-./extracted_images}"

if [ -z "$PDF_FILE" ]; then
    echo "请指定 PDF 文件"
    exit 1
fi

mkdir -p "$OUTPUT_DIR"

# 列出所有嵌入图片
echo "分析嵌入图片..."
pdfimages -list "$PDF_FILE"

# 提取所有图片（保持原始格式）
echo "开始提取..."
pdfimages -all "$PDF_FILE" "$OUTPUT_DIR/img"

# 统计提取结果
image_count=$(ls -1 "$OUTPUT_DIR" | wc -l)
echo "提取完成，共 $image_count 个图片文件"
```

### qpdf - PDF 瑞士军刀

qpdf 提供全面的 PDF 操作能力，包括拆分、合并、优化和修复。

#### 智能拆分策略

```bash
#!/bin/bash

# 智能拆分 PDF
# 根据文件大小自动选择拆分策略

INPUT_PDF="$1"
MAX_SIZE_MB="${2:-10}"  # 每个文件最大 10MB

if [ -z "$INPUT_PDF" ]; then
    echo "用法: $0 input.pdf [max_size_mb]"
    exit 1
fi

# 获取文件大小（MB）
file_size_mb=$(du -m "$INPUT_PDF" | cut -f1)

echo "原始文件大小: ${file_size_mb}MB"

if [ "$file_size_mb" -le "$MAX_SIZE_MB" ]; then
    echo "文件大小符合要求，无需拆分"
    exit 0
fi

# 计算需要拆分的份数
parts=$((file_size_mb / MAX_SIZE_MB + 1))

echo "将拆分为 $parts 份"

# 执行拆分
qpdf --split-pages=$((parts)) "$INPUT_PDF" "output_part_%02d.pdf"

echo "拆分完成"
ls -lh output_part_*.pdf
```

#### PDF 优化与压缩管道

```bash
#!/bin/bash

# PDF 优化管道
# 组合多种优化策略

INPUT_PDF="$1"
OUTPUT_PDF="${2:-optimized.pdf}"

if [ -z "$INPUT_PDF" ]; then
    echo "用法: $0 input.pdf [output.pdf]"
    exit 1
fi

echo "开始优化..."

# 第一步：线性化（网络优化）
echo "步骤 1: 线性化处理..."
qpdf --linearize "$INPUT_PDF" temp_linearized.pdf

# 第二步：移除无用对象
echo "步骤 2: 清理无用对象..."
qpdf --optimize-level=all temp_linearized.pdf temp_cleaned.pdf

# 第三步：重新组织结构
echo "步骤 3: 重新组织结构..."
qpdf --recompress-flate temp_cleaned.pdf "$OUTPUT_PDF"

# 清理临时文件
rm -f temp_linearized.pdf temp_cleaned.pdf

# 显示优化结果
original_size=$(du -h "$INPUT_PDF" | cut -f1)
optimized_size=$(du -h "$OUTPUT_PDF" | cut -f1)

echo "优化完成"
echo "原始大小: $original_size"
echo "优化后大小: $optimized_size"
```
