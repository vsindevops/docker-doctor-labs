"""vitals: one small web app, run as two services. ROLE says which one it is."""
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

ROLE = os.environ.get("ROLE", "app")
PORT = os.environ.get("PORT", "")

if not PORT:
    print(f"{ROLE}: config error: PORT is not set", flush=True)
    sys.exit(1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n" if self.path == "/health" else f"{ROLE}: all patients stable\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # keep the logs short: no line for every request


print(f"{ROLE}: listening on port {PORT}", flush=True)
HTTPServer(("0.0.0.0", int(PORT)), Handler).serve_forever()
