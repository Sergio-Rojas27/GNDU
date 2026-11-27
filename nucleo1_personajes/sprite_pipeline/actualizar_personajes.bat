@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" actualizar_personajes.py %*
    goto :done
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 actualizar_personajes.py %*
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python actualizar_personajes.py %*
    goto :done
)

echo [error] No se encontro Python ni .venv\Scripts\python.exe en %cd%.
exit /b 1

:done
set "EXIT_CODE=%errorlevel%"
if not "%EXIT_CODE%"=="0" (
    echo [error] Fallo la actualizacion (codigo %EXIT_CODE%).
)
exit /b %EXIT_CODE%
