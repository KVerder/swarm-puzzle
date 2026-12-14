"""Serve the experiment workbench on loopback and optionally the host's Tailscale IP."""

import argparse
from contextlib import ExitStack
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address, ip_network
import json
import mimetypes
from pathlib import Path
import subprocess
import sys
import threading
import webbrowser
import uuid

from swarm.experiment import Experiment

REPO = Path(__file__).resolve().parents[1]
FILMS = {
    "ring-45": ("Ten Mistrals · 45 pieces · game five", "ten-agent-ring-45-five/final-trial.mp4"),
    "receipt-solo": ("One Mistral · five-game final", "receipt-search/five-solo/final-trial.mp4"),
    "receipt-duo": ("Two Mistrals · same final fracture", "receipt-search/two-follow/final-trial.mp4"),
    "solo-quoted": ("One Mistral · cost quotes and full history", "solo-five-quoted/final-trial.mp4"),
    "solo-five": ("One Mistral · game five with the repair manual", "solo-five-readme/final-trial.mp4"),
    "strategy": (
        "Ten agents · strategy memory",
        "communicated-ring/strategy-trial-10.mp4",
    ),
    "no-memory": (
        "Ten agents · no prior memory",
        "communicated-ring/no-memory-trial-10.mp4",
    ),
    "solo": ("One agent · Mistral", "solo-mistral/final-trial.mp4"),
    "duo": ("Two agents · Mistral", "two-mistral/final-trial.mp4"),
    "scripted": ("One agent · scripted control", "solo-mistral/scripted-control.mp4"),
}


