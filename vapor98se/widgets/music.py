"""Local-only player controls and read-only network library index for Vaporwave 98 SE."""
import json
import os
import random
import re
import socket
import subprocess
import threading
import time
import tomllib
from pathlib import Path
from queue import SimpleQueue

BASE = Path.home() / ".local/state/vapor98se-music"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "vapor98se-music"
LIB = BASE / "library.json"
SIGNAL = RUNTIME / "commands"
PLAYER = RUNTIME / "mpv.sock"
STATE = RUNTIME / "now.json"
TYPES = {".flac", ".mp3", ".m4a", ".ogg", ".opus", ".wav", ".aac", ".aiff", ".alac", ".wma", ".ape", ".wv"}
CONFIG = Path.home() / ".config/vapor98se/music.toml"


def read(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(path)


def current():
    return read(STATE, {})


def read_library():
    return read(LIB, [])


def control(action, path=""):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
        s.setblocking(False)
        try:
            s.sendto(json.dumps([action, path]).encode(), str(SIGNAL))
            return True
        except OSError:
            return False


def natural(s):
    return re.sub(r"\d+", lambda m: m[0].zfill(10), s.casefold())


def describe(file, stamp):
    import mutagen
    try:
        data = mutagen.File(file, easy=True)
        seconds = round(float(data.info.length), 2)
        tags = data.tags or {}
    except Exception:
        seconds, tags = 0, {}

    def field(name):
        value = tags.get(name)
        if not value:
            return ""
        if isinstance(value, (list, tuple)):
            value = value[0]
        return " ".join(str(value).split())[:300]

    def number(value):
        m = re.match(r"(\d{1,5})", value.strip())
        return int(m[1]) if m else 0

    artist = field("artist") or field("albumartist")
    album = field("album")
    title = field("title")
    if not title:
        # Older rips may only have album, artist and track tags.
        rip = re.match(r"^\d+-(.+?)-(.+?)-[A-Za-z0-9]{2,12}$", file.stem)
        if rip and "_" in rip[1]:
            title = rip[2].replace("_", " ").title()
            guest = re.search(r"_(with|feat\.?|ft\.?)_(.+)", rip[1], re.I)
            if guest:
                title += " (" + guest[1] + " " + guest[2].replace("_", " ").title().replace("Dj ", "DJ ") + ")"
        else:
            title = re.sub(r"^\d+[ ._-]+", "", file.stem).replace("_", " ") or file.stem
    return dict(path=str(file), title=title, album=album or file.parent.name,
                artist=artist or "Unknown artist", albumartist=field("albumartist") or artist,
                tag_album=album, disc=number(field("discnumber")), track=number(field("tracknumber")) or number(file.stem),
                duration=seconds, stamp=stamp)


def check_mount(root):
    if not os.path.ismount(root):
        raise OSError("Music share is not mounted")
    if not (os.statvfs(root).f_flag & os.ST_RDONLY):
        raise OSError("Music share must be mounted read-only")


def scan(root, previous):
    # A dropped mount or failed listing must not wipe a previously valid index.
    items = []
    def fail(e):
        raise e
    check_mount(root)
    for folder, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and not (Path(folder) / d).is_symlink()]
        for name in names:
            file = Path(folder) / name
            if file.suffix.lower() not in TYPES or name.startswith(".") or file.is_symlink() or "\n" in name or "\r" in name:
                continue
            st = file.stat()
            stamp = [st.st_mtime_ns, st.st_size]
            old = previous.get(str(file))
            items.append(old if old and old["stamp"] == stamp else describe(file, stamp))
    return sorted(items, key=lambda t: (natural(os.path.dirname(t["path"])), t["disc"], t["track"], natural(t["path"])))


def mpv(*commands):
    replies = {}
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(.45)
            s.connect(str(PLAYER))
            with s.makefile("r", encoding="utf-8", errors="replace") as stream:
                for idx, command in enumerate(commands):
                    s.sendall((json.dumps(dict(command=command, request_id=idx)) + "\n").encode())
                for line in stream:
                    result = json.loads(line)
                    if "request_id" in result:
                        replies[result["request_id"]] = result.get("data")
                    if len(replies) == len(commands):
                        break
    except (OSError, ValueError):
        return None
    return [replies.get(i) for i in range(len(commands))] if len(replies) == len(commands) else None


