"""阶段 E 打包：结构校验 + 溯源合法性检查 + 引用回填 + 后检 + 交付信息。

用法:
    python3 stage_e.py <输出目录> <报告md路径>

行为:
  1. 删除 <!--DR_PLAN ... --> 提纲注释（没有则跳过）
  2. 摘要移位：若正文末尾有 <!--DR_ABS_BEGIN-->…<!--DR_ABS_END--> 摘要块，
     把它移到 <!--DR_ABS--> 的位置后再做结构检查；摘要块已不在时什么也不做
  3. 结构检查：一级标题唯一、含摘要章节、无 <section>、无残留占位符；
     不通过则退出码 1 且不回填（修复后重跑本命令即可，幂等）
  4. 溯源检查：对照 run_meta.json 有效 REF 清单，清单外标记仅告警
     （append_refs 回填时会自动清除未知标记）
  5. 调用 append_refs.py 回填溯源链接并追加核心参考文献
  6. 后检：残留 @@REF 标记数、核心参考文献章节、字数统计
  7. stdout 输出交付信息
"""
import json
import os
import re
import subprocess
import sys

REF_RE = re.compile(r"@@REF_(\d+)@@")
SENTINEL = "<!--DR_NEXT-->"
ABS_PLACEHOLDER = "<!--DR_ABS-->"
ABS_BEGIN = "<!--DR_ABS_BEGIN-->"
ABS_END = "<!--DR_ABS_END-->"
ABS_BLOCK_RE = re.compile(
    r"\n*<!--DR_ABS_BEGIN-->\s*(.*?)\s*<!--DR_ABS_END-->\n*",
    re.S,
)
ABS_SECTION_RE = re.compile(r"^## 摘要[^\n]*\n(.*?)(?=^## |\Z)", re.S | re.M)
PLAN_RE = re.compile(r"<!--DR_PLAN\b.*?-->", re.S)


def strip_plan(text: str) -> str:
    """删掉未写章节提纲注释。没有这段注释时原样返回。

    若闭合标记缺失、匹配范围吞进了续写哨兵或摘要标记，则不删除，留给结构检查报错。
    """
    def repl(match: re.Match) -> str:
        block = match.group(0)
        if "<!--DR_NEXT-->" in block or "<!--DR_ABS" in block:
            return block
        return ""

    return PLAN_RE.sub(repl, text)


def relocate_abstract(text: str):
    """把文末摘要块移到 <!--DR_ABS-->。

    返回 (新文本, 警告列表, 错误或 None)。
    占位符已有正文时丢掉摘要块，避免插两遍。
    占位符和摘要正文都没有时不改文件，交给调用方报错。
    """
    match = ABS_BLOCK_RE.search(text)
    if not match:
        return text, [], None
    abstract = match.group(1).strip()
    warnings = []
    if not 200 <= len(abstract) <= 400:
        warnings.append(f"警告: 摘要 {len(abstract)} 字，超出 200~400 字")
    if ABS_PLACEHOLDER in text:
        text = ABS_BLOCK_RE.sub("\n", text, count=1)
        text = text.replace(ABS_PLACEHOLDER, abstract, 1)
        return text.rstrip() + "\n", warnings, None
    section = ABS_SECTION_RE.search(text)
    body = section.group(1).strip() if section else ""
    if len(body) >= 50:
        text = ABS_BLOCK_RE.sub("\n", text, count=1)
        return text.rstrip() + "\n", warnings, None
    return text, warnings, "摘要块存在但缺少 <!--DR_ABS--> 占位符，未移动"


def _write_text(stream, text: str) -> None:
    """写回子进程日志。当前流若是 GBK，替换它无法编码的字符，避免中断收尾。"""
    if not text:
        return
    encoding = getattr(stream, "encoding", None) or "utf-8"
    safe = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
    stream.write(safe)
    stream.flush()


def main() -> None:
    if len(sys.argv) < 3:
        print(f"用法: python3 {sys.argv[0]} <输出目录> <报告md路径>", file=sys.stderr)
        sys.exit(1)
    out_dir = os.path.abspath(sys.argv[1])
    report_path = os.path.abspath(sys.argv[2])
    if not os.path.exists(report_path):
        print(f"FAIL: 报告不存在: {report_path}", file=sys.stderr)
        sys.exit(1)

    with open(report_path, "r", encoding="utf-8") as f:
        original = f.read()

    text = strip_plan(original)
    text, abs_warnings, abs_error = relocate_abstract(text)
    if text != original:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(text)
    for warning in abs_warnings:
        print(warning)

    errors = []
    if abs_error:
        errors.append(abs_error)
    if "<!--DR_PLAN" in text:
        errors.append("提纲注释未闭合")
    h1 = [ln for ln in text.splitlines()
          if ln.startswith("# ") and not ln.startswith("## ")]
    if len(h1) != 1:
        errors.append(f"一级标题应恰好 1 个，实际 {len(h1)} 个")
    if "## 摘要" not in text:
        errors.append("缺少摘要章节（## 摘要）")
    if "<section>" in text or "</section>" in text:
        errors.append("残留 <section> 标签")
    if SENTINEL in text:
        errors.append("残留续写占位符，正文未写完")
    if ABS_PLACEHOLDER in text:
        errors.append("摘要占位符未替换")
    if ABS_BEGIN in text or ABS_END in text:
        errors.append("残留摘要块标记")

    if errors:
        for e in errors:
            print("FAIL: " + e, file=sys.stderr)
        sys.exit(1)

    # 溯源合法性（仅告警，append_refs 会清除未知标记）
    valid_refs = None
    meta_path = os.path.join(out_dir, "run_meta.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                valid_refs = set(json.load(f).get("valid_refs", []))
        except Exception:
            valid_refs = None
    marks = REF_RE.findall(text)
    if valid_refs is not None:
        invalid = sorted({int(m) for m in marks if int(m) not in valid_refs})
        if invalid:
            print(f"警告: 发现 {len(invalid)} 个清单外 REF 标记（回填时将自动清除）: {invalid}")
    print(f"结构检查通过；正文溯源标记 {len(marks)} 个")

    # 引用回填。子进程固定 UTF-8，避免中文 Windows 按 GBK 解码管道。
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cited_path = os.path.join(out_dir, "cited_urls.md")
    cmd = [sys.executable,
           os.path.join(script_dir, "append_refs.py"),
           report_path, cited_path]
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    _write_text(sys.stderr, proc.stderr)
    if proc.returncode != 0:
        print(f"FAIL: append_refs 执行失败，退出码 {proc.returncode}", file=sys.stderr)
        sys.exit(1)

    # 后检
    with open(report_path, "r", encoding="utf-8") as f:
        final_text = f.read()
    residual = len(REF_RE.findall(final_text))
    has_refs_section = "## 核心参考文献" in final_text
    links = final_text.count("](http")
    if residual:
        print(f"警告: 仍有 {residual} 个未回填的 @@REF 标记")
    print("交付信息:")
    print(f"报告路径: {report_path}")
    print(f"总字数: {len(final_text)}")
    print(f"溯源链接数: {links}")
    print(f"核心参考文献章节: {'有' if has_refs_section else '无（无引用来源时属正常）'}")


if __name__ == "__main__":
    main()
