param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$env:FORCE_COLOR = $null
$env:NO_COLOR = $null
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Frontend = Join-Path $ProjectRoot "frontend"
$State = Join-Path $ProjectRoot "state"
$Started = @()

function Invoke-Checked([string]$Name, [scriptblock]$Action) {
    Write-Host "[VERIFY] $Name"
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }
}

function Wait-Http([string]$Url) {
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return }
        }
        catch {
            Start-Sleep -Milliseconds 250
        }
    }
    throw "Service did not become ready: $Url"
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python virtual environment is missing: $Python"
}

New-Item -ItemType Directory -Force -Path $State | Out-Null

try {
    Invoke-Checked "backend tests" {
        Push-Location $ProjectRoot
        try { & $Python -m pytest backend\tests -q }
        finally { Pop-Location }
    }

    Invoke-Checked "frontend typecheck" {
        Push-Location $Frontend
        try { & npm.cmd run typecheck }
        finally { Pop-Location }
    }

    Invoke-Checked "frontend production build" {
        Push-Location $Frontend
        try { & npm.cmd run build }
        finally { Pop-Location }
    }

    Invoke-Checked "npm vulnerability audit" {
        Push-Location $Frontend
        try { & npm.cmd audit --audit-level=high }
        finally { Pop-Location }
    }

    $BackendReady = Get-NetTCPConnection -State Listen -LocalPort $BackendPort -ErrorAction SilentlyContinue
    if (-not $BackendReady) {
        $PreviousMode = $env:VALUEGUARD_DETECTOR_MODE
        $env:VALUEGUARD_DETECTOR_MODE = "demo"
        $BackendProcess = Start-Process -FilePath $Python `
            -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", $BackendPort) `
            -WorkingDirectory (Join-Path $ProjectRoot "backend") `
            -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $State "verify-backend.out.log") `
            -RedirectStandardError (Join-Path $State "verify-backend.err.log")
        $Started += $BackendProcess
        $env:VALUEGUARD_DETECTOR_MODE = $PreviousMode
    }
    Wait-Http "http://127.0.0.1:$BackendPort/api/v1/health"

    $FrontendReady = Get-NetTCPConnection -State Listen -LocalPort $FrontendPort -ErrorAction SilentlyContinue
    if (-not $FrontendReady) {
        $PreviousApiBase = $env:VITE_API_BASE
        $env:VITE_API_BASE = "http://127.0.0.1:$BackendPort"
        $Node = (Get-Command "node.exe").Source
        $Vite = Join-Path $Frontend "node_modules\vite\bin\vite.js"
        $FrontendProcess = Start-Process -FilePath $Node `
            -ArgumentList @($Vite, "--host", "127.0.0.1", "--port", $FrontendPort, "--strictPort") `
            -WorkingDirectory $Frontend -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $State "verify-frontend.out.log") `
            -RedirectStandardError (Join-Path $State "verify-frontend.err.log")
        $Started += $FrontendProcess
        $env:VITE_API_BASE = $PreviousApiBase
    }
    Wait-Http "http://127.0.0.1:$FrontendPort"

    Invoke-Checked "desktop and mobile browser tests" {
        Push-Location $Frontend
        $PreviousBase = $env:PLAYWRIGHT_BASE_URL
        $env:PLAYWRIGHT_BASE_URL = "http://127.0.0.1:$FrontendPort"
        try { & npm.cmd run test:e2e }
        finally { $env:PLAYWRIGHT_BASE_URL = $PreviousBase; Pop-Location }
    }

    Invoke-Checked "credential-shaped source scan" {
        Push-Location $ProjectRoot
        try {
            & rg -n --hidden `
                --glob "!dist/**" --glob "!.venv/**" --glob "!frontend/node_modules/**" `
                --glob "!frontend/test-results/**" --glob "!state/**" `
                "sk-[A-Za-z0-9_-]{16,}" .
            if ($LASTEXITCODE -eq 0) { exit 2 }
            if ($LASTEXITCODE -eq 1) { $global:LASTEXITCODE = 0 }
        }
        finally { Pop-Location }
    }

    Invoke-Checked "delivery bundle" {
        Push-Location $ProjectRoot
        try { & (Join-Path $ProjectRoot "scripts\build_platform_bundle.ps1") }
        finally { Pop-Location }
    }

    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $ArchivePath = Join-Path $ProjectRoot "dist\valueguard_platform_backup.zip"
    $Archive = [System.IO.Compression.ZipFile]::OpenRead($ArchivePath)
    try {
        $Forbidden = @($Archive.Entries | Where-Object {
            $_.FullName -match '(^|/)(\.env|\.venv|node_modules|outputs|state|dist|test-results|playwright-report)(/|$)' -or
            $_.Name -match '(?i)(secret|api[_-]?key|\.db(?:-wal|-shm)?)'
        })
        if ($Forbidden.Count -gt 0) {
            throw "Delivery bundle contains forbidden runtime or secret files."
        }
    }
    finally {
        $Archive.Dispose()
    }

    Write-Host "[VERIFY] ALL OFFLINE RELEASE GATES PASSED"
}
finally {
    foreach ($Process in $Started) {
        if (-not $Process.HasExited) { Stop-Process -Id $Process.Id -Force }
    }
}
