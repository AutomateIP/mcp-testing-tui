"""Textual App: server/tool toggle tree, chat pane, and a docked tool test console."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.theme import Theme
from textual.widgets import Button, Footer, Header, Input, Static

from mcp_testing_tui.agent import AgentSession
from mcp_testing_tui.mcp_manager import MCPManager, ServerNotExecutableError
from mcp_testing_tui.runner import format_step_block
from mcp_testing_tui.tui.widgets import (
    ChatLog,
    ServerNodeData,
    ToggleTree,
    ToolNodeData,
    ToolTestForm,
)

# Matches the user's shell PS1: bright magenta venv/accent, green path/success.
MAGENTA_GREEN_THEME = Theme(
    name="magenta-green",
    primary="#FF00FF",
    secondary="#00AA00",
    accent="#FF00FF",
    success="#00C800",
    warning="#FFAA00",
    error="#FF5555",
    foreground="#E0E0E0",
    background="#121212",
    surface="#1A1A1A",
    panel="#1E1E1E",
    dark=True,
)


class TestingApp(App):
    """Main TUI app: toggle tree + chat pane (if --chat) + docked tool test console."""

    CSS = """
    #main-body {
        height: 1fr;
    }
    ToggleTree {
        width: 40%;
        border: round $accent;
        border-title-color: $accent;
    }
    #right-pane {
        width: 60%;
    }
    ChatLog {
        height: 1fr;
        border: round $accent;
        overflow-y: scroll;
    }
    #tool-test-panel {
        height: 0;
        border: round $accent;
        padding: 0 1;
        display: none;
    }
    #tool-test-panel.visible {
        height: 40%;
        display: block;
    }
    #tool-test-title {
        color: $success;
    }
    #tool-schema-output {
        max-height: 10;
        overflow-y: auto;
        border: round $secondary;
        padding: 0 1;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("enter", "toggle_node", "Toggle"),
        ("t", "test_tool", "Test tool"),
    ]

    def __init__(self, mcp_manager: MCPManager, agent_session: AgentSession, chat_mode: bool):
        super().__init__()
        self.mcp_manager = mcp_manager
        self.agent_session = agent_session
        self.chat_mode = chat_mode
        self.tools_by_server: dict[str, list[str]] = {}
        self.tool_server_map: dict[str, str] = {}
        self.conversation: list = []
        self.register_theme(MAGENTA_GREEN_THEME)
        self.theme = "magenta-green"

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-body"):
            yield ToggleTree(id="toggle-tree")
            with Vertical(id="right-pane"):
                if self.chat_mode:
                    yield ChatLog(id="chat-log")
                    yield Input(placeholder="Type a message and press Enter...", id="chat-input")
                else:
                    yield ChatLog(id="chat-log")
        with Vertical(id="tool-test-panel"):
            yield ToolTestForm("", id="tool-test-form")
            yield Button("Close", id="tool-test-close")
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#toggle-tree", ToggleTree).border_title = "MCP Servers"
        self.query_one("#tool-test-panel").border_title = "Tool Test Console"
        chat_log = self.query_one("#chat-log", ChatLog)
        chat_log.append("Building agent session for enabled servers...")
        await self.refresh_tools_and_tree()
        chat_log.append("Ready. Use arrow keys + Enter to toggle servers/tools, 't' to test a tool.")
        if self.chat_mode:
            self.query_one("#chat-input", Input).focus()

    async def refresh_tools_and_tree(self) -> None:
        try:
            await self.agent_session.rebuild()
        except ServerNotExecutableError as exc:
            self.query_one("#chat-log", ChatLog).append(f"ERROR: {exc}")
            return

        self.tools_by_server = {}
        self.tool_server_map = {}
        for tool in self.agent_session.tool_registry.all_tools:
            server_name = getattr(tool, "_mcp_server_name", None) or self._infer_server(tool.name)
            self.tools_by_server.setdefault(server_name, []).append(tool.name)
            self.tool_server_map[tool.name] = server_name

        tree = self.query_one(ToggleTree)
        server_enabled = {
            name: self.mcp_manager.is_enabled(name) for name in self.mcp_manager.all_server_names
        }
        tool_enabled = {
            tool.name: self.agent_session.tool_registry.is_enabled(tool.name)
            for tool in self.agent_session.tool_registry.all_tools
        }
        tree.rebuild_from_state(
            self.mcp_manager.all_server_names, server_enabled, self.tools_by_server, tool_enabled
        )

    def _infer_server(self, prefixed_tool_name: str) -> str:
        for server_name in self.mcp_manager.all_server_names:
            if prefixed_tool_name.startswith(f"{server_name}_"):
                return server_name
        return "unknown"

    async def action_toggle_node(self) -> None:
        tree = self.query_one(ToggleTree)
        node = tree.cursor_node
        if node is None or node.data is None:
            return
        data = node.data
        if isinstance(data, ServerNodeData):
            if self.mcp_manager.is_enabled(data.server_name):
                self.mcp_manager.disable_server(data.server_name)
            else:
                try:
                    self.mcp_manager.enable_server(data.server_name)
                except ServerNotExecutableError as exc:
                    self.query_one("#chat-log", ChatLog).append(f"ERROR: {exc}")
                    return
            await self.refresh_tools_and_tree()
        elif isinstance(data, ToolNodeData):
            registry = self.agent_session.tool_registry
            if registry.is_enabled(data.tool_name):
                registry.disable_tool(data.tool_name)
            else:
                registry.enable_tool(data.tool_name)
            await self.agent_session.rebuild()
            await self.refresh_tools_and_tree()

    def action_test_tool(self) -> None:
        tree = self.query_one(ToggleTree)
        node = tree.cursor_node
        if node is None or not isinstance(node.data, ToolNodeData):
            self.query_one("#chat-log", ChatLog).append("Select a tool (not a server) to test it.")
            return
        panel = self.query_one("#tool-test-panel")
        form = self.query_one(ToolTestForm)
        if panel.has_class("visible") and form.tool_name == node.data.tool_name:
            panel.remove_class("visible")
            return
        tool = next(
            (t for t in self.agent_session.tool_registry.all_tools if t.name == node.data.tool_name),
            None,
        )
        schema = tool.get_input_jsonschema() if tool is not None else {}
        form.set_tool(node.data.tool_name, schema)
        panel.add_class("visible")
        self.query_one("#tool-args-input", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "tool-run-button":
            self.run_tool()
        elif event.button.id == "tool-test-close":
            self.query_one("#tool-test-panel").remove_class("visible")

    def run_tool(self) -> None:
        form = self.query_one(ToolTestForm)
        try:
            args = form.parse_args()
        except json.JSONDecodeError as exc:
            form.set_result(f"Invalid JSON args: {exc}")
            return
        self.call_after_refresh(self._run_tool_async, form, args)

    async def _run_tool_async(self, form: ToolTestForm, args: dict) -> None:
        tool_name = form.tool_name
        tool = next(
            (t for t in self.agent_session.tool_registry.all_tools if t.name == tool_name),
            None,
        )
        if tool is None:
            form.set_result("Tool not found (rebuild may be needed).")
            return
        try:
            result = await tool.ainvoke(args)
            form.set_result(str(result)[:2000])
        except Exception as exc:  # noqa: BLE001 - surface any tool error to the user
            form.set_result(f"ERROR: {exc}")

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "chat-input":
            return
        prompt = event.value.strip()
        if not prompt:
            return
        event.input.value = ""
        chat_log = self.query_one("#chat-log", ChatLog)
        chat_log.append(f"> {prompt}")

        self.conversation.append(HumanMessage(content=prompt))
        graph = await self.agent_session.ensure_built()
        output = await graph.ainvoke({"messages": self.conversation})
        self.conversation = output["messages"]

        block, _ = format_step_block(prompt, self.conversation)
        for line in block.splitlines():
            if not line.startswith("PROMPT:"):
                chat_log.append(line)
