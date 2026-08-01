"""Offline mock ROS2 graph for AI tools without a ROS install."""

from __future__ import annotations

import math
import time
from copy import deepcopy
from typing import Any

from ros2_mcp.config import is_service_allowed, service_allowlist


class MockBackend:
    name = "mock"

    def __init__(self) -> None:
        self._t0 = time.time()
        self.seed_demo()

    def seed_demo(self, profile: str = "default") -> dict[str, Any]:
        if profile == "fleet":
            return self._seed_fleet()
        self._topics: dict[str, dict[str, Any]] = {
            "/turtle1/cmd_vel": {
                "type": "geometry_msgs/msg/Twist",
                "publishers": ["/teleop_twist_keyboard"],
                "subscribers": ["/turtlesim"],
            },
            "/turtle1/pose": {
                "type": "turtlesim/msg/Pose",
                "publishers": ["/turtlesim"],
                "subscribers": ["/pose_logger"],
            },
            "/turtle1/color_sensor": {
                "type": "turtlesim/msg/Color",
                "publishers": ["/turtlesim"],
                "subscribers": [],
            },
            "/clock": {
                "type": "rosgraph_msgs/msg/Clock",
                "publishers": ["/mock_clock"],
                "subscribers": [],
            },
            "/scan": {
                "type": "sensor_msgs/msg/LaserScan",
                "publishers": ["/mock_lidar"],
                "subscribers": ["/slam_toolbox"],
            },
            "/cmd_vel": {
                "type": "geometry_msgs/msg/Twist",
                "publishers": ["/nav2_controller"],
                "subscribers": ["/diff_drive_controller"],
            },
            "/odom": {
                "type": "nav_msgs/msg/Odometry",
                "publishers": ["/diff_drive_controller"],
                "subscribers": ["/ekf_node"],
            },
            "/tf": {
                "type": "tf2_msgs/msg/TFMessage",
                "publishers": ["/robot_state_publisher"],
                "subscribers": [],
            },
        }
        self._nodes = {
            "/turtlesim": {
                "publishers": ["/turtle1/pose", "/turtle1/color_sensor"],
                "subscribers": ["/turtle1/cmd_vel"],
                "services": ["/spawn", "/kill", "/clear", "/reset"],
            },
            "/teleop_twist_keyboard": {
                "publishers": ["/turtle1/cmd_vel", "/cmd_vel"],
                "subscribers": [],
                "services": [],
            },
            "/mock_lidar": {
                "publishers": ["/scan"],
                "subscribers": [],
                "services": [],
            },
            "/diff_drive_controller": {
                "publishers": ["/odom"],
                "subscribers": ["/cmd_vel"],
                "services": [],
            },
            "/robot_state_publisher": {
                "publishers": ["/tf"],
                "subscribers": [],
                "services": [],
            },
        }
        self._services: dict[str, dict[str, Any]] = {
            "/spawn": {"type": "turtlesim/srv/Spawn"},
            "/kill": {"type": "turtlesim/srv/Kill"},
            "/clear": {"type": "std_srvs/srv/Empty"},
            "/reset": {"type": "std_srvs/srv/Empty"},
            "/turtle1/set_pen": {"type": "turtlesim/srv/SetPen"},
        }
        self._params: dict[str, dict[str, Any]] = {
            "/turtlesim": {
                "background_r": 69,
                "background_g": 86,
                "background_b": 255,
                "qos_overrides./parameter_events.publisher.depth": 1000,
            },
            "/diff_drive_controller": {
                "wheel_separation": 0.3,
                "wheel_radius": 0.05,
                "publish_rate": 50.0,
            },
        }
        # message buffers: topic -> list of {stamp, data}
        self._buf: dict[str, list[dict[str, Any]]] = {t: [] for t in self._topics}
        self._pose = {"x": 5.5, "y": 5.5, "theta": 0.0, "linear_velocity": 0.0, "angular_velocity": 0.0}
        self._tf_frames: list[dict[str, Any]] = [
            {"parent": "map", "child": "odom", "xyz": [0.0, 0.0, 0.0], "rpy": [0, 0, 0]},
            {"parent": "odom", "child": "base_link", "xyz": [0.0, 0.0, 0.0], "rpy": [0, 0, 0]},
            {"parent": "base_link", "child": "laser_link", "xyz": [0.1, 0.0, 0.15], "rpy": [0, 0, 0]},
            {"parent": "base_link", "child": "imu_link", "xyz": [0.0, 0.0, 0.05], "rpy": [0, 0, 0]},
        ]
        self._push(
            "/turtle1/pose",
            {"x": self._pose["x"], "y": self._pose["y"], "theta": self._pose["theta"]},
        )
        self._push(
            "/scan",
            {
                "angle_min": -math.pi,
                "angle_max": math.pi,
                "ranges": [3.0 + 0.1 * math.sin(i) for i in range(36)],
            },
        )
        return {"ok": True, "mode": "mock", "topics": list(self._topics), "nodes": list(self._nodes)}

    def _seed_fleet(self) -> dict[str, Any]:
        """Seed a 3-robot fleet graph: robot0/robot1/robot2 with cmd_vel + odom namespaces.

        Each robot gets its own namespaced topics (/robotN/cmd_vel, /robotN/odom,
        /robotN/scan, /robotN/tf), nodes, and diff-drive params. The three robots
        differ by their diff-drive wheel_radius and grid offset (3 diffs).
        """
        self._topics = {}
        self._nodes = {}
        self._services = {}
        self._params = {}
        self._pose = {"x": 0.0, "y": 0.0, "theta": 0.0, "linear_velocity": 0.0, "angular_velocity": 0.0}
        fleet_offsets = [(0.0, 0.0), (3.0, 0.0), (0.0, 3.0)]
        for i in range(3):
            r = f"robot{i}"
            ox, oy = fleet_offsets[i]
            self._topics[f"/{r}/cmd_vel"] = {
                "type": "geometry_msgs/msg/Twist",
                "publishers": [f"/{r}/controller"],
                "subscribers": [f"/{r}/diff_drive"],
            }
            self._topics[f"/{r}/odom"] = {
                "type": "nav_msgs/msg/Odometry",
                "publishers": [f"/{r}/diff_drive"],
                "subscribers": [f"/{r}/ekf"],
            }
            self._topics[f"/{r}/scan"] = {
                "type": "sensor_msgs/msg/LaserScan",
                "publishers": [f"/{r}/lidar"],
                "subscribers": [f"/{r}/slam"],
            }
            self._topics[f"/{r}/tf"] = {
                "type": "tf2_msgs/msg/TFMessage",
                "publishers": [f"/{r}/robot_state_publisher"],
                "subscribers": [],
            }
            self._nodes[f"/{r}/controller"] = {"publishers": [f"/{r}/cmd_vel"], "subscribers": [], "services": []}
            self._nodes[f"/{r}/diff_drive"] = {"publishers": [f"/{r}/odom"], "subscribers": [f"/{r}/cmd_vel"], "services": []}
            self._nodes[f"/{r}/lidar"] = {"publishers": [f"/{r}/scan"], "subscribers": [], "services": []}
            self._nodes[f"/{r}/robot_state_publisher"] = {"publishers": [f"/{r}/tf"], "subscribers": [], "services": []}
            self._params[f"/{r}/diff_drive"] = {
                "wheel_separation": 0.3,
                "wheel_radius": round(0.05 + i * 0.01, 2),  # 3 diffs: 0.05, 0.06, 0.07
                "odom_frame": f"{r}/odom",
                "base_frame": f"{r}/base_link",
                "offset_x": ox,
                "offset_y": oy,
            }
        self._buf = {t: [] for t in self._topics}
        self._tf_frames: list[dict[str, Any]] = [
            {"parent": "map", "child": "odom", "xyz": [0.0, 0.0, 0.0], "rpy": [0, 0, 0]},
        ]
        for i in range(3):
            r = f"robot{i}"
            self._push(f"/{r}/odom", {"pose": {"x": 0.0, "y": 0.0, "theta": 0.0}, "twist": {"linear_x": 0.0, "angular_z": 0.0}})
            self._push(f"/{r}/scan", {"angle_min": -math.pi, "angle_max": math.pi, "ranges": [3.0] * 36})
        return {"ok": True, "mode": "mock", "profile": "fleet", "robots": 3, "topics": list(self._topics), "nodes": list(self._nodes)}

    def _stamp(self) -> float:
        return round(time.time() - self._t0, 3)

    def _push(self, topic: str, data: dict[str, Any]) -> None:
        if topic not in self._buf:
            self._buf[topic] = []
        self._buf[topic].append({"stamp": self._stamp(), "data": data})
        if len(self._buf[topic]) > 50:
            self._buf[topic] = self._buf[topic][-50:]

    def doctor(self) -> dict[str, Any]:
        actions = getattr(self, "_actions", None)
        n_actions = len(actions) if actions is not None else 0
        return {
            "ok": True,
            "mode": "mock",
            "ros2_required": False,
            "message": "Mock backend active — no ROS2 install needed",
            "topics": len(self._topics),
            "nodes": len(self._nodes),
            "services": len(self._services),
            "actions": n_actions,
            "graph_summary": {
                "topics": len(self._topics),
                "nodes": len(self._nodes),
                "services": len(self._services),
                "actions": n_actions,
            },
            "sim_time_sec": round(time.time() - self._t0, 3),
            "clock_source": "mock_steady",
            "namespace_count": self._namespace_count(),
            "topic_type_count": len({m.get("type") for m in self._topics.values()}),
            "tf_frame_count": self._tf_frame_count(),
            "publish_allowlist_size": len(self._pub_allowlist_names()),
            "action_count": n_actions,
            "service_count": len(self._services),
            "buffered_messages": sum(len(v) for v in self._buf.values()),
            "buffer_topics": len(self._buf),
            "peer_count": len(self._nodes),
            "backend_name": "mock",
            "mock_profile": getattr(self, "_profile", "default"),
            "qos_summary": {
                "reliable": 3,
                "best_effort": 1,
                "depth_default": 10,
            },
        }

    def _namespace_count(self) -> int:
        ns: set[str] = set()
        for name in self._nodes:
            parts = str(name).strip("/").split("/")
            if len(parts) >= 2:
                ns.add(parts[0])
        return max(1, len(ns))

    def _tf_frame_count(self) -> int:
        """Synthetic TF frame inventory for mock doctor (map/odom/base + sensors)."""
        frames = {"map", "odom", "base_link", "laser", "camera_link"}
        for name in self._nodes:
            if "camera" in str(name):
                frames.add("camera_optical")
            if "lidar" in str(name) or "scan" in str(name):
                frames.add("lidar_link")
        return len(frames)

    def _pub_allowlist_names(self) -> set[str]:
        try:
            from ros2_mcp.config import pub_allowlist

            return set(pub_allowlist() or [])
        except Exception:  # noqa: BLE001
            return set()

    def list_topics(self) -> list[dict[str, Any]]:
        return [{"name": n, "type": m["type"]} for n, m in sorted(self._topics.items())]

    def topic_info(self, topic: str) -> dict[str, Any]:
        if topic not in self._topics:
            return {"ok": False, "error": f"unknown topic {topic}"}
        meta = self._topics[topic]
        return {
            "ok": True,
            "name": topic,
            "type": meta["type"],
            "publishers": meta["publishers"],
            "subscribers": meta["subscribers"],
            "buffered": len(self._buf.get(topic, [])),
        }

    def topic_echo(self, topic: str, count: int = 1) -> list[dict[str, Any]]:
        if topic not in self._topics:
            return [{"error": f"unknown topic {topic}"}]
        # refresh synthetic pose/scan
        if topic == "/turtle1/pose":
            self._push("/turtle1/pose", deepcopy(self._pose))
        if topic == "/scan":
            t = self._stamp()
            self._push(
                "/scan",
                {
                    "angle_min": -math.pi,
                    "angle_max": math.pi,
                    "ranges": [2.5 + math.sin(t + i * 0.2) for i in range(36)],
                },
            )
        if topic == "/clock":
            self._push("/clock", {"sec": int(self._stamp()), "nanosec": 0})
        buf = self._buf.get(topic, [])
        if not buf:
            return [{"stamp": self._stamp(), "data": {}, "note": "no messages yet"}]
        n = max(1, min(count, 20))
        return list(reversed(buf[-n:]))

    def topic_hz(self, topic: str | None = None) -> dict[str, Any]:
        """Return deterministic parsed ``ros2 topic hz`` output for mock mode."""
        from ros2_mcp.backend.parsers import parse_topic_hz

        raw = """
        average rate: 10.012
          min: 0.098s max: 0.105s std dev: 0.002s window: 50
        topic: /scan
        average rate: 15.004
          min: 0.065s max: 0.068s std dev: 0.001s window: 80
        topic: /odom
        """
        parsed = parse_topic_hz(raw, topic=topic)
        if topic and not parsed["topics"]:
            return {
                "ok": False,
                "mode": "mock",
                "topic": topic,
                "error": f"no mock topic hz sample for {topic}",
                "topic_count": 0,
                "topics": [],
            }
        return {"mode": "mock", **parsed}

    def topic_pub(
        self,
        topic: str,
        msg_type: str,
        data: dict[str, Any],
        times: int = 1,
    ) -> dict[str, Any]:
        if topic not in self._topics:
            self._topics[topic] = {
                "type": msg_type,
                "publishers": ["/ros2_mcp"],
                "subscribers": [],
            }
            self._buf[topic] = []
        else:
            if msg_type and self._topics[topic]["type"] != msg_type:
                # allow override note
                pass
        n = max(1, min(times, 100))
        for _ in range(n):
            self._push(topic, data)
        # integrate cmd_vel-like messages into turtle pose
        if topic in ("/turtle1/cmd_vel", "/cmd_vel"):
            lin = float(data.get("linear", {}).get("x", data.get("linear_x", 0.0)) or 0.0)
            ang = float(data.get("angular", {}).get("z", data.get("angular_z", 0.0)) or 0.0)
            dt = 0.1
            self._pose["theta"] += ang * dt
            self._pose["x"] += lin * math.cos(self._pose["theta"]) * dt
            self._pose["y"] += lin * math.sin(self._pose["theta"]) * dt
            self._pose["linear_velocity"] = lin
            self._pose["angular_velocity"] = ang
            self._push("/turtle1/pose", deepcopy(self._pose))
            self._push("/odom", {"pose": deepcopy(self._pose), "twist": {"linear_x": lin, "angular_z": ang}})
        return {"ok": True, "topic": topic, "type": msg_type, "published": n, "last": data}

    def list_nodes(self) -> list[str]:
        return sorted(self._nodes.keys())

    def node_info(self, node: str) -> dict[str, Any]:
        if node not in self._nodes:
            # allow without leading slash
            alt = node if node.startswith("/") else f"/{node}"
            if alt not in self._nodes:
                return {"ok": False, "error": f"unknown node {node}"}
            node = alt
        info = self._nodes[node]
        return {"ok": True, "name": node, **info}

    def list_services(self) -> list[dict[str, Any]]:
        return [{"name": n, "type": m["type"]} for n, m in sorted(self._services.items())]

    def service_call(
        self,
        service: str,
        srv_type: str,
        request: dict[str, Any],
    ) -> dict[str, Any]:
        if not is_service_allowed(service):
            return {
                "ok": False,
                "error": f"service {service} not in ROS2_MCP_SERVICE_ALLOWLIST",
                "allowlist": service_allowlist(),
            }
        if service not in self._services:
            return {"ok": False, "error": f"unknown service {service}"}
        if service == "/spawn":
            name = request.get("name") or f"turtle{len(self._nodes)}"
            self._nodes[f"/{name}"] = {
                "publishers": [f"/{name}/pose"],
                "subscribers": [f"/{name}/cmd_vel"],
                "services": [],
            }
            return {"ok": True, "service": service, "response": {"name": name}}
        if service in ("/clear", "/reset"):
            self.seed_demo()
            return {"ok": True, "service": service, "response": {}}
        if service == "/kill":
            return {"ok": True, "service": service, "response": {}, "request": request}
        return {"ok": True, "service": service, "type": srv_type, "request": request, "response": {"success": True}}

    def list_params(self, node: str | None = None) -> list[dict[str, Any]]:
        from ros2_mcp.backend.parsers import parse_param_list

        out: list[dict[str, Any]] = []
        nodes = [node] if node else list(self._params.keys())
        for n in nodes:
            key = n if n in self._params else (n if n.startswith("/") else f"/{n}")
            if key not in self._params:
                continue
            raw = "\n".join(f"{key}:{pname}" for pname in self._params[key])
            values = self._params[key]
            for row in parse_param_list(raw):
                out.append({**row, "value": values[row["name"]]})
        return out

    def get_param(self, node: str, name: str) -> dict[str, Any]:
        key = node if node in self._params else (node if node.startswith("/") else f"/{node}")
        if key not in self._params or name not in self._params[key]:
            return {"ok": False, "error": f"param {node}/{name} not found"}
        return {"ok": True, "node": key, "name": name, "value": self._params[key][name]}

    def set_param(self, node: str, name: str, value: Any) -> dict[str, Any]:
        key = node if node.startswith("/") else f"/{node}"
        self._params.setdefault(key, {})[name] = value
        return {"ok": True, "node": key, "name": name, "value": value}

    def graph_summary(self) -> dict[str, Any]:
        return {
            "mode": "mock",
            "topics": len(self._topics),
            "nodes": len(self._nodes),
            "services": len(self._services),
            "topic_names": sorted(self._topics.keys()),
            "node_names": sorted(self._nodes.keys()),
            "service_names": sorted(self._services.keys()),
            "turtle_pose": deepcopy(self._pose),
            "actions": [a["name"] for a in self.list_actions()],
        }

    def tf_tree(self) -> dict[str, Any]:
        """Return configurable TF tree (default: map → odom → base_link → sensors).

        Use add_tf_frame() / remove_tf_frame() / set_tf_frames() to customise.
        """
        frames_out: list[dict[str, Any]] = []
        for f in self._tf_frames:
            xyz = list(f["xyz"])
            rpy = list(f["rpy"])
            # Update dynamic pose for odom→base_link transform
            if f["parent"] == "odom" and f["child"] == "base_link":
                xyz = [self._pose["x"] - 5.5, self._pose["y"] - 5.5, 0.0]
                rpy = [0, 0, self._pose["theta"]]
            frames_out.append({"parent": f["parent"], "child": f["child"], "xyz": xyz, "rpy": rpy})
        return {
            "mode": "mock",
            "root": frames_out[0]["parent"] if frames_out else "map",
            "frames": frames_out,
            "ok": True,
        }

    def add_tf_frame(
        self,
        parent: str,
        child: str,
        xyz: list[float] | None = None,
        rpy: list[float] | None = None,
    ) -> dict[str, Any]:
        """Add a TF frame to the mock tree.

        Args:
            parent: Parent frame name.
            child: Child frame name.
            xyz: Translation [x, y, z]; defaults to [0, 0, 0].
            rpy: Rotation [roll, pitch, yaw]; defaults to [0, 0, 0].
        """
        if any(f["child"] == child for f in self._tf_frames):
            return {"ok": False, "error": f"child frame '{child}' already exists"}
        self._tf_frames.append({
            "parent": parent,
            "child": child,
            "xyz": xyz if xyz is not None else [0.0, 0.0, 0.0],
            "rpy": rpy if rpy is not None else [0.0, 0.0, 0.0],
        })
        return {"ok": True, "parent": parent, "child": child, "frame_count": len(self._tf_frames)}

    def remove_tf_frame(self, child: str) -> dict[str, Any]:
        """Remove a TF frame and all its descendants from the mock tree.

        Args:
            child: Child frame name to remove.
        """
        # Collect all descendant frames to remove
        to_remove = {child}
        changed = True
        while changed:
            changed = False
            for f in self._tf_frames:
                if f["parent"] in to_remove and f["child"] not in to_remove:
                    to_remove.add(f["child"])
                    changed = True
        removed = [f for f in self._tf_frames if f["child"] in to_remove]
        if not removed:
            return {"ok": False, "error": f"frame '{child}' not found"}
        self._tf_frames = [f for f in self._tf_frames if f["child"] not in to_remove]
        return {
            "ok": True,
            "removed": [f["child"] for f in removed],
            "frame_count": len(self._tf_frames),
        }

    def reset_tf_frames(self) -> dict[str, Any]:
        """Reset TF frames to the default tree (map → odom → base_link → sensors)."""
        self._tf_frames = [
            {"parent": "map", "child": "odom", "xyz": [0.0, 0.0, 0.0], "rpy": [0, 0, 0]},
            {"parent": "odom", "child": "base_link", "xyz": [0.0, 0.0, 0.0], "rpy": [0, 0, 0]},
            {"parent": "base_link", "child": "laser_link", "xyz": [0.1, 0.0, 0.15], "rpy": [0, 0, 0]},
            {"parent": "base_link", "child": "imu_link", "xyz": [0.0, 0.0, 0.05], "rpy": [0, 0, 0]},
        ]
        return {"ok": True, "frame_count": len(self._tf_frames), "frames": [f["child"] for f in self._tf_frames]}

    def set_tf_frames(self, frames: list[dict[str, Any]]) -> dict[str, Any]:
        """Replace all TF frames with the provided list.

        Each frame dict must have: parent, child, xyz (optional), rpy (optional).

        Args:
            frames: List of frame dicts e.g. [{\"parent\": \"map\", \"child\": \"odom\"}].
        """
        normalised: list[dict[str, Any]] = []
        for f in frames:
            normalised.append({
                "parent": str(f["parent"]),
                "child": str(f["child"]),
                "xyz": list(f.get("xyz", [0.0, 0.0, 0.0])),
                "rpy": list(f.get("rpy", [0.0, 0.0, 0.0])),
            })
        self._tf_frames = normalised
        return {"ok": True, "frame_count": len(self._tf_frames)}

    def tf_summary(self) -> dict[str, Any]:
        """Summarize the mock TF graph for quick agent inspection."""
        tree = self.tf_tree()
        transforms = tree["frames"]
        parents = {str(transform["parent"]) for transform in transforms}
        children = {str(transform["child"]) for transform in transforms}
        frames = parents | children
        roots = sorted(parents - children)
        leaves = sorted(children - parents)

        adjacency: dict[str, list[str]] = {}
        for transform in transforms:
            adjacency.setdefault(str(transform["parent"]), []).append(str(transform["child"]))
        stack = [(root, 0) for root in roots]
        visited: set[str] = set()
        max_depth = 0
        while stack:
            frame, depth = stack.pop()
            if frame in visited:
                continue
            visited.add(frame)
            max_depth = max(max_depth, depth)
            stack.extend((child, depth + 1) for child in adjacency.get(frame, []))

        return {
            "ok": True,
            "mode": "mock",
            "frame_count": len(frames),
            "transform_count": len(transforms),
            "roots": roots,
            "leaf_frames": leaves,
            "max_depth": max_depth,
            "frames": sorted(frames),
        }

    def bag_info(self, path: str | None = None) -> dict[str, Any]:
        """Return deterministic rosbag metadata for offline agents."""
        bag_path = path or "mock://turtlesim-demo"
        return {
            "ok": True,
            "mode": "mock",
            "path": bag_path,
            "storage_id": "mcap",
            "duration": "12.5s",
            "messages": 84,
            "topics": [
                {
                    "name": "/turtle1/pose",
                    "type": "turtlesim/msg/Pose",
                    "messages": 42,
                    "serialization_format": "cdr",
                },
                {
                    "name": "/turtle1/cmd_vel",
                    "type": "geometry_msgs/msg/Twist",
                    "messages": 12,
                    "serialization_format": "cdr",
                },
                {
                    "name": "/scan",
                    "type": "sensor_msgs/msg/LaserScan",
                    "messages": 30,
                    "serialization_format": "cdr",
                },
            ],
        }

    def list_actions(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "/navigate_to_pose",
                "type": "nav2_msgs/action/NavigateToPose",
                "server": "/bt_navigator",
            },
            {
                "name": "/follow_path",
                "type": "nav2_msgs/action/FollowPath",
                "server": "/controller_server",
            },
            {
                "name": "/turtle1/rotate_absolute",
                "type": "turtlesim/action/RotateAbsolute",
                "server": "/turtlesim",
            },
        ]

    def action_send_goal(
        self,
        action: str,
        action_type: str,
        goal: dict[str, Any],
    ) -> dict[str, Any]:
        known = {a["name"] for a in self.list_actions()}
        if action not in known:
            return {"ok": False, "error": f"unknown action {action}", "known": sorted(known)}
        # mock: accept goal, optionally nudge pose toward target
        if action == "/navigate_to_pose":
            pose = goal.get("pose") or goal
            x = float(pose.get("x", pose.get("position", {}).get("x", self._pose["x"])))
            y = float(pose.get("y", pose.get("position", {}).get("y", self._pose["y"])))
            self._pose["x"] = x
            self._pose["y"] = y
            self._push("/turtle1/pose", deepcopy(self._pose))
            self._push("/odom", {"pose": deepcopy(self._pose)})
        return {
            "ok": True,
            "action": action,
            "type": action_type,
            "status": "SUCCEEDED",
            "goal": goal,
            "result": {"success": True},
        }
