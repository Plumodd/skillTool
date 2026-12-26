"""阶段 A 收尾打包：校验搜索资料 + 生成可直读纯文本 + 输出运行元数据。

用法:
    python3 stage_a.py <输出目录>

读取 <输出目录>/main_agent_context（引用清洗后的 JSON），产出:
  - <输出目录>/source_text.md   资料纯文本（供 Read 直读，替代整体读 JSON）
  - <输出目录>/run_meta.json    运行元数据（有效 REF id 清单、统计信息）

stdout 输出统计摘要与有效 REF id 清单，并内联写作规范与资料：
  - general：outline-rules.md + writing-spec.md
  - industry：行业框架第二、三部分
  规范加资料不超过 INLINE_BUDGET 字时一并打印 source_text.md；
  超过则只打印规范，并提示用 Read 分块读取资料。
写作阶段硬性约束：正文溯源标记只允许使用清单内的 id，清单外一律不写。
"""
import json
import os
import re
import sys

REF_RE = re.compile(r"@@REF_(\d+)@@")
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(SKILL_DIR, "references")
# 规范加资料的打印上限。千问 Bash 输出约 6 万字截断，留出统计与清单的余量。
INLINE_BUDGET = 50000


def _read_text(path: str) -> str:
    if not os.path.isfile(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _load_mode(out_dir: str) -> str:
    path = os.path.join(out_dir, "mode.txt")
    if os.path.exists(path):
        mode = _read_text(path).strip()
        if mode in ("general", "industry"):
            return mode
    return "general"


def _spec_sections(mode: str):
    if mode == "industry":
        raw = _read_text(os.path.join(REF_DIR, "query-design.md"))
        start = raw.find("## 二、")
        end = raw.find("## 四、")
        if start >= 0 and end > start:
            body = raw[start:end].strip() + "\n"
        else:
            body = raw
        return [("query-design.md（行业研究框架部分）", body)]
    return [
        ("report-and-citations.md", _read_text(os.path.join(REF_DIR, "report-and-citations.md"))),
    ]


def _print_specs_and_source(mode: str, source_text: str, src_path: str) -> None:
    sections = _spec_sections(mode)
    spec_chars = sum(len(body) for _, body in sections)
    blocks = [f"=====规范: {name}=====\n{body.rstrip()}\n" for name, body in sections]
    print("=====写作规范与资料=====")
    if spec_chars + len(source_text) <= INLINE_BUDGET:
        print("规范和资料已在下面给出，不要再 Read 这些文件。下一轮直接写大纲和正文（按写作模式判断单批写完或两批写）。")
        print("".join(blocks), end="")
        print("=====资料: source_text.md=====")
        print(source_text.rstrip())
        print("=====资料结束=====")
        return
    print("规范已在下面给出，不要再 Read 规范文件。")
    print("".join(blocks), end="")
    print(f"资料共 {len(source_text)} 字，请用 Read 分块读取 source_text.md")
    print(f"路径: {src_path}")


def main() -> None:
    if len(sys.argv) < 2:
        print(f"用法: python3 {sys.argv[0]} <输出目录>", file=sys.stderr)
        sys.exit(1)
    out_dir = os.path.abspath(sys.argv[1])
    ctx_path = os.path.join(out_dir, "main_agent_context")
    if not os.path.exists(ctx_path):
        print(f"FAIL: 未找到 {ctx_path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(ctx_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"FAIL: main_agent_context 不是有效 JSON: {e}", file=sys.stderr)
        sys.exit(1)

    if not isinstance(data, list) or not data:
        print("FAIL: main_agent_context 结构异常（应为非空列表）", file=sys.stderr)
        sys.exit(1)

    parts = []
    full_text_chars = 0
    for i, item in enumerate(data):
        if isinstance(item, dict):
            role = item.get("role", "?")
            content = item.get("content", "")
        else:
            role = "?"
            content = item
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        parts.append(f"=====ITEM {i} [{role}]=====\n{content}")
        full_text_chars += len(content)

    source_text = "\n\n".join(parts)
    src_path = os.path.join(out_dir, "source_text.md")
    with open(src_path, "w", encoding="utf-8") as f:
        f.write(source_text)

    ids = sorted({int(m) for m in REF_RE.findall(source_text)})
    ref_marks = len(REF_RE.findall(source_text))

    cited_path = os.path.join(out_dir, "cited_urls.md")
    cited_count = 0
    if os.path.exists(cited_path):
        with open(cited_path, "r", encoding="utf-8") as f:
            cited_count = sum(1 for line in f if line.strip())

    meta = {
        "source_text_path": src_path,
        "items": len(data),
        "total_chars": full_text_chars,
        "ref_marks": ref_marks,
        "valid_refs": ids,
        "cited_url_count": cited_count,
    }
    with open(os.path.join(out_dir, "run_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print("资料校验通过")
    print(f"条目数={len(data)} 总字符={full_text_chars} 溯源标记={ref_marks} 来源链接={cited_count}")
    print(f"纯文本资料: {src_path}")
    print("有效REF id清单(写作时仅允许使用以下标记,清单外一律不写):")
    print(",".join(str(i) for i in ids))
    _print_specs_and_source(_load_mode(out_dir), source_text, src_path)


if __name__ == "__main__":
    main()
