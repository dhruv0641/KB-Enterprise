@echo off
setlocal
cd /d "%~dp0"

:: 1. Prioritize Standalone Bundled Executable (Works on any PC with zero Python)
if exist "%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" (
    start "" "%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" %*
    exit /b 0
)

:: 2. Check local virtualenv pythonw
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" -m app.main %*
    exit /b 0
)

:: 3. Check system pythonw
for %%I in (pythonw.exe) do if not "%%~$PATH:I"=="" (
    start "" "%%~$PATH:I" -m app.main %*
    exit /b 0
)

:: 4. Check user uv cpython if on original dev PC
set "DEV_PYTHONW=%LOCALAPPDATA%\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
if exist "%DEV_PYTHONW%" (
    start "" "%DEV_PYTHONW%" -m app.main %*
    exit /b 0
)
set "ROAMING_PYTHONW=%APPDATA%\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
if exist "%ROAMING_PYTHONW%" (
    start "" "%ROAMING_PYTHONW%" -m app.main %*
    exit /b 0
)

echo ========================================================
echo [ERROR] Neither ProductBackgroundStudio.exe nor Python was found.
echo Please ensure dist\ProductBackgroundStudio folder is intact.
echo ========================================================
pause
exit /b 1
