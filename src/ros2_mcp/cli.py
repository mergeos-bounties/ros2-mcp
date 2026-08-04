from __future__ import annotations

import json
from typing import Any, Optional

import typer
from rich import print as rprint
from rich.console import Console
from rich.table import Table

from ros2_mcp import __version__
from ros2_mcp.backend import get_backend, switch_mode
from ros2_mcp.config import get_mode, set_mode
from ros2_mcp.lappa_bridge import lappa_cmd_vel, lappa_pose

app = typer.Typer(help="ros2-mcp — MCP server for ROS2", no_args_is_help=True)
tools_app = typer.Typer(help="List / probe tools")
app.add_typer(tools_app, name="tools")
console = Console()


@app.command("version")
def version_cmd() -> None:
    rprint({"version": __version__, "mode": get_mode()})


@app.command("doctor")
def doctor_cmd() -> None:
    """Backend health + mode + publish allowlist (if set)."""
    from ros2_mcp.config import domain_id, pub_allowlist, ros2_bin

    b = get_backend()
    info = b.doctor()
    info["ros2_mcp_version"] = __version__
    info["mode"] = get_mode()
    info["pub_allowlist"] = pub_allowlist()
    info["ros2_bin"] = ros2_bin()
    info["domain_id"] = domain_id()
    rprint(info)


@app.command("demo")
def demo_cmd() -> None:
    """Offline smoke: seed mock graph and exercise core APIs."""
    set_mode("mock")
    b = get_backend()
    b.seed_demo()
    
    # Print tool inventory table
    table = Table(title="ros2-mcp Tool Inventory")
    table.add_column("Tool")
    table.add_column("Description")
    
    tools_list = [
        ("ros2_mode", "Switch between mock and live mode"),
        ("ros2_doctor", "Backend health check"),
        ("ros2_seed_demo", "Seed mock graph with demo data"),
        ("ros2_list_topics", "List available topics"),
        ("ros2_topic_info", "Get topic information"),
        ("ros2_topic_echo", "Echo messages from a topic"),
        ("ros2_topic_hz", "Measure topic frequency"),
        ("ros2_topic_pub", "Publish messages to a topic"),
        ("ros2_lappa_pose", "Read Lappa HTTP sim pose (mock-safe fallback)"),
        ("ros2_lappa_cmd_vel", "Send Lappa HTTP sim cmd_vel (mock-safe fallback)"),
        ("ros2_list_nodes", "List active nodes"),
        ("ros2_node_info", "Get node information"),
        ("ros2_list_services", "List available services"),
        ("ros2_service_call", "Call a service"),
        ("ros2_list_params", "List node parameters"),
        ("ros2_get_param", "Get parameter value"),
        ("ros2_set_param", "Set parameter value"),
        ("ros2_graph_summary", "Graph summary"),
        ("ros2_tf_tree", "TF tree visualization"),
        ("ros2_tf_summary", "TF summary"),
        ("ros2_bag_info", "Bag file information"),
        ("ros2_list_actions", "List available actions"),
        ("ros2_action_send_goal", "Send action goal"),
    ]
    
    for tool_name, description in tools_list:
        table.add_row(tool_name, description)
    
    console.print(table)
    
    rprint(b.doctor())
    topics = b.list_topics()
    rprint({"topics": len(topics), "sample": topics[:5]})
    nodes = b.list_nodes()
    rprint({"nodes": nodes})
    pub = b.topic_pub(
        "/turtle1/cmd_vel",
        "geometry_msgs/msg/Twist",
        {"linear": {"x": 0.5, "y": 0.0, "z": 0.0}, "angular": {"x": 0.0, "y": 0.0, "z": 0.3}},
        times=3,
    )
    rprint({"pub": pub})
    echo = b.topic_echo("/turtle1/pose", count=2)
    rprint({"pose_echo": echo})
    svc = b.service_call("/spawn", "turtlesim/srv/Spawn", {"name": "turtle2", "x": 2.0, "y": 3.0})
    rprint({"spawn": svc})
    rprint({"graph": b.graph_summary()})
    rprint({"tf": b.tf_tree()})
    rprint({"tf_summary": b.tf_summary()})
    rprint({"actions": b.list_actions()})
    rprint(
        {
            "nav_goal": b.action_send_goal(
                "/navigate_to_pose",
                "nav2_msgs/action/NavigateToPose",
                {"x": 3.0, "y": 4.0},
            )
        }
    )
    rprint("ros2-mcp demo complete (mock).")


