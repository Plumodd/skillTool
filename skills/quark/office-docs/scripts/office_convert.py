#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Office 文档转 PDF 引擎编排（doc_to_pdf.py / ppt_to_pdf.py 共用）

引擎优先级（Word，逐级回退）：
  ① MS Office Word——受管任务（输入副本 + 跨进程锁 + 按句柄精确回收，实现见
     word_export.py，与 docx skill 为同一份），原生排版最接近原稿
  ② WPS CLI（wpscli word2pdf，无头、无授权弹窗；macOS 的 WPS 是沙盒应用，
     文件经其容器目录周转，自动拷入/拷出）。它对字体表异常的文档会报 success
     却只画图不画字，因此产物统一做文本量校验，异常即降级
  ③ LibreOffice（soffice headless，独立 profile，有字体替换失真风险）

引擎优先级（PPT，逐级回退）：
  ① WPS CLI（ppt2pdf）→ ② MS PowerPoint（可能弹自动化授权窗）→ ③ LibreOffice
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import wps_cli
from word_export import export_word

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

OFFICE_TIMEOUT = 30  # MS Office 授权 + 转换总时限（秒）；与 docx skill 的 WORD_EXPORT_TIMEOUT 对齐
SOFFICE_TIMEOUT = 30  # LibreOffice 转换时限（秒）；与 docx skill 的 SOFFICE_TIMEOUT 对齐

# PDF 产物文本量低于源文档的这个比例即判残缺（WPS 会把字体表异常的文档
# 导成只剩图形层的残页，页数反而更多，只能靠文本量识别）。
MIN_TEXT_RATIO = 0.5
# 源文本少于这个字数时不做文本完整性判定（图片型文档无从判断）。
MIN_SOURCE_CHARS = 300

# kind -> 各引擎参数
_KINDS = {
    "word": {
        "wpscli_cmd": "word2pdf",
        "mac_app": "Microsoft Word",
        "win_prog_id": "Word.Application",
        "win_image": "WINWORD.EXE",
        "office_engine": "word_mac" if IS_MAC else "word_com",
    },
    "ppt": {
        "wpscli_cmd": "ppt2pdf",
        "mac_app": "Microsoft PowerPoint",
        "win_prog_id": "PowerPoint.Application",
        "win_image": "POWERPNT.EXE",
        "office_engine": "powerpoint_mac" if IS_MAC else "powerpoint_com",
    },
}

class EngineError(RuntimeError):
    """单个引擎转换失败，由编排层捕获后降级下一引擎。"""


def convert_with_managed_word(input_path, output_path):
    """Word 导出：受管实例接管，超时也精确回收，不做按进程名的清理。"""
    staging = tempfile.mkdtemp(prefix="pdf_word_")
    try:
        produced = export_word(input_path, "pdf", staging, timeout=OFFICE_TIMEOUT)
        shutil.move(produced, output_path)
    except Exception as error:
        raise EngineError(f"Word 导出失败: {error}") from error
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _log(msg):
    print(msg, file=sys.stderr, flush=True)


def _prepare_output(dst):
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)  # 防止旧 PDF 通过存在性检查


# ---------------------------------------------------------------------------
# 引擎探测
# ---------------------------------------------------------------------------

def has_office(kind):
    """MS Office 对应组件是否可用（macOS 已安装 .app / Windows 注册了 COM 且有 pywin32/comtypes）。"""
    if IS_MAC:
        return os.path.isdir(f"/Applications/{_KINDS[kind]['mac_app']}.app")
    if not IS_WIN:
        return False
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        try:
            import comtypes.client  # noqa: F401
        except ImportError:
            return False
    try:
        import winreg

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, _KINDS[kind]["win_prog_id"])
        return True
    except OSError:
        return False


