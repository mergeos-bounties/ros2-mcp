"""Tests for the mock TF tree tool."""

import pytest
from ros2_mcp.mock.tf_tree import MockTFTree, get_mock_tf_tree
from ros2_mcp.tools.tf_tree import handle_get_tf_tree


class TestMockTFTree:
    """Tests for MockTFTree class."""

    def test_default_tree_structure(self):
        """Test that default tree has map->odom->base_link."""
        tree = MockTFTree()
        edges = tree.get_tree()
        
        assert len(edges) == 2
        parent_child = {(e["parent"], e["child"]) for e in edges}
        assert ("map", "odom") in parent_child
        assert ("odom", "base_link") in parent_child

    def test_get_chain(self):
        """Test getting frame chain."""
        tree = MockTFTree()
        chain = tree.get_chain("base_link", "map")
        assert chain == ["map", "odom", "base_link"]

    def test_add_transform(self):
        """Test adding custom transforms."""
        tree = MockTFTree()
        tree.add_transform("base_link", "camera_link")
        edges = tree.get_tree()
        assert len(edges) == 3
        parent_child = {(e["parent"], e["child"]) for e in edges}
        assert ("base_link", "camera_link") in parent_child

    def test_to_yaml(self):
        """Test YAML output format."""
        tree = MockTFTree()
        yaml_str = tree.to_yaml()
        assert "transforms:" in yaml_str
        assert "parent: map" in yaml_str
        assert "child: odom" in yaml_str
        assert "parent: odom" in yaml_str
        assert "child: base_link" in yaml_str


class TestTFTreeTool:
    """Tests for the MCP tool handler."""

    @pytest.mark.asyncio
    async def test_handle_get_tf_tree(self):
        """Test the tool handler returns correct structure."""
        result = await handle_get_tf_tree({})
        
        assert "content" in result
        assert len(result["content"]) == 1
        assert result["content"][0]["type"] == "text"
        text = result["content"][0]["text"]
        assert "transforms:" in text
        assert "parent: map" in text
        assert "child: odom" in text
        assert "parent: odom" in text
        assert "child: base_link" in text

    @pytest.mark.asyncio
    async def test_global_instance_consistency(self):
        """Test that global instance returns consistent data."""
        tree1 = get_mock_tf_tree()
        tree2 = get_mock_tf_tree()
        assert tree1 is tree2
        
        result = await handle_get_tf_tree({})
        text = result["content"][0]["text"]
        assert "map" in text and "odom" in text and "base_link" in text
