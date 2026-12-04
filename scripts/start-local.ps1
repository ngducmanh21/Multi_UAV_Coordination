$ErrorActionPreference = 'Stop'
if (-not (Test-Path .venv/Scripts/python.exe)) { throw 'Create .venv and install requirements-online.txt first.' }
if (-not (Test-Path dist/simulation.html)) { throw 'Run node scripts/build.mjs before starting the backend.' }
& .venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
