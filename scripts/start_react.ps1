$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

if (-not $env:TRIAGE_API_KEYS) {
    $env:TRIAGE_API_KEYS = '{"demo-admin-token":{"team":"demo","role":"admin"},"demo-viewer-token":{"team":"demo","role":"viewer"}}'
    Write-Host "Using local demo API keys (admin: demo-admin-token, viewer: demo-viewer-token)" -ForegroundColor Cyan
}

if (-not $env:VITE_DEV_TOKEN) {
    $env:VITE_DEV_TOKEN = 'demo-admin-token'
}

$apiProc = Start-Process -FilePath "$projectRoot\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.api:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $projectRoot -PassThru

try {
    Write-Host "FastAPI backend running on http://127.0.0.1:8000 (PID $($apiProc.Id))" -ForegroundColor Green
    Write-Host "Starting React UI on http://127.0.0.1:5173 ..." -ForegroundColor Green
    Push-Location "$projectRoot\frontend"
    npm run dev
}
finally {
    if ($apiProc -and -not $apiProc.HasExited) {
        Stop-Process -Id $apiProc.Id -Force -ErrorAction SilentlyContinue
    }
}
