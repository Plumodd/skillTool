#!/usr/bin/env python3
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

import build


class ConversionError(ValueError):
    def __init__(self, message, report=None):
        super().__init__(message)
        self.report = report


def frontmatter_end(lines):
    if not lines or not lines[0].startswith("---") or lines[0].strip() != "---":
        return 0
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return index + 1
    return 0


def unbold(text):
    text = text.strip()
    return text[2:-2] if text.startswith("**") and text.endswith("**") else text


def move_captions(lines):
    result = []
    moved = 0
    in_code = False
    depth = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code:
            if re.fullmatch(r":::+\s*", line):
                depth = max(0, depth - 1)
            elif re.match(r"^:::+\s*\S", line):
                depth += 1
        match = None if in_code or depth else re.fullmatch(r"\*\*表\s*\d+\s*[:：]\s*(.+?)\*\*", line.strip())
        if match:
            start = index + 1
            while start < len(lines) and not lines[start].strip():
                start += 1
            end = start
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            blocks = build.parse_blocks(lines[start:end])
            if len(blocks) == 1 and blocks[0]["t"] == "table":
                following = end
                while following < len(lines) and not lines[following].strip():
                    following += 1
                if following < len(lines) and re.match(r"^(?:表|Table)[:：]", lines[following].strip()):
                    result.append(line)
                    index += 1
                    continue
                result.extend(lines[index + 1:end])
                result.extend(["", "表: " + unbold(line)])
                moved += 1
                index = end
                continue
        result.append(line)
        index += 1
    return result, moved


def normalize(raw):
    lines = raw.split("\n")
    end = frontmatter_end(lines)
    meta, _ = build.split_frontmatter(raw)
    prefix = lines[:end]
    body = lines[end:]
    extracted = {}
    if not end:
        index = 0
        while index < len(body) and not body[index].strip():
            index += 1
        title = re.fullmatch(r"#\s+(.+)", body[index]) if index < len(body) else None
        if title and not re.search(r"\{#[\w:-]+\}\s*$", title.group(1)):
            extracted["title"] = title.group(1)
            index += 1
            while index < len(body) and not body[index].strip():
                index += 1
            if index < len(body):
                candidate = unbold(body[index])
                is_date = bool(re.match(r"^(?:报告日期|日期|Date)\s*[:：]", candidate, re.I))
                is_caption = bool(re.fullmatch(r"表\s*\d+\s*[:：]\s*.+", candidate))
                if re.fullmatch(r"\*\*.+\*\*", body[index].strip()) and not (is_date or is_caption):
                    extracted["subtitle"] = candidate
                    index += 1
                    while index < len(body) and not body[index].strip():
                        index += 1
            if index < len(body) and re.match(r"^(?:报告日期|日期|Date)\s*[:：]", unbold(body[index]), re.I):
                extracted["date"] = unbold(body[index])
                index += 1
            body = body[index:]
        start = 0
        while start < len(body) and not body[start].strip():
            start += 1
        if start < len(body) and body[start].strip() == "## 摘要":
            stop = start + 1
            while stop < len(body) and not re.match(r"^#{1,6}\s", body[stop]):
                stop += 1
            summary = "\n".join(body[start + 1:stop]).strip()
            blocks = build.parse_blocks(summary.split("\n"))
            if blocks and all(block["t"] == "para" for block in blocks):
                extracted["abstract"] = summary
                body = body[stop:]
        prefix = ["---"]
        for key, value in extracted.items():
            prefix.append(key + ": |")
            prefix.extend("  " + line for line in value.split("\n"))
        prefix.append("---")
    if "numbering" not in meta:
        prefix.insert(-1, "numbering: false")
    body, moved = move_captions(body)
    return "\n".join(prefix + body), {"moved_captions": moved, "extracted_fields": list(extracted)}


def parse_content(raw):
    meta, body = build.split_frontmatter(raw)
    blocks = build.parse_blocks(body.split("\n"))
    build.normalize_heading_levels(blocks)
    labels = {}
    numbered = str(meta.get("numbering", "true")).lower() not in {"false", "no", "0"}
    build.assign_numbers(blocks, build.Counters(number_sections=numbered), labels, {})
    ctx = {"has_math": False, "has_chart": False}
    fragment = build.render_blocks(blocks, labels, ctx)
    return meta, blocks, fragment, ctx


