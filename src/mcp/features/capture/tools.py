"""Register the native Rhino view manipulation tool."""
from almond_mcp.tool_declarations import public_tool

from fastmcp.tools import ToolResult
from pydantic import StrictFloat
from typing import Literal

from almond_mcp.features.capture import manipulation


def register(mcp, context):
    @public_tool(mcp, annotations={"readOnlyHint": False, "destructiveHint": False,
                                                  "idempotentHint": False})
    def manipulate_view(
        operation: Literal["rotate", "zoom"],
        mode: Literal["look", "orbit"] = None,
        yaw_deg: StrictFloat = None,
        pitch_deg: StrictFloat = None,
        factor: StrictFloat = None,
        expected_viewport_id: str = None,
        expected_model_path: str = None,
    ) -> ToolResult:
        return manipulation.execute(
            context._send_and_receive, operation, mode=mode, yaw_deg=yaw_deg,
            pitch_deg=pitch_deg, factor=factor, expected_viewport_id=expected_viewport_id,
            expected_model_path=expected_model_path,
        )

    return {"manipulate_view": manipulate_view}
