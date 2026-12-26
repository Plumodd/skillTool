#!/usr/bin/env python3
"""
图文 HTML 骨架填充脚本

用法：
    python3 md_to_html.py <skeleton.html> <report.md> <输出html路径>

功能：
    - 读取 Agent 已生成的骨架 HTML（含 <!-- CONTENT --> 单一正文占位符）
    - 读取 report.md，跳过标题区与摘要后，一次性把剩余正文整体转为 HTML
    - 图片 ![alt](url) 渲染为 <figure><img loading="lazy"><figcaption>alt</figcaption></figure>
    - 溯源链接 <a> 自动添加 class="ref"
    - 输出填充后的完整 HTML

依赖：
    - markdown 库（必需）。若未安装，请先执行：pip install markdown
"""

import sys
import os
import re
import json

try:
    import markdown
except ImportError:
    print("错误: 缺少 markdown 库", file=sys.stderr)
    print("请执行以下命令安装后重新运行脚本:", file=sys.stderr)
    print("  pip install markdown", file=sys.stderr)
    sys.exit(1)


# ═══════════════════════════════════════════════════════════════════════════════
# MD→HTML 转换
# ═══════════════════════════════════════════════════════════════════════════════

def convert_md_to_html(md_text):
    """使用 markdown 库一次性将整段 MD 转为 HTML"""
    extensions = ['tables', 'fenced_code', 'toc']
    return markdown.markdown(md_text, extensions=extensions)


# ═══════════════════════════════════════════════════════════════════════════════
# 图片处理：<img> → <figure><img loading="lazy"><figcaption>...</figcaption></figure>
# ═══════════════════════════════════════════════════════════════════════════════

IMG_TAG_RE = re.compile(r'<img\b[^>]*?>', re.IGNORECASE)
_ATTR_RE = re.compile(r'(\w[\w-]*)\s*=\s*"([^"]*)"')


def wrap_images_as_figure(html_content):
    """将 markdown 生成的 <img> 包装为带图注的 figure。

    规则：
    - 提取 img 的 src 与 alt
    - 输出 <figure class="report-figure"><img src alt loading="lazy"><figcaption>alt</figcaption></figure>
    - alt 为空时不输出 figcaption
    - markdown 通常把独立图片放进 <p> 中，这里保留段落结构，仅替换 img 本体
    """
    def replace_img(match):
        tag = match.group(0)
        attrs = dict(_ATTR_RE.findall(tag))
        src = attrs.get('src', '').strip()
        alt = attrs.get('alt', '').strip()
        if not src:
            return tag
        caption = f'<figcaption>{alt}</figcaption>' if alt else ''
        return (
            f'<figure class="report-figure">'
            f'<img src="{src}" alt="{alt}" loading="lazy">'
            f'{caption}'
            f'</figure>'
        )

    return IMG_TAG_RE.sub(replace_img, html_content)


# ═══════════════════════════════════════════════════════════════════════════════
# 图片布局：连续多图 → 等大网格；单图 → 固定尺寸
# ═══════════════════════════════════════════════════════════════════════════════

_FIGURE_RE = r'<figure class="report-figure">.*?</figure>'


def group_consecutive_figures(html_content):
    """将连续的多张图片组织为等大网格；单张图片固定尺寸。

    - 先把「仅包含 figure 的 <p>」解包，使 figure 成为顶层块
    - 再把相邻的 figure（仅空白分隔、位于块边界）合并进
      <div class="figure-grid" data-count="N">
    - data-count 供模板 CSS 决定列数：1=单图固定尺寸，2/3=等分多列，>=4=自适应网格
    """
    # 1) 解包仅含 figure 的段落：<p>(figures)</p> → (figures)
    p_only_figures = re.compile(
        r'<p>\s*((?:' + _FIGURE_RE + r'\s*)+)</p>', re.DOTALL)
    html_content = p_only_figures.sub(lambda m: m.group(1), html_content)

    # 2) 合并相邻 figure 为网格容器（仅在块边界起始，避免包裹行内图片）
    run_re = re.compile(
        r'(?<![^\s>])(?:' + _FIGURE_RE + r'\s*)+', re.DOTALL)

    def wrap_run(match):
        figures = re.findall(_FIGURE_RE, match.group(0), re.DOTALL)
        if not figures:
            return match.group(0)
        inner = ''.join(figures)
        return f'<div class="figure-grid" data-count="{len(figures)}">{inner}</div>'

    return run_re.sub(wrap_run, html_content)


# ═══════════════════════════════════════════════════════════════════════════════
# 图片汇总：读取 addition_info，末尾生成 gallery 章节
# ═══════════════════════════════════════════════════════════════════════════════

