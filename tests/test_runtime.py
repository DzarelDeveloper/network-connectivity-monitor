import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

from connectivity import demo, gateway, ping, web
from monitor import Monitor
from storage import Store


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(204 if self.path == "/ok" else 302)
        self.end_headers()


class Runtime(unittest.TestCase):
    def test_real_http_and_redirect(self):
        with HTTPServer(("127.0.0.1", 0), Fixture) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                self.assertEqual(web("localhost", "/ok", server.server_port, False), (True, True))
                self.assertEqual(web("localhost", "/redirect", server.server_port, False), (True, False))
            finally:
                server.shutdown()

    def test_unavailable_tools(self):
        with patch("connectivity.shutil.which", return_value=None):
            self.assertEqual(ping("127.0.0.1"), (None, None))
        m = Monitor(Store(":memory:"))
        data = (None, [(None, None)] * 2, [(False, None)] * 2)
        self.assertEqual(m.tick(100, data)["status"], "DEGRADED")
        self.assertEqual(m.tick(110, data)["status"], "INTERNET UNAVAILABLE")
        self.assertEqual(m.tick(120, demo("normal"))["alert"], "Connection Restored")

    def test_restart_does_not_count_offline_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.db"
            db = Store(path)
            db.change(10, "INTERNET UNAVAILABLE")
            db.heartbeat(17)
            db.db.close()
            db = Store(path)
            self.assertEqual(db.rows(2000)[0][2], 7)
            db.db.close()

    def test_local_service(self):
        script = Path(__file__).resolve().parents[1]/"main.py"
        proc = subprocess.Popen([sys.executable, str(script), "--demo", "--quiet"],
                                stdout=subprocess.PIPE, text=True)
        try:
            url = proc.stdout.readline().strip()
            with urlopen(url, timeout=3) as r:
                self.assertIn(b"Network Connectivity Monitor", r.read())
            with urlopen(url+"/state", timeout=3) as r:
                self.assertTrue(json.load(r)["simulation"])
            with urlopen(url+"/history.csv", timeout=3) as r:
                self.assertIn(b"start_unix", r.read())
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()

    def test_windows_ping(self):
        output = subprocess.CompletedProcess([], 0, "Reply: time=21ms TTL=54", "")
        with patch("connectivity.shutil.which", return_value="ping"), patch("connectivity.run", return_value=output):
            self.assertEqual(ping("1.1.1.1"), (True, 21))

    def test_gateway_macos(self):
        output = subprocess.CompletedProcess([], 0, "gateway: 192.168.1.1", "")
        with patch("sys.platform", "darwin"), patch("connectivity.run", return_value=output):
            self.assertEqual(gateway(), "192.168.1.1")
