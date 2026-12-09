$ErrorActionPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$RunDir = Join-Path $ProjectRoot '.runtime'
foreach ($name in @('api.pid','web.pid')) {
    $pidFile = Join-Path $RunDir $name
    if (Test-Path -LiteralPath $pidFile) {
        $processId = 0
        if ([int]::TryParse((Get-Content -LiteralPath $pidFile -Raw), [ref]$processId)) {
            & taskkill.exe /PID $processId /T /F 2>$null | Out-Null
        }
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    }
}
Write-Host 'Smart Agriculture Assistant has been stopped.'
