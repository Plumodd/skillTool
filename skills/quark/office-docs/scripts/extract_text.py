#!/usr/bin/env python3
"""
统一的 Word 文档内容提取工具

按文档原始顺序提取所有内容，包括：
- 段落文本（含标题层级识别）
- 文本框内容（通过解析 XML 提取，支持多列布局排序）
- 表格（转为 Markdown 表格）
- 图片（提取到本地目录，在 Markdown 中以相对路径引用）

所有内容按其在 document.xml 中的出现顺序输出，确保位置还原。

用法：
    python extract_text.py input.docx -o output.md
    python extract_text.py input.docx -o output.json --format json
    python extract_text.py input.docx -o output.md --no-images
"""

import argparse
import hashlib
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Optional, Tuple

# Word XML 命名空间前缀常量
W_NS = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A_NS = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R_NS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
WPS_NS = '{http://schemas.microsoft.com/office/word/2010/wordprocessingShape}'
MC_NS = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
PIC_NS = '{http://schemas.openxmlformats.org/drawingml/2006/picture}'
V_NS = '{urn:schemas-microsoft-com:vml}'
REL_NS = '{http://schemas.openxmlformats.org/package/2006/relationships}'


# 链接与脚注还原选项，由 extract_document_content() 统一设置
_LINK_OPTS = {
    # 仅控制超链接 URL 是否内联：strip=只留链接文字（默认，与历史行为一致）
    # inline=输出 [文字](URL)。脚注属于文档内容，不受此开关影响，始终提取。
    'mode': 'strip',
    'rel_map': {},      # rId → Target
    'footnotes': {},    # 脚注 id → 文本
}


def _build_footnote_map(docx_path: str) -> Dict[str, str]:
    """从 word/footnotes.xml 构建 脚注 id → 文本 的映射（跳过分隔符脚注）"""
    result = {}
    try:
        with zipfile.ZipFile(docx_path, 'r') as archive:
            if 'word/footnotes.xml' not in archive.namelist():
                return result
            with archive.open('word/footnotes.xml') as f:
                root = ET.fromstring(f.read())
        for fn in root.findall(f'{W_NS}footnote'):
            fid = fn.get(f'{W_NS}id')
            ftype = fn.get(f'{W_NS}type')
            if fid is None or ftype in ('separator', 'continuationSeparator'):
                continue
            try:
                if int(fid) <= 0:
                    continue
            except ValueError:
                pass
            texts = [t.text for t in fn.iter(f'{W_NS}t') if t.text]
            result[fid] = ''.join(texts).strip()
    except Exception:
        return result
    return result


def _build_relationship_map(docx_path: str) -> Dict[str, str]:
    """从 word/_rels/document.xml.rels 构建 rId → Target 的映射"""
    rel_map = {}
    with zipfile.ZipFile(docx_path, 'r') as archive:
        rels_path = 'word/_rels/document.xml.rels'
        if rels_path not in archive.namelist():
            return rel_map
        with archive.open(rels_path) as f:
            tree = ET.parse(f)
            root = tree.getroot()
            for rel in root.findall(f'{REL_NS}Relationship'):
                rid = rel.get('Id', '')
                target = rel.get('Target', '')
                rel_map[rid] = target
    return rel_map


