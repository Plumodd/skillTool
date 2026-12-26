#!/usr/bin/env python3
"""Word 导出通道（docx skill 与 pdf skill 共用同一份实现，请勿单边修改）。

对外只暴露 export_word()：输入先复制到随机任务目录，绝不打开用户原文档；
所有进程都在 WordTask 的跨进程锁内运行，超时或异常均由 WordTask 精确回收，
不做 pkill / taskkill 这类按进程名的一刀切清理。

  macOS  : Word AppleScript（仅支持 PDF）
  Windows: PowerShell COM，PowerShell 受限语言模式下降级 VBScript
  Linux  : 无 Word 自动化
"""

import platform
import shutil
from pathlib import Path

from word_lifecycle import WORD_TIMEOUT, WordTask

_IS_MAC = platform.system() == "Darwin"
_IS_WIN = platform.system() == "Windows"

# ---- Word COM (Windows) ----

# 先交出 HWND 并等待父进程核验、加入 Job Object，再打开文档；失败也执行 Close/Quit。
_WORD_PS_TEMPLATE = r"""
$ErrorActionPreference = 'Stop'
$word = $null
$doc = $null
$owned = $false
try {{
    $word = New-Object -ComObject Word.Application
    Set-Content -LiteralPath '{identity}' -Encoding ASCII -Value "$($word.Hwnd),$($word.Documents.Count)"
    $deadline = (Get-Date).AddSeconds(10)
    while (-not (Test-Path -LiteralPath '{allow}')) {{
        if ((Get-Date) -gt $deadline) {{ throw 'Word ownership was not acknowledged' }}
        Start-Sleep -Milliseconds 50
    }}
    $owned = $true
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $doc = $word.Documents.Open('{input_abs}', $false, $true, $false)
    $doc.SaveAs2('{output_abs}', SAVE_FORMAT)
}} finally {{
    if ($null -ne $doc) {{
        try {{ $doc.Close([ref]0) }} catch {{ Write-Warning "Word document close failed: $_" }}
        try {{ [System.Runtime.Interopservices.Marshal]::FinalReleaseComObject($doc) | Out-Null }}
        catch {{ Write-Warning "Word document release failed: $_" }}
    }}
    if ($null -ne $word) {{
        try {{ if ($owned) {{ $word.Quit([ref]0) }} }} catch {{ Write-Warning "Word quit failed: $_" }}
        try {{ [System.Runtime.Interopservices.Marshal]::FinalReleaseComObject($word) | Out-Null }}
        catch {{ Write-Warning "Word application release failed: $_" }}
    }}
}}
"""
_WORD_PDF_PS = _WORD_PS_TEMPLATE.replace('SAVE_FORMAT', '17')
_WORD_HTML_PS = _WORD_PS_TEMPLATE.replace('SAVE_FORMAT', '8')
_WORD_DOCX_PS = _WORD_PS_TEMPLATE.replace('SAVE_FORMAT', '16')

# 源码只含 ASCII，中文路径通过 cscript 参数传入，不依赖本机 ANSI 编码。
_WORD_VBS = '''
On Error Resume Next
Dim objApp, objDoc, fs, receipt, started, owned, message
owned = False
Set objDoc = Nothing
Set objApp = CreateObject("Word.Application")
If Err.Number <> 0 Then
    WScript.Echo "Word creation failed: " & Err.Description
    WScript.Quit 1
End If
Err.Clear
Set fs = CreateObject("Scripting.FileSystemObject")
Set receipt = fs.CreateTextFile(WScript.Arguments(2), True, False)
receipt.WriteLine CStr(objApp.Hwnd) & "," & CStr(objApp.Documents.Count)
receipt.Close
If Err.Number <> 0 Then
    WScript.Echo "Word identity failed: " & Err.Description
    Set objApp = Nothing
    WScript.Quit 1
End If
started = Now
Do Until fs.FileExists(WScript.Arguments(3))
    If DateDiff("s", started, Now) > 10 Then
        WScript.Echo "Word ownership was not acknowledged"
        Set objApp = Nothing
        WScript.Quit 1
    End If
    WScript.Sleep 50
Loop
owned = True
Err.Clear
objApp.Visible = False
objApp.DisplayAlerts = 0
objApp.AutomationSecurity = 3
If Err.Number <> 0 Then
    message = Err.Description
    Cleanup
    WScript.Echo "Word configuration failed: " & message
    WScript.Quit 1
End If
Set objDoc = objApp.Documents.Open(WScript.Arguments(0), False, True, False)
If Err.Number <> 0 Then
    message = Err.Description
    Cleanup
    WScript.Echo "Word open failed: " & message
    WScript.Quit 1
End If
Err.Clear
objDoc.SaveAs2 WScript.Arguments(1), SAVE_FORMAT
If Err.Number <> 0 Then
    message = Err.Description
    Cleanup
    WScript.Echo "Word save failed: " & message
    WScript.Quit 1
End If
Cleanup
WScript.Quit 0

Sub Cleanup
    On Error Resume Next
    If Not objDoc Is Nothing Then objDoc.Close False
    Set objDoc = Nothing
    If owned Then objApp.Quit False
    Set objApp = Nothing
End Sub
'''