SCENARIO_STYLES = {
    "finance": "gilded-ledger",
    "legal": "enhanced-legal",
    "academic": "athenaeum",
    "science": "quanta",
}

SCENARIO_KEYWORDS = {
    "finance": ("金融", "财经", "投研", "证券", "股票", "基金", "银行", "估值"),
    "legal": ("法律", "法务", "合规", "法规", "条例", "司法", "合同", "诉讼"),
    "academic": ("学术", "论文", "文献综述", "期刊", "参考文献", "研究方法"),
    "science": ("科技", "人工智能", "算法", "生命科学", "医疗", "可持续", "环境"),
}

STYLE_HINT_RULES = (
    ("minimal", "modern-minimalist", ("简约", "极简", "干净", "素雅")),
    ("professional", "swiss-brief", ("专业", "正式", "商务", "咨询感")),
    ("authoritative", "enhanced-legal", ("权威", "稳重", "庄重")),
    ("premium", "gilded-ledger", ("高端", "贵重", "印刷感", "纸质感", "复古")),
    ("editorial", "editorial", ("杂志感", "叙事", "人文", "优雅")),
    ("academic", "athenaeum", ("学术", "论文", "期刊", "书卷气")),
    ("dark", "market-noir", ("暗色", "深色", "夜间", "终端", "酷")),
    ("technology", "quanta", ("科技感", "现代", "前沿")),
    ("lively", "quanta", ("活泼", "明快", "有生气", "年轻")),
    ("data-dense", "swiss-brief", ("数据密度", "看板感", "数字驱动")),
    ("fresh", "arctic-frost", ("清新", "冷淡", "医疗感")),
    ("nature", "forest-canopy", ("自然", "环保", "绿色")),
    ("trust", "finance-mckinsey", ("信任", "沉稳", "深青")),
    ("marketing", "enhanced-market", ("冲击力", "鲜艳", "营销感")),
)

COLOR_HINT_RULES = (
    ("blue", "swiss-brief", ("蓝",)),
    ("green", "forest-canopy", ("绿",)),
    ("cyan", "ocean-depths", ("青",)),
    ("purple", "quanta", ("紫",)),
    ("burgundy", "athenaeum", ("酒红", "红")),
    ("gold", "gilded-ledger", ("金", "暖色")),
    ("black", "market-noir", ("黑", "暗")),
)

FINANCE_SCREEN_KEYWORDS = ("盘后", "快评", "屏幕阅读", "屏幕", "加密")
FINANCE_EXECUTIVE_KEYWORDS = ("高管简报", "董事会", "管理层简报")
SCIENCE_ENVIRONMENT_KEYWORDS = ("可持续", "环境")
SCIENCE_MEDICAL_KEYWORDS = ("医疗", "生命科学")


def known_scenario(value):
    scenario = str(value or "").strip().lower()
    return scenario if scenario in SCENARIO_STYLES else None


def text_for_inference(meta, body):
    header = "\n".join(str(meta.get(key, "")) for key in ("title", "subtitle", "abstract"))
    return (header + "\n" + body).lower()


def first_rule_match(text, rules):
    for rule_name, style, keywords in rules:
        for keyword in keywords:
            if keyword.lower() in text:
                return style, rule_name + ":" + keyword
    return None, None


def infer_scenario(meta, body):
    text = text_for_inference(meta, body)
    matches = {
        scenario for scenario, keywords in SCENARIO_KEYWORDS.items()
        if any(keyword.lower() in text for keyword in keywords)
    }
    return next(iter(matches)) if len(matches) == 1 else None


def scenario_style(scenario, text):
    if scenario == "finance":
        if any(keyword in text for keyword in FINANCE_SCREEN_KEYWORDS):
            return "market-noir"
        if any(keyword in text for keyword in FINANCE_EXECUTIVE_KEYWORDS):
            return "swiss-brief"
    if scenario == "science":
        if any(keyword in text for keyword in SCIENCE_ENVIRONMENT_KEYWORDS):
            return "forest-canopy"
        if any(keyword in text for keyword in SCIENCE_MEDICAL_KEYWORDS):
            return "arctic-frost"
    return SCENARIO_STYLES[scenario]


