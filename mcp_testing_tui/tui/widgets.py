"""Custom Textual widgets: ToggleTree, ChatLog, ToolTestForm."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from rich.syntax import Syntax
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Static, Tree
from textual.widgets.tree import TreeNode

CHECKED = "[x]"
UNCHECKED = "[ ]"


@dataclass
class ServerNodeData:
    kind: str  # "server"
    server_name: str


@dataclass
class ToolNodeData:
    kind: str  # "tool"
    server_name: str
    tool_name: str


class ToggleTree(Tree):
    """Tree of servers (parents) and tools (children), each togglable via Enter/click."""

    def __init__(self, **kwargs: Any):
        super().__init__("MCP Servers", **kwargs)
        self.show_root = False

    def rebuild_from_state(
        self,
        server_names: list[str],
        server_enabled: dict[str, bool],
        tools_by_server: dict[str, list[str]],
        tool_enabled: dict[str, bool],
    ) -> None:
        """Fully redraw the tree from the given enable-state dictionaries."""
        self.clear()
        for server_name in server_names:
            is_on = server_enabled.get(server_name, False)
            server_node = self.root.add(
                self._label(is_on, server_name),
                data=ServerNodeData(kind="server", server_name=server_name),
                expand=True,
            )
            for tool_name in tools_by_server.get(server_name, []):
                tool_on = tool_enabled.get(tool_name, False)
                server_node.add_leaf(
                    self._label(tool_on, tool_name),
                    data=ToolNodeData(
                        kind="tool", server_name=server_name, tool_name=tool_name
                    ),
                )

    @staticmethod
    def _label(enabled: bool, text: str) -> str:
        if enabled:
            return f"[$success]{CHECKED}[/] {text}"
        return f"[dim]{UNCHECKED} {text}[/]"

    def refresh_node_label(self, node: TreeNode, checked: bool, text: str) -> None:
        node.set_label(self._label(checked, text))


class ChatLog(Static):
    """Scrollable-ish log pane for chat transcript and status lines."""

    def __init__(self, **kwargs: Any):
        super().__init__("", **kwargs)
        self._lines: list[str] = []

    def append(self, line: str) -> None:
        self._lines.append(line)
        self.update("\n".join(self._lines))

    def clear(self) -> None:
        self._lines = []
        self.update("")


class ToolTestForm(Vertical):
    """Form for manually invoking a single tool with JSON args and viewing the raw result."""

    def __init__(self, tool_name: str, **kwargs: Any):
        super().__init__(**kwargs)
        self.tool_name = tool_name

    def compose(self) -> ComposeResult:
        yield Static(f"[$primary bold]Tool:[/] {self.tool_name}", id="tool-test-title")
        yield Static("Input schema:")
        yield Static(Syntax("{}", "json", theme="monokai"), id="tool-schema-output")
        yield Static("Args (JSON object):")
        yield Input(value="{}", id="tool-args-input")
        yield Button("Run", id="tool-run-button", variant="primary")
        # markup=False: tool results are raw/untrusted text (often JSON with
        # literal [] {} chars) and must never be parsed as Rich markup.
        yield Static("", id="tool-result-output", markup=False)

    def set_tool(self, tool_name: str, schema: dict | None = None) -> None:
        """Point the form at a newly-selected tool and reset its args/result."""
        self.tool_name = tool_name
        self.query_one("#tool-test-title", Static).update(f"[$primary bold]Tool:[/] {tool_name}")
        schema_json = json.dumps(schema or {}, indent=2)
        self.query_one("#tool-schema-output", Static).update(
            Syntax(schema_json, "json", theme="monokai", word_wrap=True)
        )
        self.query_one("#tool-args-input", Input).value = "{}"
        self.query_one("#tool-result-output", Static).update("")

    def parse_args(self) -> dict:
        raw = self.query_one("#tool-args-input", Input).value.strip()
        if not raw:
            return {}
        return json.loads(raw)

    def set_result(self, text: str) -> None:
        self.query_one("#tool-result-output", Static).update(text)
