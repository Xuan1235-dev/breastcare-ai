
import os
import json
import secrets
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from dotenv import load_dotenv

load_dotenv(".env")

SECRET = os.getenv("AGENT_TUNNEL_KEY", "").strip()
OLLAMA = "http://127.0.0.1:11434"

if len(SECRET) < 32:
    raise SystemExit("Missing AGENT_TUNNEL_KEY in .env")


class Gateway(BaseHTTPRequestHandler):

    def reply(self, status, data):
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def authorized(self):
        supplied = self.headers.get("X-Agent-Key", "")
        if not secrets.compare_digest(supplied, SECRET):
            self.reply(403, {"error": "Forbidden"})
            return False
        return True

    def forward(self, method, path, data=None):
        try:
            req = Request(
                OLLAMA + path,
                data=data,
                method=method,
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=180) as res:
                body = res.read()

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        except HTTPError as e:
            self.reply(e.code, {"error": "Ollama returned an error"})
        except (URLError, TimeoutError):
            self.reply(502, {"error": "Ollama connection failed"})
        except Exception:
            self.reply(502, {"error": "Gateway error"})

    def do_GET(self):
        if not self.authorized():
            return

        if self.path != "/api/tags":
            self.reply(404, {"error": "Not found"})
            return

        self.forward("GET", self.path)

    def do_POST(self):
        if not self.authorized():
            return

        if self.path != "/api/chat":
            self.reply(404, {"error": "Not found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))

            if size <= 0 or size > 1024 * 1024:
                self.reply(413, {"error": "Invalid request size"})
                return

            body = json.loads(self.rfile.read(size))

            if not isinstance(body, dict):
                raise ValueError()

            if body.get("model") != "breastcare-vn-instruct:latest":
                self.reply(403, {"error": "Model not allowed"})
                return

            body["stream"] = False
            body["think"] = False

            options = body.get("options") or {}

            if not isinstance(options, dict):
                raise ValueError()

            options["num_ctx"] = 4096
            options["num_predict"] = min(
                max(int(options.get("num_predict", 700)), 1),
                1000
            )
            body["options"] = options

        except (ValueError, TypeError, OverflowError):
            self.reply(400, {"error": "Invalid request"})
            return

        self.forward(
            "POST",
            "/api/chat",
            json.dumps(body).encode("utf-8")
        )


if __name__ == "__main__":
    print("BreastCare Ollama Gateway running at 127.0.0.1:8787")
    ThreadingHTTPServer(
        ("127.0.0.1", 8787), Gateway
    ).serve_forever()
