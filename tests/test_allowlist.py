from ros2_mcp.config import is_pub_allowed, is_service_allowed, pub_allowlist, service_allowlist
from ros2_mcp.backend.live import LiveBackend
from ros2_mcp.backend.mock import MockBackend


def test_allowlist_none_allows_all(monkeypatch):
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    assert pub_allowlist() is None
    assert is_pub_allowed("/anything") is True


def test_allowlist_blocks(monkeypatch):
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST", "/cmd_vel,/turtle1/cmd_vel")
    assert is_pub_allowed("/cmd_vel") is True
    assert is_pub_allowed("/secret") is False
    live = LiveBackend()
    r = live.topic_pub("/not_allowed", "std_msgs/msg/String", {"data": "x"})
    assert r["ok"] is False
    assert "allowlist" in r


def test_service_allowlist_none_allows_all(monkeypatch):
    monkeypatch.delenv("ROS2_MCP_SERVICE_ALLOWLIST", raising=False)
    assert service_allowlist() is None
    assert is_service_allowed("/spawn") is True


def test_service_allowlist_blocks_mock(monkeypatch):
    monkeypatch.setenv("ROS2_MCP_SERVICE_ALLOWLIST", "/spawn,/clear")
    assert service_allowlist() == ["/spawn", "/clear"]
    assert is_service_allowed("spawn") is True
    assert is_service_allowed("/kill") is False

    mock = MockBackend()
    blocked = mock.service_call("/kill", "turtlesim/srv/Kill", {"name": "turtle1"})
    assert blocked["ok"] is False
    assert "ROS2_MCP_SERVICE_ALLOWLIST" in blocked["error"]
    assert blocked["allowlist"] == ["/spawn", "/clear"]

    allowed = mock.service_call("/spawn", "turtlesim/srv/Spawn", {"name": "safe"})
    assert allowed["ok"] is True


def test_service_allowlist_blocks_live_before_ros2_call(monkeypatch):
    monkeypatch.setenv("ROS2_MCP_SERVICE_ALLOWLIST", "/spawn")
    live = LiveBackend()
    blocked = live.service_call("/kill", "turtlesim/srv/Kill", {"name": "turtle1"})
    assert blocked["ok"] is False
    assert "ROS2_MCP_SERVICE_ALLOWLIST" in blocked["error"]
    assert blocked["allowlist"] == ["/spawn"]


def test_mock_pub_allowlist_blocks(monkeypatch):
    """Mock backend topic_pub should respect pub allowlist."""
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST", "/cmd_vel,/turtle1/cmd_vel")
    mock = MockBackend()
    mock.seed_demo()
    
    # Blocked topic
    r = mock.topic_pub("/secret", "std_msgs/msg/String", {"data": "x"})
    assert r["ok"] is False
    assert "ROS2_MCP_PUB_ALLOWLIST" in r["error"]
    assert r.get("allowlist") is not None
    
    # Allowed topic
    r = mock.topic_pub("/cmd_vel", "geometry_msgs/msg/Twist", {"linear": {"x": 1.0}, "angular": {"z": 0.0}})
    assert r["ok"] is True


def test_mock_pub_allowlist_none_allows_all(monkeypatch):
    """With no allowlist set, all publishes should be allowed."""
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST_FILE", raising=False)
    mock = MockBackend()
    mock.seed_demo()
    r = mock.topic_pub("/anything", "std_msgs/msg/String", {"data": "hello"})
    assert r["ok"] is True


def test_file_based_allowlist(monkeypatch, tmp_path):
    """File-based allowlist should be read correctly."""
    from ros2_mcp.config import pub_allowlist, is_pub_allowed
    
    allowlist_file = tmp_path / "allowlist.txt"
    allowlist_file.write_text("# comments\n/cmd_vel\n/turtle1/cmd_vel\n\n/odom\n")
    
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST_FILE", str(allowlist_file))
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    
    allowed = pub_allowlist()
    assert allowed is not None
    assert "/cmd_vel" in allowed
    assert "/turtle1/cmd_vel" in allowed
    assert "/odom" in allowed
    
    assert is_pub_allowed("/cmd_vel") is True
    assert is_pub_allowed("/odom") is True
    assert is_pub_allowed("/secret") is False


def test_write_default_allowlist(tmp_path):
    """write_default_allowlist should create a valid file."""
    from ros2_mcp.config import write_default_allowlist
    
    path = tmp_path / "my_allowlist.txt"
    result = write_default_allowlist(str(path))
    assert result == str(path)
    assert path.exists()
    content = path.read_text()
    assert "/cmd_vel" in content
    assert "/turtle1/cmd_vel" in content
    assert "#" in content
