param([int]$Port = 5173)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$FrontendRoot = Join-Path $ProjectRoot "frontend"

Push-Location $FrontendRoot
try {
    if (-not (Test-Path -LiteralPath (Join-Path $FrontendRoot "node_modules"))) {
        npm install
    }
    npm run dev -- --port $Port
}
finally {
    Pop-Location
}

