# Packaging and installer preparation script
$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Packaging Product Background Studio Distribution" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$DIST_DIR = "dist\ProductBackgroundStudio"
$EXE_PATH = "$DIST_DIR\ProductBackgroundStudio.exe"

if (-not (Test-Path $EXE_PATH)) {
    Write-Error "Build output executable not found at: $EXE_PATH"
    exit 1
}

# 1. Create portable zip package
$ZIP_PATH = "dist\ProductBackgroundStudio_v1.0.0_Windows_x64.zip"
Write-Host "[1/3] Compressing portable release to $ZIP_PATH..." -ForegroundColor Yellow
if (Test-Path $ZIP_PATH) { Remove-Item $ZIP_PATH -Force }
Compress-Archive -Path "$DIST_DIR\*" -DestinationPath $ZIP_PATH -CompressionLevel Optimal

# 2. Check for Inno Setup compiler
$ISCC = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if (Test-Path $ISCC) {
    Write-Host "[2/3] Compiling Inno Setup wizard installer..." -ForegroundColor Yellow
    & $ISCC "installer\ProductBackgroundStudio.iss"
} else {
    Write-Host "[2/3] Inno Setup compiler not present on this machine; portable distribution packaged." -ForegroundColor Yellow
}

# 3. Create Desktop shortcut creation script
Write-Host "[3/3] Creating Windows shortcut installer..." -ForegroundColor Yellow
$SHORTCUT_SCRIPT = @"
`$WshShell = New-Object -ComObject WScript.Shell
`$Target = "`$PSScriptRoot\..\dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
`$Desktop = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Desktop)
`$Shortcut = `$WshShell.CreateShortcut("`$Desktop\Product Background Studio.lnk")
`$Shortcut.TargetPath = (Resolve-Path `$Target).Path
`$Shortcut.WorkingDirectory = (Resolve-Path "`$PSScriptRoot\..\dist\ProductBackgroundStudio").Path
`$Shortcut.Description = "Product Background Studio Desktop Application"
`$Shortcut.Save()
Write-Host "Desktop shortcut created successfully at: `$Desktop\Product Background Studio.lnk" -ForegroundColor Green
"@
$SHORTCUT_SCRIPT | Out-File -FilePath "installer\install_desktop_shortcut.ps1" -Encoding utf8

$ZIP_HASH = Get-FileHash -Path $ZIP_PATH -Algorithm SHA256
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Packaging complete!" -ForegroundColor Green
Write-Host "Executable: $EXE_PATH" -ForegroundColor Green
Write-Host "Portable Zip: $ZIP_PATH" -ForegroundColor Green
Write-Host "Zip SHA-256: $($ZIP_HASH.Hash)" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

