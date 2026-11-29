from omni_engineering.policy import ActionRequest, PolicyEngine

def test_consequential_action_requires_approval():
    d = PolicyEngine().evaluate(ActionRequest("deploy", externally_visible=True))
    assert not d.allowed and d.requires_approval

def test_approved_action_is_allowed():
    d = PolicyEngine().evaluate(ActionRequest("deploy", externally_visible=True), approved=True)
    assert d.allowed and not d.requires_approval

def test_non_consequential_action_is_allowed():
    assert PolicyEngine().evaluate(ActionRequest("validate")).allowed
