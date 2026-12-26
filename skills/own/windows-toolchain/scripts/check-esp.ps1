param([Parameter(Mandatory = $true)][int]$DiskNumber, [long]$EspOffset = 4327424, [int]$EspBytes = 5242880)

$ErrorActionPreference = 'Stop'
$Sector = 512

Add-Type -Namespace Raw -Name Io2 -MemberDefinition @'
[DllImport("kernel32", SetLastError=true, CharSet=CharSet.Unicode)]
public static extern IntPtr CreateFileW(string n, uint a, uint s, IntPtr sa, uint d, uint f, IntPtr t);
[DllImport("kernel32", SetLastError=true)]
public static extern bool SetFilePointerEx(IntPtr h, long dist, out long np, uint m);
[DllImport("kernel32", SetLastError=true)]
public static extern bool ReadFile(IntPtr h, IntPtr b, uint n, out uint r, IntPtr o);
[DllImport("kernel32", SetLastError=true)]
public static extern bool CloseHandle(IntPtr h);
'@

$h = [Raw.Io2]::CreateFileW('\\.\PhysicalDrive' + $DiskNumber, [uint32]2147483648, 3, [IntPtr]::Zero, 3, [uint32]2684354560, [IntPtr]::Zero)
if ($h -eq [IntPtr](-1)) { Write-Output 'CREATEFILE_FAILED'; exit 1 }
$buf = [Runtime.InteropServices.Marshal]::AllocHGlobal($EspBytes + $Sector)
$al = [IntPtr]($buf.ToInt64() + (($Sector - ($buf.ToInt64() % $Sector)) % $Sector))
try {
    $np = [long]0
    if (-not [Raw.Io2]::SetFilePointerEx($h, $EspOffset, [ref]$np, 0)) { Write-Output 'SEEK_FAILED'; exit 1 }
    $r = [uint32]0
    if (-not [Raw.Io2]::ReadFile($h, $al, [uint32]$EspBytes, [ref]$r, [IntPtr]::Zero)) { Write-Output 'READ_FAILED'; exit 1 }
    $arr = New-Object byte[] ([int]$r)
    [Runtime.InteropServices.Marshal]::Copy($al, $arr, 0, [int]$r)
    Write-Output ("EspBytesRead=" + $r)

    $oem = [Text.Encoding]::GetEncoding(28591).GetString($arr)
    foreach ($n in @('FAT32', 'BOOTX64', 'grubx64', 'BOOT.CSV', 'MINT', 'System Volume Information')) {
        if ($oem.Contains($n)) { Write-Output ("ASCII_HIT: " + $n) }
    }
    $u16 = [Text.Encoding]::Unicode.GetString($arr)
    foreach ($n in @('BOOTX64.EFI', 'grubx64.efi', 'Microsoft', 'EFI', 'BOOT')) {
        if ($u16.Contains($n)) { Write-Output ("UTF16_HIT: " + $n) }
    }
    # BPB check at ESP start
    $oemId = [Text.Encoding]::ASCII.GetString($arr, 3, 8)
    Write-Output ("ESP_OEM_ID='" + ($oemId -replace '[^\x20-\x7E]', '?') + "'")
} finally {
    [Runtime.InteropServices.Marshal]::FreeHGlobal($buf)
    [Raw.Io2]::CloseHandle($h) | Out-Null
}
