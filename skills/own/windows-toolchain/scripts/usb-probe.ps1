param([Parameter(Mandatory = $true)][int]$DiskNumber, [int]$ReadMB = 2)

$ErrorActionPreference = 'Stop'
$path = '\\.\PhysicalDrive' + $DiskNumber

# Read-only direct access to the raw disk.
$fs = [System.IO.FileStream]::new($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
try {
    $total = [int][Math]::Min([long]($ReadMB * 1MB), $fs.Length)
    $buf = New-Object byte[] $total
    $got = 0
    while ($got -lt $total) {
        $n = $fs.Read($buf, $got, $total - $got)
        if ($n -le 0) { break }
        $got += $n
    }
    Write-Output ("DiskSizeBytes=" + $fs.Length)
    Write-Output ("ReadBytes=" + $got)

    # MBR boot signature and partition table entries
    $sig = ('{0:x2}{1:x2}' -f $buf[510], $buf[511])
    Write-Output ("MBR_BootSignature_510_511=" + $sig)

    $nonZeroEntries = 0
    for ($e = 0; $e -lt 4; $e++) {
        $off = 446 + ($e * 16)
        $chunk = $buf[$off..($off + 15)]
        $allZero = $true
        foreach ($b in $chunk) { if ($b -ne 0) { $allZero = $false; break } }
        if (-not $allZero) {
            $nonZeroEntries++
            $typeId = ('{0:x2}' -f $buf[$off + 4])
            Write-Output ("MBREntry$e type=0x$typeId")
        }
    }
    Write-Output ("MBR_nonzero_entries=$nonZeroEntries")

    # Count non-zero bytes to judge whether the disk actually holds data
    $nz = 0
    for ($i = 0; $i -lt $got; $i++) { if ($buf[$i] -ne 0) { $nz++ } }
    Write-Output ("NonZeroBytes_in_first_$($ReadMB)MB=$nz")

    # Look for recognizable strings
    $ascii = New-Object char[] $got
    for ($i = 0; $i -lt $got; $i++) {
        $b = $buf[$i]
        if ($b -ge 32 -and $b -le 126) { $ascii[$i] = [char]$b } else { $ascii[$i] = '.' }
    }
    $text = -join $ascii
    foreach ($s in @('EFI', 'GRUB', 'Linux', 'Microsoft', 'ext4', 'BTRFS', 'Joliet', 'CD001', 'BOOTMGR', 'PXE', 'ISO9660', 'DISKMINERAL')) {
        $idx = $text.IndexOf($s)
        if ($idx -ge 0) { Write-Output ("SignatureFound: $s at offset $idx") }
    }
} finally {
    $fs.Dispose()
}
