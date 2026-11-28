import json

from omni_engineering.config import validate_config


def valid_config():
    return {
        "project": {"name": "OMNI", "description": "Toolkit", "version": "0.1.0"},
        "operation": {"mode": "hybrid", "autonomy": "controlled"},
        "security": {"level": "maximum", "human_approval_required": True},
        "quality": {"testing": "strict", "zero_cost_core": True},
    }


def test_valid_config_has_no_errors():
    assert validate_config(valid_config()) == []


def test_missing_section_is_reported():
    config = valid_config()
    del config["security"]
    assert any("security" in error for error in validate_config(config))


def test_invalid_mode_is_reported():
    config = valid_config()
    config["operation"]["mode"] = "unbounded"
    assert any("operation.mode" in error for error in validate_config(config))


def test_non_object_root_is_rejected():
    assert validate_config([]) == ["Configuration root must be a JSON object."]


def test_wrong_boolean_type_is_rejected():
    config = valid_config()
    config["quality"]["zero_cost_core"] = "yes"
    assert any("zero_cost_core" in error for error in validate_config(config))
