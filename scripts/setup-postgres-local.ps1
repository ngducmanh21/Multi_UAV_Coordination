param([int]$Port = 55432)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '..'))
if (-not (Test-Path .venv/Scripts/python.exe)) { throw 'Create .venv and install requirements-online.txt first.' }
New-Item -ItemType Directory -Force runs/tools,runs/service | Out-Null
$base = 'https://get.enterprisedb.com/postgresql/postgresql-17.12-3-windows-x64-binaries.zip'
if (-not (Test-Path runs/tools/pgsql/bin/pg_ctl.exe)) {
    Invoke-WebRequest $base -OutFile runs/tools/postgres.zip
    Invoke-WebRequest "$base.sha256" -OutFile runs/tools/postgres.sha256
    $expected = ((Get-Content runs/tools/postgres.sha256 -Raw).Trim() -split '\s+')[0]
    if ((Get-FileHash runs/tools/postgres.zip -Algorithm SHA256).Hash -ne $expected) { throw 'PostgreSQL checksum mismatch' }
    @'
import zipfile
with zipfile.ZipFile('runs/tools/postgres.zip') as archive:
    for entry in archive.infolist():
        if entry.filename.startswith(('pgsql/bin/','pgsql/lib/','pgsql/share/')):
            archive.extract(entry,'runs/tools')
'@ | .venv/Scripts/python.exe -
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL extraction failed' }
}
@'
from pathlib import Path
import secrets
for name in ('runs/tools/pg-password.txt','runs/service/local-token.txt'):
    path=Path(name)
    if not path.exists(): path.write_text(secrets.token_urlsafe(32))
'@ | .venv/Scripts/python.exe -
if (-not (Test-Path runs/postgres/PG_VERSION)) {
    & runs/tools/pgsql/bin/initdb.exe -D runs/postgres -U uav --pwfile=runs/tools/pg-password.txt --auth=scram-sha-256 --encoding=UTF8 --locale=C
    if ($LASTEXITCODE -ne 0) { throw 'initdb failed' }
}
& runs/tools/pgsql/bin/pg_ctl.exe -D runs/postgres status
if ($LASTEXITCODE -ne 0) {
    & runs/tools/pgsql/bin/pg_ctl.exe -D runs/postgres -l runs/service/postgresql.log -o "-h 127.0.0.1 -p $Port" -t 180 -w start
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL failed to start' }
}
$env:UAV_LOCAL_PG_PORT = "$Port"
@'
import os,psycopg
from pathlib import Path
from urllib.parse import quote
url='postgresql://uav:'+quote(Path('runs/tools/pg-password.txt').read_text())+'@127.0.0.1:'+os.environ['UAV_LOCAL_PG_PORT']+'/'
with psycopg.connect(url+'postgres',autocommit=True) as conn:
    if not conn.execute("SELECT 1 FROM pg_database WHERE datname='uav'").fetchone(): conn.execute('CREATE DATABASE uav')
Path('runs/service/database-url.txt').write_text(url+'uav')
print('Local database ready; connection stored in ignored runs/service/database-url.txt')
'@ | .venv/Scripts/python.exe -
if ($LASTEXITCODE -ne 0) { throw 'Database creation failed' }
