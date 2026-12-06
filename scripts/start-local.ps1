param([switch]$JsonOnly)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '..'))
if (-not (Test-Path .venv/Scripts/python.exe)) { throw 'Create .venv and install requirements-online.txt first.' }
if (-not (Test-Path dist/simulation.html)) { throw 'Run node scripts/build.mjs before starting the backend.' }
if (-not $JsonOnly -and (Test-Path runs/service/database-url.txt)) {
    $env:DATABASE_URL = (Get-Content runs/service/database-url.txt -Raw).Trim()
    $env:UAV_API_TOKEN = (Get-Content runs/service/local-token.txt -Raw).Trim()
} elseif ($JsonOnly) { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue }
& .venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