@tools_app.command("list")
def tools_list() -> None:
    from ros2_mcp.server import mcp

    table = Table(title="ros2-mcp tools")
    table.add_column("Tool")
    # FastMCP stores tools internally
    names: list[str] = []
    try:
        # mcp 1.x: _tool_manager.list_tools() may be async; use known registry
        tools = getattr(mcp, "_tool_manager", None)
        if tools is not None:
            listed = getattr(tools, "_tools", {}) or {}
            names = sorted(listed.keys())
    except Exception:
        names = []
    if not names:
        names = [
            "ros2_mode",
            "ros2_doctor",
            "ros2_seed_demo",
            "ros2_list_topics",
            "ros2_topic_info",
            "ros2_topic_echo",
            "ros2_topic_hz",
            "ros2_topic_pub",
            "ros2_lappa_pose",
            "ros2_lappa_cmd_vel",
            "ros2_list_nodes",
            "ros2_node_info",
            "ros2_list_services",
            "ros2_service_call",
            "ros2_list_params",
            "ros2_get_param",
            "ros2_set_param",
            "ros2_graph_summary",
            "ros2_tf_tree",
            "ros2_tf_summary",
            "ros2_bag_info",
            "ros2_list_actions",
            "ros2_action_send_goal",
        ]
    for n in names:
        table.add_row(n)
    console.print(table)


@app.command("call")
def call_cmd(
    tool: str = typer.Argument(..., help="Short name e.g. list_topics or ros2_list_topics"),
    arg: Optional[list[str]] = typer.Argument(None, help="key=value pairs"),
    json_file: Optional[str] = typer.Option(
        None, "--json-file", help="Path to JSON file with tool arguments (merged with key=value pairs)"
    ),
) -> None:
    """One-shot mock/live tool call without MCP host."""
    b = get_backend()
    name = tool if tool.startswith("ros2_") else f"ros2_{tool}"
    kv: dict[str, Any] = {}
    for a in arg or []:
        if "=" in a:
            k, v = a.split("=", 1)
            try:
                kv[k] = json.loads(v)
            except json.JSONDecodeError:
                kv[k] = v
    if json_file:
        with open(json_file, "r", encoding="utf-8") as fh:
            file_args = json.load(fh)
        if not isinstance(file_args, dict):
            raise typer.BadParameter("--json-file must contain a JSON object")
        kv.update(file_args)

    dispatch = {
        "ros2_mode": lambda: switch_mode(str(kv.get("mode", get_mode()))),
        "ros2_doctor": b.doctor,
        "ros2_seed_demo": b.seed_demo,
        "ros2_list_topics": b.list_topics,
        "ros2_list_nodes": b.list_nodes,
        "ros2_list_services": b.list_services,
        "ros2_graph_summary": b.graph_summary,
        "ros2_tf_tree": b.tf_tree,
        "ros2_tf_summary": b.tf_summary,
        "ros2_bag_info": lambda: b.bag_info(kv.get("path")),
        "ros2_list_actions": b.list_actions,
        "ros2_action_send_goal": lambda: b.action_send_goal(
            str(kv.get("action", "/navigate_to_pose")),
            str(kv.get("action_type", "nav2_msgs/action/NavigateToPose")),
            kv.get("goal") if isinstance(kv.get("goal"), dict) else {"x": 1.0, "y": 2.0},
        ),
        "ros2_topic_info": lambda: b.topic_info(str(kv.get("topic", "/cmd_vel"))),
        "ros2_topic_echo": lambda: b.topic_echo(
            str(kv.get("topic", "/turtle1/pose")), int(kv.get("count", 1))
        ),
        "ros2_topic_hz": lambda: b.topic_hz(kv.get("topic")),
        "ros2_topic_pub": lambda: b.topic_pub(
            str(kv.get("topic", "/turtle1/cmd_vel")),
            str(kv.get("msg_type", "geometry_msgs/msg/Twist")),
            kv.get("data")
            if isinstance(kv.get("data"), dict)
            else {"linear": {"x": 0.2}, "angular": {"z": 0.1}},
            int(kv.get("times", 1)),
        ),
        "ros2_lappa_pose": lambda: lappa_pose(
            kv.get("base_url") if isinstance(kv.get("base_url"), str) else None
        ),
        "ros2_lappa_cmd_vel": lambda: lappa_cmd_vel(
            float(kv.get("linear_x", 0.0) or 0.0),
            float(kv.get("angular_z", 0.0) or 0.0),
            kv.get("base_url") if isinstance(kv.get("base_url"), str) else None,
        ),
        "ros2_node_info": lambda: b.node_info(str(kv.get("node", "/turtlesim"))),
        "ros2_service_call": lambda: b.service_call(
            str(kv.get("service", "/clear")),
            str(kv.get("srv_type", "std_srvs/srv/Empty")),
            kv.get("request") if isinstance(kv.get("request"), dict) else {},
        ),
        "ros2_list_params": lambda: b.list_params(kv.get("node")),
        "ros2_get_param": lambda: b.get_param(
            str(kv.get("node", "/turtlesim")), str(kv.get("name", "background_r"))
        ),
        "ros2_set_param": lambda: b.set_param(
            str(kv.get("node", "/turtlesim")),
            str(kv.get("name", "background_r")),
            kv.get("value", 100),
        ),
    }
    if name not in dispatch:
        raise typer.BadParameter(f"unknown tool {name}")
    rprint(dispatch[name]())


