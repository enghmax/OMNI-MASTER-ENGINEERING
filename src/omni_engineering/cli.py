"""Command-line interface for OMNI MASTER ENGINEERING."""
from __future__ import annotations

import argparse
import platform
import sys

from . import __version__
from .config import load_and_validate
from .workflow_executor import WorkflowExecutionError, plan_workflow, run_workflow
from .workflow import load_and_validate_workflow


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni",
        description="Local-first engineering checks for OMNI projects.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Report runtime readiness.")
    validate = sub.add_parser("validate", help="Validate a project JSON configuration.")
    validate.add_argument("config", help="Path to the project JSON configuration.")

    workflow = sub.add_parser("workflow", help="Validate, plan, and safely run workflows.")
    workflow_sub = workflow.add_subparsers(dest="workflow_command", required=True)
    wf_validate = workflow_sub.add_parser("validate", help="Validate a workflow JSON file.")
    wf_validate.add_argument("file", help="Workflow JSON file.")
    wf_plan = workflow_sub.add_parser("plan", help="Show dependency-ordered workflow plan.")
    wf_plan.add_argument("file", help="Workflow JSON file.")
    wf_plan.add_argument("--workspace", default=".", help="Project workspace (default: current directory).")
    wf_run = workflow_sub.add_parser("run", help="Dry-run by default; execute only with --execute.")
    wf_run.add_argument("file", help="Workflow JSON file.")
    wf_run.add_argument("--workspace", default=".", help="Project workspace (default: current directory).")
    wf_run.add_argument("--execute", action="store_true", help="Execute allowlisted actions after per-task approval.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "doctor":
        print("OMNI environment check")
        print(f"Python: {platform.python_version()}")
        print(f"Platform: {platform.platform()}")
        print("Core mode: local; external API calls: none")
        print("Result: basic runtime information collected.")
        return 0

    if args.command == "validate":
        errors = load_and_validate(args.config)
        if errors:
            print("Configuration validation failed:")
            for error in errors:
                print(f"- {error}")
            return 1
        print(f"Configuration valid: {args.config}")
        return 0

    try:
        if args.workflow_command == "validate":
            errors = load_and_validate_workflow(args.file)
            if errors:
                print("Workflow validation failed:")
                for error in errors:
                    print(f"- {error}")
                return 1
            print(f"Workflow valid: {args.file}")
            return 0
        if args.workflow_command == "plan":
            workflow, order = plan_workflow(args.file)
            print(f"Workflow: {workflow['name']}")
            for index, name in enumerate(order, 1):
                task = next(task for task in workflow["tasks"] if task["name"] == name)
                print(f"{index}. {name} [{task.get('action', 'noop')}]")
            print("Plan generated; no tasks were executed.")
            return 0
        if args.workflow_command == "run":
            return run_workflow(args.file, args.workspace, execute=args.execute)
    except (WorkflowExecutionError, OSError) as exc:
        print(f"Workflow error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