# ---- Word AppleScript (macOS) ----

# 文档完整路径属于随机任务副本；不借用用户原文档，也不依赖 active document。
_WORD_AS_PDF = """
set inFile to POSIX file "{input_abs}"
set outHFS to (POSIX file "{output_abs}") as string
with timeout of {timeout} seconds
    tell application "Microsoft Word"
        set theDoc to missing value
        try
            open inFile
            set theDoc to first document whose posix full name is "{input_abs}"
            save as theDoc file name outHFS file format format PDF
        on error originalMessage number originalNumber
            try
                my closeTaskDocuments("{input_abs}", "{output_abs}")
            end try
            error originalMessage number originalNumber
        end try
    end tell
end timeout
my closeTaskDocuments("{input_abs}", "{output_abs}")

on closeTaskDocuments(inputPath, outputPath)
    with timeout of 5 seconds
        tell application "Microsoft Word"
            -- Save As PDF 会改变文档名称，不能继续使用保存前的名称引用。
            repeat with candidate in (get documents)
                set candidatePath to posix full name of candidate
                if candidatePath is inputPath or candidatePath is outputPath then
                    close candidate saving no
                end if
            end repeat
        end tell
    end timeout
end closeTaskDocuments
"""


def _escape_applescript_path(p):
    """Escape a file path for safe embedding in AppleScript double-quoted strings."""
    return str(p).replace("\\", "\\\\").replace('"', '\\"')


def _output_path(input_path, output_format, output_dir):
    if output_format not in {"pdf", "html", "docx"}:
        raise ValueError(f"Word 不支持输出格式：{output_format}")
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{Path(input_path).stem}.{output_format}"
    if output_file.is_dir():
        raise RuntimeError(f"Word 输出文件路径实际为目录：{output_file}")
    return output_file


def _publish(task, output_file):
    if not task.output.is_file() or task.output.stat().st_size == 0:
        raise RuntimeError("Word 未生成有效输出文件")
    # 先确认 Word 已释放资源，再发布产物；清理失败不返回成功。
    task.finish()
    if task.format == "html":
        # Word HTML 伴随图片目录必须一起交付；已有目录不覆盖，避免破坏其他任务素材。
        companion = task.output.with_name(task.output.stem + "_files")
        if companion.is_dir():
            shutil.copytree(companion, output_file.with_name(companion.name))
    shutil.copy2(task.output, output_file)


def _export_windows(input_path, output_format, output_dir, use_vbs, timeout):
    output_file = _output_path(input_path, output_format, output_dir)
    with WordTask(input_path, output_format) as task:
        if use_vbs:
            script_file = task.input.parent / "convert.vbs"
            script = _WORD_VBS.replace(
                'SAVE_FORMAT', str({"pdf": 17, "html": 8, "docx": 16}[output_format]))
            script_file.write_text(script, encoding="ascii")
            command = ["cscript.exe", "//Nologo", str(script_file), str(task.input),
                       str(task.output), str(task.identity), str(task.allow)]
        else:
            script_map = {"pdf": _WORD_PDF_PS, "html": _WORD_HTML_PS, "docx": _WORD_DOCX_PS}
            values = {key: str(value).replace("'", "''") for key, value in {
                "input_abs": task.input, "output_abs": task.output,
                "identity": task.identity, "allow": task.allow}.items()}
            script_file = task.input.parent / "convert.ps1"
            # Windows PowerShell 对脚本编码使用 UTF-8 BOM，避免中文路径被当作 ANSI。
            script_file.write_text(script_map[output_format].format(**values), encoding="utf-8-sig")
            command = ["powershell", "-NoProfile", "-NonInteractive", "-File", str(script_file)]
        stdout, stderr, rc = task.run(command, timeout=timeout, creationflags=0x08000000)
        if rc != 0:
            raise RuntimeError(f"Word {'VBScript' if use_vbs else 'COM'} error: {stderr or stdout}")
        _publish(task, output_file)
    return str(output_file)


def _export_macos(input_path, output_format, output_dir, timeout):
    if output_format != "pdf":
        raise RuntimeError(f"Word AppleScript：不支持输出格式 {output_format}")
    output_file = _output_path(input_path, output_format, output_dir)
    with WordTask(input_path, output_format) as task:
        script = _WORD_AS_PDF.format(
            input_abs=_escape_applescript_path(task.input),
            output_abs=_escape_applescript_path(task.output),
            timeout=max(10, int(timeout)))
        stdout, stderr, rc = task.run(["osascript", "-e", script], timeout=timeout)
        if rc != 0:
            raise RuntimeError(f"Word AppleScript error: {stderr or stdout}")
        _publish(task, output_file)
    return str(output_file)


def export_word(input_path, output_format, output_dir, *, vbs=False, timeout=WORD_TIMEOUT):
    """用受管 Word 实例导出一个文档，返回产物路径。

    vbs 仅对 Windows 生效：PowerShell 处于 Constrained Language Mode 时改走 cscript。
    """
    if _IS_MAC:
        return _export_macos(input_path, output_format, output_dir, timeout)
    if _IS_WIN:
        return _export_windows(input_path, output_format, output_dir, vbs, timeout)
    raise RuntimeError("当前平台没有 Word 自动化通道")
