#!/usr/bin/env python3
"""Select the exact source used by a published, stable upstream release."""
import json
import os
import re
import subprocess

TAG = re.compile(r"nod-v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], text=True))


def parse_release(release):
    tag = release.get("tag_name", "")
    if not TAG.fullmatch(tag) or release.get("draft") is not False or release.get("prerelease") is not False:
        raise ValueError("Not an official published stable Nod release")
    if not release.get("published_at"):
        raise ValueError("Release has not been published")
    # The release tag points at a desktop metadata commit; use the documented build source.
    revisions = re.findall(r"^Source: `([0-9a-f]{40})`\s*$", release.get("body") or "", re.M)
    if len(revisions) != 1:
        raise ValueError("Missing or ambiguous official build-source revision")
    return tag, revisions[0]


def main():
    requested = os.environ.get("REQUESTED_TAG", "").strip()
    if requested and not TAG.fullmatch(requested):
        raise ValueError("Use an official nod-vX.Y.Z release tag")
    upstream = "repos/n8n-io/nod"
    latest = api(f"{upstream}/releases/latest")
    release = api(f"{upstream}/releases/tags/{requested}") if requested else latest
    tag, revision = parse_release(release)
    comparison = api(f"{upstream}/compare/{revision}...{tag}")
    if comparison["status"] not in ("ahead", "identical") or comparison["behind_by"]:
        raise ValueError("Build source is not an ancestor of the official release tag")
    repository = os.environ["GITHUB_REPOSITORY"]
    # Query by tag (including drafts visible to our token). A 404 means no published release.
    result = subprocess.run(
        ["gh", "api", f"repos/{repository}/releases/tags/{tag}"],
        text=True, capture_output=True,
    )
    if result.returncode == 0:
        existing = json.loads(result.stdout)
        if existing.get("draft"):
            raise ValueError("An incomplete draft exists; inspect/delete it before retrying")
        names = {a["name"] for a in existing["assets"]}
        if not {"nod-docker-linux-amd64.tar.gz", "nod-docker-linux-amd64.tar.gz.sha256"} <= names:
            raise ValueError("Existing release is incomplete; inspect it manually")
        if f"Source revision: `{revision}`" not in existing.get("body", ""):
            raise ValueError("Published upstream source changed; inspect manually")
        skip = "true"
    elif "HTTP 404" in result.stderr:
        skip = "false"
    else:
        raise RuntimeError(result.stderr)
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        for key, value in {
            "tag": tag, "version": tag.removeprefix("nod-v"), "revision": revision,
            "skip": skip, "latest": str(tag == latest["tag_name"]).lower(),
        }.items():
            print(f"{key}={value}", file=output)
    print(f"{tag}: {revision}, already published={skip}")


if __name__ == "__main__":
    main()
