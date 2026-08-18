"""TF Tree MCP tool for ros2-mcp."""

from typing import Any, Dict
from mcp.types import Tool
from ros2_mcp.mock.tf_tree import get_mock_tf_tree


tf_tree_tool = Tool(
    name="get_tf_tree",
    description="Get the current TF tree structure (mock mode returns map->odom->base_link)",
    inputSchema={
        "type": "object",
        "properties": {},
        "required": [],
    },
)


async def handle_get_tf_tree(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Handle get_tf_tree tool call."""
    tree = get_mock_tf_tree()
    return {
        "content": [
            {
                "type": "text",
                "text": tree.to_yaml(),
            }
        ]
    }
