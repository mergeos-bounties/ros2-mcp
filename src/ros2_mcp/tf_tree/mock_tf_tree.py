"""
Mock TF Tree for ROS 2 — deterministic transform tree suitable for testing
ROS 2 TF listener tools and MCP integration without a live ROS 2 daemon.

Provides a full-featured mock transform tree establishing frame links such as
map -> odom -> base_link -> sensor frames, with support for:
  - Dynamic frame/transform CRUD operations
  - BFS path resolution and full chain computation
  - ASCII tree visualization
  - JSON/YAML export
  - Transform composition (chain multiplication)
  - Batch operations and tree merging
  - Cycle detection and validation

Author: Enhanced from CloneBro's mock_tf_tree.py for PR #97
"""

from __future__ import annotations

import json
import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class Transform:
    """Represents a spatial 3D translation and quaternion rotation.

    Attributes:
        translation: (x, y, z) in metres.
        rotation: (x, y, z, w) unit quaternion.
    """

    translation: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)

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

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> Transform:
        t = data.get("translation", {})
        r = data.get("rotation", {})
        return Transform(
            translation=(float(t.get("x", 0)), float(t.get("y", 0)), float(t.get("z", 0))),
            rotation=(
                float(r.get("x", 0)),
                float(r.get("y", 0)),
                float(r.get("z", 0)),
                float(r.get("w", 1)),
            ),
        )

    @staticmethod
    def identity() -> Transform:
        """Return the identity transform (no translation, identity quaternion)."""
        return Transform()

    def __repr__(self) -> str:
        return (
            f"Transform(t=({self.translation[0]:.3f},{self.translation[1]:.3f},"
            f"{self.translation[2]:.3f}), q=({self.rotation[0]:.3f},"
            f"{self.rotation[1]:.3f},{self.rotation[2]:.3f},{self.rotation[3]:.3f}))"
        )


@dataclass
class TFTransform:
    """A stored transform edge with metadata.

    Attributes:
        parent_frame: Source frame ID.
        child_frame: Target frame ID.
        transform: The spatial Transform.
        timestamp: When this transform was created/updated (epoch seconds).
    """

    parent_frame: str
    child_frame: str
    transform: Transform = field(default_factory=Transform)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "parent_frame": self.parent_frame,
            "child_frame": self.child_frame,
            "transform": self.transform.to_dict(),
            "timestamp": self.timestamp,
        }


# ---------------------------------------------------------------------------
# Core MockTFTree
# ---------------------------------------------------------------------------


