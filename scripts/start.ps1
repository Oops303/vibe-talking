# 立即启动 vibe-talking（静默后台，无窗口）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\start.ps1
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $Pythonw) { $Pythonw = "C:\ProgramData\anaconda3\pythonw.exe" }

Start-Process -FilePath $Pythonw -ArgumentList "`"$ProjectRoot\run.py`"" -WindowStyle Hidden
Write-Host "[OK] started: $Pythonw $ProjectRoot\run.py"
