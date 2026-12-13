$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv; if ($LASTEXITCODE) {throw 'Venv failed'} }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) {throw 'Dependency installation failed'}
$TestRoot = Join-Path $PWD '.whv-local\pytest'
New-Item -ItemType Directory -Path $TestRoot -Force | Out-Null
$TestRun = Join-Path $TestRoot ([guid]::NewGuid().ToString('N'))
& .\.venv\Scripts\python.exe -m pytest -q --basetemp $TestRun
if ($LASTEXITCODE) {throw 'Automated tests failed'}
Write-Host 'WHV_BOOTSTRAP=PASS'
