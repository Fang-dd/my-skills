"""Start (or check) the local Jupyter server + Jupyter MCP server for the notebook flow.

Usage:
    python start_services.py            # start whatever is missing, then wait
    python start_services.py --check    # only report status, start nothing
    python start_services.py --stop     # stop the two ports' processes

Running it opens two console windows (Jupyter on 8899, MCP on 4040) and keeps
this process alive until Ctrl+C; closing the two windows stops the services.

Order matters: the MCP server enrolls the notebook at startup and needs 8899 up
first, so this script always waits for Jupyter before starting MCP.
"""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PLASMID = Path(r"C:\Users\Dell\.conda\envs\plasmid")
ROOT = Path(r"C:\Users\Dell\Documents\deepseek-harness\default-workspace")

JUPYTER_PORT = 8899
JUPYTER_TOKEN = "0fce96512dee4e76"
MCP_PORT = 4040
MCP_TOKEN = "7f3a9c2e5b8d4a16"
DOCUMENT_ID = "demo.ipynb"

NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 1.0) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def jupyter_status() -> dict | None:
    request = urllib.request.Request(
        f"http://127.0.0.1:{JUPYTER_PORT}/api/status",
        headers={"Authorization": f"token {JUPYTER_TOKEN}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            import json
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None


def wait_until(check, timeout: float, interval: float = 2.0, label: str = "") -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if check():
            return True
        time.sleep(interval)
    print(f"[timeout] {label} 未在 {int(timeout)}s 内就绪")
    return False


def start_jupyter() -> subprocess.Popen | None:
    exe = PLASMID / "Scripts" / "jupyter-notebook.exe"
    if not exe.exists():
        print(f"[error] 找不到 {exe}")
        return None
    env = dict(os.environ)
    env["JUPYTER_ALLOW_INSECURE_WRITES"] = "1"
    env["JUPYTER_RUNTIME_DIR"] = str(ROOT / ".jupyter" / "runtime")
    (ROOT / ".jupyter" / "runtime").mkdir(parents=True, exist_ok=True)
    cmd = [
        str(exe),
        "--no-browser",
        f"--port={JUPYTER_PORT}",
        "--ServerApp.ip=127.0.0.1",
        f"--IdentityProvider.token={JUPYTER_TOKEN}",
        f"--ServerApp.root_dir={ROOT}",
    ]
    print("[1/2] starting Jupyter:", JUPYTER_PORT)
    return subprocess.Popen(cmd, cwd=str(ROOT), env=env, creationflags=NEW_CONSOLE)


def start_mcp() -> subprocess.Popen | None:
    python = PLASMID / "python.exe"
    if not python.exists():
        print(f"[error] 找不到 {python}")
        return None
    cmd = [
        str(python), "-m", "jupyter_mcp_server", "start",
        "--transport", "streamable-http",
        "--jupyter-url", f"http://127.0.0.1:{JUPYTER_PORT}",
        "--jupyter-token", JUPYTER_TOKEN,
        "--document-id", DOCUMENT_ID,
        "--mcp-token", MCP_TOKEN,
        "--port", str(MCP_PORT),
        "--host", "127.0.0.1",
    ]
    print("[2/2] starting Jupyter MCP:", MCP_PORT)
    return subprocess.Popen(cmd, cwd=str(ROOT), creationflags=NEW_CONSOLE)


def stop_port(port: int) -> None:
    """Kill the process listening on one port (Windows)."""
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=10).stdout
    except OSError:
        return
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3].upper() == "LISTENING":
            subprocess.run(["taskkill", "/PID", parts[4], "/F"], capture_output=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Start/check the Jupyter + MCP services")
    parser.add_argument("--check", action="store_true", help="只检查状态，不启动")
    parser.add_argument("--stop", action="store_true", help="停止 8899 / 4040 上的进程")
    args = parser.parse_args()

    if args.stop:
        stop_port(MCP_PORT)
        stop_port(JUPYTER_PORT)
        print("stopped")
        return 0

    jupyter_ok = jupyter_status() is not None
    mcp_ok = port_open(MCP_PORT)

    if args.check:
        print(f"Jupyter {JUPYTER_PORT}: {'UP' if jupyter_ok else 'DOWN'}")
        print(f"MCP     {MCP_PORT}: {'UP' if mcp_ok else 'DOWN'}")
        print(f"open: http://127.0.0.1:{JUPYTER_PORT}/tree?token={JUPYTER_TOKEN}")
        return 0 if (jupyter_ok and mcp_ok) else 1

    children: list[subprocess.Popen] = []

    if jupyter_ok:
        print(f"[skip] Jupyter {JUPYTER_PORT} 已在运行")
    else:
        proc = start_jupyter()
        if proc is None:
            return 1
        children.append(proc)
        if not wait_until(lambda: jupyter_status() is not None, 120, label=f"Jupyter {JUPYTER_PORT}"):
            return 1
        print(f"      Jupyter 就绪： http://127.0.0.1:{JUPYTER_PORT}/tree?token={JUPYTER_TOKEN}")

    if mcp_ok:
        print(f"[skip] MCP {MCP_PORT} 已在运行")
    else:
        proc = start_mcp()
        if proc is None:
            return 1
        children.append(proc)
        if not wait_until(lambda: port_open(MCP_PORT), 180, label=f"MCP {MCP_PORT}"):
            print("      提示：MCP 启动时若报 auto-enrollment failed，说明 Jupyter 没就绪，Ctrl+C 后重跑本脚本")
            return 1
        print(f"      MCP 就绪： http://127.0.0.1:{MCP_PORT}/mcp")

    print()
    print("两个服务都就绪。浏览器打开：")
    print(f"  http://127.0.0.1:{JUPYTER_PORT}/tree?token={JUPYTER_TOKEN}")
    print("然后打开 demo.ipynb；Ctrl+C 退出本脚本不会关闭那两个窗口。")

    try:
        while any(child.poll() is None for child in children):
            time.sleep(2)
    except KeyboardInterrupt:
        print("退出（服务窗口仍保留）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
