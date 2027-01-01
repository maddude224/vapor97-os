"""Rebuild the two portable installers from the Vapor98SE directory."""
import gzip
import hashlib
from io import BytesIO
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
WRAPPER = '''#!/usr/bin/env bash
# Vaporwave 98 SE for Omarchy. The default action adds a separate theme.
# bash Vapor98SE.run [install|taskbar|login|login-restore|memphis|memphis-pixel|memphis-97|activate [--bottom]|restore|status|remove]
set -euo pipefail
exec python3 -IB - "$0" "$@" <<'V98SE_PAYLOAD'
from pathlib import Path
from io import BytesIO
import hashlib, subprocess, sys, tarfile, tempfile
payload = Path(sys.argv[1]).read_bytes().split(b"\\nV98SE_PAYLOAD\\n", 1)[-1]
if hashlib.sha256(payload).hexdigest() != "@DIGEST@":
    sys.exit("Vapor98SE archive checksum failed. Copy the original file again.")
with tempfile.TemporaryDirectory(prefix="vapor98se-") as directory:
    with tarfile.open(mode="r:gz", fileobj=BytesIO(payload)) as archive:
        archive.extractall(directory, filter="data")
    sys.exit(subprocess.call(["bash", str(Path(directory)/"vapor98se"/"install.sh"), *sys.argv[2:]]))
V98SE_PAYLOAD
'''


def build():
    raw = BytesIO()
    paths = sorted(ROOT.rglob("*"))
    with tarfile.open(mode="w", fileobj=raw, format=tarfile.USTAR_FORMAT) as archive:
        for path in paths:
            rel = path.relative_to(ROOT)
            if any(p.startswith(".") or p == "__pycache__" for p in rel.parts):
                continue
            if path.is_symlink():
                raise ValueError(f"Unexpected link: {rel}")
            if not path.is_file() or path.suffix == ".pyc":
                continue
            data = path.read_bytes()
            if path.suffix not in (".png", ".jpg", ".ttf") and rel.parent.name != "cursors":
                data = data.replace(b"\r\n", b"\n")
            info = tarfile.TarInfo("vapor98se/" + rel.as_posix())
            info.size = len(data)
            info.mode = 0o755 if path.suffix == ".sh" or path.name == "vapor98se-media" else 0o644
            archive.addfile(info, BytesIO(data))
    payload = gzip.compress(raw.getvalue(), compresslevel=9, mtime=0)
    digest = hashlib.sha256(payload).hexdigest()
    wrapper = WRAPPER.replace("@DIGEST@", digest).encode()
    for name, data in [("vapor98se.tar.gz", payload), ("Vapor98SE.run", wrapper + payload)]:
        (ROOT.parent / name).write_bytes(data)
        print(name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    build()
