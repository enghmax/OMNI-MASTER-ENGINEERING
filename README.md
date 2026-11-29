# OMNI MASTER ENGINEERING

**An open-source, modular engineering starter kit for AI-assisted software development.**

OMNI MASTER ENGINEERING provides a local-first foundation for project governance, configuration validation, safe workflow planning and execution, automated testing, and optional Claude Code guidance.

> Status: **Early-stage engineering toolkit**. A passing test suite does not constitute production certification.

## v0.3.0 capabilities

- `omni doctor`: report local Python/runtime readiness.
- `omni validate FILE`: validate an OMNI project configuration.
- `omni workflow validate FILE`: validate a workflow manifest.
- `omni workflow plan FILE`: show dependency-ordered tasks without executing them.
- `omni workflow run FILE`: dry-run only by default.
- `omni workflow run FILE --execute`: execute supported built-in actions after individual human approval.
- Append-only JSONL audit records for executed tasks.
- No arbitrary shell commands, dynamic imports, or executable plugin code from workflow files.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Android / Termux / macOS / Linux:
# source .venv/bin/activate

python -m pip install -e ".[dev]"
omni doctor
omni validate examples/omni.project.json
omni workflow validate examples/workflows/basic.json
omni workflow plan examples/workflows/basic.json
omni workflow run examples/workflows/basic.json
pytest
```

The core has no paid API dependency and makes no external API calls.

## Workflow execution safety

Workflow JSON is declarative. It cannot provide shell commands, Python source, module names, or arbitrary executable paths. The executor supports only these built-in actions:

| Action | Behavior |
| --- | --- |
| `noop` | Records a no-op task |
| `validate_config` | Validates a project JSON file inside the workspace |
| `compileall` | Compiles Python files without executing them |
| `pytest` | Runs the fixed command `python -m pytest` |

All paths are resolved and constrained to the selected workspace. Subprocesses use argument arrays with `shell=False` and bounded timeouts. Execution is never implicit: without `--execute`, the command only prints a dry-run plan. With `--execute`, each task requires an interactive yes/no approval. A declined approval stops the workflow. Audit logs are written to `.omni/audit.jsonl`; logs contain task metadata and exit codes, not command output or secrets.

Example:

```bash
# Planning only; no side effects
omni workflow plan examples/workflows/basic.json

# Dry-run (default)
omni workflow run examples/workflows/basic.json

# Real execution; approve each task interactively
omni workflow run examples/workflows/basic.json --execute
```

## Configuration

See `examples/omni.project.json` and `docs/configuration.md`.

## Project principles

1. **Controlled autonomy:** automation does not silently perform consequential actions.
2. **Security by default:** least privilege, secret hygiene, workspace boundaries, and explicit trust boundaries.
3. **Testable changes:** meaningful changes include automated tests.
4. **Provider neutrality:** AI integrations are optional adapters, not hard dependencies.
5. **Honest project metrics:** report only verifiable usage and contribution statistics.

## Repository map

```text
src/omni_engineering/   Core CLI, validation, planning, and executor
schemas/                Configuration schemas
examples/               Example project and workflow configurations
tests/                  Automated tests
docs/                   Architecture and operating guidance
.claude/                Optional Claude Code project guidance
.github/                CI, security, and contribution templates
```

## Roadmap

- [x] Minimal CLI and configuration validation
- [x] Unit tests and CI workflow
- [x] Security and contribution documentation
- [x] Dependency-aware workflow planning
- [x] Local allowlisted workflow executor with approval gates and audit logging
- [ ] Expanded cross-platform integration tests
- [ ] Optional MCP adapter examples (separate packages)
- [ ] Multi-agent orchestration prototype with approval gates

## Local OMNI Agent (Termux preview)

The optional `omni-agent` command provides a loopback-only, authenticated, read-only inspection API for local Termux clients. It supports runtime status, project configuration validation, and workflow validation/planning. It does not expose shell execution, arbitrary subprocesses, Git writes, plugin loading, or workflow execution over HTTP. Consequential workflow execution remains in the interactive `omni workflow run --execute` command with per-task approval.

See [docs/local-agent-termux.md](docs/local-agent-termux.md) for installation, token handling, API examples, security boundaries, and Android tests.

## Contributing

Read `CONTRIBUTING.md`, open an issue before large changes, and submit focused pull requests with tests.

## License

MIT. See `LICENSE`.
