"""Local-only, capability-limited HTTP bridge for OMNI on Termux/Android.

No shell execution, remote binding, CORS, dynamic plugins, or write API.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import secrets
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

VERSION = "0.1.0"
MAX_BODY = 16 * 1024
MAX_READ = 64 * 1024
DEFAULT_SCOPES = frozenset({"status.read", "workspace.list", "workspace.read", "audit.read"})


def secure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        path.chmod(0o700)
    except OSError:
        pass


def load_or_create_token(config_dir: Path) -> str:
    secure_dir(config_dir)
    token_file = config_dir / "token"
    if token_file.exists():
        if token_file.is_symlink():
            raise RuntimeError("Token path must not be a symlink")
        mode = stat.S_IMODE(token_file.stat().st_mode)
        if os.name != "nt" and mode & 0o077:
            raise RuntimeError("Token permissions are too broad; run chmod 600 on the token file")
        token = token_file.read_text(encoding="utf-8").strip()
        if len(token) < 40:
            raise RuntimeError("Token file is invalid; remove it locally to rotate the token")
        return token
    token = secrets.token_urlsafe(48)
    fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(token + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return token


class AuditLog:
    """Append-only JSONL log with a SHA-256 hash chain; never stores request bodies."""

    def __init__(self, path: Path):
        self.path = path
        secure_dir(path.parent)
        if path.is_symlink():
            raise RuntimeError("Audit path must not be a symlink")
        if path.exists() and os.name != "nt":
            os.chmod(path, 0o600)
        self.lock = threading.Lock()

    def append(self, event: str, outcome: str, detail: str = "") -> None:
        with self.lock:
            previous = "0" * 64
            if self.path.exists():
                try:
                    last = self.path.read_text(encoding="utf-8").splitlines()[-1]
                    previous = json.loads(last).get("hash", previous)
                except (OSError, ValueError, IndexError):
                    previous = "BROKEN"
            record = {
                "ts": int(time.time()),
                "event": event[:64],
                "outcome": outcome[:32],
                "detail": detail[:160],
                "prev": previous,
            }
            canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
            record["hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())

    def tail(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-max(1, min(limit, 50)):]
        result = []
        for line in lines:
            try:
                item = json.loads(line)
                item.pop("hash", None)
                result.append(item)
            except ValueError:
                continue
        return result


class AgentCore:
    def __init__(self, workspace: Path, config_dir: Path, token: str):
        self.workspace = workspace.resolve(strict=True)
        if not self.workspace.is_dir():
            raise ValueError("Workspace must be a directory")
        self.token = token
        self.audit = AuditLog(config_dir / "audit.jsonl")
        self.scopes = DEFAULT_SCOPES

    def _safe_path(self, relative: str) -> Path:
        if not isinstance(relative, str) or not relative or len(relative) > 512:
            raise ValueError("Invalid relative path")
        raw = self.workspace / relative
        current = self.workspace
        for part in Path(relative).parts:
            if part in {"", "."}:
                continue
            if part == "..":
                raise PermissionError("Parent traversal is not permitted")
            current = current / part
            if current.is_symlink():
                raise PermissionError("Symlinks are not permitted")
        candidate = raw.resolve(strict=True)
        if not candidate.is_relative_to(self.workspace):
            raise PermissionError("Path escapes configured workspace")
        return candidate

    def dispatch(self, action: str, args: dict[str, Any]) -> dict[str, Any]:
        if action == "status.read":
            return {"agent": "local-omni-agent", "version": VERSION, "access": "controlled",
                    "scopes": sorted(self.scopes), "workspace": str(self.workspace)}
        if action == "workspace.list":
            relative = args.get("path", ".")
            directory = self.workspace if relative == "." else self._safe_path(relative)
            if not directory.is_dir():
                raise ValueError("Requested path is not a directory")
            entries = []
            for item in sorted(directory.iterdir(), key=lambda p: p.name)[:200]:
                entries.append({"name": item.name, "type": "directory" if item.is_dir() else "file"})
            return {"entries": entries}
        if action == "workspace.read":
            target = self._safe_path(args.get("path"))
            if not target.is_file():
                raise ValueError("Requested path is not a regular file")
            if target.stat().st_size > MAX_READ:
                raise ValueError("File exceeds the 64 KiB read limit")
            return {"content": target.read_text(encoding="utf-8"), "bytes": target.stat().st_size}
        if action == "audit.read":
            return {"records": self.audit.tail(args.get("limit", 20))}
        raise PermissionError("Action is not in the local capability allowlist")


class Handler(BaseHTTPRequestHandler):
    server_version = "OMNI-Agent"
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        # Do not leak headers, paths, or tokens into terminal logs.
        return

    @property
    def core(self) -> AgentCore:
        return self.server.core  # type: ignore[attr-defined]

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if urlparse(self.path).path == "/health":
            self._send(200, {"ok": True, "version": VERSION})
            return
        self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/v1/request":
            self._send(404, {"error": "not_found"})
            return
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + self.core.token
        if not hmac.compare_digest(supplied, expected):
            self.core.audit.append("auth", "denied", "invalid bearer token")
            self._send(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or set(payload) - {"action", "args"}:
                raise ValueError("Expected action and args only")
            action = payload.get("action")
            args = payload.get("args", {})
            if not isinstance(action, str) or not isinstance(args, dict):
                raise ValueError("Invalid action or args")
            required = {
                "status.read": "status.read",
                "workspace.list": "workspace.list",
                "workspace.read": "workspace.read",
                "audit.read": "audit.read",
            }.get(action)
            if required is None or required not in self.core.scopes:
                raise PermissionError("Capability denied")
            result = self.core.dispatch(action, args)
            self.core.audit.append(action, "success")
            self._send(200, {"ok": True, "result": result})
        except PermissionError:
            self.core.audit.append("request", "denied", "capability or path denied")
            self._send(403, {"error": "forbidden"})
        except (ValueError, TypeError, json.JSONDecodeError, OSError):
            self.core.audit.append("request", "rejected", "invalid request")
            self._send(400, {"error": "bad_request"})


class LocalHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def main() -> None:
    parser = argparse.ArgumentParser(description="Local-only OMNI Agent for Termux")
    parser.add_argument("--workspace", default=".", help="Allowed project directory")
    parser.add_argument("--host", default="127.0.0.1", help="Must remain loopback")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--config-dir", default="~/.config/omni-agent")
    args = parser.parse_args()
    if args.host != "127.0.0.1":
        parser.error("Security policy: bind only to 127.0.0.1")
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535")
    config_dir = Path(args.config_dir).expanduser()
    token = load_or_create_token(config_dir)
    core = AgentCore(Path(args.workspace), config_dir, token)
    server = LocalHTTPServer((args.host, args.port), Handler)
    server.core = core  # type: ignore[attr-defined]
    print(f"Local OMNI Agent {VERSION} listening on http://{args.host}:{args.port}")
    print(f"Workspace: {core.workspace}")
    print(f"Token file: {config_dir / 'token'} (keep private; never paste it into chat)")
    print("Capabilities: status.read, workspace.list, workspace.read, audit.read")
    print("Press Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Local OMNI Agent...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
