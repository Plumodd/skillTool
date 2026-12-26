param(
    [Parameter(Mandatory = $true)][int]$DiskNumber,
    [Parameter(Mandatory = $true)][string]$IsoPath,
    [Parameter(Mandatory = $true)][string]$ExpectedModel,
    [Parameter(Mandatory = $true)][string]$ExpectedSerial,
    [Parameter(Mandatory = $true)][long]$ExpectedSizeBytes,
    [Parameter(Mandatory = $true)][string]$Passphrase,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$Sector = 512
$Chunk = 16MB   # must be a multiple of $Sector

function Fail([string]$m) { Write-Output ("ABORT: " + $m); exit 1 }

# ---------- 1. target identity guard ----------
$disk = Get-CimInstance Win32_DiskDrive -Filter "Index=$DiskNumber"
if (-not $disk) { Fail "disk $DiskNumber not found" }
Write-Output ("Target: Index=$DiskNumber Model='" + $disk.Model.Trim() + "' Serial='" + $disk.SerialNumber + "'")
Write-Output ("        Size=" + $disk.Size + " Interface=" + $disk.InterfaceType + " Media=" + $disk.MediaType + " Partitions=" + $disk.Partitions)

if ($disk.Model -notmatch [regex]::Escape($ExpectedModel)) { Fail "model mismatch (expected '$ExpectedModel', got '" + $disk.Model + "')" }
if ($disk.SerialNumber -ne $ExpectedSerial) { Fail "serial mismatch (expected '$ExpectedSerial')" }
if ([long]$disk.Size -ne $ExpectedSizeBytes) { Fail "size mismatch (expected $ExpectedSizeBytes)" }
if ($disk.InterfaceType -ne 'USB') { Fail "disk is not on a USB bus" }
if ($Passphrase -ne 'WIPE-IT') { Fail "passphrase is not WIPE-IT" }

# ---------- 2. refuse any disk that hosts mounted Windows volumes or the OS ----------
$partitions = @(Get-Partition -ErrorAction SilentlyContinue)
$disksWithDriveLetters = @($partitions | Where-Object { $_.DriveLetter } | ForEach-Object { $_.DiskNumber } | Sort-Object -Unique)
$targetPartitions = @($partitions | Where-Object { $_.DiskNumber -eq $DiskNumber })
Write-Output ("Disks with mounted drive letters: " + ($disksWithDriveLetters -join ', '))
Write-Output ("Partitions found on target disk ${DiskNumber}: " + $targetPartitions.Count)
if ($disksWithDriveLetters -contains $DiskNumber) { Fail "disk $DiskNumber hosts mounted Windows volumes - refusing" }

$gd = Get-Disk -Number $DiskNumber
if ($gd.IsBoot -or $gd.IsSystem) { Fail "disk $DiskNumber is a boot/system disk - refusing" }
if ($gd.OperationalStatus -ne 'Online') { Fail ("disk $DiskNumber is not Online (" + $gd.OperationalStatus + ")") }
Write-Output "Safety guards passed."

# ---------- 3. iso sanity ----------
$iso = Get-Item $IsoPath
$isoLen = [long]$iso.Length
if ($isoLen % $Sector -ne 0) { Fail "ISO length not a multiple of sector size" }
if ($isoLen -ge [long]$disk.Size) { Fail "ISO larger than target disk" }
Write-Output ("ISO: " + $iso.FullName + " size=$isoLen")
if ($DryRun) { Write-Output "DRYRUN: no write performed."; exit 0 }

# ---------- 4. raw disk write ----------
Add-Type -Namespace Raw -Name Io -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true, CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
public static extern System.IntPtr CreateFileW(string name, uint access, uint share, System.IntPtr sa, uint disp, uint flags, System.IntPtr templ);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool SetFilePointerEx(System.IntPtr h, long dist, out long newPtr, uint method);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool WriteFile(System.IntPtr h, System.IntPtr buf, uint n, out uint written, System.IntPtr ov);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool FlushFileBuffers(System.IntPtr h);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool CloseHandle(System.IntPtr h);
'@

$ACCESS = [uint32]3221225472   # 0x80000000 GENERIC_READ | 0x40000000 GENERIC_WRITE
$SHARE = [uint32]3             # FILE_SHARE_READ | FILE_SHARE_WRITE
$OPEN_EXISTING = [uint32]3
$FLAGS = [uint32]2684354560    # 0x20000000 FILE_FLAG_NO_BUFFERING | 0x80000000 FILE_FLAG_WRITE_THROUGH
$FILE_BEGIN = 0

# sector-aligned unmanaged staging buffer
$raw = [Runtime.InteropServices.Marshal]::AllocHGlobal($Chunk + $Sector)
$aligned = [IntPtr]($raw.ToInt64() + (($Sector - ($raw.ToInt64() % $Sector)) % $Sector))

$path = '\\.\PhysicalDrive' + $DiskNumber
$h = [Raw.Io]::CreateFileW($path, $ACCESS, $SHARE, [IntPtr]::Zero, $OPEN_EXISTING, $FLAGS, [IntPtr]::Zero)
try {
    if ($h -eq [IntPtr](-1)) { Fail ("CreateFile failed, Win32 error " + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()) }
    Write-Output ("Opened " + $path + " NO_BUFFERING|WRITE_THROUGH; aligned buffer at " + $aligned)

    $stage = New-Object byte[] $Chunk
    $totalSectors = [long]$disk.Size / $Sector
    $newPtr = [long]0

    # ---- 4a. erase trailing backup GPT so no stale partition table survives ----
    $tailBytes = 4096 * $Sector           # 2 MB at the very end of the disk
    $tailOffset = ($totalSectors * $Sector) - $tailBytes
    if (-not [Raw.Io]::SetFilePointerEx($h, $tailOffset, [ref]$newPtr, $FILE_BEGIN)) { Fail "seek to tail failed" }
    $stageOffset = [long]0
    while ($stageOffset -lt $tailBytes) {
        $tRem = $tailBytes - $stageOffset
        $n = if ($tRem -lt [long]$Chunk) { [int]$tRem } else { $Chunk }
        [Array]::Clear($stage, 0, $n)
        [Runtime.InteropServices.Marshal]::Copy($stage, 0, $aligned, $n)
        $w = [uint32]0
        if (-not [Raw.Io]::WriteFile($h, $aligned, [uint32]$n, [ref]$w, [IntPtr]::Zero)) {
            Fail ("tail zero-write failed, Win32 error " + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error())
        }
        $stageOffset += $w
    }
    Write-Output ("Cleared trailing " + [Math]::Round($stageOffset / 1MB, 1) + " MB (old backup partition table)")

    # ---- 4b. write the ISO from sector 0 ----
    $fs = [System.IO.File]::OpenRead($iso.FullName)
    $written = [long]0
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $lastReport = [long]0
    try {
        if (-not [Raw.Io]::SetFilePointerEx($h, 0, [ref]$newPtr, $FILE_BEGIN)) { Fail "seek to 0 failed" }
        while ($written -lt $isoLen) {
            $remaining = $isoLen - $written
            $want = if ($remaining -lt [long]$Chunk) { [int]$remaining } else { $Chunk }
            $off = 0
            while ($off -lt $want) {
                $n = $fs.Read($stage, $off, $want - $off)
                if ($n -le 0) { Fail "unexpected EOF reading ISO at offset $written" }
                $off += $n
            }
            [Runtime.InteropServices.Marshal]::Copy($stage, 0, $aligned, $want)
            $w = [uint32]0
            if (-not [Raw.Io]::WriteFile($h, $aligned, [uint32]$want, [ref]$w, [IntPtr]::Zero)) {
                Fail ("WriteFile failed at offset $written, Win32 error " + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error())
            }
            if ([long]$w -ne $want) { Fail ("short write: asked $want got $w") }
            $written += $want
            if (($written - $lastReport) -ge 200MB) {
                $mbps = $written / 1MB / ($sw.Elapsed.TotalSeconds + 0.001)
                Write-Output ("  " + [Math]::Round($written / 1MB, 0) + " MB / " + [Math]::Round($isoLen / 1MB, 0) + " MB   (" + [Math]::Round($mbps, 1) + " MB/s, " + [Math]::Round($sw.Elapsed.TotalSeconds, 0) + "s)")
                $lastReport = $written
            }
        }
    } finally {
        $fs.Dispose()
    }
    if (-not [Raw.Io]::FlushFileBuffers($h)) { Fail "flush failed" }
    $sw.Stop()
    Write-Output ("WRITE_OK bytes=$written seconds=" + [Math]::Round($sw.Elapsed.TotalSeconds, 1))
} finally {
    [Runtime.InteropServices.Marshal]::FreeHGlobal($raw)
    if ($h -ne [IntPtr](-1)) { [Raw.Io]::CloseHandle($h) | Out-Null }
}
