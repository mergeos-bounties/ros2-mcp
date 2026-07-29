"""
MCP tool functions for ROS 2 TF tree operations.

These provide the AI agent with full control over a mock TF tree:
creating frames, looking up transforms, resolving chains, exporting, etc.

Integrated into the main MCP server via ``server.py``.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from ros2_mcp.tf_tree.mock_tf_tree import MockTFTree, Transform

# ---------------------------------------------------------------------------
# Singleton tree instance (shared across all tool calls)
# ---------------------------------------------------------------------------

_tf_tree: Optional[MockTFTree] = None


def get_tf_tree() -> MockTFTree:
    """Return the singleton ``MockTFTree``, creating it lazily on first access."""
    global _tf_tree
    if _tf_tree is None:
        _tf_tree = MockTFTree()
    return _tf_tree


def reset_tf_tree() -> MockTFTree:
    """Reset the singleton tree to a fresh default instance."""
    global _tf_tree
    _tf_tree = MockTFTree()
    return _tf_tree


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _j(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


def _ok(**kwargs: Any) -> str:
    return _j({"ok": True, **kwargs})


def _err(msg: str, **kwargs: Any) -> str:
    return _j({"ok": False, "error": msg, **kwargs})


# ---------------------------------------------------------------------------
# MCP tools
# ---------------------------------------------------------------------------


def tf_get_tree() -> str:
    """Return the full TF tree structure (frames, transforms, roots, leaves, depth)."""
    tree = get_tf_tree()
    return _ok(**tree.to_dict())


def tf_get_frames() -> str:
    """List all known frame IDs in the TF tree."""
    tree = get_tf_tree()
    return _ok(frames=tree.get_frames(), count=len(tree.get_frames()))


def tf_lookup_transform(parent_frame: str, child_frame: str) -> str:
    """Look up the direct transform between two frames.

    Args:
        parent_frame: Source frame ID (e.g. 'map').
        child_frame: Target frame ID (e.g. 'odom').
    """
    tree = get_tf_tree()
    tf = tree.lookup_transform(parent_frame, child_frame)
    if tf is None:
        return _err(
            f"No direct transform {parent_frame} → {child_frame}",
            parent_frame=parent_frame,
            child_frame=child_frame,
        )
    return _ok(
        parent_frame=parent_frame,
        child_frame=child_frame,
        transform=tf.to_dict(),
    )


def tf_check_path(source_frame: str, target_frame: str) -> str:
    """Check if a directed path exists from source_frame to target_frame.

    Args:
        source_frame: Starting frame ID.
        target_frame: Destination frame ID.
    """
    tree = get_tf_tree()
    return _ok(
        source_frame=source_frame,
        target_frame=target_frame,
        reachable=tree.has_path(source_frame, target_frame),
    )


def tf_resolve_chain(source_frame: str, target_frame: str) -> str:
    """Compute the full transform chain (ordered edges) from source to target.

    Args:
        source_frame: Starting frame ID.
        target_frame: Destination frame ID.
    """
    tree = get_tf_tree()
    chain = tree.resolve_chain(source_frame, target_frame)
    if chain is None:
        return _err(
            f"No path found from {source_frame} to {target_frame}",
            source_frame=source_frame,
            target_frame=target_frame,
        )
    return _ok(
        source_frame=source_frame,
        target_frame=target_frame,
        chain_length=len(chain),
        chain=[t.to_dict() for t in chain],
    )


def tf_compose_chain(source_frame: str, target_frame: str) -> str:
    """Compute the composed (multiplied) transform from source to target.

    Args:
        source_frame: Starting frame ID.
        target_frame: Destination frame ID.
    """
    tree = get_tf_tree()
    composed = tree.compose_chain(source_frame, target_frame)
    if composed is None:
        return _err(
            f"No path found from {source_frame} to {target_frame}",
            source_frame=source_frame,
            target_frame=target_frame,
        )
    return _ok(
        source_frame=source_frame,
        target_frame=target_frame,
        composed_transform=composed.to_dict(),
    )


def tf_add_frame(
    parent_frame: str,
    child_frame: str,
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
    qx: float = 0.0,
    qy: float = 0.0,
    qz: float = 0.0,
    qw: float = 1.0,
) -> str:
    """Add a new frame (transform edge) to the TF tree.

    Args:
        parent_frame: Parent frame ID.
        child_frame: New child frame ID.
        x, y, z: Translation components (metres).
        qx, qy, qz, qw: Quaternion rotation components.
    """
    tree = get_tf_tree()
    try:
        tree.add_transform(
            parent_frame=parent_frame,
            child_frame=child_frame,
            transform=Transform(
                translation=(x, y, z),
                rotation=(qx, qy, qz, qw),
            ),
        )
    except ValueError as e:
        return _err(str(e), parent_frame=parent_frame, child_frame=child_frame)
    return _ok(
        parent_frame=parent_frame,
        child_frame=child_frame,
        translation={"x": x, "y": y, "z": z},
        rotation={"x": qx, "y": qy, "z": qz, "w": qw},
    )


def tf_remove_frame(parent_frame: str, child_frame: str) -> str:
    """Remove a transform edge from the TF tree.

    Args:
        parent_frame: Parent frame ID.
        child_frame: Child frame ID.
    """
    tree = get_tf_tree()
    removed = tree.remove_transform(parent_frame, child_frame)
    if not removed:
        return _err(
            f"No transform edge {parent_frame} → {child_frame} to remove",
            parent_frame=parent_frame,
            child_frame=child_frame,
        )
    return _ok(
        parent_frame=parent_frame,
        child_frame=child_frame,
        removed=True,
    )


def tf_update_frame(
    parent_frame: str,
    child_frame: str,
    x: Optional[float] = None,
    y: Optional[float] = None,
    z: Optional[float] = None,
    qx: Optional[float] = None,
    qy: Optional[float] = None,
    qz: Optional[float] = None,
    qw: Optional[float] = None,
) -> str:
    """Update an existing transform's translation and/or rotation.

    Only provided parameters are updated; others stay unchanged.

    Args:
        parent_frame: Parent frame ID.
        child_frame: Child frame ID.
        x, y, z: New translation components (optional).
        qx, qy, qz, qw: New rotation components (optional).
    """
    tree = get_tf_tree()
    translation: Optional[tuple] = None
    if x is not None or y is not None or z is not None:
        existing = tree.lookup_transform(parent_frame, child_frame)
        if existing is None:
            return _err(
                f"No transform {parent_frame} → {child_frame} to update",
                parent_frame=parent_frame,
                child_frame=child_frame,
            )
        translation = (
            x if x is not None else existing.translation[0],
            y if y is not None else existing.translation[1],
            z if z is not None else existing.translation[2],
        )

    rotation: Optional[tuple] = None
    if qx is not None or qy is not None or qz is not None or qw is not None:
        existing = tree.lookup_transform(parent_frame, child_frame)
        if existing is None:
            return _err(
                f"No transform {parent_frame} → {child_frame} to update",
                parent_frame=parent_frame,
                child_frame=child_frame,
            )
        rotation = (
            qx if qx is not None else existing.rotation[0],
            qy if qy is not None else existing.rotation[1],
            qz if qz is not None else existing.rotation[2],
            qw if qw is not None else existing.rotation[3],
        )

    updated = tree.update_transform(parent_frame, child_frame, translation, rotation)
    if not updated:
        return _err(
            f"No transform {parent_frame} → {child_frame} to update",
            parent_frame=parent_frame,
            child_frame=child_frame,
        )
    return _ok(
        parent_frame=parent_frame,
        child_frame=child_frame,
        updated=True,
    )


def tf_visualize() -> str:
    """Return an ASCII art visualization of the TF tree."""
    tree = get_tf_tree()
    return _ok(tree=tf_get_tree_dict(), visualization=tree.visualize())


def tf_get_tree_dict() -> Any:
    """Helper: return the tree dict (not JSON) for internal use."""
    return get_tf_tree().to_dict()


def tf_export(format: str = "json") -> str:
    """Export the TF tree to JSON or YAML.

    Args:
        format: 'json' or 'yaml' (default: 'json').
    """
    tree = get_tf_tree()
    fmt = format.strip().lower()
    if fmt == "yaml":
        content = tree.to_yaml()
        return _ok(format="yaml", content=content)
    else:
        return _ok(format="json", **tree.to_dict())


def tf_extend_robot() -> str:
    """Extend the default tree with common robot sensor frames.

    Adds: laser_link, imu_link, camera_link, wheel_odom.
    """
    tree = get_tf_tree()
    tree.setup_extended_tree()
    return _ok(
        frames=tree.get_frames(),
        transform_count=len(tree.get_all_transforms()),
        visualization=tree.visualize(),
    )


def tf_reset() -> str:
    """Reset the TF tree to the default (map → odom → base_link)."""
    reset_tf_tree()
    tree = get_tf_tree()
    return _ok(
        message="TF tree reset to default",
        frames=tree.get_frames(),
    )


def tf_stats() -> str:
    """Return detailed statistics about the TF tree."""
    tree = get_tf_tree()
    return _j(tree.stats())


def tf_validate() -> str:
    """Run integrity checks on the TF tree and report issues."""
    tree = get_tf_tree()
    issues = tree.validate()
    return _ok(
        valid=len(issues) == 0,
        issues=issues,
        stats=tree.stats(),
    )
