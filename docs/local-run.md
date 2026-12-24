# 不用 Docker 在本机运行（Python + Nginx）

[简体中文](local-run.md) | [English](local-run_EN.md)

没有 Docker 时，可以用本机的 **Python 3** 和 **Nginx** 跑起完整的 static-deploy：总览看板、`/sites/` 预览、HTTP API 和远程 `/mcp`。

- 服务端只用 Python 标准库，**不需要 `pip install`**，仓库里没有 `requirements.txt`，也没有第三方依赖。
- 推荐优先使用 Docker Compose，见 [README 快速开始](../README.md#快速开始)。
- 下面的命令在 Debian/Ubuntu 上实测通过；macOS 可先 `brew install nginx`，如果 `mime.types` 不在 `/etc/nginx/`，请把生成的 `nginx.conf` 里的路径改成实际位置（Homebrew 通常是 `/opt/homebrew/etc/nginx/mime.types`）。

> **⚠️ 仅限局域网**：默认免鉴权，请勿把端口暴露到公网。

## 1. 准备

```bash
git clone https://github.com/soldier-cv/static-deploy.git
cd static-deploy

# Debian / Ubuntu
sudo apt-get install -y python3 nginx
```

## 2. 生成运行目录和 Nginx 配置

在仓库根目录执行。脚本会创建 `.local-run/`（数据目录、看板首页副本和配置文件，已加入 `.gitignore`），并把 `server/nginx.conf` 中的容器路径替换为本机路径：

```bash
python3 scripts/make_local_nginx_conf.py
```

可选参数：`python3 scripts/make_local_nginx_conf.py [运行目录] [端口]`，默认运行目录为仓库下的 `.local-run`，默认端口 `8088`。

## 3. 启动

```bash
RUN_DIR="$PWD/.local-run"
DATA_DIR="$RUN_DIR/data" PORT=8089 python3 server/receiver.py > "$RUN_DIR/receiver.log" 2>&1 &
nginx -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR"
```

如果提示找不到 `nginx`，改用 `/usr/sbin/nginx`。

## 4. 验证

```bash
curl -s http://127.0.0.1:8088/api/health                  # 返回 "status": "ok"
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/   # 200，总览看板
```

- 总览看板：`http://<your-host>:8088/`
- 远程 MCP 端点：`http://<your-host>:8088/mcp`
- 内置接入指引：`http://<your-host>:8088/setup`

如果要让同一局域网的手机访问，请确认防火墙放行 8088 端口；接收服务和 Nginx 都监听在 `0.0.0.0`。

## 5. 停止

```bash
nginx -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR" -s stop
pkill -f "server/receiver.py"
```
