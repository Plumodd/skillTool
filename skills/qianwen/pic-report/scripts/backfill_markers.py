#!/usr/bin/env python3
"""
标记回填脚本：把报告正文中的溯源标记与图片标记替换为真实链接。

行为：
1. 解析 cited_urls.md（每行格式 `@@REF_<id>@@.[标题](url)\t站点名`，
   原始顺序已按引用次数倒序），得到 id → (url, 站点名) 映射
2. 解析 addition_info（JSON：sub_agent_result[].imgs[]，
   元素 `{"id": "@@IMG_<id>@@", "title": ..., "url": ...}`），得到 id → url 映射
3. **相邻溯源折叠**：正文中同一位置堆叠的多个溯源标记
   （如 `@@REF_1@@@@REF_2@@`、`@@REF_1@@ @@REF_2@@`）只保留一个
   （优先保留其中第一个可解析的 id）
4. **回填溯源标记**：把正文中的 `@@REF_<id>@@` 替换为 `[站点名](url)`；
   cited_urls.md 中不存在的 id 标记直接删除（宁缺勿滥）
5. **回填图片标记**：把正文中的 `@@IMG_<id>@@` 替换为 `![图片标题](url)`
   （标题取自 addition_info 中该图的 title，缺失时回退 `图片<id>`）；
   addition_info 中不存在的 id 标记直接删除；同一 id 出现多次时只保留
   首次出现（图片全文唯一），其余删除
6. 原地写回报告文件

幂等：替换后正文中不再有标记，重复执行不会改动文件；
cited_urls.md / addition_info 缺失时对应类型标记按"未知 id"删除处理。

用法：
    python3 backfill_markers.py <报告md路径> <cited_urls.md路径> <addition_info路径>

示例：
    python3 backfill_markers.py ./output/报告.md ./output/cited_urls.md ./output/addition_info
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

# cited_urls.md 行格式：@@REF_<id>@@.[标题](url)\t站点名
# 标题可能含方括号，url 不含空白和右括号；站点名以 TAB 分隔（缺失时回退 hostname）
LINE_RE = re.compile(
    r"^@@REF_(?P<id>\d+)@@\.\[(?P<title>.+)\]\((?P<url>[^\s)]+)\)(?:\t(?P<site>.*))?\s*$"
)

# 报告正文中的标记（与 script.py 的 REF_MARKER_TEMPLATE / 图片 id 归一化对应）
REF_MARKER_RE = re.compile(r"@@REF_(\d+)@@")
IMG_MARKER_RE = re.compile(r"@@IMG_(\d+)@@")


def parse_cited_urls(path: str) -> dict:
    """解析 cited_urls.md，返回 {id: (url, 站点名)}。文件不存在时返回空映射。"""
    mapping = {}
    if not os.path.isfile(path):
        print(f"  ⚠ cited_urls.md 不存在，正文溯源标记将全部删除: {path}", file=sys.stderr)
        return mapping
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            m = LINE_RE.match(line)
            if not m:
                print(f"  ⚠ 跳过无法解析的行: {line[:80]}", file=sys.stderr)
                continue
            url = m.group("url").strip()
            site = (m.group("site") or "").strip()
            if not site:
                site = urlparse(url).hostname or url  # 站点名缺失时回退 hostname
            if not url:
                continue
            mapping[int(m.group("id"))] = (url, site)
    return mapping


def parse_addition_info(path: str) -> dict:
    """解析 addition_info，返回 {id: (title, url)}。

    结构：[ {"sub_agent_result": [ {"imgs": [ {"id": "@@IMG_<n>@@", "title": ..., "url": ...} ]} ]} ]
    id 兼容 `@@IMG_<n>@@` / `IMG<n>` / 纯数字三种历史形态；title 缺失时回退 `图片<id>`。
    文件不存在或解析失败时返回空映射（正文图片标记将全部删除）。
    """
    mapping = {}
    if not os.path.isfile(path):
        print(f"  ⚠ addition_info 不存在，正文图片标记将全部删除: {path}", file=sys.stderr)
        return mapping
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"  ⚠ addition_info 非合法 JSON，正文图片标记将全部删除: {e}", file=sys.stderr)
        return mapping

    if not isinstance(data, list):
        return mapping
    for item in data:
        if not isinstance(item, dict):
            continue
        for sub in item.get("sub_agent_result", []) or []:
            if not isinstance(sub, dict):
                continue
            for img in sub.get("imgs", []) or []:
                if not isinstance(img, dict):
                    continue
                url = img.get("url") or ""
                m = re.search(r"(\d+)", str(img.get("id", "")))
                if m and url:
                    img_id = int(m.group(1))
                    title = str(img.get("title") or "").strip() or f"图片{img_id}"
                    mapping[img_id] = (title, url)
    return mapping


def collapse_adjacent_refs(content: str, refid_to_entry: dict) -> tuple:
    """同一位置堆叠的多个溯源标记只保留一个。

    匹配相邻（允许空格/Tab 分隔、不跨行）的 2+ 个 @@REF_<id>@@，
    整组折叠为其中**第一个可解析的 id**（都不可解析时保留第一个，
    交由回填阶段按未知标记删除）。返回 (新文本, 折叠掉的标记数)。
    """
    stats = {"collapsed": 0}

    def repl(m):
        ids = [int(x) for x in REF_MARKER_RE.findall(m.group(0))]
        keep = next((i for i in ids if i in refid_to_entry), ids[0])
        stats["collapsed"] += len(ids) - 1
        return f"@@REF_{keep}@@"

    run_re = re.compile(r"@@REF_\d+@@(?:[ \t]*@@REF_\d+@@)+")
    new_content = run_re.sub(repl, content)
    return new_content, stats["collapsed"]


def backfill_refs(content: str, refid_to_entry: dict) -> tuple:
    """把正文中的 @@REF_<id>@@ 回填为 [站点名](url)。

    返回 (新文本, 回填条数, 删除的未知标记数)。
    cited_urls.md 中不存在的 id：删除标记（宁缺勿滥）。
    """
    stats = {"filled": 0, "dropped": 0}

    def repl(m):
        entry = refid_to_entry.get(int(m.group(1)))
        if entry is None:
            stats["dropped"] += 1
            return ""
        url, site = entry
        stats["filled"] += 1
        return f"[{site}]({url})"

    new_content = REF_MARKER_RE.sub(repl, content)
    return new_content, stats["filled"], stats["dropped"]


def backfill_imgs(content: str, imgid_to_entry: dict) -> tuple:
    """把正文中的 @@IMG_<id>@@ 回填为 ![图片标题](url)。

    返回 (新文本, 回填条数, 删除的未知标记数, 删除的重复标记数)。
    - addition_info 中不存在的 id：删除标记
    - 同一 id 出现多次：只回填首次出现（图片全文唯一），其余删除
    """
    stats = {"filled": 0, "dropped": 0, "dup": 0}
    used = set()

    def repl(m):
        img_id = int(m.group(1))
        entry = imgid_to_entry.get(img_id)
        if entry is None:
            stats["dropped"] += 1
            return ""
        if img_id in used:
            stats["dup"] += 1
            return ""
        used.add(img_id)
        stats["filled"] += 1
        title, url = entry
        return f"![{title}]({url})"

    new_content = IMG_MARKER_RE.sub(repl, content)
    return new_content, stats["filled"], stats["dropped"], stats["dup"]


def main() -> None:
    if len(sys.argv) < 4:
        print(f"用法: python3 {sys.argv[0]} <报告md路径> <cited_urls.md路径> <addition_info路径>")
        print(f"示例: python3 {sys.argv[0]} ./output/报告.md ./output/cited_urls.md ./output/addition_info")
        sys.exit(1)

    report_path = sys.argv[1]
    cited_path = sys.argv[2]
    addition_path = sys.argv[3]

    if not os.path.isfile(report_path):
        print(f"错误: 报告文件不存在 - {report_path}", file=sys.stderr)
        sys.exit(1)

    refid_to_entry = parse_cited_urls(cited_path)
    imgid_to_entry = parse_addition_info(addition_path)
    print(f"✓ 加载映射: 溯源 {len(refid_to_entry)} 条，图片 {len(imgid_to_entry)} 条", file=sys.stderr)

    with open(report_path, "r", encoding="utf-8") as f:
        content = f.read()

    # ① 相邻溯源折叠：同一位置堆叠的多个 @@REF_<id>@@ 只保留一个
    content, ref_collapsed = collapse_adjacent_refs(content, refid_to_entry)
    if ref_collapsed > 0:
        print(f"✓ 相邻溯源折叠: 删除 {ref_collapsed} 个同位置堆叠的溯源标记", file=sys.stderr)

    # ② 溯源回填：@@REF_<id>@@ → [站点名](url)
    content, ref_filled, ref_dropped = backfill_refs(content, refid_to_entry)
    print(f"✓ 溯源标记回填: {ref_filled} 个", file=sys.stderr)
    if ref_dropped > 0:
        print(f"  ⚠ 删除 {ref_dropped} 个无法解析的溯源标记（id 不在 cited_urls.md 中）", file=sys.stderr)

    # ③ 图片回填：@@IMG_<id>@@ → ![图片标题](url)
    content, img_filled, img_dropped, img_dup = backfill_imgs(content, imgid_to_entry)
    print(f"✓ 图片标记回填: {img_filled} 个", file=sys.stderr)
    if img_dropped > 0:
        print(f"  ⚠ 删除 {img_dropped} 个无法解析的图片标记（id 不在 addition_info 中）", file=sys.stderr)
    if img_dup > 0:
        print(f"  ⚠ 删除 {img_dup} 个重复的图片标记（同一图片全文只保留首次出现）", file=sys.stderr)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✓ 输出文件: {report_path}", file=sys.stderr)


if __name__ == "__main__":
    main()

