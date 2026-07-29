"""
Comprehensive unit test suite for MockTFTree.

Covers:
  - Default tree construction and validation
  - CRUD operations (add, lookup, remove, update)
  - Path resolution and chain computation
  - Transform composition (quaternion multiplication)
  - ASCII visualization
  - Batch operations and tree merging
  - JSON/YAML export and deserialisation
  - Cycle detection and validation
  - Edge cases and error handling
  - Statistics and metadata
"""

from __future__ import annotations

import json
import math
import time
from typing import Any, Dict, List

import pytest

from ros2_mcp.tf_tree.mock_tf_tree import MockTFTree, TFTransform, Transform


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def almost_equal(a: float, b: float, tol: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


# ---------------------------------------------------------------------------
# Transform dataclass
# ---------------------------------------------------------------------------


class TestTransform:
    """Tests for the Transform dataclass."""

    def test_identity(self) -> None:
        t = Transform.identity()
        assert t.translation == (0.0, 0.0, 0.0)
        assert t.rotation == (0.0, 0.0, 0.0, 1.0)

    def test_to_dict(self) -> None:
        t = Transform((1.0, 2.0, 3.0), (0.0, 0.0, 0.5, 0.866))
        d = t.to_dict()
        assert d["translation"] == {"x": 1.0, "y": 2.0, "z": 3.0}
        assert d["rotation"]["w"] == 0.866
        assert almost_equal(d["rotation"]["z"], 0.5)

    def test_from_dict(self) -> None:
        data = {
            "translation": {"x": 3.0, "y": -1.0, "z": 0.5},
            "rotation": {"x": 0.0, "y": 0.0, "z": 0.707, "w": 0.707},
        }
        t = Transform.from_dict(data)
        assert t.translation == (3.0, -1.0, 0.5)
        assert t.rotation[2] == 0.707
        assert t.rotation[3] == 0.707

    def test_from_dict_defaults(self) -> None:
        t = Transform.from_dict({})
        assert t.translation == (0.0, 0.0, 0.0)
        assert t.rotation == (0.0, 0.0, 0.0, 1.0)

    def test_repr(self) -> None:
        t = Transform((1.5, 2.0, 3.0))
        r = repr(t)
        assert "1.500" in r
        assert "2.000" in r


# ---------------------------------------------------------------------------
# TFTransform dataclass
# ---------------------------------------------------------------------------


class TestTFTransform:
    """Tests for the TFTransform dataclass."""

    def test_to_dict(self) -> None:
        tf = TFTransform(
            parent_frame="map",
            child_frame="odom",
            transform=Transform((1.0, 0.0, 0.0)),
            timestamp=1000000.0,
        )
        d = tf.to_dict()
        assert d["parent_frame"] == "map"
        assert d["child_frame"] == "odom"
        assert d["timestamp"] == 1000000.0
        assert d["transform"]["translation"]["x"] == 1.0

    def test_default_timestamp(self) -> None:
        before = time.time()
        tf = TFTransform(parent_frame="a", child_frame="b")
        assert tf.timestamp >= before


# ---------------------------------------------------------------------------
# Default tree construction
# ---------------------------------------------------------------------------


class TestDefaultTree:
    """Tests for default tree setup and validation."""

    def test_default_tree_structure(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=True)
        frames = tf.get_frames()
        assert "map" in frames
        assert "odom" in frames
        assert "base_link" in frames
        assert len(frames) == 3

    def test_default_tree_transforms(self) -> None:
        tf = MockTFTree()
        # map → odom is identity
        t1 = tf.lookup_transform("map", "odom")
        assert t1 is not None
        assert t1.translation == (0.0, 0.0, 0.0)
        # odom → base_link has translation
        t2 = tf.lookup_transform("odom", "base_link")
        assert t2 is not None
        assert t2.translation == (1.0, 0.5, 0.0)

    def test_empty_tree_no_autoconnect(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        assert tf.get_frames() == []
        assert tf.lookup_transform("map", "odom") is None
        assert tf.get_all_transforms() == []

    def test_roots_and_leaves_default(self) -> None:
        tf = MockTFTree()
        assert tf.get_roots() == ["map"]
        assert tf.get_leaves() == ["base_link"]

    def test_max_depth_default(self) -> None:
        tf = MockTFTree()
        assert tf.get_max_depth() == 2  # map(0) → odom(1) → base_link(2)

    def test_get_depth(self) -> None:
        tf = MockTFTree()
        assert tf.get_depth("map") == 0
        assert tf.get_depth("odom") == 1
        assert tf.get_depth("base_link") == 2
        assert tf.get_depth("nonexistent") == -1


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------


class TestPathResolution:
    """Tests for BFS path finding and chain resolution."""

    def test_has_path_forward(self) -> None:
        tf = MockTFTree()
        assert tf.has_path("map", "odom") is True
        assert tf.has_path("map", "base_link") is True
        assert tf.has_path("odom", "base_link") is True

    def test_has_path_reverse(self) -> None:
        tf = MockTFTree()
        assert tf.has_path("base_link", "map") is False
        assert tf.has_path("base_link", "odom") is False

    def test_has_path_nonexistent(self) -> None:
        tf = MockTFTree()
        assert tf.has_path("map", "nonexistent") is False
        assert tf.has_path("nonexistent", "map") is False
        assert tf.has_path("nonexistent", "nonexistent") is False

    def test_has_path_self(self) -> None:
        tf = MockTFTree()
        assert tf.has_path("map", "map") is True

    def test_resolve_chain_simple(self) -> None:
        tf = MockTFTree()
        chain = tf.resolve_chain("map", "base_link")
        assert chain is not None
        assert len(chain) == 2
        assert chain[0].parent_frame == "map"
        assert chain[0].child_frame == "odom"
        assert chain[1].parent_frame == "odom"
        assert chain[1].child_frame == "base_link"

    def test_resolve_chain_direct(self) -> None:
        tf = MockTFTree()
        chain = tf.resolve_chain("map", "odom")
        assert chain is not None
        assert len(chain) == 1

    def test_resolve_chain_nonexistent(self) -> None:
        tf = MockTFTree()
        assert tf.resolve_chain("map", "nonexistent") is None
        assert tf.resolve_chain("base_link", "map") is None

    def test_resolve_chain_multi_branch(self) -> None:
        tf = MockTFTree()
        tf.add_transform("base_link", "laser", Transform((0.1, 0.0, 0.15)))
        tf.add_transform("base_link", "imu", Transform((0.0, 0.0, 0.05)))
        tf.add_transform("laser", "laser_filter", Transform((0.0, 0.0, 0.0)))

        chain = tf.resolve_chain("map", "laser_filter")
        assert chain is not None
        assert len(chain) == 4  # map→odom, odom→base_link, base_link→laser, laser→laser_filter
        frames = [c.child_frame for c in chain]
        assert frames == ["odom", "base_link", "laser", "laser_filter"]


# ---------------------------------------------------------------------------
# Transform composition
# ---------------------------------------------------------------------------


class TestComposition:
    """Tests for quaternion-based transform composition."""

    def test_compose_identity_chain(self) -> None:
        tf = MockTFTree()
        composed = tf.compose_chain("map", "odom")
        assert composed is not None
        # map→odom is identity
        assert composed.translation == (0.0, 0.0, 0.0)
        assert composed.rotation == (0.0, 0.0, 0.0, 1.0)

    def test_compose_two_translations(self) -> None:
        tf = MockTFTree()
        composed = tf.compose_chain("map", "base_link")
        assert composed is not None
        # odom→base_link is (1.0, 0.5, 0.0), map→odom is (0,0,0)
        assert composed.translation == (1.0, 0.5, 0.0)

    def test_compose_nonexistent(self) -> None:
        tf = MockTFTree()
        assert tf.compose_chain("base_link", "map") is None

    def test_compose_with_custom_transforms(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform((1.0, 0.0, 0.0)))
        tf.add_transform("b", "c", Transform((0.0, 2.0, 0.0)))
        composed = tf.compose_chain("a", "c")
        assert composed is not None
        assert composed.translation == (1.0, 2.0, 0.0)

    @staticmethod
    def _compose_quaternions(a: Transform, b: Transform) -> Transform:
        """Helper for quaternion multiplication test."""
        tf = MockTFTree(autoconnect_default_tree=False)
        return tf._compose_transforms(a, b)  # type: ignore[attr-defined]

    def test_quaternion_composition_identity(self) -> None:
        a = Transform((1.0, 2.0, 3.0))
        b = Transform.identity()
        result = self._compose_quaternions(a, b)
        assert almost_equal(result.translation[0], 1.0)
        assert almost_equal(result.translation[1], 2.0)
        assert almost_equal(result.translation[2], 3.0)

    def test_quaternion_composition_90deg_z(self) -> None:
        # 90 deg around Z: q = (0, 0, sin(45°), cos(45°))
        sin45 = math.sin(math.radians(45))
        cos45 = math.cos(math.radians(45))
        q90z = Transform(rotation=(0.0, 0.0, sin45, cos45))
        t = Transform(translation=(1.0, 0.0, 0.0))
        result = TestComposition._compose_quaternions(q90z, t)
        # Rotating (1,0,0) by 90° around Z should give (0,1,0)
        assert almost_equal(result.translation[0], 0.0, 1e-5)
        assert almost_equal(result.translation[1], 1.0, 1e-5)


# ---------------------------------------------------------------------------
# CRUD operations
# ---------------------------------------------------------------------------


class TestCRUD:
    """Tests for add, lookup, remove, update operations."""

    def test_add_transform(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform((1.0, 2.0, 3.0)))
        t = tf.lookup_transform("a", "b")
        assert t is not None
        assert t.translation == (1.0, 2.0, 3.0)

    def test_add_overwrite(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform((1.0, 0.0, 0.0)))
        tf.add_transform("a", "b", Transform((0.0, 1.0, 0.0)))
        t = tf.lookup_transform("a", "b")
        assert t is not None
        assert t.translation == (0.0, 1.0, 0.0)

    def test_add_timestamp(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform(), timestamp=12345.0)
        assert tf._timestamps[("a", "b")] == 12345.0  # type: ignore[attr-defined]

    def test_remove_transform(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        assert tf.lookup_transform("a", "b") is not None
        assert tf.remove_transform("a", "b") is True
        assert tf.lookup_transform("a", "b") is None

    def test_remove_nonexistent(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        assert tf.remove_transform("x", "y") is False

    def test_update_transform_translation(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform((1.0, 0.0, 0.0)))
        tf.update_transform("a", "b", translation=(5.0, 6.0, 7.0))
        t = tf.lookup_transform("a", "b")
        assert t is not None
        assert t.translation == (5.0, 6.0, 7.0)

    def test_update_transform_rotation(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        tf.update_transform("a", "b", rotation=(0.0, 0.0, 0.707, 0.707))
        t = tf.lookup_transform("a", "b")
        assert t is not None
        assert t.rotation == (0.0, 0.0, 0.707, 0.707)

    def test_update_nonexistent(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        assert tf.update_transform("x", "y", translation=(1.0, 0.0, 0.0)) is False


# ---------------------------------------------------------------------------
# Validation and error handling
# ---------------------------------------------------------------------------


class TestValidation:
    """Tests for input validation and error handling."""

    def test_empty_parent_raises(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        with pytest.raises(ValueError, match="must be non-empty"):
            tf.add_transform("", "child", Transform())

    def test_empty_child_raises(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        with pytest.raises(ValueError, match="must be non-empty"):
            tf.add_transform("parent", "", Transform())

    def test_self_loop_raises(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        with pytest.raises(ValueError, match="Self-referencing"):
            tf.add_transform("odom", "odom", Transform())

    def test_cycle_detection(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        tf.add_transform("b", "c", Transform())
        # Adding c→a would create a cycle a→b→c→a
        with pytest.raises(ValueError, match="would create a cycle"):
            tf.add_transform("c", "a", Transform())

    def test_cycle_indirect(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        tf.add_transform("b", "c", Transform())
        tf.add_transform("c", "d", Transform())
        with pytest.raises(ValueError, match="would create a cycle"):
            tf.add_transform("d", "b", Transform())

    def test_validate_empty_tree(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        assert tf.validate() == []

    def test_validate_default_tree(self) -> None:
        tf = MockTFTree()
        assert tf.validate() == []


# ---------------------------------------------------------------------------
# Visualization
# ---------------------------------------------------------------------------


class TestVisualization:
    """Tests for ASCII tree visualization."""

    def test_visualize_empty(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        assert tf.visualize() == "(empty tree)"

    def test_visualize_default(self) -> None:
        tf = MockTFTree()
        vis = tf.visualize()
        assert "map" in vis
        assert "odom" in vis
        assert "base_link" in vis
        # Should use box-drawing characters
        assert "└──" in vis or "├──" in vis

    def test_visualize_extended(self) -> None:
        tf = MockTFTree()
        tf.add_transform("base_link", "laser", Transform())
        tf.add_transform("base_link", "imu", Transform())
        vis = tf.visualize()
        assert "laser" in vis
        assert "imu" in vis
        lines = vis.split("\n")
        assert len(lines) >= 5  # map, odom, base_link, laser, imu


# ---------------------------------------------------------------------------
# Batch and merge operations
# ---------------------------------------------------------------------------


class TestBatchOperations:
    """Tests for bulk add and tree merging."""

    def test_bulk_add(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        batch: List[tuple] = [
            ("a", "b", Transform((1.0, 0.0, 0.0))),
            ("b", "c", Transform((0.0, 1.0, 0.0))),
            ("c", "d", Transform((0.0, 0.0, 1.0))),
        ]
        count = tf.bulk_add_transforms(batch)
        assert count == 3
        assert len(tf.get_frames()) == 4

    def test_merge_tree(self) -> None:
        t1 = MockTFTree(autoconnect_default_tree=False)
        t1.add_transform("a", "b", Transform())

        t2 = MockTFTree(autoconnect_default_tree=False)
        t2.add_transform("b", "c", Transform())
        t2.add_transform("c", "d", Transform())

        merged = t1.merge_tree(t2)
        assert merged == 2
        assert t1.has_path("a", "d") is True

    def test_clear(self) -> None:
        tf = MockTFTree()
        assert len(tf.get_frames()) == 3
        tf.clear()
        assert tf.get_frames() == []
        assert tf.get_all_transforms() == []


# ---------------------------------------------------------------------------
# Export / serialisation
# ---------------------------------------------------------------------------


class TestExport:
    """Tests for JSON/YAML export and deserialisation."""

    def test_to_dict(self) -> None:
        tf = MockTFTree()
        d = tf.to_dict()
        assert isinstance(d, dict)
        assert d["transform_count"] == 2
        assert len(d["frames"]) == 3
        assert len(d["transforms"]) == 2
        assert d["roots"] == ["map"]
        assert d["leaves"] == ["base_link"]

    def test_to_json(self) -> None:
        tf = MockTFTree()
        j = tf.to_json()
        parsed = json.loads(j)
        assert parsed["transform_count"] == 2

    def test_to_json_indent(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        j = tf.to_json(indent=4)
        assert "\n    " in j  # 4-space indent

    def test_to_yaml_fallback(self) -> None:
        tf = MockTFTree()
        y = tf.to_yaml()
        # Without PyYAML, falls back to JSON
        assert "transform_count" in y

    def test_from_dict_roundtrip(self) -> None:
        tf1 = MockTFTree()
        tf1.add_transform("base_link", "laser", Transform((0.5, 0.0, 0.1)))

        data = tf1.to_dict()
        tf2 = MockTFTree.from_dict(data)

        assert tf2.get_frames() == tf1.get_frames()
        assert tf2.get_all_transforms()[0].parent_frame == tf1.get_all_transforms()[0].parent_frame

    def test_from_dict_empty(self) -> None:
        tf = MockTFTree.from_dict({})
        assert tf.get_frames() == []


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


class TestStats:
    """Tests for tree statistics."""

    def test_stats_default(self) -> None:
        tf = MockTFTree()
        s = tf.stats()
        assert s["frame_count"] == 3
        assert s["transform_count"] == 2
        assert s["root_count"] == 1
        assert s["leaf_count"] == 1
        assert s["max_depth"] == 2

    def test_stats_robot_name(self) -> None:
        tf = MockTFTree(robot_name="robot1")
        s = tf.stats()
        assert s["frame_count"] == 3

    def test_stats_empty(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        s = tf.stats()
        assert s["frame_count"] == 0
        assert s["transform_count"] == 0
        assert s["oldest_timestamp"] is None


# ---------------------------------------------------------------------------
# Extended tree features
# ---------------------------------------------------------------------------


class TestExtendedTree:
    """Tests for extended robot tree setup."""

    def test_extended_tree_frames(self) -> None:
        tf = MockTFTree()
        tf.setup_extended_tree()
        frames = tf.get_frames()
        assert "laser_link" in frames
        assert "imu_link" in frames
        assert "camera_link" in frames
        assert "wheel_odom" in frames

    def test_extended_tree_leaves(self) -> None:
        tf = MockTFTree()
        tf.setup_extended_tree()
        leaves = tf.get_leaves()
        assert "laser_link" in leaves
        assert "imu_link" in leaves
        assert "camera_link" in leaves
        assert "wheel_odom" in leaves

    def test_extended_tree_depth(self) -> None:
        tf = MockTFTree()
        tf.setup_extended_tree()
        # map(0)→odom(1)→base_link(2)→laser_link(3) or →imu_link(3) or →camera_link(3)
        assert tf.get_max_depth() == 3


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge case and boundary tests."""

    def test_single_node_tree(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        # A tree with no edges is valid
        assert tf.get_frames() == []

    def test_multiple_roots(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("root1", "child", Transform())
        tf.add_transform("root2", "child", Transform())
        assert set(tf.get_roots()) == {"root1", "root2"}

    def test_long_chain(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        prev = "f0"
        for i in range(1, 50):
            curr = f"f{i}"
            tf.add_transform(prev, curr, Transform())
            prev = curr
        assert tf.get_max_depth() == 49
        chain = tf.resolve_chain("f0", "f49")
        assert chain is not None
        assert len(chain) == 49

    def test_has_path_same_frame_after_add(self) -> None:
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        assert tf.has_path("a", "a") is True

    def test_get_all_transforms_order(self) -> None:
        tf = MockTFTree()
        transforms = tf.get_all_transforms()
        assert len(transforms) == 2

    def test_diamond_shape_ok(self) -> None:
        """Diamond shape (a→b, a→c, b→d, c→d) is valid because no cycle."""
        tf = MockTFTree(autoconnect_default_tree=False)
        tf.add_transform("a", "b", Transform())
        tf.add_transform("a", "c", Transform())
        tf.add_transform("b", "d", Transform())
        tf.add_transform("c", "d", Transform())
        assert len(tf.get_frames()) == 4
        assert tf.has_path("a", "d") is True
