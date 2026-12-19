"""
PortableHub port probe & browser auto-launcher.
Reads PORTABLEHUB_HOST and PORTABLEHUB_PORT defined in start_web.bat.

Modes:
  default       : wait until PortableHub responds on /api/health, then open browser
  --check-port  : exit 0 if PortableHub is already running on the port,
                  exit 1 if the port is free,
                  exit 2 if another program is occupying the port
"""
import os
import socket
import sys
import time
import urllib.request
import webbrowser

HOST = os.environ.get("PORTABLEHUB_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORTABLEHUB_PORT", "18765"))
URL = f"http://{HOST}:{PORT}"

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def is_portablehub_alive(timeout: float = 0.8) -> bool:
    try:
        with OPENER.open(f"{URL}/api/health", timeout=timeout) as resp:
            if resp.status == 200 and "PortableHub" in resp.read().decode("utf-8", "ignore"):
                return True
    except Exception:
        pass
    return False


def check_port_state() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        occupied = s.connect_ex((HOST, PORT)) == 0
    finally:
        s.close()

    if not occupied:
        return 1  # Port is free
    return 0 if is_portablehub_alive(timeout=1.2) else 2  # 0=PortableHub, 2=other app


def wait_and_open() -> None:
    for _ in range(100):
        if is_portablehub_alive(timeout=0.5):
            webbrowser.open(URL)
            break
        time.sleep(0.2)


if __name__ == "__main__":
    if "--check-port" in sys.argv:
        sys.exit(check_port_state())
    wait_and_open()
