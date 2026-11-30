# 卸载开机自启并结束进程
# 用法：powershell -ExecutionPolicy Bypass -File scripts\uninstall_autostart.ps1
$Startup = [Environment]::GetFolderPath('Startup')
$Vbs = Join-Path $Startup "voice_input.vbs"

if (Test-Path $Vbs) {
    Remove-Item $Vbs
    Write-Host "[OK] autostart removed: $Vbs"
} else {
    Write-Host "[--] autostart not found: $Vbs"
}

Get-Process pythonw, python -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -like "*anaconda*" -or $_.Path -like "*python*" } |
    ForEach-Object {
        # 仅结束以 run.py 启动的进程：通过命令行判断
        $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine
        if ($cl -like "*voice-input\run.py*" -or $cl -like "*voice_input*") {
            Stop-Process -Id $_.Id -Force
            Write-Host "[OK] stopped process $($_.Id)"
        }
    }
