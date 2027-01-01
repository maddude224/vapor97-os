"""Only trial modes advertised by the current output. Keep a separate revert process."""
import json
import math
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import time

CONFIG = Path.home() / ".config/vapor98se/monitor.lua"
DURATION = 15


def current(info):
    return info["width"], info["height"], round(info["refreshRate"], 2)


def available(info):
    choices = {current(info)}
    for item in info.get("availableModes", ()):
        match = re.fullmatch(r"(\d+)x(\d+)@(\d+(?:\.\d+)?)Hz", item)
        if match:
            w, h, hz = match.groups()
            if int(w) >= 640 and int(h) >= 480 and 1 <= float(hz) <= 1000:
                choices.add((int(w), int(h), round(float(hz), 2)))
    return sorted(choices)


def command(info, mode):
    name, scale = info["name"], float(info["scale"])
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]+", name) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Unsupported output name or scale.")
    if mode not in available(info):
        raise ValueError("This mode is no longer available.")
    x, y = int(info.get("x", 0)), int(info.get("y", 0))
    transform = int(info.get("transform", 0))
    w, h, hz = mode
    return (f'hl.monitor({{ output = "{name}", mode = "{w}x{h}@{hz:g}", '
            f'position = "{x}x{y}", scale = {scale:g}, transform = {transform} }})')


def run(*args):
    return subprocess.run(["hyprctl", *args], timeout=5, check=True, capture_output=True,
                          text=True).stdout.strip()


def output(name):
    entries = json.loads(run("-j", "monitors"))
    if len(entries) != 1 or entries[0]["name"] != name:
        raise ValueError("Use Multiple Monitors on the Settings tab to adjust this layout.")
    return entries[0]


def change(lua):
    result = run("eval", lua)
    if result.casefold() != "ok":
        raise RuntimeError(result)


def trial(name, old, new):
    info = output(name)
    if current(info) != old:
        raise ValueError("The display has changed. Reopen Display Properties.")
    original, proposed = command(info, old), command(info, new)
    kept = False
    try:
        change(proposed)
        for _ in range(12):
            time.sleep(.2)
            actual = current(output(name))
            if actual[:2] == new[:2] and abs(actual[2] - new[2]) < .1:
                break
        else:
            raise ValueError("The display rejected that screen area or refresh rate.")
        print("ready", flush=True)
        # Timeout and EOF both revert, even if GTK freezes or the applet exits.
        if select.select([sys.stdin], [], [], DURATION)[0] and sys.stdin.readline() == "keep\n":
            CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=CONFIG.parent, mode="w", delete=False) as tmp:
                tmp.write("-- Vapor98 SE Display Properties\n" + proposed + "\n")
            Path(tmp.name).replace(CONFIG)
            kept = True
    finally:
        if not kept:
            change(original)
    print("kept" if kept else "reverted", flush=True)


def begin(info, mode):
    child = subprocess.Popen([sys.executable, "-B", __file__, info["name"],
                              json.dumps(current(info)), json.dumps(mode)],
                             text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             start_new_session=True)
    status = child.stdout.readline().strip()
    if status != "ready":
        child.wait()
        raise RuntimeError(status or "Unable to start the display test.")
    return child


def finish(child, keep):
    result = child.communicate("keep\n" if keep else "undo\n")[0].strip()
    if result not in ("kept", "reverted"):
        raise RuntimeError(result or "The display test did not complete.")
    return result == "kept"


if __name__ == "__main__":
    try:
        trial(sys.argv[1], tuple(json.loads(sys.argv[2])), tuple(json.loads(sys.argv[3])))
    except Exception as exc:
        print(str(exc), flush=True)
        raise SystemExit(1)
