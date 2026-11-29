from omni_engineering.cli import build_parser


def test_workflow_plan_command_is_registered():
    args = build_parser().parse_args(["workflow", "plan", "examples/workflows/basic.json"])
    assert args.command == "workflow"
    assert args.workflow_command == "plan"
    assert args.file == "examples/workflows/basic.json"


def test_workflow_run_defaults_to_dry_run():
    args = build_parser().parse_args(["workflow", "run", "examples/workflows/basic.json"])
    assert args.workflow_command == "run"
    assert args.execute is False


def test_workflow_execute_requires_explicit_flag():
    args = build_parser().parse_args([
        "workflow", "run", "examples/workflows/basic.json", "--execute"
    ])
    assert args.execute is True
