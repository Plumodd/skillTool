#!/usr/bin/env python3
"""
核心参考文献处理脚本：回填溯源标记 + 追加 `## 核心参考文献` 章节。

行为：
1. 解析 cited_urls.md（每行格式 `@@REF_<id>@@.[标题](url)\t站点名`，
   原始顺序已按引用次数倒序）
2. 按 URL 去重（保留首次出现）
3. **回填溯源标记**：把报告正文中的 `@@REF_<id>@@` 替换为 `[站点名](url)`；
   cited_urls.md 中不存在的 id 标记直接删除（宁缺勿滥）
4. 分组排序：权威站点链接在前，其余在后；组内均保持 cited_urls.md 原有顺序，
   截断到最多 MAX_REFS（默认 60）条
5. **引用一致性替换**：正文实际引用的 URL 若未进入参考文献列表，
   从列表尾部（跳过本身被引用的条目）自后向前替换，保证"正文引用的
   URL 必在核心参考文献中"
6. 追加章节到报告末尾，格式（单行内联排版，与参考报告样式一致）：

   ## 核心参考文献

   [标题1](url1) · [标题2](url2) · [标题3](url3)

   （Markdown 中标题按显示宽度截断、超长以 "…" 结尾；条目间以 " · " 分隔；
   不展示"共 N 条来源"等条数统计信息。Word 转换时由 docx 技能依据
   cited_urls.md 还原完整标题展示）

幂等：报告中已存在 `## 核心参考文献` 章节时，先删除旧章节再追加；已回填过的
链接会被识别为"正文引用"参与一致性检查，可安全重复执行。
cited_urls.md 不存在或无有效 URL 时不修改报告、正常退出。

用法：
    python3 append_refs.py <报告md路径> <cited_urls.md路径> [最大条数]

示例：
    python3 append_refs.py ./output/报告.md ./output/cited_urls.md
    python3 append_refs.py ./output/报告.md ./output/cited_urls.md 50
"""
import os
import re
import sys
import unicodedata
from collections import namedtuple
from urllib.parse import urlparse

MAX_REFS = 60

# 参考文献条目标题在 Markdown 中的显示宽度上限（东亚宽字符按 2 计、其余按 1 计）。
# 超过则截断并追加 "…"，保证单行内联排版紧凑。
# 注意：仅 Markdown 展示层截断；Word 转换时会依据 cited_urls.md 还原完整标题。
MAX_TITLE_WIDTH = 32


def display_width(text: str) -> int:
    """按东亚显示宽度计字符串长度：全角/宽字符算 2，其余算 1。"""
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
    return width


def truncate_title(title: str, max_width: int = MAX_TITLE_WIDTH) -> str:
    """按显示宽度截断标题，超出部分用单个 "…" 结尾（仅用于 Markdown 展示）。"""
    title = title.strip().replace("\n", " ")
    if display_width(title) <= max_width:
        return title
    budget = max_width - 1  # 预留 "…" 的 1 个显示宽度
    width = 0
    kept = []
    for ch in title:
        w = 2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
        if width + w > budget:
            break
        kept.append(ch)
        width += w
    return "".join(kept).rstrip() + "…"

def sanitize_url(url: str) -> str:
    """对URL中的Markdown/LaTeX敏感字符做百分号编码，避免渲染器解析异常。

    只编码已知会破坏 Markdown 链接语法或触发 LaTeX 数学公式解析的字符：
    - ``$``：支持 KaTeX/MathJax 的渲染器会把 ``$...$`` 当作行内公式，
      含 ``$`` 的 URL 会被截断，需编码为 %24；
    - 空格 / ``<`` / ``>``：在部分渲染器中会提前闭合或破坏链接语法。
    不改动其余合法 URL 字符，不影响浏览器和 Word 超链接解析。
    """
    return url.replace("$", "%24").replace(" ", "%20") \
              .replace("<", "%3C").replace(">", "%3E")


def sanitize_title(title: str) -> str:
    """转义链接标题中的方括号，防止提前关闭 ``[title](url)`` 语法。

    半角括号 ``()`` 在标题内合法（CommonMark 规范允许），不需要转义；
    但方括号 ``[]`` 会与链接语法冲突，需加反斜杠转义。
    """
    return title.replace("[", "\\[").replace("]", "\\]")


