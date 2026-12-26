#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOC/DOCX 转 PDF 工具

转换策略（引擎优先级 MS Office > WPS > LibreOffice，逐级回退）：
  Windows : Word COM (pywin32/comtypes, 需已装 MS Office, 排版 100% 还原)
            → WPS COM (KWPS.Application, 需已装 WPS)
            → LibreOffice (soffice.exe, 存在字体替换导致的排版偏移风险)
  macOS   : Microsoft Word (AppleScript 原生导出, 排版保真度最高)
            → WPS (wpsoffice 命令行, best-effort)
            → LibreOffice (soffice)
  Linux   : WPS (wps --convert-to) → LibreOffice (soffice)

背景：LibreOffice 的 DOCX 导入滤镜按本机字体 metrics 重新排版，Windows 上
CJK 字体替换（如 PingFang SC → SimSun）会导致 tab 制表位、下划线填空线、
多栏等基于宽度的布局全部偏移。Word COM 直接用 Word 排版引擎导出，无此问题。

提供两个子命令：
  detect  - 检测当前平台可用的转换引擎，输出 JSON
  convert - 转换 DOC/DOCX 为 PDF；无可用引擎时以退出码 3 结束
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
import tempfile

# 无可用转换引擎时的约定退出码
EXIT_NO_ENGINE = 3

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"


# ---------------------------------------------------------------------------
# 引擎探测
# ---------------------------------------------------------------------------

def find_soffice():
    """查找 LibreOffice 可执行文件，找不到返回 None"""
    exe = shutil.which("soffice")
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
        candidates = ["/usr/bin/soffice", "/usr/local/bin/soffice"]

    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def has_word_com():
    """Windows 上检测 Word COM 自动化是否可用（需 MS Office + pywin32/comtypes）"""
    if not IS_WIN:
        return False
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        try:
            import comtypes.client  # noqa: F401
        except ImportError:
            return False
    # 通过注册表确认 Word 已安装
    try:
        import winreg

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Word.Application")
        return True
    except OSError:
        return False


def has_word_mac():
    """macOS 上检测 Microsoft Word 是否安装（AppleScript 原生导出）"""
    return IS_MAC and os.path.isdir("/Applications/Microsoft Word.app")


def has_wps_com():
    """Windows 上检测 WPS COM 自动化是否可用（需 WPS + pywin32/comtypes）"""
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

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "KWPS.Application")
        return True
    except OSError:
        return False


def find_wps_cli(kind="doc"):
    """查找 WPS 命令行入口（支持 --convert-to pdf，语法同 soffice）。

    kind: doc 用 wps，ppt 用 wpp（仅 Linux 区分；macOS 是同一个 wpsoffice 二进制）。
    Windows 走 COM，不返回 CLI。
    """
    if IS_MAC:
        cand = "/Applications/wpsoffice.app/Contents/MacOS/wpsoffice"
        return cand if os.path.isfile(cand) else None
    if not IS_WIN:
        return shutil.which("wpp" if kind == "ppt" else "wps") or shutil.which("wps-office")
    return None


def detect_engines():
    """按平台优先级返回可用引擎列表：MS Office > WPS > LibreOffice"""
    engines = []
    if IS_WIN:
        if has_word_com():
            engines.append("word_com")
        if has_wps_com():
            engines.append("wps_com")
    elif IS_MAC:
        if has_word_mac():
            engines.append("word_mac")
        if find_wps_cli():
            engines.append("wps_cli")
    else:
        if find_wps_cli():
            engines.append("wps_cli")
    if find_soffice():
        engines.append("soffice")
    return engines


# ---------------------------------------------------------------------------
# 各引擎转换实现
# ---------------------------------------------------------------------------

