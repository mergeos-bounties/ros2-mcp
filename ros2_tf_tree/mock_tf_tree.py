"""
Mock TF Tree Tool for ROS 2.

Provides a deterministic mock transform tree establishing frame links
such as map -> odom -> base_link, suitable for testing ROS 2 TF listener tools
and MCP integration without needing a live ROS 2 daemon or gazebo simulation.
"""

import time
from typing import Dict, List, Optional, Tuple


class Transform:
    """Represents a spatial 3D translation and quaternion rotation."""

    def __init__(
        self,
        translation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        rotation: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0),
    ):
        self.translation = translation  # (x, y, z)
        self.rotation = rotation        # (x, y, z, w)

    def to_dict(self) -> Dict[str, Dict[str, float]]:
        return {
            "translation": {
                "x": self.translation[0],
                "y": self.translation[1],
                "z": self.translation[2],
            },
            "rotation": {
                "x": self.rotation[0],
                "y": self.rotation[1],
                "z": self.rotation[2],
                "w": self.rotation[3],
            },
        }


class MockTFTree:
    """
    Mock representation of a ROS 2 TF Tree.
    
    Default hierarchy built:
      map -> odom -> base_link
    """

    DEFAULT_PARENT = "map"
    DEFAULT_INTERMEDIATE = "odom"
    DEFAULT_CHILD = "base_link"

    def __init__(self, autoconnect_default_tree: bool = True):
        self._tree: Dict[str, Dict[str, Transform]] = {}
        self._timestamps: Dict[Tuple[str, str], float] = {}

        if autoconnect_default_tree:
            self.setup_default_tree()

    def setup_default_tree(self) -> None:
        """Configures the standard map -> odom -> base_link transform chain."""
        now = time.time()
        # map -> odom transform
        self.add_transform(
            parent_frame=self.DEFAULT_PARENT,
            child_frame=self.DEFAULT_INTERMEDIATE,
            transform=Transform(translation=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0, 1.0)),
            timestamp=now,
        )
        # odom -> base_link transform
        self.add_transform(
            parent_frame=self.DEFAULT_INTERMEDIATE,
            child_frame=self.DEFAULT_CHILD,
            transform=Transform(translation=(1.0, 0.5, 0.0), rotation=(0.0, 0.0, 0.0, 1.0)),
            timestamp=now,
        )

    def add_transform(
        self,
        parent_frame: str,
        child_frame: str,
        transform: Transform,
        timestamp: Optional[float] = None,
    ) -> None:
        """Adds or updates a directed transform edge from parent_frame to child_frame."""
        if not parent_frame or not child_frame:
            raise ValueError("Parent and child frame IDs must non-empty strings.")

        if parent_frame == child_frame:
            raise ValueError(f"Self-referencing transform loop detected for frame: '{parent_frame}'")

        if parent_frame not in self._tree:
            self._tree[parent_frame] = {}

        self._tree[parent_frame][child_frame] = transform
        self._timestamps[(parent_frame, child_frame)] = timestamp if timestamp is not None else time.time()

    def lookup_transform(self, parent_frame: str, child_frame: str) -> Optional[Transform]:
        """Looks up direct transformation between parent_frame and child_frame."""
        if parent_frame in self._tree and child_frame in self._tree[parent_frame]:
            return self._tree[parent_frame][child_frame]
        return None

    def get_frames(self) -> List[str]:
        """Returns a list of all known unique frame IDs in the tree."""
        frames = set(self._tree.keys())
        for parent in self._tree:
            frames.update(self._tree[parent].keys())
        return sorted(list(frames))

    def has_path(self, source_frame: str, target_frame: str) -> bool:
        """Determines if a directional path exists from source_frame to target_frame (BFS)."""
        if source_frame not in self.get_frames() or target_frame not in self.get_frames():
            return False
        if source_frame == target_frame:
            return True

        visited = set()
        queue = [source_frame]

        while queue:
            curr = queue.pop(0)
            if curr == target_frame:
                return True
            visited.add(curr)
            for neighbor in self._tree.get(curr, {}):
                if neighbor not in visited:
                    queue.append(neighbor)

        return False

    def export_tree_dict(self) -> Dict:
        """Exports full tree structure as JSON-compatible dictionary."""
        result = {}
        for parent, children in self._tree.items():
            result[parent] = {}
            for child, tf in children.items():
                result[parent][child] = {
                    "transform": tf.to_dict(),
                    "timestamp": self._timestamps.get((parent, child), 0.0),
                }
        return result
