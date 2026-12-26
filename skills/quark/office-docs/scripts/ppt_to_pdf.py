#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PPT/PPTX 转 PDF 工具

转换策略（引擎优先级 MS Office > WPS > LibreOffice，逐级回退；
全部缺失时由调用方回退截图方式）：
  macOS   : Microsoft PowerPoint (AppleScript 原生导出) → WPS (wpsoffice 命令行)
            → LibreOffice (soffice) → Keynote (AppleScript 导出)
  Windows : PowerPoint COM (pywin32/comtypes, 需已装 MS Office)
            → WPS COM (KWPP.Application, 需已装 WPS) → LibreOffice (soffice.exe)
  Linux   : WPS (wpp --convert-to) → LibreOffice (soffice)

提供三个子命令：
  detect      - 检测当前平台可用的转换引擎，输出 JSON
  convert     - 转换 PPT/PPTX 为 PDF；无可用引擎时以退出码 3 结束，
                提示调用方回退截图方式（截图后用 from-images 合成）
  from-images - 将逐页截图（目录内图片按自然序排序）合成为 PDF，
                作为无转换引擎时的截图回退兜底
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# 无可用转换引擎时的约定退出码，调用方据此回退截图方式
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


def has_keynote():
    """macOS 上检测 Keynote 是否安装（可打开 pptx 并导出 PDF）"""
    return IS_MAC and os.path.isdir("/Applications/Keynote.app")


def has_powerpoint_com():
    """Windows 上检测 PowerPoint COM 自动化是否可用（需 MS Office + pywin32/comtypes）"""
    if not IS_WIN:
        return False
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        try:
            import comtypes.client  # noqa: F401
        except ImportError:
            return False
    # 通过注册表确认 PowerPoint 已安装
    try:
        import winreg

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "PowerPoint.Application")
        return True
    except OSError:
        return False


def has_powerpoint_mac():
    """macOS 上检测 Microsoft PowerPoint 是否安装（AppleScript 原生导出）"""
    return IS_MAC and os.path.isdir("/Applications/Microsoft PowerPoint.app")


def has_wps_com():
    """Windows 上检测 WPS 演示 COM 自动化是否可用（需 WPS + pywin32/comtypes）"""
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

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "KWPP.Application")
        return True
    except OSError:
        return False


def find_wps_cli():
    """查找 WPS 演示命令行入口（wpp --convert-to pdf，语法同 soffice）。

    macOS 是同一个 wpsoffice 二进制；Windows 走 COM，不返回 CLI。
    """
    if IS_MAC:
        cand = "/Applications/wpsoffice.app/Contents/MacOS/wpsoffice"
        return cand if os.path.isfile(cand) else None
    if not IS_WIN:
        return shutil.which("wpp") or shutil.which("wps") or shutil.which("wps-office")
    return None


def detect_engines():
    """按平台优先级返回可用引擎列表：MS Office > WPS > LibreOffice > Keynote"""
    engines = []
    if IS_WIN:
        if has_powerpoint_com():
            engines.append("powerpoint_com")
        if has_wps_com():
            engines.append("wps_com")
    elif IS_MAC:
        if has_powerpoint_mac():
            engines.append("powerpoint_mac")
        if find_wps_cli():
            engines.append("wps_cli")
    else:
        if find_wps_cli():
            engines.append("wps_cli")
    if find_soffice():
        engines.append("soffice")
    if has_keynote():
        engines.append("keynote")
    return engines


# ---------------------------------------------------------------------------
# 各引擎转换实现
# ---------------------------------------------------------------------------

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


_POWERPOINT_MAC_SCPT = '''
on run argv
    set inPath to item 1 of argv
    set outPath to item 2 of argv
    set outHFS to (POSIX file outPath) as string
    tell application "Microsoft PowerPoint"
        open (POSIX file inPath)
        delay 2
        save active presentation in outHFS as save as PDF
        delay 2
        close active presentation saving no
    end tell
end run
'''


def convert_with_powerpoint_mac(input_path, output_path):
    """macOS Microsoft PowerPoint AppleScript 原生导出（保真度最高）"""
    src, dst = os.path.abspath(input_path), os.path.abspath(output_path)
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    proc = subprocess.run(
        ["osascript", "-", src, dst],
        input=_POWERPOINT_MAC_SCPT, capture_output=True, text=True, timeout=600,
    )
    if proc.returncode != 0 or not os.path.isfile(dst):
        raise RuntimeError(f"PowerPoint AppleScript 导出失败: {proc.stderr.strip()}")


def convert_with_wps_com(input_path, output_path):
    """Windows WPS 演示 COM 自动化转换（KWPP.Application，接口与 PowerPoint COM 兼容）"""
    PP_SAVE_AS_PDF = 32
    src = os.path.abspath(input_path)
    dst = os.path.abspath(output_path)

    try:
        import win32com.client as com_client

        app = com_client.Dispatch("KWPP.Application")
    except ImportError:
        import comtypes.client as com_client

        app = com_client.CreateObject("KWPP.Application")

    deck = None
    try:
        deck = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
        deck.SaveAs(dst, PP_SAVE_AS_PDF)
    finally:
        if deck is not None:
            deck.Close()
        app.Quit()

    if not os.path.isfile(dst):
        raise RuntimeError("WPS COM 转换失败: 未生成输出文件")