class Workbench:
    def __init__(self, fixtures, private, output):
        self.fixtures, self.private, self.output = fixtures, private, output
        self.lock = threading.Lock()
        self.process = self.folder = None

    def _follow(self):
        pointer = self.output / "current-run"
        if self.process is None and pointer.is_file():
            key = pointer.read_text().strip()
            if len(key) == 32 and all(c in "0123456789abcdef" for c in key):
                self.config = Experiment(**json.loads((self.output / f"{key}.json").read_bytes()))
                self.folder = self.output / key

    def _active(self):
        if self.process:
            return self.process.poll() is None
        return self.folder and not any((self.folder / f).exists() for f in ("wall-seconds.txt", "failure.json"))

    def live(self):
        with self.lock:
            self._follow()
            path = self.folder and self.folder / "live.json"
            return json.loads(path.read_bytes()) if path and path.exists() else None

    def start(self, config):
        with self.lock:
            self._follow()
            if self._active():
                raise ValueError("Finish the current trial before starting another.")
            name = uuid.uuid4().hex
            self.output.mkdir(parents=True, exist_ok=True)
            config_path = self.output / f"{name}.json"
            config_path.write_text(json.dumps(asdict(config), indent=2))
            folder = self.output / name
            if self.fixtures is None or not config.uses_fixture_selector:
                argv = [sys.executable, "-m", "scripts.workbench_fixtures"]
            else:
                argv = [str(REPO / "scripts/run_diagnostic.sh"), str(self.fixtures), str(self.private)]
            with (self.output / f"{name}.log").open("x") as log:
                self.process = subprocess.Popen(
                    [*argv, str(folder), str(config_path)],
                    cwd=REPO,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            self.folder = folder
            self.config = config
        return self.status()

    def status(self):
        with self.lock:
            self._follow()
            if not self.folder:
                return {"status": "idle"}
            code = self.process.poll() if self.process else int((self.folder / "failure.json").exists())
            if self._active():
                ledger = self.folder / "scores.jsonl"
                completed = ledger.read_bytes().count(b"\n") if ledger.is_file() else 0
                total = self.config.iterations
                message = (f"Rendering game {total} replay…" if completed == total else
                           f"Game {completed + 1} of {total} · preparing or running on the local model…")
                return {"status": "running", "message": message}
            if code or not (self.folder / "wall-seconds.txt").exists() or not (self.folder / "final-trial.mp4").is_file():
                return {
                    "status": "failed",
                    "message": f"Trial stopped. See {self.folder.name}.log in the workbench run directory.",
                }
            score = json.loads((self.folder / "scores.jsonl").read_text().splitlines()[-1])
            return {
                "status": "complete",
                "message": f"Final game · {score['correct']} of {score['total']} loose shards placed.",
                "video": f"/runs/{self.folder.name}.mp4",
            }

    def films(self):
        entries = [
            {"name": name, "url": "/media/" + key + ".mp4"}
            for key, (name, relative) in FILMS.items()
            if (REPO / "results/v2" / relative).is_file()
        ]
        for marker in sorted(
            self.output.glob("*/wall-seconds.txt"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            folder = marker.parent
            saved = folder / "config.json"
            if saved.is_file() and (folder / "final-trial.mp4").is_file():
                cfg = json.loads(saved.read_text())["config"]
                entries.append(
                    {
                        "name": f"{cfg['agents']} agents · {cfg['graph']} · {cfg.get('shard_count', 30)} shards · "
                                f"game {cfg.get('iterations', 1)} · {folder.name[:6]}",
                        "url": f"/runs/{folder.name}.mp4",
                    }
                )
        return entries


class Handler(BaseHTTPRequestHandler):
    def send_json(self, value, code=200):
        data = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def allowed_host(self):
        names = getattr(self.server, "allowed_names", ("127.0.0.1", "localhost"))
        return self.headers.get("Host") in {f"{name}:{self.server.server_port}" for name in names}

    def do_POST(self):
        if not self.allowed_host() or self.headers.get("Origin") not in (
            None,
            "http://" + self.headers.get("Host", ""),
        ):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid configuration length")
            config = Experiment(**json.loads(self.rfile.read(length)))
            if self.path == "/api/preview":
                self.send_json(config.preview())
            elif self.path == "/api/run":
                self.send_json(self.server.app.start(config), 202)
            else:
                self.send_error(404)
        except (ValueError, TypeError) as err:
            self.send_json({"error": str(err)}, 400)

    def do_GET(self):
        if not self.allowed_host():
            self.send_error(403)
            return
        app = self.server.app
        if self.path == "/api/status":
            self.send_json(app.status())
            return
        if self.path == "/api/live":
            self.send_json(app.live())
            return
        if self.path == "/api/films":
            self.send_json(app.films())
            return
        public = {"/": "index.html", "/ui.js": "ui.js", "/live.js": "live.js", "/style.css": "style.css"}
        if self.path in public:
            path = REPO / "workbench" / public[self.path]
        elif (
            self.path.startswith("/media/")
            and self.path[len("/media/"):-4] in FILMS
            and self.path.endswith(".mp4")
        ):
            path = REPO / "results/v2" / FILMS[self.path[len("/media/"):-4]][1]
        elif self.path.startswith("/runs/") and self.path.endswith(".mp4"):
            key = self.path[6:-4]
            if len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
                self.send_error(404)
                return
            path = app.output / key / "final-trial.mp4"
            if not (path.parent / "wall-seconds.txt").exists():
                self.send_error(404)
                return
        else:
            self.send_error(404)
            return
        if not path.is_file():
            self.send_error(404)
            return
        size = path.stat().st_size
        start, end = 0, size - 1
        request_range = self.headers.get("Range")
        if request_range:
            try:
                prefix, span = request_range.split("=", 1)
                left, right = span.split("-", 1)
                if prefix != "bytes" or not left and not right:
                    raise ValueError()
                start = int(left) if left else max(0, size - int(right))
                end = min(size - 1, int(right)) if left and right else size - 1
                if not 0 <= start <= end < size:
                    raise ValueError()
            except ValueError:
                self.send_error(416)
                return
        self.send_response(206 if request_range else 200)
        self.send_header(
            "Content-Type",
            mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        )
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if request_range:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            remaining = end - start + 1
            try:
                while remaining:
                    chunk = f.read(min(1 << 16, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass


def tailnet_address():
    status = json.loads(subprocess.check_output(["tailscale", "status", "--json"], timeout=10))
    if status.get("BackendState") != "Running":
        raise ValueError("Connect this PC to Tailscale before starting the tailnet GUI.")
    device = status["Self"]
    for value in device["TailscaleIPs"]:
        if ip_address(value) in ip_network("100.64.0.0/10"):
            return value, device.get("DNSName", "").rstrip(".")
    raise ValueError("This PC has no Tailscale IPv4 address.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fixtures", type=Path, nargs="?")
    p.add_argument("private", type=Path, nargs="?")
    p.add_argument("--open", action=argparse.BooleanOptionalAction, default=False, help="open the browser on startup")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--tailscale", action="store_true", help="also serve the GUI on this PC's Tailscale IPv4 address")
    p.add_argument("--output", type=Path, default=REPO / "runs/workbench")
    args = p.parse_args()
    if bool(args.fixtures) != bool(args.private):
        p.error("supply both fixture directories, or omit both for automatic setup")
    app = Workbench(
        args.fixtures and args.fixtures.resolve(), args.private and args.private.resolve(), args.output.resolve()
    )
    with ExitStack() as stack:
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", args.port), Handler))
        server.app = app
        if args.tailscale:
            try:
                address, dns = tailnet_address()
                remote = stack.enter_context(ThreadingHTTPServer((address, server.server_port), Handler))
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                p.exit(1, f"Tailscale listener failed: {error}\n")
            remote.allowed_names = {address, dns} if dns else {address}
            remote.app = app
            threading.Thread(target=remote.serve_forever, daemon=True).start()
            stack.callback(remote.shutdown)
            print(f"Tailnet GUI: http://{address}:{remote.server_port}/", flush=True)
        url = f"http://127.0.0.1:{server.server_port}"
        print(url, flush=True)
        if args.open:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
