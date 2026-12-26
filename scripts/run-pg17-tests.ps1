<#
.SYNOPSIS
    Runs backend PostgreSQL integration tests against an isolated disposable PG17 cluster.
.DESCRIPTION
    Starts a temporary PostgreSQL 17 instance on an isolated port using postgres.exe
    with independent redirected log files (avoiding pg_ctl handle inheritance hangs),
    polls pg_isready with a bounded timeout, runs pytest with a bounded timeout,
    and always tears down ONLY the temporary cluster in finally.
#>
param(
    [int]$Port = 55439,
    [int]$StartupTimeoutSeconds = 20,
    [int]$PytestTimeoutSeconds = 240,
    [string]$PytestTarget = "tests/test_postgres_integration.py tests/test_mock_exam_postgres_concurrency.py"
)

$ErrorActionPreference = "Stop"
$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$pytestExe = Join-Path $repoRoot "..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe"

if (-not (Test-Path "$pgBin\postgres.exe")) {
    throw "PostgreSQL 17 binaries not found at $pgBin"
}
if (-not (Test-Path $pytestExe)) {
    throw "pytest not found at $pytestExe"
}

$pgDir = Join-Path $env:TEMP ("asp_pg17_test_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$logDir = "${pgDir}_logs"
New-Item -ItemType Directory -Path $pgDir -Force | Out-Null
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$pgProc = $null

try {
    Write-Output "[PG17] Initializing disposable cluster in $pgDir on port $Port..."
    $initOut = Join-Path $logDir "initdb_out.log"
    $initErr = Join-Path $logDir "initdb_err.log"
    $initProc = Start-Process -FilePath "$pgBin\initdb.exe" `
        -ArgumentList @("-D", "`"$pgDir`"", "-U", "postgres", "-A", "trust", "--encoding=UTF8", "--locale=C") `
        -RedirectStandardOutput $initOut -RedirectStandardError $initErr `
        -WindowStyle Hidden -Wait -PassThru
    if ($initProc.ExitCode -ne 0) {
        Get-Content $initOut, $initErr -ErrorAction SilentlyContinue
        throw "initdb failed with exit code $($initProc.ExitCode)"
    }

    $pgOut = Join-Path $logDir "postgres_out.log"
    $pgErr = Join-Path $logDir "postgres_err.log"
    $pgProc = Start-Process -FilePath "$pgBin\postgres.exe" `
        -ArgumentList @("-D", "`"$pgDir`"", "-p", "$Port", "-k", "`"$pgDir`"") `
        -RedirectStandardOutput $pgOut -RedirectStandardError $pgErr `
        -WindowStyle Hidden -PassThru

    Write-Output "[PG17] Waiting for pg_isready (timeout=${StartupTimeoutSeconds}s)..."
    $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        if ($pgProc.HasExited) {
            Get-Content $pgOut, $pgErr -ErrorAction SilentlyContinue
            throw "postgres.exe exited prematurely with code $($pgProc.ExitCode)"
        }
        & "$pgBin\pg_isready.exe" -h 127.0.0.1 -p $Port -q
        if ($LASTEXITCODE -eq 0) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 300
    }
    if (-not $ready) {
        Get-Content $pgOut, $pgErr -ErrorAction SilentlyContinue
        throw "PostgreSQL did not become ready within ${StartupTimeoutSeconds}s."
    }

    Write-Output "[PG17] Creating test database study_pal_test_isolated..."
    $dbOut = Join-Path $logDir "createdb_out.log"
    $dbErr = Join-Path $logDir "createdb_err.log"
    $dbProc = Start-Process -FilePath "$pgBin\createdb.exe" `
        -ArgumentList @("-h", "127.0.0.1", "-p", "$Port", "-U", "postgres", "study_pal_test_isolated") `
        -RedirectStandardOutput $dbOut -RedirectStandardError $dbErr `
        -WindowStyle Hidden -Wait -PassThru
    if ($dbProc.ExitCode -ne 0) {
        Get-Content $dbOut, $dbErr -ErrorAction SilentlyContinue
        throw "createdb failed with exit code $($dbProc.ExitCode)"
    }

    Write-Output "[PG17] Running pytest $PytestTarget (timeout=${PytestTimeoutSeconds}s)..."
    $env:STUDY_PAL_TEST_POSTGRES_URL = "postgresql+psycopg://postgres@127.0.0.1:${Port}/study_pal_test_isolated"
    $pyOut = Join-Path $logDir "pytest_out.log"
    $pyErr = Join-Path $logDir "pytest_err.log"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $pytestExe
    $psi.Arguments = "-q $PytestTarget"
    $psi.WorkingDirectory = $backendDir
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $pyProc = [System.Diagnostics.Process]::Start($psi)
    $outTask = $pyProc.StandardOutput.ReadToEndAsync()
    $errTask = $pyProc.StandardError.ReadToEndAsync()

    if (-not $pyProc.WaitForExit($PytestTimeoutSeconds * 1000)) {
        try { $pyProc.Kill() } catch {}
        throw "pytest timed out after ${PytestTimeoutSeconds}s."
    }
    $pyProc.WaitForExit()
    $outText = $outTask.Result
    $errText = $errTask.Result
    if ($outText) { Write-Output $outText }
    if ($errText) { Write-Output $errText }
    if ($pyProc.ExitCode -ne 0) {
        throw "pytest failed with exit code $($pyProc.ExitCode)"
    }
    Write-Output "[PG17] Integration tests passed."
}
finally {
    Remove-Item Env:STUDY_PAL_TEST_POSTGRES_URL -ErrorAction SilentlyContinue
    Write-Output "[PG17] Cleaning up disposable cluster..."
    if (Test-Path (Join-Path $pgDir "postmaster.pid")) {
        $stopProc = Start-Process -FilePath "$pgBin\pg_ctl.exe" `
            -ArgumentList @("-D", "`"$pgDir`"", "stop", "-m", "immediate") `
            -RedirectStandardOutput (Join-Path $logDir "stop_out.log") `
            -RedirectStandardError (Join-Path $logDir "stop_err.log") `
            -WindowStyle Hidden -PassThru
        if (-not $stopProc.WaitForExit(10000)) {
            try { $stopProc.Kill() } catch {}
        }
    }
    if ($pgProc -and -not $pgProc.HasExited) {
        try { Stop-Process -Id $pgProc.Id -Force -ErrorAction SilentlyContinue } catch {}
    }
    Start-Sleep -Milliseconds 300
    Remove-Item -Recurse -Force $pgDir -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force $logDir -ErrorAction SilentlyContinue
}
