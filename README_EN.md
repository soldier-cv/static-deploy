# static-deploy

A LAN showcase for static prototypes and generated images: an AI agent pushes a web prototype or a design image through remote MCP or the HTTP API, and your phone opens the preview straight from the dashboard (a QR code is built in).

[简体中文](README.md) | English

![License](https://img.shields.io/github/license/soldier-cv/static-deploy)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-Stdlib%20Zero--Deps-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Remote%20%26%20Stdio-0F172A)

![static-deploy dashboard](docs/screenshots/dashboard.png)

**Start here**: [Quick Start](#quick-start) · [Admin API and retention](docs/api.md) · [Operations manual](server/OPERATIONS.md) · [Local MCP client](client-mcp/README.md) · [Run without Docker](docs/local-run_EN.md)

---

## Features

- **Tiny and dependency-free**: nginx serves the static files and a pure Python standard-library API receives uploads. No database; about 28 MB of resident memory.
- **Remote MCP with nothing to install**: an AI agent only needs one `/mcp` URL to deploy a web prototype or a design image and get back a clickable preview link.
- **Mobile-first dashboard**: dark cool-gray theme, search by name / description / project slug, single and bulk delete, and an offline QR code so a phone can scan and open a preview.
- **Prototype folders, image previews and version snapshots**: multi-level HTML/CSS/JS/image bundles are unpacked atomically, single design images get a full-screen preview, and a stable `project` slug keeps recent snapshots for comparison.

---

## What it is

When you direct an AI agent on your computer from your phone, the agent usually leaves its output as a local file path that the phone cannot open. `static-deploy` runs a small receiver and dashboard on a LAN or intranet machine, so the agent can upload the result and return a preview link.

**Out of scope**:

- **No public hosting**: authentication is off by default. It is a preview tool for a personal or small-team LAN / intranet VPN, not a public static hosting platform.
- **No database or account system**: project metadata lives in JSON files inside the data directory, which makes backup and migration easy.

---

## Quick Start

### Prerequisites

- A Linux, macOS or Windows host with Docker and Docker Compose, on the same LAN or intranet VPN as your phone.
- No Docker? See [Run locally without Docker](docs/local-run_EN.md) (Python 3 + nginx, Option B below).
- Git, to clone the repository.

### Option A: Docker Compose (recommended)

```bash
git clone https://github.com/soldier-cv/static-deploy.git
cd static-deploy
cp server/.env.example server/.env
docker compose -f server/docker-compose.yml --env-file server/.env up -d
```

The copied `server/.env` works as is. If you want to change something:

- `PORT` (default `8088`) is the host port.
- `DATA_DIR` (default `/data/static-deploy`) is the persistent data directory. If you cannot write to `/data`, set it to a writable path such as `./data` (relative to the `server/` directory).
- `SKILL_SOURCE_DIR` (set to `./skill-source` in the example file) points at an empty directory in the repository. It only matters on the author's own server, which mounts a skill source directory there. Leave it as is.

The stack starts two containers from public images (`nginx:1.31.8-alpine` and `python:3.12-alpine`); nothing is built locally.

### Option B: Python 3 + nginx, without Docker

```bash
git clone https://github.com/soldier-cv/static-deploy.git
cd static-deploy
sudo apt-get install -y python3 nginx      # Debian / Ubuntu
python3 scripts/make_local_nginx_conf.py
RUN_DIR="$PWD/.local-run"
DATA_DIR="$RUN_DIR/data" PORT=8089 python3 server/receiver.py > "$RUN_DIR/receiver.log" 2>&1 &
nginx -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR"
```

No `pip install` is required. Details and stop commands: [docs/local-run_EN.md](docs/local-run_EN.md).

### Check that it is running

Replace `<your-host>` with the server's LAN IP or `localhost`:

- **Dashboard**: `http://<your-host>:8088/`
- **Health check**: `curl -s http://<your-host>:8088/api/health` (success when it returns `status: ok`)
- **Remote MCP endpoint**: `http://<your-host>:8088/mcp`
- **Built-in MCP guide**: `http://<your-host>:8088/setup`

### Connect your AI agent (remote MCP recommended)

**Cursor**: add to `~/.cursor/mcp.json` (or `.cursor/mcp.json` in a project):

```json
{
  "mcpServers": {
    "static-deploy": {
      "url": "http://<your-host>:8088/mcp"
    }
  }
}
```

**Claude Code**:

```bash
claude mcp add --transport http static-deploy http://<your-host>:8088/mcp
```

**Codex**:

```bash
codex mcp add static-deploy --url http://<your-host>:8088/mcp
```

or add this to `~/.codex/config.toml`:

```toml
[mcp_servers.static-deploy]
url = "http://<your-host>:8088/mcp"
```

The endpoint speaks Streamable HTTP and needs no auth header.

The remote endpoint cannot read the agent's disk, so it takes content (`html`, `files`, `image_base64`). To pass local file paths (`source_path` / `image_path`) instead, use the local stdio mode in [client-mcp/README.md](client-mcp/README.md), and set `PREVIEW_SERVER_HOST` to your server (the built-in default is the author's server address). The same applies to the command-line tool `client-mcp/deploy_cli.py`: pass `--host <your-host>`.

### Publish something

Upload a prototype folder as a zip over HTTP:

```bash
cd my-prototype && zip -qr ../my-prototype.zip . && cd ..
curl -s -X POST "http://<your-host>:8088/api/deploy" \
  -H "Content-Type: application/zip" \
  -H "X-Project: my-prototype" \
  -H "X-Project-Name: My%20Prototype" \
  --data-binary @my-prototype.zip
```

The JSON response contains `abs_url`, the full preview link to open on your phone. Through MCP, the agent calls `deploy_static_project` (HTML or text files) or `upload_image` (base64 image) and returns the same link. Reuse the same `project` slug when you iterate, so the main link stays the same.

---

## Deployment

The service is made of two containers:

- `static-deploy-web` (`nginx:alpine`): serves the dashboard (`portal.html`), the static prototypes and acts as the reverse proxy.
- `static-deploy-api` (`python:3.12-alpine`): runs `server/receiver.py`, which receives deployments, unpacks archives safely, applies version retention and serves remote MCP.

All prototype files and metadata are stored under `${DATA_DIR}` (`sites/` and `meta/projects.json`), so upgrading or recreating containers does not lose data.

Common operations (run from the repository root):

```bash
# Status and logs
docker compose -f server/docker-compose.yml --env-file server/.env ps
docker compose -f server/docker-compose.yml --env-file server/.env logs -f

# Reload after changing the configuration
docker compose -f server/docker-compose.yml --env-file server/.env up -d
```

More on backups and operations: [server/OPERATIONS.md](server/OPERATIONS.md).

---

## Configuration

Environment variables live in `server/.env` (full template: [server/.env.example](server/.env.example)):

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8088` | Host port |
| `DATA_DIR` | `/data/static-deploy` | Persistent directory for unpacked sites and metadata |
| `SKILL_SOURCE_DIR` | `/opt/code/resource-mgr` | Optional skill source mount used only by the author's server. `server/.env.example` sets `./skill-source` so a fresh install does not need that path |
| `API_TOKEN` | empty (no auth) | When set, `POST /api/deploy` and `DELETE /api/projects/<id>` require `Authorization: Bearer <token>` |
| `KEEP_PER_TITLE` | `3` | Newest versions kept per normalized title when `X-Project` is not sent |
| `KEEP_SNAPSHOTS` | `3` | Snapshots kept when a stable `X-Project` slug is sent (`0` keeps only the current version) |
| `ZIP_MAX_TOTAL_BYTES` | `2147483648` (2 GB) | Maximum total unpacked size of one zip, in bytes |
| `ZIP_MAX_SINGLE_BYTES` | `268435456` (256 MB) | Maximum unpacked size of one file in a zip, in bytes |
| `ZIP_MAX_FILE_COUNT` | `10000` | Maximum number of files and directories in a zip |

---

## Known Limitations

- **⚠️ Security boundary: no authentication by default, never expose it to the public internet.** `API_TOKEN` is empty by default, so upload and delete endpoints are unauthenticated, and `/api/projects` and `/mcp` are always unauthenticated. **Use this service only on a LAN or an intranet VPN. Do not reverse-proxy it or forward its port to the public internet.**
- **LAN addresses in returned links**: `abs_url` uses the `Host` header of the request. If the agent calls `http://127.0.0.1:8088`, the returned link points to `127.0.0.1`, which a phone cannot open. Call the server by its LAN IP so the link works on the phone.
- **Upload size limits**: the HTTP deploy body is limited to 100 MB, and remote MCP content to 20 MB.
- **No database and no cross-node locking**: metadata is a single-machine JSON file plus directory scans. Fine for personal or light intranet use, not for high-concurrency multi-node deployments.
- **Client defaults point at the author's server**: `client-mcp` (stdio MCP and CLI) defaults to the author's host. Set `PREVIEW_SERVER_HOST` or pass `--host`.

---

## Documentation and Development

- [docs/api.md](docs/api.md): admin API, title normalization and version retention (Chinese)
- [server/OPERATIONS.md](server/OPERATIONS.md): operations manual and unpack limits (Chinese)
- [docs/local-run_EN.md](docs/local-run_EN.md): run without Docker using Python 3 and nginx
- [client-mcp/README.md](client-mcp/README.md): local stdio MCP server and command-line deploy tool (Chinese)
- [skills-client/README.md](skills-client/README.md): skill registry client (Chinese)
- [mcp/README.md](mcp/README.md): source directory of the MCP guide (Chinese)
- [tools/verify/README.md](tools/verify/README.md): standalone verification scripts (Chinese)

With the service running, run the built-in MCP self-test:

```bash
python3 tools/selftest_mcp.py http://127.0.0.1:8088
```

---

## License

Released under the [MIT License](LICENSE).
