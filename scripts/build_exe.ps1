# Build script for Product Background Studio standalone Windows executable
$ErrorActionPreference = "Stop"

$PYTHON = "$env:APPDATA\uv\python\cpython-3.11.16-windows-x86_64-none\python.exe"
if (-not (Test-Path $PYTHON)) {
    $pythonCmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($pythonCmd) { $PYTHON = $pythonCmd.Source }
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Building Product Background Studio Standalone Windows EXE" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Clean previous build artifacts
Write-Host "[1/4] Cleaning previous build artifacts..." -ForegroundColor Yellow
Remove-Item -Recurse -Force "build\ProductBackgroundStudio" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "dist\ProductBackgroundStudio" -ErrorAction SilentlyContinue

# 2. Run PyInstaller
Write-Host "[2/4] Running PyInstaller with ProductBackgroundStudio.spec..." -ForegroundColor Yellow
& $PYTHON -m PyInstaller ProductBackgroundStudio.spec --noconfirm

# 3. Verify executable output
$EXE_PATH = "dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
if (-not (Test-Path $EXE_PATH)) {
    Write-Error "PyInstaller build failed: $EXE_PATH not found!"
    exit 1
}

Write-Host "[3/4] Build succeeded! Found executable at: $EXE_PATH" -ForegroundColor Green

# 4. Generate Checksum
$HASH = Get-FileHash -Path $EXE_PATH -Algorithm SHA256
Write-Host "[4/4] Executable SHA-256: $($HASH.Hash)" -ForegroundColor Green

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Build complete! Output: $EXE_PATH" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

