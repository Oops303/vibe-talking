"""Pack runtime files only, excluding local app state."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

lite = "--full" not in sys.argv
root = Path("dist/lite" if lite else "dist/native")
archive = root.parent / ("VibeTalking-0.4.0-Lite-win-x64.zip" if lite else "VibeTalking-0.4.0-win-x64.zip")
exclude = {"preferences.json", "history.jsonl", ".cache", "logs", "startup-error.log"}
with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6 if lite else 1) as bundle:
    for item in root.rglob("*"):
        path = item.relative_to(root)
        if lite and path.parts[:3] == ("engine", "_internal", "nvidia"):
            continue
        if not item.is_file() or exclude.intersection(path.parts) or item.suffix == ".pdb":
            continue
        bundle.write(item, Path("VibeTalking") / path)
print(archive)
