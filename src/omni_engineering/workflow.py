"""Declarative JSON workflow validation; this module does not execute tasks."""
import json
from pathlib import Path

def validate_workflow(data):
    if not isinstance(data, dict):
        return ["Workflow root must be a JSON object."]
    errors = []
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        errors.append("'name' must be a non-empty string.")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("'tasks' must be a non-empty array.")
        return errors
    names = set()
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            errors.append(f"tasks[{i}] must be an object.")
            continue
        name = task.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"tasks[{i}].name must be a non-empty string.")
            continue
        if name in names:
            errors.append(f"Duplicate task name: {name}")
        names.add(name)
        if not isinstance(task.get("description", ""), str):
            errors.append(f"tasks[{i}].description must be a string.")
        deps = task.get("depends_on", [])
        if not isinstance(deps, list) or any(not isinstance(x, str) for x in deps):
            errors.append(f"tasks[{i}].depends_on must be an array of strings.")
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            continue
        deps = task.get("depends_on", [])
        if isinstance(deps, list):
            for dep in deps:
                if dep not in names:
                    errors.append(f"tasks[{i}] depends on unknown task: {dep}")
                elif dep == task.get("name"):
                    errors.append(f"tasks[{i}] cannot depend on itself.")
    return errors

def load_and_validate_workflow(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"File not found: {path}"]
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"]
    except OSError as exc:
        return [f"Could not read file: {exc}"]
    return validate_workflow(data)
