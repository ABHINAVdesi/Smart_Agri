$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python) -or -not (Test-Path 'frontend\node_modules')) {
    throw 'Run .\setup.ps1 first to install Python and frontend dependencies.'
}
if (-not (Test-Path 'backend\.env')) { Copy-Item 'backend\.env.example' 'backend\.env' }

$ApiPort = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
$WebPort = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
if ($ApiPort -or $WebPort) { throw 'Port 8000 or 5173 is already in use. Stop the other service before starting this app.' }
$RunDir = Join-Path $ProjectRoot '.runtime'
New-Item -ItemType Directory -Path $RunDir -Force | Out-Null
$Api = Start-Process -FilePath $Python -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory (Join-Path $ProjectRoot 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $RunDir 'api.log') -RedirectStandardError (Join-Path $RunDir 'api-error.log')
$NpmCommand = (Get-Command npm.cmd -ErrorAction Stop).Source
$Web = Start-Process -FilePath $NpmCommand -ArgumentList @('run','dev','--','--port','5173') -WorkingDirectory (Join-Path $ProjectRoot 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $RunDir 'web.log') -RedirectStandardError (Join-Path $RunDir 'web-error.log')
Set-Content -LiteralPath (Join-Path $RunDir 'api.pid') -Value $Api.Id -NoNewline
Set-Content -LiteralPath (Join-Path $RunDir 'web.pid') -Value $Web.Id -NoNewline

try {
    $Ready = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        Start-Sleep -Milliseconds 500
        try {
            $Health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
            $WebReady = Invoke-WebRequest -Uri 'http://127.0.0.1:5173' -UseBasicParsing -TimeoutSec 2
            if ($Health.status -eq 'ok' -and $WebReady.StatusCode -eq 200) { $Ready = $true; break }
        } catch { }
    }
    if (-not $Ready) { throw 'The API did not become ready. Check .runtime\api-error.log.' }
    Start-Process 'http://127.0.0.1:5173'
    Write-Host "Smart Agriculture Assistant is running at http://127.0.0.1:5173 (model: $($Health.model))." -ForegroundColor Green
    Write-Host 'Use .\stop-local.ps1 to stop it.'
} catch {
    & (Join-Path $ProjectRoot 'stop-local.ps1')
    throw
}
