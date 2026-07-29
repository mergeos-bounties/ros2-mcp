"""
Tests for the TF tree MCP tool functions (tf_tools.py).

Covers all MCP tools: get_frames, lookup, check_path, resolve_chain,
compose_chain, add_frame, remove_frame, update_frame, visualize, export,
extend_robot, reset, stats, validate.
"""

from __future__ import annotations

import json

from ros2_mcp.tf_tree.tf_tools import (
    get_tf_tree,
    reset_tf_tree,
    tf_add_frame,
    tf_check_path,
    tf_compose_chain,
    tf_export,
    tf_extend_robot,
    tf_get_frames,
    tf_get_tree,
    tf_lookup_transform,
    tf_remove_frame,
    tf_reset,
    tf_resolve_chain,
    tf_stats,
    tf_update_frame,
    tf_validate,
    tf_visualize,
)


def _parse(json_str: str) -> dict:
    return json.loads(json_str)


# ---------------------------------------------------------------------------
# tf_get_tree
# ---------------------------------------------------------------------------


class TestGetTree:
    def test_get_tree_returns_structure(self) -> None:
        reset_tf_tree()
        result = _parse(tf_get_tree())
        assert result["ok"] is True
        assert "frames" in result
        assert "transforms" in result
        assert result["transform_count"] == 2

    def test_get_tree_after_add(self) -> None:
        reset_tf_tree()
        tf_add_frame("base_link", "laser", x=0.1, y=0.0, z=0.15)
        result = _parse(tf_get_tree())
        assert result["transform_count"] == 3


# ---------------------------------------------------------------------------
# tf_get_frames
# ---------------------------------------------------------------------------


class TestGetFrames:
    def test_get_frames_default(self) -> None:
        reset_tf_tree()
        result = _parse(tf_get_frames())
        assert result["ok"] is True
        assert set(result["frames"]) == {"map", "odom", "base_link"}
        assert result["count"] == 3

    def test_get_frames_empty(self) -> None:
        reset_tf_tree()
        get_tf_tree().clear()
        result = _parse(tf_get_frames())
        assert result["frames"] == []
        assert result["count"] == 0


# ---------------------------------------------------------------------------
# tf_lookup_transform
# ---------------------------------------------------------------------------


class TestLookupTransform:
    def test_lookup_existing(self) -> None:
        reset_tf_tree()
        result = _parse(tf_lookup_transform("map", "odom"))
        assert result["ok"] is True
        assert result["parent_frame"] == "map"
        assert result["child_frame"] == "odom"

    def test_lookup_nonexistent(self) -> None:
        reset_tf_tree()
        result = _parse(tf_lookup_transform("map", "base_link"))
        assert result["ok"] is False  # No direct edge map→base_link
        assert "error" in result


# ---------------------------------------------------------------------------
# tf_check_path
# ---------------------------------------------------------------------------


class TestCheckPath:
    def test_check_path_reachable(self) -> None:
        reset_tf_tree()
        result = _parse(tf_check_path("map", "base_link"))
        assert result["ok"] is True
        assert result["reachable"] is True

    def test_check_path_unreachable(self) -> None:
        reset_tf_tree()
        result = _parse(tf_check_path("base_link", "map"))
        assert result["ok"] is True
        assert result["reachable"] is False


# ---------------------------------------------------------------------------
# tf_resolve_chain
# ---------------------------------------------------------------------------


class TestResolveChain:
    def test_resolve_chain_exists(self) -> None:
        reset_tf_tree()
        result = _parse(tf_resolve_chain("map", "base_link"))
        assert result["ok"] is True
        assert result["chain_length"] == 2

    def test_resolve_chain_not_found(self) -> None:
        reset_tf_tree()
        result = _parse(tf_resolve_chain("base_link", "map"))
        assert result["ok"] is False


# ---------------------------------------------------------------------------
# tf_compose_chain
# ---------------------------------------------------------------------------


class TestComposeChain:
    def test_compose_chain(self) -> None:
        reset_tf_tree()
        result = _parse(tf_compose_chain("map", "base_link"))
        assert result["ok"] is True
        t = result["composed_transform"]["translation"]
        assert t["x"] == 1.0
        assert t["y"] == 0.5

    def test_compose_chain_not_found(self) -> None:
        reset_tf_tree()
        result = _parse(tf_compose_chain("base_link", "map"))
        assert result["ok"] is False


# ---------------------------------------------------------------------------
# tf_add_frame / tf_remove_frame
# ---------------------------------------------------------------------------


