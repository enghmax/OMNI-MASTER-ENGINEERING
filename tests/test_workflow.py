import pytest
from omni_engineering.workflow import validate_workflow
from omni_engineering.tasks import execution_order, TaskGraphError

def test_valid_workflow_and_order():
    w = {"name": "sample", "tasks": [
        {"name": "build", "depends_on": []},
        {"name": "test", "depends_on": ["build"]}]}
    assert validate_workflow(w) == []
    assert execution_order(w) == ["build", "test"]

def test_unknown_dependency_rejected():
    w = {"name": "sample", "tasks": [{"name": "test", "depends_on": ["missing"]}]}
    assert any("unknown task" in e for e in validate_workflow(w))

def test_cycle_rejected():
    w = {"name": "cycle", "tasks": [
        {"name": "a", "depends_on": ["b"]},
        {"name": "b", "depends_on": ["a"]}]}
    with pytest.raises(TaskGraphError):
        execution_order(w)
