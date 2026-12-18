#!/usr/bin/env python3
"""Build a small, version-matched registry deployment bundle."""
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

SERVICES = ("server", "browser", "workspace")
FILES = (".env.example", "Caddyfile", "docker-proxy.mjs", "setup.sh", "backup.sh", "restore.sh")


def registry_compose(compose, images, revision):
    if set(images) != set(SERVICES):
        raise ValueError("Exactly three image digests are required")
    services = compose["services"]
    # Fail closed on any new upstream build service until reviewed.
    if {k for k, v in services.items() if "build" in v} != set(SERVICES):
        raise ValueError("Upstream build services changed")
    if services["workspace-network"]["image"] != services["workspace"]["image"]:
        raise ValueError("Upstream workspace-network image changed")
    for service, image in images.items():
        if not re.fullmatch(r"ghcr\.io/[a-z0-9_.-]+/nod-" + service + r"@sha256:[a-f0-9]{64}", image):
            raise ValueError(f"Invalid registry image for {service}")
        del services[service]["build"]
        services[service]["image"] = image
        services[service]["pull_policy"] = "missing"
    services["workspace-network"]["image"] = images["workspace"]
    services["workspace-network"]["pull_policy"] = "missing"
    services["server"]["environment"]["NOD_APP_VERSION"] = revision
    return compose


def main():
    root, destination, version, revision, manifest = sys.argv[1:]
    root, destination = Path(root), Path(destination)
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Invalid version or source revision")
    deployment = root / "deployment/self-host"
    destination.mkdir()
    images = json.loads(Path(manifest).read_text())
    compose = registry_compose(yaml.safe_load((deployment / "compose.yaml").read_text()), images, revision)
    (destination / "compose.yaml").write_text("# Registry distribution generated from upstream self-host Compose.\n" + yaml.safe_dump(compose, sort_keys=False, width=1000))
    for file in FILES:
        shutil.copyfile(deployment / file, destination / file)
    for file in ("LICENSE", "NOTICE", "NOTICE.txt", "NOTICE.md"):
        if (root / file).is_file():
            shutil.copyfile(root / file, destination / file)
    for file in ("setup.sh", "restore.sh"):
        path = destination / file
        # Upstream scripts only print these commands; registry builds need no local source.
        path.write_text(path.read_text().replace("--build --wait", "--no-build --wait"))
    (destination / "source-revision").write_text(revision + "\n")
    (destination / "version").write_text(version + "\n")
    (destination / "architecture").write_text("amd64\n")
    (destination / "images.json").write_text(json.dumps(images, indent=2) + "\n")


if __name__ == "__main__":
    main()
