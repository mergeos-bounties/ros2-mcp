"""Test GID and QoS detail extraction from verbose topic info."""
from __future__ import annotations

from pathlib import Path

from ros2_mcp.backend.parsers import parse_topic_info_verbose


def test_gid_extraction() -> None:
    """Verify GID fields are extracted from endpoint blocks."""
    raw = (Path(__file__).resolve().parents[1] / "examples" / "topic_info_verbose.txt").read_text(
        encoding="utf-8"
    )
    info = parse_topic_info_verbose(raw)
    publishers = info.get("publishers", [])
    assert len(publishers) == 1
    assert publishers[0].get("gid") == "01.0f.00.00"
    
    subscriptions = info.get("subscriptions", [])
    assert len(subscriptions) >= 1
    assert subscriptions[0].get("gid") == "02.0f.00.00"


def test_qos_details_extraction() -> None:
    """Verify QoS details are extracted as structured dict."""
    raw = (Path(__file__).resolve().parents[1] / "examples" / "topic_info_verbose.txt").read_text(
        encoding="utf-8"
    )
    info = parse_topic_info_verbose(raw)
    publishers = info.get("publishers", [])
    qos = publishers[0].get("qos_details", {})
    assert qos.get("reliability") == "RELIABLE"
    assert qos.get("durability") == "VOLATILE"


def test_lidar_fixture() -> None:
    """Verify lidar fixture parsing with multiple publishers."""
    raw = (Path(__file__).resolve().parents[1] / "examples" / "topic_info_verbose_lidar.txt").read_text(
        encoding="utf-8"
    )
    info = parse_topic_info_verbose(raw, topic="/scan")
    assert info["name"] == "/scan"
    assert info["type"] == "sensor_msgs/msg/LaserScan"
    assert info["publisher_count"] == 2
    assert info["subscription_count"] == 1
    assert len(info["publishers"]) == 2
    # Check GIDs
    gids = {p.get("gid") for p in info["publishers"]}
    assert "01.0f.a3.c1" in gids
    assert "01.0f.a3.c2" in gids
    # Check QoS
    lidar_qos = info["publishers"][0].get("qos_details", {})
    assert lidar_qos.get("reliability") == "BEST_EFFORT"
