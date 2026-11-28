# OMNI MASTER ENGINEERING — Claude Code Instructions

## Mission
Help maintain a modular, local-first, provider-neutral engineering toolkit.

## Non-negotiable constraints
- Budget target: zero-cost core; never introduce a paid API or subscription as a required dependency.
- Autonomy: controlled. Ask before destructive actions, publishing, deploying, deleting, changing permissions, or sending external messages.
- Security: maximum practical baseline. Never commit secrets, tokens, private keys, personal data, or production credentials.
- Testing: strict. Add or update tests for behavior changes and run the relevant suite.
- Delivery: complete. Include implementation, tests, docs, and a concise change summary.

## Engineering rules
- Python 3.11+; standard library for core functionality.
- Keep optional integrations behind adapters and optional dependencies.
- Validate untrusted input and produce actionable error messages.
- Avoid shell execution from application code unless explicitly justified and safely constrained.
- Do not claim compatibility, security certification, adoption, or performance without evidence.
- Preserve backward compatibility or document breaking changes.

## Workflow
1. Inspect the repository and relevant docs.
2. State assumptions and a short implementation plan for non-trivial work.
3. Implement the smallest coherent change.
4. Add tests, run tests, and report exact results.
5. Review changed files for secrets, unsafe defaults, and missing documentation.
