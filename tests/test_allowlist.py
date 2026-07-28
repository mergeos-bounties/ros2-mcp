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

# --- Mock backend topic_pub allowlist checks ---

def test_mock_topic_pub_allowlist_blocks(monkeypatch):
    """Mock topic_pub should block disallowed topics."""
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST", "/cmd_vel")
    mock = MockBackend()
    r = mock.topic_pub("/secret", "std_msgs/msg/String", {"data": "x"})
    assert r["ok"] is False
    assert "not in ROS2_MCP_PUB_ALLOWLIST" in r["error"]
    assert r["allowlist"] == ["/cmd_vel"]


def test_mock_topic_pub_allowlist_allows(monkeypatch):
    """Mock topic_pub should allow listed topics."""
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST", "/cmd_vel,/scan")
    mock = MockBackend()
    r = mock.topic_pub("/cmd_vel", "geometry_msgs/msg/Twist", {"linear": {"x": 1.0}})
    assert r["ok"] is True


def test_mock_topic_pub_allowlist_none_allows_all(monkeypatch):
    """No allowlist → all topics allowed in mock mode."""
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    mock = MockBackend()
    r = mock.topic_pub("/anything", "std_msgs/msg/String", {"data": "x"})
    assert r["ok"] is True


# --- File-based allowlist ---

def test_file_allowlist_env_takes_priority(monkeypatch, tmp_path):
    """Env var takes priority over file."""
    allow_file = tmp_path / ".ros2_mcp_pub_allowlist"
    allow_file.write_text("/from_file")
    
    monkeypatch.setenv("ROS2_MCP_PUB_ALLOWLIST", "/from_env")
    monkeypatch.chdir(tmp_path)
    
    from ros2_mcp.config import pub_allowlist
    al = pub_allowlist()
    assert al == ["/from_env"]


def test_file_allowlist_fallback(monkeypatch, tmp_path):
    """File-based allowlist used when env is empty."""
    allow_file = tmp_path / ".ros2_mcp_pub_allowlist"
    allow_file.write_text("/topic_a\n/topic_b\n# comment\n/topic_c")
    
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    monkeypatch.chdir(tmp_path)
    
    from ros2_mcp.config import pub_allowlist
    al = pub_allowlist()
    assert al == ["/topic_a", "/topic_b", "/topic_c"]


def test_file_allowlist_empty_file_returns_none(monkeypatch, tmp_path):
    """Empty file returns None (all allowed)."""
    allow_file = tmp_path / ".ros2_mcp_pub_allowlist"
    allow_file.write_text("")
    
    monkeypatch.delenv("ROS2_MCP_PUB_ALLOWLIST", raising=False)
    monkeypatch.chdir(tmp_path)
    
    from ros2_mcp.config import pub_allowlist
    assert pub_allowlist() is None


def test_file_service_allowlist_fallback(monkeypatch, tmp_path):
    """File-based service allowlist with fallback."""
    svc_file = tmp_path / ".ros2_mcp_service_allowlist"
    svc_file.write_text("/spawn\n/clear")
    
    monkeypatch.delenv("ROS2_MCP_SERVICE_ALLOWLIST", raising=False)
    monkeypatch.chdir(tmp_path)
    
    from ros2_mcp.config import service_allowlist
    al = service_allowlist()
    assert al == ["/spawn", "/clear"]
