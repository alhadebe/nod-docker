#!/usr/bin/env bash
set -euo pipefail
: "${REVISION:?}" "${VERSION:?}" "${GITHUB_REPOSITORY:?}"
[[ "$(git rev-parse HEAD)" == "$REVISION" ]]
# Package the unchanged upstream application with its own license/notice.
notices=$(mktemp -d)
trap 'rm -rf "$notices"' EXIT
cp LICENSE "$notices/"
for f in NOTICE NOTICE.txt NOTICE.md; do
  if [[ -f "$f" ]]; then cp "$f" "$notices/"; fi
done
for service in server browser workspace; do
  case "$service" in
    server) file=deployment/self-host/Dockerfile ;;
    browser) file=Dockerfile.browser ;;
    workspace) file=Dockerfile.workspace ;;
  esac
  # Add an attribution-only layer; leave all upstream build steps intact.
  { cat "$file"; printf '\nCOPY --from=nod-notices / /usr/share/doc/nod/\n'; } |
    docker buildx build --load --platform linux/amd64 \
      --build-context "nod-notices=$notices" --file - \
      --tag "nod-$service:$REVISION" \
      --label "org.opencontainers.image.source=https://github.com/$GITHUB_REPOSITORY" \
      --label "org.opencontainers.image.revision=$REVISION" \
      --label "org.opencontainers.image.version=$VERSION" \
      --label "org.opencontainers.image.licenses=Apache-2.0" .
done
