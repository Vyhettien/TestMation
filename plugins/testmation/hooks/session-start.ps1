# TestMation session-start hook.
#
# Runs with Windows PowerShell 5.1, so it works before Python is installed.
# It reads <data folder>/setup.json (and compares uv.lock's hash when environments are recorded):
#   - setup declined, or setup done and current uv.lock is covered: prints nothing (Antigravity: {});
#   - otherwise: prints one reminder that makes the agent start tm-setup.
# With -Decline it records that the user said no (used by tm-setup on machines
# without Python, where `tm.py setup decline` cannot run).
# -Format picks how the reminder reaches the agent: plain text for Claude Code
# (hooks/hooks.json), or the injectSteps JSON that Antigravity reads from a
# SessionStart hook (hooks.json at the plugin root).
# Keep this file ASCII: Windows PowerShell reads scripts without a BOM as ANSI.
param(
    [switch]$Decline,
    [ValidateSet('text', 'antigravity')][string]$Format = 'text'
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

# Same rule as the plugin (Path.expanduser and Path.home use USERPROFILE on Windows).
if ($env:TESTMATION_HOME) {
    $configured = $env:TESTMATION_HOME
    if ($configured -match '^~([\\/]|$)') { $configured = $env:USERPROFILE + $configured.Substring(1) }
    $dataHome = [System.IO.Path]::GetFullPath($configured)
} else {
    $dataHome = Join-Path $env:USERPROFILE '.testmation'
}
$stateFile = Join-Path $dataHome 'setup.json'

function Read-SetupState {
    if (-not (Test-Path -LiteralPath $stateFile)) { return $null }
    try {
        return (Get-Content -LiteralPath $stateFile -Raw -Encoding UTF8 | ConvertFrom-Json)
    } catch {
        return $null  # unreadable: treated as "not set up", like tm.py does
    }
}

function Get-LockEnvCode([string]$LockFile) {
    if (-not (Test-Path -LiteralPath $LockFile)) { return $null }
    try {
        # Match tm.py env_code(): normalize CRLF -> LF, SHA-256 first 12 lowercase hex chars.
        $raw = [System.IO.File]::ReadAllBytes($LockFile)
        $ms = New-Object System.IO.MemoryStream
        try {
            $len = $raw.Length
            for ($i = 0; $i -lt $len; $i++) {
                if (($raw[$i] -eq 13) -and (($i + 1) -lt $len) -and ($raw[$i + 1] -eq 10)) { continue }
                $ms.WriteByte($raw[$i])
            }
            $sha = [System.Security.Cryptography.SHA256]::Create()
            try {
                $hash = $sha.ComputeHash($ms.ToArray())
            } finally {
                $sha.Dispose()
            }
        } finally {
            $ms.Dispose()
        }
        $hex = ([System.BitConverter]::ToString($hash) -replace '-', '').ToLowerInvariant()
        return $hex.Substring(0, 12)
    } catch {
        return $null
    }
}

$state = Read-SetupState
$status = $null
if ($state -and ($state.PSObject.Properties.Name -contains 'status')) { $status = [string]$state.status }

if ($Decline) {
    if ($status -eq 'done') { exit 0 }  # declining an update must not stop a working install
    $environments = @()
    if ($state -and ($state.PSObject.Properties.Name -contains 'environments')) {
        $environments = @($state.environments | Where-Object { $_ -match '^[0-9a-f]{12}$' })
    }
    $record = [ordered]@{ status = 'declined'; environments = $environments; declined = @() }
    $json = ConvertTo-Json -InputObject $record -Compress
    New-Item -ItemType Directory -Force -Path $dataHome | Out-Null
    [System.IO.File]::WriteAllText($stateFile, $json, (New-Object System.Text.UTF8Encoding($false)))
    exit 0
}

$pluginDir = Split-Path -Parent $PSScriptRoot
$pluginRoot = $pluginDir -replace '\\', '/'
$skillFile = "$pluginRoot/skills/tm-setup/SKILL.md"

$needsUpdate = $false
if ($status -eq 'done') {
    $recordedEnvs = @()
    if ($state -and ($state.PSObject.Properties.Name -contains 'environments') -and $state.environments) {
        $recordedEnvs = @($state.environments | ForEach-Object { [string]$_ } | Where-Object { $_ -match '^[0-9a-f]{12}$' })
    }
    if ($recordedEnvs.Count -gt 0) {
        $lockCode = Get-LockEnvCode (Join-Path $pluginDir 'uv.lock')
        if ($lockCode -and ($recordedEnvs -notcontains $lockCode)) {
            $needsUpdate = $true
        }
    }
}

if (($status -eq 'declined') -or (($status -eq 'done') -and (-not $needsUpdate))) {
    # Antigravity reads a hook's output as a JSON object and logs output that does not parse
    # (https://antigravity.google/docs/hooks); an empty object is valid and injects nothing.
    if ($Format -eq 'antigravity') { Write-Output '{}' }
    exit 0
}

if ($needsUpdate) {
    $reminder = ("TestMation was updated and this plugin version needs a refreshed Python environment (uv.lock changed). " +
        "Before running exam commands, start the tm-setup skill of the TestMation plugin (if you cannot load it, read `"$skillFile`" and follow it). " +
        "It asks once before updating packages, then continue with what the user asked.")
} else {
    $reminder = ("TestMation is installed but not set up yet. In your first reply, before anything else, " +
        "start the tm-setup skill of the TestMation plugin (if you cannot load it, read `"$skillFile`" and follow it). " +
        "It checks the machine and asks the user before installing anything. " +
        "When it is finished, continue with what the user asked.")
}

if ($Format -eq 'antigravity') {
    $result = @{ injectSteps = @(@{ systemMessage = @{ systemMessage = $reminder } }) }
    $json = ConvertTo-Json -InputObject $result -Depth 5 -Compress
    # Escape every non-ASCII character (a plugin path may hold Vietnamese letters), so the
    # JSON reads the same whatever code page the agent decodes the output with.
    $ascii = New-Object System.Text.StringBuilder
    foreach ($character in $json.ToCharArray()) {
        if ([int]$character -gt 127) { [void]$ascii.AppendFormat('\u{0:x4}', [int]$character) }
        else { [void]$ascii.Append($character) }
    }
    Write-Output $ascii.ToString()
    exit 0
}

Write-Output $reminder
exit 0
