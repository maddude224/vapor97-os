"""Memphis integration for the bundled Omarchy Display Manager helper."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess

import monitor_model as model

HELPER = Path(__file__).resolve().parent/"display_manager/bin/display-manager"
STATE = Path.home()/".local/state/vapor98se"
ROOT = STATE/"omarchy-display-manager"
PENDING = ROOT/"pending.json"
PROFILES = ROOT/"profiles.json"


def run(action,*args):
    result = subprocess.run(["/usr/bin/bash",str(HELPER),action,*args],
                            env=dict(os.environ,XDG_STATE_HOME=str(STATE)),
                            text=True,capture_output=True,timeout=45,check=False)
    if result.returncode:
        try:
            detail = json.loads(result.stderr)["error"]
        except (ValueError,KeyError,TypeError):
            detail = result.stderr.strip() or "Display Manager is unavailable."
        raise RuntimeError(detail)
    return json.loads(result.stdout)


def live():
    return model.normalize(run("state"))


def identity(rows):
    return sorted((r["name"],r["fingerprint"]) for r in rows)


def same(a,b):
    if identity(a)!=identity(b):
        return False
    for left,right in zip(model.config(a),model.config(b)):
        x,y = left.pop("mode","@0"),right.pop("mode","@0")
        if (left!=right or x.partition("@")[0]!=y.partition("@")[0] or
                abs(float(x.partition("@")[2])-float(y.partition("@")[2]))>.25):
            return False
    return True


def preview(before,proposed):
    config = model.config(proposed)
    if not same(before,live()):
        raise ValueError("The monitor setup changed. Click Refresh before trying again.")
    return run("preview",json.dumps(config))


def keep(proposed):
    current = live()
    if not same(proposed,current):
        run("revert")
        raise ValueError("The displays changed during the test. The layout was not saved.")
    run("confirm")
    # Record the port-to-panel mapping too. Do not restore the wrong layout
    # when two monitors with the same dimensions trade connectors.
    panels = dict(identity(current))
    data = [dict(row,fingerprint=panels[row["name"]]) for row in model.config(current)]
    run("profiles-save","Default",json.dumps(data),"true")
    return current


def revert():
    run("revert")
    return live()


def restore():
    """Run on Memphis login and stable connector changes, never during a trial."""
    if not PROFILES.exists() or PENDING.exists():
        return
    current = live()
    key = model.topology(current)
    profile = next((p for p in run("profiles-list")["profiles"]
                    if p["topology"]==key and p["automatic"]),None)
    if not profile:
        return
    rows = profile["displays"]
    if identity(rows)!=identity(current):
        return
    desired = deepcopy(current)
    saved = {row["name"]:row for row in rows}
    for row in desired:
        setting = saved[row["name"]]
        if not setting["disabled"] and setting["mode"] not in row["modes"]:
            return
        row.update(setting)
    desired = model.normalize(desired)
    if not same(current,desired) and not PENDING.exists():
        run("profiles-match")


class Watch:
    """Debounce output changes using the taskbar's existing GDK clock tick."""
    def __init__(self):
        self.ports = None
        self.wait = 0

    def tick(self,monitors,submit):
        ports = tuple(sorted((m.get_connector() or "",m.get_model() or "") for m in monitors))
        if self.ports!=ports:
            self.ports,self.wait = ports,2
        elif self.wait and ports:
            self.wait -= 1
            if not self.wait and PROFILES.exists():
                submit(restore)
