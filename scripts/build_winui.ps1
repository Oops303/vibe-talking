param([switch]$ReuseBuild, [switch]$Full)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $out = 'dist/native'
    if (!$Full) { $out = 'dist/lite' }
    if (!$ReuseBuild) {
        & ./scripts/start.ps1 -SetupOnly
        & .venv/Scripts/python.exe -m pip install 'pyinstaller>=6,<7'
        if ($LASTEXITCODE) { throw 'PyInstaller installation failed' }
        & ./scripts/build_engine.ps1
        dotnet publish windows/VibeTalking.csproj -c Release -o $out
        if ($LASTEXITCODE) { throw 'WinUI publish failed' }
    }
    Copy-Item build/native-worker/engine $out -Recurse -Force
    Copy-Item windows/bin/Release/net10.0-windows10.0.22621.0/win-x64/*.xbf $out -Force
    $tool = (Get-ChildItem "$HOME/.nuget/packages/microsoft.windows.sdk.buildtools" -Recurse -Filter makepri.exe |
        Where-Object {$_.Directory.Name -eq "x64"} | Select-Object -Last 1).FullName
    New-Item -ItemType Directory -Force build/pri | Out-Null
    Copy-Item "$out/*.xbf","$out/Microsoft*.pri" build/pri -Force
    & $tool createconfig /cf build/priconfig.xml /dq en-US /o | Out-Null
    if ($LASTEXITCODE) { throw 'PRI configuration failed' }
    & $tool new /pr build/pri /cf build/priconfig.xml /of "$out/resources.pri" /in VibeTalking /o | Out-Null
    if ($LASTEXITCODE) { throw 'PRI build failed' }
    Copy-Item windows/README.md $out
    $licenses = New-Item -ItemType Directory -Force "$out/licenses"
    foreach ($meta in Get-ChildItem .venv/Lib/site-packages/nvidia_*.dist-info -Directory) {
        $folder = New-Item -ItemType Directory -Force (Join-Path $licenses.FullName $meta.Name)
        Get-ChildItem $meta.FullName -Filter '*LICENSE*' -File -Recurse | Copy-Item -Destination $folder.FullName
    }
    & "$out/engine/engine.exe" --check
    if ($LASTEXITCODE) { throw 'Engine check failed' }
    $check = Start-Process "$out/VibeTalking.exe" -WindowStyle Hidden -ArgumentList '--check' -PassThru
    if (!$check.WaitForExit(60000) -or $check.ExitCode -ne 0) { throw 'WinUI check failed' }
    if (!$Full) {
        & .venv/Scripts/python.exe scripts/zip_winui.py
    } else {
        & .venv/Scripts/python.exe scripts/zip_winui.py --full
    }
    if ($LASTEXITCODE) { throw 'ZIP failed' }
} finally {
    Pop-Location
}
