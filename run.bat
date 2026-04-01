@echo off
setlocal

set ROOT=%~dp0

echo ========================================
echo   Lifted Decals
echo ========================================
echo.

:: ── Backend ──────────────────────────────
echo [1/4] Setting up Python backend...
cd /d "%ROOT%backend"

if not exist "venv" (
    echo       Creating virtual environment...
    py -3 -m venv venv
)

call venv\Scripts\activate.bat
echo [2/4] Installing Python dependencies...
pip install -q -r requirements.txt

echo [3/4] Starting FastAPI on :8001...
start "LiftedDecals-Backend" cmd /c "venv\Scripts\activate.bat && uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

:: ── Frontend ─────────────────────────────
cd /d "%ROOT%frontend"

if not exist "node_modules" (
    echo       Installing npm packages...
    call npm install
)

echo [4/4] Starting Vite on :5173...
start "LiftedDecals-Frontend" cmd /c "npm run dev"

echo.
echo   ======================================
echo     Lifted Decals is running!
echo     Frontend: http://localhost:5173
echo     Backend:  http://localhost:8001
echo   ======================================
echo.
echo   Close this window to stop both servers.
pause
