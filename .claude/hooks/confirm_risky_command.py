"""Example Claude Code hook: block clearly destructive shell commands.

This is a conservative demonstration, not a complete shell security sandbox.
Review and adapt before enabling in a real environment.
"""
import json
import re
import sys

BLOCK_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\b(del|rmdir)\s+/s\b",
    r"\bformat\s+[a-z]:",
    r"\bgit\s+push\s+--force\b",
]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("Could not parse hook input; blocking for safety.", file=sys.stderr)
        return 2

    command = str(payload.get("tool_input", {}).get("command", ""))
    if any(re.search(pattern, command, re.IGNORECASE) for pattern in BLOCK_PATTERNS):
        print("Blocked by OMNI example safety hook: review this destructive command manually.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
