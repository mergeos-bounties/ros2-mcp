"""Dedicated tests for ROS2 action list and send_goal tools."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from ros2_mcp.backend.mock import MockBackend
from ros2_mcp.cli import app
from ros2_mcp.config import set_mode


# ── Mock backend tests ──────────────────────────────────────────────────────


def test_mock_list_actions_returns_known_set() -> None:
    """Mock backend list_actions returns known action servers."""
    b = MockBackend()
    b.seed_demo()
    actions = b.list_actions()
    assert isinstance(actions, list)
    assert len(actions) >= 2
    names = [a["name"] for a in actions]
    assert "/navigate_to_pose" in names
    assert "/follow_path" in names
    assert "/turtle1/rotate_absolute" in names


def test_mock_list_actions_structure() -> None:
    """Each action entry has name, type, and server."""
    b = MockBackend()
    b.seed_demo()
    for a in b.list_actions():
        assert "name" in a
        assert "type" in a
        assert "server" in a
        assert a["name"].startswith("/")


def test_mock_send_goal_known_action_succeeds() -> None:
    """Sending a goal to a known action returns SUCCEEDED."""
    b = MockBackend()
    b.seed_demo()
    result = b.action_send_goal(
        "/navigate_to_pose",
        "nav2_msgs/action/NavigateToPose",
        {"x": 1.0, "y": 2.0},
    )
    assert result["ok"] is True
    assert result["action"] == "/navigate_to_pose"
    assert result["status"] == "SUCCEEDED"
    assert result["result"]["success"] is True


def test_mock_send_goal_updates_pose() -> None:
    """NavigateToPose goal updates the internal turtle pose."""
    b = MockBackend()
    b.seed_demo()
    before = b._pose.copy()
    b.action_send_goal(
        "/navigate_to_pose",
        "nav2_msgs/action/NavigateToPose",
        {"x": 9.9, "y": 9.9},
    )
    after = b._pose
    assert after["x"] == 9.9
    assert after["y"] == 9.9
    assert after["x"] != before["x"] or after["y"] != before["y"]


def test_mock_send_goal_unknown_action_fails() -> None:
    """Sending a goal to an unknown action returns an error."""
    b = MockBackend()
    b.seed_demo()
    result = b.action_send_goal(
        "/nonexistent",
        "custom_msgs/action/Mystery",
        {},
    )
    assert result["ok"] is False
    assert "unknown" in result.get("error", "").lower()
    assert "known" in result


def test_mock_send_goal_rotate_absolute() -> None:
    """RotateAbsolute action is accepted (mock, no side-effect)."""
    b = MockBackend()
    b.seed_demo()
    result = b.action_send_goal(
        "/turtle1/rotate_absolute",
        "turtlesim/action/RotateAbsolute",
        {"theta": 1.57},
    )
    assert result["ok"] is True
    assert result["status"] == "SUCCEEDED"


# ── Server tool tests ───────────────────────────────────────────────────────


def test_server_ros2_list_actions() -> None:
    """Server tool ros2_list_actions returns action list via JSON."""
    from ros2_mcp.server import ros2_list_actions, ros2_seed_demo

    set_mode("mock")
    json.loads(ros2_seed_demo())
    data = json.loads(ros2_list_actions())
    assert isinstance(data, list)
    assert len(data) >= 2
    assert any(a["name"] == "/navigate_to_pose" for a in data)


def test_server_ros2_action_send_goal_ok() -> None:
    """Server tool ros2_action_send_goal returns success for known action."""
    from ros2_mcp.server import ros2_action_send_goal, ros2_seed_demo

    set_mode("mock")
    json.loads(ros2_seed_demo())
    result = json.loads(
        ros2_action_send_goal(
            "/follow_path",
            "nav2_msgs/action/FollowPath",
            json.dumps({"path": [{"x": 0, "y": 0}, {"x": 1, "y": 1}]}),
        )
    )
    assert result["ok"] is True
    assert result["status"] == "SUCCEEDED"


def test_server_ros2_action_send_goal_bad_action() -> None:
    """Server tool ros2_action_send_goal fails for unknown action."""
    from ros2_mcp.server import ros2_action_send_goal, ros2_seed_demo

    set_mode("mock")
    json.loads(ros2_seed_demo())
    result = json.loads(
        ros2_action_send_goal(
            "/ghost_action",
            "foo/bar",
            json.dumps({}),
        )
    )
    assert result["ok"] is False


# ── CLI dispatch tests ──────────────────────────────────────────────────────


def test_cli_call_list_actions() -> None:
    """CLI 'call list_actions' returns JSON with action names."""
    result = CliRunner().invoke(app, ["call", "list_actions"])
    assert result.exit_code == 0
    assert "navigate_to_pose" in result.stdout


def test_cli_call_send_goal() -> None:
    """CLI 'call action_send_goal' returns success JSON."""
    result = CliRunner().invoke(
        app,
        [
            "call",
            "action_send_goal",
            "action=/navigate_to_pose",
            "action_type=nav2_msgs/action/NavigateToPose",
            'goal={"x":2.0,"y":3.0}',
        ],
    )
    assert result.exit_code == 0
    assert "SUCCEEDED" in result.stdout


# ── Doctor includes action count ────────────────────────────────────────────


def test_doctor_includes_action_count() -> None:
    """ros2_doctor reports action count in mock mode."""
    from ros2_mcp.server import ros2_doctor, ros2_seed_demo

    set_mode("mock")
    json.loads(ros2_seed_demo())
    doc = json.loads(ros2_doctor())
    assert doc["ok"] is True
    assert "graph_summary" in doc
    assert doc["graph_summary"]["actions"] >= 2
    assert "action_count" in doc
    assert doc["action_count"] >= 2
