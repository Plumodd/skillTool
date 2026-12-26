param([string]$ExePath = (Join-Path $PSScriptRoot 'rufus.exe'))

$ErrorActionPreference = 'Stop'
$exe = $ExePath

$s = Get-AuthenticodeSignature $exe
Write-Output ('AuthenticodeStatus=' + $s.Status)
Write-Output ('SignerSubject=' + $s.SignerCertificate.Subject)
Write-Output ('Issuer=' + $s.SignerCertificate.Issuer)
Write-Output ('FileHash(SHA256)=' + (Get-FileHash $exe -Algorithm SHA256).Hash)

$out = Join-Path $env:TEMP 'rufus-help.txt'
$errf = Join-Path $env:TEMP 'rufus-help-err.txt'
Start-Process -FilePath $exe -ArgumentList @('--help') -RedirectStandardOutput $out -RedirectStandardError $errf -Wait -NoNewWindow | Out-Null
Write-Output '=== rufus --help ==='
Get-Content $out -ErrorAction SilentlyContinue
Get-Content $errf -ErrorAction SilentlyContinue
