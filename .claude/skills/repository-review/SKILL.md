---
name: repository-review
description: Review a proposed repository change for quality, security, tests, and documentation.
---

# Repository Review

1. Inspect the diff and identify changed behavior.
2. Check for secrets, unsafe defaults, untrusted input handling, and excessive permissions.
3. Check test coverage for the changed behavior.
4. Check documentation and compatibility impact.
5. Report findings by severity with file and line references.
6. Do not claim a clean security audit; describe only checks actually performed.
