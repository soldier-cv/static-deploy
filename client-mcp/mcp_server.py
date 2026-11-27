#!/usr/bin/env python3
"""
局域网静态原型与生图展示中心 - 本地 MCP Server (Model Context Protocol)
纯 Python 标准库编写，零外部依赖，即插即用。
供 Cursor, Claude Desktop, Antigravity 等 AI Agent 直接调用。
"""

import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

# 默认配置（可通过环境变量覆盖）
SERVER_HOST = os.environ.get("PREVIEW_SERVER_HOST", "100.64.0.88")
SERVER_PORT = os.environ.get("PREVIEW_SERVER_PORT", "8088")
API_TOKEN = os.environ.get("PREVIEW_API_TOKEN", "") or ""
API_BASE_URL = f"http://{SERVER_HOST}:{SERVER_PORT}"


# 默认打包时跳过的无关目录与系统垃圾文件，避免触发 100MB / 10000 文件数上限
IGNORED_DIR_NAMES = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
}
IGNORED_FILE_NAMES = {".DS_Store", "Thumbs.db"}


def create_zip_from_path(source_path, include_ignored=False):
    """将本地路径打成 ZIP 二进制字节流"""
    source_path = os.path.abspath(source_path)
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"本地路径不存在: {source_path}")

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as z:
        if os.path.isfile(source_path):
            z.write(source_path, os.path.basename(source_path))
        else:
            for root, dirs, files in os.walk(source_path):
                if not include_ignored:
                    dirs[:] = [d for d in dirs if d not in IGNORED_DIR_NAMES]
                for f in files:
                    if not include_ignored and f in IGNORED_FILE_NAMES:
                        continue
                    full_file = os.path.join(root, f)
                    if os.path.islink(full_file):
                        continue
                    rel_path = os.path.relpath(full_file, source_path)
                    z.write(full_file, rel_path)

    zip_buffer.seek(0)
    return zip_buffer.read()


def _project_header(project):
    """X-Project 服务端不 unquote。latin-1 能装下就原样送，否则 quote 成 ASCII。"""
    if not isinstance(project, str):
        raise RuntimeError("project 必须是字符串")
    try:
        project.encode("latin-1")
    except UnicodeEncodeError:
        return urllib.parse.quote(project, safe="")
    return project


def send_deploy_request(file_bytes, project_name, description, project_type="html", entry_file="index.html", project=None):
    """向 88 服务器发送部署请求。project 为 None 时不传 X-Project，行为与以前相同。"""
    url = f"{API_BASE_URL}/api/deploy"
    headers = {
        "X-Project-Name": urllib.parse.quote(project_name),
        "X-Project-Desc": urllib.parse.quote(description),
        "X-Project-Type": project_type,
        "X-Entry-File": entry_file,
        "Content-Type": "application/octet-stream",
        "Content-Length": str(len(file_bytes))
    }
    if project is not None:
        headers["X-Project"] = _project_header(project)
    if API_TOKEN:
        headers["Authorization"] = f"Bearer {API_TOKEN}"

    req = urllib.request.Request(url, data=file_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            res_data = resp.read().decode("utf-8")
            return json.loads(res_data)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError("部署失败 HTTP %s: %s" % (e.code, body))


def fetch_projects():
    """获取服务器上的所有项目"""
    url = f"{API_BASE_URL}/api/projects"
    headers = {}
    if API_TOKEN:
        headers["Authorization"] = f"Bearer {API_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


# 工具定义列表 (MCP Tools Schema)
TOOLS = [
    {
        "name": "deploy_static_project",
        "description": "【核心工具】将本机开发的静态原型（HTML/CSS/JS/图片文件夹或单HTML文件）打包上传至局域网 88 服务器（100.64.0.88），并返回可在手机端直接打开的局域网在线预览链接与二维码访问地址。迭代修改同一原型必须复用同一个 project（稳定 slug），主链接 /sites/<slug>/ 保持不变，上一版转存到 /sites/<slug>/versions/<版本号>/，每个 project 只留最近 3 版快照。不传 project 时每次生成新 id，按标题保留最新 3 版。只有真正不同的方案才不传 project 或另起新 slug。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_path": {
                    "type": "string",
                    "description": "本地原型文件或目录的绝对路径，例如: D:\\project\\cart_demo 或 D:\\project\\demo\\index.html"
                },
                "project": {
                    "type": "string",
                    "description": "稳定项目 slug，可选。迭代同一原型时必须复用同一个值。只允许小写字母、数字和短横线，长度 1 到 64，不能以短横线开头或结尾。禁止路径字符。非法值会报错而不是另建站点。不传则每次新 id，按标题保留最新 3 版。"
                },
                "project_name": {
                    "type": "string",
                    "description": "项目的中文名称，例如: '生鲜电商购物车移动端原型'。同一 project 下可以改，不会因此换链接。"
                },
                "description": {
                    "type": "string",
                    "description": "项目的中文功能描述，例如: '包含优惠券抵扣交互与支付确认弹窗原型，已适配手机视口'"
                },
                "entry_file": {
                    "type": "string",
                    "description": "入口文件名，默认为 index.html",
                    "default": "index.html"
                }
            },
            "required": ["source_path", "project_name", "description"]
        }
    },
    {
        "name": "upload_image",
        "description": "将本机生成的 AI 概念图/原型设计图上传至局域网 88 服务器，生成移动端可随时全屏手势阅览的直达链接。迭代重画同一张图时可传同一个 project（稳定 slug），主链接覆盖为最新图，旧版自动转存到 /sites/<slug>/versions/<版本号>/。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_path": {
                    "type": "string",
                    "description": "本地图片的绝对路径，例如: D:\\images\\concept.png"
                },
                "project": {
                    "type": "string",
                    "description": "稳定项目 slug，可选。重画同一张图时复用同一个值，主链接不变，旧版自动转存快照。只允许小写字母、数字和短横线，长度 1 到 64。"
                },
                "project_name": {
                    "type": "string",
                    "description": "图片的中文标题，例如: '赛博朋克咖啡馆视觉概念图'"
                },
                "description": {
                    "type": "string",
                    "description": "图片的中文描述，例如: '由 Agent 调参生成的 4K 概念视觉海报'"
                }
            },
            "required": ["image_path", "project_name", "description"]
        }
    },
    {
        "name": "list_projects",
        "description": "查询局域网 88 服务器上最近已部署的所有静态原型与效果图列表（含稳定 project slug 与版本号，便于迭代复用）。",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    }
]


