import json
import os
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from omni_engineering.local_agent import (
    AgentCore, Handler, LocalHTTPServer, load_or_create_token
)


class LocalAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.workspace / "hello.txt").write_text("hello OMNI", encoding="utf-8")
        self.config = self.root / "config"
        self.token = load_or_create_token(self.config)
        self.core = AgentCore(self.workspace, self.config, self.token)

    def tearDown(self):
        self.tmp.cleanup()

    def test_token_is_stable_and_private(self):
        self.assertEqual(self.token, load_or_create_token(self.config))
        if os.name != "nt":
            self.assertEqual(0o600, (self.config / "token").stat().st_mode & 0o777)

    def test_status_and_workspace_read(self):
        self.assertEqual("controlled", self.core.dispatch("status.read", {})["access"])
        self.assertEqual("hello OMNI", self.core.dispatch("workspace.read", {"path": "hello.txt"})["content"])

    def test_path_traversal_is_denied(self):
        outside = self.root / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        with self.assertRaises((PermissionError, ValueError)):
            self.core.dispatch("workspace.read", {"path": "../outside.txt"})

    def test_arbitrary_action_is_denied(self):
        with self.assertRaises(PermissionError):
            self.core.dispatch("shell.exec", {"command": "id"})

    def test_symlink_is_denied(self):
        link = self.workspace / "linked.txt"
        try:
            link.symlink_to(self.workspace / "hello.txt")
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable on this Android/filesystem configuration")
        with self.assertRaises(PermissionError):
            self.core.dispatch("workspace.read", {"path": "linked.txt"})

    def test_http_auth_and_read(self):
        server = LocalHTTPServer(("127.0.0.1", 0), Handler)
        server.core = self.core
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            body = json.dumps({"action": "workspace.read", "args": {"path": "hello.txt"}})
            conn.request("POST", "/v1/request", body, {"Authorization": "Bearer invalid", "Content-Type": "application/json"})
            self.assertEqual(401, conn.getresponse().status)
            conn.close()

            conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            conn.request("POST", "/v1/request", body, {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
            response = conn.getresponse()
            self.assertEqual(200, response.status)
            self.assertEqual("hello OMNI", json.loads(response.read())["result"]["content"])
            conn.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
