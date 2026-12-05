"""Align package versions in a CI checkout before building."""
import os
from pathlib import Path
import plistlib
import re


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "vibe_talking/__init__.py"
    module = source.read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"\n]+)"$', module, flags=re.MULTILINE)
    if match is None:
        raise ValueError("The Python package has no version.")

    ref = os.environ.get("GITHUB_REF", "")
    version = ref.removeprefix("refs/tags/v") if ref.startswith("refs/tags/") else match.group(1)
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is None:
        raise ValueError(f"Expected a release tag vX.Y.Z, got {ref or version!r}.")

    source.write_text(module[:match.start(1)] + version + module[match.end(1):], encoding="utf-8")
    plist = root / "macos/Info.plist"
    metadata = plistlib.loads(plist.read_bytes())
    metadata["CFBundleShortVersionString"] = version
    metadata["CFBundleVersion"] = version
    plist.write_bytes(plistlib.dumps(metadata, sort_keys=False))
    print(f"Building vibe-talking {version} for all platforms.")


if __name__ == "__main__":
    main()
