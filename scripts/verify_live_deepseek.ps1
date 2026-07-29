param(
    [string]$BaseUrl = "https://api.deepseek.com",
    [string]$Model = "deepseek-v4-flash"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python virtual environment is missing: $Python"
}

$SecureKey = Read-Host "DeepSeek API Key (input is hidden)" -AsSecureString
$PlainKey = [System.Net.NetworkCredential]::new("", $SecureKey).Password

if ([string]::IsNullOrWhiteSpace($PlainKey)) {
    throw "DeepSeek API Key cannot be empty."
}

try {
    $env:LLM_API_KEY = $PlainKey
    $env:LLM_BASE_URL = $BaseUrl
    $env:LLM_MODEL = $Model
    $env:VALUEGUARD_RUN_LIVE_LLM = "1"

    Write-Host "[LIVE] Base URL: $BaseUrl"
    Write-Host "[LIVE] Model: $Model"
    Write-Host "[LIVE] API key loaded: True"

    Push-Location $ProjectRoot
    try {
        & $Python -m pytest backend\tests\test_live_deepseek.py -v -s
        if ($LASTEXITCODE -ne 0) {
            throw "Live DeepSeek smoke test failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        Pop-Location
    }
}
finally {
    Remove-Item Env:LLM_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:VALUEGUARD_RUN_LIVE_LLM -ErrorAction SilentlyContinue
    $PlainKey = $null
    $SecureKey = $null
    Write-Host "[LIVE] Temporary API key environment variable cleared."
}