@app.command("serve")
def serve_cmd(
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Log structured tool calls (JSON) to stderr; stdout stays MCP-only.",
    ),
) -> None:
    """Run MCP server over stdio (for Grok / Cursor / Claude)."""
    from ros2_mcp.server import run_stdio

    run_stdio(verbose=verbose)


# ---------------------------------------------------------------------------
# TF-tree: human-readable TF tree visualization
# ---------------------------------------------------------------------------
@app.command("tf-tree")
def tf_tree_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
    show_transforms: bool = typer.Option(True, "--transforms/--no-transforms", help="Show XYZ + RPY transforms"),
    max_depth: int = typer.Option(10, "--depth", "-d", help="Maximum tree depth"),
    root_filter: Optional[str] = typer.Option(None, "--root", "-r", help="Filter to subtree starting at frame"),
) -> None:
    """Print the TF tree in a human-readable format with optional JSON output.

    Displays the full transform tree showing parent → child relationships,
    XYZ positions, and RPY rotations. Supports filtering by root frame
    and depth limiting for large trees.
    """
    b = get_backend()
    tree = b.tf_tree()
    if not tree.get("ok"):
        rprint({"error": "Unable to retrieve TF tree", **tree})
        return

    frames = tree.get("frames", [])
    root = tree.get("root", "map")

    # Filter by root if specified
    if root_filter:
        # Find all frames reachable from root_filter
        reachable = {root_filter}
        changed = True
        while changed:
            changed = False
            for f in frames:
                if f["parent"] in reachable and f["child"] not in reachable:
                    reachable.add(f["child"])
                    changed = True
        frames = [f for f in frames if f["parent"] in reachable]
        root = root_filter

    # Build parent->children map
    children: dict[str, list[dict]] = {}
    all_frames = {root}
    for f in frames:
        p = f["parent"]
        children.setdefault(p, []).append(f)
        all_frames.add(p)
        all_frames.add(f["child"])

    if json_out:
        result = {
            "root": root,
            "frame_count": len(frames),
            "total_frames": len(all_frames),
            "tree": _build_tree_dict(root, children, frames, max_depth, 0),
        }
        print(json.dumps(result, indent=2))
        return

    # Rich tree output
    from rich.tree import Tree as RichTree

    rprint(f"[bold]TF Tree[/bold] (root: [cyan]{root}[/cyan], {len(frames)} edges, {len(all_frames)} frames)")
    rich_tree = RichTree(f"[bold green]{root}[/bold green]")
    _build_rich_tree(rich_tree, root, children, frames, max_depth, 0, show_transforms)
    console.print(rich_tree)


def _build_tree_dict(
    parent: str,
    children: dict[str, list[dict]],
    frames: list[dict],
    max_depth: int,
    depth: int,
) -> dict:
    """Recursively build a dict tree structure."""
    result: dict[str, Any] = {"name": parent, "children": []}
    if depth >= max_depth:
        if parent in children:
            result["_truncated"] = len(children[parent])
        return result
    for f in children.get(parent, []):
        child_node = _build_tree_dict(f["child"], children, frames, max_depth, depth + 1)
        child_node["xyz"] = f.get("xyz")
        child_node["rpy"] = f.get("rpy")
        result["children"].append(child_node)
    return result


