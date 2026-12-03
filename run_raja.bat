@echo off
setlocal
cd /d "%~dp0"

:: 1. On this dev PC with local source and permitted uv CPython runtime,
:: launch directly via pythonw.exe to avoid unsigned-binary Application Control blocks.
set "ROAMING_PYTHONW=%APPDATA%\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
if exist "%~dp0app\main.py" if exist "%ROAMING_PYTHONW%" (
    start "" "%ROAMING_PYTHONW%" -m app.main %*
    exit /b 0
)

set "DEV_PYTHONW=%LOCALAPPDATA%\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
if exist "%~dp0app\main.py" if exist "%DEV_PYTHONW%" (
    start "" "%DEV_PYTHONW%" -m app.main %*
    exit /b 0
)

:: 2. Standalone Bundled Executable (for client PCs without Python)
if exist "%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" (
    start "" "%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" %*
    exit /b 0
)

:: 3. Check system pythonw
for %%I in (pythonw.exe) do if not "%%~$PATH:I"=="" (
    start "" "%%~$PATH:I" -m app.main %*
    exit /b 0
)

:: 4. Check local virtualenv pythonw
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" -m app.main %*
    exit /b 0
)

echo ========================================================
echo [ERROR] Neither permitted Python nor ProductBackgroundStudio.exe was found.
echo ========================================================
pause
exit /b 1
