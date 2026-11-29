import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from omni_engineering.agent import (
    AgentError,
    AgentRequestHandler,
    AgentService,
    AgentState,
    LocalAgentHTTPServer,
)


def test_init_creates_private_token_and_reuses_no_existing_token(tmp_path):
    state = AgentState(tmp_path / "state")
    token = state.initialize()
    assert len(token) >= 40
    assert state.read_token() == token
    if os.name == "posix":
        assert state.token_path.stat().st_mode & 0o777 == 0o600
        assert state.directory.stat().st_mode & 0o777 == 0o700
    with pytest.raises(AgentError):
        state.initialize()


def test_inspect_doctor_is_read_only(tmp_path):
    state = AgentState(tmp_path / "state")
    state.initialize()
    result = AgentService(root=tmp_path, state=state).inspect({"action": "doctor"})
    assert result["ok"] is True
    assert result["result"]["execution"] == "disabled"
    audit = state.audit_path.read_text(encoding="utf-8")
    assert "doctor" in audit
    assert "token" not in audit.lower()


def test_inspect_validates_config_within_termux_home(tmp_path):
    state = AgentState(tmp_path / "state")
    state.initialize()
    (tmp_path / "project.json").write_text(
        json.dumps({
            "project": {"name": "x", "description": "x", "version": "1"},
            "operation": {"mode": "local", "autonomy": "controlled"},
            "security": {"level": "maximum", "human_approval_required": True},
            "quality": {"testing": "strict", "zero_cost_core": True},
        }),
        encoding="utf-8",
    )
    result = AgentService(root=tmp_path, state=state).inspect(
        {"action": "validate_config", "path": "project.json"}
    )
    assert result["result"]["valid"] is True


def test_inspect_rejects_absolute_and_traversal_paths(tmp_path):
    state = AgentState(tmp_path / "state")
    state.initialize()
    service = AgentService(root=tmp_path, state=state)
    with pytest.raises(AgentError):
        service.inspect({"action": "validate_config", "path": "../outside.json"})
    with pytest.raises(AgentError):
        service.inspect({"action": "validate_config", "path": str(tmp_path / "x.json")})


def test_inspect_rejects_arbitrary_commands_and_extra_fields(tmp_path):
    state = AgentState(tmp_path / "state")
    state.initialize()
    service = AgentService(root=tmp_path, state=state)
    with pytest.raises(AgentError):
        service.inspect({"action": "shell", "command": "id"})
    with pytest.raises(AgentError):
        service.inspect({"action": "doctor", "extra": "not-allowed"})


def test_inspect_rejects_hidden_paths_and_symlink_escape(tmp_path):
    state = AgentState(tmp_path / "state")
    state.initialize()
    (tmp_path / ".hidden.json").write_text("{}", encoding="utf-8")
    outside = tmp_path.parent / "outside-omni.json"
    outside.write_text("{}", encoding="utf-8")
    (tmp_path / "escape.json").symlink_to(outside)
    service = AgentService(root=tmp_path, state=state)
    with pytest.raises(AgentError):
        service.inspect({"action": "validate_config", "path": ".hidden.json"})
    with pytest.raises(AgentError):
        service.inspect({"action": "validate_config", "path": "escape.json"})


def test_http_api_requires_bearer_token_and_serves_loopback_only(tmp_path):
    state = AgentState(tmp_path / "state")
    token = state.initialize()
    service = AgentService(root=tmp_path, state=state)
    server = LocalAgentHTTPServer(("127.0.0.1", 0), service, token)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/v1/status"
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(url, timeout=3)
        assert error.value.code == 401
        request = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {token}"}
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            body = json.loads(response.read())
        assert body["ok"] is True
        assert body["result"]["execution"] == "disabled"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_http_api_rejects_unknown_actions(tmp_path):
    state = AgentState(tmp_path / "state")
    token = state.initialize()
    server = LocalAgentHTTPServer(
        ("127.0.0.1", 0), AgentService(root=tmp_path, state=state), token
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/v1/inspect"
    request = urllib.request.Request(
        url,
        data=json.dumps({"action": "shell", "command": "whoami"}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=3)
        assert error.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