def convert_with_word_com(input_path, output_path):
    """Windows Word COM 自动化转换（排版保真度最高，无字体替换偏移）"""
    WD_EXPORT_FORMAT_PDF = 17
    src = os.path.abspath(input_path)
    dst = os.path.abspath(output_path)

    try:
        import win32com.client as com_client

        app = com_client.Dispatch("Word.Application")
    except ImportError:
        import comtypes.client as com_client

        app = com_client.CreateObject("Word.Application")

    app.Visible = False
    app.DisplayAlerts = 0

    doc = None
    try:
        doc = app.Documents.Open(src, ReadOnly=True, AddToRecentFiles=False)
        doc.ExportAsFixedFormat(
            OutputFileName=dst,
            ExportFormat=WD_EXPORT_FORMAT_PDF,
        )
    finally:
        if doc is not None:
            doc.Close(SaveChanges=False)
        app.Quit()

    if not os.path.isfile(dst):
        raise RuntimeError("Word COM 转换失败: 未生成输出文件")


_WORD_MAC_SCPT = '''
on run argv
    set inPath to item 1 of argv
    set outPath to item 2 of argv
    set outHFS to (POSIX file outPath) as string
    tell application "Microsoft Word"
        open (POSIX file inPath)
        delay 2
        save as active document file format format PDF file name outHFS
        delay 2
        close active document saving no
    end tell
end run
'''


def convert_with_word_mac(input_path, output_path):
    """macOS Microsoft Word AppleScript 原生导出（排版保真度最高，无字体替换偏移）"""
    src, dst = os.path.abspath(input_path), os.path.abspath(output_path)
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    proc = subprocess.run(
        ["osascript", "-", src, dst],
        input=_WORD_MAC_SCPT, capture_output=True, text=True, timeout=600,
    )
    if proc.returncode != 0 or not os.path.isfile(dst):
        raise RuntimeError(f"Word AppleScript 导出失败: {proc.stderr.strip()}")


def convert_with_wps_com(input_path, output_path):
    """Windows WPS COM 自动化转换（KWPS.Application，接口与 Word COM 兼容）"""
    src = os.path.abspath(input_path)
    dst = os.path.abspath(output_path)

    try:
        import win32com.client as com_client

        app = com_client.Dispatch("KWPS.Application")
    except ImportError:
        import comtypes.client as com_client

        app = com_client.CreateObject("KWPS.Application")

    doc = None
    try:
        doc = app.Documents.Open(src, ReadOnly=True, AddToRecentFiles=False)
        try:
            doc.ExportAsFixedFormat(OutputFileName=dst, ExportFormat=17)
        except AttributeError:  # 个别 WPS 版本仅暴露 SaveAs
            doc.SaveAs(dst, 17)
    finally:
        if doc is not None:
            doc.Close(SaveChanges=False)
        app.Quit()

    if not os.path.isfile(dst):
        raise RuntimeError("WPS COM 转换失败: 未生成输出文件")


def convert_with_wps_cli(input_path, output_path):
    """WPS 命令行转换（wps --convert-to pdf，语法同 soffice）"""
    wps = find_wps_cli()
    outdir = os.path.dirname(os.path.abspath(output_path)) or "."
    proc = subprocess.run(
        [wps, "--convert-to", "pdf", "--outdir", outdir, os.path.abspath(input_path)],
        capture_output=True, text=True, timeout=600,
    )
    # WPS 与 soffice 一样固定输出 <输入文件名>.pdf 到 outdir，按需改名
    stem = os.path.splitext(os.path.basename(input_path))[0]
    produced = os.path.join(outdir, stem + ".pdf")
    if proc.returncode != 0 or not os.path.isfile(produced):
        raise RuntimeError(f"WPS 转换失败: {proc.stderr.strip() or proc.stdout.strip()}")
    if os.path.abspath(produced) != os.path.abspath(output_path):
        shutil.move(produced, output_path)


