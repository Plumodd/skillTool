#!/usr/bin/env python3
"""
PDF 水印添加工具

功能：
- 为 PDF 添加文本水印
- 支持自定义水印文字、字体大小、颜色、透明度、旋转角度
- 支持平铺水印模式

用法：
python add_watermark.py <input_pdf> <output_pdf> --text "水印文字" [选项]

示例：
python add_watermark.py input.pdf output.pdf --text "机密文件" --font-size 60 --opacity 0.3
"""

import argparse
import sys
from pathlib import Path
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
import io
import platform


def _register_chinese_font() -> str:
    """注册中文字体供水印使用，返回已注册字体名。

    优先级：系统 TTF/TTC 黑体 → reportlab 内置 CID 宋体（STSong-Light，
    无需字体文件，跨平台保底）。
    注意：skill 自带的 AlibabaPuHuiTi-*.otf 为 CFF/OTF，reportlab TTFont
    不支持，不能用于此处。
    """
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
    # 保底：reportlab 内置 CID 字体，无需任何字体文件
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


DEFAULT_FONT = _register_chinese_font()


def create_watermark_page(width, height, text, font_size=60, opacity=0.3, 
                          rotation=45, color=(0.7, 0.7, 0.7), tile=False, 
                          font_name=None):
    """
    创建水印页面
    
    参数：
        width, height: 页面尺寸
        text: 水印文字
        font_size: 字体大小
        opacity: 透明度 (0-1)
        rotation: 旋转角度
        color: RGB颜色元组 (0-1 范围)
        tile: 是否平铺水印
        font_name: 字体名称
    
    返回：
        PdfReader 对象
    """
    if font_name is None:
        font_name = DEFAULT_FONT
    
    # 创建一个临时 PDF 用于水印
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height))
    
    # 设置透明度
    c.setFillColor(Color(color[0], color[1], color[2], alpha=opacity))
    c.setFont(font_name, font_size)
    
    if tile:
        # 平铺水印模式（错行排列，避免网格感）
        text_width = c.stringWidth(text, font_name, font_size)
        spacing_x = text_width + 200
        spacing_y = font_size * 5
        stagger_offset = spacing_x * 0.5
        
        rows = int(height / spacing_y) + 3
        cols = int(width / spacing_x) + 3
        
        c.saveState()
        
        for row in range(-1, rows):
            for col in range(-1, cols):
                x = col * spacing_x
                y = row * spacing_y
                # 奇数行水平偏移半个间距，形成错行效果
                if row % 2 == 1:
                    x += stagger_offset
                
                c.saveState()
                c.translate(x, y)
                c.rotate(rotation)
                c.drawCentredString(0, 0, text)
                c.restoreState()
        
        c.restoreState()
    else:
        # 单个居中水印
        c.saveState()
        c.translate(width / 2, height / 2)
        c.rotate(rotation)
        c.drawCentredString(0, 0, text)
        c.restoreState()
    
    c.save()
    packet.seek(0)
    
    return PdfReader(packet)


def add_watermark_to_pdf(input_path, output_path, text, font_size=60, 
                         opacity=0.3, rotation=45, color=(0.7, 0.7, 0.7), 
                         tile=False, font_name=None):
    """
    为 PDF 添加水印
    
    参数：
        input_path: 输入 PDF 路径
        output_path: 输出 PDF 路径
        text: 水印文字
        font_size: 字体大小
        opacity: 透明度
        rotation: 旋转角度
        color: RGB颜色元组
        tile: 是否平铺
        font_name: 字体名称
    """
    # 读取原始 PDF
    reader = PdfReader(input_path)
    writer = PdfWriter()
    
    # 为每一页添加水印
    for page_num, page in enumerate(reader.pages):
        # 获取页面尺寸
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        
        # 创建水印页面
        watermark = create_watermark_page(
            width, height, text, font_size, opacity, 
            rotation, color, tile, font_name
        )
        
        # 合并水印和原页面
        watermark_page = watermark.pages[0]
        page.merge_page(watermark_page)
        
        # 添加到输出
        writer.add_page(page)
    
    # 添加 AI 生成标识
    from ai_label import add_ai_generated_label
    add_ai_generated_label(writer)

    # 保存结果
    with open(output_path, 'wb') as output_file:
        writer.write(output_file)
    
    print(f"✓ 成功添加水印: {output_path}")
    print(f"  - 水印文字: {text}")
    print(f"  - 页数: {len(reader.pages)}")


def main():
    parser = argparse.ArgumentParser(
        description='为 PDF 添加水印',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 添加单个居中水印
  python add_watermark.py input.pdf output.pdf --text "机密文件"
  
  # 添加平铺水印
  python add_watermark.py input.pdf output.pdf --text "机密文件" --tile
  
  # 自定义样式
  python add_watermark.py input.pdf output.pdf --text "机密文件" \\
      --font-size 80 --opacity 0.2 --rotation 30 --color 1,0,0
        """
    )
    
    parser.add_argument('input_pdf', help='输入 PDF 文件路径')
    parser.add_argument('output_pdf', help='输出 PDF 文件路径')
    parser.add_argument('--text', required=True, help='水印文字')
    parser.add_argument('--font-size', type=int, default=60, 
                       help='字体大小 (默认: 60)')
    parser.add_argument('--opacity', type=float, default=0.3,
                       help='透明度 0-1 (默认: 0.3)')
    parser.add_argument('--rotation', type=float, default=45,
                       help='旋转角度 (默认: 45)')
    parser.add_argument('--color', type=str, default='0.7,0.7,0.7',
                       help='RGB颜色，用逗号分隔 (默认: 0.7,0.7,0.7)')
    parser.add_argument('--tile', action='store_true',
                       help='平铺水印模式')
    parser.add_argument('--font-name', default=None,
                       help='字体名称 (默认: 自动检测系统中文字体，保底 STSong-Light)')
    
    args = parser.parse_args()
    
    # 解析颜色
    try:
        color = tuple(float(x.strip()) for x in args.color.split(','))
        if len(color) != 3:
            raise ValueError("颜色必须是3个值")
    except:
        print("错误: 颜色格式不正确，应为 'R,G,B' 格式，如 '0.7,0.7,0.7'")
        sys.exit(1)
    
    # 检查输入文件
    if not Path(args.input_pdf).exists():
        print(f"错误: 文件不存在: {args.input_pdf}")
        sys.exit(1)
    
    # 确保输出目录存在
    output_path = Path(args.output_pdf)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 添加水印
    try:
        add_watermark_to_pdf(
            args.input_pdf, args.output_pdf, args.text,
            args.font_size, args.opacity, args.rotation, 
            color, args.tile, args.font_name
        )
    except Exception as e:
        print(f"错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()