def select_style(meta, body, explicit_style=None, style_hint=None):
    scenario = known_scenario(meta.get("scenario"))
    if explicit_style:
        return explicit_style, "cli", scenario, None
    if meta.get("style"):
        return meta["style"], "frontmatter", scenario, None
    if meta.get("theme"):
        return meta["theme"], "frontmatter", scenario, None
    hint = str(style_hint or "").lower()
    style, hint_match = first_rule_match(hint, STYLE_HINT_RULES)
    if not style:
        style, hint_match = first_rule_match(hint, COLOR_HINT_RULES)
    if style:
        return style, "style_hint", scenario, hint_match
    inference_text = text_for_inference(meta, body)
    if scenario:
        return scenario_style(scenario, inference_text), "scenario", scenario, None
    scenario = infer_scenario(meta, body)
    if scenario:
        return scenario_style(scenario, inference_text), "keyword", scenario, None
    return "swiss-brief", "fallback", None, None


def render(raw, style, style_hint, extra_css, fallback_title):
    meta, body = build.split_frontmatter(raw)
    _, blocks, fragment, ctx = parse_content(raw)
    selected_style, style_source, scenario, hint_match = select_style(
        meta, body, style, style_hint
    )
    css_path = build.resolve_css(selected_style)
    css_files = [Path(build.CORE_CSS), Path(css_path), Path(build.POLISH_CSS)]
    if extra_css:
        css_files.append(Path(extra_css))
    styles = [path.read_text(encoding="utf-8") for path in css_files]
    document = build.build_html(meta, fragment, styles, None, ctx["has_math"],
                               ctx["has_chart"], meta.get("title", fallback_title))
    return document, blocks, Path(css_path).stem, style_source, scenario, hint_match


def convert(input_path, output=None, style=None, prepared=False, extra_css=None, style_hint=None):
    source = Path(input_path).expanduser().resolve(strict=True)
    raw = source.read_text(encoding="utf-8-sig")
    if not raw.strip():
        raise ConversionError("输入文档为空。")
    normalized, changes = (raw, {}) if prepared else normalize(raw)
    if output:
        target = Path(output).expanduser().absolute()
    else:
        folder = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
        target = Path.cwd() / folder / (source.stem + ".html")
    if target.suffix.lower() != ".html":
        raise ConversionError("输出文件必须使用 .html 扩展名。")
    # Preserve the desktop's canonical directory paths without following an output-file symlink.
    target = target.parent.resolve() / target.name
    report = source if prepared else target.parent / "report.md"
    if target.resolve() == source or (not prepared and report.resolve() == source):
        raise ConversionError("不能覆盖输入文档；请另选输出目录，或用 --prepared 复用规范稿。")
    for path in ([target] if prepared else [target, report]):
        if path.exists() or path.is_symlink():
            raise ConversionError("输出已存在，不能覆盖：" + str(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    if not prepared:
        with report.open("x", encoding="utf-8") as stream:
            stream.write(normalized)
    try:
        document, _, chosen_style, style_source, scenario, style_hint_match = render(
            normalized, style, style_hint, extra_css, source.stem
        )
    except (OSError, ValueError, RecursionError, SystemExit) as error:
        raise ConversionError(str(error), str(report)) from None
    with target.open("x", encoding="utf-8") as stream:
        stream.write(document)
    external = []
    if 'class="math-inline"' in document or 'class="math-block"' in document:
        external.append("MathJax")
    if 'class="chart"' in document:
        external.append("ECharts")
    return {"status": "ok", "source": str(source), "report": str(report),
            "html": str(target), "style": chosen_style, "style_source": style_source,
            "scenario": scenario, "style_hint_match": style_hint_match,
            "changes": changes, "external_runtime": external}


def main():
    parser = argparse.ArgumentParser(description="规范化 Markdown 并渲染 HTML；不改原文件。")
    parser.add_argument("input", help="已有 Markdown 文件")
    parser.add_argument("-o", "--output", help="新的 HTML 路径；默认在 当前会话 cwd 下创建独立输出目录")
    parser.add_argument("--style", help="主题名；优先于所有自动路由")
    parser.add_argument("--style-hint", help="用户视觉偏好文本；用于确定性主题路由")
    parser.add_argument("--prepared", action="store_true", help="复用已规范化的源文件，不改写或复制")
    parser.add_argument("--extra-css", help="额外 CSS 文件")
    args = parser.parse_args()
    try:
        result = convert(args.input, args.output, args.style, args.prepared,
                         args.extra_css, args.style_hint)
    except (OSError, ValueError, RecursionError) as error:
        failure = {"status": "error", "message": str(error)}
        if getattr(error, "report", None):
            failure["report"] = error.report
        print(json.dumps(failure, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
