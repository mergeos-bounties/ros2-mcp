from ros2_mcp.backend.live import LiveBackend


def test_live_action_list_uses_typed_parser(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(args: list[str], timeout: float = 15.0):
        calls.append(args)
        return (
            0,
            "/navigate_to_pose [nav2_msgs/action/NavigateToPose]\n/dock [example_interfaces/action/Dock]",
            "",
        )

    live = LiveBackend()
    monkeypatch.setattr(live, "_run", fake_run)

    assert live.list_actions() == [
        {"name": "/navigate_to_pose", "type": "nav2_msgs/action/NavigateToPose"},
        {"name": "/dock", "type": "example_interfaces/action/Dock"},
    ]
    assert calls == [["action", "list", "-t"]]


def test_live_action_list_falls_back_to_untyped(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(args: list[str], timeout: float = 15.0):
        calls.append(args)
        if args == ["action", "list", "-t"]:
            return 1, "", "unsupported"
        return 0, "/navigate_to_pose\n/dock", ""

    live = LiveBackend()
    monkeypatch.setattr(live, "_run", fake_run)

    assert live.list_actions() == [
        {"name": "/navigate_to_pose", "type": ""},
        {"name": "/dock", "type": ""},
    ]
    assert calls == [["action", "list", "-t"], ["action", "list"]]
