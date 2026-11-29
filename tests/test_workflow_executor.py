import json

import pytest

from omni_engineering.workflow_executor import (
    WorkflowExecutionError,
    load_workflow,
    plan_workflow,
    run_workflow,
)


def make_workflow(tmp_path, tasks):
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps({"name": "test-flow", "tasks": tasks}), encoding="utf-8")
    return path


def test_plan_orders_dependencies(tmp_path):
    path = make_workflow(tmp_path, [
        {"name": "second", "depends_on": ["first"]},
        {"name": "first", "depends_on": []},
    ])
    _, order = plan_workflow(path)
    assert order == ["first", "second"]


def test_dry_run_never_executes_or_creates_audit(tmp_path):
    path = make_workflow(tmp_path, [{"name": "compile", "action": "compileall", "params": {"path": "."}}])
    messages = []
    result = run_workflow(path, tmp_path, output=messages.append)
    assert result == 0
    assert any("dry-run" in line for line in messages)
    assert not (tmp_path / ".omni" / "audit.jsonl").exists()


def test_unknown_action_rejected_before_execution(tmp_path):
    path = make_workflow(tmp_path, [{"name": "bad", "action": "shell", "params": {"command": "id"}}])
    with pytest.raises(WorkflowExecutionError, match="unsupported action"):
        load_workflow(path)


def test_path_traversal_rejected(tmp_path):
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("not a target", encoding="utf-8")
    path = make_workflow(tmp_path, [{
        "name": "compile", "action": "compileall", "params": {"path": "../outside.txt"}
    }])
    messages = []
    assert run_workflow(path, tmp_path, execute=True, approve=lambda _: True, output=messages.append) == 1
    assert any("escapes the workspace" in line for line in messages)


def test_execute_requires_approval_and_writes_audit(tmp_path):
    path = make_workflow(tmp_path, [{"name": "safe", "action": "noop"}])
    messages = []
    assert run_workflow(path, tmp_path, execute=True, approve=lambda _: True, output=messages.append) == 0
    audit = (tmp_path / ".omni" / "audit.jsonl").read_text(encoding="utf-8")
    assert '"outcome": "success"' in audit
    assert any("completed successfully" in line for line in messages)


def test_declined_approval_stops_execution(tmp_path):
    path = make_workflow(tmp_path, [{"name": "safe", "action": "noop"}])
    messages = []
    assert run_workflow(path, tmp_path, execute=True, approve=lambda _: False, output=messages.append) == 2
    assert any("approval denied" in line for line in messages)
