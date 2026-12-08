"""Verify the shared MCP content filter with both server result types."""
import json

from fastmcp.tools import ToolResult
from mcp.types import Annotations, CallToolResult, TextContent
import pytest

from almond_mcp.tool_response import adapt_tool_result, transform_response, without_duplicate_text


@pytest.mark.parametrize("result_type", (ToolResult, CallToolResult))
def test_only_matching_json_is_removed(result_type):
    body = '{"status":"error","count":1,"message":"Check the receipt"}'
    structured = json.loads(body)
    duplicate = '{ "count": 1.0, "message": "Check the receipt", "status": "error" }'
    distinct = [
        TextContent(type="text", text=duplicate.replace("1.0", "true")),
        TextContent(type="text", text=duplicate.replace("1.0", "1.00000000000000001")),
        TextContent(type="text", text='{"count":2,' + body[1:]),
        TextContent(type="text", text="Check Rhino before retrying."),
        TextContent(type="text", text=body, annotations=Annotations(audience=["user"])),
    ]
    blocks = [TextContent(type="text", text=duplicate), *distinct]

    result = result_type(content=blocks, structured_content=structured, is_error=True)

    filtered = without_duplicate_text(result)

    assert filtered.content == distinct
    assert filtered.structured_content == structured and filtered.is_error


def test_projection_leaves_distinct_json_and_opaque_result_text():
    text = TextContent(type="text", text='{"status":"success","count":true}')
    source = ToolResult(content=[text], structured_content={"status": "success", "count": 1})
    updated = transform_response(source, lambda body: {**body, "status": "executed"})
    assert without_duplicate_text(updated).content == [text]

    # A real user field called result is not a transport wrapper.
    opaque = ToolResult(content=[text], structured_content={"result": text.text})
    assert without_duplicate_text(opaque).content == [text]


@pytest.mark.parametrize("raw", ("Unreadable reply", "[]", "42"))
def test_bad_handler_result_is_structured_error(raw):
    result = adapt_tool_result(lambda: raw, False)()
    assert result.is_error and result.content == []
    assert result.structured_content["error_code"] == "invalid_tool_result"
    if raw == "Unreadable reply":
        assert result.structured_content["message"] == raw