Option Explicit
Dim fso, wshShell, scriptDir, exePath, venvPython, roamingPython, localPython, appEntry

Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set wshShell = CreateObject("WScript.Shell")

appEntry = scriptDir & "\app\main.py"
roamingPython = wshShell.ExpandEnvironmentStrings("%APPDATA%") & "\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
localPython = wshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\uv\python\cpython-3.11.16-windows-x86_64-none\pythonw.exe"
exePath = scriptDir & "\dist\ProductBackgroundStudio\ProductBackgroundStudio.exe"
venvPython = scriptDir & "\.venv\Scripts\pythonw.exe"

If fso.FileExists(appEntry) And fso.FileExists(roamingPython) Then
    wshShell.CurrentDirectory = scriptDir
    wshShell.Run """" & roamingPython & """ -m app.main", 0, False
ElseIf fso.FileExists(appEntry) And fso.FileExists(localPython) Then
    wshShell.CurrentDirectory = scriptDir
    wshShell.Run """" & localPython & """ -m app.main", 0, False
ElseIf fso.FileExists(exePath) Then
    wshShell.CurrentDirectory = scriptDir & "\dist\ProductBackgroundStudio"
    wshShell.Run """" & exePath & """", 0, False
ElseIf fso.FileExists(venvPython) Then
    wshShell.CurrentDirectory = scriptDir
    wshShell.Run """" & venvPython & """ -m app.main", 0, False
Else
    wshShell.CurrentDirectory = scriptDir
    wshShell.Run "cmd /c run_raja.bat", 1, False
End If

Set fso = Nothing
Set wshShell = Nothing
