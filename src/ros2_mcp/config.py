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

    Env ``ROS2_MCP_PUB_ALLOWLIST=/cmd_vel,/turtle1/cmd_vel`` (comma-separated).
    Falls back to file ``.ros2_mcp_pub_allowlist`` (one topic per line).
    Empty / unset → all topics allowed.
    """
    raw = (os.environ.get("ROS2_MCP_PUB_ALLOWLIST") or "").strip()
    if raw:
        return [p.strip() for p in raw.split(",") if p.strip()]
    return pub_allowlist_file()


def service_allowlist() -> list[str] | None:
    """Optional service-call allowlist for mock and live modes.

    Env ``ROS2_MCP_SERVICE_ALLOWLIST=/spawn,/clear`` (comma-separated).
    Falls back to file ``.ros2_mcp_service_allowlist`` (one service per line).
    Empty / unset → all services allowed.
    """
    raw = (os.environ.get("ROS2_MCP_SERVICE_ALLOWLIST") or "").strip()
    if raw:
        return [p.strip() for p in raw.split(",") if p.strip()]
    return service_allowlist_file()

def _allowlist_from_file(env_var: str, filename: str) -> list[str] | None:
    """Read allowlist from file if env var is not set.
    
    Checks for ``<filename>`` in the current directory, then
    ``~/.ros2_mcp/<filename>``.
    """
    import pathlib
    
    candidates = [
        pathlib.Path(filename),
        pathlib.Path.home() / ".ros2_mcp" / filename,
    ]
    for path in candidates:
        try:
            if path.is_file():
                text = path.read_text().strip()
                if text:
                    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
        except OSError:
            continue
    return None


def pub_allowlist_file() -> list[str] | None:
    """File-based publish allowlist (``.ros2_mcp_pub_allowlist`` or ``~/.ros2_mcp/.ros2_mcp_pub_allowlist``).
    
    Used when ``ROS2_MCP_PUB_ALLOWLIST`` env var is not set.
    """
    return _allowlist_from_file("ROS2_MCP_PUB_ALLOWLIST", ".ros2_mcp_pub_allowlist")


def service_allowlist_file() -> list[str] | None:
    """File-based service allowlist (``.ros2_mcp_service_allowlist`` or ``~/.ros2_mcp/.ros2_mcp_service_allowlist``).
    
    Used when ``ROS2_MCP_SERVICE_ALLOWLIST`` env var is not set.
    """
    return _allowlist_from_file("ROS2_MCP_SERVICE_ALLOWLIST", ".ros2_mcp_service_allowlist")


def _resolve_allowlist(
    env_var: str,
    env_fn: callable,
    file_fn: callable,
) -> list[str] | None:
    """Resolve allowlist from env var, then file fallback."""
    if os.environ.get(env_var, "").strip():
        return env_fn()
    return file_fn() or env_fn()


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
