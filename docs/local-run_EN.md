# Run locally without Docker (Python + Nginx)

[简体中文](local-run.md) | [English](local-run_EN.md)

If you don't have Docker, you can run the full static-deploy stack with your system's **Python 3** and **Nginx**: the dashboard, `/sites/` previews, the HTTP API and the remote `/mcp` endpoint.

- The server uses only the Python standard library. **No `pip install` is needed**; there is no `requirements.txt` and there are no third-party dependencies.
- Docker Compose is still the recommended path; see [Quick Start in the English README](../README_EN.md#quick-start).
- The commands below were tested on Debian/Ubuntu. On macOS, install nginx with `brew install nginx`; if `mime.types` is not in `/etc/nginx/`, change that path in the generated `nginx.conf` (Homebrew usually uses `/opt/homebrew/etc/nginx/mime.types`).

> **⚠️ LAN only**: authentication is off by default. Do not expose the port to the public internet.

## 1. Prepare

```bash
git clone https://github.com/soldier-cv/static-deploy.git
cd static-deploy

# Debian / Ubuntu
sudo apt-get install -y python3 nginx
```

## 2. Generate the run directory and nginx config

Run this from the repository root. The script creates `.local-run/` (data directory, a copy of the dashboard and config files; ignored by git) and rewrites the container paths in `server/nginx.conf` to local paths:

```bash
python3 scripts/make_local_nginx_conf.py
```

Optional arguments: `python3 scripts/make_local_nginx_conf.py [RUN_DIR] [PORT]`. The default run directory is `.local-run` inside the repository, and the default port is `8088`.

## 3. Start

```bash
RUN_DIR="$PWD/.local-run"
DATA_DIR="$RUN_DIR/data" PORT=8089 python3 server/receiver.py > "$RUN_DIR/receiver.log" 2>&1 &
nginx -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR"
```

If `nginx` is not found, use `/usr/sbin/nginx` instead.

## 4. Verify

```bash
curl -s http://127.0.0.1:8088/api/health                  # returns "status": "ok"
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/   # 200, the dashboard
```

- Dashboard: `http://<your-host>:8088/`
- Remote MCP endpoint: `http://<your-host>:8088/mcp`
- Built-in setup guide: `http://<your-host>:8088/setup`

To open previews from a phone on the same LAN, make sure your firewall allows port 8088. Both the receiver and nginx listen on `0.0.0.0`.

## 5. Stop

```bash
nginx -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR" -s stop
pkill -f "server/receiver.py"
```
