"""BreastCare desktop launcher. The default is local until Render is configured."""
import argparse
import getpass
import json
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from urllib.error import HTTPError, URLError
from urllib.request import Request
from start_assistant import (ROOT, LOCAL, MODEL, child_env, dotenv_values,
                             ensure, ensure_ollama)

CONFIG = ROOT / ".env.render"
SITE = "https://breastcare-ai-seven.vercel.app"
BACKEND = "https://breastcare-backend-v3.onrender.com"
UI = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000"
TUNNEL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError)


def request(url, method="GET", headers=None, data=None, timeout=12):
    req = Request(url, method=method, headers=headers or {},
                  data=None if data is None else json.dumps(data).encode())
    with LOCAL.open(req, timeout=timeout) as response:
        return response.read(2_000_000)


def render(config, path="", method="GET", data=None):
    sid = config["RENDER_SERVICE_ID"]
    if not re.fullmatch(r"srv-[a-zA-Z0-9-]+", sid):
        raise ValueError("Service ID phải bắt đầu bằng srv-")
    headers = {"Authorization": "Bearer " + config["RENDER_API_KEY"],
               "Content-Type": "application/json"}
    try:
        return request("https://api.render.com/v1/services/" + sid + path,
                       method, headers, data, 25)
    except HTTPError as exc:
        if exc.code == 401:
            raise RuntimeError("Render 401: Khóa bị từ chối. Dùng khóa đầy đủ từ Generate API key. "
                               "Nếu không còn bản đầy đủ, tạo khóa mới rồi chạy CAU_HINH_RENDER.bat.") from None
        if exc.code == 403:
            permission = {"GET": "Services / Read", "PUT": "Environment variables / Write",
                          "POST": "Run deployments / Run"}.get(method, method)
            raise RuntimeError(f"Render 403: Kiểm tra workspace và quyền {permission}.") from None
        if exc.code == 404:
            raise RuntimeError("Render 404: Kiểm tra Service ID và workspace của khóa.") from None
        raise


def verify(config):
    info = json.loads(render(config))
    if info.get("serviceDetails", {}).get("url", "").rstrip("/") != BACKEND:
        raise ValueError("Service ID không trỏ đến " + BACKEND)


def protect(text, decrypt=False):
    # Windows DPAPI, bound to the current Windows user. Never put a token on the command line.
    command = ("$ErrorActionPreference='Stop'; $v=[Console]::ReadLine(); "
               "Add-Type -AssemblyName System.Security; ")
    if decrypt:
        command += ("$b=[Security.Cryptography.ProtectedData]::Unprotect("
                    "[Convert]::FromBase64String($v),$null,'CurrentUser'); "
                    "[Console]::Write([Text.Encoding]::UTF8.GetString($b))")
    else:
        command += ("$b=[Security.Cryptography.ProtectedData]::Protect("
                    "[Text.Encoding]::UTF8.GetBytes($v),$null,'CurrentUser'); "
                    "[Console]::Write([Convert]::ToBase64String($b))")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                            input=text+"\n", text=True, capture_output=True, timeout=20, env=child_env())
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("Không đọc/ghi được khóa Render. Chạy CAU_HINH_RENDER.bat bằng đúng tài khoản Windows.")
    return result.stdout.strip()


