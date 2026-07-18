"""Batch execution of --prompt-file scripts, plus shared structured step-logging.

Also used by the TUI's test console for consistent output formatting when
manually invoking a single tool or replaying a scripted prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from mcp_testing_tui.agent import AgentSession

TRUNCATE_LEN = 500


@dataclass
class StepResult:
    prompt: str
    tool_calls: list[str]
    final_answer: str
    had_error: bool


def _truncate(text: str, limit: int = TRUNCATE_LEN) -> str:
    text = str(text)
    return text if len(text) <= limit else text[:limit] + "...(truncated)"


def format_step_block(prompt: str, messages: list) -> tuple[str, bool]:
    """Render the PROMPT/TOOL_CALL/FINAL block for one agent turn.

    Returns (formatted_text, had_error).
    """
    lines = [f"PROMPT: {prompt}"]
    had_error = False
    final_answer = ""

    tool_call_index: dict[str, dict] = {}
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls or []:
                tool_call_index[call["id"]] = {"name": call["name"], "args": call["args"]}
        elif isinstance(message, ToolMessage):
            call_info = tool_call_index.get(message.tool_call_id, {"name": "unknown", "args": {}})
            is_error = getattr(message, "status", None) == "error"
            had_error = had_error or is_error
            result_str = _truncate(message.content)
            prefix = "ERROR" if is_error else "OK"
            lines.append(
                f"TOOL_CALL: {call_info['name']}({call_info['args']}) -> [{prefix}] {result_str}"
            )
        elif isinstance(message, AIMessage) and not message.tool_calls:
            final_answer = message.content

    if messages and isinstance(messages[-1], AIMessage):
        final_answer = messages[-1].content

    lines.append(f"FINAL: {final_answer}")
    return "\n".join(lines), had_error


def parse_prompt_file(path: str | Path) -> list[str]:
    """Split a prompt file into prompts, separated by lines containing only '---'."""
    text = Path(path).read_text(encoding="utf-8")
    blocks = []
    current: list[str] = []
    for line in text.splitlines():
        if line.strip() == "---":
            if current:
                blocks.append("\n".join(current).strip())
                current = []
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip())
    return [b for b in blocks if b]


async def run_prompt_file(
    session: AgentSession,
    prompt_file: str | Path,
    fresh_per_prompt: bool = False,
) -> list[StepResult]:
    """Run each prompt in the file sequentially, printing structured output blocks."""
    prompts = parse_prompt_file(prompt_file)
    results: list[StepResult] = []
    conversation: list = []

    for prompt in prompts:
        if fresh_per_prompt:
            conversation = []
        conversation.append(HumanMessage(content=prompt))

        graph = await session.ensure_built()
        output = await graph.ainvoke({"messages": conversation})
        new_messages = output["messages"]
        conversation = new_messages

        block, had_error = format_step_block(prompt, new_messages)
        print(block)
        print()

        final_answer = new_messages[-1].content if new_messages else ""
        tool_calls = [
            line for line in block.splitlines() if line.startswith("TOOL_CALL:")
        ]
        results.append(
            StepResult(
                prompt=prompt,
                tool_calls=tool_calls,
                final_answer=final_answer,
                had_error=had_error,
            )
        )

    return results
