"""Tests for configurable TF tree in mock backend."""

import json

from typer.testing import CliRunner

from ros2_mcp.backend.mock import MockBackend
from ros2_mcp.cli import app
from ros2_mcp.config import set_mode


def test_default_tf_tree_returns_map_to_odom_to_base_link() -> None:
    """Default tree must have map→odom→base_link."""
    b = MockBackend()
    b.seed_demo()
    tree = b.tf_tree()

    assert tree["ok"] is True
    assert tree["root"] == "map"
    assert len(tree["frames"]) == 4

    # Check core chain: map→odom→base_link
    frames_by_child = {f["child"]: f for f in tree["frames"]}
    assert "odom" in frames_by_child
    assert frames_by_child["odom"]["parent"] == "map"
    assert "base_link" in frames_by_child
    assert frames_by_child["base_link"]["parent"] == "odom"

    # Check sensors are attached to base_link
    assert "laser_link" in frames_by_child
    assert frames_by_child["laser_link"]["parent"] == "base_link"
    assert "imu_link" in frames_by_child
    assert frames_by_child["imu_link"]["parent"] == "base_link"


def test_add_single_frame() -> None:
    """Adding a frame to the tree works."""
    b = MockBackend()
    b.seed_demo()

    result = b.add_tf_frame("base_link", "camera_link", [0.2, 0.0, 0.3], [0, 0, 0])
    assert result["ok"] is True
    assert result["parent"] == "base_link"
    assert result["child"] == "camera_link"
    assert result["frame_count"] == 5

    tree = b.tf_tree()
    frames_by_child = {f["child"]: f for f in tree["frames"]}
    assert "camera_link" in frames_by_child
    assert frames_by_child["camera_link"]["xyz"] == [0.2, 0.0, 0.3]


def test_add_duplicate_frame_fails() -> None:
    """Adding a frame with an existing child name returns error."""
    b = MockBackend()
    b.seed_demo()

    result = b.add_tf_frame("map", "odom")
    assert result["ok"] is False
    assert "already exists" in result["error"]


def test_remove_frame_cascading() -> None:
    """Removing a frame cascades to descendants."""
    b = MockBackend()
    b.seed_demo()

    # base_link has children: laser_link, imu_link
    result = b.remove_tf_frame("base_link")
    assert result["ok"] is True
    assert "base_link" in result["removed"]
    assert "laser_link" in result["removed"]
    assert "imu_link" in result["removed"]
    assert result["frame_count"] == 1  # only map→odom remains

    tree = b.tf_tree()
    frames_by_child = {f["child"]: f for f in tree["frames"]}
    assert "base_link" not in frames_by_child
    assert "laser_link" not in frames_by_child
    assert "imu_link" not in frames_by_child


def test_remove_nonexistent_frame_fails() -> None:
    """Removing a nonexistent frame returns error."""
    b = MockBackend()
    b.seed_demo()

    result = b.remove_tf_frame("nonexistent")
    assert result["ok"] is False
    assert "not found" in result["error"]


def test_reset_restores_defaults() -> None:
    """Reset returns to default frames after modifications."""
    b = MockBackend()
    b.seed_demo()

    # Modify
    b.add_tf_frame("base_link", "custom_sensor")
    b.remove_tf_frame("laser_link")

    # Reset
    result = b.reset_tf_frames()
    assert result["ok"] is True
    assert result["frame_count"] == 4
    assert "odom" in result["frames"]
    assert "base_link" in result["frames"]
    assert "laser_link" in result["frames"]
    assert "imu_link" in result["frames"]

    # Verify tree is back to default
    tree = b.tf_tree()
    assert len(tree["frames"]) == 4


def test_set_frames_replaces_all() -> None:
    """set_tf_frames replaces the entire tree."""
    b = MockBackend()
    b.seed_demo()

    custom_frames = [
        {"parent": "world", "child": "map", "xyz": [0, 0, 0], "rpy": [0, 0, 0]},
        {"parent": "map", "child": "odom"},
        {"parent": "odom", "child": "base_link"},
    ]
    result = b.set_tf_frames(custom_frames)
    assert result["ok"] is True
    assert result["frame_count"] == 3

    tree = b.tf_tree()
    assert tree["root"] == "world"
    assert len(tree["frames"]) == 3
    frames_by_child = {f["child"]: f for f in tree["frames"]}
    assert frames_by_child["map"]["parent"] == "world"
    assert frames_by_child["map"]["xyz"] == [0, 0, 0]


