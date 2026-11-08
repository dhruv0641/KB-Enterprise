@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\dobar_zdc9vhh\AppData\Roaming\uv\python\cpython-3.11.16-windows-x86_64-none\python.exe"
set "STUDIO_EXE=%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"

if exist "%STUDIO_EXE%" (
    echo Launching Product Background Studio (Executable)...
    "%STUDIO_EXE%" %*
    if %ERRORLEVEL% equ 0 goto :eof
    echo Executable launch policy restriction encountered, falling back to Python runtime...
)

if exist "%PYTHON_EXE%" (
    echo Launching Product Background Studio via Python 3.11...
    "%PYTHON_EXE%" -m app.main %*
) else (
    echo Error: Python interpreter not found at %PYTHON_EXE%
    pause
)
