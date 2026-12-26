#!/usr/bin/env python3
"""Unified document conversion layer.

Probes for available conversion engines (Word / WPS / LibreOffice / textutil)
and routes each conversion through the best available one.

Priority strategy（PDF，与 pdf skill 的 word 链路一致）:
  Word（macOS AppleScript / Windows COM+VBS）→ wpscli → soffice
  每个 PDF 产物都会校验页数与文本量，不合格自动降级到下一引擎
  HTML:  Word（Windows）→ soffice
  .doc → .docx: textutil (macOS) / Word (Windows) → soffice

Usage (CLI):
  python converter.py convert input.docx --format pdf --outdir ./out
  python converter.py convert input.docx --format html --outdir ./out
  python converter.py validate document.docx
  python converter.py detect          # print engine report as JSON

Usage (Python):
  from converter import convert, validate, detect
  result = convert("in.docx", "pdf", "./out")
  ok = validate("document.docx")
  report = detect()
"""

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from word_export import export_word
import wps_cli

SOFFICE_TIMEOUT = 30  # LibreOffice 转换时限；与 Word / wpscli 对齐

# PDF 产物文本量低于源文档的这个比例即判残缺（WPS 会把字体表异常的文档
# 导成只剩图形层的残页，页数反而更多，只能靠文本量识别）。
MIN_TEXT_RATIO = 0.5
# 源文本少于这个字数时不做文本完整性判定（图片型文档无从判断）。
MIN_SOURCE_CHARS = 300

# 受管 Word 单次导出时限；与 pdf skill 的 OFFICE_TIMEOUT 对齐。
WORD_EXPORT_TIMEOUT = 30

# Module-level cache for detect() — avoids re-probing engines on every call.
# Use detect(refresh=True) to force re-detection if environment changes.
_detect_cache = None


# ============================================================
# 1. 引擎探测
# ============================================================

def _sh(cmd, timeout=15):
    """Run command, return (stdout, stderr, rc) or None on failure."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip(), r.stderr.strip(), r.returncode
    except Exception:
        return None


def _bin(name):
    return shutil.which(name) is not None


def _run_safe(cmd, timeout, **kwargs):
    """限时运行脚本并回收直接子进程；Word 应用由任务管理器另行回收。

    输出落到临时文件，避免孙进程继承管道后阻塞超时收尾。
    返回 (stdout, stderr, returncode)，超时保留 TimeoutExpired。
    """
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdout=out, stderr=err, **kwargs)
        try:
            proc.wait(timeout=timeout)
        except BaseException:
            try:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
            raise
        out.seek(0)
        err.seek(0)
        return (out.read().decode("utf-8", errors="replace").strip(),
                err.read().decode("utf-8", errors="replace").strip(), proc.returncode)


def _detect_word_win():
    """只读检查 COM 注册，避免环境探测本身启动 Word 后超时泄漏。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"):
            return True
    except (ImportError, OSError):
        return False


def _detect_word_mac():
    """Check if Microsoft Word is installed on macOS."""
    app_path = "/Applications/Microsoft Word.app"
    if os.path.isdir(app_path):
        return True
    out = _sh(["mdfind", "kMDItemCFBundleIdentifier == 'com.microsoft.Word'"])
    return out is not None and out[0] != ""


def _detect_soffice():
    """Find soffice binary, return path or None."""
    paths = []
    if platform.system() == "Windows":
        paths += [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        ]
    elif platform.system() == "Darwin":
        paths += [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
            "/usr/local/bin/soffice",
            "/opt/homebrew/bin/soffice",
        ]
    for p in paths:
        if _sh([p, "--version"], timeout=10) is not None:
            return p
    which = shutil.which("soffice")
    if which:
        return which
    return None


def _detect_textutil():
    """Check macOS textutil."""
    return _sh(["textutil", "-info", "/dev/null"]) is not None


