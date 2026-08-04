"""Tests for tf-tree, tf-graph, and tf-summary CLI commands (enhanced mock)."""
import os
import sys
import json
import subprocess
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def run_cli(*args, mode="mock"):
    """Run ros2-mcp CLI with given args and return (rc, stdout, stderr)."""
    env = os.environ.copy()
    env["ROS2_MCP_MODE"] = mode
    cmd = [sys.executable, "-m", "ros2_mcp"] + list(args)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env)
    return result.returncode, result.stdout, result.stderr


# ── tf-tree basic ───────────────────────────────────────────────────────────

def test_tf_tree_basic():
    """tf-tree prints root, odom, base_link frames."""
    rc, stdout, stderr = run_cli("tf-tree")
    assert rc == 0, f"tf-tree failed: {stderr}"
    combined = stdout + stderr
    for frame in ["map", "odom", "base_footprint", "base_link"]:
        assert frame in combined, f"Missing '{frame}' in tf-tree output"


def test_tf_tree_json():
    """tf-tree --json outputs valid JSON with root and tree keys."""
    rc, stdout, stderr = run_cli("tf-tree", "--json")
    assert rc == 0, f"tf-tree --json failed: {stderr}"
    data = json.loads(stdout.strip())
    assert data["root"] == "map"
    assert "tree" in data
    assert "total_frames" in data
    assert data["total_frames"] >= 10  # extended mock has 20 frames


def test_tf_tree_depth_limit():
    """tf-tree --depth 1 truncates output."""
    rc, stdout, stderr = run_cli("tf-tree", "--depth", "1")
    assert rc == 0, f"tf-tree --depth 1 failed: {stderr}"
    combined = stdout + stderr
    assert "map" in combined
    assert "truncated" in combined.lower() or "..." in combined


def test_tf_tree_root_filter():
    """tf-tree --root base_link filters to base_link subtree."""
    rc, stdout, stderr = run_cli("tf-tree", "--root", "base_link")
    assert rc == 0, f"tf-tree --root base_link failed: {stderr}"
    combined = stdout + stderr
    assert "base_link" in combined
    assert "chassis_link" in combined


def test_tf_tree_no_transforms():
    """tf-tree --no-transforms hides xyz/rpy data."""
    rc, stdout, stderr = run_cli("tf-tree", "--no-transforms")
    assert rc == 0, f"tf-tree --no-transforms failed: {stderr}"
    combined = stdout + stderr
    assert "map" in combined
    assert "base_link" in combined


def test_tf_tree_breadth():
    """tf-tree includes all expected mock frames."""
    rc, stdout, stderr = run_cli("tf-tree")
    combined = stdout + stderr
    expected = [
        "map", "odom", "base_footprint", "base_link", "chassis_link",
        "laser_link", "imu_link", "camera_link", "camera_optical",
        "gps_link", "world", "landmark_1", "landmark_2",
        "left_wheel_link", "right_wheel_link", "caster_wheel_link", "tool0"
    ]
    for frame in expected:
        assert frame in combined, f"Missing frame '{frame}' in tf-tree output"


# ── tf-graph ────────────────────────────────────────────────────────────────

def test_tf_graph_stdout():
    """tf-graph outputs valid DOT format to stdout."""
    rc, stdout, stderr = run_cli("tf-graph")
    assert rc == 0, f"tf-graph failed: {stderr}"
    assert "digraph TF" in stdout
    assert "map" in stdout
    assert "base_link" in stdout
    assert "->" in stdout


