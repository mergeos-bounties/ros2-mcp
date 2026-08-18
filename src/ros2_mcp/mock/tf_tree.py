"""Mock TF Tree implementation for ros2-mcp."""

from typing import Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class MockTransform:
    """Represents a transform between two frames."""
    parent: str
    child: str
    translation: Dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 0.0, "z": 0.0})
    rotation: Dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0})


class MockTFTree:
    """In-memory representation of a ROS 2 TF tree."""

    def __init__(self):
        self.transforms: Dict[str, MockTransform] = {}
        self._build_default_tree()

    def _build_default_tree(self) -> None:
        """Build the default map -> odom -> base_link tree."""
        self.add_transform("map", "odom")
        self.add_transform("odom", "base_link")

    def add_transform(self, parent: str, child: str, 
                      translation: Optional[Dict[str, float]] = None,
                      rotation: Optional[Dict[str, float]] = None) -> None:
        """Add a transform to the tree."""
        t = MockTransform(parent=parent, child=child)
        if translation:
            t.translation = translation
        if rotation:
            t.rotation = rotation
        self.transforms[child] = t

    def get_tree(self) -> List[Dict]:
        """Get the full tree as a list of edges."""
        return [
            {
                "parent": t.parent,
                "child": t.child,
                "translation": t.translation,
                "rotation": t.rotation,
            }
            for t in self.transforms.values()
        ]

    def get_chain(self, target_frame: str, source_frame: str = "map") -> List[str]:
        """Get the chain of frames from source to target."""
        # Build parent map
        parent_map = {t.child: t.parent for t in self.transforms.values()}
        
        # Walk from target up to source
        chain = [target_frame]
        current = target_frame
        while current in parent_map and current != source_frame:
            current = parent_map[current]
            chain.append(current)
            if current == source_frame:
                break
        
        return list(reversed(chain))

    def to_yaml(self) -> str:
        """Export tree as YAML string (similar to ros2 tf2_echo output)."""
        lines = ["transforms:"]
        for t in self.transforms.values():
            lines.append(f"  - parent: {t.parent}")
            lines.append(f"    child: {t.child}")
            lines.append(f"    translation:")
            lines.append(f"      x: {t.translation['x']}")
            lines.append(f"      y: {t.translation['y']}")
            lines.append(f"      z: {t.translation['z']}")
            lines.append(f"    rotation:")
            lines.append(f"      x: {t.rotation['x']}")
            lines.append(f"      y: {t.rotation['y']}")
            lines.append(f"      z: {t.rotation['z']}")
            lines.append(f"      w: {t.rotation['w']}")
        return "\n".join(lines)


# Global instance for mock mode
_mock_tf_tree: Optional[MockTFTree] = None


def get_mock_tf_tree() -> MockTFTree:
    """Get or create the global mock TF tree instance."""
    global _mock_tf_tree
    if _mock_tf_tree is None:
        _mock_tf_tree = MockTFTree()
    return _mock_tf_tree
