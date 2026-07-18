"""MultiServerMCPClient lifecycle management with per-server enable/disable."""

from __future__ import annotations

import shutil

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from mcp_testing_tui.config import ServerConfig

_NODE_LIKE_COMMANDS = {"npx", "node", "npm"}


class ServerNotExecutableError(RuntimeError):
    """Raised when a server's command is not found on PATH."""


def check_command_available(command: str) -> None:
    """Fail fast if an npx/node/npm-based server command isn't on PATH."""
    if command in _NODE_LIKE_COMMANDS and shutil.which(command) is None:
        raise ServerNotExecutableError(
            f"Command '{command}' was not found on PATH. Install Node.js/npm "
            f"(which provides '{command}') before enabling this server."
        )


class MCPManager:
    """Owns the set of enabled MCP servers and builds MultiServerMCPClient instances on demand."""

    def __init__(self, servers: list[ServerConfig]):
        self._servers: dict[str, ServerConfig] = {s.name: s for s in servers}
        self.enabled_servers: set[str] = {s.name for s in servers if s.enabled}

    @property
    def all_server_names(self) -> list[str]:
        return list(self._servers.keys())

    def enable_server(self, name: str) -> None:
        check_command_available(self._servers[name].command)
        self.enabled_servers.add(name)

    def disable_server(self, name: str) -> None:
        self.enabled_servers.discard(name)

    def is_enabled(self, name: str) -> bool:
        return name in self.enabled_servers

    def build_client(self) -> MultiServerMCPClient:
        """Build a client scoped to the currently-enabled servers only."""
        connections = {
            name: server.to_connection()
            for name, server in self._servers.items()
            if name in self.enabled_servers
        }
        return MultiServerMCPClient(connections, tool_name_prefix=True)

    async def get_tools(self) -> list[BaseTool]:
        """Fetch the flat, server-prefixed tool list for all enabled servers."""
        if not self.enabled_servers:
            return []
        client = self.build_client()
        return await client.get_tools()
