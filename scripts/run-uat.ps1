param([ValidateSet('Manual','Accelerated')][string]$Mode='Manual',[int]$Port=0,[switch]$Lan)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if ($Port -eq 0) { $Port=if ($Mode -eq 'Manual'){8513}else{8514} }
$id=Get-Date -Format 'yyyyMMdd-HHmmss'; $id+='-'+[guid]::NewGuid().ToString('N').Substring(0,8)
$env:WHV_UAT='1'; $env:WHV_DEFAULT_MODE=$Mode; $env:WHV_DB=Join-Path $PWD ".whv-local\uat-$id.sqlite3"
$address='127.0.0.1'; if ($Lan) {$address='0.0.0.0'}
Write-Host "UAT_DATABASE=$env:WHV_DB MODE=$Mode PORT=$Port"
& .\.venv\Scripts\python.exe -m streamlit run app.py --server.port $Port --server.address $address
