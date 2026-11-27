#!/usr/bin/env python3
"""
局域网静态原型与生图展示中心 - 命令行部署工具 (CLI)
单文件零依赖（纯 Python 3 标准库），可直接 curl 下载后独立运行，不依赖同目录其他脚本。
"""

import argparse
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

DEFAULT_HOST = os.environ.get("PREVIEW_SERVER_HOST", "100.64.0.88")
DEFAULT_PORT = os.environ.get("PREVIEW_SERVER_PORT", "8088")
DEFAULT_TOKEN = os.environ.get("PREVIEW_API_TOKEN", "") or ""
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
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
    """将本地路径打成 ZIP 二进制字节流，默认跳过无关目录与符号链接。"""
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
    if not isinstance(project, str):
        raise RuntimeError("project 必须是字符串")
    try:
        project.encode("latin-1")
    except UnicodeEncodeError:
        return urllib.parse.quote(project, safe="")
    return project


def send_deploy_request(
    base_url,
    file_bytes,
    project_name,
    description,
    project_type="html",
    entry_file="index.html",
    project=None,
    api_token="",
):
    """向服务端发送部署请求。project 为 None 时不传 X-Project。"""
    url = f"{base_url}/api/deploy"
    headers = {
        "X-Project-Name": urllib.parse.quote(project_name),
        "X-Project-Desc": urllib.parse.quote(description),
        "X-Project-Type": project_type,
        "X-Entry-File": entry_file,
        "Content-Type": "application/octet-stream",
        "Content-Length": str(len(file_bytes)),
    }
    if project is not None:
        headers["X-Project"] = _project_header(project)
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"

    req = urllib.request.Request(url, data=file_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"部署失败 HTTP {e.code}: {body}") from None


def fetch_projects(base_url, api_token=""):
    """获取服务器上的所有项目。"""
    url = f"{base_url}/api/projects"
    headers = {}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="局域网静态原型与生图一键部署工具（单文件独立版）")
    parser.add_argument("--path", "-p", required=False, help="本地待部署的目录、HTML 文件或图片路径")
    parser.add_argument("--name", "-n", required=False, help="项目名称")
    parser.add_argument("--desc", "-d", default="手动上传部署", help="项目描述")
    parser.add_argument("--type", "-t", choices=["html", "image"], default=None, help="项目类型 (html 或 image，默认自动探测)")
    parser.add_argument("--entry", "-e", default="index.html", help="入口文件名 (默认 index.html)")
    parser.add_argument("--project", default=None, help="稳定 slug。迭代同一原型或图片时复用，主链接不变，上一版进入 versions/")
    parser.add_argument("--include-ignored", action="store_true", help="打包目录时包含 .git / node_modules 等默认忽略目录")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"服务端主机 (默认 {DEFAULT_HOST})")
    parser.add_argument("--port", default=DEFAULT_PORT, help=f"服务端端口 (默认 {DEFAULT_PORT})")
    parser.add_argument("--token", default=DEFAULT_TOKEN, help="可选 API Token (默认读取 PREVIEW_API_TOKEN)")
    parser.add_argument("--list", "-l", action="store_true", help="列出服务器上已有的项目")

    args = parser.parse_args()
    base_url = f"http://{args.host}:{args.port}"

    if args.list:
        print(f">>> 正在获取 {base_url} 上的项目列表...")
        try:
            projects = fetch_projects(base_url, args.token)
        except Exception as e:
            print(f"错误: {e}", file=sys.stderr)
            sys.exit(1)
        if not projects:
            print("服务器上暂无项目。")
            return
        print(f"\n共 {len(projects)} 个项目：\n" + "-" * 60)
        for p in projects:
            version_note = ""
            if p.get("project") and p.get("version") is not None:
                snap_count = p.get("snapshot_count")
                if snap_count is None:
                    snap_count = len(p.get("snapshots") or [])
                version_note = f"  [project={p.get('project')} v{p.get('version')} 快照 {snap_count}]"
            print(f"[{p.get('type', 'html').upper()}] {p.get('name')}{version_note}")
            print(f"  时间: {p.get('updated_at') or p.get('created_at')}  ID: {p.get('id')}")
            print(f"  说明: {p.get('description')}")
            print(f"  链接: {base_url}{p.get('url')}\n")
        return

    if not args.path or not args.name:
        parser.error("上传时必须指定 --path (-p) 与 --name (-n) 参数")

    target_path = os.path.abspath(args.path)
    if not os.path.exists(target_path):
        print(f"错误: 找不到目标路径 {target_path}", file=sys.stderr)
        sys.exit(1)

    p_type = args.type
    if not p_type:
        ext = os.path.splitext(target_path)[1].lower()
        p_type = "image" if ext in IMAGE_EXTS else "html"

    print(f">>> 正在处理: {target_path}")
    print(f">>> 项目名称: {args.name}")
    print(f">>> 项目类型: {p_type}")
    if args.project is not None:
        print(f">>> 稳定项目: {args.project}")

    try:
        if p_type == "image":
            with open(target_path, "rb") as f:
                file_bytes = f.read()
            entry_file = os.path.basename(target_path)
        else:
            file_bytes = create_zip_from_path(target_path, include_ignored=args.include_ignored)
            entry_file = args.entry

        print(f">>> 正在发送至服务端 ({base_url})，体积 {len(file_bytes)} 字节...")
        res = send_deploy_request(
            base_url,
            file_bytes,
            args.name,
            args.desc,
            project_type=p_type,
            entry_file=entry_file,
            project=args.project,
            api_token=args.token,
        )
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)

    full_url = res.get("abs_url") or f"{base_url}{res['url']}"
    print("\n" + "=" * 60)
    print("部署成功！")
    print(f"项目名称: {res['name']}")
    if res.get("project"):
        print(f"稳定项目: {res['project']}")
    if res.get("version") is not None:
        print(f"版本: v{res.get('version')}  快照: {res.get('snapshot_count', 0)}")
    print(f"手机预览链接: {full_url}")
    print(f"总览控制台:   {base_url}/")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
