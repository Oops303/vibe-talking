' Start silently after setup. Open the console launcher if setup is still needed.
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = fso.BuildPath(root, ".venv\Scripts\pythonw.exe")
If fso.FileExists(pythonw) Then
    shell.Run """" & pythonw & """ """ & fso.BuildPath(root, "run.py") & """", 0, False
Else
    shell.Run """" & fso.BuildPath(root, "start.bat") & """", 1, False
End If