def _build_rich_tree(
    tree: Any,
    parent: str,
    children: dict[str, list[dict]],
    frames: list[dict],
    max_depth: int,
    depth: int,
    show_transforms: bool,
) -> None:
    """Recursively build a Rich Tree."""
    if depth >= max_depth:
        remaining = len(children.get(parent, []))
        if remaining:
            tree.add(f"[dim]... {remaining} more frame(s) truncated[/dim]")
        return
    for f in children.get(parent, []):
        child_name = f["child"]
        label = f"[yellow]{child_name}[/yellow]"
        if show_transforms:
            xyz = f.get("xyz", [0, 0, 0])
            rpy = f.get("rpy", [0, 0, 0])
            if xyz and any(v != 0 for v in xyz):
                label += f" [dim]xyz=({xyz[0]:.2f}, {xyz[1]:.2f}, {xyz[2]:.2f})[/dim]"
            if rpy and any(v != 0 for v in rpy):
                label += f" [dim]rpy=({rpy[0]:.2f}, {rpy[1]:.2f}, {rpy[2]:.2f})[/dim]"
        branch = tree.add(label)
        _build_rich_tree(branch, child_name, children, frames, max_depth, depth + 1, show_transforms)


# ---------------------------------------------------------------------------
# TF-graph: DOT-format export for external tools
# ---------------------------------------------------------------------------
@app.command("tf-graph")
def tf_graph_cmd(
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Write DOT file (stdout if omitted)"),
    label_edges: bool = typer.Option(True, "--labels/--no-labels", help="Label edges with transform data"),
) -> None:
    """Export TF tree as Graphviz DOT format for visualization tools."""
    b = get_backend()
    tree = b.tf_tree()
    if not tree.get("ok"):
        rprint({"error": "Unable to retrieve TF tree", **tree})
        return

    frames = tree.get("frames", [])
    root = tree.get("root", "map")

    lines = ["digraph TF {"]
    lines.append('  rankdir=TB;')
    lines.append('  node [shape=box, style=filled, fillcolor=lightyellow];')
    lines.append(f'  "{root}" [fillcolor=lightgreen];')

    for f in frames:
        parent = f["parent"]
        child = f["child"]
        attrs = []
        if label_edges:
            xyz = f.get("xyz", [0, 0, 0])
            rpy = f.get("rpy", [0, 0, 0])
            label_parts = []
            if xyz:
                label_parts.append(f"xyz=({xyz[0]:.2f},{xyz[1]:.2f},{xyz[2]:.2f})")
            if rpy:
                label_parts.append(f"rpy=({rpy[0]:.2f},{rpy[1]:.2f},{rpy[2]:.2f})")
            if label_parts:
                sep = "\\n"
                attrs.append(f'label="{sep.join(label_parts)}"')
        attr_str = f" [{', '.join(attrs)}]" if attrs else ""
        lines.append(f'  "{parent}" -> "{child}"{attr_str};')

    lines.append("}")

    dot_content = "\n".join(lines) + "\n"

    if output:
        with open(output, "w") as f:
            f.write(dot_content)
        rprint(f"[green]DOT file written to {output}[/green]")
    else:
        print(dot_content)


