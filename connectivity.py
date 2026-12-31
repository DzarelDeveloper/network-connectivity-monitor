"""Independent gateway, ICMP and HTTPS checks for the local monitor."""
import http.client
import ipaddress
import re
import shutil
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TARGETS = ("1.1.1.1", "8.8.8.8")
SITES = (("connectivitycheck.gstatic.com", "/generate_204"),
         ("cp.cloudflare.com", "/generate_204"))


def run(*args, timeout=4):
    return subprocess.run(args, timeout=timeout, capture_output=True,
                          text=True, errors="replace")


def gateway():
    try:
        if sys.platform.startswith("linux"):
            routes = Path("/proc/net/route").read_text().splitlines()[1:]
            candidates = [r for r in map(str.split, routes)
                          if len(r) >= 8 and r[1] == "00000000" and int(r[3], 16) & 3 == 3]
            route = min(candidates, key=lambda r: int(r[6]))
            return socket.inet_ntoa(bytes.fromhex(route[2])[::-1])
        if sys.platform == "darwin":
            info = run("route", "-n", "get", "default").stdout
            addr = re.search(r"gateway:\s+(\S+)", info)
            return str(ipaddress.IPv4Address(addr[1])) if addr else None
        if sys.platform == "win32":
            info = run("route", "print", "-4").stdout
            routes = [r for r in map(str.split, info.splitlines())
                      if len(r) == 5 and r[:2] == ["0.0.0.0"] * 2]
            return str(ipaddress.IPv4Address(min(routes, key=lambda r: int(r[4]))[2]))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return None


def ping(ip):
    if not ip or not shutil.which("ping"):
        return None, None
    args = ["-n", "1", "-w", "2000"] if sys.platform == "win32" else ["-n", "-c", "1"]
    try:
        result = run("ping", *args, ip, timeout=3)
    except subprocess.TimeoutExpired:
        return False, None
    except OSError:
        return None, None
    output = (result.stdout + result.stderr).lower()
    if "ttl=" not in output:
        if any(s in output for s in ("permission", "not permitted", "access denied")):
            return None, None
        return (False if result.returncode in (0, 1, 2) else None), None
    match = re.search(r"=\s*(\d+(?:[.,]\d+)?)\s*ms", output)
    return True, float(match[1].replace(",", ".")) if match else None


def web(host, path, port=443, tls=True):
    # Bound DNS lookup and HTTP request together, including resolver retries.
    try:
        result = run(sys.executable, str(Path(__file__).resolve()), host,
                     path, str(port), str(int(tls)), timeout=6)
    except subprocess.TimeoutExpired as exc:
        return (True, False) if exc.stdout else (False, None)
    except OSError:
        return None, None
    if result.returncode == 2:
        return False, None
    if result.stdout.strip() != "resolved":
        return None, None
    return True, result.returncode == 0


def request(host, path, port, tls):
    try:
        socket.getaddrinfo(host, port)
    except OSError:
        return 2
    print("resolved", flush=True)
    cls = http.client.HTTPSConnection if tls else http.client.HTTPConnection
    conn = cls(host, int(port), timeout=3)
    try:
        conn.request("GET", path)
        return int(conn.getresponse().status != 204)
    except (OSError, http.client.HTTPException):
        return 1
    finally:
        conn.close()


def probe():
    with ThreadPoolExecutor(max_workers=5) as pool:
        pages = [pool.submit(web, *site) for site in SITES]
        pings = [pool.submit(ping, ip) for ip in TARGETS]
        router = ping(gateway())[0]
        return router, [p.result() for p in pings], [p.result() for p in pages]


def demo(mode):
    ok = mode == "normal"
    return mode != "local", [(ok, 18 if ok else None), (ok, 24 if ok else None)], [(ok, ok)] * 2


if __name__ == "__main__":
    raise SystemExit(request(*sys.argv[1:4], bool(int(sys.argv[4]))))
