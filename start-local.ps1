$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$NodeBin = "C:\Users\user\.local\node\node-v22.13.1-win-x64"
if (Test-Path $NodeBin) {
    $env:PATH = "$NodeBin;$env:PATH"
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -FilePath "$Root\backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory "$Root\backend" `
    -PassThru

Write-Host "Starting Next.js frontend on http://localhost:3000 ..." -ForegroundColor Cyan
$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory "$Root\frontend" `
    -PassThru

Write-Host "Running! Open http://localhost:3000 in your browser. Press Enter to stop both servers." -ForegroundColor Green
Read-Host | Out-Null
Stop-Process -Id $backend.Id, $frontend.Id -ErrorAction SilentlyContinue