# ─────────────────────────────────────────────────────────────
# 权威站点判定
#
# 两级匹配，全部基于 URL 的 hostname，纯标准库、不依赖 tldextract：
#   1. AUTH_SUFFIXES —— 公共后缀级：host 以该后缀结尾即权威
#      （政府 / 教育 / 学术机构 / 军事 / 国际组织专用后缀）
#   2. AUTH_DOMAINS  —— 注册域级：host 等于该域或是其子域即权威
#      （学术出版、国际组织、标准组织、开源基金会、官方媒体）
# ─────────────────────────────────────────────────────────────

AUTH_SUFFIXES = (
    # 政府
    ".gov",        # 美国政府（含 nih.gov / nasa.gov / cdc.gov 及各州政府）
    ".gov.cn",     # 中国政府（含 miit.gov.cn / stats.gov.cn / court.gov.cn）
    ".gov.uk", ".gov.au", ".gov.sg", ".gov.hk",
    ".go.jp", ".go.kr", ".gouv.fr",
    # 教育 / 学术机构
    ".edu",        # 美国高校
    ".edu.cn",     # 中国高校
    ".edu.hk", ".edu.tw", ".edu.sg", ".edu.au",
    ".ac.cn",      # 中科院等科研院所
    ".ac.uk", ".ac.jp", ".ac.kr",
    # 军事 / 国际组织专用后缀
    ".mil",
    ".int",        # who.int / itu.int / esa.int
)

AUTH_DOMAINS = frozenset({
    # ── 学术出版 / 论文库 ──
    "arxiv.org", "biorxiv.org", "medrxiv.org", "ssrn.com",
    "doi.org", "orcid.org",
    "nature.com", "science.org", "sciencedirect.com", "springer.com",
    "wiley.com", "ieee.org", "acm.org", "jstor.org", "mdpi.com",
    "tandfonline.com", "elsevier.com", "researchgate.net",
    "semanticscholar.org",
    "cnki.net", "wanfangdata.com.cn", "cqvip.com",
    # ── 国际组织 ──
    "un.org", "worldbank.org", "imf.org", "oecd.org", "wto.org",
    "europa.eu", "weforum.org",
    # ── 标准组织 ──
    "w3.org", "ietf.org", "rfc-editor.org", "iso.org", "iec.ch",
    "ecma-international.org",
    # ── 开源平台 / 基金会 / 官方技术站 ──
    "github.com", "gitlab.com", "gitee.com", "sourceforge.net",
    "apache.org", "gnu.org", "kernel.org", "mozilla.org",
    "linuxfoundation.org", "cncf.io", "opensource.org",
    "python.org", "nodejs.org", "golang.org", "rust-lang.org",
    "openjdk.org", "pypi.org", "npmjs.com",
    "kubernetes.io", "docker.com", "readthedocs.io",
    # ── 百科 / 权威参考 ──
    "wikipedia.org",
    # ── 中国官方媒体 ──
    "people.com.cn", "xinhuanet.com", "cctv.com", "chinadaily.com.cn",
})


def is_authoritative(url: str) -> bool:
    """判断 URL 是否属于权威站点（后缀级或注册域级命中任一即是）。"""
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not host:
        return False
    if host.endswith(AUTH_SUFFIXES):
        return True
    for domain in AUTH_DOMAINS:
        if host == domain or host.endswith("." + domain):
            return True
    return False


def is_redirect_url(url: str) -> bool:
    """判断 URL 是否为搜索后端的重定向代理链接（不可直接访问）。

    搜索后端有时返回形如 ``/goto?url=<base64>`` 的代理跳转地址，
    这类地址离开搜索系统上下文后无法访问，不应出现在报告引用中。
    """
    return url.startswith("/goto?") or "/goto?url=" in url


# cited_urls.md 行格式：@@REF_<id>@@.[标题](url)\t站点名
# 标题可能含方括号，url 不含空白和右括号；站点名以 TAB 分隔（缺失时回退 hostname）
LINE_RE = re.compile(
    r"^@@REF_(?P<id>\d+)@@\.\[(?P<title>.+)\]\((?P<url>[^\s)]+)\)(?:\t(?P<site>.*))?\s*$"
)

