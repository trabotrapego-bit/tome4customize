"""Append the T-Engine bootstrap archive to a freshly linked executable."""
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

source, boot, output = map(Path, sys.argv[1:])
output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
    temporary = Path(handle.name)
try:
    shutil.copy2(source, temporary)
    with zipfile.ZipFile(temporary, "a") as archive:
        archive.write(boot, "bootstrap/boot.lua")
    os.replace(temporary, output)
finally:
    temporary.unlink(missing_ok=True)
