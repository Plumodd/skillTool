#!/usr/bin/env python3
"""
PDF 页面旋转工具

功能：
- 旋转 PDF 所有页面或指定页面
- 支持顺时针/逆时针旋转
- 支持 90/180/270 度旋转

用法：
python rotate_pages.py <input_pdf> <output_pdf> --angle 90 [选项]

示例：
python rotate_pages.py input.pdf output.pdf --angle 90
python rotate_pages.py input.pdf output.pdf --angle -90 --pages 1,3,5
"""

import argparse
import sys
from pathlib import Path
from pypdf import PdfReader, PdfWriter


def rotate_pdf_pages(input_path, output_path, angle=90, pages=None):
    """
    旋转 PDF 页面
    
    参数：
        input_path: 输入 PDF 路径
        output_path: 输出 PDF 路径
        angle: 旋转角度，正数顺时针，负数逆时针 (90, 180, 270, -90, -180, -270)
        pages: 要旋转的页码列表（从1开始），None 表示所有页面
    """
    # 读取原始 PDF
    reader = PdfReader(input_path)
    writer = PdfWriter()
    total_pages = len(reader.pages)
    
    # 解析页码
    if pages is None:
        pages_to_rotate = set(range(total_pages))  # 所有页面
    else:
        # 转换为 0 索引
        pages_to_rotate = set(p - 1 for p in pages if 1 <= p <= total_pages)
    
    # 处理每一页
    for page_num, page in enumerate(reader.pages):
        if page_num in pages_to_rotate:
            # 旋转页面
            page.rotate(angle)
        
        writer.add_page(page)
    
    # 保存结果
    with open(output_path, 'wb') as output_file:
        writer.write(output_file)
    
    rotated_count = len(pages_to_rotate)
    print(f"✓ 成功旋转 PDF 页面: {output_path}")
    print(f"  - 旋转角度: {angle}° ({'顺时针' if angle > 0 else '逆时针'})")
    print(f"  - 旋转页数: {rotated_count} / {total_pages}")
    if pages is not None:
        print(f"  - 指定页面: {sorted(pages)}")


def parse_pages(pages_str):
    """
    解析页码字符串
    
    支持格式：
    - 单个页码: "1"
    - 多个页码: "1,3,5"
    - 页码范围: "1-5"
    - 混合格式: "1,3-5,8"
    
    返回：页码列表（从1开始）
    """
    if not pages_str:
        return None
    
    pages = set()
    for part in pages_str.split(','):
        part = part.strip()
        if '-' in part:
            # 页码范围
            start, end = part.split('-')
            start, end = int(start.strip()), int(end.strip())
            pages.update(range(start, end + 1))
        else:
            # 单个页码
            pages.add(int(part))
    
    return sorted(pages)


def main():
    parser = argparse.ArgumentParser(
        description='旋转 PDF 页面',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 所有页面顺时针旋转 90 度
  python rotate_pages.py input.pdf output.pdf --angle 90
  
  # 所有页面逆时针旋转 90 度
  python rotate_pages.py input.pdf output.pdf --angle -90
  
  # 旋转 180 度
  python rotate_pages.py input.pdf output.pdf --angle 180
  
  # 仅旋转指定页面
  python rotate_pages.py input.pdf output.pdf --angle 90 --pages 1,3,5
  
  # 旋转页码范围
  python rotate_pages.py input.pdf output.pdf --angle 90 --pages 1-3,7-9
        """
    )
    
    parser.add_argument('input_pdf', help='输入 PDF 文件路径')
    parser.add_argument('output_pdf', help='输出 PDF 文件路径')
    parser.add_argument('--angle', type=int, default=90,
                       choices=[90, 180, 270, -90, -180, -270],
                       help='旋转角度: 正数顺时针, 负数逆时针 (默认: 90)')
    parser.add_argument('--pages', type=str, default=None,
                       help='要旋转的页码，从1开始，支持范围 (如: 1,3,5 或 1-3,7-9)')
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not Path(args.input_pdf).exists():
        print(f"错误: 文件不存在: {args.input_pdf}")
        sys.exit(1)
    
    # 确保输出目录存在
    output_path = Path(args.output_pdf)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 解析页码
    pages = parse_pages(args.pages) if args.pages else None
    
    # 旋转页面
    try:
        rotate_pdf_pages(args.input_pdf, args.output_pdf, args.angle, pages)
    except Exception as e:
        print(f"错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
