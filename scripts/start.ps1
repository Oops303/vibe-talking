param(
    [switch]$Foreground,
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runScript = Join-Path $projectRoot 'run.py'
$venv = Join-Path $projectRoot '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
$pythonw = Join-Path $venv 'Scripts\pythonw.exe'
$probe = 'import sys; raise SystemExit(sys.version_info < (3, 11))'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    $basePython = $null
    if ($launcher) {
        $basePython = & $launcher.Source -3 -c "import sys; print(sys.executable) if sys.version_info >= (3, 11) else None" 2>$null
    }
    if (-not $basePython) {
        $candidates = @(Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object Source)
        $installRoot = Join-Path $env:LOCALAPPDATA 'Programs\Python'
        $candidates += @(Get-ChildItem -LiteralPath $installRoot -Directory -ErrorAction SilentlyContinue |
            ForEach-Object { Join-Path $_.FullName 'python.exe' })
        foreach ($candidate in $candidates | Select-Object -Unique) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                & $candidate -c $probe 2>$null
                if ($LASTEXITCODE -eq 0) {
                    $basePython = $candidate
                    break
                }
            }
        }
    }
    if (-not $basePython) {
        throw 'Python 3.11+ is required for the source version. Install it from https://www.python.org/downloads/windows/ or use the portable ZIP.'
    }
    & $basePython -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv.' }
}

& $python -c $probe
if ($LASTEXITCODE -ne 0) { throw 'The project .venv needs Python 3.11 or newer. Recreate it with a supported Python.' }
& $python $runScript --check 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing vibe-talking dependencies in .venv...'
    & $python -m pip install "$($projectRoot)[gpu]"
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. See pip output above.' }
    & $python $runScript --check
    if ($LASTEXITCODE -ne 0) { throw 'Runtime dependency check failed.' }
}

if ($SetupOnly) { return }
if ($Foreground) {
    & $python $runScript
    exit $LASTEXITCODE
}
Start-Process -FilePath $pythonw -ArgumentList ('"' + $runScript + '"') -WindowStyle Hidden
