# PowerShell Desktop Shortcut Installer for RAJA - AI Product Studio
$ErrorActionPreference = "Stop"

$workspaceRoot = Split-Path -Parent $PSScriptRoot

# Determine Desktop directories
$desktops = @(
    [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Desktop),
    "C:\Users\$($env:USERNAME)\OneDrive\Desktop"
) | Select-Object -Unique | Where-Object { Test-Path $_ }

$standaloneExe = Join-Path $workspaceRoot "dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
$iconPath = Join-Path $workspaceRoot "app\resources\raja_icon.ico"
$wscriptShell = New-Object -ComObject WScript.Shell

foreach ($desk in $desktops) {
    # Remove obsolete shortcuts
    $oldLnk = Join-Path $desk "Product Background Studio.lnk"
    if (Test-Path $oldLnk) {
        Remove-Item $oldLnk -Force -ErrorAction SilentlyContinue
    }
    
    # Create RAJA.lnk
    $shortcutPath = Join-Path $desk "RAJA - AI Product Studio.lnk"
    $shortcut = $wscriptShell.CreateShortcut($shortcutPath)
    
    if (Test-Path $standaloneExe) {
        $shortcut.TargetPath = $standaloneExe
        $shortcut.WorkingDirectory = Split-Path -Parent $standaloneExe
    } else {
        $shortcut.TargetPath = Join-Path $workspaceRoot "run_raja.bat"
        $shortcut.WorkingDirectory = $workspaceRoot
    }
    
    $shortcut.Description = "RAJA - AI Product Studio"
    if (Test-Path $iconPath) {
        $shortcut.IconLocation = "$iconPath,0"
    }
    $shortcut.WindowStyle = 1 # Normal window
    $shortcut.Save()
    Write-Host "Successfully installed RAJA shortcut at: $shortcutPath" -ForegroundColor Green
}
