"""
High coverage, boundary-focused unit test suite for MockTFTree tool.
"""

import time
import pytest
from ros2_tf_tree.mock_tf_tree import MockTFTree, Transform


class TestMockTFTree:

    def test_default_tree_structure(self):
        """Verify standard map -> odom -> base_link tree setup."""
        mock_tf = MockTFTree(autoconnect_default_tree=True)
        frames = mock_tf.get_frames()

        assert "map" in frames
        assert "odom" in frames
        assert "base_link" in frames
        assert len(frames) == 3

        # Verify map -> odom edge
        tf_map_odom = mock_tf.lookup_transform("map", "odom")
        assert tf_map_odom is not None
        assert tf_map_odom.translation == (0.0, 0.0, 0.0)

        # Verify odom -> base_link edge
        tf_odom_base = mock_tf.lookup_transform("odom", "base_link")
        assert tf_odom_base is not None
        assert tf_odom_base.translation == (1.0, 0.5, 0.0)

    def test_path_reachability(self):
        """Test directional path resolution within the TF graph."""
        mock_tf = MockTFTree(autoconnect_default_tree=True)

        assert mock_tf.has_path("map", "odom") is True
        assert mock_tf.has_path("map", "base_link") is True
        assert mock_tf.has_path("odom", "base_link") is True

        # Unreachable reverse/non-existent paths
        assert mock_tf.has_path("base_link", "map") is False
        assert mock_tf.has_path("map", "non_existent_frame") is False

    def test_empty_tree_initialization(self):
        """Ensure clear initialization when autoconnect is set to False."""
        mock_tf = MockTFTree(autoconnect_default_tree=False)
        assert mock_tf.get_frames() == []
        assert mock_tf.lookup_transform("map", "odom") is None

    def test_add_custom_transforms(self):
        """Verify dynamic frame and transform addition."""
        mock_tf = MockTFTree(autoconnect_default_tree=False)
        custom_tf = Transform(translation=(2.5, -1.0, 0.5), rotation=(0.0, 0.0, 0.707, 0.707))
        ts = 1700000000.0

        mock_tf.add_transform("base_link", "sensor_laser", custom_tf, timestamp=ts)

        retrieved = mock_tf.lookup_transform("base_link", "sensor_laser")
        assert retrieved is not None
        assert retrieved.translation == (2.5, -1.0, 0.5)
        assert retrieved.rotation == (0.0, 0.0, 0.707, 0.707)

    @pytest.mark.parametrize("invalid_parent,invalid_child", [
        ("", "odom"),
        ("map", ""),
        (None, "odom"),
        ("map", None),
    ])
    def test_invalid_frame_inputs(self, invalid_parent, invalid_child):
        """Boundary test: invalid frame names must raise ValueError."""
        mock_tf = MockTFTree(autoconnect_default_tree=False)
        tf = Transform()
        with pytest.raises(ValueError, match="Parent and child frame IDs must non-empty strings"):
            mock_tf.add_transform(invalid_parent, invalid_child, tf)

    def test_self_referencing_transform_prevention(self):
        """Boundary test: self-looping transforms (e.g., odom -> odom) are rejected."""
        mock_tf = MockTFTree(autoconnect_default_tree=False)
        tf = Transform()
        with pytest.raises(ValueError, match="Self-referencing transform loop detected"):
            mock_tf.add_transform("odom", "odom", tf)

    def test_export_tree_dict(self):
        """Deterministic assertion of exported dictionary representation."""
        mock_tf = MockTFTree(autoconnect_default_tree=False)
        fixed_ts = 1600000000.0
        mock_tf.add_transform(
            "map",
            "odom",
            Transform(translation=(0.0, 0.0, 1.0), rotation=(0.0, 0.0, 0.0, 1.0)),
            timestamp=fixed_ts,
        )

        exported = mock_tf.export_tree_dict()
        assert "map" in exported
        assert "odom" in exported["map"]
        assert exported["map"]["odom"]["timestamp"] == fixed_ts
        assert exported["map"]["odom"]["transform"] == {
            "translation": {"x": 0.0, "y": 0.0, "z": 1.0},
            "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0},
        }
