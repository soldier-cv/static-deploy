#!/usr/bin/env python3
"""Generate a host nginx config for running static-deploy without Docker.

Usage (from the repository root):
    python3 scripts/make_local_nginx_conf.py [RUN_DIR] [PORT]

RUN_DIR defaults to <repo>/.local-run and PORT defaults to 8088.
It rewrites the container paths in server/nginx.conf to local paths and writes:
    RUN_DIR/sd.conf      the rewritten server block
    RUN_DIR/nginx.conf   a standalone main config that includes sd.conf
Standard library only.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    run_dir = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, ".local-run"))
    port = sys.argv[2] if len(sys.argv) > 2 else "8088"
    data = os.path.join(run_dir, "data")
    www = os.path.join(run_dir, "www")
    for d in (data, www):
        os.makedirs(d, exist_ok=True)

    with open(os.path.join(REPO, "server", "nginx.conf"), encoding="utf-8") as f:
        conf = f.read()

    # The dashboard is mounted as index.html in Docker; copy it the same way locally.
    with open(os.path.join(REPO, "server", "portal.html"), "rb") as src:
        portal = src.read()
    with open(os.path.join(www, "index.html"), "wb") as dst:
        dst.write(portal)

    replacements = [
        ("root /usr/share/nginx/html;", "root %s;" % www),
        ("/usr/share/nginx/html/docs", os.path.join(REPO, "mcp")),
        ("/usr/share/nginx/html/client/", os.path.join(REPO, "client-mcp") + "/"),
        ("alias /data/sites/;", "alias %s/;" % os.path.join(data, "sites")),
        ("root /data;", "root %s;" % data),
        ("/srv/skills-client", os.path.join(REPO, "skills-client")),
        ("/srv/skills", os.path.join(data, "skills-mirror")),
        ("http://api:8089", "http://127.0.0.1:8089"),
        ("listen 80;", "listen %s;" % port),
    ]
    for old, new in replacements:
        if old not in conf:
            sys.exit("expected text not found in server/nginx.conf: %r" % old)
        conf = conf.replace(old, new)

    # "index index.html" inside "location = /" makes an internal redirect to
    # /index.html, which no longer matches "location = /". Serve it explicitly.
    marker = "        try_files /index.html =404;\n    }\n"
    head, sep, tail = conf.partition(marker)
    if not sep or "location = / {" not in head[-200:]:
        sys.exit("dashboard location not found")
    conf = head + sep + "    location = /index.html {\n        root %s;\n    }\n" % www + tail

    with open(os.path.join(run_dir, "sd.conf"), "w", encoding="utf-8") as f:
        f.write(conf)

    main_conf = """worker_processes 1;
pid {run}/nginx.pid;
error_log {run}/error.log;
events {{}}
http {{
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    access_log {run}/access.log;
    client_body_temp_path {run}/cb;
    proxy_temp_path {run}/pt;
    fastcgi_temp_path {run}/ft;
    uwsgi_temp_path {run}/ut;
    scgi_temp_path {run}/st;
    include {run}/sd.conf;
}}
""".format(run=run_dir)
    with open(os.path.join(run_dir, "nginx.conf"), "w", encoding="utf-8") as f:
        f.write(main_conf)
    print("wrote", os.path.join(run_dir, "nginx.conf"))


if __name__ == "__main__":
    main()
