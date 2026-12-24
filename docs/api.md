# 管理接口与版本保留策略

`static-deploy` 服务端全部基于 Python 标准库实现，无数据库、无后台守护线程；版本保留策略在写入时执行，孤儿目录对账通过目录扫描完成。

## 管理 API 列表

> 若 `server/.env` 中设置了非空 `API_TOKEN`，写操作（`POST /api/deploy`、`DELETE /api/projects/<id>`）需携带请求头 `Authorization: Bearer <token>`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/api/deploy` | 上传 ZIP 原型包或单张图片。支持请求头 `X-Project-Name`、`X-Project-Desc`、`X-Project-Type`（`html` / `image`）、`X-Entry-File` 与可选稳定标识 `X-Project` |
| `GET` | `/api/projects` | 获取项目列表，每条记录包含 `size_bytes`（项目目录内普通文件大小之和，不含符号链接） |
| `DELETE` | `/api/projects/<id>` | 仅删除已在元数据中登记的记录与对应目录；不存在或未登记的目录返回 `404` 且不改动磁盘 |
| `GET` | `/api/orphans` | 扫描容器内 `/data/sites/` 下存在但元数据未登记的目录，返回 `[{name, size_bytes, mtime}]`（仅报告，不删除） |
| `GET` | `/api/health` | 返回 `status`、`timestamp`、`meta_disk_consistent`（元数据与磁盘一致且孤儿数为 0）与 `orphan_count` |
| `POST` | `/api/skills-refresh` | 写入技能镜像刷新标记文件，供宿主机异步同步任务消费 |

## 版本保留与稳定 `X-Project` 槽位

### 1. 未传 `X-Project`（按标题自动清理）

- 每次写入生成新的项目 ID，同一归一化标题只保留最新 `KEEP_PER_TITLE` 版（默认 `3`），更旧的目录与元数据条目在本次请求中自动删除。
- 响应包含 `removed_old`（被删 ID 列表）；发生清理时会向 `meta/cleanup.log` 追加一行 JSON（含 `ts`、`removed_ids`、`kept_ids`）。
- **标题归一化规则**：先执行 Unicode NFKC（全角字母数字折为半角），移除全部空白字符（普通空格、全角空格、换行、制表符），再执行 Unicode `casefold`；保留汉字与标点。例如 `活动页`、`活动 页`、`活　动页` 归为同一组，而 `活动页` 与 `活动页 2` 属于不同组。

### 2. 传入稳定 `X-Project`（固定主链接 + 历史快照）

- 迭代同一原型或重画同一设计图时，推荐复用同一个 `X-Project` slug（非法 slug 返回 `400`）。
- 主链接始终覆盖为最新内容，上一版自动归档到 `/sites/<slug>/versions/<n>/`，最多保留最近 `KEEP_SNAPSHOTS` 版历史快照（默认 `3`，设为 `0` 则仅保留当前版）。
- 响应额外返回 `version` 与 `snapshot_count`；带 `project` 字段的记录不参与按标题清理。
- 总览看板 `portal.html` 支持在预览弹窗内直接切换当前版与历史快照对比，并支持一键复制项目 slug。

## 上传与解压安全限制

- HTTP 请求体上限：**100MB**（Nginx 放行至 `110M`，由 API 返回规范 JSON `413`）。
- 远程 MCP 内容解码上限：**20MB**。
- ZIP 解压三道防线（均可通过环境变量覆盖）：总解压体积 `ZIP_MAX_TOTAL_BYTES`（默认 2GB）、单文件 `ZIP_MAX_SINGLE_BYTES`（默认 256MB）、文件/目录数 `ZIP_MAX_FILE_COUNT`（默认 10000）。超限会自动清理半成品目录并在 JSON 中返回上限说明。
