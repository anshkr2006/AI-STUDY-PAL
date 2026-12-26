<#
.SYNOPSIS
Safely starts local Mailpit for AI Study Pal V2 development (SMTP 127.0.0.1:1025, UI 127.0.0.1:8025).
External email forwarding/relay is disabled by default.
#>
param(
  [string]$MailpitPath = ""
)

$ErrorActionPreference = "Stop"

# Check if Mailpit UI is already responding on 127.0.0.1:8025
try {
  $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8025/api/v1/info" -TimeoutSec 2
  if ($resp.StatusCode -eq 200) {
    Write-Host "Mailpit is already running on http://127.0.0.1:8025 (SMTP 127.0.0.1:1025)."
    exit 0
  }
} catch {
  # Not running yet
}

if (-not $MailpitPath) {
  $candidates = @(
    (Join-Path $env:LOCALAPPDATA "mailpit\mailpit.exe"),
    (Join-Path $env:USERPROFILE "tools\mailpit\mailpit.exe"),
    "C:\mailpit\mailpit.exe"
  )
  $MailpitPath = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $MailpitPath -or -not (Test-Path $MailpitPath)) {
  throw "mailpit.exe not found. Install Mailpit to %LOCALAPPDATA%\mailpit\mailpit.exe or pass -MailpitPath."
}

Write-Host "Starting Mailpit from $MailpitPath (SMTP 127.0.0.1:1025, UI http://127.0.0.1:8025)..."
& $MailpitPath --smtp 127.0.0.1:1025 --listen 127.0.0.1:8025