def build_image_summary(addition_info_path):
    """读取 addition_info，把所有图片（按 url 去重）汇总为末尾「图片汇总」章节。

    章节含搜索框 + 标签筛选 + 卡片网格（由模板内置 JS 渲染）；
    标签取自图片所属的 search_pic_query（缺省回退 sub_agent_query）。
    图片数据以 JSON 内联在 <script type="application/json" id="gallery-data"> 中，
    供模板 JS 消费。返回 (section_html, count)；无有效图片或文件缺失时返回 ('', 0)。
    """
    if not addition_info_path or not os.path.exists(addition_info_path):
        return '', 0
    try:
        with open(addition_info_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (ValueError, OSError):
        return '', 0
    if not isinstance(data, list):
        return '', 0

    order = []          # 保持首次出现顺序的 url 列表
    by_url = {}         # url -> {'title': ..., 'tags': [...]}
    for item in data:
        if not isinstance(item, dict):
            continue
        sub_query = (item.get('sub_agent_query') or '').strip()
        for sub in item.get('sub_agent_result', []) or []:
            if not isinstance(sub, dict):
                continue
            pic_query = (sub.get('search_pic_query') or '').strip()
            tag = pic_query or sub_query
            for img in sub.get('imgs', []) or []:
                if not isinstance(img, dict):
                    continue
                url = (img.get('url') or '').strip()
                if not url:
                    continue
                if url not in by_url:
                    by_url[url] = {'title': (img.get('title') or '').strip(), 'tags': []}
                    order.append(url)
                if tag and tag not in by_url[url]['tags']:
                    by_url[url]['tags'].append(tag)

    if not order:
        return '', 0

    items = [
        {'title': by_url[u]['title'], 'url': u, 'tags': by_url[u]['tags']}
        for u in order
    ]
    # 内联 JSON：转义 < 防止提前逗出 </script>
    data_json = json.dumps(items, ensure_ascii=False).replace('<', '\\u003c')
    count = len(items)

    section = (
        '\n<section class="image-summary" id="imageSummary">\n'
        '<h2>图片汇总</h2>\n'
        '<p class="image-summary-desc">全部图片集中展示，支持搜索与标签筛选，共 '
        + str(count) + ' 张</p>\n'
        '<div class="gallery-controls">\n'
        '<input type="text" id="gallerySearch" class="gallery-search" '
        'placeholder="搜索名称或标签…" autocomplete="off">\n'
        '<div class="gallery-tags" id="galleryTags"></div>\n'
        '<div class="gallery-stats">当前显示 <span id="galleryCount">'
        + str(count) + '</span> / ' + str(count) + ' 张</div>\n'
        '</div>\n'
        '<div class="gallery-grid" id="galleryGrid"></div>\n'
        '<div class="gallery-empty" id="galleryEmpty" hidden>未找到匹配的图片</div>\n'
        '<script type="application/json" id="gallery-data">' + data_json + '</script>\n'
        '</section>\n'
    )
    return section, count


# ═══════════════════════════════════════════════════════════════════════════════
# 溯源链接处理
# ═══════════════════════════════════════════════════════════════════════════════

def add_ref_class(html_content):
    """为所有溯源链接添加 class="ref"，并确保显示文本带中括号

    - 报告正文中所有 <a> 链接均为溯源引用，统一处理
    - 添加 class="ref"
    - 直接使用 MD 中的原文简称，确保显示文本带 [...] 中括号
    """
    def replace_link(match):
        url = match.group(1)
        text = match.group(2)
        display_text = text.strip()
        if not display_text.startswith('['):
            display_text = f'[{display_text}]'
        return f'<a class="ref" href="{url}" rel="noopener" target="_blank">{display_text} </a>'

    pattern = r'<a href="([^"]+)">([^<]+)</a>'
    return re.sub(pattern, replace_link, html_content)


# ═══════════════════════════════════════════════════════════════════════════════
# 正文提取与骨架填充
# ═══════════════════════════════════════════════════════════════════════════════

CONTENT_PLACEHOLDER_RE = re.compile(r'<!--\s*CONTENT\s*-->')


def extract_body_md(md_content):
    """从 report.md 中提取正文 MD（跳过标题区与摘要）

    - 标题区：第一个 ## 之前的所有内容（# 主标题、副标题、日期等元信息）
    - 摘要章节：## 摘要 / ## 摘要 xxx 整段内容
    - 返回：从第一个非摘要 ## 章节起，到文末的完整 MD（保留章节级 ## 标题）
    """
    lines = md_content.split('\n')
    body_lines = []
    in_title_block = True
    skip_summary = False

    for line in lines:
        stripped = line.strip()

        if in_title_block:
            if stripped.startswith('## '):
                in_title_block = False
            else:
                continue

        if stripped.startswith('## '):
            title = stripped[3:].strip()
            if title == '摘要' or title.startswith('摘要'):
                skip_summary = True
                continue
            else:
                skip_summary = False

        if skip_summary:
            continue

        body_lines.append(line)

    return '\n'.join(body_lines).strip()


def fill_skeleton(skeleton_html, body_md, addition_info_path=None):
    """将正文 MD 一次性转为 HTML（含图片 figure 化 + 连续多图网格化），
    并追加「图片汇总」章节，填充到 <!-- CONTENT --> 占位符

    返回: (filled_html, stats_dict)
    """
    placeholders = CONTENT_PLACEHOLDER_RE.findall(skeleton_html)
    if not placeholders:
        return skeleton_html, {'placeholder_count': 0, 'filled': False}

    body_html = convert_md_to_html(body_md)
    body_html = wrap_images_as_figure(body_html)
    body_html = group_consecutive_figures(body_html)
    body_html = add_ref_class(body_html)

    gallery_html, gallery_count = build_image_summary(addition_info_path)
    combined_html = body_html + gallery_html

    filled_html = CONTENT_PLACEHOLDER_RE.sub(lambda m: combined_html, skeleton_html, count=1)

    img_count = body_html.count('<figure class="report-figure">')
    stats = {
        'placeholder_count': len(placeholders),
        'filled': True,
        'body_md_chars': len(body_md),
        'body_html_chars': len(body_html),
        'image_count': img_count,
        'gallery_count': gallery_count,
    }
    return filled_html, stats


# ═══════════════════════════════════════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    args = [a for a in sys.argv[1:] if a != '--fill']
    if len(args) < 3:
        print("用法: python3 md_to_html.py <skeleton.html> <report.md> <输出html路径> [addition_info路径]")
        print()
        print("功能: 将 report.md 的正文一次性填充到骨架 HTML 的 <!-- CONTENT --> 占位符")
        print("  skeleton.html:   Agent 生成的骨架 HTML（含 <!-- CONTENT --> 单一正文占位符）")
        print("  report.md:       完整的 Markdown 图文报告")
        print("  输出html路径:    填充后的 HTML 输出位置（可与 skeleton 路径相同）")
        print("  addition_info路径: 可选，图片信息源；提供时在末尾生成「图片汇总」章节")
        print("                   缺省时自动尝试 report.md 同目录下的 addition_info")
        sys.exit(1)

    skeleton_path, md_path, output_path = args[0], args[1], args[2]
    addition_info_path = args[3] if len(args) > 3 else None

    if not os.path.exists(skeleton_path):
        print(f"错误: 骨架文件不存在: {skeleton_path}", file=sys.stderr)
        print("请先用 Write 工具生成骨架 HTML", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(md_path):
        print(f"错误: report.md 不存在: {md_path}", file=sys.stderr)
        sys.exit(1)

    # addition_info 缺省时自动尝试 report.md 同目录下的 addition_info
    if addition_info_path is None:
        candidate = os.path.join(os.path.dirname(os.path.abspath(md_path)), 'addition_info')
        if os.path.exists(candidate):
            addition_info_path = candidate

    with open(skeleton_path, 'r', encoding='utf-8') as f:
        skeleton_html = f.read()

    with open(md_path, 'r', encoding='utf-8') as f:
        md_content = f.read()

    body_md = extract_body_md(md_content)
    if not body_md:
        print("错误: report.md 中未找到正文内容（## 章节）", file=sys.stderr)
        sys.exit(1)

    filled_html, stats = fill_skeleton(skeleton_html, body_md, addition_info_path)

    if not stats['filled']:
        print("错误: 骨架中未找到 <!-- CONTENT --> 占位符", file=sys.stderr)
        print("请确认 report-skeleton.html 在摘要之后放置了 <!-- CONTENT --> 占位符", file=sys.stderr)
        sys.exit(1)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(filled_html)

    print(f"✓ 骨架填充完成: {output_path}")
    print(f"  正文 MD: {stats['body_md_chars']} 字符 → 正文 HTML: {stats['body_html_chars']} 字符")
    print(f"  图片: {stats['image_count']} 张已渲染为 figure")
    if stats.get('gallery_count'):
        print(f"  图片汇总: {stats['gallery_count']} 张已生成 gallery 章节")
    if stats['placeholder_count'] > 1:
        remaining = stats['placeholder_count'] - 1
        print(
            f"  ⚠ 检测到 {stats['placeholder_count']} 处 <!-- CONTENT --> 占位符，已替换首处，剩余 {remaining} 处未处理",
            file=sys.stderr,
        )


if __name__ == '__main__':
    main()