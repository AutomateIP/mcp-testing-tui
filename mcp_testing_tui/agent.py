"""AgentSession: builds and rebuilds a LangGraph ReAct agent over enabled MCP tools."""

from __future__ import annotations

from langchain_anthropic import ChatAnthropic
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent

from mcp_testing_tui.mcp_manager import MCPManager
from mcp_testing_tui.tools import ToolRegistry

DEFAULT_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = (
    "You are a helpful assistant with access to tools exposed by one or more "
    "MCP (Model Context Protocol) servers. Use the available tools when they "
    "help answer the user's request accurately."
)


class AgentSession:
    """Holds enabled servers/tools, the model name, and the compiled agent graph."""

    def __init__(self, mcp_manager: MCPManager, model: str = DEFAULT_MODEL):
        self.mcp_manager = mcp_manager
        self.tool_registry = ToolRegistry()
        self.model = model
        self.graph: CompiledStateGraph | None = None

    async def rebuild(self) -> CompiledStateGraph:
        """Re-fetch tools for enabled servers, filter by enabled tools, rebuild the graph."""
        tools = await self.mcp_manager.get_tools()
        self.tool_registry.set_tools(tools)
        active_tools = self.tool_registry.filtered_tools()

        llm = ChatAnthropic(model=self.model)
        self.graph = create_react_agent(
            model=llm,
            tools=active_tools,
            prompt=SYSTEM_PROMPT,
        )
        return self.graph

    async def ensure_built(self) -> CompiledStateGraph:
        if self.graph is None:
            return await self.rebuild()
        return self.graph

    async def invoke(self, messages: list[dict]) -> dict:
        """Run the agent graph on a list of {"role": ..., "content": ...} messages."""
        graph = await self.ensure_built()
        return await graph.ainvoke({"messages": messages})
