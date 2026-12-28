<#
.SYNOPSIS
    Runs idempotent expired Guest Demo cleanup or manages a 30-minute Windows Scheduled Task.

.DESCRIPTION
    Direct execution:
      .\scripts\cleanup-guests.ps1

    Install a 30-minute Windows Scheduled Task (requires explicit operator decision):
      .\scripts\cleanup-guests.ps1 -Install

    Remove the Windows Scheduled Task:
      .\scripts\cleanup-guests.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Uninstall,
    [string]$TaskName = "AIStudyPal-GuestDemoCleanup",
    [string]$FlaskExe = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"

if (-not $FlaskExe) {
    $CandidateSibling = Join-Path (Split-Path $RepoRoot -Parent) "AI-Study-Pal-V2\backend\venv\Scripts\flask.exe"
    $CandidateLocal = Join-Path $BackendDir "venv\Scripts\flask.exe"
    if (Test-Path $CandidateLocal) {
        $FlaskExe = $CandidateLocal
    } elseif (Test-Path $CandidateSibling) {
        $FlaskExe = $CandidateSibling
    } else {
        throw "Could not locate flask.exe. Pass -FlaskExe explicitly."
    }
}

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "[cleanup-guests] Removed scheduled task '$TaskName' (if present)."
    exit 0
}

if ($Install) {
    $ScriptPath = $MyInvocation.MyCommand.Path
    $Action = New-ScheduledTaskAction `
        -Execute "powershell.exe" `
        -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$ScriptPath`" -FlaskExe `"$FlaskExe`"" `
        -WorkingDirectory $RepoRoot
    $Trigger = New-ScheduledTaskTrigger `
        -Once `
        -At (Get-Date).AddMinutes(1) `
        -RepetitionInterval (New-TimeSpan -Minutes 30)
    $Settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Write-Host "[cleanup-guests] Registered 30-minute scheduled task '$TaskName'."
    exit 0
}

Push-Location $BackendDir
try {
    & $FlaskExe --app run.py cleanup-guests
    if ($LASTEXITCODE -ne 0) {
        throw "flask cleanup-guests exited with code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
