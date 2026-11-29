"""Loopback-only, read-only local agent for OMNI on Termux.

The HTTP API can inspect project configuration and workflow plans. It cannot
run shell commands, execute workflows, load plugins, or access paths outside
the Termux home directory. Consequential execution remains in the interactive
OMNI CLI with its existing per-task approval gate.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import __version__
from .config import load_and_validate
from .workflow_executor import WorkflowExecutionError, plan_workflow

MAX_BODY_BYTES = 16 * 1024
DEFAULT_PORT = 8765
SAFE_ACTIONS = {"doctor", "validate_config", "workflow_validate", "workflow_plan"}


class AgentError(ValueError):
    """Raised for unsafe or invalid agent requests."""


def default_state_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base).expanduser() if base else Path.home() / ".config") / "omni-agent"


def _secure_directory(path: Path) -> None:
    if path.is_symlink():
        raise AgentError("Agent state directory must not be a symbolic link.")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path, 0o700)
        mode = path.stat().st_mode & 0o777
        if mode & 0o077:
            raise AgentError("Agent state directory permissions must be 0700.")


class AgentState:
    """Owns the agent token and append-only local audit file."""

    def __init__(self, directory: str | Path | None = None):
        self.directory = Path(directory or default_state_dir()).expanduser()
        self.token_path = self.directory / "agent.token"
        self.audit_path = self.directory / "audit.jsonl"

    def initialize(self) -> str:
        _secure_directory(self.directory)
        if self.token_path.exists() or self.token_path.is_symlink():
            raise AgentError("Token already exists; refusing to replace it.")
        token = secrets.token_urlsafe(32)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(self.token_path, flags, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(token + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            try:
                self.token_path.unlink()
            except OSError:
                pass
            raise
        if os.name == "posix":
            os.chmod(self.token_path, 0o600)
        return token

    def read_token(self) -> str:
        _secure_directory(self.directory)
        if self.token_path.is_symlink() or not self.token_path.is_file():
            raise AgentError("Agent token is missing; run 'omni-agent init'.")
        if os.name == "posix":
            mode = self.token_path.stat().st_mode & 0o777
            if mode & 0o077:
                raise AgentError("Token permissions are too broad; expected 0600.")
        token = self.token_path.read_text(encoding="utf-8").strip()
        if len(token) < 40 or len(token) > 256:
            raise AgentError("Agent token file has an invalid length.")
        return token

    def audit(self, action: str, outcome: str) -> None:
        _secure_directory(self.directory)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "agent.request",
            "action": action,
            "outcome": outcome,
        }
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(self.audit_path, flags, 0o600)
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
                stream.flush()
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise


class AgentService:
    """Implements the fixed, non-executing action allowlist."""

    def __init__(self, root: str | Path | None = None, state: AgentState | None = None):
        self.root = Path(root or Path.home()).expanduser().resolve()
        if not self.root.is_dir():
            raise AgentError("Termux home root must be an existing directory.")
        self.state = state or AgentState()

    def _safe_json_path(self, value: Any) -> Path:
        if not isinstance(value, str) or not value.strip():
            raise AgentError("A relative JSON path is required.")
        candidate = Path(value)
        if candidate.is_absolute():
            raise AgentError("Absolute paths are not accepted.")
        if any(part in {"", ".", ".."} for part in candidate.parts):
            raise AgentError("Path traversal is not accepted.")
        if any(part.startswith(".") for part in candidate.parts):
            raise AgentError("Hidden paths are not accessible through the agent.")
        try:
            resolved = (self.root / candidate).resolve(strict=True)
        except OSError as exc:
            raise AgentError("Requested file cannot be resolved.") from exc
        if not resolved.is_relative_to(self.root):
            raise AgentError("Requested path is outside the Termux home directory.")
        if not resolved.is_file() or resolved.suffix.lower() != ".json":
            raise AgentError("Only existing JSON files are accepted.")
        return resolved

    def inspect(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise AgentError("Request must be a JSON object.")
        if set(payload) - {"action", "path"}:
            raise AgentError("Unknown request fields are not accepted.")
        action = payload.get("action")
        if not isinstance(action, str) or action not in SAFE_ACTIONS:
            raise AgentError("Action is not in the read-only allowlist.")

        if action == "doctor":
            result = {
                "python": sys.version.split()[0],
                "platform": sys.platform,
                "agent": "local",
                "external_network": False,
                "execution": "disabled",
            }
        else:
            target = self._safe_json_path(payload.get("path"))
            if action == "validate_config":
                errors = load_and_validate(target)
                result = {"valid": not errors, "errors": errors}
            else:
                workflow, order = plan_workflow(target)
                result = {
                    "valid": True,
                    "workflow": str(workflow["name"])[:120],
                    "task_count": len(order),
                    "plan": [
                        {
                            "task": str(name)[:120],
                            "action": str(next(
                                item.get("action", "noop")
                                for item in workflow["tasks"] if item["name"] == name
                            ))[:40],
                        }
                        for name in order
                    ],
                    "executed": False,
                }
        self.state.audit(str(action), "success")
        return {"ok": True, "result": result}

    def reject(self, action: str = "invalid") -> None:
        self.state.audit(action[:64], "denied")


class LocalAgentHTTPServer(HTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, address: tuple[str, int], service: AgentService, token: str):
        self.service = service
        self.token = token
        super().__init__(address, AgentRequestHandler)


class AgentRequestHandler(BaseHTTPRequestHandler):
    server: LocalAgentHTTPServer
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Do not emit request headers, paths, or user-supplied values to logs.
        return

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        expected_host = {f"127.0.0.1:{self.server.server_port}", "127.0.0.1"}
        if self.headers.get("Host", "") not in expected_host:
            return False
        header = self.headers.get("Authorization", "")
        scheme, _, supplied = header.partition(" ")
        return (
            scheme.lower() == "bearer"
            and bool(supplied)
            and hmac.compare_digest(supplied, self.server.token)
        )

    def do_GET(self) -> None:
        if not self._authorized():
            self.server.service.reject("auth")
            self._send(401, {"ok": False, "error": "unauthorized"})
            return
        if urlsplit(self.path).path != "/v1/status":
            self._send(404, {"ok": False, "error": "not_found"})
            return
        try:
            result = self.server.service.inspect({"action": "doctor"})
        except Exception:
            self.server.service.reject("status")
            self._send(500, {"ok": False, "error": "internal_error"})
            return
        self._send(200, result)

    def do_POST(self) -> None:
        if not self._authorized():
            self.server.service.reject("auth")
            self._send(401, {"ok": False, "error": "unauthorized"})
            return
        if urlsplit(self.path).path != "/v1/inspect":
            self._send(404, {"ok": False, "error": "not_found"})
            return
        if self.headers.get_content_type() != "application/json":
            self._send(415, {"ok": False, "error": "json_required"})
            return
        raw_length = self.headers.get("Content-Length", "")
        try:
            length = int(raw_length)
        except ValueError:
            self._send(411, {"ok": False, "error": "content_length_required"})
            return
        if length < 1 or length > MAX_BODY_BYTES:
            self._send(413, {"ok": False, "error": "request_too_large"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            response = self.server.service.inspect(payload)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.server.service.reject("invalid_json")
            self._send(400, {"ok": False, "error": "invalid_json"})
            return
        except AgentError as exc:
            self.server.service.reject("policy")
            self._send(403, {"ok": False, "error": str(exc)})
            return
        except (WorkflowExecutionError, OSError, ValueError):
            self.server.service.reject("inspect")
            self._send(400, {"ok": False, "error": "inspection_failed"})
            return
        self._send(200, response)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-agent",
        description="Controlled, loopback-only OMNI local inspection agent.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create a private local bearer token.")
    sub.add_parser("token", help="Print the local token for use by a local client.")
    serve = sub.add_parser("serve", help="Start the loopback-only inspection API.")
    serve.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub.add_parser("doctor", help="Check local agent configuration.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    state = AgentState()
    try:
        if args.command == "init":
            state.initialize()
            print(f"Private agent token created: {state.token_path}")
            print("Retrieve it locally with 'omni-agent token'; never share it.")
            return 0
        if args.command == "token":
            print(state.read_token())
            return 0
        if args.command == "doctor":
            token = state.read_token()
            print("OMNI Local Agent")
            print(f"Version: {__version__}")
            print(f"State directory: {state.directory}")
            print(f"Token: present ({len(token)} characters)")
            print("Bind policy: 127.0.0.1 only")
            print("API policy: read-only allowlist; workflow execution disabled")
            return 0
        if args.command == "serve":
            if not 1024 <= args.port <= 65535:
                raise AgentError("Port must be between 1024 and 65535.")
            token = state.read_token()
            server = LocalAgentHTTPServer(
                ("127.0.0.1", args.port), AgentService(state=state), token
            )
            print(f"OMNI Local Agent listening on http://127.0.0.1:{args.port}")
            print("Press Ctrl-C to stop. Remote interfaces are not enabled.")
            try:
                server.serve_forever(poll_interval=0.5)
            except KeyboardInterrupt:
                print("\nStopping OMNI Local Agent.")
            finally:
                server.server_close()
            return 0
    except (AgentError, OSError) as exc:
        print(f"omni-agent: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