def detect(refresh=False):
    """Probe environment, return engine report with priority chains.

    Results are cached after the first call. Pass refresh=True to force
    re-detection (e.g. after installing a new engine).
    """
    global _detect_cache
    if _detect_cache is not None and not refresh:
        return _detect_cache

    system = platform.system()
    plat = "windows" if system == "Windows" else "darwin" if system == "Darwin" else "linux"

    engines = {
        "word": False, "wpscli": False,
        "soffice": False, "soffice_path": None,
        "textutil": False,
        "constrained_mode": False,
    }

    if plat == "windows":
        engines["word"] = _detect_word_win()
        # Detect PowerShell Constrained Language Mode — blocks COM property
        # assignment ($word.Visible = $false), so we need VBS fallback.
        lm = _sh([
            "powershell", "-NoProfile", "-NonInteractive", "-Command",
            "$ExecutionContext.SessionState.LanguageMode"
        ])
        if lm is not None and "ConstrainedLanguage" in lm[0]:
            engines["constrained_mode"] = True
    elif plat == "darwin":
        engines["word"] = _detect_word_mac()
        engines["textutil"] = _detect_textutil()

    engines["wpscli"] = wps_cli.find_wpscli() is not None
    soffice_path = _detect_soffice()
    if soffice_path:
        engines["soffice"] = True
        engines["soffice_path"] = soffice_path

    # Build priority chains per format (high → low)
    pdf_chain = []
    html_chain = []

    # PDF 先走 Word（原生排版最接近原稿）；Word 不可用或产物不合格时才用 wpscli。
    if plat == "windows":
        if engines["word"]:
            pdf_chain.append("word_com")
            pdf_chain.append("word_vbs")
            html_chain.append("word_com")
            html_chain.append("word_vbs")
    elif plat == "darwin":
        if engines["word"]:
            pdf_chain.append("word_applescript")
        # macOS Word AppleScript for HTML is unreliable, skip

    # wpscli 无头、不弹授权，但对字体表异常的文档会导出只剩图形层的残页，
    # 因此排在 Word 之后，导出统一经过 _check_pdf_output 校验。
    if engines["wpscli"]:
        pdf_chain.append("wpscli")

    if plat == "darwin" and engines["soffice"]:
        html_chain.append("soffice")

    # Linux / fallback: soffice for everything
    if engines["soffice"]:
        if "soffice" not in pdf_chain:
            pdf_chain.append("soffice")
        if "soffice" not in html_chain:
            html_chain.append("soffice")

    result = {
        "platform": plat,
        "engines": engines,
        "pdf_chain": pdf_chain,
        "html_chain": html_chain,
    }
    _detect_cache = result
    return result


# ============================================================
# 2. 转换引擎实现
# ============================================================

# ---- soffice (cross-platform) ----

def _soffice_convert(input_path, output_format, output_dir, soffice_path=None):
    """Convert via soffice --headless --convert-to.

    每次转换使用独立 profile 与独立暂存目录：独立 profile 避免与桌面实例、
    其他并发转换抢同一份锁文件；独立暂存目录避免直接覆盖目标目录里的同名文件。
    """
    soffice = soffice_path or "soffice"
    fmt_map = {"pdf": "pdf", "html": "html:HTML"}
    fmt = fmt_map.get(output_format)
    if not fmt:
        raise ValueError(f"soffice: unsupported format '{output_format}'")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ext = "html" if output_format == "html" else output_format
    output = output_dir / f"{Path(input_path).stem}.{ext}"

    env = os.environ.copy()
    env["SAL_USE_VCLPLUGIN"] = "svp"
    profile_dir = tempfile.mkdtemp(prefix="lo_profile_")
    staging = tempfile.mkdtemp(prefix="lo_out_")
    try:
        stdout, stderr, rc = _run_safe(
            [soffice, "--headless", "--norestore", "--nologo", "--nofirststartwizard",
             "-env:UserInstallation=" + Path(profile_dir).resolve().as_uri(),
             "--convert-to", fmt, "--outdir", staging, str(Path(input_path).resolve())],
            timeout=SOFFICE_TIMEOUT, env=env,
        )
        produced = Path(staging) / f"{Path(input_path).stem}.{ext}"
        if rc != 0 or not produced.is_file():
            raise RuntimeError(f"soffice conversion failed: {stderr or 'no output file produced'}")
        shutil.move(str(produced), str(output))
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)
        shutil.rmtree(staging, ignore_errors=True)
    return str(output)


