@echo off
title Agora - Iniciando Sistema Local

echo ========================================================
echo   Agora - Interlocutora Intelectual por Voz (E6 Local)
echo ========================================================
echo.

cd /d "%~dp0"

echo [1/3] Verificando ambiente Python...
if not exist ".venv\Scripts\python.exe" (
    echo [ERRO] Ambiente virtual nao encontrado em .venv!
    pause
    exit /b 1
)

echo [2/3] Iniciando Backend FastAPI e SQLite (127.0.0.1:8000)...
start /b "" ".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

echo Aguardando backend ficar pronto...
powershell -NoProfile -Command "for ($i=0; $i -lt 30; $i++) { try { Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/status' -TimeoutSec 2 | Out-Null; exit 0 } catch { Start-Sleep -Milliseconds 500 } }; exit 1"
if errorlevel 1 (
    echo [ERRO] O backend nao respondeu em http://127.0.0.1:8000/api/status.
    echo Verifique as mensagens de erro acima.
    pause
    exit /b 1
)
echo Backend pronto!

echo [3/3] Iniciando Shell Desktop (Electron)...
set ELECTRON_RUN_AS_NODE=
if exist "desktop\node_modules\electron" (
    cd desktop
    start "" npm start
    cd /d "%~dp0"
) else (
    echo [INFO] Electron nao encontrado, abrindo interface no navegador...
    start http://127.0.0.1:8000/
)

echo.
echo ========================================================
echo   Agora esta em execucao em http://127.0.0.1:8000/
echo   Pressione qualquer tecla nesta janela para encerrar.
echo ========================================================
pause > nul

echo Encerrando processos locais...
taskkill /f /im electron.exe > nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /f /pid %%a > nul 2>&1