# 报告正文中的溯源标记（与 replace_refs.py 的 REF_MARKER_TEMPLATE 对应）
MARKER_RE = re.compile(r"@@REF_(\d+)@@")

Entry = namedtuple("Entry", ["refid", "title", "url", "site"])


def parse_cited_urls(path: str) -> list:
    """解析 cited_urls.md，返回 [Entry]，按 url 去重、保持原有顺序。

    重定向链接（``/goto?url=...``）在此处直接过滤，不进入后续回填与
    参考文献列表——这类代理地址离开搜索系统上下文后无法访问。
    """
    entries = []
    seen = set()
    skipped_redirect = 0
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            m = LINE_RE.match(line)
            if not m:
                print(f"  ⚠ 跳过无法解析的行: {line[:80]}", file=sys.stderr)
                continue
            title, url = m.group("title").strip(), m.group("url").strip()
            site = (m.group("site") or "").strip()
            if not site:
                site = urlparse(url).hostname or url  # 站点名缺失时回退 hostname
            if not title or not url or url in seen:
                continue
            if is_redirect_url(url):
                skipped_redirect += 1
                continue
            seen.add(url)
            entries.append(Entry(int(m.group("id")), title, url, site))
    if skipped_redirect > 0:
        print(f"✓ 过滤重定向链接: {skipped_redirect} 条（/goto?url=... 不可直接访问，已跳过）", file=sys.stderr)
    return entries


def backfill_markers(content: str, refid_to_entry: dict) -> tuple:
    """把正文中的 @@REF_<id>@@ 回填为 [站点名](url)。

    返回 (新文本, 回填的 url 集合, 回填条数, 删除的未知标记数)。
    cited_urls.md 中不存在的 id：删除标记（宁缺勿滥），计入 dropped。
    重定向链接（``/goto?url=...``）：保留站点名纯文本但不生成链接，
    计入 redirect（因不可直接访问，不应出现在报告中）。
    """
    cited_urls = set()
    stats = {"filled": 0, "dropped": 0, "redirect": 0}

    def repl(m):
        entry = refid_to_entry.get(int(m.group(1)))
        if entry is None:
            stats["dropped"] += 1
            return ""
        if is_redirect_url(entry.url):
            stats["redirect"] += 1
            return sanitize_title(entry.site)  # 保留站点名，去掉链接
        cited_urls.add(entry.url)
        stats["filled"] += 1
        return f"[{sanitize_title(entry.site)}]({sanitize_url(entry.url)})"

    new_content = MARKER_RE.sub(repl, content)
    if stats["redirect"] > 0:
        print(f"✓ 重定向链接降级: {stats['redirect']} 个标记保留站点名纯文本（不生成链接）", file=sys.stderr)
    return new_content, cited_urls, stats["filled"], stats["dropped"]


def collect_backfilled_urls(content: str, entries: list) -> set:
    """收集正文中已存在的引用 url（重跑场景：标记上次已被回填成链接）。"""
    return {e.url for e in entries
            if f"({e.url})" in content or f"({sanitize_url(e.url)})" in content}


def select_refs(entries: list, max_refs: int) -> list:
    """权威链接在前、其余在后（组内保持原有顺序），合计截断到 max_refs。"""
    authoritative = [e for e in entries if is_authoritative(e.url)]
    others = [e for e in entries if not is_authoritative(e.url)]
    return (authoritative + others)[:max_refs]


