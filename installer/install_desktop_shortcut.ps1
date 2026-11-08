# PowerShell Desktop Shortcut Installer for Product Background Studio
$ErrorActionPreference = "Stop"

$workspaceRoot = Split-Path -Parent $PSScriptRoot
$desktopPath = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Desktop)
$shortcutPath = Join-Path $desktopPath "Product Background Studio.lnk"
$targetBat = Join-Path $workspaceRoot "run_studio.bat"
$iconPath = Join-Path $workspaceRoot "assets\icon.ico"

Write-Host "Creating Desktop shortcut for Product Background Studio..." -ForegroundColor Cyan

$wscriptShell = New-Object -ComObject WScript.Shell
$shortcut = $wscriptShell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetBat
$shortcut.WorkingDirectory = $workspaceRoot
$shortcut.Description = "Product Background Studio - AI Studio for Photorealistic Product Staging"
if (Test-Path $iconPath) {
    $shortcut.IconLocation = "$iconPath,0"
}
$shortcut.Save()

Write-Host "Successfully created shortcut at: $shortcutPath" -ForegroundColor Green
