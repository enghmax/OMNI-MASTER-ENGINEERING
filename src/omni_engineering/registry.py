"""Inert plugin metadata registry; never imports or executes plugin code."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Plugin:
    name: str
    version: str
    description: str
    capabilities: tuple[str, ...] = ()

class RegistryError(ValueError):
    pass

class PluginRegistry:
    def __init__(self):
        self._plugins = {}

    def register(self, plugin: Plugin):
        if not plugin.name.strip():
            raise RegistryError("Plugin name must not be empty.")
        if plugin.name in self._plugins:
            raise RegistryError(f"Plugin already registered: {plugin.name}")
        if any(not c.strip() for c in plugin.capabilities):
            raise RegistryError("Capability names must not be empty.")
        self._plugins[plugin.name] = plugin

    def get(self, name):
        if name not in self._plugins:
            raise RegistryError(f"Unknown plugin: {name}")
        return self._plugins[name]

    def list_plugins(self):
        return sorted(self._plugins.values(), key=lambda p: p.name)

    def find_capability(self, capability):
        return [p for p in self.list_plugins() if capability in p.capabilities]
