# Architecture

## Current release (0.1.0)

The first release deliberately keeps a small core:

- CLI layer: parses commands and returns process exit codes.
- Validation layer: checks the supported project configuration contract.
- Schema: documents the JSON configuration shape for editors and external validators.
- Tests: verify valid and invalid configuration behavior.

The core uses only the Python standard library. `pytest` is a development-only dependency.

## Target architecture

Future capabilities should be isolated behind explicit interfaces:

1. Core domain and configuration.
2. Plugin/capability registry.
3. Local workflow runner.
4. Optional provider adapters (AI models, MCP servers, storage).
5. Policy and approval layer.
6. Observability and audit records.

No optional integration should become a mandatory network dependency of the core.

## Trust boundaries

Treat user-provided configuration, repository content, tool output, and external responses as untrusted. Validate inputs, avoid implicit command execution, and require human approval for destructive or externally visible actions.
