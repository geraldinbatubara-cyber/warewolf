param([int]$Port=8512,[switch]$Lan)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$env:WHV_UAT='0'; $env:WHV_DEFAULT_MODE='Express'; $env:WHV_DB=Join-Path $PWD '.whv-local\dev.sqlite3'
$address='127.0.0.1'; if ($Lan) {$address='0.0.0.0'}
& .\.venv\Scripts\python.exe -m streamlit run app.py --server.port $Port --server.address $address
