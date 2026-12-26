# 字体与中文（CJK）支持

> 适用：PDF/Word 生成与编辑中的中文注册、字体回退链、缺字/方块/乱码排查、字体子集。本族库内**不捆绑字体文件**，全部探测宿主系统字体；库内字体目录缺失属正常，脚本按系统字体兜底。

## 字体回退链

### PDF 生成

1. 用户显式指定字体 → 直接使用。
2. 系统 CJK 字体探测（按平台候选列表命中即用）。
3. 仍无可用字体 → 报错并提示安装 Noto Sans CJK / 微软雅黑 / 文泉驿等 CJK 字体。

各库约束不同，见下。

### PyMuPDF（fitz）

- `fitz.Font(fontfile=...)` 可加载 OTF/CFF；嵌入时自动子集化。
- 标识/水印等单点文字用系统 CJK 字体；字体缺失时标识可被跳过，不要为补字体回退到无衬线外文字体。

### reportlab

- 默认 Helvetica **不含中文**，必须先注册字体，否则中文渲染为方块（□）。
- `TTFont` **只认 TTF/TTC（glyf 表），不能加载 CFF/OTF**。
- 系统 TTF/TTC 黑体优先；系统字体不可用时，保底用内置 CID 字体 `STSong-Light`（宋体外观，无需字体文件，跨平台）。

```python
import platform
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

def register_chinese_font() -> str:
    system = platform.system()
    if system == "Darwin":
        candidates = [("/System/Library/Fonts/PingFang.ttc", "PingFang", 0),
                      ("/System/Library/Fonts/STHeiti Medium.ttc", "STHeiti", 0)]
    elif system == "Windows":
        candidates = [("C:/Windows/Fonts/msyh.ttc", "MicrosoftYaHei", 0),
                      ("C:/Windows/Fonts/simsun.ttc", "SimSun", 0)]
    else:
        candidates = [("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "NotoSansCJK", 0),
                      ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", "WQYMicroHei", 0),
                      ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "WQYZenHei", 0)]
    for font_path, font_name, subfont_index in candidates:
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path, subfontIndex=subfont_index))
            return font_name
        except Exception:
            continue
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"
```

使用要点：`ParagraphStyle` 用 `fontName=chinese_font`（不要 `parent=` 继承默认 Helvetica）；`TableStyle` 设 `('FONTNAME', ..., chinese_font)`；Canvas `setFont(chinese_font, 12)`；TTC 用 `subfontIndex=0`。

> 若需要黑体观感且系统字体不可用，优先改用 PyMuPDF 生成，而不是在 reportlab 里降级宋体。

### .ttc 子字体索引

`.ttc` 是字体集合，PyMuPDF/reportlab 需指定含 CJK 字形的子字体索引，否则可能加载到不含中文的子字体而渲染方块。`font_manager._detect_ttc_cjk_index` 用「中」（U+4E2D）检测含 CJK 字形的子字体；`fontTools` 不可用时回退索引 0。

## 系统字体探测目录（只读宿主，不写入库内）

| 平台 | 探测目录 |
| --- | --- |
| Windows | `%WINDIR%\Fonts` |
| macOS | `/System/Library/Fonts`、`/Library/Fonts`、`<用户目录>/Library/Fonts`、Office `DFonts` 目录 |
| Linux | `/usr/share/fonts`、`/usr/local/share/fonts`、`<用户目录>/.fonts`、`<用户目录>/.local/share/fonts` |

CJK 关键字：noto、cjk、droid、wqy、heiti、songti、pingfang、msyh、simhei、simsun、simkai、hiragino、gothic、mincho。

## 缺字 / 乱码排查

| 现象 | 可能原因 | 处置 |
| --- | --- | --- |
| 中文方块 □ | 未注册中文字体 / 用了不含 CJK 的字体 | 按上注册；TTC 检查子字体索引 |
| CID 乱码、提取出乱码 | 字体未嵌入或编码异常 | 换系统字体重生成；读取侧换库（PyMuPDF → pdfplumber） |
| 部分字缺、其余正常 | 字体子集不含该字形 | 换覆盖更全的 CJK 字体（Noto Sans CJK） |
| 表格/正文文字发浅 | 渲染链路 Type3 字体或颜色被洗 | 见 `pdf-generate-and-layout.md` 排版硬保证；不用整页透明覆盖层 |
| 上标/下标显示实心方块 | 用了 Unicode 上下标字符（₀₁₂…⁰¹…），内置字体无字形 | Paragraph 用 `<sub>`/`<super>`；Canvas 手动调字号位置 |
| 代码区 CJK 黑体观感不同 | Story 链路代码区由 Droid Sans Fallback 渲染 | 已知取舍，黑体观感正常即可 |

## 字体子集与体积

- PyMuPDF 嵌入时自动子集化，只保留用到的字形，控制 PDF 体积。
- 不要把完整 CJK 字体随技能库分发；大字体不进库（单文件 >20 MB 一律不入库）。
- 交付 PDF 前确认中文显示正常、无缺字；字体名/字号在样式表中统一管理。

## Word 文档字体约定

- 正文中文宋体/黑体，西文 Times New Roman 或 Calibri；标题用黑体/加粗。
- docx 内字号为半磅值（pt × 2）；行距 twips（240 = 单倍行距）。
- 模板自带字体在打开机器上缺失时，Word/WPS 会做字体替换；跨平台交付优先用通用中文字体名，不绑定冷门字体。

## 保留的上游原文

- `src/python-reportlab.md`：reportlab 中文注册完整示例与动态报表生成器
