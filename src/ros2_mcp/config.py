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
    """Optional publish allowlist.

    Env ``ROS2_MCP_PUB_ALLOWLIST`` can be:
    - A comma-separated list of allowed topics (e.g., "/cmd_vel,/turtle1/cmd_vel").
    - A path to a file containing one allowed topic per line.
    
    If unset, will also look for a "ros2_mcp_pub_allowlist.txt" file in the current working directory.
    Empty / unset / file not found → all topics allowed.
    """
    raw = (os.environ.get("ROS2_MCP_PUB_ALLOWLIST") or "").strip()
    if not raw:
        # Fallback to default safety file if it exists
        default_file = "ros2_mcp_pub_allowlist.txt"
        if os.path.exists(default_file):
            try:
                with open(default_file, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
                    return [p.strip() for p in lines if p.strip() and not p.strip().startswith("#")]
            except Exception:
                pass
        return None
    
    # If raw is a file path and exists, read from it
    if os.path.exists(raw):
        try:
            with open(raw, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
                return [p.strip() for p in lines if p.strip() and not p.strip().startswith("#")]
        except Exception:
            pass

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
