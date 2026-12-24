# static-deploy

简体中文 | [English](README_EN.md)

局域网静态原型与生图展示平台：AI Agent 通过远程 MCP 或 HTTP API 一键推送网页原型与设计图，手机扫码即可在总览看板直达预览。

![License](https://img.shields.io/github/license/soldier-cv/static-deploy)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-Stdlib%20Zero--Deps-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Remote%20%26%20Stdio-0F172A)

![static-deploy 总览看板](docs/screenshots/dashboard.png)

**获取与入口**：[克隆并启动](#快速开始) · [管理 API 与保留策略](docs/api.md) · [运维手册](server/OPERATIONS.md) · [本机 MCP 客户端](client-mcp/README.md)

---

## 核心特性

- **极简轻量、零外部依赖**：由 Nginx 静态直发与纯 Python 标准库 API 组成，无需数据库，常驻内存约 28MB。
- **远程 MCP 零安装**：AI Agent 只需填写一个 `/mcp` URL 即可自动部署网页原型或设计图，并返回可点击预览链接。
- **移动端优先总览看板**：冷灰暗黑主题，支持按名称 / 描述 / project slug 搜索、单卡与批量删除、内置离线二维码手机扫码秒开。
- **原型目录打包与历史快照对比**：支持多级 HTML/CSS/JS/图片原子解包、单张设计图全屏预览，以及基于稳定 `project` slug 的历史版本快照对比。

---

## 是什么

当你用手机远程指挥电脑上的 AI Agent 写前端原型或生成设计图时，Agent 输出的往往是本机文件路径，手机上根本看不了。`static-deploy` 在局域网/内网服务器上提供一个轻量接收端与总览看板，让 Agent 自动上传并回传预览链接。

**明确不做什么**：

- **不面向公网托管**：默认免鉴权，定位为个人或小团队局域网/内网 VPN 预览工具，不是公网静态托管平台。
- **不引入复杂数据库与账号体系**：项目元数据直接存放在持久化目录的 JSON 文件中，易于备份与迁移。

---

## 快速开始

### 前置条件

- 已安装 Docker 与 Docker Compose 的 Linux / macOS / Windows 主机（与手机处于同一局域网或内网 VPN）
- 没有 Docker 时，可用本机 Python 3 + Nginx 运行，见 [docs/local-run.md](docs/local-run.md)

### 1. 克隆并准备配置

```bash
git clone https://github.com/soldier-cv/static-deploy.git
cd static-deploy
cp server/.env.example server/.env
```

按需编辑 `server/.env`，确认 `PORT`（默认 `8088`）与持久化目录 `DATA_DIR`（默认 `/data/static-deploy`，如无 `/data` 写入权限可改为本机任意可写目录，例如 `./data`）。

复制出来的 `server/.env` 可直接使用，无需修改。其中 `SKILL_SOURCE_DIR=./skill-source` 指向仓库内的空目录，仅作者服务器需要改成自己的技能真源目录，外部用户保持默认即可，不必再手动编辑 `docker-compose.yml`。

### 2. 启动服务

```bash
docker compose -f server/docker-compose.yml --env-file server/.env up -d
```

### 3. 验证服务运行

将下方 `<your-host>` 替换为你的服务器局域网 IP 或 `localhost`：

- **总览看板**：`http://<your-host>:8088/`
- **健康检查**：`curl -s http://<your-host>:8088/api/health`（返回 `status: ok` 即成功）
- **远程 MCP 端点**：`http://<your-host>:8088/mcp`
- **内置 MCP 接入指引**：`http://<your-host>:8088/setup`

### 4. 配置 AI Agent 接入（推荐远程 MCP）

在支持远程 MCP 的客户端（如 Cursor、Claude 等）中添加：

```json
{
  "mcpServers": {
    "static-deploy": {
      "url": "http://<your-host>:8088/mcp"
    }
  }
}
```

如需直接传递本机文件路径（`source_path` / `image_path`），可使用本机 stdio 模式，详见 [client-mcp/README.md](client-mcp/README.md)。

其他客户端的远程 MCP 接入方式：

```bash
# Claude Code
claude mcp add --transport http static-deploy http://<your-host>:8088/mcp

# Codex
codex mcp add static-deploy --url http://<your-host>:8088/mcp
```

> 本机 stdio 客户端与命令行工具 `client-mcp/deploy_cli.py` 默认连接作者服务器地址，外部用户请设置 `PREVIEW_SERVER_HOST=<your-host>` 或加 `--host <your-host>`。

---

## 部署

服务由两个容器组成：

- `static-deploy-web`（`nginx:alpine`）：托管总览看板 `portal.html`、静态原型文件与反向代理。
- `static-deploy-api`（`python:3.12-alpine`）：运行 `server/receiver.py`，负责接收部署、安全解压、版本保留与远程 MCP。

所有原型文件与元数据均持久化在 `${DATA_DIR}`（`sites/` 与 `meta/projects.json`），升级或重建容器不丢数据。

常用运维命令（在仓库根目录执行）：

```bash
# 查看状态与日志
docker compose -f server/docker-compose.yml --env-file server/.env ps
docker compose -f server/docker-compose.yml --env-file server/.env logs -f

# 修改配置后重新加载
docker compose -f server/docker-compose.yml --env-file server/.env up -d
```

更多备份与运维细节见 [server/OPERATIONS.md](server/OPERATIONS.md)。

---

## 配置

环境变量定义在 `server/.env`（完整模板见 [server/.env.example](server/.env.example)）：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PORT` | `8088` | 宿主机对外监听端口 |
| `DATA_DIR` | `/data/static-deploy` | 持久化目录，存放解压后的静态站点与元数据 |
| `API_TOKEN` | 空（免鉴权） | 设置后，`POST /api/deploy` 与 `DELETE /api/projects/<id>` 需携带 `Authorization: Bearer <token>` |
| `KEEP_PER_TITLE` | `3` | 未传 `X-Project` 时，同一归一化标题保留的最新版本数 |
| `KEEP_SNAPSHOTS` | `3` | 传入稳定 `X-Project` slug 时保留的历史快照数（`0` 表示仅留当前版） |
| `ZIP_MAX_TOTAL_BYTES` | `2147483648` (2GB) | 单次 ZIP 解压后总大小上限（字节） |
| `ZIP_MAX_SINGLE_BYTES` | `268435456` (256MB) | ZIP 内单文件解压大小上限（字节） |
| `ZIP_MAX_FILE_COUNT` | `10000` | ZIP 内最大文件数与目录数上限 |

---

## 已知限制

- **⚠️ 安全边界（默认免鉴权，严禁暴露公网）**：`API_TOKEN` 默认为空，写入与删除接口均不鉴权，且 `/api/projects` 与 `/mcp` 始终免鉴权。**本服务仅限局域网或内网 VPN 环境使用，请勿直接反代或端口映射到公网。**
- **返回链接使用请求中的主机名**：`abs_url` 取自请求的 `Host`。如果 Agent 通过 `http://127.0.0.1:8088` 调用，返回的链接也是 `127.0.0.1`，手机打不开；请用服务器的局域网 IP 访问。
- **客户端默认地址是作者服务器**：`client-mcp` 默认连接作者主机，外部用户需设置 `PREVIEW_SERVER_HOST` 或传 `--host`。
- **上传体积限制**：HTTP 部署请求体上限 100MB，远程 MCP 内容上限 20MB。
- **无数据库与并发锁隔离**：元数据基于单机 JSON 文件与目录扫描，适合个人或轻量内网场景，不适合高并发多节点部署。

---

## 文档与开发

- [docs/api.md](docs/api.md)：管理接口说明、标题归一化规则与版本保留策略
- [server/OPERATIONS.md](server/OPERATIONS.md)：服务端运维手册与解压限制说明
- [docs/local-run.md](docs/local-run.md)：不用 Docker，用 Python 3 + Nginx 在本机运行
- [README_EN.md](README_EN.md)：English README
- [client-mcp/README.md](client-mcp/README.md)：本机 stdio MCP 与命令行部署工具
- [skills-client/README.md](skills-client/README.md)：技能注册表客户端说明
- [mcp/README.md](mcp/README.md)：MCP 接入文档源目录
- [tools/verify/README.md](tools/verify/README.md)：独立验收脚本集说明

服务启动后可运行内置 MCP 验收自测：

```bash
python3 tools/selftest_mcp.py http://127.0.0.1:8088
```

---

## 许可与致谢

本项目基于 [MIT License](LICENSE) 开源。