def _extract_images_from_archive(docx_path: str, output_dir: Path, deduplicate: bool = True) -> Dict[str, str]:
    """
    从 docx 中提取所有 word/media/ 下的图片到 output_dir。

    返回 media文件名 → 输出文件名 的映射（如 'image1.png' → 'image1.png'）。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    extracted = {}
    seen_hashes = set()

    with zipfile.ZipFile(docx_path, 'r') as archive:
        media_files = sorted(f for f in archive.namelist() if f.startswith('word/media/'))
        for media_file in media_files:
            data = archive.read(media_file)
            filename = Path(media_file).name
            file_hash = hashlib.md5(data).hexdigest()

            if deduplicate and file_hash in seen_hashes:
                continue
            seen_hashes.add(file_hash)

            dest = output_dir / filename
            with open(dest, 'wb') as f:
                f.write(data)
            extracted[filename] = filename

    return extracted


def _get_heading_level(paragraph_element) -> Optional[int]:
    """从段落的样式属性中检测标题层级，返回 1-6 或 None"""
    pPr = paragraph_element.find(f'{W_NS}pPr')
    if pPr is None:
        return None
    pStyle = pPr.find(f'{W_NS}pStyle')
    if pStyle is None:
        return None
    style_val = pStyle.get(f'{W_NS}val', '')
    heading_match = re.match(r'[Hh]eading(\d)', style_val)
    if heading_match:
        return int(heading_match.group(1))
    if style_val in ('1', '2', '3', '4', '5', '6'):
        return int(style_val)
    return None


# w:ins(修订插入) / w:smartTag(智能标记) / w:sdt(内容控件) 只是包装层，
# 里面的 w:r、w:hyperlink 属于正文内容，必须解包提取；
# mc:AlternateContent 与 w:drawing 仍然跳过（文本框/图片另有处理路径）。
_TRANSPARENT_TAGS = (
    f'{W_NS}ins',
    f'{W_NS}smartTag',
    f'{W_NS}sdt',
    f'{W_NS}sdtContent',
    f'{W_NS}customXml',
)


def _iter_paragraph_content(paragraph_element):
    """按文档顺序产出段落里的 w:r 与 w:hyperlink，透明穿过修订/智能标记/内容控件包装层"""
    for child in paragraph_element:
        if child.tag in (f'{W_NS}r', f'{W_NS}hyperlink'):
            yield child
        elif child.tag in _TRANSPARENT_TAGS:
            for sub in _iter_paragraph_content(child):
                yield sub
        # 其余（mc:AlternateContent、w:drawing、w:pPr、w:del 等）跳过


def _extract_paragraph_text_direct(paragraph_element) -> str:
    """
    提取段落中的纯文本内容，只处理段落直接子元素中的 w:r 和 w:hyperlink。

    跳过 mc:AlternateContent（包含文本框/图片的容器）和 w:drawing 等非文本元素，
    避免将文本框内容或 mc:Fallback 中的展平文本重复提取；
    但会解包 w:ins/w:smartTag/w:sdt 等包装层，不丢失修订插入、智能标记与内容控件里的文字。

    链接与脚注还原（受 _LINK_OPTS 控制）：
    - w:hyperlink 在 mode='inline' 时输出 `[文字](URL)`，mode='strip' 时只输出文字；
      内部书签链接（w:anchor）输出 `[文字](#锚点)`
    - w:footnoteReference 始终输出 `[^n]`（脚注属文档内容，历史版本整份丢弃）
    """
    texts = []
    mode = _LINK_OPTS.get('mode', 'inline')
    rel_map = _LINK_OPTS.get('rel_map', {})

    for child in _iter_paragraph_content(paragraph_element):
        if child.tag == f'{W_NS}r':
            # 检查 run 内是否包含 drawing（图片），如果是则跳过文本提取
            has_drawing = child.find(f'{W_NS}drawing') is not None
            if has_drawing:
                continue
            for text_elem in child.findall(f'{W_NS}t'):
                if text_elem.text:
                    texts.append(text_elem.text)
            for fn_ref in child.findall(f'{W_NS}footnoteReference'):
                fid = fn_ref.get(f'{W_NS}id')
                if fid:
                    texts.append(f'[^{fid}]')
        elif child.tag == f'{W_NS}hyperlink':
            link_texts = []
            for run in child.findall(f'{W_NS}r'):
                for text_elem in run.findall(f'{W_NS}t'):
                    if text_elem.text:
                        link_texts.append(text_elem.text)
                for fn_ref in run.findall(f'{W_NS}footnoteReference'):
                    fid = fn_ref.get(f'{W_NS}id')
                    if fid:
                        link_texts.append(f'[^{fid}]')
            label = ''.join(link_texts)
            if not label:
                continue
            if mode == 'strip':
                texts.append(label)
                continue
            rid = child.get(f'{R_NS}id')
            anchor = child.get(f'{W_NS}anchor')
            target = rel_map.get(rid, '') if rid else ''
            if target:
                texts.append(f'[{label}]({target})')
            elif anchor:
                texts.append(f'[{label}](#{anchor})')
            else:
                texts.append(label)
        # 跳过 mc:AlternateContent、w:drawing 等非文本子元素
    return ''.join(texts).strip()


def _find_image_rids_in_paragraph(paragraph_element) -> List[str]:
    """
    在段落的直接子元素中查找图片的 r:embed ID。

    只处理段落直接子元素中的 w:r > w:drawing 和顶层 mc:AlternateContent > mc:Choice，
    避免从 mc:Fallback 中重复提取图片。
    """
    rids = []
    seen_rids = set()

    def _add_rid(rid):
        if rid and rid not in seen_rids:
            seen_rids.add(rid)
            rids.append(rid)

    for child in paragraph_element:
        if child.tag == f'{W_NS}r':
            # w:r > w:drawing > ... > a:blip
            for blip in child.iter(f'{A_NS}blip'):
                _add_rid(blip.get(f'{R_NS}embed'))
            for imagedata in child.iter(f'{V_NS}imagedata'):
                _add_rid(imagedata.get(f'{R_NS}id'))

        elif child.tag == f'{MC_NS}AlternateContent':
            # 优先从 mc:Choice 中提取，跳过 mc:Fallback
            choice = child.find(f'{MC_NS}Choice')
            target = choice if choice is not None else child.find(f'{MC_NS}Fallback')
            if target is not None:
                for blip in target.iter(f'{A_NS}blip'):
                    _add_rid(blip.get(f'{R_NS}embed'))
                for imagedata in target.iter(f'{V_NS}imagedata'):
                    _add_rid(imagedata.get(f'{R_NS}id'))

    return rids


def _table_element_to_markdown(table_element) -> str:
    """将 w:tbl XML 元素转为 Markdown 表格"""
    rows = []
    for tr in table_element.findall(f'{W_NS}tr'):
        cells = []
        for tc in tr.findall(f'{W_NS}tc'):
            cell_texts = []
            for para in tc.findall(f'{W_NS}p'):
                # 复用段落提取逻辑，使单元格内的超链接/脚注引用同样被还原
                line = _extract_paragraph_text_direct(para)
                if line:
                    cell_texts.append(line)
            cells.append(' '.join(cell_texts))
        rows.append(cells)

    if not rows:
        return ''

    max_cols = max(len(row) for row in rows)
    for row in rows:
        while len(row) < max_cols:
            row.append('')

    def escape_cell(text):
        return text.replace('|', '\\|')

    lines = []
    header = rows[0]
    lines.append('| ' + ' | '.join(escape_cell(c) for c in header) + ' |')
    lines.append('| ' + ' | '.join('---' for _ in header) + ' |')
    for row in rows[1:]:
        lines.append('| ' + ' | '.join(escape_cell(c) for c in row) + ' |')

    return '\n'.join(lines)


def _resolve_mc_alternateContent(element):
    """处理 mc:AlternateContent 元素，优先返回 mc:Choice 的内容"""
    choice = element.find(f'{MC_NS}Choice')
    if choice is not None:
        return list(choice)
    fallback = element.find(f'{MC_NS}Fallback')
    if fallback is not None:
        return list(fallback)
    return []


def _detect_columns(x_values: List[int], gap_threshold_ratio: float = 0.3) -> List[Tuple[int, int]]:
    """通过 x 坐标聚类检测多列布局"""
    if not x_values:
        return []
    if len(x_values) == 1:
        return [(x_values[0], x_values[0])]

    unique_sorted = sorted(set(x_values))
    if len(unique_sorted) == 1:
        return [(unique_sorted[0], unique_sorted[0])]

    total_range = unique_sorted[-1] - unique_sorted[0]
    if total_range == 0:
        return [(unique_sorted[0], unique_sorted[0])]

    gaps = [(unique_sorted[i + 1] - unique_sorted[i], i) for i in range(len(unique_sorted) - 1)]
    max_gap, max_gap_idx = max(gaps, key=lambda g: g[0])

    if max_gap > total_range * gap_threshold_ratio:
        left_col = unique_sorted[:max_gap_idx + 1]
        right_col = unique_sorted[max_gap_idx + 1:]
        return [(min(left_col), max(left_col)), (min(right_col), max(right_col))]

    return [(unique_sorted[0], unique_sorted[-1])]


def _is_inside_mc_fallback(element, root) -> bool:
    """
    检查元素是否位于 mc:Fallback 内部。
    通过在 root 中搜索所有 mc:Fallback 元素，检查 element 是否是其后代。
    """
    for fallback in root.iter(f'{MC_NS}Fallback'):
        for descendant in fallback.iter():
            if descendant is element:
                return True
    return False


def _collect_textboxes_with_positions(root) -> List[Dict]:
    """
    收集所有文本框及其位置信息，用于多列布局排序。

    只收集 mc:Choice 中的文本框，跳过 mc:Fallback 中的重复文本框。
    对于不在 mc:AlternateContent 中的文本框，正常收集。
    使用文本内容去重，避免 Choice/Fallback 产生的重复。
    """
    textbox_items = []
    seen_texts = set()

    # 先收集所有 mc:Fallback 下的 wsp 元素引用，用于快速判断
    fallback_wsps = set()
    for fallback in root.iter(f'{MC_NS}Fallback'):
        for wsp in fallback.iter(f'{WPS_NS}wsp'):
            fallback_wsps.add(wsp)

    for wsp in root.iter(f'{WPS_NS}wsp'):
        # 跳过 mc:Fallback 中的文本框
        if wsp in fallback_wsps:
            continue

        txbx = wsp.find(f'{WPS_NS}txbx')
        if txbx is None:
            continue
        paragraphs = []
        for para in txbx.iter(f'{W_NS}p'):
            texts = []
            for text_elem in para.iter(f'{W_NS}t'):
                if text_elem.text:
                    texts.append(text_elem.text)
            line = ''.join(texts).strip()
            if line:
                paragraphs.append(line)
        if not paragraphs:
            continue

        # 按文本内容去重
        full_text = '\n'.join(paragraphs)
        if full_text in seen_texts:
            continue
        seen_texts.add(full_text)

        x_pos, y_pos = None, None
        spPr = wsp.find(f'{WPS_NS}spPr')
        if spPr is not None:
            xfrm = spPr.find(f'{A_NS}xfrm')
            if xfrm is not None:
                off_elem = xfrm.find(f'{A_NS}off')
                if off_elem is not None:
                    x_pos = int(off_elem.get('x', '0'))
                    y_pos = int(off_elem.get('y', '0'))

        textbox_items.append({
            'paragraphs': paragraphs,
            'text': full_text,
            'x': x_pos,
            'y': y_pos,
        })
    return textbox_items


def _sort_textboxes_by_layout(textbox_items: List[Dict]) -> List[Dict]:
    """按多列布局策略排序文本框"""
    if not textbox_items:
        return []

    positioned = [tb for tb in textbox_items if tb.get('y') and tb['y'] > 0]
    unpositioned = [tb for tb in textbox_items if not tb.get('y') or tb['y'] == 0]

    columns = []
    if positioned:
        x_values = sorted(set(tb['x'] for tb in positioned if tb.get('x') is not None))
        columns = _detect_columns(x_values)

        if len(columns) > 1:
            sorted_positioned = []
            for col_x_range in columns:
                col_items = [
                    tb for tb in positioned
                    if tb.get('x') is not None and col_x_range[0] <= tb['x'] <= col_x_range[1]
                ]
                col_items.sort(key=lambda item: item['y'])
                sorted_positioned.extend(col_items)
            positioned = sorted_positioned
        else:
            positioned.sort(key=lambda item: (item['y'], item.get('x') or 0))

    if positioned and unpositioned and len(columns) > 1:
        return unpositioned + positioned
    return positioned + unpositioned


def extract_document_content(
    docx_path: str,
    image_output_dir: Optional[Path] = None,
    extract_images: bool = True,
    image_rel_prefix: str = '',
    links_mode: str = 'strip',
) -> List[Dict]:
    """
    按文档原始顺序提取所有内容元素。

    遍历 document.xml 的 body 直接子元素，按出现顺序处理：
    - w:p → 段落（可能包含文本、图片、文本框）
    - w:tbl → 表格
    - mc:AlternateContent → 解析 Choice/Fallback 后递归处理

    返回有序的内容块列表，每项包含:
      - type: 'paragraph' | 'heading' | 'table' | 'image' | 'textbox'
      - content: Markdown 格式的内容字符串
      - level: 标题层级（仅 heading 类型）
    """
    rel_map = _build_relationship_map(docx_path)

    # 配置链接与脚注还原
    _LINK_OPTS['mode'] = links_mode if links_mode in ('inline', 'strip') else 'strip'
    _LINK_OPTS['rel_map'] = rel_map
    # 脚注属于文档内容，默认提取（历史版本整份丢弃，属内容丢失）
    _LINK_OPTS['footnotes'] = _build_footnote_map(docx_path)

    extracted_images = {}
    if extract_images and image_output_dir:
        extracted_images = _extract_images_from_archive(docx_path, image_output_dir)

    with zipfile.ZipFile(docx_path, 'r') as archive:
        with archive.open('word/document.xml') as f:
            xml_content = f.read()

    root = ET.fromstring(xml_content)
    body = root.find(f'{W_NS}body')
    if body is None:
        return []

    # 收集文本框位置信息用于多列布局排序
    all_textboxes = _collect_textboxes_with_positions(root)
    sorted_textboxes = _sort_textboxes_by_layout(all_textboxes)
    textbox_texts_seen = set()

    content_blocks = []
    textboxes_emitted = False

    def _resolve_image_path(rid: str) -> Optional[str]:
        """将 rId 解析为本地图片相对路径"""
        target = rel_map.get(rid, '')
        if not target:
            return None
        filename = Path(target).name
        if filename in extracted_images:
            if image_rel_prefix:
                return f'{image_rel_prefix}/{filename}'
            return filename
        return None

    def _process_paragraph(para_elem):
        """处理单个段落元素，可能产生多个内容块"""
        nonlocal textboxes_emitted
        blocks = []

        # 检查段落中是否包含文本框
        has_textbox = any(True for _ in para_elem.iter(f'{WPS_NS}wsp'))
        if has_textbox and not textboxes_emitted and sorted_textboxes:
            textboxes_emitted = True
            for tb in sorted_textboxes:
                tb_text = tb['text']
                if tb_text not in textbox_texts_seen:
                    textbox_texts_seen.add(tb_text)
                    blocks.append({
                        'type': 'textbox',
                        'content': tb_text,
                    })

        # 检查段落中的图片
        if extract_images:
            image_rids = _find_image_rids_in_paragraph(para_elem)
            for rid in image_rids:
                image_path = _resolve_image_path(rid)
                if image_path:
                    blocks.append({
                        'type': 'image',
                        'content': f'![image]({image_path})',
                    })

        # 提取段落文本（避免递归进入文本框）
        text = _extract_paragraph_text_direct(para_elem)
        if text:
            heading_level = _get_heading_level(para_elem)
            if heading_level:
                blocks.append({
                    'type': 'heading',
                    'content': text,
                    'level': heading_level,
                })
            else:
                blocks.append({
                    'type': 'paragraph',
                    'content': text,
                })

        return blocks

    # 遍历 body 的直接子元素（脚注区在遍历结束后追加）
    for child in body:
        tag = child.tag

        if tag == f'{W_NS}p':
            blocks = _process_paragraph(child)
            content_blocks.extend(blocks)

        elif tag == f'{W_NS}tbl':
            table_md = _table_element_to_markdown(child)
            if table_md:
                content_blocks.append({
                    'type': 'table',
                    'content': table_md,
                })

        elif tag == f'{MC_NS}AlternateContent':
            resolved_children = _resolve_mc_alternateContent(child)
            for resolved_child in resolved_children:
                resolved_tag = resolved_child.tag
                if resolved_tag == f'{W_NS}p':
                    blocks = _process_paragraph(resolved_child)
                    content_blocks.extend(blocks)
                elif resolved_tag == f'{W_NS}tbl':
                    table_md = _table_element_to_markdown(resolved_child)
                    if table_md:
                        content_blocks.append({
                            'type': 'table',
                            'content': table_md,
                        })

        elif tag == f'{W_NS}sdt':
            # 结构化文档标签（如目录），提取内部段落
            for para in child.iter(f'{W_NS}p'):
                blocks = _process_paragraph(para)
                content_blocks.extend(blocks)

    # 如果文本框从未被触发输出，追加到末尾
    if not textboxes_emitted and sorted_textboxes:
        for tb in sorted_textboxes:
            tb_text = tb['text']
            if tb_text not in textbox_texts_seen:
                textbox_texts_seen.add(tb_text)
                content_blocks.append({
                    'type': 'textbox',
                    'content': tb_text,
                })

    _append_footnote_block(content_blocks)

    return content_blocks


def _append_footnote_block(content_blocks: List[Dict]) -> None:
    """把 footnotes.xml 的内容作为脚注区追加到内容块末尾"""
    footnotes = _LINK_OPTS.get('footnotes') or {}
    if not footnotes:
        return

    def _key(fid):
        try:
            return (0, int(fid))
        except ValueError:
            return (1, 0)

    # 用分隔线而非 markdown 标题，避免改变文档的标题层级结构
    lines = ['---', '脚注：']
    for fid in sorted(footnotes.keys(), key=_key):
        lines.append(f'[^{fid}]: {footnotes[fid]}')
    content_blocks.append({'type': 'footnote', 'content': '\n'.join(lines)})


def content_blocks_to_markdown(blocks: List[Dict], doc_name: str = '') -> str:
    """将内容块列表转为 Markdown 字符串"""
    lines = []
    if doc_name:
        lines.append(f'# {doc_name}')
        lines.append('')

    prev_type = None
    for block in blocks:
        block_type = block['type']
        content = block['content']

        if block_type == 'heading':
            level = block.get('level', 2)
            prefix = '#' * min(level + 1, 6)
            if prev_type and prev_type != 'heading':
                lines.append('')
            lines.append(f'{prefix} {content}')
            lines.append('')

        elif block_type == 'paragraph':
            lines.append(content)
            lines.append('')

        elif block_type == 'textbox':
            lines.append(content)
            lines.append('')

        elif block_type == 'table':
            if prev_type and prev_type != 'heading':
                lines.append('')
            lines.append(content)
            lines.append('')

        elif block_type == 'image':
            lines.append(content)
            lines.append('')

        elif block_type == 'footnote':
            lines.append('')
            lines.append(content)
            lines.append('')

        prev_type = block_type

    return '\n'.join(lines).strip() + '\n'


def content_blocks_to_json(blocks: List[Dict], doc_name: str = '') -> str:
    """将内容块列表转为 JSON 字符串"""
    result = {
        'document': doc_name,
        'blocks': blocks,
        'stats': {
            'total': len(blocks),
            'paragraphs': sum(1 for b in blocks if b['type'] == 'paragraph'),
            'headings': sum(1 for b in blocks if b['type'] == 'heading'),
            'tables': sum(1 for b in blocks if b['type'] == 'table'),
            'images': sum(1 for b in blocks if b['type'] == 'image'),
            'textboxes': sum(1 for b in blocks if b['type'] == 'textbox'),
            'footnotes': sum(1 for b in blocks if b['type'] == 'footnote'),
        }
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description='统一的 Word 文档内容提取工具（文本+表格+图片，位置还原）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    # 提取全部内容为 Markdown（含图片和表格）
    python extract_text.py document.docx -o output.md

    # 提取为 JSON
    python extract_text.py document.docx -o output.json --format json

    # 不提取图片
    python extract_text.py document.docx -o output.md --no-images

    # 指定图片输出目录
    python extract_text.py document.docx -o output.md --image-dir output/my-images
        """
    )

    parser.add_argument('input', help='输入的 Word 文档路径')
    parser.add_argument('-o', '--output', required=True, help='输出文件路径或目录')
    parser.add_argument('--format', choices=['markdown', 'json'], default='markdown',
                        help='输出格式 (默认: markdown)')
    parser.add_argument('--links', choices=['inline', 'strip'], default='strip',
                        help='超链接 URL 处理: strip=只保留链接文字（默认，与历史行为一致）, '
                             'inline=输出 [文字](URL)。脚注始终提取，不受此开关影响')
    parser.add_argument('--no-images', action='store_true',
                        help='不提取图片')
    parser.add_argument('--image-dir', default=None,
                        help='图片输出目录（默认: 与输出文件同级的 <basename>-images/）')

    args = parser.parse_args()

    if not Path(args.input).exists():
        print(f"错误: 输入文件 '{args.input}' 不存在", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output)
    if output_path.is_dir():
        doc_name = Path(args.input).stem
        ext = '.json' if args.format == 'json' else '.md'
        output_path = output_path / f"{doc_name}{ext}"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc_name = Path(args.input).stem

    # 确定图片输出目录
    extract_images_flag = not args.no_images
    image_output_dir = None
    image_rel_prefix = ''
    if extract_images_flag:
        if args.image_dir:
            image_output_dir = Path(args.image_dir)
        else:
            image_output_dir = output_path.parent / f'{output_path.stem}-images'
        image_rel_prefix = image_output_dir.name

    print(f"正在提取内容: {args.input}")

    blocks = extract_document_content(
        docx_path=args.input,
        image_output_dir=image_output_dir,
        extract_images=extract_images_flag,
        image_rel_prefix=image_rel_prefix,
        links_mode=args.links,
    )

    stats = {
        'paragraphs': sum(1 for b in blocks if b['type'] == 'paragraph'),
        'headings': sum(1 for b in blocks if b['type'] == 'heading'),
        'tables': sum(1 for b in blocks if b['type'] == 'table'),
        'images': sum(1 for b in blocks if b['type'] == 'image'),
        'textboxes': sum(1 for b in blocks if b['type'] == 'textbox'),
    }

    if args.format == 'json':
        content = content_blocks_to_json(blocks, doc_name)
    else:
        content = content_blocks_to_markdown(blocks, doc_name)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"\n✓ 内容提取完成")
    print(f"  输出文件: {output_path}")
    print(f"  段落: {stats['paragraphs']}, 标题: {stats['headings']}, "
          f"表格: {stats['tables']}, 图片: {stats['images']}, 文本框: {stats['textboxes']}")
    if _LINK_OPTS.get('footnotes'):
        print(f"  脚注: {len(_LINK_OPTS['footnotes'])} 条（已还原为 [^n] 标记与文末脚注区）")
    if image_output_dir and stats['images'] > 0:
        print(f"  图片目录: {image_output_dir}")


if __name__ == '__main__':
    main()