<#
.SYNOPSIS
Builds dashboard/TestMationDashboard.exe from TestMationDashboard.cs and optionally signs it.

.DESCRIPTION
Compiles with the C# compiler of .NET Framework 4 (part of Windows), embeds the TestMation
icon, then signs the file with a code signing certificate from the current user's store
(SHA-256, RFC 3161 timestamp) unless -NoSign is passed. Without -Thumbprint it uses the
newest valid code signing certificate whose subject is "CN=TestMation".

.EXAMPLE
powershell.exe -NoProfile -ExecutionPolicy Bypass -File build.ps1 -NoSign
pwsh -File build.ps1 -Thumbprint 0123ABCD... -NoTimestamp
#>
param(
    [string]$Thumbprint,
    [switch]$NoTimestamp,
    [switch]$NoSign,
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)
$ErrorActionPreference = "Stop"

$here = $PSScriptRoot
$out = Join-Path (Split-Path $here -Parent) "TestMationDashboard.exe"
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) {
    $csc = Join-Path $env:WINDIR "Microsoft.NET\Framework\v4.0.30319\csc.exe"
}
if (-not (Test-Path $csc)) { throw "C# compiler not found: $csc" }

& $csc /nologo /target:winexe /optimize+ /codepage:65001 `
    "/win32icon:$(Join-Path $here 'TestMationDashboard.ico')" `
    /reference:System.Windows.Forms.dll `
    "/out:$out" (Join-Path $here "TestMationDashboard.cs")
if ($LASTEXITCODE -ne 0) { throw "csc failed with exit code $LASTEXITCODE" }

if ($NoSign) {
    Write-Output "Built (unsigned): $out"
    exit 0
}

if (-not $Thumbprint) {
    $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
        Where-Object { $_.Subject -eq "CN=TestMation" -and $_.NotAfter -gt (Get-Date) } |
        Sort-Object NotAfter -Descending | Select-Object -First 1
    if (-not $cert) { throw "No code signing certificate 'CN=TestMation' in Cert:\CurrentUser\My; pass -Thumbprint or -NoSign." }
    $Thumbprint = $cert.Thumbprint
}

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Recurse -Filter signtool.exe -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\x64\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $signtool) { throw "signtool.exe not found (install the Windows SDK, or pass -NoSign)." }

$signArgs = @("sign", "/sha1", $Thumbprint, "/s", "My", "/fd", "SHA256",
    "/d", "TestMation Dashboard")
if (-not $NoTimestamp) { $signArgs += @("/tr", $TimestampUrl, "/td", "SHA256") }
& $signtool.FullName @signArgs $out
if ($LASTEXITCODE -ne 0) { throw "signtool failed with exit code $LASTEXITCODE" }

Write-Output "Built and signed: $out"
