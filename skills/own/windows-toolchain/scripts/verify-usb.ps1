param(
    [Parameter(Mandatory = $true)][int]$DiskNumber,
    [Parameter(Mandatory = $true)][long]$ByteCount,
    [string]$ExpectedSha256 = '',
    [int]$HeadMB = 1
)

$ErrorActionPreference = 'Stop'
$Sector = 512
$Chunk = 16MB

function Fail([string]$m) { Write-Output ("VERIFY-FAIL: " + $m); exit 1 }

Add-Type -Namespace Raw -Name Io -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true, CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
public static extern System.IntPtr CreateFileW(string name, uint access, uint share, System.IntPtr sa, uint disp, uint flags, System.IntPtr templ);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool SetFilePointerEx(System.IntPtr h, long dist, out long newPtr, uint method);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool ReadFile(System.IntPtr h, System.IntPtr buf, uint n, out uint read, System.IntPtr ov);
[System.Runtime.InteropServices.DllImport("kernel32", SetLastError=true)]
public static extern bool CloseHandle(System.IntPtr h);
'@

$GENERIC_READ = [uint32]2147483648              # 0x80000000
$SHARE = [uint32]3
$OPEN_EXISTING = [uint32]3
$FLAGS = [uint32]2684354560                     # 0x20000000 NO_BUFFERING | 0x80000000 WRITE_THROUGH
$FILE_BEGIN = 0

if ($ByteCount % $Sector -ne 0) { Fail "ByteCount must be a multiple of $Sector" }

$path = '\\.\PhysicalDrive' + $DiskNumber
$h = [Raw.Io]::CreateFileW($path, $GENERIC_READ, $SHARE, [IntPtr]::Zero, $OPEN_EXISTING, $FLAGS, [IntPtr]::Zero)
if ($h -eq [IntPtr](-1)) { Fail ("CreateFile failed, Win32 error " + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()) }

$raw = [Runtime.InteropServices.Marshal]::AllocHGlobal($Chunk + $Sector)
$aligned = [IntPtr]($raw.ToInt64() + (($Sector - ($raw.ToInt64() % $Sector)) % $Sector))
$stage = New-Object byte[] $Chunk

try {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $newPtr = [long]0
    if (-not [Raw.Io]::SetFilePointerEx($h, 0, [ref]$newPtr, $FILE_BEGIN)) { Fail "seek failed" }

    $total = [long]0
    $head = New-Object byte[] 512
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $lastReport = [long]0
    while ($total -lt $ByteCount) {
        $rem = $ByteCount - $total
        $want = if ($rem -lt [long]$Chunk) { [int]$rem } else { $Chunk }
        $r = [uint32]0
        if (-not [Raw.Io]::ReadFile($h, $aligned, [uint32]$want, [ref]$r, [IntPtr]::Zero)) {
            Fail ("ReadFile failed at offset $total, Win32 error " + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error())
        }
        if ([long]$r -ne $want) { Fail ("short read at offset ${total}: wanted $want got $r") }
        [Runtime.InteropServices.Marshal]::Copy($aligned, $stage, 0, $want)
        if ($total -eq 0) { [Array]::Copy($stage, $head, 512) }
        [void]$sha.TransformBlock($stage, 0, $want, $null, 0)
        $total += $want
        if (($total - $lastReport) -ge 200MB) {
            $mbps = $total / 1MB / ($sw.Elapsed.TotalSeconds + 0.001)
            Write-Output ("  read " + [Math]::Round($total / 1MB, 0) + " MB / " + [Math]::Round($ByteCount / 1MB, 0) + " MB (" + [Math]::Round($mbps, 1) + " MB/s)")
            $lastReport = $total
        }
    }
    [void]$sha.TransformFinalBlock((New-Object byte[] 0), 0, 0)
    $digest = ([BitConverter]::ToString($sha.Hash) -replace '-', '').ToLower()
    $sw.Stop()

    Write-Output ("ReadBytes=$total seconds=" + [Math]::Round($sw.Elapsed.TotalSeconds, 1))
    Write-Output ("USB_SHA256_FIRST_" + $total + "_BYTES=" + $digest)

    # MBR / hybrid-boot checks
    $sig = ('{0:x2}{1:x2}' -f $head[510], $head[511])
    Write-Output ("MBR_BootSignature=$sig")
    $bs = [System.Text.Encoding]::ASCII.GetString($head, 3, 8)
    Write-Output ("OEM_BPB_ID='" + $bs + "'")
    $isoOff = [Array]::IndexOf($head, [byte]0x45)
    $text = [System.Text.Encoding]::ASCII.GetString($head)
    foreach ($marker in @('CD001', 'BEVOL', 'EL TORITO')) { if ($text -match $marker) { Write-Output ("MBR_marker: $marker") } }
    for ($e = 0; $e -lt 4; $e++) {
        $o = 446 + ($e * 16)
        $t = '{0:x2}' -f $head[$o + 4]
        $lba = [BitConverter]::ToUInt32($head, $o + 8)
        $secs = [BitConverter]::ToUInt32($head, $o + 12)
        if ($t -ne '00') { Write-Output ("MBREntry$e type=0x$t startLba=$lba sectors=$secs") }
    }

    if ($ExpectedSha256) {
        if ($digest -eq $ExpectedSha256.ToLower()) { Write-Output "MATCH: USB content equals the verified ISO." }
        else { Write-Output ("MISMATCH! expected=" + $ExpectedSha256); exit 2 }
    }
} finally {
    [Runtime.InteropServices.Marshal]::FreeHGlobal($raw)
    [Raw.Io]::CloseHandle($h) | Out-Null
}
