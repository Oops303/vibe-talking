$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$build = Join-Path $root 'build'
$dist = Join-Path $root 'dist'
$bundle = Join-Path $dist 'vibe-talking'
$zip = Join-Path $dist 'vibe-talking-windows-x64.zip'

& (Join-Path $PSScriptRoot 'start.ps1') -SetupOnly
& $python -c "import platform, sys; raise SystemExit(not (sys.platform == 'win32' and platform.machine() == 'AMD64' and sys.maxsize > 2**32))"
if ($LASTEXITCODE -ne 0) { throw 'Building the trial ZIP requires 64-bit Python on Windows x64.' }
& $python -m pip --disable-pip-version-check install 'pyinstaller>=6,<7'
if ($LASTEXITCODE -ne 0) { throw 'Could not install PyInstaller.' }

New-Item -ItemType Directory -Path $build -Force | Out-Null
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

& $python -m PyInstaller --noconfirm --onedir --windowed --noupx --name vibe-talking `
    --distpath $dist --workpath $build --specpath $build `
    --exclude-module pytest `
    --collect-data faster_whisper --collect-binaries ctranslate2 @cudaBinaries `
    (Join-Path $root 'run.py')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }

Copy-Item -LiteralPath (Join-Path $root 'config.json'), (Join-Path $root 'README.md') -Destination $bundle
$licenses = Join-Path $bundle 'licenses'
New-Item -ItemType Directory -Path $licenses -Force | Out-Null
foreach ($metadata in Get-ChildItem -LiteralPath $site -Directory -Filter 'nvidia_*.dist-info') {
    $licenseFiles = @(Get-ChildItem -LiteralPath $metadata.FullName -File -Recurse -Filter '*LICENSE*')
    if ($licenseFiles) {
        $licenseFolder = Join-Path $licenses $metadata.BaseName
        New-Item -ItemType Directory -Path $licenseFolder -Force | Out-Null
        Copy-Item -LiteralPath $licenseFiles.FullName -Destination $licenseFolder
    }
}
for ($attempt = 1; $attempt -le 3; $attempt++) {
    $check = Start-Process -FilePath (Join-Path $bundle 'vibe-talking.exe') -ArgumentList '--check' -Wait -PassThru -WindowStyle Hidden
    if ($check.ExitCode -eq 0) { break }
    if ($attempt -eq 3) { throw 'The packaged executable failed its startup check.' }
    Start-Sleep -Seconds 2
}

Compress-Archive -LiteralPath $bundle -DestinationPath $zip -CompressionLevel Fastest -Force
Write-Host "Trial ZIP: $zip"
