import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HOST = "127.0.0.1"
PORT = 8000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
STATIC_DIR = os.path.join(BASE_DIR, "static")
ALLOWED_MODES = {"names", "urls", "query"}
MAX_INPUT_CHARS = 5000

os.makedirs(OUTPUT_DIR, exist_ok=True)


class Job:
    def __init__(self):
        self.state = "idle"
        self.log = []
        self.returncode = None
        self.lock = threading.Lock()
        self.process = None

    def clear(self):
        self.state = "idle"
        self.log = []
        self.returncode = None
        self.process = None


job = Job()


def append_log(line):
    with job.lock:
        job.log.append(line.rstrip("\n"))


def run_scraper(args):
    cmd = [sys.executable, "-u", "main.py", *args]
    append_log(f"$ {' '.join(cmd)}")
    append_log("")

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=BASE_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        job.process = proc

        if proc.stdout:
            for line in iter(proc.stdout.readline, ""):
                if line:
                    append_log(line)

        proc.wait()
        job.returncode = proc.returncode
        job.state = "done" if proc.returncode == 0 else "error"
    except Exception as e:
        append_log(f"ERROR: {e}")
        job.state = "error"
        job.returncode = -1
    finally:
        job.process = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send(self, status, body, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, payload):
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    def _send_file(self, path, content_type, filename=None, not_found="no results yet"):
        if not os.path.exists(path):
            self._send_json(404, {"error": not_found})
            return
        with open(path, "rb") as f:
            self._send(200, f.read(), content_type, filename=filename)

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/")

        if path in ("", "/"):
            self._send_file(
                os.path.join(STATIC_DIR, "index.html"),
                "text/html; charset=utf-8",
                not_found="file not found",
            )
            return

        if path == "/api/status":
            with job.lock:
                payload = {
                    "state": job.state,
                    "log": list(job.log),
                    "returncode": job.returncode,
                }
            self._send_json(200, payload)
            return

        if path == "/api/results":
            json_path = os.path.join(OUTPUT_DIR, "companies.json")
            if not os.path.exists(json_path):
                self._send_json(404, {"error": "no results yet"})
                return
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                self._send_json(500, {"error": str(e)})
                return
            self._send_json(200, data)
            return

        if path == "/api/download/csv":
            self._send_file(
                os.path.join(OUTPUT_DIR, "companies.csv"),
                "text/csv",
                filename="companies.csv",
            )
            return

        if path == "/api/download/json":
            self._send_file(
                os.path.join(OUTPUT_DIR, "companies.json"),
                "application/json",
                filename="companies.json",
            )
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path.rstrip("/") != "/api/run":
            self._send_json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(400, {"error": "invalid json"})
            return

        mode = payload.get("mode")
        text_input = payload.get("input", "") or ""
        append_flag = bool(payload.get("append"))

        if mode not in ALLOWED_MODES:
            self._send_json(400, {"error": "invalid mode"})
            return

        try:
            delay = float(payload.get("delay", 2.0))
            if delay < 0:
                raise ValueError
        except (TypeError, ValueError):
            self._send_json(400, {"error": "invalid delay"})
            return

        if not text_input.strip():
            self._send_json(400, {"error": "input is empty"})
            return

        if len(text_input) > MAX_INPUT_CHARS:
            self._send_json(400, {"error": "input too long"})
            return

        with job.lock:
            if job.state == "running":
                self._send_json(409, {"error": "job already running"})
                return
            job.clear()
            job.state = "running"

        if mode in ("names", "urls"):
            items = [line.strip() for line in text_input.splitlines() if line.strip()]
            args = [f"--{mode}", *items]
        else:
            args = ["--query", text_input.strip()]

        args += ["--out", OUTPUT_DIR, "--delay", str(delay)]
        if append_flag:
            args.append("--append")

        threading.Thread(target=run_scraper, args=(args,), daemon=True).start()
        self._send_json(200, {"status": "started"})


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Scraper UI running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down")
        server.shutdown()


if __name__ == "__main__":
    main()
