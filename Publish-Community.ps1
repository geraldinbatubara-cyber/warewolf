param([switch]$Publish)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $Publish) { throw 'Run with -Publish to authorize commit and push after tests.' }
$Remote = 'https://github.com/geraldinbatubara-cyber/warewolf.git'
function Check([string]$Stage) { if ($LASTEXITCODE -ne 0) { throw "$Stage failed (exit $LASTEXITCODE)" } }
$Manifest = Get-Content .\SOURCE-MANIFEST.json -Raw | ConvertFrom-Json
foreach ($Entry in $Manifest) {
    $File = Join-Path $PSScriptRoot $Entry.path
    if (-not (Test-Path -LiteralPath $File -PathType Leaf)) { throw "Missing file: $($Entry.path)" }
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Entry.sha256) { throw "Hash mismatch: $($Entry.path)" }
}
Write-Host 'SOURCE_INTEGRITY=PASS'
if (Test-Path .git) { throw 'Existing Git workspace. Reconcile first; no overwrite.' }
$Refs = @(git ls-remote $Remote)
Check 'Remote verification'
if ($Refs.Count -gt 0) { throw 'Remote is not empty. Reconcile first; no force push.' }
Write-Host 'REMOTE_EMPTY=PASS'
if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv; Check 'Venv' }
$Python = '.\.venv\Scripts\python.exe'
& $Python -m pip install -r requirements.txt
Check 'Dependency installation'
$TestPath = Join-Path $PWD ('.whv-local\pytest\' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path (Split-Path -Parent $TestPath) -Force | Out-Null
& $Python -m pytest -q --basetemp $TestPath
Check 'Regression tests'
& $Python -m compileall -q app.py streamlit_app.py werewolf
Check 'Python syntax'
& $Python -c "import streamlit; print('STREAMLIT_VERSION='+streamlit.__version__)"
Check 'Streamlit import'
Write-Host 'WINDOWS_TEST_GATE=PASS'
# Generate the secret only in ignored local storage. Never put it in Git.
$SecretPath = Join-Path $PWD '.whv-local\streamlit-secrets.toml'
if (-not (Test-Path -LiteralPath $SecretPath)) {
    $Key = & $Python -c "import secrets; print(secrets.token_urlsafe(32))"
    Check 'Beta key generation'
    ('WHV_BETA_KEY = "' + $Key + '"') | Set-Content -LiteralPath $SecretPath -Encoding ASCII
}
$Refs = @(git ls-remote $Remote); Check 'Remote recheck'
if ($Refs.Count -gt 0) { throw 'Remote changed; publication held.' }
git init -b main; Check 'Git init'
git remote add origin $Remote; Check 'Git remote'
$Paths = @($Manifest | ForEach-Object { $_.path }) + @('SOURCE-MANIFEST.json')
git add -- @Paths; Check 'Git stage'
$Staged = @(git diff --cached --name-only); Check 'Staged inventory'
if (@(Compare-Object ($Paths | Sort-Object) ($Staged | Sort-Object)).Count -ne 0) { throw 'Unexpected staged inventory.' }
$Staged | ForEach-Object { Write-Host "STAGED=$_" }
git check-ignore -- .whv-local/streamlit-secrets.toml | Out-Null; Check 'Secret exclusion'
git commit -m 'release: Werewolf R3 lightweight Streamlit beta'; Check 'Git commit'
git push -u origin main; Check 'Git push'
Write-Host 'GITHUB_PUBLICATION=PASS'
Write-Host 'EXTERNAL_DATABASE=NONE'
Write-Host 'STREAMLIT_DEPLOYMENT=PENDING_DASHBOARD'
Write-Host "Copy the TOML from this local-only file into Streamlit Advanced settings > Secrets: $SecretPath"