def convert_with_wps_cli(input_path, output_path):
    """WPS 命令行转换（wpp --convert-to pdf，语法同 soffice）"""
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


def convert_with_keynote(input_path, output_path):
    """macOS Keynote 打开 pptx 并导出 PDF（AppleScript）"""
    script = '''
on run argv
    set inFile to POSIX file (item 1 of argv)
    set outFile to POSIX file (item 2 of argv)
    tell application "Keynote"
        set doc to open inFile
        export doc to outFile as PDF
        close doc saving no
    end tell
end run
'''
    proc = subprocess.run(
        ["osascript", "-", os.path.abspath(input_path), os.path.abspath(output_path)],
        input=script, capture_output=True, text=True, timeout=600,
    )
    if proc.returncode != 0 or not os.path.isfile(output_path):
        raise RuntimeError(f"Keynote 导出失败: {proc.stderr.strip()}")


def convert_with_powerpoint_com(input_path, output_path):
    """Windows PowerPoint COM 自动化转换（保真度最高）"""
    PP_SAVE_AS_PDF = 32
    src = os.path.abspath(input_path)
    dst = os.path.abspath(output_path)

    try:
        import win32com.client as com_client

        app = com_client.Dispatch("PowerPoint.Application")
    except ImportError:
        import comtypes.client as com_client

        app = com_client.CreateObject("PowerPoint.Application")

    deck = None
    try:
        deck = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
        deck.SaveAs(dst, PP_SAVE_AS_PDF)
    finally:
        if deck is not None:
            deck.Close()
        app.Quit()

    if not os.path.isfile(dst):
        raise RuntimeError("PowerPoint COM 转换失败: 未生成输出文件")


ENGINE_IMPLS = {
    "powerpoint_com": convert_with_powerpoint_com,
    "powerpoint_mac": convert_with_powerpoint_mac,
    "wps_com": convert_with_wps_com,
    "wps_cli": convert_with_wps_cli,
    "soffice": convert_with_soffice,
    "keynote": convert_with_keynote,
}


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def _install_hint():
    if IS_MAC:
        return ("安装 Microsoft PowerPoint（保真度最高）或 WPS，"
                "或 brew install --cask libreoffice")
    if IS_WIN:
        return ("pip install pywin32 (已装 MS Office 时) 或 安装 WPS, 或 "
                "winget install TheDocumentFoundation.LibreOffice")
    return "apt install libreoffice (或安装 WPS)"


def cmd_detect():
    engines = detect_engines()
    print(json.dumps({
        "platform": platform.system(),
        "engines": engines,
        "fallback": "screenshot" if not engines else None,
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
            "fallback": "请回退截图方式: 逐页截图后运行 "
                        "`python scripts/ppt_to_pdf.py from-images <截图目录> <输出.pdf>`",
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
        "fallback": "请回退截图方式: 逐页截图后运行 "
                    "`python scripts/ppt_to_pdf.py from-images <截图目录> <输出.pdf>`",
    }, ensure_ascii=False))
    sys.exit(EXIT_NO_ENGINE)


def _page_count(pdf_path):
    from pypdf import PdfReader

    return len(PdfReader(pdf_path).pages)


def _natural_key(name):
    """自然序排序键，保证 slide-2 排在 slide-10 之前"""
    return [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", name)]


def cmd_from_images(images_dir, output_path):
    from PIL import Image

    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
    names = sorted(
        (n for n in os.listdir(images_dir) if os.path.splitext(n)[1].lower() in exts),
        key=_natural_key,
    )
    if not names:
        print(f"错误: 目录中没有图片: {images_dir}", file=sys.stderr)
        sys.exit(1)

    pages = []
    for name in names:
        img = Image.open(os.path.join(images_dir, name))
        if img.mode != "RGB":
            img = img.convert("RGB")
        pages.append(img)

    pages[0].save(output_path, save_all=True, append_images=pages[1:])
    print(json.dumps({
        "status": "ok", "engine": "screenshot_fallback",
        "output": os.path.abspath(output_path), "pages": len(pages),
        "images": names,
    }, ensure_ascii=False))


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def _build_parser():
    top = argparse.ArgumentParser(description="PPT/PPTX 转 PDF 工具")
    sub = top.add_subparsers(dest="command", required=True)

    sub.add_parser("detect", help="检测当前平台可用的转换引擎")

    p_convert = sub.add_parser("convert", help="转换 PPT/PPTX 为 PDF")
    p_convert.add_argument("input", help="输入 .ppt/.pptx 文件路径")
    p_convert.add_argument("output", help="输出 PDF 文件路径")

    p_images = sub.add_parser("from-images", help="将逐页截图合成为 PDF（截图回退）")
    p_images.add_argument("images_dir", help="截图目录（按文件名自然序合成）")
    p_images.add_argument("output", help="输出 PDF 文件路径")

    return top


if __name__ == "__main__":
    args = _build_parser().parse_args()

    if args.command == "detect":
        cmd_detect()
    elif args.command == "convert":
        cmd_convert(args.input, args.output)
    elif args.command == "from-images":
        cmd_from_images(args.images_dir, args.output)