def find_soffice():
    """查找 LibreOffice 可执行文件，找不到返回 None"""
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if exe:
        return exe
    if IS_MAC:
        candidates = [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
            str(Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice"),
        ]
    elif IS_WIN:
        candidates = [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
            os.path.join(
                os.environ.get("LOCALAPPDATA", ""),
                "Programs", "LibreOffice", "program", "soffice.exe",
            ),
        ]
    else:
        candidates = ["/usr/bin/soffice", "/usr/local/bin/soffice", "/snap/bin/libreoffice"]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def detect_engines(kind):
    """按优先级返回可用引擎列表。

    Word 走 Office 优先（原生排版）；PPT 仍以 wpscli 优先（无头、不弹授权）。
    """
    engines = []
    has_wps = wps_cli.find_wpscli() is not None
    office = _KINDS[kind]["office_engine"]
    if kind == "word":
        if has_office(kind):
            engines.append(office)
        if has_wps:
            engines.append("wpscli")
    else:
        if has_wps:
            engines.append("wpscli")
        if has_office(kind):
            engines.append(office)
    if find_soffice():
        engines.append("soffice")
    return engines


# ---------------------------------------------------------------------------
# ① WPS CLI（实现见 wps_cli.py，与 docx skill 为同一份）

def convert_with_wpscli(kind, input_path, output_path):
    wps_cli.convert_to_pdf(input_path, output_path, subcmd=_KINDS[kind]["wpscli_cmd"])


# ---------------------------------------------------------------------------
# ② MS Office（60 秒总时限）
# ---------------------------------------------------------------------------

# PowerPoint：单次 osascript 完成：打开 → 导出 → 只关自己打开的 → 只退自己拉起的。
# Word 不走这里：改用 word_export 的受管任务（副本 + 跨进程锁 + 精确回收）。
_MAC_SCPT = {
    "ppt": '''
on run argv
    -- 路径强转必须在 tell 块外完成，块内会发给 Office 解释导致 -1708
    set inFile to POSIX file (item 1 of argv)
    set outFile to POSIX file (item 2 of argv)
    set docName to item 3 of argv
    set shouldQuit to item 4 of argv
    with timeout of %(t)d seconds
        tell application "Microsoft PowerPoint"
            launch
            if shouldQuit is "1" then activate
            set wasOpen to (name of presentations) contains docName
            open inFile
            try
                set pres to presentation docName
            on error
                set pres to active presentation
            end try
            save pres in outFile as save as PDF
            if not wasOpen then close pres saving no
            if shouldQuit is "1" then quit
        end tell
    end timeout
end run
''',
}


def _mac_app_running(app):
    # 用 pgrep 而非 System Events：后者本身也需要自动化授权
    r = subprocess.run(["pgrep", "-x", app], capture_output=True, text=True)
    return r.returncode == 0


def _convert_with_office_mac(kind, src, dst):
    app = _KINDS[kind]["mac_app"]
    was_running = _mac_app_running(app)
    if not was_running:
        _log(f"正在启动 {app}；若出现自动化授权弹窗，请在 {OFFICE_TIMEOUT} 秒内允许，"
             "超时将自动改用 LibreOffice")
    script = _MAC_SCPT[kind] % {"t": OFFICE_TIMEOUT}
    try:
        r = subprocess.run(
            ["osascript", "-", src, dst, os.path.basename(src), "0" if was_running else "1"],
            input=script, capture_output=True, text=True, timeout=OFFICE_TIMEOUT,
        )
    except subprocess.TimeoutExpired as error:
        if not was_running:
            subprocess.run(["pkill", "-x", app], capture_output=True)
        raise EngineError(
            f"{app} 超过 {OFFICE_TIMEOUT} 秒未授权/未完成"
            + ("，已关闭本次拉起的进程" if not was_running else "")
        ) from error
    if r.returncode != 0 or not os.path.isfile(dst):
        raise EngineError(f"{app} AppleScript 导出失败: {(r.stderr or r.stdout).strip() or '未知'}")


def _com_convert_inproc(kind, src, dst):
    """Windows COM 执行体，仅在子进程中运行（弹窗卡死 COM 时父进程可超时击杀）。"""
    prog_id = _KINDS[kind]["win_prog_id"]
    try:
        import win32com.client as com_client

        app = com_client.Dispatch(prog_id)
    except ImportError:
        import comtypes.client as com_client

        app = com_client.CreateObject(prog_id)

    doc = None
    try:
        doc = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
        doc.SaveAs(dst, 32)  # ppSaveAsPDF
    finally:
        try:
            if doc is not None:
                doc.Close()
        except Exception:
            pass
        try:
            app.Quit()
        except Exception:
            pass


def _win_process_running(image):
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"],
                           capture_output=True, text=True, timeout=15)
        return image in (r.stdout or "").upper()
    except (OSError, subprocess.SubprocessError):
        return False