def ensure_cited_included(refs: list, entries: list, cited_urls: set) -> tuple:
    """引用一致性替换：正文引用的 url 必须出现在参考文献列表中。

    缺失的引用条目（按 cited_urls.md 原有顺序）从列表**尾部向前**顶替，
    只顶替本身未被正文引用的条目，避免挤出其他被引用项。
    返回 (新列表, 替换条数, 容纳不下的条数)。
    """
    selected_urls = {e.url for e in refs}
    missing = [e for e in entries if e.url in cited_urls and e.url not in selected_urls]
    if not missing:
        return refs, 0, 0

    refs = list(refs)
    # 从尾部向前找可顶替的槽位（未被正文引用的条目）
    slots = [i for i in range(len(refs) - 1, -1, -1) if refs[i].url not in cited_urls]
    replaceable = slots[: len(missing)]
    replaceable.reverse()  # 按位置升序填入，missing 靠前的排在靠前的槽位
    for idx, entry in zip(replaceable, missing):
        refs[idx] = entry
    overflow = len(missing) - len(replaceable)
    return refs, len(replaceable), max(overflow, 0)


SECTION_HEADER = "## 核心参考文献"


def strip_existing_section(content: str) -> str:
    """删除已存在的核心参考文献章节（该章节约定必须位于文末），保证幂等。"""
    idx = content.find(SECTION_HEADER)
    if idx == -1:
        return content
    return content[:idx].rstrip() + "\n"


def build_section(refs: list) -> str:
    """生成单行内联排版：`[标题](url)` 之间以 " · " 分隔，不展示条数统计。

    Markdown 中标题按显示宽度截断；url 保持完整（经 sanitize_url 清洗），
    Word 转换时据 cited_urls.md 还原完整标题展示。
    """
    items = [
        f"[{sanitize_title(truncate_title(e.title))}]({sanitize_url(e.url)})"
        for e in refs
    ]
    return f"\n\n{SECTION_HEADER}\n\n" + " · ".join(items) + "\n"


def main() -> None:
    if len(sys.argv) < 3:
        print(f"用法: python3 {sys.argv[0]} <报告md路径> <cited_urls.md路径> [最大条数]")
        print(f"示例: python3 {sys.argv[0]} ./output/报告.md ./output/cited_urls.md")
        sys.exit(1)

    report_path = sys.argv[1]
    cited_path = sys.argv[2]
    max_refs = int(sys.argv[3]) if len(sys.argv) > 3 else MAX_REFS

    if not os.path.isfile(report_path):
        print(f"错误: 报告文件不存在 - {report_path}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(cited_path):
        print(f"cited_urls.md 不存在，跳过参考文献章节: {cited_path}", file=sys.stderr)
        sys.exit(0)

    entries = parse_cited_urls(cited_path)
    if not entries:
        print("cited_urls.md 中无有效 URL，不生成参考文献章节", file=sys.stderr)
        sys.exit(0)

    with open(report_path, "r", encoding="utf-8") as f:
        content = f.read()
    # 先剥掉旧参考文献章节（幂等），后续检查只针对正文
    body = strip_existing_section(content)

    # ① 回填：正文中 @@REF_<id>@@ → [站点名](url)
    refid_to_entry = {e.refid: e for e in entries}
    body, cited_urls, filled, dropped = backfill_markers(body, refid_to_entry)
    # 重跑场景：上次已回填成链接的引用也计入"正文引用"
    cited_urls |= collect_backfilled_urls(body, entries)
    print(f"✓ 溯源标记回填: {filled} 个", file=sys.stderr)
    if dropped > 0:
        print(f"  ⚠ 删除 {dropped} 个无法解析的标记（id 不在 cited_urls.md 中）", file=sys.stderr)

    # ② 选参考文献（权威优先），再做引用一致性替换
    refs = select_refs(entries, max_refs)
    refs, swapped, overflow = ensure_cited_included(refs, entries, cited_urls)
    if swapped > 0:
        print(f"✓ 引用一致性替换: 尾部 {swapped} 条未被引用的条目已替换为正文引用的 URL", file=sys.stderr)
    if overflow > 0:
        print(f"  ⚠ 有 {overflow} 个正文引用的 URL 因名额不足未进入参考文献", file=sys.stderr)

    # ③ 写回：正文（已回填）+ 参考文献章节
    auth_count = sum(1 for e in refs if is_authoritative(e.url))
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(body.rstrip() + build_section(refs))

    print(
        f"✓ 已追加核心参考文献: {len(refs)} 条（权威 {auth_count} / 其他 {len(refs) - auth_count}）",
        file=sys.stderr,
    )
    print(f"✓ 输出文件: {report_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
