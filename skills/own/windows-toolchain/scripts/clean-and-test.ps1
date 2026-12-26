param(
    [Parameter(Mandatory = $true)][int]$DiskNumber,
    [string]$ExpectedModelPattern = '',
    [long]$ExpectedSizeBytes = 0,
    [switch]$ConfirmWipe
)

$ErrorActionPreference = 'Stop'

# ---- identity guard: verify the target before any destructive action ----
$d = Get-Disk -Number $DiskNumber
if (-not $d) { Write-Output "ABORT: disk $DiskNumber not found"; exit 1 }
if ($d.IsBoot -or $d.IsSystem) { Write-Output 'ABORT: disk is boot/system'; exit 1 }
if ($ExpectedModelPattern -and $d.FriendlyName -notlike "*$ExpectedModelPattern*") {
    Write-Output ('ABORT: unexpected disk model ' + $d.FriendlyName); exit 1
}
if ($ExpectedSizeBytes -gt 0 -and $d.Size -ne $ExpectedSizeBytes) {
    Write-Output ('ABORT: unexpected size ' + $d.Size); exit 1
}
Write-Output ("Guard OK: Disk $DiskNumber '" + $d.FriendlyName + "' size=" + $d.Size)

# ---- destructive gate: Clear-Disk erases all partitions, data and the partition table ----
if (-not $ConfirmWipe) {
    Write-Output 'ABORT: this script wipes the target disk. Re-run with -ConfirmWipe after the user has been warned and has confirmed the target.'
    exit 1
}

# ---- release any mounted volumes on it, then wipe the partition table ----
foreach ($p in (Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue)) {
    if ($p.DriveLetter) {
        Write-Output ("Removing drive letter " + $p.DriveLetter)
        Remove-PartitionAccessPath -DiskNumber $DiskNumber -PartitionNumber $p.PartitionNumber -AccessPath ($p.DriveLetter.ToString() + ':\') -ErrorAction SilentlyContinue
    }
}
Write-Output 'Running Clear-Disk (removes all partitions, data, and the partition table)...'
Clear-Disk -Number $DiskNumber -RemoveData -RemoveOEM -Confirm:$false
Start-Sleep -Seconds 2
$d2 = Get-Disk -Number $DiskNumber
Write-Output ('After clear: PartitionStyle=' + $d2.PartitionStyle + ' IsReadOnly=' + $d2.IsReadOnly + ' Health=' + $d2.HealthStatus)

# ---- exclusivity probe: can anyone open the raw disk with share mode 0? ----
Add-Type -Namespace Raw -Name Io3 -MemberDefinition @'
[DllImport("kernel32", SetLastError=true, CharSet=CharSet.Unicode)]
public static extern IntPtr CreateFileW(string n, uint a, uint s, IntPtr sa, uint d, uint f, IntPtr t);
[DllImport("kernel32", SetLastError=true)]
public static extern bool CloseHandle(IntPtr h);
'@
foreach ($mode in @(@('EXCLUSIVE(share=0)', [uint32]0), @('READ|WRITE share', [uint32]3))) {
    $h = [Raw.Io3]::CreateFileW('\\.\PhysicalDrive' + $DiskNumber, [uint32]3221225472, $mode[1], [IntPtr]::Zero, [uint32]3, [uint32]0x80, [IntPtr]::Zero)
    if ($h -eq [IntPtr](-1)) {
        Write-Output ($mode[0] + ' -> FAILED, Win32 error ' + [Runtime.InteropServices.Marshal]::GetLastWin32Error())
    } else {
        Write-Output ($mode[0] + ' -> SUCCESS (handle is free)')
        [Raw.Io3]::CloseHandle($h) | Out-Null
    }
}
