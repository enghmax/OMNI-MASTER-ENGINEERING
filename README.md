# OMNI MASTER ENGINEERING

**An open-source, modular engineering starter kit for AI-assisted software development.**

OMNI MASTER ENGINEERING provides a small, auditable foundation for project governance, configuration validation, automated testing, security-conscious workflows, and optional Claude Code guidance.

> Status: **Early-stage starter project**. It is not yet an established ecosystem and makes no claims about adoption, downloads, contributors, or production certification.

## Goals

- Keep the core usable without paid APIs or cloud services.
- Prefer local-first tools and explicit human approval for consequential actions.
- Provide repeatable project checks and a clear contribution workflow.
- Keep AI-provider integrations optional and replaceable.
- Make security, tests, and documentation part of the initial repository.

## Included in this release

- `omni doctor`: report local Python/runtime readiness.
- `omni validate`: validate an OMNI project configuration.
- JSON Schema for the configuration contract.
- Unit tests and GitHub Actions CI.
- Security policy, contribution guide, issue templates, and pull-request template.
- Optional Claude Code project instructions, one agent, one skill, and a human-confirmed hook example.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install -e ".[dev]"
omni doctor
omni validate examples/omni.project.json
pytest
```

No API key is required. The core CLI does not call external services.

## Configuration

See [`examples/omni.project.json`](examples/omni.project.json) and [`docs/configuration.md`](docs/configuration.md).

## Project principles

1. **Controlled autonomy:** automation must not silently perform destructive or externally visible actions.
2. **Security by default:** least privilege, secret hygiene, dependency review, and explicit trust boundaries.
3. **Testable changes:** meaningful changes include automated tests.
4. **Provider neutrality:** AI integrations are optional adapters, not hard dependencies.
5. **Honest project metrics:** report only verifiable usage and contribution statistics.

## Repository map

```text
src/omni_engineering/   Core CLI and validation
schemas/                Configuration schema
examples/               Example project configuration
tests/                  Automated tests
docs/                   Architecture and operating guidance
.claude/                Optional Claude Code project guidance
.github/                CI, security, and contribution templates
```

## Roadmap

- [x] Minimal CLI and configuration validation
- [x] Unit tests and CI workflow
- [x] Security and contribution documentation
- [ ] Plugin interface and capability registry
- [ ] Local task runner and workflow manifests
- [ ] MCP adapter examples (optional; separate packages)
- [ ] Multi-agent orchestration prototype with approval gates
- [ ] Cross-platform integration tests

Roadmap items are proposals, not completed features.

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md), open an issue before large changes, and submit focused pull requests with tests.

## License

MIT. See [`LICENSE`](LICENSE).
