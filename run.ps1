[CmdletBinding()]
param(
    [ValidateRange(1, 65535)] [int]$Port = 8000,
    [switch]$RebuildWeb
)
$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
try {
    uv sync --locked --python 3.11
    if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }
    if ($RebuildWeb -or -not (Test-Path -LiteralPath "web/dist/index.html")) {
        $npm = if (Get-Command npm.cmd -ErrorAction SilentlyContinue) { "npm.cmd" } else { "npm" }
        & $npm --prefix web ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "Web dependency installation failed." }
        & $npm --prefix web run build
        if ($LASTEXITCODE -ne 0) { throw "Web build failed." }
    }
    uv run --locked uvicorn service:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Application failed." }
}
finally {
    Pop-Location
}
