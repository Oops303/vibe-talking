$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv/Scripts/python.exe'
$build = Join-Path $root 'build'
$dist = Join-Path $root 'build/native-worker'
$site = Join-Path $root '.venv\Lib\site-packages'
$cudaBinaries = @()
foreach ($component in @('cudnn', 'cublas', 'cuda_nvrtc')) {
    $bin = Join-Path $site "nvidia\$component\bin"
    $libraries = @(Get-ChildItem -LiteralPath $bin -Filter '*.dll' -File)
    if (-not $libraries) { throw "Missing CUDA libraries in $bin." }
    foreach ($library in $libraries) {
        $cudaBinaries += @('--add-binary', "$($library.FullName):nvidia/$component/bin")
    }
}

& $python -X noadaptive -m PyInstaller --noconfirm --onedir --console --paths $root --exclude-module PySide6 --noupx --name engine `
    --distpath $dist --workpath $build --specpath $build `
    --exclude-module setuptools --exclude-module pytest `
    --collect-data faster_whisper --collect-binaries ctranslate2 @cudaBinaries `
    (Join-Path $root 'windows/engine.py')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