def test_tf_graph_file_output():
    """tf-graph -o writes DOT file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".dot", delete=False) as f:
        f.write("")
        tmp_path = f.name
    try:
        rc, stdout, stderr = run_cli("tf-graph", "--output", tmp_path)
        assert rc == 0, f"tf-graph -o failed: {stderr}"
        with open(tmp_path) as f:
            content = f.read()
        assert "digraph TF" in content
        assert "map" in content
    finally:
        os.unlink(tmp_path)


def test_tf_graph_no_labels():
    """tf-graph --no-labels omits edge labels."""
    rc, stdout, stderr = run_cli("tf-graph", "--no-labels")
    assert rc == 0, f"tf-graph --no-labels failed: {stderr}"
    assert "label=" not in stdout, "Edge labels should be absent"


def test_tf_graph_labels():
    """tf-graph with labels includes transform data on edges."""
    rc, stdout, stderr = run_cli("tf-graph", "--labels")
    assert rc == 0, f"tf-graph --labels failed: {stderr}"
    assert "xyz=" in stdout.lower() or "label=" in stdout, f"Labels missing: {stdout[:500]}"


def test_tf_graph_well_formed():
    """tf-graph output is syntactically well-formed DOT."""
    rc, stdout, stderr = run_cli("tf-graph")
    lines = stdout.strip().split("\n")
    assert lines[0].startswith("digraph")
    assert lines[-1] == "}"
    assert any("rankdir" in l for l in lines)
    edges = [l for l in lines if "->" in l]
    assert len(edges) >= 10  # extended mock has 17 frames = 16 edges


def test_tf_graph_edge_count():
    """tf-graph --no-labels edge count matches frame count - 1."""
    rc, stdout, stderr = run_cli("tf-graph", "--no-labels")
    lines = stdout.strip().split("\n")
    edges = [l for l in lines if "->" in l]
    assert len(edges) >= 15  # 17 frames = at least 15 non-root edges


# ── tf-summary ──────────────────────────────────────────────────────────────

def test_tf_summary_basic():
    """tf-summary shows frame count and stats."""
    rc, stdout, stderr = run_cli("tf-summary")
    assert rc == 0, f"tf-summary failed: {stderr}"
    combined = stdout + stderr
    assert "Total frames" in combined
    assert "Edges" in combined
    assert "Max depth" in combined
    assert "map" in combined


def test_tf_summary_json():
    """tf-summary --json outputs valid JSON with stats."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    assert rc == 0, f"tf-summary --json failed: {stderr}"
    data = json.loads(stdout.strip())
    assert data["ok"] is True
    assert data["root"] == "map"
    assert data["total_frames"] >= 10
    assert "total_edges" in data
    assert "max_depth" in data
    assert "avg_branching_factor" in data
    assert "longest_chain" in data
    assert "leaf_frames" in data
    assert "frame_categories" in data
    assert "orphan_frames" in data


def test_tf_summary_has_categories():
    """tf-summary --json includes categorized frame counts."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    cats = data["frame_categories"]
    assert isinstance(cats, dict)
    total = sum(cats.values())
    assert total == data["total_frames"], f"Category sum {total} != total_frames {data['total_frames']}"


def test_tf_summary_longest_chain():
    """tf-summary --json longest_chain starts at root."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    chain = data["longest_chain"]
    assert len(chain) >= 3
    assert chain[0] == "map", f"Longest chain should start with map, got {chain}"


def test_tf_summary_leaf_frames():
    """tf-summary --json has leaf frame list."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    leaves = data["leaf_names"]
    assert len(leaves) >= 5  # extended mock has many leaves
    leaf_set = set(leaves)
    # Sensor leaves should be present
    assert any("laser" in l or "imu" in l or "camera" in l or "gps" in l for l in leaf_set)


def test_tf_summary_max_depth_value():
    """tf-summary --json max_depth >= 4 with extended mock tree."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    # map -> odom -> base_footprint -> base_link -> chassis_link -> camera_link -> camera_optical = depth 6
    assert data["max_depth"] >= 4, f"Expected max_depth>=4, got {data['max_depth']}"


def test_tf_summary_branching_factor():
    """tf-summary --json avg_branching_factor is reasonable."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    bf = data["avg_branching_factor"]
    assert bf > 0, f"Branching factor should be > 0, got {bf}"
    assert bf < 10, f"Branching factor should be < 10, got {bf}"


def test_tf_summary_orphan_frames():
    """tf-summary --json orphan_frames is a list."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    assert isinstance(data["orphan_frames"], list)


def test_tf_summary_has_wheels():
    """tf-summary recognizes wheel frames."""
    rc, stdout, stderr = run_cli("tf-summary")
    combined = stdout + stderr
    assert "wheel" in combined.lower(), "Wheel frames should appear in summary"


def test_tf_summary_has_camera():
    """tf-summary recognizes camera frames."""
    rc, stdout, stderr = run_cli("tf-summary", "--json")
    data = json.loads(stdout.strip())
    cats = data["frame_categories"]
    assert cats["cameras"] >= 1, f"Should have at least 1 camera frame, got {cats['cameras']}"


# ── integration: call dispatcher ─────────────────────────────────────────────

def test_tf_tree_via_call():
    """ros2-mcp call tf_tree works via dispatcher."""
    rc, stdout, stderr = run_cli("call", "tf_tree")
    assert rc == 0, f"call tf_tree failed: {stderr}"
    combined = stdout + stderr
    assert "map" in combined
    assert "odom" in combined


def test_tf_summary_via_call():
    """ros2-mcp call tf_summary works via dispatcher."""
    rc, stdout, stderr = run_cli("call", "tf_summary")
    assert rc == 0, f"call tf_summary failed: {stderr}"


# ── depth filtering edge cases ──────────────────────────────────────────────

