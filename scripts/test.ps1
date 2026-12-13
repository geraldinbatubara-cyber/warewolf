$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$TestRoot = Join-Path $PWD '.whv-local\pytest'
New-Item -ItemType Directory -Path $TestRoot -Force | Out-Null
$TestRun = Join-Path $TestRoot ([guid]::NewGuid().ToString('N'))
& .\.venv\Scripts\python.exe -m pytest -q --basetemp $TestRun
if ($LASTEXITCODE) {throw 'Tests failed'}
