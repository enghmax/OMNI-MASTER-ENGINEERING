import pytest
from omni_engineering.registry import Plugin, PluginRegistry, RegistryError

def test_register_and_find_capability():
    r = PluginRegistry()
    p = Plugin("local-tools", "0.1", "Local utilities", ("config.validate",))
    r.register(p)
    assert r.get("local-tools") == p
    assert r.find_capability("config.validate") == [p]

def test_duplicate_plugin_rejected():
    r = PluginRegistry()
    p = Plugin("same", "1", "Example")
    r.register(p)
    with pytest.raises(RegistryError):
        r.register(p)
