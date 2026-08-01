import json

from ros2_mcp.config import set_mode
from ros2_mcp.server import (
    ros2_action_send_goal,
    ros2_bag_info,
    ros2_doctor,
    ros2_graph_summary,
    ros2_list_actions,
    ros2_list_nodes,
    ros2_list_params,
    ros2_list_topics,
    ros2_mode,
    ros2_seed_demo,
    ros2_topic_echo,
    ros2_topic_hz,
    ros2_topic_pub,
)


def test_tools_mock_flow():
    set_mode("mock")
    assert "mock" in ros2_mode(None)
    assert json.loads(ros2_seed_demo())["ok"] is True
    doc = json.loads(ros2_doctor())
    assert doc["ok"] is True
    topics = json.loads(ros2_list_topics())
    assert isinstance(topics, list) and len(topics) >= 3
    nodes = json.loads(ros2_list_nodes())
    assert "/turtlesim" in nodes
    params = json.loads(ros2_list_params(None))
    assert any(p["full_name"] == "/turtlesim:background_r" for p in params)
    pub = json.loads(
        ros2_topic_pub(
            "/turtle1/cmd_vel",
            "geometry_msgs/msg/Twist",
            json.dumps({"linear": {"x": 0.2}, "angular": {"z": 0.1}}),
            2,
        )
    )
    assert pub["ok"] is True
    echo = json.loads(ros2_topic_echo("/turtle1/pose", 1))
    assert isinstance(echo, list)
    hz = json.loads(ros2_topic_hz("/scan"))
    assert hz["ok"] is True
    assert hz["mode"] == "mock"
    assert hz["topic_count"] == 1
    assert hz["topics"][0]["topic"] == "/scan"
    assert hz["topics"][0]["average_rate_hz"] == 10.012
    graph = json.loads(ros2_graph_summary())
    assert graph["mode"] == "mock"
    assert "ros2_mcp_version" in graph
    # Actions appear in graph summary
    assert "actions" in graph
    assert "/navigate_to_pose" in graph["actions"]
    bag = json.loads(ros2_bag_info())
    assert bag["ok"] is True
    assert bag["mode"] == "mock"
    assert any(t["name"] == "/scan" for t in bag["topics"])


def test_list_actions_server_tool():
    """ros2_list_actions returns known mock action servers."""
    set_mode("mock")
    json.loads(ros2_seed_demo())
    actions = json.loads(ros2_list_actions())
    assert isinstance(actions, list)
    assert len(actions) >= 2
    names = [a["name"] for a in actions]
    assert "/navigate_to_pose" in names
    assert "/turtle1/rotate_absolute" in names
    # Check structure
    nav = next(a for a in actions if a["name"] == "/navigate_to_pose")
    assert nav["type"] == "nav2_msgs/action/NavigateToPose"
    assert "server" in nav


def test_action_send_goal_server_tool_known():
    """ros2_action_send_goal succeeds for a known action."""
    set_mode("mock")
    json.loads(ros2_seed_demo())
    result = json.loads(
        ros2_action_send_goal(
            "/navigate_to_pose",
            "nav2_msgs/action/NavigateToPose",
            json.dumps({"x": 3.0, "y": 4.0, "theta": 0.5}),
        )
    )
    assert result["ok"] is True
    assert result["action"] == "/navigate_to_pose"
    assert result["type"] == "nav2_msgs/action/NavigateToPose"
    assert result["status"] == "SUCCEEDED"
    assert result["result"]["success"] is True


def test_action_send_goal_server_tool_unknown():
    """ros2_action_send_goal fails for an unknown action."""
    set_mode("mock")
    json.loads(ros2_seed_demo())
    result = json.loads(
        ros2_action_send_goal(
            "/nonexistent_action",
            "custom_msgs/action/DoThing",
            json.dumps({}),
        )
    )
    assert result["ok"] is False
    assert "unknown" in result.get("error", "").lower()
    assert "known" in result


def test_action_send_goal_invalid_json():
    """ros2_action_send_goal handles invalid JSON gracefully."""
    set_mode("mock")
    json.loads(ros2_seed_demo())
    result = json.loads(
        ros2_action_send_goal(
            "/navigate_to_pose",
            "nav2_msgs/action/NavigateToPose",
            "not-valid-json{{{",
        )
    )
    assert result["ok"] is False
    assert "JSON" in result.get("error", "")
