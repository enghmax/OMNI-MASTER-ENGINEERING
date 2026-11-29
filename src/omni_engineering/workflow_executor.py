"""Safe, local workflow planning and execution.

Only fixed built-in actions are supported. Workflow files never provide shell
commands, Python snippets, import paths, or executable plugin code.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Callable, Any

from .audit import AuditLogger
from .config import load_and_validate
from .tasks import execution_order, TaskGraphError
from .workflow import validate_workflow


class WorkflowExecutionError(ValueError):
    """Raised when a workflow cannot be safely loaded or executed."""


ALLOWED_ACTIONS = {"noop", "validate_config", "compileall", "pytest"}
DEFAULT_TIMEOUT = 300
MAX_TIMEOUT = 1800


def load_workflow(path: str | Path) -> dict[str, Any]:
    workflow_path = Path(path).expanduser()
    try:
        data = json.loads(workflow_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WorkflowExecutionError(f"Workflow file not found: {workflow_path}") from exc
    except json.JSONDecodeError as exc:
        raise WorkflowExecutionError(
            f"Invalid workflow JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    except OSError as exc:
        raise WorkflowExecutionError(f"Could not read workflow: {exc}") from exc

    errors = validate_workflow(data)
    if errors:
        raise WorkflowExecutionError("; ".join(errors))
    try:
        execution_order(data)
    except TaskGraphError as exc:
        raise WorkflowExecutionError(str(exc)) from exc
    _validate_actions(data)
    return data


def _validate_actions(workflow: dict[str, Any]) -> None:
    for task in workflow["tasks"]:
        action = task.get("action", "noop")
        if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
            raise WorkflowExecutionError(
                f"Task '{task['name']}' uses unsupported action {action!r}. "
                f"Allowed actions: {', '.join(sorted(ALLOWED_ACTIONS))}."
            )
        params = task.get("params", {})
        if not isinstance(params, dict):
            raise WorkflowExecutionError(f"Task '{task['name']}'.params must be an object.")
        timeout = task.get("timeout_seconds", DEFAULT_TIMEOUT)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= MAX_TIMEOUT:
            raise WorkflowExecutionError(
                f"Task '{task['name']}'.timeout_seconds must be an integer from 1 to {MAX_TIMEOUT}."
            )


def _safe_target(workspace: Path, value: Any, task_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise WorkflowExecutionError(f"Task '{task_name}' requires a non-empty relative path.")
    candidate = Path(value)
    if candidate.is_absolute():
        raise WorkflowExecutionError(f"Task '{task_name}' path must be relative to the workspace.")
    resolved = (workspace / candidate).resolve()
    if not resolved.is_relative_to(workspace):
        raise WorkflowExecutionError(f"Task '{task_name}' path escapes the workspace.")
    if not resolved.exists():
        raise WorkflowExecutionError(f"Task '{task_name}' path does not exist: {value}")
    return resolved


def _run_action(task: dict[str, Any], workspace: Path, output: Callable[[str], None]) -> int:
    name = task["name"]
    action = task.get("action", "noop")
    params = task.get("params", {})
    timeout = task.get("timeout_seconds", DEFAULT_TIMEOUT)

    if action == "noop":
        output(f"  {name}: no-op completed.")
        return 0

    if action == "validate_config":
        target = _safe_target(workspace, params.get("config"), name)
        errors = load_and_validate(target)
        if errors:
            for error in errors:
                output(f"  {name}: {error}")
            return 1
        output(f"  {name}: configuration valid ({target.relative_to(workspace)}).")
        return 0

    if action == "compileall":
        target = _safe_target(workspace, params.get("path", "src"), name)
        command = [sys.executable, "-m", "compileall", "-q", str(target)]
    elif action == "pytest":
        command = [sys.executable, "-m", "pytest"]
        target_value = params.get("path")
        if target_value is not None:
            target = _safe_target(workspace, target_value, name)
            command.append(str(target))
    else:  # Defensive: _validate_actions rejects this before execution.
        raise WorkflowExecutionError(f"Unsupported action: {action}")

    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            shell=False,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        output(f"  {name}: timed out after {timeout} seconds.")
        return 124
    except OSError as exc:
        output(f"  {name}: could not start action: {exc}")
        return 1

    if completed.stdout.strip():
        output(completed.stdout.rstrip())
    if completed.stderr.strip():
        output(completed.stderr.rstrip())
    output(f"  {name}: exit code {completed.returncode}.")
    return completed.returncode


def plan_workflow(path: str | Path) -> tuple[dict[str, Any], list[str]]:
    workflow = load_workflow(path)
    return workflow, execution_order(workflow)


def run_workflow(
    path: str | Path,
    workspace: str | Path = ".",
    *,
    execute: bool = False,
    approve: Callable[[str], bool] | None = None,
    output: Callable[[str], None] = print,
) -> int:
    workflow, order = plan_workflow(path)
    root = Path(workspace).expanduser().resolve()
    if not root.is_dir():
        raise WorkflowExecutionError(f"Workspace is not a directory: {root}")

    tasks = {task["name"]: task for task in workflow["tasks"]}
    output(f"Workflow: {workflow['name']}")
    output(f"Workspace: {root}")
    output(f"Tasks: {len(order)}")
    if not execute:
        for index, name in enumerate(order, 1):
            task = tasks[name]
            output(
                f"  {index}. {name} [{task.get('action', 'noop')}] "
                f"(dry-run; not executed)"
            )
        output("Dry-run complete. Use --execute to run tasks with per-task approval.")
        return 0

    audit = AuditLogger(root / ".omni" / "audit.jsonl")
    for name in order:
        task = tasks[name]
        action = task.get("action", "noop")
        prompt = f"Approve task '{name}' (action: {action})? [y/N] "
        approved = approve(prompt) if approve is not None else input(prompt).strip().lower() in {"y", "yes"}
        if not approved:
            audit.record("workflow.task", "approval_denied", {"workflow": workflow["name"], "task": name, "action": action})
            output(f"Execution stopped: approval denied for '{name}'.")
            return 2
        audit.record("workflow.task", "started", {"workflow": workflow["name"], "task": name, "action": action})
        try:
            result = _run_action(task, root, output)
        except WorkflowExecutionError as exc:
            output(f"  {name}: {exc}")
            audit.record("workflow.task", "failed", {
                "workflow": workflow["name"], "task": name, "action": action, "exit_code": 1
            })
            return 1
        audit.record("workflow.task", "success" if result == 0 else "failed", {
            "workflow": workflow["name"], "task": name, "action": action, "exit_code": result
        })
        if result != 0:
            output(f"Execution stopped: task '{name}' failed.")
            return result
    audit.record("workflow.run", "success", {"workflow": workflow["name"], "task_count": len(order)})
    output("Workflow execution completed successfully.")
    return 0