def _convert_with_office_win(kind, src, dst):
    image = _KINDS[kind]["win_image"]
    was_running = _win_process_running(image)
    try:
        r = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--com-child", kind, src, dst],
            capture_output=True, text=True, timeout=OFFICE_TIMEOUT,
        )
    except subprocess.TimeoutExpired as error:
        # subprocess.run 已击杀子进程；COM server 是独立进程，本次拉起的需补刀
        if not was_running:
            subprocess.run(["taskkill", "/F", "/IM", image], capture_output=True)
        raise EngineError(
            f"{image} 超过 {OFFICE_TIMEOUT} 秒未授权/未完成（大概率弹窗卡死）"
            + ("，已关闭本次拉起的进程" if not was_running else "，原有进程未代杀")
        ) from error
    if r.returncode != 0 or not os.path.isfile(dst):
        raise EngineError((r.stderr or r.stdout).strip() or f"COM 子进程 exit {r.returncode}")


def convert_with_office(kind, input_path, output_path):
    src, dst = os.path.abspath(input_path), os.path.abspath(output_path)
    if kind == "word":
        convert_with_managed_word(src, dst)
        return
    if IS_MAC:
        _convert_with_office_mac(kind, src, dst)
    elif IS_WIN:
        _convert_with_office_win(kind, src, dst)
    else:
        raise EngineError("当前平台无 MS Office 自动化")


# ---------------------------------------------------------------------------
# ③ LibreOffice
# ---------------------------------------------------------------------------

