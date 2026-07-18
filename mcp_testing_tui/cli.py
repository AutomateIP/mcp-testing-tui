"""argparse entrypoint: --chat / --prompt-file / --model / --config / --strict."""

from __future__ import annotations

import argparse
import asyncio
import sys

from mcp_testing_tui.agent import DEFAULT_MODEL, AgentSession
from mcp_testing_tui.config import load_config
from mcp_testing_tui.mcp_manager import MCPManager

EPILOG = """
Example --model values:
  claude-opus-4-8
  claude-sonnet-5
  claude-haiku-4-5-20251001
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-testing-tui",
        description="LangGraph ReAct agent + Textual TUI for testing MCP server tools.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--chat", action="store_true", help="Launch the TUI in chat mode.")
    parser.add_argument(
        "--prompt-file",
        metavar="PATH",
        help="Run prompts from a file in batch mode (prompts separated by lines of '---'); no TUI.",
    )
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Anthropic model name (default: {DEFAULT_MODEL}).")
    parser.add_argument(
        "--config", default="mcp_servers.json", metavar="PATH", help="Path to MCP servers JSON config."
    )
    parser.add_argument(
        "--fresh-per-prompt",
        action="store_true",
        help="Reset conversation state between prompts in --prompt-file mode.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="With --prompt-file, exit code 1 if any tool call errored during the run.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    servers = load_config(args.config)
    mcp_manager = MCPManager(servers)
    agent_session = AgentSession(mcp_manager, model=args.model)

    if args.prompt_file:
        from mcp_testing_tui.runner import run_prompt_file

        results = asyncio.run(
            run_prompt_file(agent_session, args.prompt_file, fresh_per_prompt=args.fresh_per_prompt)
        )
        if args.strict and any(r.had_error for r in results):
            sys.exit(1)
        sys.exit(0)

    from mcp_testing_tui.tui.app import TestingApp

    app = TestingApp(mcp_manager, agent_session, chat_mode=args.chat)
    app.run()


if __name__ == "__main__":
    main()
