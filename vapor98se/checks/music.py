"""Run a silent smoke test. Uses a private queue and no desktop player session."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import music
import albumart


def wait_for(player, predicate):
    for _ in range(80):
        player.poll()
        if predicate(player.state):
            return
        time.sleep(.12)
    raise RuntimeError("Timed out waiting for playback")


def check():
    real = subprocess.Popen

    def silent(cmd, *args, **kwargs):
        if cmd[0] == "mpv":
            cmd = [s for s in cmd if not s.startswith("--script=")] + ["--ao=null", "--volume=0"]
        return real(cmd, *args, **kwargs)

    with tempfile.TemporaryDirectory() as work, patch.object(subprocess, "Popen", silent):
        music.RUNTIME = music.BASE = Path(work)
        music.PLAYER = Path(work) / "player.sock"
        music.LIB = Path(work) / "library.json"
        player = music.Player()
        assert os.statvfs(player.root).f_flag & os.ST_RDONLY, "Mount must be read-only"
        songs = music.scan(player.root, {})
        assert len(songs) >= 2
        player.items = {s["path"]: s for s in songs}
        player.online = False
        try:
            player.dispatch("play", songs[0]["path"])
            wait_for(player, lambda s: s["position"] > .2)
            player.dispatch("play-pause")
            wait_for(player, lambda s: s["status"] == "Paused")
            player.dispatch("play-pause")
            wait_for(player, lambda s: s["status"] == "Playing")
            for action, index in [("next", 1), ("previous", 0), ("previous", -1), ("next", 0)]:
                player.dispatch(action)
                wait_for(player, lambda s: s["path"] == songs[index]["path"] and s["position"] > .1)
            player.dispatch("seek", 30)
            wait_for(player, lambda s: s["position"] > s["duration"] * .2)
            print(f"PASS   {len(songs)} tracks, read-only, decode, pause/resume, skip, wrap and seek")
        finally:
            player.stop()


if __name__ == "__main__":
    check()
