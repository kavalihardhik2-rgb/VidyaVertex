# Opens the unified backend (8000) and Vite frontend (5173).
# Install the backend requirements and frontend packages once before running.
$root = Split-Path -Parent $PSScriptRoot
$p2 = Join-Path $root "backend\phase2_education"
$fe = Join-Path $root "frontend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$p2'; .\.venv\Scripts\Activate.ps1; uvicorn app.unified_main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$fe'; npm run dev"
Write-Host "Starting. Open http://localhost:5173/status to check the unified backend and AI provider."
