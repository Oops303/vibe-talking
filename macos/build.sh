#!/usr/bin/env bash
set -euo pipefail

if [[ $(uname -s) != Darwin || $(uname -m) != arm64 ]]; then
    echo 'Build on an Apple Silicon Mac.' >&2
    exit 1
fi

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
build="$root/build/macos"
dist="$root/dist/macos"
app="$dist/vibe-talking.app"
bundle="$app/Contents/MacOS"
source="$build/whisper.cpp-v1.9.5"

command -v cmake >/dev/null || { echo 'Install CMake before building.' >&2; exit 1; }
xcrun --find swiftc >/dev/null
sdk=$(xcrun --sdk macosx --show-sdk-path)
mkdir -p "$build" "$bundle" "$app/Contents/Resources"

if [[ ! -f "$source/CMakeLists.txt" ]]; then
    archive="$build/whisper.cpp-v1.9.5.tar.gz"
    curl --fail --location --silent --show-error --retry 3 \
        'https://github.com/ggml-org/whisper.cpp/archive/refs/tags/v1.9.5.tar.gz' -o "$archive"
    mkdir -p "$source"
    tar -xzf "$archive" --strip-components 1 -C "$source"
fi

cmake -S "$source" -B "$build/whisper" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 \
    -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DWHISPER_BUILD_TESTS=OFF \
    -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON -DGGML_BACKEND_DL=OFF -DGGML_OPENMP=OFF
cmake --build "$build/whisper" --target whisper-cli --parallel 3

xcrun swiftc -sdk "$sdk" -swift-version 5 -parse-as-library -target arm64-apple-macos14.0 -O \
    "$root/macos/Sources/Whisper.swift" "$root/macos/Tests/CacheSmoke.swift" -o "$build/cache-smoke"
"$build/cache-smoke"
xcrun swiftc -sdk "$sdk" -swift-version 5 -parse-as-library -target arm64-apple-macos14.0 -O \
    "$root"/macos/Sources/*.swift -o "$bundle/VibeTalking"
cp "$build/whisper/bin/whisper-cli" "$bundle/whisper-cli"
cp "$source/LICENSE" "$app/Contents/Resources/whisper.cpp-LICENSE"
cp "$root/macos/Info.plist" "$app/Contents/Info.plist"

codesign --force --sign - "$bundle/whisper-cli"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
"$bundle/whisper-cli" --help >/dev/null 2>&1
ditto -c -k --keepParent "$app" "$dist/vibe-talking-macos-arm64.zip"
printf 'App: %s\nZIP: %s\n' "$app" "$dist/vibe-talking-macos-arm64.zip"
