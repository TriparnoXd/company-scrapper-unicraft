"""Local web UI for the Company Discovery Web Scraper.

Serves a single HTML page on 127.0.0.1:8000 and executes the existing
scraper CLI as a subprocess, streaming its stdout live to the browser.
"""

import csv
import io
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOST = "127.0.0.1"
PORT = 8000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
STATIC_DIR = os.path.join(BASE_DIR, "static")

os.makedirs(OUTPUT_DIR, exist_ok=True)

ALLOWED_MODES = {"names", "urls", "query"}
MAX_INPUT_CHARS = 5000


class Job:
    """Holds state for the single running scrape job."""

    def __init__(self) -> None:
        self.state = "idle"  # idle | running | done | error
        self.log: list[str] = []
        self.returncode: int | None = None
        self.lock = threading.Lock()
        self.process: subprocess.Popen | None = None

    def clear(self) -> None:
        self.state = "idle"
        self.log = []
        self.returncode = None
        self.process = None


job = Job()


def _append_log(line: str) -> None:
    with job.lock:
        job.log.append(line.rstrip("\n"))


def _run_scraper(args: list[str]) -> None:
    """Execute the scraper CLI and stream output into job.log."""
    job.state = "running"
    cmd = [sys.executable, "-u", "main.py", *args]
    _append_log(f"$ {' '.join(cmd)}")
    _append_log("")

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

        assert proc.stdout is not None
        for raw in iter(proc.stdout.readline, ""):
            if raw:
                _append_log(raw)

        proc.wait()
        job.returncode = proc.returncode
        job.state = "done" if proc.returncode == 0 else "error"
    except Exception as exc:  # noqa: BLE001
        _append_log(f"ERROR: {exc}")
        job.state = "error"
        job.returncode = -1
    finally:
        job.process = None


class Handler(BaseHTTPRequestHandler):
    """HTTP request handler for the local UI."""

    def log_message(self, format, *args):  # noqa: A002
        # Silence default request logging to keep console clean
        return

    def _send(self, status: int, body: bytes, content_type: str, filename: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path in ("", "/"):
            self._serve_static("index.html")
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
                with open(json_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except (json.JSONDecodeError, OSError) as exc:
                self._send_json(500, {"error": str(exc)})
                return
            self._send_json(200, data)
            return

        if path == "/api/download/csv":
            csv_path = os.path.join(OUTPUT_DIR, "companies.csv")
            if not os.path.exists(csv_path):
                self._send_json(404, {"error": "no results yet"})
                return
            with open(csv_path, "rb") as fh:
                body = fh.read()
            self._send(200, body, "text/csv", filename="companies.csv")
            return

        if path == "/api/download/json":
            json_path = os.path.join(OUTPUT_DIR, "companies.json")
            if not os.path.exists(json_path):
                self._send_json(404, {"error": "no results yet"})
                return
            with open(json_path, "rb") as fh:
                body = fh.read()
            self._send(200, body, "application/json", filename="companies.json")
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path != "/api/run":
            self._send_json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8")) if length else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(400, {"error": "invalid json"})
            return

        mode = payload.get("mode")
        text_input = payload.get("input", "") or ""
        delay = payload.get("delay", 2.0)
        append_flag = bool(payload.get("append"))

        if mode not in ALLOWED_MODES:
            self._send_json(400, {"error": "invalid mode"})
            return

        try:
            delay = float(delay)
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
            job.state = "running"  # claim now so a rapid second request gets 409

        args: list[str] = []
        if mode == "names":
            names = [line.strip() for line in text_input.splitlines() if line.strip()]
            args = ["--names", *names]
        elif mode == "urls":
            urls = [line.strip() for line in text_input.splitlines() if line.strip()]
            args = ["--urls", *urls]
        elif mode == "query":
            args = ["--query", text_input.strip()]

        args += ["--out", OUTPUT_DIR, "--delay", str(delay)]
        if append_flag:
            args.append("--append")

        thread = threading.Thread(target=_run_scraper, args=(args,), daemon=True)
        thread.start()

        self._send_json(200, {"status": "started"})

    def _serve_static(self, filename: str) -> None:
        file_path = os.path.join(STATIC_DIR, filename)
        if not os.path.exists(file_path):
            self._send_json(404, {"error": "file not found"})
            return
        with open(file_path, "rb") as fh:
            body = fh.read()
        self._send(200, body, "text/html; charset=utf-8")


def main() -> None:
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
