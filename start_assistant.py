"""Run from the project venv. Add --tunnel for the Render deployment."""
import argparse
import json
import os
import secrets
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler

from dotenv import dotenv_values, set_key
from breastcare_agent.ollama_local import NoRedirect

ROOT = Path(__file__).resolve().parent
MODEL = "breastcare-vn-instruct:latest"
LOCAL = build_opener(ProxyHandler({}), NoRedirect())


def child_env():
    return {k: v for k, v in os.environ.items()
            if k.upper() not in {"AGENT_TUNNEL_KEY", "RENDER_API_KEY"}}


def rotate_key():
    path = ROOT / ".env"
    if not path.is_file():
        raise RuntimeError("Missing .env")
    import socket
    with socket.socket() as sock:
        sock.settimeout(2)
        if sock.connect_ex(("127.0.0.1", 8787)) == 0:
            raise RuntimeError("Stop the previous gateway on port 8787 before rotating.")
    value = secrets.token_hex(32)
    set_key(str(path), "AGENT_TUNNEL_KEY", value, quote_mode="never")
    if dotenv_values(path).get("AGENT_TUNNEL_KEY") != value:
        raise RuntimeError("Check .env for duplicate keys.")
    print("New key saved in .env. Update Render AGENT_TUNNEL_KEY.", flush=True)


def tags(port, key=None):
    headers = {"X-Agent-Key": key} if key else {}
    req = Request(f"http://127.0.0.1:{port}/api/tags", headers=headers)
    try:
        with LOCAL.open(req, timeout=4) as response:
            return {m["name"] for m in json.load(response)["models"]}
    except HTTPError as exc:
        raise RuntimeError(f"Port {port}: HTTP {exc.code}. Check gateway key and Ollama.") from exc
    except (URLError, TimeoutError):
        return None


def ensure(port, command, children, key=None):
    names = tags(port, key)
    if names is not None:
        return names
    proc = subprocess.Popen(command, cwd=ROOT, env=child_env())
    children.append(proc)
    for _ in range(30):
        time.sleep(0.5)
        names = tags(port, key)
        if names is not None:
            return names
        if proc.poll() is not None:
            break
    raise RuntimeError(f"Cannot start service on port {port}. See errors above.")


def ensure_ollama(children):
    names = ensure(11434, ["ollama", "serve"], children)
    if MODEL not in names:
        if "qwen3:4b-instruct" not in names:
            raise RuntimeError("Missing base model. Run: ollama pull qwen3:4b-instruct")
        print("Creating missing BreastCare model from Modelfile.instruct...")
        subprocess.run(["ollama", "create", MODEL, "-f", "Modelfile.instruct"],
                       cwd=ROOT, check=True, env=child_env())
        if MODEL not in (tags(11434) or set()):
            raise RuntimeError("Check ollama list and OLLAMA_HOST.")


def run(tunnel, children):
    ensure_ollama(children)
    print("OK: Ollama", MODEL, flush=True)
    if tunnel:
        key = (dotenv_values(ROOT / ".env").get("AGENT_TUNNEL_KEY") or "").strip()
        if len(key) < 32:
            raise RuntimeError("Check AGENT_TUNNEL_KEY in .env (minimum 32 characters).")
        if MODEL not in ensure(8787, [sys.executable, "ollama_gateway.py"], children, key):
            raise RuntimeError("Gateway cannot find the BreastCare model.")
        print("OK: gateway. Set Render OLLAMA_BASE_URL to the new HTTPS trycloudflare.com URL below.", flush=True)
        proc = subprocess.Popen(["cloudflared", "tunnel", "--url", "http://127.0.0.1:8787"],
                                env=child_env())
        children.append(proc)
    if children:
        print("Keep this window open. Ctrl+C to stop.", flush=True)
        while all(p.poll() is None for p in children):
            time.sleep(1)
        raise RuntimeError("A service stopped. Check the logs above.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rotate-key", action="store_true", help="Replace the gateway key in .env once")
    parser.add_argument("--tunnel", action="store_true", help="Start an authenticated gateway and a new Cloudflare Quick Tunnel")
    children = []
    try:
        args = parser.parse_args()
        if args.rotate_key:
            rotate_key()
        run(args.tunnel, children)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"ERROR: {exc}")
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