# ---------------------------------------------------------------------------
# TF-summary: statistics about TF frames
# ---------------------------------------------------------------------------
@app.command("tf-summary")
def tf_summary_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Display TF tree statistics: frame count, depth, leaf nodes, chain lengths."""
    b = get_backend()
    tree = b.tf_tree()
    if not tree.get("ok"):
        rprint({"error": "Unable to retrieve TF tree", **tree})
        return

    frames = tree.get("frames", [])
    root = tree.get("root", "map")

    # Build graph
    children_map: dict[str, list[str]] = {}
    parents_map: dict[str, str] = {}
    all_nodes = {root}
    for f in frames:
        p, c = f["parent"], f["child"]
        children_map.setdefault(p, []).append(c)
        parents_map[c] = p
        all_nodes.add(p)
        all_nodes.add(c)

    # Leaf nodes
    leaves = [n for n in all_nodes if n not in children_map or not children_map[n]]

    # Compute depth for each node (BFS from root)
    depth_map: dict[str, int] = {root: 0}
    queue = [root]
    while queue:
        node = queue.pop(0)
        for child in children_map.get(node, []):
            if child not in depth_map:
                depth_map[child] = depth_map[node] + 1
                queue.append(child)

    max_tree_depth = max(depth_map.values()) if depth_map else 0

    # Longest chain
    longest_chain = sorted(depth_map.items(), key=lambda x: -x[1])
    chain_nodes = []
    if longest_chain:
        node = longest_chain[0][0]
        chain_nodes.append(node)
        while node in parents_map:
            node = parents_map[node]
            chain_nodes.append(node)
        chain_nodes.reverse()

    # Branching factor
    non_leaf = [n for n in all_nodes if n in children_map and children_map[n]]
    branching = sum(len(children_map[n]) for n in non_leaf) / max(1, len(non_leaf))

    # Frame type counts
    frame_categories = {
        "map/odom": 0,
        "base/sensors": 0,
        "joints/links": 0,
        "cameras": 0,
        "other": 0,
    }
    for n in all_nodes:
        nl = n.lower()
        if "map" in nl or "odom" in nl:
            frame_categories["map/odom"] += 1
        elif "base" in nl or "laser" in nl or "imu" in nl or "scan" in nl:
            frame_categories["base/sensors"] += 1
        elif "joint" in nl or "link" in nl:
            frame_categories["joints/links"] += 1
        elif "camera" in nl:
            frame_categories["cameras"] += 1
        else:
            frame_categories["other"] += 1

    summary = {
        "ok": True,
        "root": root,
        "total_frames": len(all_nodes),
        "total_edges": len(frames),
        "leaf_frames": len(leaves),
        "leaf_names": sorted(leaves),
        "max_depth": max_tree_depth,
        "avg_branching_factor": round(branching, 2),
        "longest_chain": chain_nodes,
        "longest_chain_length": len(chain_nodes),
        "frame_categories": frame_categories,
        "orphan_frames": sorted(all_nodes - {root} - set(parents_map.keys())),
    }

    if json_out:
        print(json.dumps(summary, indent=2))
        return

    rprint(f"[bold]TF Summary[/bold]")
    rprint(f"  Root: [cyan]{root}[/cyan]")
    rprint(f"  Total frames: {len(all_nodes)}")
    rprint(f"  Edges: {len(frames)}")
    rprint(f"  Max depth: {max_tree_depth}")
    rprint(f"  Leaf frames: {len(leaves)} ({', '.join(sorted(leaves)[:8])}{'...' if len(leaves) > 8 else ''})")
    rprint(f"  Avg branching: {branching:.2f}")
    rprint(f"  Longest chain ({len(chain_nodes)}): {' → '.join(chain_nodes)}")

    table = Table(title="Frame Categories")
    table.add_column("Category")
    table.add_column("Count")
    for cat, cnt in frame_categories.items():
        table.add_row(cat, str(cnt))
    console.print(table)


# ---------------------------------------------------------------------------
# TF-watch: periodically poll and display TF tree changes
# ---------------------------------------------------------------------------
@app.command("tf-watch")
def tf_watch_cmd(
    interval: float = typer.Option(1.0, "--interval", "-i", help="Poll interval in seconds"),
    count: int = typer.Option(0, "--count", "-n", help="Number of polls (0 = indefinite)"),
    changes_only: bool = typer.Option(False, "--changes", "-c", help="Only show when tree changes"),
) -> None:
    """Watch TF tree for changes by polling at a given interval.

    Useful for monitoring dynamic TF graphs during simulation or
    robot operation. Shows frame count deltas and new/disappeared frames.
    """
    import time as _time

    b = get_backend()
    last_frames: set[str] = set()
    last_count = 0
    poll_num = 0

    rprint("[bold]TF Watch[/bold] — polling every {:.1f}s".format(interval))
    rprint("Press Ctrl+C to stop.\n")

    try:
        while count == 0 or poll_num < count:
            poll_num += 1
            tree = b.tf_tree()
            if not tree.get("ok"):
                rprint(f"[red]Poll {poll_num}: error — {tree}[/red]")
                _time.sleep(interval)
                continue

            frames_list = tree.get("frames", [])
            current_frames: set[str] = {tree.get("root", "map")}
            for f in frames_list:
                current_frames.add(f["parent"])
                current_frames.add(f["child"])
            current_count = len(frames_list)

            new_frames = current_frames - last_frames
            lost_frames = last_frames - current_frames
            delta = current_count - last_count

            if changes_only and not new_frames and not lost_frames:
                if poll_num == 1 or poll_num % 10 == 0:
                    rprint(f"[dim]Poll {poll_num}: no changes ({current_count} edges, {len(current_frames)} frames)[/dim]")
                _time.sleep(interval)
                continue

            delta_str = f"[green]+{delta}[/green]" if delta > 0 else (f"[red]{delta}[/red]" if delta < 0 else "0")
            rprint(f"[bold]Poll {poll_num}[/bold]: {current_count} edges, {len(current_frames)} frames (Δ{delta_str})")

            if new_frames:
                rprint(f"  [green]+ Added: {', '.join(sorted(new_frames))}[/green]")
            if lost_frames:
                rprint(f"  [red]- Removed: {', '.join(sorted(lost_frames))}[/red]")

            last_frames = current_frames
            last_count = current_count
            _time.sleep(interval)
    except KeyboardInterrupt:
        rprint("\n[yellow]Watch stopped after {} polls.[/yellow]".format(poll_num))


# ---------------------------------------------------------------------------
# TF-frames: list all known frames with parent and transform data
# ---------------------------------------------------------------------------
@app.command("tf-frames")
def tf_frames_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
    filter_text: Optional[str] = typer.Option(None, "--filter", "-f", help="Filter frames by name substring"),
    sort_by: str = typer.Option("name", "--sort", "-s", help="Sort by: name, depth, parent"),
) -> None:
    """List all TF frames with their parent-child relationships and transforms."""
    b = get_backend()
    tree = b.tf_tree()
    if not tree.get("ok"):
        rprint({"error": "Unable to retrieve TF tree", **tree})
        return

    frames = tree.get("frames", [])
    root = tree.get("root", "map")

    # Compute depth for each frame
    depth_map: dict[str, int] = {root: 0}
    changed = True
    while changed:
        changed = False
        for f in frames:
            p, c = f["parent"], f["child"]
            if p in depth_map and c not in depth_map:
                depth_map[c] = depth_map[p] + 1
                changed = True

    # Build frame entries
    entries = []
    seen = {root}
    entries.append({
        "name": root,
        "depth": 0,
        "parent": None,
        "xyz": None,
        "rpy": None,
        "is_root": True,
        "is_leaf": not any(f["parent"] == root for f in frames),
    })
    for f in frames:
        child = f["child"]
        if child not in seen:
            seen.add(child)
            is_leaf = not any(f2["parent"] == child for f2 in frames)
            entries.append({
                "name": child,
                "depth": depth_map.get(child, -1),
                "parent": f["parent"],
                "xyz": f.get("xyz"),
                "rpy": f.get("rpy"),
                "is_root": False,
                "is_leaf": is_leaf,
            })

    # Filter
    if filter_text:
        entries = [e for e in entries if filter_text.lower() in e["name"].lower()]

    # Sort
    if sort_by == "depth":
        entries.sort(key=lambda e: (e["depth"], e["name"]))
    elif sort_by == "parent":
        entries.sort(key=lambda e: (e.get("parent") or "", e["name"]))
    else:
        entries.sort(key=lambda e: e["name"])

    if json_out:
        result = {
            "ok": True,
            "root": root,
            "total_frames": len(entries),
            "frames": entries,
        }
        print(json.dumps(result, indent=2))
        return

    table = Table(title=f"TF Frames (root: {root})")
    table.add_column("Frame", style="cyan")
    table.add_column("Depth", justify="right")
    table.add_column("Parent", style="green")
    table.add_column("Type", justify="center")
    table.add_column("XYZ", style="dim")
    table.add_column("RPY", style="dim")

    for e in entries:
        frame_type = "🏠" if e["is_root"] else ("🍃" if e["is_leaf"] else "🔗")
        xyz_str = f"({e['xyz'][0]:.2f},{e['xyz'][1]:.2f},{e['xyz'][2]:.2f})" if e["xyz"] else "-"
        rpy_str = f"({e['rpy'][0]:.2f},{e['rpy'][1]:.2f},{e['rpy'][2]:.2f})" if e["rpy"] else "-"
        table.add_row(
            e["name"],
            str(e["depth"]),
            e.get("parent") or "-",
            frame_type,
            xyz_str,
            rpy_str,
        )
    console.print(table)


def main() -> None:
    app()


if __name__ == "__main__":
    app()
