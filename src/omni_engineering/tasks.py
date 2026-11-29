"""Dependency ordering only; workflow tasks are never executed."""
from .workflow import validate_workflow

class TaskGraphError(ValueError):
    pass

def execution_order(workflow):
    errors = validate_workflow(workflow)
    if errors:
        raise TaskGraphError("; ".join(errors))
    tasks = {t["name"]: t for t in workflow["tasks"]}
    temporary, permanent, ordered = set(), set(), []
    def visit(name):
        if name in permanent:
            return
        if name in temporary:
            raise TaskGraphError(f"Dependency cycle detected at task: {name}")
        temporary.add(name)
        for dep in tasks[name].get("depends_on", []):
            visit(dep)
        temporary.remove(name)
        permanent.add(name)
        ordered.append(name)
    for name in tasks:
        visit(name)
    return ordered
