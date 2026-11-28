"""Wait until PortableHub server accepts local connections, then open the default browser."""
import socket
import time
import webbrowser

HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"

for _ in range(100):
    try:
        with socket.create_connection((HOST, PORT), timeout=0.3):
            webbrowser.open(URL)
            break
    except OSError:
        time.sleep(0.2)
