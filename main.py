"""Network Connectivity Monitor — run a connectivity monitor on the loopback interface."""
import argparse
import json
import sqlite3
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from connectivity import demo, probe
from monitor import Monitor
from storage import Store

BASE = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        server = self.server
        if self.headers.get("Host") != f"127.0.0.1:{server.server_port}":
            return self.send_error(403)
        if self.path == "/":
            data, mime = server.html, "text/html"
        elif self.path == "/state":
            data, mime = json.dumps(server.snapshot).encode(), "application/json"
        elif self.path == "/history.csv":
            data, mime = server.history, "text/csv"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    parser = argparse.ArgumentParser(description="Network Connectivity Monitor local connectivity dashboard")
    parser.add_argument("--demo", action="store_true", help="offline demo with in-memory data")
    parser.add_argument("--quiet", action="store_true", help="do not open the browser")
    parser.add_argument("--port", type=int, default=0, help="local port (default: automatic)")
    parser.add_argument("--once", action="store_true", help="print one reading and exit without saving")
    args = parser.parse_args()
    path = ":memory:" if args.demo or args.once else str(Path.home()/".network-connectivity-monitor.sqlite")
    if args.once:
        mon = Monitor(Store(path))
        print(json.dumps(mon.tick(int(time.time()), demo("normal") if args.demo else probe())))
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        store = Store(path)
        mon = Monitor(store)
        server.snapshot = dict(status="CHECKING", simulation=args.demo)
        server.history = store.export(int(time.time())).encode()
        server.html = (BASE/"index.html").read_bytes()
        url = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(url, flush=True)
        if not args.quiet:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        i = 0
        try:
            while True:
                data = demo("offline" if 6 <= i < 22 else "normal") if args.demo else probe()
                t = int(time.time())
                old = mon.status
                state = mon.tick(t, data)
                store.heartbeat(t)
                if old != mon.status or mon.status.endswith("UNAVAILABLE"):
                    server.history = store.export(t).encode()
                server.snapshot = dict(state, simulation=args.demo)
                i += 1
                time.sleep(1 if args.demo else 10)
        finally:
            server.shutdown()
            store.db.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, sqlite3.Error) as exc:
        raise SystemExit(f"Network Connectivity Monitor: {exc}") from exc