# ---- Word (Windows COM / VBS；治理实现见 word_export.py) ----

def _word_com_convert(input_path, output_format, output_dir):
    """在受管 Word 实例中转换；超时或异常均由 WordTask 精确回收。"""
    return export_word(input_path, output_format, output_dir, vbs=False, timeout=WORD_EXPORT_TIMEOUT)


# ---- Word VBScript（Windows 受限语言模式降级；实现同为 export_word）----

def _word_vbs_convert(input_path, output_format, output_dir):
    """Word VBScript 降级（Windows PowerShell 受限语言模式）。"""
    return export_word(input_path, output_format, output_dir, vbs=True, timeout=WORD_EXPORT_TIMEOUT)


# ---- Word AppleScript (macOS；治理实现见 word_export.py) ----

def _word_applescript_convert(input_path, output_format, output_dir):
    """macOS Word 导出（仅 PDF），由 export_word 自动选择 AppleScript 通道。"""
    return export_word(input_path, output_format, output_dir, timeout=WORD_EXPORT_TIMEOUT)


# ---- textutil (macOS, .doc → .docx only) ----

def _textutil_convert(input_path, output_format, output_dir):
    """Convert via macOS textutil. Only .doc → .docx."""
    if output_format != "docx":
        raise RuntimeError(f"textutil: unsupported format '{output_format}'")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{Path(input_path).stem}.docx"

    stdout, stderr, rc = _run_safe(
        ["textutil", "-convert", "docx", "-output", str(output_file), str(input_path)],
        timeout=30,
    )

    if rc != 0:
        raise RuntimeError(f"textutil error: {stderr}")
    if output_file.exists():
        return str(output_file)
    raise RuntimeError("textutil: no output file produced")


# ============================================================
# 3. 公共 API
# ============================================================

def _wpscli_convert(input_path, output_format, output_dir):
    """wpscli 通道：仅 PDF，产物落在目标目录的 <stem>.pdf。"""
    if output_format != "pdf":
        raise RuntimeError("wpscli 仅支持 PDF 输出")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{Path(input_path).stem}.pdf"
    wps_cli.convert_to_pdf(str(input_path), str(output_file))
    return str(output_file)


# Engine registry: name → (function, supported_formats)
_ENGINE_MAP = {
    "word_com":          (_word_com_convert,          {"pdf", "html", "docx"}),
    "word_vbs":          (_word_vbs_convert,          {"pdf", "html", "docx"}),
    "word_applescript":  (_word_applescript_convert,  {"pdf"}),
    "wpscli":            (_wpscli_convert,            {"pdf"}),
    "soffice":           (lambda inp, fmt, out: _soffice_convert(inp, fmt, out, detect()["engines"]["soffice_path"]),
                                                       {"pdf", "html", "docx"}),
    "textutil":          (_textutil_convert,          {"docx"}),
}


def _pre_clean_output(input_path, output_format, output_dir):
    """Remove stale output file if it already exists.

    Called before each engine attempt to prevent overwrite conflicts
    (some engines refuse to overwrite, others silently skip).
    Returns the expected output file path.
    """
    ext_map = {"pdf": "pdf", "html": "html", "docx": "docx"}
    ext = ext_map.get(output_format, output_format)
    output_file = Path(output_dir) / f"{Path(input_path).stem}.{ext}"
    if output_file.exists():
        try:
            output_file.unlink()
        except OSError:
            pass
    return output_file


def _pdf_page_count(pdf_path):
    """返回 PDF 页数；未安装 PyMuPDF 时返回 None 表示无法校验。"""
    try:
        import fitz
    except ImportError:
        return None
    try:
        with fitz.open(pdf_path) as doc:
            return doc.page_count
    except Exception:
        return 0  # 打不开即视为无有效页


