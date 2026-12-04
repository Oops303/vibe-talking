# 卸载开机自启并结束进程
# 用法：powershell -ExecutionPolicy Bypass -File scripts\uninstall_autostart.ps1
$Startup = [Environment]::GetFolderPath('Startup')

# 兼容历史名字：vibe-talking.vbs（当前）、voice_input.vbs / voice-input.vbs（改名前）
foreach ($name in @("vibe-talking.vbs", "voice_input.vbs", "voice-input.vbs")) {
    $Vbs = Join-Path $Startup $name
    if (Test-Path $Vbs) {
        Remove-Item $Vbs
        Write-Host "[OK] autostart removed: $Vbs"
    }
}

Get-Process pythonw, python -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -like "*python*" } |
    ForEach-Object {
        # 仅结束以 run.py 启动的进程：通过命令行判断
        $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine
        if ($cl -like "*vibe-talking\run.py*" -or $cl -like "*voice-input\run.py*" -or $cl -like "*vibe_talking*") {
            Stop-Process -Id $_.Id -Force
            Write-Host "[OK] stopped process $($_.Id)"
        }
    }
