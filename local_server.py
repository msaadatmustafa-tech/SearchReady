"""Bounded loopback HTTP transport for the local workspace."""

import argparse
import json
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore


STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


class LocalServer(ThreadingHTTPServer):
    request_queue_size = 12
    daemon_threads = True

    def __init__(self, port, run, example, limit, ui):
        self.run_analysis = run
        self.run_example = example
        self.max_body = limit
        self.ui = Path(ui)
        self.token = secrets.token_urlsafe(32)
        self.slots = BoundedSemaphore(4)
        super().__init__(("127.0.0.1", port), Handler)

    def get_request(self):
        socket, address = super().get_request()
        socket.settimeout(8)
        return socket, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server_version = "LocalDashboard"
    sys_version = ""

    def reply(self, code, body, mime="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(body)

    def trusted_host(self):
        hosts = self.headers.get_all("Host") or []
        port = self.server.server_port
        return len(hosts) == 1 and hosts[0] in {f"localhost:{port}", f"127.0.0.1:{port}"}

    def do_GET(self):
        if not self.trusted_host():
            return self.reply(403, {"error": "Use the dashboard's local address."})
        if self.path == "/token":
            return self.reply(200, {"token": self.server.token})
        if self.path in STATIC:
            file, mime = STATIC[self.path]
            return self.reply(200, (self.server.ui / file).read_bytes(), mime)
        return self.reply(404, {"error": "Resource not found."})

    def do_POST(self):
        host = self.headers.get("Host")
        token = self.headers.get("X-Local-Token", "")
        if (not self.trusted_host() or self.headers.get_all("Origin") != [f"http://{host}"]
                or not token.isascii() or not secrets.compare_digest(token, self.server.token)):
            return self.reply(403, {"error": "Open the workspace locally and try again."})
        if self.path not in {"/api/run", "/api/sample"}:
            return self.reply(404, {"error": "Resource not found."})
        sizes = self.headers.get_all("Content-Length") or []
        if self.headers.get("Transfer-Encoding") or len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,9}", sizes[0]):
            return self.reply(400, {"error": "A single valid request size is required."})
        size = int(sizes[0])
        if not 0 < size <= self.server.max_body:
            return self.reply(413, {"error": "The request exceeds the dashboard size limit."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Use JSON input."})
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete request.")
            payload = json.loads(raw, parse_float=str)
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object.")
            analyze = self.server.run_example if self.path == "/api/sample" else self.server.run_analysis
            result = analyze(payload)
        except TimeoutError:
            return self.reply(408, {"error": "Input read timed out."})
        except (ValueError, RecursionError) as error:
            return self.reply(400, {"error": str(error)})
        except OSError:
            return self.reply(500, {"error": "The workspace could not complete local file I/O."})
        return self.reply(200, result)

    def log_message(self, *args):
        pass


def serve(description, port, run, example, limit, ui):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--port", type=int, default=port)
    arguments = parser.parse_args()
    if not 0 <= arguments.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        server = LocalServer(arguments.port, run, example, limit, ui)
    except OSError as error:
        parser.error(f"Could not bind dashboard: {error}")
    with server:
        print(f"Open http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
