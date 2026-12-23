# TestMation environment bootstrap script (Windows PowerShell 5.1 and PowerShell 7).
# Downloads uv and Python 3.13 into $TESTMATION_HOME (default ~/.testmation)
# without touching system PATH unless -AddToUserPath is passed.
# Keep this file strict ASCII: Windows PowerShell 5.1 reads scripts without a BOM as ANSI.
param(
    [switch]$AddToUserPath,
    [switch]$InstallPackages,
    [switch]$SkipOptional,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

# Windows PowerShell 5.1 defaults to TLS 1.0 unless TLS 1.2 is enabled explicitly.
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
}

if ($env:TESTMATION_HOME) {
    $configured = $env:TESTMATION_HOME
    if ($configured -match '^~([\\/]|$)') { $configured = $env:USERPROFILE + $configured.Substring(1) }
    $dataHome = [System.IO.Path]::GetFullPath($configured)
} else {
    $dataHome = Join-Path $env:USERPROFILE '.testmation'
}

$binDir = Join-Path $dataHome 'bin'
$pythonDir = Join-Path $dataHome 'python'
$uvExe = Join-Path $binDir 'uv.exe'
$pyExe = Join-Path $binDir 'python.exe'
$pluginRoot = Split-Path -Parent $PSScriptRoot

$uvFound = if (Test-Path -LiteralPath $uvExe) { $uvExe } else {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { $cmd.Source } else { $null }
}
$pyFound = if (Test-Path -LiteralPath $pyExe) { $pyExe } else {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and ($cmd.Source -notmatch 'WindowsApps')) { $cmd.Source } else { $null }
}

if ($DryRun) {
    Write-Host "data_home       : $dataHome"
    Write-Host "uv              : $(if ($uvFound) { 'OK (' + $uvFound + ')' } else { 'WILL DOWNLOAD -> ' + $uvExe })"
    Write-Host "python          : $(if ($pyFound) { 'OK (' + $pyFound + ')' } else { 'WILL INSTALL 3.13 -> ' + $pythonDir })"
    Write-Host "install_pkgs    : $([bool]$InstallPackages)"
    Write-Host "skip_optional   : $([bool]$SkipOptional)"
    Write-Host "add_user_path   : $([bool]$AddToUserPath)"
    exit 0
}

New-Item -ItemType Directory -Force -Path $binDir | Out-Null

if (-not $uvFound) {
    $env:UV_INSTALL_DIR = $binDir
    $env:UV_NO_MODIFY_PATH = '1'
    Invoke-RestMethod 'https://astral.sh/uv/0.13.10/install.ps1' | Invoke-Expression
}

$uvCmd = if (Test-Path -LiteralPath $uvExe) { $uvExe } else { (Get-Command uv).Source }
$env:UV_PYTHON_INSTALL_DIR = $pythonDir
$env:UV_PYTHON_BIN_DIR = $binDir
& $uvCmd python install 3.13 --default

if ($AddToUserPath) {
    $old = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (($old -split ';') -notcontains $binDir) {
        $next = if ($old) { "$old;$binDir" } else { $binDir }
        [Environment]::SetEnvironmentVariable('Path', $next, 'User')
    }
}

if ($InstallPackages) {
    $pyCmd = if (Test-Path -LiteralPath $pyExe) { $pyExe } else { 'python' }
    $setupArgs = @((Join-Path $pluginRoot 'tm.py'), 'setup', 'install')
    if ($SkipOptional) { $setupArgs += @('--skip', 'figures', '--skip', 'tex') }
    & $pyCmd @setupArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
