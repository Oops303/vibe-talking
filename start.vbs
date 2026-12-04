' vibe-talking: start in background (no window)
' Paths resolve from this script's own folder, so renaming/moving the project keeps working.
' NOTE: keep this file ASCII-only (WSH reads .vbs as the ANSI/GBK codepage on zh-CN Windows).
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
CreateObject("Wscript.Shell").Run """C:\ProgramData\anaconda3\pythonw.exe"" """ & root & "\run.py""", 0, False
