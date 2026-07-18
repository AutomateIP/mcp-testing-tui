"""Tool enable/disable filtering on top of the flat, server-prefixed tool list."""

from __future__ import annotations

from langchain_core.tools import BaseTool


class ToolRegistry:
    """Tracks per-tool enabled state (default: all enabled) over a fetched tool list."""

    def __init__(self):
        self._tools: list[BaseTool] = []
        self._seen_tool_names: set[str] = set()
        self.enabled_tool_names: set[str] = set()

    def set_tools(self, tools: list[BaseTool]) -> None:
        """Replace the known tool list, defaulting any newly-seen tool to enabled."""
        self._tools = tools
        current_names = {t.name for t in tools}
        newly_seen = current_names - self._seen_tool_names
        self.enabled_tool_names = (self.enabled_tool_names & current_names) | newly_seen
        self._seen_tool_names = current_names

    def enable_tool(self, name: str) -> None:
        self.enabled_tool_names.add(name)

    def disable_tool(self, name: str) -> None:
        self.enabled_tool_names.discard(name)

    def is_enabled(self, name: str) -> bool:
        return name in self.enabled_tool_names

    @property
    def all_tools(self) -> list[BaseTool]:
        return list(self._tools)

    def filtered_tools(self) -> list[BaseTool]:
        """Return only the tools currently marked enabled."""
        return [t for t in self._tools if t.name in self.enabled_tool_names]