def convert_with_soffice(input_path, output_path):
    """LibreOffice headless 转换（macOS / Windows / Linux 通用）"""
    soffice = find_soffice()
    outdir = os.path.dirname(os.path.abspath(output_path)) or "."
    env = os.environ.copy()
    env["SAL_USE_VCLPLUGIN"] = "svp"
    # 使用独立 profile，避免与桌面 LibreOffice 实例的锁冲突
    profile_dir = tempfile.mkdtemp(prefix="lo_profile_")
    profile_url = "file:///" + profile_dir.replace("\\", "/").lstrip("/")

    proc = subprocess.run(
        [
            soffice, "--headless", "--norestore",
            "-env:UserInstallation=" + profile_url,
            "--convert-to", "pdf", "--outdir", outdir,
            os.path.abspath(input_path),
        ],
        capture_output=True, text=True, env=env, timeout=600,
    )
    shutil.rmtree(profile_dir, ignore_errors=True)

    # soffice 固定输出 <输入文件名>.pdf 到 outdir，按需改名到目标路径
    stem = os.path.splitext(os.path.basename(input_path))[0]
    produced = os.path.join(outdir, stem + ".pdf")
    if proc.returncode != 0 or not os.path.isfile(produced):
        raise RuntimeError(f"soffice 转换失败: {proc.stderr.strip() or proc.stdout.strip()}")
    if os.path.abspath(produced) != os.path.abspath(output_path):
        shutil.move(produced, output_path)


ENGINE_IMPLS = {
    "word_com": convert_with_word_com,
    "word_mac": convert_with_word_mac,
    "wps_com": convert_with_wps_com,
    "wps_cli": convert_with_wps_cli,
    "soffice": convert_with_soffice,
}


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def _install_hint():
    if IS_MAC:
        return ("安装 Microsoft Word（排版保真度最高）或 WPS，"
                "或 brew install --cask libreoffice")
    if IS_WIN:
        return ("pip install pywin32 (已装 MS Office 时, 排版保真度最高) 或 "
                "安装 WPS, 或 winget install TheDocumentFoundation.LibreOffice")
    return "apt install libreoffice (或安装 WPS)"


def cmd_detect():
    engines = detect_engines()
    warning = None
    if engines and engines[0] not in ("word_com", "word_mac"):
        warning = ("未检测到 MS Office 自动化, 将使用 "
                   f"{engines[0]}; LibreOffice/WPS 对中文文档存在字体替换导致的"
                   "排版偏移风险, 若本机已装 MS Office 请确认其自动化组件可用")
    print(json.dumps({
        "platform": platform.system(),
        "engines": engines,
        "warning": warning,
        "install_hint": None if engines else _install_hint(),
    }, ensure_ascii=False))


def cmd_convert(input_path, output_path):
    if not os.path.isfile(input_path):
        print(f"错误: 输入文件不存在: {input_path}", file=sys.stderr)
        sys.exit(1)

    engines = detect_engines()
    if not engines:
        print(json.dumps({
            "status": "no_conversion_engine",
            "platform": platform.system(),
            "install_hint": _install_hint(),
        }, ensure_ascii=False))
        sys.exit(EXIT_NO_ENGINE)

    errors = []
    for engine in engines:
        try:
            ENGINE_IMPLS[engine](input_path, output_path)
            pages = _page_count(output_path)
            if pages < 1:
                raise RuntimeError("输出 PDF 页数为 0")
            print(json.dumps({
                "status": "ok", "engine": engine,
                "output": os.path.abspath(output_path), "pages": pages,
            }, ensure_ascii=False))
            return
        except Exception as exc:  # 单引擎失败继续尝试下一个
            errors.append(f"{engine}: {exc}")

    print(json.dumps({
        "status": "all_engines_failed",
        "errors": errors,
        "install_hint": _install_hint(),
    }, ensure_ascii=False))
    sys.exit(EXIT_NO_ENGINE)


def _page_count(pdf_path):
    from pypdf import PdfReader

    return len(PdfReader(pdf_path).pages)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def _build_parser():
    top = argparse.ArgumentParser(description="DOC/DOCX 转 PDF 工具")
    sub = top.add_subparsers(dest="command", required=True)

    sub.add_parser("detect", help="检测当前平台可用的转换引擎")

    p_convert = sub.add_parser("convert", help="转换 DOC/DOCX 为 PDF")
    p_convert.add_argument("input", help="输入 .doc/.docx 文件路径")
    p_convert.add_argument("output", help="输出 PDF 文件路径")

    return top


if __name__ == "__main__":
    args = _build_parser().parse_args()

    if args.command == "detect":
        cmd_detect()
    elif args.command == "convert":
        cmd_convert(args.input, args.output)
