#!/usr/bin/env bash
set -euo pipefail

if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo 'Build this package on x86-64 Ubuntu 26.04.' >&2
    exit 1
fi
/usr/bin/python3 -c 'import sys; raise SystemExit(sys.version_info[:2] != (3, 14))'

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
version=${VIBE_TALKING_RELEASE_VERSION:-$(sed -n 's/^__version__ = "\([0-9.]*\)"$/\1/p' "$root/vibe_talking/__init__.py")}
if [[ ! "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo 'Expected a numeric x.y.z package version.' >&2
    exit 1
fi
build="$root/build/ubuntu"
dist="$root/dist/ubuntu"
mkdir -p "$build" "$dist"
stage=$(mktemp -d "$build/package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
app="$stage/usr/lib/vibe-talking"
mkdir -p "$app" "$stage/usr/share/ibus/component" "$stage/DEBIAN"

/usr/bin/python3 -m venv "$build/venv"
"$build/venv/bin/python" -m pip --disable-pip-version-check install --only-binary=:all: \
    --no-compile --target "$app/python" "$root[gpu]"
rm -rf -- "$app/python/bin"
install -m 755 "$root/ubuntu/vibe-talking-ibus" "$app/vibe-talking-ibus"
install -m 644 "$root/ubuntu/ibus-component.xml" "$stage/usr/share/ibus/component/vibe-talking.xml"

cat > "$stage/DEBIAN/control" <<EOF
Package: vibe-talking
Version: $version
Section: utils
Priority: optional
Architecture: amd64
Depends: python3 (>= 3.14), python3 (<< 3.15), python3-gi, gir1.2-ibus-1.0, ibus, libportaudio2, libgomp1
Maintainer: vibe-talking contributors
Homepage: https://github.com/Oops303/vibe-talking
Description: Offline GPU push-to-talk dictation for Ubuntu
 An IBus input source using Whisper and NVIDIA CUDA.
EOF

PYTHONPATH="$app/python" /usr/bin/python3 -P -m vibe_talking.ibus_engine --check
dpkg-deb --root-owner-group -Zzstd -z1 --threads-max=2 --build "$stage" "$dist/vibe-talking_${version}_amd64.deb"