def _pdf_stats(pdf_path):
    """一次打开 PDF，取页数、可提取文本量与去重后的图片数。

    未安装 PyMuPDF 时返回 None 表示无法校验；打不开时 pages=0。
    """
    try:
        import fitz
    except ImportError:
        return None
    try:
        with fitz.open(pdf_path) as doc:
            text = 0
            xrefs = set()
            for page in doc:
                text += len(page.get_text().strip())
                for image in page.get_images(full=True):
                    xrefs.add(image[0])
            return {"pages": doc.page_count, "text_chars": text, "images": len(xrefs)}
    except Exception:
        return {"pages": 0, "text_chars": 0, "images": 0}


def _zip_text_chars(path, members, pattern):
    """从 OOXML 包中统计指定部件的可见字符数。"""
    regex = re.compile(pattern)
    total = 0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if any(name.startswith(prefix) for prefix in members) and name.endswith(".xml"):
                total += sum(len(part.strip()) for part in
                             regex.findall(archive.read(name).decode("utf-8", "replace")))
    return total


def _source_text_chars(path):
    """源文档可见字符数；无法可靠统计（.doc / .rtf 等）时返回 None。"""
    path = Path(path)
    suffix = path.suffix.lower()
    try:
        if suffix in {".docx", ".docm", ".dotx"}:
            return _zip_text_chars(path, ("word/document.xml",), r"<w:t[^>]*>([^<]*)</w:t>")
        if suffix == ".pdf":
            return _pdf_text_chars(path)
    except Exception:
        return None
    return None


def _pdf_text_chars(pdf_path):
    """PDF 可提取文本字符数；未安装 PyMuPDF 时返回 None，打不开返回 0。"""
    try:
        import fitz
    except ImportError:
        return None
    try:
        with fitz.open(pdf_path) as doc:
            return sum(len(page.get_text().strip()) for page in doc)
    except Exception:
        return 0


def _check_pdf_output(input_path, output_path, min_ratio=MIN_TEXT_RATIO):
    """PDF 产物必须能打开、至少 1 页，且文本量与源文档相符。

    页数校验挡不住 wpscli 的「成功但正文全丢」：字体表异常的文档会被它导成
    只剩图形层的残页，图片、边框线都在，文字一个字不画，页数甚至更多。

    返回产物指标（pages / text_chars / images / source_chars），供调用方
    直接当作验收依据；无法校验时返回 None。
    """
    stats = _pdf_stats(output_path)
    if stats is None:
        return None
    if stats["pages"] < 1:
        raise RuntimeError("输出 PDF 页数为 0 或无法打开")
    baseline = _source_text_chars(input_path)
    stats["source_chars"] = baseline
    if baseline is None or baseline < MIN_SOURCE_CHARS:
        return stats
    produced = stats["text_chars"]
    if produced < baseline * min_ratio:
        raise RuntimeError(
            f"输出 PDF 文本残缺：源文档 {baseline} 字，产物仅 {produced} 字"
            f"（{produced / baseline:.2%}，低于阈值 {min_ratio:.0%}），疑似引擎渲染不完整")
    stats["ratio"] = produced / baseline
    return stats


def _ensure_output(input_path, output_path, output_format):
    """PDF 产物统一做页数与文本量校验，不合格则降级到下一引擎。"""
    if output_format != "pdf":
        return None
    return _check_pdf_output(input_path, output_path)


def _get_chain(output_format):
    """Return the priority chain for a given output format."""
    report = detect()
    if output_format == "pdf":
        return report["pdf_chain"], report
    elif output_format == "html":
        return report["html_chain"], report
    elif output_format == "docx":
        # .doc → .docx: textutil (mac) → word_com / word_vbs (win) → soffice
        chain = []
        plat = report["platform"]
        engines = report["engines"]
        if plat == "darwin" and engines["textutil"]:
            chain.append("textutil")
        if plat == "windows":
            if engines["word"]:
                chain.append("word_com")
                chain.append("word_vbs")
        if engines["soffice"]:
            chain.append("soffice")
        return chain, report
    else:
        return [], report


