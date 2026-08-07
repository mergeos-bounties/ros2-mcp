from __future__ import annotations

import os
from typing import Literal

Mode = Literal["mock", "live"]


def get_mode() -> Mode:
    raw = (os.environ.get("ROS2_MCP_MODE") or "mock").strip().lower()
    return "live" if raw == "live" else "mock"


def set_mode(mode: str) -> Mode:
    m: Mode = "live" if mode.strip().lower() == "live" else "mock"
    os.environ["ROS2_MCP_MODE"] = m
    return m


def ros2_bin() -> str:
    return os.environ.get("ROS2_MCP_ROS2_BIN") or "ros2"


def domain_id() -> str:
    return os.environ.get("ROS2_MCP_DOMAIN_ID") or os.environ.get("ROS_DOMAIN_ID") or "0"


def pub_allowlist() -> list[str] | None:
    """Optional live-mode publish allowlist.

    Priority: file > env var.
    - File: ``ROS2_MCP_PUB_ALLOWLIST_FILE`` (one topic per line, # comments).
    - Env: ``ROS2_MCP_PUB_ALLOWLIST=/cmd_vel,/turtle1/cmd_vel`` (comma-separated).
    Empty / unset -> all topics allowed.
    """
    # 1. Check file-based allowlist
    file_path = os.environ.get("ROS2_MCP_PUB_ALLOWLIST_FILE", "").strip()
    if file_path:
        if os.path.isfile(file_path):
            with open(file_path, "r", encoding="utf-8") as fh:
                topics = [
                    line.strip()
                    for line in fh
                    if line.strip() and not line.strip().startswith("#")
                ]
            if topics:
                return topics
    # 2. Check env var
    raw = (os.environ.get("ROS2_MCP_PUB_ALLOWLIST") or "").strip()
    if not raw:
        return None
    return [p.strip() for p in raw.split(",") if p.strip()]


def service_allowlist() -> list[str] | None:
    """Optional service-call allowlist for mock and live modes.

    Env ``ROS2_MCP_SERVICE_ALLOWLIST=/spawn,/clear`` (comma-separated).
    Empty / unset → all services allowed.
    """
    raw = (os.environ.get("ROS2_MCP_SERVICE_ALLOWLIST") or "").strip()
    if not raw:
        return None
    return [p.strip() for p in raw.split(",") if p.strip()]


def _matches_name_allowlist(name: str, allow: list[str]) -> bool:
    candidate = name.strip()
    allowed = {item.strip() for item in allow if item.strip()}
    if not candidate:
        return False
    variants = {candidate}
    if candidate.startswith("/"):
        variants.add(candidate.lstrip("/"))
    else:
        variants.add(f"/{candidate}")
    return bool(variants & allowed)


def is_pub_allowed(topic: str) -> bool:
    allow = pub_allowlist()
    if allow is None:
        return True
    return _matches_name_allowlist(topic, allow)


def is_service_allowed(service: str) -> bool:
    allow = service_allowlist()
    if allow is None:
        return True
    return _matches_name_allowlist(service, allow)



def write_default_allowlist(path: str | None = None) -> str:
    """Write a default safety allowlist file for common ROS2 topics.
    
    Args:
        path: Output path. Defaults to ``./ros2_mcp_pub_allowlist.txt`` in CWD.
    
    Returns:
        Path to the written file.
    """
    target = path or os.path.join(os.getcwd(), "ros2_mcp_pub_allowlist.txt")
    defaults = [
        "# ROS2 MCP publish allowlist - one topic per line",
        "# Lines starting with # are ignored",
        "",
        "/cmd_vel",
        "/turtle1/cmd_vel",
        "/turtle1/pose",
        "/initialpose",
        "/goal_pose",
    ]
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(chr(10).join(defaults) + chr(10))
    return target