def test_set_frames_defaults_xyz_rpy() -> None:
    """Missing xyz/rpy in set_tf_frames defaults to [0,0,0]."""
    b = MockBackend()
    b.seed_demo()

    result = b.set_tf_frames([
        {"parent": "map", "child": "odom"},
        {"parent": "odom", "child": "base_link"},
    ])
    assert result["ok"] is True
    tree = b.tf_tree()
    for f in tree["frames"]:
        assert f["xyz"] == [0.0, 0.0, 0.0]
        assert f["rpy"] == [0.0, 0.0, 0.0]


def test_empty_tree_handled() -> None:
    """An empty frame list is handled gracefully."""
    b = MockBackend()
    b.seed_demo()

    result = b.set_tf_frames([])
    assert result["ok"] is True
    assert result["frame_count"] == 0

    tree = b.tf_tree()
    assert tree["ok"] is True
    assert tree["root"] == "map"
    assert tree["frames"] == []


def test_mcp_tool_add_frame_returns_json() -> None:
    """ros2_tf_add_frame MCP tool returns valid JSON."""
    from ros2_mcp.server import ros2_tf_add_frame

    set_mode("mock")
    resp = json.loads(ros2_tf_add_frame(
        parent="base_link",
        child="test_sensor",
        xyz_json="[1, 2, 3]",
        rpy_json="[0, 0, 0]",
    ))
    assert resp["ok"] is True
    assert resp["child"] == "test_sensor"
    assert resp["frame_count"] == 5


def test_mcp_tool_remove_frame_returns_json() -> None:
    """ros2_tf_remove_frame MCP tool returns valid JSON."""
    from ros2_mcp.server import ros2_tf_remove_frame

    set_mode("mock")
    resp = json.loads(ros2_tf_remove_frame(child="laser_link"))
    assert resp["ok"] is True
    assert "laser_link" in resp["removed"]


def test_mcp_tool_reset_frames_returns_json() -> None:
    """ros2_tf_reset_frames MCP tool returns valid JSON."""
    from ros2_mcp.server import ros2_tf_reset_frames

    set_mode("mock")
    resp = json.loads(ros2_tf_reset_frames())
    assert resp["ok"] is True
    assert resp["frame_count"] == 4


def test_mcp_tool_set_frames_returns_json() -> None:
    """ros2_tf_set_frames MCP tool returns valid JSON."""
    from ros2_mcp.server import ros2_tf_set_frames

    set_mode("mock")
    resp = json.loads(ros2_tf_set_frames(
        frames_json='[{"parent":"map","child":"odom"},{"parent":"odom","child":"base"}]'
    ))
    assert resp["ok"] is True
    assert resp["frame_count"] == 2


def test_mcp_tool_set_frames_invalid_json() -> None:
    """ros2_tf_set_frames returns error on invalid JSON."""
    from ros2_mcp.server import ros2_tf_set_frames

    set_mode("mock")
    resp = json.loads(ros2_tf_set_frames(frames_json="not json"))
    assert resp["ok"] is False
    assert "invalid JSON" in resp["error"]


def test_mcp_tool_add_frame_invalid_json() -> None:
    """ros2_tf_add_frame returns error on invalid JSON."""
    from ros2_mcp.server import ros2_tf_add_frame

    set_mode("mock")
    resp = json.loads(ros2_tf_add_frame(parent="base", child="test", xyz_json="bad"))
    assert resp["ok"] is False
    assert "invalid JSON" in resp["error"]


def test_cli_add_frame_dispatch() -> None:
    """CLI add_frame command works via key=value pairs."""
    set_mode("mock")
    result = CliRunner().invoke(app, [
        "call", "add_tf_frame",
        "parent=base_link",
        "child=cli_sensor",
        'xyz=[0.1, 0.2, 0.3]',
        'rpy=[0, 0, 1.57]',
    ])
    assert result.exit_code == 0
    assert "cli_sensor" in result.stdout


def test_cli_reset_frames_dispatch() -> None:
    """CLI reset_frames command works."""
    set_mode("mock")
    result = CliRunner().invoke(app, ["call", "reset_tf_frames"])
    assert result.exit_code == 0
    assert "frame_count" in result.stdout
