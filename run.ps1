$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$EnvFile = Join-Path $BackendDir ".env"
$NodeModules = Join-Path $FrontendDir "node_modules"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Missing backend\.venv. Create it first with: cd backend; python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt"
}

if (-not (Test-Path $EnvFile)) {
    Write-Error "Missing backend\.env. Copy backend\.env.example to backend\.env and add your GEMINI_API_KEY."
}

if (-not (Test-Path $NodeModules)) {
    Write-Host "Installing frontend dependencies (npm install)..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    try {
        npm install
    } finally {
        Pop-Location
    }
}

Write-Host "Starting YantraVani Backend (FastAPI + Gemini Live API) on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$BackendArgs = @(
    "-NoExit",
    "-Command",
    "Set-Location '$BackendDir'; & '$VenvPython' -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"
)
$BackendProc = Start-Process -FilePath "powershell.exe" -ArgumentList $BackendArgs -PassThru

Start-Sleep -Seconds 2
Write-Host "Starting YantraVani HUD (Vite) on http://localhost:5173 ..." -ForegroundColor Green
Write-Host "Press Ctrl+C in this window to stop both servers." -ForegroundColor DarkGray

Push-Location $FrontendDir
try {
    npm run dev -- --port 5173
} finally {
    Pop-Location
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Write-Host "Stopping backend process (PID $($BackendProc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
