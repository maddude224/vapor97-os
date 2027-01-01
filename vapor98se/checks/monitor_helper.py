"""Exercise the bundled Bash helper with fake outputs and an isolated PATH.

Run on Linux with python3 -B checks/monitor_helper.py. Requires Bash, jq,
flock and coreutils. The fake systemd-run records timer requests only.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HELPER = Path(__file__).resolve().parents[1] / "widgets/display_manager/bin/display-manager"
UNIT = "vapor97-monitor-rollback"
OUTPUTS = [
    dict(name="Virtual-1", make="", model="", serial="", description="Virtual output",
         disabled=False, focused=True, width=1920, height=1080, refreshRate=60.001,
         x=0, y=0, scale=1, transform=0, mirrorOf="none",
         availableModes=["1920x1080@60.001Hz", "1280x720@60Hz"]),
    dict(name="DP-1", make="Samsung", model="G91F", serial="TEST", description="Desk",
         disabled=False, focused=False, width=5120, height=1440, refreshRate=120,
         x=1920, y=0, scale=2, transform=0, mirrorOf="none",
         availableModes=["5120x1440@120Hz"]),
]


def fake(tool, *args):
    path = Path("monitors.json")
    if (tool, *args) == ("hyprctl", "-j", "monitors", "all"):
        print(path.read_text())
        return
    with Path("calls").open("a") as log:
        print(json.dumps([tool, *args]), file=log)
    if tool == "systemctl":
        return
    if tool == "systemd-run":
        if os.getenv("FAIL_TIMER"):
            sys.exit("timer unavailable")
        return
    assert tool == "hyprctl" and args[0] == "eval", (tool, args)
    # Parse only the monitor rule emitted by the helper. Never execute Lua.
    match = re.fullmatch(
        r'hl\.monitor\(\{ output = "([^"]+)", (?:disabled = true|'
        r'mode = "(\d+)x(\d+)@([\d.]+)", position = "(-?\d+)x(-?\d+)", '
        r'scale = ([\d.]+), transform = ([0-7])(?:, mirror = "([^"]+)")?) \}\)', args[1])
    assert match, args[1]
    name, w, h, hz, x, y, scale, transform, mirror = match.groups()
    if os.getenv("IGNORE_OUTPUT") == name:
        return  # Simulate a modeset that reports success but has no effect.
    outputs = json.loads(path.read_text())
    monitor = next(item for item in outputs if item["name"] == name)
    monitor["disabled"] = w is None
    if w:
        monitor.update(width=int(w), height=int(h), refreshRate=json.loads(hz),
                       x=int(x), y=int(y), scale=float(scale), transform=int(transform),
                       mirrorOf=mirror or "none")
    path.write_text(json.dumps(outputs))


def fixture(root):
    # No inherited PATH, D-Bus address, Hyprland socket or user state.
    tools = root / "bin"
    tools.mkdir()
    for name in ("bash", "jq", "flock", "dirname", "mkdir", "base64", "sleep", "mktemp", "mv", "rm"):
        command = shutil.which(name)
        assert command, f"Missing test dependency: {name}"
        (tools / name).symlink_to(Path(command).resolve())
    for name in ("hyprctl", "systemd-run", "systemctl"):
        stub = tools / name
        stub.write_text(f'#!/bin/bash\nexec "$PYTHON" -IB "$FIXTURE" --fake {name} "$@"\n')
        stub.chmod(0o700)
    env = dict(PATH=str(tools), HOME=str(root), XDG_STATE_HOME=str(root / "state"),
               DISPLAY_MANAGER_SETTLE_SECONDS="0", PYTHON=sys.executable, FIXTURE=str(Path(__file__).resolve()))
    pending = root / "state/omarchy-display-manager/pending.json"
    monitors = root / "monitors.json"
    monitors.write_text(json.dumps(OUTPUTS))
    log = root / "calls"
    log.touch()

    def calls():
        return [json.loads(line) for line in log.read_text().splitlines()]

    def run(action, *args, error=None, **flags):
        params = [value if isinstance(value, str) else json.dumps(value) for value in args]
        p = subprocess.run(["bash", str(HELPER), action, *params], cwd=root, env=env | flags,
                           capture_output=True, text=True, timeout=30)
        if error:
            assert p.returncode != 0 and error in p.stderr, (action, p.stdout, p.stderr)
            assert json.loads(p.stderr)["ok"] is False
            return
        assert p.returncode == 0, (action, p.stderr)
        return json.loads(p.stdout)

    return run, calls, monitors, pending, env


def exercise(root):
    run, calls, monitors, pending, env = fixture(root)
    original = run("state")
    assert [m["fingerprint"] for m in original] == ["Virtual-1", "Samsung|G91F|TEST"]
    topology = "Samsung|G91F|TEST::Virtual-1"
    assert run("topology") == topology
    # Two adjacent logical rectangles. DP-1 is 2560 units wide at scale 2.
    layout = [dict(original[0], x=2560, mode="1280x720@60Hz", transform=1), dict(original[1], x=0)]
    for invalid in ([dict(layout[0], x=2559), layout[1]], [dict(m, disabled=True) for m in layout]):
        run("preview", invalid, error="Invalid display configuration")
        assert not calls() and not pending.exists()

    assert run("preview", layout) == {"ok": True, "timeout": 15}
    assert json.loads(pending.read_text()) == original
    applied = run("state")
    a, b = applied
    assert (a["mode"], a["transform"], a["x"], b["x"]) == ("1280x720@60", 1, 2560, 0)
    timer = calls()[-1]
    assert timer[0] == "systemd-run" and "--on-active=15s" in timer
    assert "--unit=" + UNIT in timer and "--setenv=XDG_STATE_HOME=" + env["XDG_STATE_HOME"] in timer
    assert timer[-3:] == ["/usr/bin/bash", str(HELPER), "rollback"]
    run("preview", original, error="Finish or revert")
    assert json.loads(pending.read_text()) == original and run("state") == applied
    before = len(calls())
    assert run("confirm")["ok"]  # Keep
    assert ["systemctl", "--user", "stop", UNIT + ".timer"] in calls()[before:]
    assert not pending.exists() and run("state") == applied
    assert run("rollback")["ok"] and run("state") == applied  # Late timer after Keep.

    run("profiles-save", "Default", applied, True)
    saved = run("profiles-list")["profiles"]
    assert saved == [dict(name="Default", topology=topology, displays=applied, automatic=True)]
    monitors.write_text(json.dumps([OUTPUTS[0], dict(OUTPUTS[1], serial="OTHER")]))
    before = calls()
    assert run("profiles-match")["matched"] is False and calls() == before
    monitors.write_text(json.dumps(OUTPUTS))
    assert run("profiles-match") == {"ok": True, "matched": True, "name": "Default"}
    assert run("state") == applied and not pending.exists()

    mirrored = [dict(applied[0], mirror="DP-1"), applied[1]]
    before = len(calls())
    run("preview", mirrored)
    assert 'output = "DP-1"' in calls()[before][-1]  # Enable source before mirror.
    assert run("state")[0]["mirror"] == "DP-1"
    assert run("revert")["ok"] and run("state") == applied and not pending.exists()

    before = len(calls())
    run("preview", [dict(applied[0], disabled=True), applied[1]])
    assert 'output = "DP-1"' in calls()[before][-1]  # Enable before disabling.
    assert run("state")[0]["disabled"]
    assert run(timer[-1])["ok"] and run("state") == applied and not pending.exists()
    run("confirm", error="expired")

    # The first output changes before the second silently ignores its rule.
    # Both that failure and a missing rollback timer must restore the snapshot.
    run("preview", original, IGNORE_OUTPUT="DP-1", error="Display hardware rejected")
    assert run("state") == applied and not pending.exists()
    run("preview", original, FAIL_TIMER="1", error="Could not schedule automatic rollback")
    assert run("state") == applied and not pending.exists()


def check():
    with tempfile.TemporaryDirectory(prefix="memphis-displays-") as directory:
        exercise(Path(directory).resolve())
    print("Display helper OK")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fake"]:
        fake(*sys.argv[2:])
    else:
        check()