def setup():
    print("Chỉ dùng cho breastcare-backend-v3. Bỏ qua nếu chỉ demo local.")
    print("Khóa được Windows mã hóa trong .env.render (Git bỏ qua). Không chia sẻ file này.")
    print("Mỗi URL mới sẽ cập nhật OLLAMA_BASE_URL và triển khai lại dịch vụ Render.")
    default_id = "srv-dbqfgv5bedkc73denglg"
    sid = input(f"Render Service ID [Enter để dùng {default_id}]: ").strip() or default_id
    print("Chỉ dán khóa Render đầy đủ. Không dùng Service ID hay AGENT_TUNNEL_KEY.")
    token = getpass.getpass("Render API key (ẩn khi nhập): ").strip()
    if not token:
        raise ValueError("Chưa nhận được khóa. Dán bằng Ctrl+V tại dòng Render API key rồi nhấn Enter.")
    if token == dotenv_values(ROOT / ".env").get("AGENT_TUNNEL_KEY") or token.startswith(("srv-", "tea-")):
        raise ValueError("Bạn đã nhập khóa gateway hoặc mã định danh. Hãy dùng Render API key.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", token):
        raise ValueError("Chỉ dán nguyên khóa, không thêm Bearer, dấu nháy hay ký tự che khóa.")
    verify({"RENDER_SERVICE_ID": sid, "RENDER_API_KEY": token})
    encrypted = protect(token)
    if protect(encrypted, True) != token:
        raise RuntimeError("Không lưu được khóa Render.")
    CONFIG.write_text(f"RENDER_SERVICE_ID={sid}\nRENDER_DPAPI={encrypted}\n", encoding="utf8")
    input("Đã xác minh Render. Nhấn Enter rồi chạy KHOI_DONG_AI.bat.")


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()


def start_tunnel(children):
    proc = subprocess.Popen(["cloudflared", "tunnel", "--url", "http://127.0.0.1:8787"],
                            cwd=ROOT, env=child_env(), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    children.append(proc)
    output = queue.Queue()

    def read():
        candidate = None
        registered = False
        announced = False
        for line in proc.stdout:
            match = TUNNEL.search(line)
            if match and not candidate:
                candidate = match.group()
            if "Registered tunnel connection" in line:
                registered = True
            if candidate and registered and not announced:
                output.put(candidate)
                announced = True
        output.put(None)

    threading.Thread(target=read, daemon=True).start()
    try:
        url = output.get(timeout=50)
        if url:
            print("Cloudflare:", url)
            return proc, url
    except queue.Empty:
        pass
    stop(proc)
    raise RuntimeError("Cloudflare chưa cấp URL hoặc chưa đăng ký kết nối. Kiểm tra mạng và cloudflared.")


def publish(config, url):
    if not TUNNEL.fullmatch(url):
        raise ValueError("URL không hợp lệ")
    verify(config)
    render(config, "/env-vars/OLLAMA_BASE_URL", "PUT", {"value": url})
    render(config, "/deploys", "POST", {"deployMode": "deploy_only"})
    print("Đã gửi URL lên Render. Đang chờ dịch vụ triển khai...")


def local_service(children, url, marker, command, cwd, settings):
    def ready():
        try:
            return marker in request(url, timeout=3)
        except OSError:
            return False
    if ready():
        return
    proc = subprocess.Popen(command, cwd=cwd, env={**child_env(), **settings})
    children.append(proc)
    for _ in range(60):
        time.sleep(.5)
        if ready():
            return
        if proc.poll() is not None:
            break
    stop(proc)
    raise RuntimeError("Không khởi động được " + url + ". Kiểm tra cổng và thư viện.")


def local(children):
    local_service(children, API + "/api/health", b'"model_loaded"',
                  [sys.executable, "-m", "uvicorn", "backend.main:app", "--host",
                   "127.0.0.1", "--port", "8000", "--log-level", "warning"],
                  ROOT, {"AGENT_ENABLED": "true", "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
                         "OLLAMA_MODEL": MODEL})
    local_service(children, UI, b"BreastCare",
                  ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
                   "--port", "5173", "--strictPort"], ROOT / "frontend", {"VITE_API_URL": API})


def check_status(base):
    try:
        info = json.loads(request(base + "/api/agent/status", timeout=20))
    except json.JSONDecodeError:
        raise RuntimeError(f"{base} chưa trả về JSON. Đang chờ máy chủ khởi động.") from None
    if not info.get("configured") or not info.get("local_available") or info.get("model") != MODEL:
        raise RuntimeError("Trợ lý chưa sẵn sàng. Kiểm tra AGENT_TUNNEL_KEY trên Render nếu chạy online.")
    return info.get("passages")


