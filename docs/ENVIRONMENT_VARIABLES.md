# Environment Variables Reference

`ros2-mcp` is configured entirely through environment variables. Every setting is
optional — sensible defaults are applied when a variable is unset.

> **Mode selection is the only decision that changes behaviour globally.** All other
> variables only tune how the selected backend talks to ROS2.

## Quick reference

| Variable | Default | Used by | Purpose |
|---|---|---|---|
| `ROS2_MCP_MODE` | `mock` | all | Select backend: `mock` (no ROS2 required) or `live` (real ROS2). |
| `ROS2_MCP_ROS2_BIN` | `ros2` | live | Path/name of the `ros2` CLI binary. |
| `ROS2_MCP_DOMAIN_ID` | `0` | live | ROS2 domain ID (falls back to `ROS_DOMAIN_ID`). |
| `ROS2_MCP_PUB_ALLOWLIST` | _unset_ | live | Comma-separated topics allowed for `topic_pub`. |
| `ROS2_MCP_SERVICE_ALLOWLIST` | _unset_ | mock + live | Comma-separated services allowed for `service_call`. |

---

## `ROS2_MCP_MODE`

```bash
export ROS2_MCP_MODE=mock   # default — no ROS2 install needed
export ROS2_MCP_MODE=live   # talk to a real ROS2 graph
```

- `mock` — an in-memory backend with deterministic fixtures. Ideal for CI,
  demos, and developing agent tooling without a robot/simulator.
- `live` — shells out to the real `ros2` CLI (`ros2 topic list`, `ros2 node list`, …).
  Requires a sourced ROS2 installation.

The value is case-insensitive and trimmed; anything that is not exactly `live`
resolves to `mock`.

At runtime you can flip the mode from inside a session:

```python
from ros2_mcp.config import set_mode, get_mode
set_mode("live")
assert get_mode() == "live"
```

---

## `ROS2_MCP_ROS2_BIN`

```bash
export ROS2_MCP_ROS2_BIN=/opt/ros/humble/bin/ros2
```

Overrides the `ros2` executable used by the live backend. Useful when ROS2 is
installed in a non-standard location or when testing a specific distro.

---

## `ROS2_MCP_DOMAIN_ID`

```bash
export ROS2_MCP_DOMAIN_ID=42
# equivalent fallback:
export ROS_DOMAIN_ID=42
```

Selects the ROS2 [domain](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Domain-ID.html)
so the MCP server only sees nodes/topics on the same domain. `ROS2_MCP_DOMAIN_ID`
wins over `ROS_DOMAIN_ID` when both are set.

---

## `ROS2_MCP_PUB_ALLOWLIST`

```bash
export ROS2_MCP_PUB_ALLOWLIST=/cmd_vel,/turtle1/cmd_vel
```

Restricts which topics the live backend is allowed to **publish** to via
`topic_pub`. Comma-separated; leading/trailing whitespace and a leading `/` are
normalised, so `/cmd_vel` and `cmd_vel` match the same topic.

- Unset or empty → **all** topics are allowed (default, most permissive).
- Set → any topic **not** in the list is rejected before the CLI is invoked.

This is a safety control: it lets an operator expose a read-only graph to an
agent while still allowing writes to a handful of trusted topics.

```python
from ros2_mcp.config import is_pub_allowed
is_pub_allowed("/cmd_vel")   # True  when allowlist contains /cmd_vel
is_pub_allowed("/cmd_vel")   # True  when allowlist is unset (allow-all)
is_pub_allowed("/danger")    # False when allowlist is set and lacks /danger
```

---

## `ROS2_MCP_SERVICE_ALLOWLIST`

```bash
export ROS2_MCP_SERVICE_ALLOWLIST=/spawn,/clear
```

Same semantics as the publish allowlist, but applied to **service calls**
(`service_call`). Unlike the publish allowlist, it is honoured in **both** mock
and live modes, which makes it useful for gating agent behaviour even in tests.

```python
from ros2_mcp.config import is_service_allowed
is_service_allowed("/spawn")   # True
is_service_allowed("/delete")  # False when not in the list
```

---

## Action tools (existing in core)

Action support is available in both backends:

- `list_actions` — enumerate ROS2 actions (`ros2 action list -t` in live mode).
- `action_send_goal` — dispatch a goal to an action server
  (`ros2 action send_goal <action> <type> <payload>` in live mode).

The mock backend serves a deterministic action list so agent tooling can be
developed and tested without a live graph.
