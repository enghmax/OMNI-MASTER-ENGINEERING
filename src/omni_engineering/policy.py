"""Policy decision gate; it evaluates but never executes actions."""
from dataclasses import dataclass

@dataclass(frozen=True)
class ActionRequest:
    action: str
    destructive: bool = False
    externally_visible: bool = False

@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reason: str

class PolicyEngine:
    def __init__(self, require_approval=True):
        self.require_approval = require_approval

    def evaluate(self, request: ActionRequest, approved=False):
        if not request.action.strip():
            return PolicyDecision(False, False, "Action name must not be empty.")
        consequential = request.destructive or request.externally_visible
        if consequential and self.require_approval and not approved:
            return PolicyDecision(False, True, "Human approval is required.")
        return PolicyDecision(True, False, "Policy checks passed.")