def handle_tool_call(name, args):
    """执行具体的 MCP Tool 操作"""
    if name == "deploy_static_project":
        source_path = args.get("source_path")
        project_name = args.get("project_name")
        description = args.get("description")
        entry_file = args.get("entry_file", "index.html")
        project = args.get("project", None)
        if project is not None and not isinstance(project, str):
            return {"error": "project 必须是字符串"}

        if not os.path.exists(source_path):
            return {"error": f"找不到本地路径: {source_path}"}

        # 打包上传
        zip_bytes = create_zip_from_path(source_path)
        res = send_deploy_request(
            zip_bytes, project_name, description,
            project_type="html", entry_file=entry_file, project=project,
        )

        full_preview_url = f"{API_BASE_URL}{res['url']}"
        portal_url = f"{API_BASE_URL}/"

        reply_text = (
            f"已成功将静态原型部署至 88 服务器！\n\n"
            f"项目名称：{project_name}\n"
            f"手机端在线预览地址：{full_preview_url}\n"
            f"总览控制台地址：{portal_url}\n\n"
            f"（只要手机处于局域网 Wi-Fi 下，点击上方链接即可在手机上秒开体验该原型）"
        )
        if res.get("project"):
            reply_text += "\nproject：%s" % res.get("project")
        if res.get("version") is not None:
            reply_text += "\n版本：%s\n快照：%s" % (res.get("version"), res.get("snapshot_count", 0))
        return {"content": [{"type": "text", "text": reply_text}], "url": full_preview_url}

    elif name == "upload_image":
        image_path = args.get("image_path")
        project_name = args.get("project_name")
        description = args.get("description")
        project = args.get("project", None)
        if project is not None and not isinstance(project, str):
            return {"error": "project 必须是字符串"}

        if not os.path.exists(image_path):
            return {"error": f"找不到本地图片: {image_path}"}

        with open(image_path, "rb") as f:
            img_bytes = f.read()

        filename = os.path.basename(image_path)
        res = send_deploy_request(
            img_bytes, project_name, description,
            project_type="image", entry_file=filename, project=project,
        )

        full_preview_url = f"{API_BASE_URL}{res['url']}"
        reply_text = (
            f"设计图已成功发布至 88 服务器！\n\n"
            f"图片名称：{project_name}\n"
            f"手机端直达链接：{full_preview_url}\n"
            f"总览控制台地址：{API_BASE_URL}/"
        )
        if res.get("project"):
            reply_text += "\nproject：%s" % res.get("project")
        if res.get("version") is not None:
            reply_text += "\n版本：%s\n快照：%s" % (res.get("version"), res.get("snapshot_count", 0))
        return {"content": [{"type": "text", "text": reply_text}], "url": full_preview_url}

    elif name == "list_projects":
        projects = fetch_projects()
        if not projects:
            return {"content": [{"type": "text", "text": "服务器上当前暂无已部署项目。"}]}

        lines = ["局域网 88 服务器近期项目列表：\n"]
        for p in projects[:20]:
            p_url = f"{API_BASE_URL}{p['url']}"
            slot_note = ""
            if p.get("project"):
                snap_count = p.get("snapshot_count")
                if snap_count is None:
                    snap_count = len(p.get("snapshots") or [])
                slot_note = " [project=%s, v%s, 快照 %s]" % (
                    p.get("project"),
                    p.get("version") or 1,
                    snap_count,
                )
            ts = p.get("updated_at") or p.get("created_at") or ""
            lines.append(f"- 【{p.get('name', '未命名')}】{slot_note} ({ts})")
            lines.append(f"  说明: {p.get('description', '无')}")
            lines.append(f"  直达链接: {p_url}\n")
        return {"content": [{"type": "text", "text": "\n".join(lines)}]}

    else:
        return {"error": f"未知的工具名称: {name}"}


def main():
    """MCP Stdio 协议处理循环 (JSON-RPC 2.0)"""
    sys.stderr.write("[MCP Server] 静态原型部署服务已就绪 (Stdio 模式)\n")
    sys.stderr.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            req = json.loads(line)
        except Exception:
            continue

        method = req.get("method")
        msg_id = req.get("id")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "static-preview-mcp",
                        "version": "1.0.0"
                    }
                }
            }
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "notifications/initialized":
            # 客户端握手完成通知，无需回复
            continue

        elif method == "tools/list":
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "tools": TOOLS
                }
            }
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "tools/call":
            params = req.get("params", {})
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})

            try:
                result = handle_tool_call(tool_name, tool_args)
                resp = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": result
                }
            except Exception as e:
                resp = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {
                        "code": -32000,
                        "message": str(e)
                    }
                }
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": msg_id, "result": {}}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