class Player:
    def __init__(self):
        config = tomllib.loads(CONFIG.read_text()) if CONFIG.exists() else {}
        self.root = Path(config.get("folder", "/mnt/dell-music"))
        self.online = config.get("online_art", True)
        self.interval = max(60, int(config.get("refresh_seconds", 300)))
        self.items = {i["path"]: i for i in read_library() if Path(i["path"]).is_relative_to(self.root)}
        self.state = dict(status="Stopped", scanning=False, revision=0, art="", position=0, error="")
        self.player = None
        self.next_scan = 0
        self.results = SimpleQueue()
        self.covers = SimpleQueue()
        self.pending = None
        self.select(read(BASE / "last.json", ""))
        threading.Thread(target=self.cover_worker, daemon=True).start()

    def select(self, path, refresh=False):
        track = self.items.get(path) or next(iter(self.items.values()), {})
        if track and (refresh or self.state.get("path") != track["path"]):
            self.state.update(track, position=0, art="")
            self.covers.put(track)

    def cover_worker(self):
        from albumart import resolve
        while True:
            item = self.covers.get()
            while not self.covers.empty():
                item = self.covers.get()
            art = resolve(item["path"], item["albumartist"], item["tag_album"], self.online)
            self.results.put(("art", (item["path"], art)))

    def start_scan(self):
        if self.state["scanning"]:
            return
        self.state.update(scanning=True)
        def work():
            try:
                # Touch the directory first to trigger on-demand mounting.
                with os.scandir(self.root) as entries:
                    next(entries, None)
                self.results.put(("index", scan(self.root, self.items)))
            except Exception as exc:
                print("Library unavailable:", type(exc).__name__, flush=True)
                self.results.put(("offline", None))
        threading.Thread(target=work, daemon=True).start()

    def receive(self):
        while not self.results.empty():
            kind, data = self.results.get()
            if kind == "art":
                if self.state.get("path") == data[0]:
                    self.state.update(art=data[1])
                continue
            self.state.update(scanning=False)
            self.next_scan = time.monotonic() + (30 if kind == "offline" else self.interval)
            if kind == "offline":
                self.state.update(error="Dell Music offline. Reconnecting…")
                self.pending = None
                continue
            first = self.state["revision"] == 0
            changed = data != list(self.items.values())
            if changed or first:
                write(LIB, data)
                self.state["revision"] = time.time_ns()
                self.items = {item["path"]: item for item in data}
                if not self.player:
                    self.select(self.state.get("path") or read(BASE / "last.json", ""), True)
            elif not self.state.get("art") and data:
                self.covers.put(self.items.get(self.state.get("path"), data[0]))
            if not data and not self.player:
                self.state.update(path="", art="", title="", album="", artist="", duration=0, position=0)
            self.state["error"] = "" if data else "No songs in Music"
            if self.pending and data:
                pending, self.pending = self.pending, None
                self.dispatch(*pending)

    def play(self, path, shuffle=False):
        if path not in self.items:
            return
        try:
            check_mount(self.root)
        except OSError as error:
            self.state.update(error=str(error))
            return
        if self.player:
            self.stop()
        tracks = list(self.items)
        if shuffle:
            random.shuffle(tracks)
            path = tracks[0]
        queue = RUNTIME / "tracks.m3u"
        queue.write_text("#EXTM3U\n" + "\n".join(tracks) + "\n")
        PLAYER.unlink(missing_ok=True)  # private IPC socket in the guest's runtime dir
        cmd = ["mpv", "--no-config", "--no-video", "--no-audio-display", "--no-autoload-files",
               "--no-load-scripts", "--script=/usr/lib/mpv-mpris/mpris.so", "--no-input-terminal",
               "--no-resume-playback", "--no-save-position-on-quit", "--no-terminal",
               "--input-ipc-server=" + str(PLAYER), "--playlist-start=" + str(tracks.index(path))]
        self.player = subprocess.Popen(cmd + ["--playlist=" + str(queue)], stdin=subprocess.DEVNULL)
        self.select(path)
        write(BASE / "last.json", path)
        self.state.update(status="Playing", error="", position=0)

    def stop(self):
        if self.player is not None and self.player.poll() is None:
            self.player.terminate()
            try:
                self.player.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.player.kill()
                self.player.wait()
        self.player = None
        self.state.update(status="Stopped", position=0)

    def dispatch(self, action, path=""):
        if action == "rescan":
            self.start_scan()
        elif action == "stop":
            self.stop()
        elif action not in ("play", "play-pause", "next", "previous", "shuffle", "seek"):
            return
        elif self.player and action == "play-pause":
            mpv(["cycle", "pause"])
        elif self.player and action == "seek":
            mpv(["seek", max(0, min(100, float(path))), "absolute-percent"])
        elif self.player and action in ("next", "previous"):
            indexes = mpv(["get_property", "playlist-pos"], ["get_property", "playlist-count"])
            if indexes and indexes[0] is not None and indexes[1]:
                direction = 1 if action == "next" else -1
                mpv(["playlist-play-index", (indexes[0] + direction) % indexes[1]])
        elif not self.items or self.state.get("error"):
            self.pending = (action, path)
            self.start_scan()
        elif action != "seek":
            choice = path or self.state.get("path") or next(iter(self.items))
            if action in ("previous", "next") and choice in self.items:
                tracks = list(self.items)
                choice = tracks[(tracks.index(choice) + (1 if action == "next" else -1)) % len(tracks)]
            self.play(choice, action == "shuffle")

    def poll(self):
        if self.player is None:
            return
        status = self.player.poll()
        if status is not None:
            self.stop()
            if status:
                self.state.update(error="Can't play this track. Check the Music share.")
            return
        props = mpv(*[["get_property", key] for key in ("path", "pause", "time-pos", "duration")])
        if not props or props[0] not in self.items:
            return
        path, paused, pos, length = props
        if path != self.state.get("path"):
            self.select(path)
            write(BASE / "last.json", path)
        self.state.update(status="Paused" if paused else "Playing", position=round(pos or 0, 2),
                          duration=round(length or self.items[path]["duration"], 2))

    def run(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
            SIGNAL.unlink(missing_ok=True)
            listener.bind(str(SIGNAL))
            listener.settimeout(.4)
            prev = {}
            while True:
                self.receive()
                if time.monotonic() >= self.next_scan:
                    self.start_scan()
                self.poll()
                if prev != self.state:
                    write(STATE, self.state)
                    prev = self.state.copy()
                try:
                    msg = json.loads(listener.recv(32768))
                    self.dispatch(*msg)
                except (socket.timeout, ValueError, TypeError):
                    continue


if __name__ == "__main__":
    os.umask(0o077)
    for directory in (RUNTIME, BASE):
        directory.mkdir(parents=True, exist_ok=True)
    Player().run()