def convert(input_path, output_format, output_dir):
    """Convert a document using the best available engine.

    Args:
        input_path:    Path to input file (.docx, .doc, .pptx, .xlsx)
        output_format: Target format — 'pdf', 'html', or 'docx'
        output_dir:    Directory to write output file

    Returns:
        dict: {success, output_path, engine, error}
    """
    input_path = Path(input_path)
    if not input_path.exists():
        return {"success": False, "output_path": None, "engine": None,
                "error": f"Input file not found: {input_path}"}

    # For .pptx / .xlsx, only soffice supports these
    suffix = input_path.suffix.lower()
    if suffix in {".pptx", ".xlsx"} and output_format in {"pdf", "html"}:
        _pre_clean_output(input_path, output_format, output_dir)
        report = detect()
        if report["engines"]["soffice"]:
            try:
                out = _soffice_convert(
                    str(input_path), output_format, output_dir,
                    report["engines"]["soffice_path"],
                )
                stats = _ensure_output(str(input_path), out, output_format)
                return {"success": True, "output_path": out, "engine": "soffice",
                        "error": None, "verify": stats}
            except Exception as e:
                return {"success": False, "output_path": None, "engine": "soffice", "error": str(e)}
        return {"success": False, "output_path": None, "engine": None,
                "error": f"No engine available for {suffix} → {output_format} (need soffice)"}

    _pre_clean_output(input_path, output_format, output_dir)
    chain, _ = _get_chain(output_format)

    errors = []
    for engine_name in chain:
        engine_fn, supported = _ENGINE_MAP.get(engine_name, (None, set()))
        if engine_fn is None or output_format not in supported:
            continue
        try:
            _pre_clean_output(input_path, output_format, output_dir)
            out = engine_fn(str(input_path), output_format, output_dir)
            stats = _ensure_output(str(input_path), out, output_format)
            return {"success": True, "output_path": out, "engine": engine_name,
                    "error": None, "verify": stats}
        except Exception as e:
            errors.append(f"{engine_name}: {e}")
            print(f"[converter] {engine_name} failed: {e}", file=sys.stderr)
            continue

    return {"success": False, "output_path": None, "engine": None,
            "error": f"No engine available for {suffix} → {output_format}. "
                     f"Tried: {', '.join(chain) or 'none'}. "
                     + "; ".join(errors)}


def validate(doc_path):
    """Validate document structure by converting to HTML.

    If no conversion engine is available, falls back to XML well-formedness check.

    Returns:
        bool: True if valid (or cannot be verified), False if corrupt
    """
    doc_path = Path(doc_path)

    # Determine soffice filter based on extension
    filter_map = {
        ".docx": "html:HTML",
        ".pptx": "html:impress_html_Export",
        ".xlsx": "html:HTML (StarCalc)",
    }

    suffix = doc_path.suffix.lower()

    # Try engine-based validation (HTML conversion)
    with tempfile.TemporaryDirectory() as tmp:
        # For .docx, try the full chain
        if suffix == ".docx":
            result = convert(str(doc_path), "html", tmp)
            if result["success"]:
                return True
            # If conversion failed, the engine reported the error
            print(f"[converter] Engine validation failed ({result['engine']}): {result['error']}",
                  file=sys.stderr)

        # For .pptx / .xlsx, only soffice works
        elif suffix in filter_map:
            report = detect()
            if report["engines"]["soffice"]:
                try:
                    _soffice_convert(
                        str(doc_path), "html", tmp,
                        report["engines"]["soffice_path"],
                    )
                    return True
                except Exception as e:
                    print(f"[converter] soffice validation failed: {e}", file=sys.stderr)

    # Fallback: XML well-formedness check (no external engine needed)
    return _xml_wellformedness_check(doc_path)