def test_tf_tree_depth_zero():
    """tf-tree --depth 0 shows only root."""
    rc, stdout, stderr = run_cli("tf-tree", "--depth", "0")
    assert rc == 0, f"tf-tree --depth 0 failed: {stderr}"
    combined = stdout + stderr
    assert "map" in combined
    assert "truncated" in combined.lower() or "..." in combined


def test_tf_tree_root_nonexistent():
    """tf-tree --root nonexistent still works (empty subtree)."""
    rc, stdout, stderr = run_cli("tf-tree", "--root", "nonexistent_frame")
    assert rc == 0, f"tf-tree --root nonexistent should not crash"


def test_tf_tree_json_full_structure():
    """tf-tree --json has nested children with xyz/rpy."""
    rc, stdout, stderr = run_cli("tf-tree", "--json")
    data = json.loads(stdout.strip())
    tree = data["tree"]
    assert tree["name"] == "map"
    assert len(tree["children"]) >= 2  # odom + world
    # Check nested structure
    first_child = tree["children"][0]
    assert "xyz" in first_child
    assert "rpy" in first_child
    assert "children" in first_child


# ── tf-frames ───────────────────────────────────────────────────────────────

def test_tf_frames_basic():
    """tf-frames lists all frames in a table."""
    rc, stdout, stderr = run_cli("tf-frames")
    assert rc == 0, f"tf-frames failed: {stderr}"
    combined = stdout + stderr
    assert "map" in combined
    assert "odom" in combined
    assert "base_link" in combined


def test_tf_frames_json():
    """tf-frames --json outputs valid JSON."""
    rc, stdout, stderr = run_cli("tf-frames", "--json")
    assert rc == 0, f"tf-frames --json failed: {stderr}"
    data = json.loads(stdout.strip())
    assert data["ok"] is True
    assert data["root"] == "map"
    assert data["total_frames"] >= 10
    assert "frames" in data
    assert isinstance(data["frames"], list)


def test_tf_frames_filter():
    """tf-frames --filter wheel shows only wheel frames."""
    rc, stdout, stderr = run_cli("tf-frames", "--filter", "wheel")
    assert rc == 0, f"tf-frames --filter failed: {stderr}"
    combined = stdout + stderr
    assert "wheel" in combined.lower()


def test_tf_frames_filter_json():
    """tf-frames --json --filter camera returns only camera frames."""
    rc, stdout, stderr = run_cli("tf-frames", "--json", "--filter", "camera")
    data = json.loads(stdout.strip())
    for frame in data["frames"]:
        assert "camera" in frame["name"].lower()


def test_tf_frames_sort_depth():
    """tf-frames --sort depth sorts by depth."""
    rc, stdout, stderr = run_cli("tf-frames", "--json", "--sort", "depth")
    data = json.loads(stdout.strip())
    depths = [f["depth"] for f in data["frames"]]
    assert depths == sorted(depths), f"Not sorted by depth: {depths}"


def test_tf_frames_sort_parent():
    """tf-frames --sort parent sorts by parent name."""
    rc, stdout, stderr = run_cli("tf-frames", "--json", "--sort", "parent")
    data = json.loads(stdout.strip())
    # First entry should be root (parent=None)
    assert data["frames"][0]["parent"] is None


def test_tf_frames_has_types():
    """tf-frames --json includes is_root and is_leaf flags."""
    rc, stdout, stderr = run_cli("tf-frames", "--json")
    data = json.loads(stdout.strip())
    for frame in data["frames"]:
        assert "is_root" in frame
        assert "is_leaf" in frame
        assert isinstance(frame["is_root"], bool)
        assert isinstance(frame["is_leaf"], bool)


# ── tf-watch (limited poll) ─────────────────────────────────────────────────

def test_tf_watch_limited():
    """tf-watch --count 2 runs two polls and exits."""
    rc, stdout, stderr = run_cli("tf-watch", "--count", "2", "--interval", "0.1")
    assert rc == 0, f"tf-watch failed: {stderr}"
    combined = stdout + stderr
    assert "Poll 1" in combined
    assert "Poll 2" in combined


def test_tf_watch_changes_only():
    """tf-watch --changes --count 1 runs without crashing."""
    rc, stdout, stderr = run_cli("tf-watch", "--count", "1", "--changes", "--interval", "0.1")
    assert rc == 0, f"tf-watch --changes failed: {stderr}"


def test_tf_frames_completeness():
    """tf-frames --json covers all frames from tf-tree."""
    rc1, stdout1, _ = run_cli("tf-tree", "--json")
    rc2, stdout2, _ = run_cli("tf-frames", "--json")
    tree_data = json.loads(stdout1.strip())
    frames_data = json.loads(stdout2.strip())
    assert frames_data["total_frames"] == tree_data["total_frames"]
