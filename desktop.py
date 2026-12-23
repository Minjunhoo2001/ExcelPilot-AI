"""Console desktop launcher for source installations and Windows PyInstaller builds."""
import argparse
import os
import socket
import threading
import time
import webbrowser
from urllib.request import urlopen
from backend.main import app
from backend.projects import data_dir
import uvicorn


def bind_port(start=8765,end=8795):
    """Hold the selected socket to avoid a check-then-bind race."""
    for port in range(start,end+1):
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        # Windows needs exclusive ownership; POSIX reuse allows quick restart
        # after TIME_WAIT without sharing an active listening socket.
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1",port))
            sock.listen(128)
            return sock,port
        except OSError:
            sock.close()
    raise RuntimeError(f"No free loopback port in {start}-{end}")


def open_when_ready(url,stop):
    for _ in range(120):
        if stop.is_set():return
        try:
            with urlopen(url+"/api/health",timeout=0.5) as r:
                if r.status==200:
                    webbrowser.open(url);return
        except (OSError,ValueError):
            pass
        stop.wait(.25)


def main():
    parser=argparse.ArgumentParser(description="ExcelPilot AI local launcher")
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    sock,port=bind_port()
    url=f"http://127.0.0.1:{port}"
    stop=threading.Event()
    try:
        print("ExcelPilot AI |",url,flush=True)
        print("Local projects:",data_dir(),flush=True)
        print("Keep this window open. Ctrl+C to stop.",flush=True)
        if not args.no_browser:
            threading.Thread(target=open_when_ready,args=(url,stop),daemon=True).start()
        server=uvicorn.Server(uvicorn.Config(app, host="127.0.0.1",port=port,log_level="info"))
        server.run(sockets=[sock])
    finally:
        stop.set();sock.close()

if __name__=="__main__":
    main()
