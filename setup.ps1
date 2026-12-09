$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw 'Python launcher (py) is required. Install Python 3.11, then run this script again.'
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw 'Node.js and npm are required. Install Node.js LTS, then run this script again.'
}
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -3.11 -m venv .venv
}
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip could not be upgraded.' }
& $Python -m pip install --timeout 120 --retries 5 -r backend\requirements-ml.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependencies could not be installed.' }
if (-not (Test-Path 'backend\.env')) { Copy-Item 'backend\.env.example' 'backend\.env' }

Push-Location frontend
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependencies could not be installed.' }
} finally {
    Pop-Location
}
Write-Host 'Setup complete. Run .\run-local.ps1 to start the application.' -ForegroundColor Green