class TestAddRemoveFrame:
    def test_add_frame_success(self) -> None:
        reset_tf_tree()
        result = _parse(tf_add_frame("base_link", "gripper", x=0.2, y=0.0, z=0.1))
        assert result["ok"] is True
        assert result["parent_frame"] == "base_link"
        assert result["child_frame"] == "gripper"

    def test_add_frame_duplicate(self) -> None:
        reset_tf_tree()
        _parse(tf_add_frame("base_link", "gripper"))
        result = _parse(tf_add_frame("base_link", "gripper", x=5.0))
        assert result["ok"] is True  # overwrite is ok

    def test_add_frame_cycle(self) -> None:
        reset_tf_tree()
        result = _parse(tf_add_frame("base_link", "map"))
        assert result["ok"] is False
        assert "cycle" in result["error"]

    def test_remove_frame_existing(self) -> None:
        reset_tf_tree()
        _parse(tf_add_frame("base_link", "temp"))
        result = _parse(tf_remove_frame("base_link", "temp"))
        assert result["ok"] is True
        assert result["removed"] is True

    def test_remove_frame_nonexistent(self) -> None:
        reset_tf_tree()
        result = _parse(tf_remove_frame("x", "y"))
        assert result["ok"] is False


# ---------------------------------------------------------------------------
# tf_update_frame
# ---------------------------------------------------------------------------


class TestUpdateFrame:
    def test_update_translation(self) -> None:
        reset_tf_tree()
        result = _parse(tf_update_frame("odom", "base_link", x=10.0))
        assert result["ok"] is True
        # Verify the update
        lookup = _parse(tf_lookup_transform("odom", "base_link"))
        assert lookup["transform"]["translation"]["x"] == 10.0

    def test_update_rotation(self) -> None:
        reset_tf_tree()
        result = _parse(tf_update_frame("odom", "base_link", qz=0.707, qw=0.707))
        assert result["ok"] is True

    def test_update_nonexistent(self) -> None:
        reset_tf_tree()
        result = _parse(tf_update_frame("x", "y", x=1.0))
        assert result["ok"] is False


# ---------------------------------------------------------------------------
# tf_visualize
# ---------------------------------------------------------------------------


class TestVisualize:
    def test_visualize(self) -> None:
        reset_tf_tree()
        result = _parse(tf_visualize())
        assert result["ok"] is True
        assert "map" in result["visualization"]
        assert "odom" in result["visualization"]
        assert "base_link" in result["visualization"]


# ---------------------------------------------------------------------------
# tf_export
# ---------------------------------------------------------------------------


class TestExport:
    def test_export_json(self) -> None:
        reset_tf_tree()
        result = _parse(tf_export("json"))
        assert result["ok"] is True
        assert result["format"] == "json"
        assert result["transform_count"] == 2

    def test_export_json_default(self) -> None:
        reset_tf_tree()
        result = _parse(tf_export())
        assert result["format"] == "json"

    def test_export_yaml(self) -> None:
        reset_tf_tree()
        result = _parse(tf_export("yaml"))
        assert result["ok"] is True
        assert result["format"] == "yaml"
        assert "map" in result["content"]


# ---------------------------------------------------------------------------
# tf_extend_robot
# ---------------------------------------------------------------------------


class TestExtendRobot:
    def test_extend_adds_frames(self) -> None:
        reset_tf_tree()
        result = _parse(tf_extend_robot())
        assert result["ok"] is True
        assert result["transform_count"] == 6  # 2 default + 4 extension
        assert "laser_link" in result["frames"]


# ---------------------------------------------------------------------------
# tf_reset
# ---------------------------------------------------------------------------


class TestReset:
    def test_reset_clears_custom(self) -> None:
        reset_tf_tree()
        tf_add_frame("base_link", "custom_frame")
        result = _parse(tf_reset())
        assert result["ok"] is True
        # After reset, only default frames
        tree = _parse(tf_get_frames())
        assert tree["count"] == 3


# ---------------------------------------------------------------------------
# tf_stats
# ---------------------------------------------------------------------------


class TestStats:
    def test_stats_default(self) -> None:
        reset_tf_tree()
        result = _parse(tf_stats())
        assert result["frame_count"] == 3
        assert result["transform_count"] == 2

    def test_stats_after_extend(self) -> None:
        reset_tf_tree()
        tf_extend_robot()
        result = _parse(tf_stats())
        assert result["frame_count"] == 7
        assert result["transform_count"] == 6


# ---------------------------------------------------------------------------
# tf_validate
# ---------------------------------------------------------------------------


class TestValidate:
    def test_validate_valid(self) -> None:
        reset_tf_tree()
        result = _parse(tf_validate())
        assert result["ok"] is True
        assert result["valid"] is True
        assert result["issues"] == []

    def test_validate_stats_included(self) -> None:
        reset_tf_tree()
        result = _parse(tf_validate())
        assert "stats" in result
        assert result["stats"]["frame_count"] == 3
