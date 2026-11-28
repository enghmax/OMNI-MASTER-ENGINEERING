"""Validation for the minimal OMNI project configuration."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REQUIRED_TOP_LEVEL = {"project", "operation", "security", "quality"}


class ConfigError(ValueError):
    """Raised when a project configuration is invalid."""


def validate_config(data: Any) -> list[str]:
    """Return validation errors; an empty list means the config is valid."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Configuration root must be a JSON object."]

    missing = REQUIRED_TOP_LEVEL - data.keys()
    if missing:
        errors.append("Missing top-level sections: " + ", ".join(sorted(missing)))

    project = data.get("project")
    if not isinstance(project, dict):
        errors.append("'project' must be an object.")
    else:
        for key in ("name", "description", "version"):
            if not isinstance(project.get(key), str) or not project[key].strip():
                errors.append(f"'project.{key}' must be a non-empty string.")

    operation = data.get("operation")
    if not isinstance(operation, dict):
        errors.append("'operation' must be an object.")
    else:
        if operation.get("mode") not in {"local", "hybrid"}:
            errors.append("'operation.mode' must be 'local' or 'hybrid'.")
        if operation.get("autonomy") not in {"controlled", "supervised"}:
            errors.append("'operation.autonomy' must be 'controlled' or 'supervised'.")

    security = data.get("security")
    if not isinstance(security, dict):
        errors.append("'security' must be an object.")
    else:
        if security.get("level") not in {"standard", "strict", "maximum"}:
            errors.append("'security.level' must be standard, strict, or maximum.")
        if not isinstance(security.get("human_approval_required"), bool):
            errors.append("'security.human_approval_required' must be boolean.")

    quality = data.get("quality")
    if not isinstance(quality, dict):
        errors.append("'quality' must be an object.")
    else:
        if quality.get("testing") not in {"basic", "strict"}:
            errors.append("'quality.testing' must be 'basic' or 'strict'.")
        if not isinstance(quality.get("zero_cost_core"), bool):
            errors.append("'quality.zero_cost_core' must be boolean.")

    return errors


def load_and_validate(path: str | Path) -> list[str]:
    """Load JSON from path and return validation errors."""
    config_path = Path(path)
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"File not found: {config_path}"]
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"]
    except OSError as exc:
        return [f"Could not read file: {exc}"]
    return validate_config(data)
