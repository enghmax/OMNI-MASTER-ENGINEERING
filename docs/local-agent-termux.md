# Local OMNI Agent for Android / Termux

**Version:** 0.1.0  
**Profile:** Access=controlled; Scope=termux; Security=maximum; Budget=zero.

## Security contract

- Binds only to IPv4 loopback `127.0.0.1`; all other bind addresses are rejected.
- Uses a cryptographically random bearer token generated locally and stored under `~/.config/omni-agent/token` with owner-only permissions (0700 directory / 0600 file).
- Does not transmit the token, request bodies, file contents, or command output to the audit log.
- Exposes a fixed capability allowlist: `status.read`, `workspace.list`, `workspace.read`, `audit.read`.
- No shell, arbitrary subprocess, file write/delete, dynamic plugin import, CORS, or remote network access.
- File reads are constrained to the configured workspace; reads are limited to 64 KiB and directory listings to 200 entries.
- JSON request bodies are limited to 16 KiB. Audit events are append-only JSONL with a SHA-256 hash chain.

The API is intentionally read-only in v0.1.0. A later write capability must be implemented as a separate feature with local interactive approval, narrow path rules, and dedicated tests; do not add a generic command endpoint.

## Install on Termux

Install Python from the Termux package manager:

```sh
pkg update
pkg install python git
cd ~/OMNI-MASTER-ENGINEERING
python -m pip install -e .
```

The package uses only the Python standard library for this agent. No API key, cloud service, subscription, or paid dependency is needed.

## Run

From the repository root:

```sh
python -m omni_engineering.local_agent --workspace "$HOME/OMNI-MASTER-ENGINEERING"
```

Keep this Termux session open. Stop with Ctrl-C. The first run creates the token file automatically.

In another Termux session, check health:

```sh
curl http://127.0.0.1:8765/health
```

Read the token locally (do not share it):

```sh
TOKEN_FILE="$HOME/.config/omni-agent/token"
chmod 700 "$HOME/.config/omni-agent"
chmod 600 "$TOKEN_FILE"
```

Example authenticated request (token is read by the shell and is not printed):

```sh
TOKEN="$(cat "$HOME/.config/omni-agent/token")"
curl -sS http://127.0.0.1:8765/v1/request \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"action":"status.read","args":{}}'
unset TOKEN
```

To read a project file:

```sh
TOKEN="$(cat "$HOME/.config/omni-agent/token")"
curl -sS http://127.0.0.1:8765/v1/request \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"action":"workspace.read","args":{"path":"README.md"}}'
unset TOKEN
```

## Tests

On Termux:

```sh
python -m unittest discover -s tests -p 'test_local_agent.py' -v
```

On the development machine:

```sh
python -m unittest discover -s tests -p 'test_local_agent.py' -v
pytest
```

These are portable Python unit/loopback integration tests, not a claim of physical-device certification. The final Android validation must be run on the target phone using the commands above.

## Important connectivity boundary

This server is local to the Android device. It is reachable by applications on that device through loopback. A cloud-hosted ChatGPT session cannot directly connect to `127.0.0.1` on your phone. Do not expose this server to the internet or bind it to `0.0.0.0`. If remote access is ever required, design a separate authenticated, encrypted, outbound-only relay with explicit pairing and revocation.

## Incident response

Rotate the token by stopping the agent, deleting only `~/.config/omni-agent/token`, then restarting it. Protect the config directory and audit log. If the device is shared or compromised, revoke any downstream credentials separately.
