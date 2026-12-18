#!/usr/bin/env python3
"""Extract only expected public deployment files; preserve private secret handling."""
import os
from pathlib import Path
import shutil
import sys
import tarfile

REQUIRED = {".env.example", "Caddyfile", "docker-proxy.mjs", "setup.sh",
            "backup.sh", "restore.sh", "compose.yaml", "source-revision",
            "version", "architecture", "images.json", "LICENSE"}
ALLOWED = REQUIRED | {"NOTICE", "NOTICE.txt", "NOTICE.md"}
# These source/config files are bind-mounted into containers without DAC_OVERRIDE.
# They contain no generated secrets. All other extracted files stay owner-only.
MOUNTS = {"docker-proxy.mjs", "Caddyfile"}


def extract(archive_path, destination):
    seen = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        for m in archive:
            if m.name in {".", "./"} and m.isdir():
                continue
            name = m.name.removeprefix("./")
            if name not in ALLOWED or name in seen or not m.isfile() or m.size > 20 * 1024 * 1024:
                raise ValueError(f"Unexpected archive entry: {m.name}")
            seen.add(name)
            with archive.extractfile(m) as source, (Path(destination) / name).open("xb") as dest:
                shutil.copyfileobj(source, dest)
                os.fchmod(dest.fileno(), 0o644 if name in MOUNTS else 0o600)
    if not REQUIRED <= seen:
        raise ValueError("Incomplete deployment bundle")


if __name__ == "__main__":
    extract(sys.argv[1], sys.argv[2])