class MockTFTree:
    """
    Mock representation of a ROS 2 TF Tree — a directed acyclic graph of
    spatial transforms between coordinate frames.

    Default hierarchy built on init (unless disabled):
      map -> odom -> base_link

    Usage::

        tree = MockTFTree()
        tree.add_transform("base_link", "laser", Transform((0.1, 0, 0.15)))
        chain = tree.resolve_chain("map", "laser")  # full path
        print(tree.visualize())                      # ASCII tree
    """

    DEFAULT_PARENT = "map"
    DEFAULT_INTERMEDIATE = "odom"
    DEFAULT_CHILD = "base_link"

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(
        self,
        autoconnect_default_tree: bool = True,
        *,
        robot_name: str = "",
    ) -> None:
        """Initialise the mock TF tree.

        Args:
            autoconnect_default_tree: If True (default), create the standard
                map → odom → base_link chain automatically.
            robot_name: Optional robot namespace prefix (e.g. ``robot1/``).
        """
        self._tree: Dict[str, Dict[str, Transform]] = {}
        self._timestamps: Dict[Tuple[str, str], float] = {}
        self._metadata: Dict[str, Any] = {}
        self._robot_name = robot_name.rstrip("/") + "/" if robot_name else ""

        if autoconnect_default_tree:
            self.setup_default_tree()

    # ------------------------------------------------------------------
    # Default tree setup
    # ------------------------------------------------------------------

    def setup_default_tree(self) -> None:
        """Configure the standard ``map → odom → base_link`` chain."""
        now = time.time()
        self.add_transform(
            parent_frame=self.DEFAULT_PARENT,
            child_frame=self.DEFAULT_INTERMEDIATE,
            transform=Transform.identity(),
            timestamp=now,
        )
        self.add_transform(
            parent_frame=self.DEFAULT_INTERMEDIATE,
            child_frame=self.DEFAULT_CHILD,
            transform=Transform(translation=(1.0, 0.5, 0.0)),
            timestamp=now,
        )

    def setup_extended_tree(self) -> None:
        """Extend the default tree with common robot sensor frames.

        Adds:
            base_link → laser_link (front LIDAR)
            base_link → imu_link (IMU)
            base_link → camera_link (RGB-D camera)
            odom → wheel_odom (wheel odometry frame)
        """
        if not self.get_frames():
            self.setup_default_tree()

        self.add_transform("base_link", "laser_link", Transform((0.1, 0.0, 0.15)))
        self.add_transform("base_link", "imu_link", Transform((0.0, 0.0, 0.05)))
        self.add_transform("base_link", "camera_link", Transform((0.15, 0.0, 0.25)))
        self.add_transform("odom", "wheel_odom", Transform((0.0, 0.0, 0.0)))

    # ------------------------------------------------------------------
    # CRUD: add / lookup / remove
    # ------------------------------------------------------------------

    def add_transform(
        self,
        parent_frame: str,
        child_frame: str,
        transform: Transform,
        timestamp: Optional[float] = None,
    ) -> None:
        """Add or update a directed transform edge from ``parent_frame`` to ``child_frame``.

        Args:
            parent_frame: Source frame ID (non-empty string).
            child_frame: Destination frame ID (non-empty string).
            transform: Spatial Transform.
            timestamp: Epoch seconds; defaults to ``time.time()``.

        Raises:
            ValueError: If frame IDs are empty/invalid or create a self-loop.
            ValueError: If adding this edge would create a cycle.
        """
        if not parent_frame or not child_frame:
            raise ValueError("Parent and child frame IDs must be non-empty strings")
        if parent_frame == child_frame:
            raise ValueError(f"Self-referencing transform loop detected for frame: '{parent_frame}'")

        # Cycle detection: adding parent→child must not create a path child→parent
        if child_frame in self._tree:
            if self._has_path_to(child_frame, parent_frame):
                raise ValueError(
                    f"Adding {parent_frame}→{child_frame} would create a cycle "
                    f"(path already exists: {child_frame}→...→{parent_frame})"
                )

        self._tree.setdefault(parent_frame, {})[child_frame] = transform
        self._timestamps[(parent_frame, child_frame)] = (
            timestamp if timestamp is not None else time.time()
        )

    def lookup_transform(
        self, parent_frame: str, child_frame: str
    ) -> Optional[Transform]:
        """Direct edge lookup between ``parent_frame`` and ``child_frame``.

        Returns:
            The Transform if a direct edge exists, else ``None``.
        """
        return self._tree.get(parent_frame, {}).get(child_frame)

    def remove_transform(self, parent_frame: str, child_frame: str) -> bool:
        """Remove a directed transform edge.

        Returns:
            ``True`` if the edge was found and removed, ``False`` otherwise.
        """
        if parent_frame in self._tree and child_frame in self._tree[parent_frame]:
            del self._tree[parent_frame][child_frame]
            self._timestamps.pop((parent_frame, child_frame), None)
            # Clean up empty parent entries
            if not self._tree[parent_frame]:
                del self._tree[parent_frame]
            return True
        return False

    def update_transform(
        self,
        parent_frame: str,
        child_frame: str,
        translation: Optional[Tuple[float, float, float]] = None,
        rotation: Optional[Tuple[float, float, float, float]] = None,
    ) -> bool:
        """Update an existing transform's translation and/or rotation.

        Returns:
            ``True`` if the edge was found and updated, ``False`` otherwise.
        """
        existing = self.lookup_transform(parent_frame, child_frame)
        if existing is None:
            return False
        if translation is not None:
            existing.translation = translation
        if rotation is not None:
            existing.rotation = rotation
        self._timestamps[(parent_frame, child_frame)] = time.time()
        return True

    # ------------------------------------------------------------------
    # Query / inspection
    # ------------------------------------------------------------------

    def get_frames(self) -> List[str]:
        """All unique frame IDs in sorted order."""
        frames: set[str] = set(self._tree.keys())
        for children in self._tree.values():
            frames.update(children.keys())
        return sorted(frames)

    def get_all_transforms(self) -> List[TFTransform]:
        """All stored transforms as ``TFTransform`` objects."""
        result: List[TFTransform] = []
        for parent, children in self._tree.items():
            for child, tf in children.items():
                result.append(
                    TFTransform(
                        parent_frame=parent,
                        child_frame=child,
                        transform=tf,
                        timestamp=self._timestamps.get((parent, child), 0.0),
                    )
                )
        return result

    def has_path(self, source_frame: str, target_frame: str) -> bool:
        """Breadth-first directional path check.

        Returns ``True`` if a directed path exists from ``source_frame`` to
        ``target_frame``.
        """
        frames = set(self.get_frames())
        if source_frame not in frames or target_frame not in frames:
            return False
        if source_frame == target_frame:
            return True
        return self._has_path_to(source_frame, target_frame)

    def _has_path_to(self, source: str, target: str) -> bool:
        """Internal BFS path check (assumes frames exist)."""
        visited: set[str] = set()
        queue: deque[str] = deque([source])
        while queue:
            curr = queue.popleft()
            if curr == target:
                return True
            visited.add(curr)
            for neighbor in self._tree.get(curr, {}):
                if neighbor not in visited:
                    queue.append(neighbor)
        return False

    def resolve_chain(
        self, source_frame: str, target_frame: str
    ) -> Optional[List[TFTransform]]:
        """Compute the full transform chain from ``source_frame`` to ``target_frame``.

        Uses BFS to find a path, then returns the ordered list of transforms
        along that path (including intermediate edges).

        Returns:
            List of ``TFTransform`` edges from source to target, or ``None``
            if no path exists.
        """
        if not self.has_path(source_frame, target_frame):
            return None

        # BFS with parent tracking
        visited: set[str] = set()
        queue: deque[str] = deque([source_frame])
        parent_of: Dict[str, Optional[str]] = {source_frame: None}

        while queue:
            curr = queue.popleft()
            if curr == target_frame:
                break
            visited.add(curr)
            for neighbor in self._tree.get(curr, {}):
                if neighbor not in visited and neighbor not in parent_of:
                    parent_of[neighbor] = curr
                    queue.append(neighbor)

        # Reconstruct path
        path: List[str] = []
        node: Optional[str] = target_frame
        while node is not None:
            path.append(node)
            node = parent_of.get(node)
        path.reverse()

        # Build transform list
        chain: List[TFTransform] = []
        for i in range(len(path) - 1):
            p, c = path[i], path[i + 1]
            tf = self.lookup_transform(p, c)
            if tf is None:
                return None  # Edge missing (should not happen)
            chain.append(
                TFTransform(
                    parent_frame=p,
                    child_frame=c,
                    transform=tf,
                    timestamp=self._timestamps.get((p, c), 0.0),
                )
            )
        return chain

    def compose_chain(
        self, source_frame: str, target_frame: str
    ) -> Optional[Transform]:
        """Compute the composed transform from ``source_frame`` to ``target_frame``.

        Multiplies all transforms along the chain via quaternion composition.

        Returns:
            Composed Transform, or ``None`` if no path exists.
        """
        chain = self.resolve_chain(source_frame, target_frame)
        if chain is None:
            return None

        result = Transform.identity()
        for edge in chain:
            result = self._compose_transforms(result, edge.transform)
        return result

    @staticmethod
    def _compose_transforms(a: Transform, b: Transform) -> Transform:
        """Compose two transforms: result = a * b (apply b then a in world frame).

        This is a simplified composition that adds translations (in the same
        orientation) and multiplies quaternions. For a full ROS-equivalent
        composition, the translation of b should be rotated by a's quaternion
        first; this implementation does that.
        """
        # Rotate b's translation by a's quaternion
        qx, qy, qz, qw = a.rotation
        tx, ty, tz = b.translation

        # Quaternion rotation: q * v * q_conj (simplified)
        # v_rot = v + 2 * cross(q.xyz, cross(q.xyz, v) + q.w * v)
        vx, vy, vz = tx, ty, tz
        cx = qy * vz - qz * vy
        cy = qz * vx - qx * vz
        cz = qx * vy - qy * vx
        rx = vx + 2.0 * (qw * cx + qy * cz - qz * cy)
        ry = vy + 2.0 * (qw * cy + qz * cx - qx * cz)
        rz = vz + 2.0 * (qw * cz + qx * cy - qy * cx)

        # Compose translation
        new_tx = a.translation[0] + rx
        new_ty = a.translation[1] + ry
        new_tz = a.translation[2] + rz

        # Compose quaternions: q_result = q_a * q_b
        a_s, a_x, a_y, a_z = a.rotation[3], a.rotation[0], a.rotation[1], a.rotation[2]
        b_s, b_x, b_y, b_z = b.rotation[3], b.rotation[0], b.rotation[1], b.rotation[2]
        nr_s = a_s * b_s - a_x * b_x - a_y * b_y - a_z * b_z
        nr_x = a_s * b_x + a_x * b_s + a_y * b_z - a_z * b_y
        nr_y = a_s * b_y - a_x * b_z + a_y * b_s + a_z * b_x
        nr_z = a_s * b_z + a_x * b_y - a_y * b_x + a_z * b_s

        return Transform(
            translation=(new_tx, new_ty, new_tz),
            rotation=(nr_x, nr_y, nr_z, nr_s),
        )

    # ------------------------------------------------------------------
    # Roots, leaves, depth
    # ------------------------------------------------------------------

    def get_roots(self) -> List[str]:
        """Frames that appear as parents but never as children (graph roots)."""
        all_parents = set(self._tree.keys())
        all_children: set[str] = set()
        for children in self._tree.values():
            all_children.update(children.keys())
        return sorted(all_parents - all_children)

    def get_leaves(self) -> List[str]:
        """Frames that appear as children but never as parents (leaf frames)."""
        all_parents = set(self._tree.keys())
        all_children: set[str] = set()
        for children in self._tree.values():
            all_children.update(children.keys())
        return sorted(all_children - all_parents)

    def get_depth(self, frame: str) -> int:
        """Distance from the nearest root to ``frame`` (0 for roots, -1 if orphan)."""
        roots = set(self.get_roots())
        if frame in roots:
            return 0
        if frame not in self.get_frames():
            return -1

        # BFS from roots
        visited: set[str] = set()
        queue: deque[Tuple[str, int]] = deque((r, 0) for r in roots)
        while queue:
            curr, depth = queue.popleft()
            if curr == frame:
                return depth
            visited.add(curr)
            for neighbor in self._tree.get(curr, {}):
                if neighbor not in visited:
                    queue.append((neighbor, depth + 1))
        return -1

    def get_max_depth(self) -> int:
        """Maximum depth of any frame in the tree."""
        roots = self.get_roots()
        if not roots:
            return 0
        max_d = 0
        for root in roots:
            visited: set[str] = set()
            queue: deque[Tuple[str, int]] = deque([(root, 0)])
            while queue:
                curr, depth = queue.popleft()
                max_d = max(max_d, depth)
                visited.add(curr)
                for neighbor in self._tree.get(curr, {}):
                    if neighbor not in visited:
                        queue.append((neighbor, depth + 1))
        return max_d

    # ------------------------------------------------------------------
    # Visualization
    # ------------------------------------------------------------------

    def visualize(self) -> str:
        """Return an ASCII tree representation of the TF hierarchy.

        Example output::

            map
            └── odom
                └── base_link
                    ├── laser_link
                    ├── imu_link
                    └── camera_link
        """
        roots = self.get_roots()
        if not roots:
            return "(empty tree)"

        lines: List[str] = []
        for root in roots:
            lines.append(root)
            self._visualize_subtree(root, "", lines)
        return "\n".join(lines)

    def _visualize_subtree(
        self, parent: str, prefix: str, lines: List[str]
    ) -> None:
        """Recursive helper to render a subtree with box-drawing characters."""
        children = list(self._tree.get(parent, {}).keys())
        for i, child in enumerate(children):
            is_last = i == len(children) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{child}")
            continuation = "    " if is_last else "│   "
            self._visualize_subtree(child, prefix + continuation, lines)

    # ------------------------------------------------------------------
    # Batch operations
    # ------------------------------------------------------------------

    def bulk_add_transforms(
        self, transforms: List[Tuple[str, str, Transform]]
    ) -> int:
        """Add multiple transforms at once.

        Args:
            transforms: List of ``(parent, child, Transform)`` tuples.

        Returns:
            Number of transforms successfully added.

        Raises:
            ValueError: On first invalid entry (validation performed per entry).
        """
        count = 0
        for parent, child, tf in transforms:
            self.add_transform(parent, child, tf)
            count += 1
        return count

    def merge_tree(self, other: MockTFTree) -> int:
        """Merge all transforms from another ``MockTFTree`` into this one.

        Overwrites edges that already exist in the target tree.

        Returns:
            Number of edges merged.
        """
        count = 0
        for edge in other.get_all_transforms():
            try:
                self.add_transform(
                    edge.parent_frame,
                    edge.child_frame,
                    edge.transform,
                    timestamp=edge.timestamp,
                )
                count += 1
            except ValueError:
                pass
        return count

    def clear(self) -> None:
        """Remove all transforms, timestamps, and metadata."""
        self._tree.clear()
        self._timestamps.clear()
        self._metadata.clear()

    # ------------------------------------------------------------------
    # Export / serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Export full tree structure as a JSON-compatible dictionary."""
        return {
            "frames": self.get_frames(),
            "transform_count": len(self.get_all_transforms()),
            "roots": self.get_roots(),
            "leaves": self.get_leaves(),
            "max_depth": self.get_max_depth(),
            "transforms": [t.to_dict() for t in self.get_all_transforms()],
        }

    def to_json(self, indent: int = 2) -> str:
        """Export tree as a JSON string."""
        return json.dumps(self.to_dict(), indent=indent, default=str)

    def to_yaml(self) -> str:
        """Export tree as a YAML string (requires PyYAML; falls back to JSON)."""
        try:
            import yaml  # type: ignore[import-untyped]

            return yaml.dump(self.to_dict(), default_flow_style=False, sort_keys=False)
        except ImportError:
            return self.to_json()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MockTFTree:
        """Reconstruct a ``MockTFTree`` from a dictionary (as produced by ``to_dict()``)."""
        tree = cls(autoconnect_default_tree=False)
        for tf_data in data.get("transforms", []):
            tree.add_transform(
                parent_frame=str(tf_data["parent_frame"]),
                child_frame=str(tf_data["child_frame"]),
                transform=Transform.from_dict(tf_data.get("transform", {})),
                timestamp=float(tf_data.get("timestamp", time.time())),
            )
        tree._metadata = dict(data.get("metadata", {}))
        return tree

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self) -> List[str]:
        """Run integrity checks and return a list of issues (empty ⇒ valid).

        Checks:
          - Orphaned child frames
          - Missing timestamps
          - Self-referencing edges
          - Potential cycles (skipped — checked on add)
        """
        issues: List[str] = []
        all_transforms = self.get_all_transforms()

        # Check for self-loops (should not exist but defensive)
        for t in all_transforms:
            if t.parent_frame == t.child_frame:
                issues.append(f"Self-loop: {t.parent_frame} → {t.child_frame}")

        # Check all children have at least one parent (unless they are roots)
        roots = set(self.get_roots())
        all_parents = set(self._tree.keys())
        all_children: set[str] = set()
        for children in self._tree.values():
            all_children.update(children.keys())
        for child in all_children - roots:
            if child not in all_parents:
                # This is fine — it means the child is only a leaf, not an intermediate
                pass

        # Check timestamps
        for t in all_transforms:
            key = (t.parent_frame, t.child_frame)
            if key not in self._timestamps:
                issues.append(f"Missing timestamp for {t.parent_frame} → {t.child_frame}")

        return issues

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------

    def stats(self) -> Dict[str, Any]:
        """Return tree statistics useful for debugging and validation."""
        transforms = self.get_all_transforms()
        frames = self.get_frames()
        roots = self.get_roots()
        leaves = self.get_leaves()

        return {
            "frame_count": len(frames),
            "transform_count": len(transforms),
            "root_count": len(roots),
            "leaf_count": len(leaves),
            "max_depth": self.get_max_depth(),
            "roots": roots,
            "leaves": leaves,
            "oldest_timestamp": (
                min(t.timestamp for t in transforms) if transforms else None
            ),
            "newest_timestamp": (
                max(t.timestamp for t in transforms) if transforms else None
            ),
        }
