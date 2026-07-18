"""Regression tests for ToolTestForm: no markup-corruption on raw tool output, schema rendering."""

import json

import pytest
from rich.console import Console
from textual.app import App, ComposeResult
from textual.widgets import Static

from mcp_testing_tui.tui.widgets import ToolTestForm

JSON_RESULT = json.dumps({"status": "ok", "items": [1, 2, 3], "nested": {"a": [True, False]}})


class ToolTestFormHarness(App):
    def compose(self) -> ComposeResult:
        yield ToolTestForm("demo_tool", id="form")


def _rendered_text(widget: Static) -> str:
    """Render the widget's content through Rich exactly as the compositor would,
    i.e. post markup-parsing - proves bracket/brace text isn't consumed as style tags."""
    console = Console(width=200)
    with console.capture() as capture:
        console.print(widget.render())
    return capture.get().rstrip("\n")


@pytest.mark.asyncio
async def test_set_result_renders_raw_json_without_markup_corruption():
    app = ToolTestFormHarness()
    async with app.run_test() as pilot:
        form = app.query_one("#form", ToolTestForm)
        form.set_result(JSON_RESULT)
        await pilot.pause()

        output = form.query_one("#tool-result-output", Static)
        # Painted output must match the raw JSON exactly - if markup parsing
        # were active, the [...] array brackets would be swallowed as style tags.
        assert _rendered_text(output) == JSON_RESULT


@pytest.mark.asyncio
async def test_set_result_with_bracket_heavy_text_matches_exactly():
    tricky = "[bold red]this looks like markup[/bold red] but is [not] actually {markup: true}"
    app = ToolTestFormHarness()
    async with app.run_test() as pilot:
        form = app.query_one("#form", ToolTestForm)
        form.set_result(tricky)
        await pilot.pause()

        output = form.query_one("#tool-result-output", Static)
        assert _rendered_text(output) == tricky


@pytest.mark.asyncio
async def test_set_tool_renders_schema_as_json():
    schema = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    }
    app = ToolTestFormHarness()
    async with app.run_test() as pilot:
        form = app.query_one("#form", ToolTestForm)
        form.set_tool("search_tool", schema)
        await pilot.pause()

        schema_widget = form.query_one("#tool-schema-output", Static)
        rendered_code = schema_widget.content.code
        assert json.loads(rendered_code) == schema


@pytest.mark.asyncio
async def test_set_tool_with_no_schema_renders_empty_object():
    app = ToolTestFormHarness()
    async with app.run_test() as pilot:
        form = app.query_one("#form", ToolTestForm)
        form.set_tool("no_schema_tool", None)
        await pilot.pause()

        schema_widget = form.query_one("#tool-schema-output", Static)
        assert schema_widget.content.code.strip() == "{}"
