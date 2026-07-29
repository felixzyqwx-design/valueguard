param(
    [ValidateSet("demo", "llm", "task1", "auto")]
    [string]$Mode = "demo",
    [int]$Port = 8000,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    python -m venv (Join-Path $ProjectRoot ".venv")
    & $Python -m pip install -r (Join-Path $ProjectRoot "backend\requirements.txt")
}

if ($Mode -eq "llm" -and -not ($env:LLM_API_KEY -or $env:DEEPSEEK_API_KEY -or $env:OPENAI_API_KEY)) {
    throw "llm mode requires LLM_API_KEY, DEEPSEEK_API_KEY, or OPENAI_API_KEY in the current shell."
}

$env:VALUEGUARD_DETECTOR_MODE = $Mode
Push-Location (Join-Path $ProjectRoot "backend")
try {
    $Arguments = @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", $Port)
    if ($Reload) { $Arguments += "--reload" }
    & $Python @Arguments
}
finally {
    Pop-Location
}
