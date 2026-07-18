"""Load MCP server configuration from JSON, with ${VAR} substitution and .env loading."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


@dataclass
class ServerConfig:
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    enabled: bool = True

    def to_connection(self) -> dict:
        """Build a langchain_mcp_adapters StdioConnection dict."""
        connection: dict = {
            "transport": "stdio",
            "command": self.command,
            "args": self.args,
        }
        if self.env:
            connection["env"] = self.env
        return connection


def _substitute_env(value: str) -> str:
    """Replace ${VAR} in value using the process environment.

    Falls back to the literal value already present (no substitution) if the
    variable isn't set in the OS environment, matching Claude Desktop config
    semantics where the JSON's own env block is the source of truth.
    """

    def _replace(match: re.Match) -> str:
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))

    return _VAR_PATTERN.sub(_replace, value)


def load_config(config_path: str | Path, env_path: str | Path | None = None) -> list[ServerConfig]:
    """Load mcp_servers.json into a list of ServerConfig, substituting ${VAR} in env values.

    Also loads a .env file (if present) into the process environment before
    substitution happens, so ${VAR} references can resolve to values defined there.
    """
    config_path = Path(config_path)
    load_dotenv(dotenv_path=env_path if env_path is not None else Path(".env"))

    with config_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    servers: list[ServerConfig] = []
    for name, spec in raw.get("mcpServers", {}).items():
        raw_env = spec.get("env") or {}
        substituted_env = {key: _substitute_env(value) for key, value in raw_env.items()}
        servers.append(
            ServerConfig(
                name=name,
                command=spec["command"],
                args=list(spec.get("args", [])),
                env=substituted_env,
                enabled=bool(spec.get("enabled", True)),
            )
        )
    return servers