def check_tunnel(url, key):
    try:
        raw = request(url + "/api/tags", headers={"X-Agent-Key": key})
    except URLError as exc:
        if isinstance(exc.reason, socket.gaierror):
            # The laptop's resolver may cache a negative result for a new hostname.
            # The gateway and cloudflared registration were checked separately.
            return False
        raise
    if MODEL not in {m["name"] for m in json.loads(raw)["models"]}:
        raise RuntimeError("Tunnel chưa thấy mô hình.")
    return True


def monitor(config, children):
    online = bool(config)
    print("BreastCare AI |", "Render + Cloudflare" if online else "Demo local")
    print("Giữ cửa sổ này mở. Nhấn Ctrl+C để dừng.")
    proc = None
    failures = 0
    published = opened = False
    last = ""
    next_deploy = 0
    dns_pending = False
    stage = ""
    while True:
        children[:] = [p for p in children if p.poll() is None]
        try:
            stage = "Ollama"
            ensure_ollama(children)
            if not opened and not last:
                print("Ollama OK:", MODEL)
            if online:
                stage = "Gateway 8787"
                key = (dotenv_values(ROOT / ".env").get("AGENT_TUNNEL_KEY") or "").strip()
                if len(key) < 32:
                    raise ValueError("Kiểm tra AGENT_TUNNEL_KEY trong .env")
                if MODEL not in ensure(8787, [sys.executable, "ollama_gateway.py"], children, key):
                    raise RuntimeError("Gateway chưa thấy mô hình.")
                stage = "Cloudflare"
                if proc is None or proc.poll() is not None:
                    print("Gateway OK. Đang mở Cloudflare...")
                    proc, url = start_tunnel(children)
                    failures = 0
                    published = False
                    dns_pending = False
                try:
                    reachable = check_tunnel(url, key)
                    if not reachable and not dns_pending:
                        print("DNS laptop chưa tìm thấy tên miền. Giữ URL đã đăng ký và kiểm tra qua Render.")
                    dns_pending = not reachable
                except ERRORS:
                    failures += 1
                    if failures >= 5:
                        stop(proc)
                    raise
                failures = 0
                if not published:
                    stage = "API Render"
                    if time.monotonic() < next_deploy:
                        raise RuntimeError("Chờ trước khi thử lại Render.")
                    next_deploy = time.monotonic() + 180
                    publish(config, url)
                    published = True
                    deployed_at = time.monotonic()
                stage = "Backend Render"
                if time.monotonic() - deployed_at < 120:
                    stage = "Render đang triển khai"
                count = check_status(BACKEND)
            else:
                stage = "Demo local"
                local(children)
                count = check_status(API)
            page = SITE if online else UI
            message = f"Sẵn sàng | {count} đoạn tài liệu | {page}"
            if not opened:
                webbrowser.open(page)
                opened = True
        except ERRORS as exc:
            message = f"{stage} | Đang thử lại: {exc}"
        if message != last:
            print(message)
            last = message
        time.sleep(25 if online else 12)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    if args.setup:
        setup()
        return
    config = None
    if CONFIG.exists() and not args.local:
        config = dotenv_values(CONFIG)
        if not all(config.get(k) for k in ("RENDER_SERVICE_ID", "RENDER_DPAPI")):
            raise ValueError("Chạy lại CAU_HINH_RENDER.bat hoặc mở DEMO_LOCAL.bat.")
        config["RENDER_API_KEY"] = protect(config["RENDER_DPAPI"], True)
    children = []
    with socket.socket() as lock:
        try:
            lock.bind(("127.0.0.1", 18787 if config else 18788))
        except OSError:
            raise RuntimeError("Đã mở chế độ này hoặc cổng kiểm tra đang bận.")
        try:
            monitor(config, children)
        finally:
            for proc in reversed(children):
                stop(proc)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Đã dừng.")
    except ERRORS as exc:
        sys.exit(f"Lỗi: {exc}")
