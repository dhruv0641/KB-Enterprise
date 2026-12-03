@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ========================================================
echo       RAJA - AI Product Studio Desktop Setup
echo ========================================================
echo.

:: Detect EXE or permitted local launcher location
set "EXE_PATH="
set "ROAMING_PYTHONW=%APPDATA%\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
if exist "%~dp0app\main.py" if exist "%ROAMING_PYTHONW%" if exist "%~dp0run_raja.bat" (
    set "EXE_PATH=%~dp0run_raja.bat"
    set "WORK_DIR=%~dp0"
) else if exist "%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" (
    set "EXE_PATH=%~dp0dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
    set "WORK_DIR=%~dp0dist\ProductBackgroundStudio"
) else if exist "%~dp0ProductBackgroundStudio.exe" (
    set "EXE_PATH=%~dp0ProductBackgroundStudio.exe"
    set "WORK_DIR=%~dp0"
) else if exist "%~dp0KB\dist\ProductBackgroundStudio\ProductBackgroundStudio.exe" (
    set "EXE_PATH=%~dp0KB\dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
    set "WORK_DIR=%~dp0KB\dist\ProductBackgroundStudio"
)

:: Detect Icon location
set "ICON_PATH="
if exist "%~dp0app\resources\raja_icon.ico" (
    set "ICON_PATH=%~dp0app\resources\raja_icon.ico"
) else if exist "%~dp0_internal\app\resources\raja_icon.ico" (
    set "ICON_PATH=%~dp0_internal\app\resources\raja_icon.ico"
) else if exist "%~dp0dist\ProductBackgroundStudio\_internal\app\resources\raja_icon.ico" (
    set "ICON_PATH=%~dp0dist\ProductBackgroundStudio\_internal\app\resources\raja_icon.ico"
) else if exist "%~dp0KB\app\resources\raja_icon.ico" (
    set "ICON_PATH=%~dp0KB\app\resources\raja_icon.ico"
)

:: If EXE not found, use run_raja.bat as fallback target
if "%EXE_PATH%"=="" (
    if exist "%~dp0run_raja.bat" (
        set "EXE_PATH=%~dp0run_raja.bat"
        set "WORK_DIR=%~dp0"
    ) else if exist "%~dp0KB\run_raja.bat" (
        set "EXE_PATH=%~dp0KB\run_raja.bat"
        set "WORK_DIR=%~dp0KB"
    )
)

if "%EXE_PATH%"=="" (
    echo [ERROR] Could not find ProductBackgroundStudio.exe or run_raja.bat!
    echo Please make sure all files are in this folder.
    pause
    exit /b 1
)

echo Creating desktop shortcut pointing to:
echo   !EXE_PATH!
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $desktop = [Environment]::GetFolderPath('Desktop'); $shortcut = $ws.CreateShortcut((Join-Path $desktop 'RAJA - AI Product Studio.lnk')); $shortcut.TargetPath = '%EXE_PATH%'; $shortcut.WorkingDirectory = '%WORK_DIR%'; $shortcut.Description = 'RAJA - AI Product Studio'; if ('%ICON_PATH%' -ne '' -and (Test-Path '%ICON_PATH%')) { $shortcut.IconLocation = '%ICON_PATH%,0'; } $shortcut.Save();"

echo ========================================================
echo  SUCCESS: 'RAJA - AI Product Studio' icon is now on your Desktop!
echo  You can now launch the application directly from your Desktop.
echo ========================================================
echo.
pause