def _xml_wellformedness_check(doc_path):
    """Fallback validation: check all XML files inside the zip are well-formed."""
    try:
        from defusedxml.minidom import parseString
    except ImportError:
        try:
            from xml.dom.minidom import parseString
        except ImportError:
            print("[converter] Warning: no XML parser available, skipping validation.",
                  file=sys.stderr)
            return True

    import zipfile
    if not zipfile.is_zipfile(doc_path):
        print(f"[converter] Validation error: {doc_path} is not a valid zip file",
              file=sys.stderr)
        return False

    try:
        with zipfile.ZipFile(doc_path, "r") as zf:
            for name in zf.namelist():
                if name.endswith((".xml", ".rels")):
                    try:
                        parseString(zf.read(name))
                    except Exception as e:
                        print(f"[converter] XML parse error in {name}: {e}",
                              file=sys.stderr)
                        return False
        return True
    except Exception as e:
        print(f"[converter] Validation error: {e}", file=sys.stderr)
        return False


# ============================================================
# 4. CLI
# ============================================================

_INSTALL_HINTS = {
    "word": "安装 Microsoft Word（macOS 走 AppleScript，Windows 走 COM/VBS）",
    "wpscli": "安装 WPS Office，导出时提供 wpscli 命令",
    "soffice": "macOS: brew install --cask libreoffice；"
               "Windows: winget install --id TheDocumentFoundation.LibreOffice -e",
}


def _format_verify(verify):
    """把校验指标压成一行，作为转换成功的验收凭据。"""
    if not verify:
        return "skipped (PyMuPDF unavailable)"
    text = f"{verify['pages']} pages, {verify['text_chars']} chars, {verify['images']} images"
    source = verify.get("source_chars")
    if source:
        ratio = verify.get("ratio", verify["text_chars"] / source)
        text += f" (source {source} chars, {ratio:.0%})"
    return text


def _diagnose(output_format):
    """转换失败时补打可用引擎链与缺失依赖的修复建议。

    convert 内部已经做过环境探测，这里只补失败路径的上下文，
    调用方不需要再单独跑 detect 子命令或 doctor.py。
    """
    chain, report = _get_chain(output_format)
    chain_text = " -> ".join(chain) if chain else "none"
    print(f"  available engines: {chain_text}", file=sys.stderr)
    for engine, hint in _INSTALL_HINTS.items():
        if not report["engines"].get(engine):
            print(f"  missing {engine}: {hint}", file=sys.stderr)


def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="Unified document conversion layer",
        epilog="Examples:\n"
               "  python converter.py convert in.docx --format pdf --outdir ./out\n"
               "  python converter.py validate document.docx\n"
               "  python converter.py detect   # 仅排查环境时用\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    # detect（排查用；convert 自带探测）
    sub.add_parser("detect", help="Probe available engines (for troubleshooting only)")

    # convert
    p_convert = sub.add_parser("convert", help="Convert a document")
    p_convert.add_argument("input", help="Input file path")
    p_convert.add_argument("--format", "-f", required=True,
                           choices=["pdf", "html", "docx"],
                           help="Target format")
    p_convert.add_argument("--outdir", "-o", default=".",
                           help="Output directory (default: current dir)")

    # validate
    p_validate = sub.add_parser("validate", help="Validate document structure")
    p_validate.add_argument("input", help="Document file path")

    args = parser.parse_args()

    if args.command == "detect":
        report = detect()
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    elif args.command == "convert":
        result = convert(args.input, args.format, args.outdir)
        if result["success"]:
            print(f"OK: {result['output_path']}  (engine: {result['engine']})")
            print(f"  verify: {_format_verify(result.get('verify'))}")
            return 0
        print(f"FAILED: {result['error']}", file=sys.stderr)
        _diagnose(args.format)
        return 1

    elif args.command == "validate":
        ok = validate(args.input)
        if ok:
            print("OK: document structure is valid")
            return 0
        else:
            print("FAILED: document has structural errors", file=sys.stderr)
            return 1

    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
