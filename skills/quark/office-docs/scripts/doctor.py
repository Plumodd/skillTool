#!/usr/bin/env python3
"""docx skill 环境探测工具

在任务开始时运行一次，输出当前环境的能力清单（JSON），
Agent 据此选择执行路径，避免反复试错消耗 token。

用法：
  python scripts/doctor.py

退出码：
  0 = 核心依赖就绪
  1 = 缺少关键包（lxml / python-docx），需先安装 requirements.txt
"""

import json
import platform
import shutil
import subprocess
import sys


def _sh(cmd, **kw):
    """Run a shell command, return (stdout, stderr, returncode) or None on error."""
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, timeout=15, **kw
        )
        return r.stdout.strip(), r.stderr.strip(), r.returncode
    except Exception:
        return None


def _pkg(name, import_as=None):
    """Check if a Python package is importable."""
    mod = import_as or name
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def _bin(name):
    """Check if a binary is available in PATH."""
    return shutil.which(name) is not None


# ---------- .doc conversion probing ----------

def probe_doc_mac():
    """macOS .doc conversion paths."""
    result = {"textutil": False, "soffice": False, "soffice_path": None}

    out = _sh(["textutil", "-info", "/dev/null"])
    if out is not None:
        result["textutil"] = True

    for path in [
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        "/usr/local/bin/soffice",
        "/opt/homebrew/bin/soffice",
    ]:
        if _sh([path, "--version"]) is not None:
            result["soffice"] = True
            result["soffice_path"] = path
            break

    if not result["soffice"] and _bin("soffice"):
        result["soffice"] = True
        result["soffice_path"] = "soffice"

    return result


def probe_doc_win():
    """Windows .doc conversion paths."""
    result = {
        "word_com": False,
        "wps_com": False,
        "soffice": False,
        "soffice_path": None,
        "powershell_available": True,
        "constrained_mode": False,
    }

    # Word COM via PowerShell
    out = _sh([
        "powershell", "-NoProfile", "-NonInteractive", "-Command",
        "try { $w = New-Object -ComObject Word.Application; "
        "$w.Quit(); Write-Output 'ok' } catch { Write-Output $_.Exception.Message }"
    ])
    if out is not None and out[0] == "ok":
        result["word_com"] = True
    elif out is not None and ("constrained" in out[0].lower() or "constrained" in out[1].lower()):
        result["constrained_mode"] = True

    # WPS COM
    out = _sh([
        "powershell", "-NoProfile", "-NonInteractive", "-Command",
        "try { $w = New-Object -ComObject Kwps.Application; "
        "$w.Quit(); Write-Output 'ok' } catch { Write-Output $_.Exception.Message }"
    ])
    if out is not None and out[0] == "ok":
        result["wps_com"] = True

    # LibreOffice on Windows
    for path in [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]:
        if _sh([path, "--version"]) is not None:
            result["soffice"] = True
            result["soffice_path"] = path
            break

    if not result["soffice"] and _bin("soffice"):
        result["soffice"] = True
        result["soffice_path"] = "soffice"

    return result


# ---------- PDF rendering probing ----------

def probe_pdf():
    """PDF rendering capability (cross-platform)."""
    result = {
        "pymupdf": False,
        "pandoc": False,
    }

    if _pkg("fitz"):
        result["pymupdf"] = True

    if _bin("pandoc"):
        result["pandoc"] = True

    return result


# ---------- Python packages & Node ----------

def probe_packages():
    """Check all relevant Python packages and Node.js."""
    result = {}
    for name, mod in [
        ("python-docx", "docx"),
        ("lxml", None),
        ("defusedxml", None),
        ("openpyxl", None),
        ("matplotlib", None),
        ("pillow", "PIL"),
    ]:
        result[name] = _pkg(name, mod)
    result["node"] = _bin("node")
    result["npm"] = _bin("npm")
    return result


# ---------- Main ----------

def main():
    is_win = platform.system() == "Windows"

    # .doc conversion
    doc_tools = probe_doc_win() if is_win else probe_doc_mac()

    # PDF rendering
    pdf = probe_pdf()

    # Packages
    pkgs = probe_packages()

    # Build report
    report = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "python": sys.version.split()[0],
        },
        "doc_conversion": doc_tools,
        "pdf_rendering": pdf,
        "packages": pkgs,
        "summary": {
            "doc_conversion_available": any(
                v for k, v in doc_tools.items()
                if isinstance(v, bool) and v
            ),
            "pdf_rendering_available": pdf["pymupdf"],
            "core_packages_ok": pkgs.get("lxml", False) and pkgs.get("python-docx", False),
        },
    }

    print(json.dumps(report, indent=2, ensure_ascii=False))

    # Exit code
    if not report["summary"]["core_packages_ok"]:
        print("\n[doctor] WARNING: Missing core packages (lxml or python-docx). "
              "Run: pip install -r requirements.txt", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
