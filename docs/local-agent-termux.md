# OMNI Local Agent – Termux

## Security model

The first Local Agent release is a **local inspection bridge**, not a remote shell.

- Binds only to IPv4 loopback `127.0.0.1`; there is no LAN or public bind option.
- Uses a 256-bit-class random bearer secret generated locally with Python `secrets`.
- Stores the token in the Termux home configuration directory with mode `0600`; the directory is mode `0700` on POSIX.
- Requires the bearer token for every API endpoint.
- Rejects unexpected Host headers, non-JSON requests, oversized request bodies, unknown fields, hidden paths, absolute paths, path traversal, and symlink escapes.
- Allows only `doctor`, `validate_config`, `workflow_validate`, and `workflow_plan`.
- Does not expose shell, Python evaluation, arbitrary subprocesses, plugin loading, file writes, Git operations, or workflow execution over HTTP.
- Writes metadata-only JSONL audit records. Tokens, request bodies, and file contents are never logged.
- No cloud service, paid API, or external network call is required.

**Important:** loopback binding limits network exposure but does not isolate the API from other processes running under the same Android/Termux user. Keep the token private. Do not use a tunnel, port-forward, or public bind with this initial version.

## Install on Termux

From the OMNI repository root:

```bash
pkg update
pkg install -y python
python -m pip install -e ".[dev]"
omni-agent --version
```

Initialize the token once:

```bash
omni-agent init
```

The token is stored at:

```text
~/.config/omni-agent/agent.token
```

Retrieve it only inside Termux when needed:

```bash
TOKEN="$(omni-agent token)"
```

Do not paste the token into ChatGPT, GitHub, issue trackers, shell transcripts, or screenshots.

## Start the local API

```bash
omni-agent doctor
omni-agent serve
```

The server listens at `http://127.0.0.1:8765`. Keep this Termux session open. Stop it with Ctrl-C.

In a second Termux session, verify status:

```bash
TOKEN="$(omni-agent token)"
curl --fail --silent --show-error \
  -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:8765/v1/status
unset TOKEN
```

Inspect a project configuration (paths are relative to Termux home):

```bash
TOKEN="$(omni-agent token)"
curl --fail --silent --show-error \
  -X POST http://127.0.0.1:8765/v1/inspect \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"action":"validate_config","path":"OMNI-MASTER-ENGINEERING-OPEN-SOURCE/examples/omni.project.json"}'
unset TOKEN
```

For a workflow plan, replace the request body with:

```json
{"action":"workflow_plan","path":"OMNI-MASTER-ENGINEERING-OPEN-SOURCE/examples/workflows/basic.json"}
```

## Controlled execution boundary

The HTTP API deliberately cannot execute workflows. It only validates and plans them. To execute a workflow, return to the repository directory and use the existing interactive CLI:

```bash
cd ~/OMNI-MASTER-ENGINEERING-OPEN-SOURCE
omni workflow run examples/workflows/basic.json --execute
```

OMNI will ask for a separate yes/no approval for each task. Do not add a remote execution endpoint without a separate threat model, approval design, and security review.

## Tests

```bash
python -m pytest -q
python -m compileall -q src tests
```

The test suite covers token permissions, read-only behavior, path traversal, symlink escape, hidden paths, authentication, and rejection of arbitrary commands.

## ChatGPT connectivity limitation

Installing this agent does **not** give the ChatGPT Android app direct access to the Termux process or its loopback address. The HTTP API is available to local clients on the same device. A future supported MCP/connector bridge would be a separate integration and must preserve the same allowlist and approval boundaries.
