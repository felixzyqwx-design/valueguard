param([string]$OutputName = "valueguard_platform_backup.zip")

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DistRoot = Join-Path $ProjectRoot "dist"
$ArchivePath = Join-Path $DistRoot $OutputName
$ChecksumPath = "$ArchivePath.sha256"
$ExcludedSegments = @(
    ".venv",
    "node_modules",
    "outputs",
    "state",
    "dist",
    "defense",
    "__pycache__",
    ".pytest_cache",
    ".git",
    "test-results",
    "playwright-report"
)

New-Item -ItemType Directory -Force -Path $DistRoot | Out-Null
if (Test-Path -LiteralPath $ArchivePath) {
    Remove-Item -LiteralPath $ArchivePath -Force
}
if (Test-Path -LiteralPath $ChecksumPath) {
    Remove-Item -LiteralPath $ChecksumPath -Force
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Archive = [System.IO.Compression.ZipFile]::Open($ArchivePath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem -LiteralPath $ProjectRoot -Recurse -File | ForEach-Object {
        $Relative = $_.FullName.Substring($ProjectRoot.Length).TrimStart("\", "/")
        $Segments = $Relative -split '[\\/]'
        $HasExcludedSegment = @($Segments | Where-Object { $ExcludedSegments -contains $_ }).Count -gt 0
        $IsSecret = $_.Name -eq ".env" -or $_.Name -match '(?i)(secret|api[_-]?key)'
        $IsRuntimeDatabase = $_.Name -match '(?i)\.db(?:-wal|-shm)?$'
        if (-not $HasExcludedSegment -and -not $IsSecret -and -not $IsRuntimeDatabase) {
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $Archive,
                $_.FullName,
                $Relative.Replace("\", "/"),
                [System.IO.Compression.CompressionLevel]::Optimal
            ) | Out-Null
        }
    }
}
finally {
    $Archive.Dispose()
}

$Hash = (Get-FileHash -LiteralPath $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
"$Hash  $OutputName" | Set-Content -LiteralPath $ChecksumPath -Encoding ascii

Write-Host "Platform backup created: $ArchivePath"
Write-Host "SHA-256 checksum created: $ChecksumPath"
