"""Localhost-only web server: the board page plus a small JSON API.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .store import connect, delete_app, list_apps, put_app

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
MAX_BODY = 262_144


def make_server(port: int, db_path: str, web_dir: str, profile=lambda: {"versions": []}) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body=b"", ctype="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self):
            p = self.server.server_address[1]
            return self.headers.get("Host", "") in (f"localhost:{p}", f"127.0.0.1:{p}")

        def _id(self):
            m = re.fullmatch(r"/api/apps/([^/?#]+)", self.path.split("?", 1)[0])
            if not m or not ID_RE.match(m.group(1)):
                return None
            return m.group(1)

        def _write_guard(self):
            if not self._host_ok() or self.headers.get("X-Jobboard") != "1":
                self._send(403, {"error": "forbidden"})
                return None
            id_ = self._id()
            if id_ is None:
                self._send(400, {"error": "bad id"})
            return id_

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, {"error": "forbidden"})
            path = self.path.split("?", 1)[0]
            if path == "/api/profile":
                return self._send(200, profile())
            if path in ("/", "/index.html"):
                with open(os.path.join(web_dir, "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/apps":
                conn = connect(db_path)
                try:
                    return self._send(200, {"apps": list_apps(conn)})
                finally:
                    conn.close()
            self._send(404, {"error": "not found"})

        def do_PUT(self):
            id_ = self._write_guard()
            if id_ is None:
                return
            raw = self.headers.get("Content-Length") or "0"
            if not raw.isdigit():
                self.close_connection = True
                return self._send(400, {"error": "bad Content-Length"})
            n = int(raw)
            if n > MAX_BODY:
                return self._send(413, {"error": "too large"})
            try:
                data = json.loads(self.rfile.read(n) or b"null")
            except ValueError:
                data = None
            if not isinstance(data, dict):
                return self._send(400, {"error": "body must be a JSON object"})
            conn = connect(db_path)
            try:
                put_app(conn, id_, data)
            finally:
                conn.close()
            self._send(200, {"ok": True})

        def do_DELETE(self):
            id_ = self._write_guard()
            if id_ is None:
                return
            conn = connect(db_path)
            try:
                found = delete_app(conn, id_)
            finally:
                conn.close()
            self._send(200 if found else 404, {"ok": found})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