def convert_with_soffice(kind, input_path, output_path):
    """LibreOffice headless 转换；输出到临时目录再移动，避免覆盖目标目录里的同名文件。"""
    soffice = find_soffice()
    env = os.environ.copy()
    env["SAL_USE_VCLPLUGIN"] = "svp"
    profile_dir = tempfile.mkdtemp(prefix="lo_profile_")  # 独立 profile，避免与桌面实例抢锁
    outdir = tempfile.mkdtemp(prefix="lo_out_")
    try:
        try:
            r = subprocess.run(
                [
                    soffice, "--headless", "--norestore", "--nologo", "--nofirststartwizard",
                    "-env:UserInstallation=" + Path(profile_dir).resolve().as_uri(),
                    "--convert-to", "pdf", "--outdir", outdir, os.path.abspath(input_path),
                ],
                capture_output=True, text=True, env=env, timeout=SOFFICE_TIMEOUT,
            )
        except subprocess.TimeoutExpired as error:
            raise EngineError(f"soffice 转换超时（>{SOFFICE_TIMEOUT} 秒）") from error
        produced = os.path.join(outdir, Path(input_path).stem + ".pdf")
        if r.returncode != 0 or not os.path.isfile(produced):
            raise EngineError(f"soffice 转换失败: {(r.stderr or r.stdout).strip() or '未知'}")
        shutil.move(produced, output_path)
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)
        shutil.rmtree(outdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# 编排
# ---------------------------------------------------------------------------

_IMPLS = {
    "wpscli": convert_with_wpscli,
    "word_mac": convert_with_office,
    "word_com": convert_with_office,
    "powerpoint_mac": convert_with_office,
    "powerpoint_com": convert_with_office,
    "soffice": convert_with_soffice,
}


def page_count(pdf_path):
    import fitz  # pypdf 对 Office 导出的 PDF 会刷 "Ignoring wrong pointing object" 噪音

    with fitz.open(pdf_path) as doc:
        return doc.page_count


def pdf_stats(pdf_path):
    """一次打开 PDF，取页数、可提取文本量与去重后的图片数，作为交付验收凭据。"""
    import fitz

    with fitz.open(pdf_path) as doc:
        text = 0
        xrefs = set()
        for page in doc:
            text += len(page.get_text().strip())
            for image in page.get_images(full=True):
                xrefs.add(image[0])
        return {"pages": doc.page_count, "text_chars": text, "images": len(xrefs)}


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
        if suffix in {".pptx", ".pptm", ".potx"}:
            return _zip_text_chars(path, ("ppt/slides/slide",), r"<a:t>([^<]*)</a:t>")
        if suffix in {".xlsx", ".xlsm"}:
            return _zip_text_chars(
                path, ("xl/sharedStrings.xml", "xl/worksheets/"), r"<t[^>]*>([^<]*)</t>")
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


def _check_pdf_output(source_path, produced_path, min_ratio=MIN_TEXT_RATIO):
    """产物文本量明显少于源文档时抛 EngineError，交由编排层降级下一引擎。

    同时返回产物指标（pages / text_chars / images / source_chars），
    让调用方一次拿到结果与验收数据。
    """
    stats = pdf_stats(produced_path)
    if stats["pages"] < 1:
        raise EngineError("输出 PDF 页数为 0")
    baseline = _source_text_chars(source_path)
    stats["source_chars"] = baseline
    if baseline is None or baseline < MIN_SOURCE_CHARS:
        return stats
    produced = stats["text_chars"]
    if produced < baseline * min_ratio:
        raise EngineError(
            f"输出 PDF 文本残缺：源文档 {baseline} 字，产物仅 {produced} 字"
            f"（{produced / baseline:.2%}，低于阈值 {min_ratio:.0%}），疑似引擎渲染不完整")
    stats["ratio"] = produced / baseline
    return stats


def convert(kind, input_path, output_path, engines):
    """按 engines 顺序逐个尝试。

    成功返回 (engine, stats, errors)，stats 含 pages / text_chars / images；
    全败返回 (None, None, errors)。
    """
    errors = []
    for i, engine in enumerate(engines):
        try:
            _prepare_output(output_path)
            _IMPLS[engine](kind, input_path, output_path)
            # wpscli 对复杂 Word 会报 success 却只画图不画字，必须比对源文本量；
            # 页数与指标也在这里一次算完，不再让调用方二次读 PDF。
            stats = _check_pdf_output(input_path, output_path)
            return engine, stats, errors
        except Exception as exc:  # 单引擎失败继续尝试下一个
            errors.append(f"{engine}: {exc}")
            nxt = engines[i + 1] if i + 1 < len(engines) else None
            _log(f"⚠️ {engine} 转换失败: {exc}" + (f" → 改用 {nxt}" if nxt else ""))
    return None, None, errors


def install_hint(kind):
    office = "Word" if kind == "word" else "PowerPoint"
    if IS_MAC:
        return (f"安装 WPS Office（登录 VIP 账号以启用 wpscli）、Microsoft {office}，"
                "或 brew install --cask libreoffice")
    if IS_WIN:
        return (f"安装 WPS Office（含 wpscli）、MS Office + pip install pywin32，"
                "或 winget install TheDocumentFoundation.LibreOffice")
    return "apt install libreoffice"


if __name__ == "__main__":
    # Windows COM 子进程入口：office_convert.py --com-child <word|ppt> <src> <dst>
    if len(sys.argv) == 5 and sys.argv[1] == "--com-child":
        try:
            _com_convert_inproc(sys.argv[2], sys.argv[3], sys.argv[4])
        except Exception as exc:
            sys.exit(f"COM 转换失败: {exc}")
        sys.exit(0)
    sys.exit("内部模块，请使用 doc_to_pdf.py / ppt_to_pdf.py")
