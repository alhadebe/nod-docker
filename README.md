# Nod Docker

Unofficial, release-only Docker distribution of [n8n-io/nod](https://github.com/n8n-io/nod). Target: **Linux amd64** (Ubuntu server). It is not maintained or endorsed by n8n.

Each successful build uses the exact source commit declared in an official published Nod desktop release, runs upstream's native self-host integration check, publishes three GHCR images, and publishes a small matching deployment bundle after a registry startup check. The Compose file uses image digests, not moving tags. The upstream PostgreSQL, runtime proxy, browser/workspace isolation, networking and resource limits are retained. Only distribution packaging, registry image references and version metadata change. Upstream application source is Apache-2.0 licensed; the original license and any NOTICE are included with the bundle and in the images.

## Setup (new installation)

Requirements: Docker Engine 25+ with Compose, Git, Bash, curl, Python 3 (3.9+), OpenSSL and flock (util-linux). Run as a user with working Docker access. Allow several GB for containers, application data, and backups.

Before installation verify a successful [published release](https://github.com/alhadebe/nod-docker/releases). New GHCR packages may initially be private even though the repository is public; the owner can make all three packages Public on GitHub (Packages → package → Package settings → Change visibility). If intentionally private, log in to GHCR on the server with a read:packages credential; never save the credential in this repo.

```bash
cd ~/dockerapps
git clone https://github.com/alhadebe/nod-docker.git
cd nod-docker
./nodctl install
nano deployment/.env
```

For an existing host-native Caddy proxy, set these values, replacing the example hostname:

```dotenv
PORT=4310
NOD_BIND_ADDRESS=127.0.0.1
NOD_PUBLIC_URL=https://nod.example.com
```

Keep the generated project name, token, vault key and DB password unchanged. Start and check:

```bash
./nodctl start
./nodctl status
```

Caddy (on the host):

```caddyfile
nod.example.com {
    reverse_proxy 127.0.0.1:4310
}
```

If Caddy itself runs in Docker, its loopback is not the host. Preserve an existing working proxy arrangement, or explicitly connect Caddy to a suitable Docker network and restrict access to the Nod endpoint. Do not expose Nod's direct HTTP port on the internet. The generated public URL must exactly match the browser origin. See [upstream existing-proxy documentation](https://nod.n8n.io/docs/deploy/self-host/#use-an-existing-proxy).

## Update

```bash
cd ~/dockerapps/nod-docker
./nodctl update
```

This selects the newest successfully published build, checks its checksum, downloads its matching deployment files, pulls images, and creates a protected local backup *before* changing the running stack. It preserves the existing .env and Compose project (including named volumes), then recreates the services and waits for health checks. An already-installed version is a no-op. It refuses an automatic downgrade. It never deletes volumes. The backup may introduce a short interruption while upstream's backup script stops and restarts services; allow adequate disk space. If startup fails, inspect logs; database migrations mean switching back to old images alone may be unsafe.

Optional Bash alias:

```bash
alias nod-update='(cd ~/dockerapps/nod-docker && ./nodctl update)'
```

To update the management scripts themselves, run `git pull --ff-only` within the nod-docker clone. The normal application update does not need a Git checkout of upstream, Node.js, pnpm, or a local Docker build.

## Troubleshooting: runtime restarts with EACCES

Early versions of the installer extracted the public Docker proxy script with owner-only permissions. The runtime intentionally drops capabilities and cannot read that file. Update the management scripts and start again:

```bash
cd ~/dockerapps/nod-docker
git pull --ff-only
./nodctl start
```

The installer now sets readable permissions on the two non-secret bind mounts (docker-proxy.mjs and Caddyfile) and checks that the runtime proxy answers from the server. If an existing runtime is still restarting, recreate only that container:

```bash
cd ~/dockerapps/nod-docker/deployment
chmod 644 docker-proxy.mjs
docker compose up -d --no-deps --force-recreate runtime
docker compose logs --tail 30 runtime
```

Do not loosen .env or backup permissions, add container capabilities, or expose the runtime port.

## Other commands

```bash
./nodctl status
./nodctl logs
./nodctl stop
./nodctl start
./nodctl backup
```

Use `./nodctl install nod-vX.Y.Z` for a specific already published stable version on a new installation. Backups contain secrets and potentially sensitive data; keep them private and copy to separate protected storage. See upstream's [backup and restore guide](https://nod.n8n.io/docs/deploy/server-operations/). Restore uses the **same source revision** as the saved backup, into a fresh project.

## Migrate from an existing upstream source installation

Do **not** install or start a second Nod stack on the same port. Before migrating, confirm that your running containers were built from the current source checkout and that your existing Compose config is standard (no unaccounted overrides or custom mounts/network changes). Ensure you have a protected independent backup and sufficient space. If using a custom proxy network, preserve that attachment in the new deployment config; the wrapper does not automatically copy Compose overrides.

```bash
cd ~/dockerapps
git clone https://github.com/alhadebe/nod-docker.git
cd nod-docker
./nodctl migrate ~/dockerapps/nod/deployment/self-host
```

The migration only works with upstream's backup script and a clean tracked source checkout, and refuses if that checkout is ahead of or diverges from the stable build revision. It uses the existing .env, including its project name, preserves the existing named volumes, pulls before backing up and recreating containers. The original repository is left intact. Once migrated, use **only** the new deployment to manage that Compose project. Do not run the old source update alias. If the original installation lacks the upstream backup script or uses custom Compose settings, stop and review migration manually.

## Release automation

- Checks upstream's latest stable published release every four hours and after workflow changes. If several releases arrive between checks, only the latest is built automatically.
- Manual [Actions](https://github.com/alhadebe/nod-docker/actions/workflows/release.yml) dispatch accepts a specific official `nod-vX.Y.Z` tag; no prereleases, drafts or arbitrary branches. Already published builds are skipped. Missing/changed release metadata fails closed.
- Publishes `ghcr.io/alhadebe/nod-server:VERSION`, `nod-browser:VERSION`, `nod-workspace:VERSION`, and `:latest` for the current stable version after validation. Historical manual builds do not move latest.
- Deployments consume the immutable registry digests from the matching published asset; **do not** mix image versions or use Watchtower on individual services.
- GitHub-hosted runner builds and smoke checks must finish before a release is published. The first build can take a while. Check workflow logs before installing.
- GHCR images are unofficial; this is not upstream's private server release workflow. It uses public source only.
