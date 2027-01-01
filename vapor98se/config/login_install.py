"""Optional, administrator-run install for the greeter on Omarchy 4.6.3."""
from hashlib import sha256
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys
import tempfile
import tomllib

SPLASH = Path("/usr/share/omarchy/default/splash")
LUA = SPLASH / "greeter.lua"
CONF = Path("/etc/greetd/config.toml")
BACKUP = Path("/var/lib/vapor97-login")
BASE = Path("/usr/local/share/vapor97-login")
ORIGINAL = "e07c67efec43673e50efd38bd5c41e2632db31b757162029fa45230b8a5f871d"
LOGIN = "/usr/share/omarchy/bin/omarchy-system-login"
QML = ("Password", "Keyboard", "Layouts", "SplashColors")
FILES = ("greeter.qml", "Splash.qml", "taskbar-regular.ttf",
         "login-normal.png", "login-ok.png", "login-close.png", "login-cancel.png", "login-help.png")
COMMAND = "QT_QPA_PLATFORM=wayland quickshell --path /usr/share/omarchy/default/splash/ui/greeter.qml"


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def checked(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
            f"Expected a root-controlled file at {path}")
    return path.read_bytes()


def directory(path, mode):
    path.mkdir(parents=True, exist_ok=True, mode=mode)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
            f"Expected a root-controlled directory at {path}")


def write(path, data, mode=0o644):
    # Only replace complete files, on the same filesystem as the destination.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
        out.flush()
        os.fchmod(out.fileno(), mode)
        os.fsync(out.fileno())
    os.replace(out.name, path)


def identity(raw):
    config = tomllib.loads(raw.decode())
    account = config["default_session"]
    found = re.fullmatch(r"/usr/share/omarchy/default/splash/greeter ([a-z_][a-z0-9_-]*[$]?)", account["command"])
    require(found and account["user"] == "greeter", "Keeping custom greeter configuration.")
    user = found.group(1)
    require(pwd.getpwnam(user).pw_uid >= 1000, "Expected a regular desktop account.")
    return user


def normal_config(account, automatic):
    # Ask Omarchy to generate the file in a private staging tree. Only publish it
    # if the original is also a standard Omarchy configuration for this account.
    with tempfile.TemporaryDirectory(dir=BACKUP) as tmp:
        etc = Path(tmp) / "etc"
        (etc / "pam.d").mkdir(parents=True)
        (etc / "pam.d/omarchy-login").touch()
        (etc / "passwd").write_text(account + ":x:\n")
        subprocess.run([LOGIN, "--root", tmp, account] + (["--autologin"] if automatic else []),
                       check=True, env={"PATH": "/usr/bin"})
        return (etc / "greetd/config.toml").read_bytes()


def bundle(stage):
    files = {}
    for name in FILES:
        path = stage / name
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size < 2**20, f"Invalid login asset {name}")
        files[name] = path.read_bytes()
    ui = SPLASH / "ui"
    for name in QML:
        files[name + ".qml"] = checked(ui / (name + ".qml"))
    original = checked(ui / "greeter.qml")
    require(files["greeter.qml"] == original.replace(b"readonly property string user:", b"property string user:", 1),
            "The installed sign-in and PAM callbacks must remain intact.")
    # A changed system greeter stays in charge until the updated layout is reviewed.
    sources = [ui / name for name in ("greeter.qml", "Splash.qml", "Password.qml")]
    files["sources.sha256"] = "".join(f"{sha256(checked(p)).hexdigest()}  {p}\n" for p in sources).encode()
    digest = sha256(b"".join(sha256(files[k]).digest() for k in sorted(files))).hexdigest()[:16]
    directory(BASE, 0o755)
    folder = BASE / digest
    directory(folder, 0o755)
    for name, data in files.items():
        path = folder / name
        if path.exists():
            require(checked(path) == data, f"Keeping locally modified {path}")
        else:
            write(path, data)
    # Leave the package's original launch command available on both update and
    # failure. This config runs as greeter, before the desktop session exists.
    # VirtualBox's Wayland buffer import can fail before the user's Hyprland
    # environment loads. Apply the workaround only to this greeter process.
    vm = subprocess.run(["/usr/bin/systemd-detect-virt"], capture_output=True, text=True)
    environment = ("export QT_QUICK_BACKEND=software LIBGL_ALWAYS_SOFTWARE=1; "
                   if vm.stdout.strip() == "oracle" else "")
    launch = (environment + f"/usr/bin/sha256sum --status -c {folder}/sources.sha256 && "
              f"QT_QPA_PLATFORM=wayland quickshell --path {folder}/greeter.qml || {COMMAND}")
    return launch, vm.stdout.strip() == "oracle"


def install(stage):
    old_conf, old_lua = checked(CONF), checked(LUA)
    user = identity(old_conf)
    require(checked(Path("/etc/pam.d/omarchy-login")), "Omarchy login is missing.")
    default = normal_config(user, False)
    stock = sha256(old_lua).hexdigest() == ORIGINAL
    if stock:
        raw = old_lua
        require(old_conf in (default, normal_config(user, True)), "Keeping nonstandard greetd settings.")
    else:
        require(old_lua == checked(BACKUP / "installed.lua") and old_conf == default,
                "Keeping local changes to greeter.lua or greetd.")
        raw = checked(BACKUP / "original.lua")
    require(sha256(raw).hexdigest() == ORIGINAL and raw.count(COMMAND.encode()) == 1, "Unsupported launcher.")
    launch, virtualbox = bundle(stage)
    updated = raw.replace(COMMAND.encode(), launch.encode())
    if virtualbox:
        # VirtualBox reports misleading physical dimensions. Match the desktop
        # scale without forcing a mode that another guest might not support.
        updated = (b'hl.monitor({output="Virtual-1",mode="preferred",position="0x0",scale=1})\n'
                   + updated)
    if Path("/usr/bin/luac").exists():
        subprocess.run(["/usr/bin/luac", "-p", "-"], input=updated, check=True, cwd=BACKUP)
    if stock:
        write(BACKUP / "original.lua", raw, 0o600)
        write(BACKUP / "original.toml", old_conf, 0o600)
    write(BACKUP / "installed.lua", updated, 0o600)
    write(BACKUP / "installed.toml", default, 0o600)
    write(LUA, updated)
    try:
        if old_conf != default:
            write(CONF, default)
    except OSError:
        write(LUA, old_lua)
        raise
    print("Windows Memphis login ready at boot and logoff. Automatic desktop login is off.")
    print("Backup directory", BACKUP)


def restore():
    old_conf, old_lua = checked(CONF), checked(LUA)
    raw, saved = checked(BACKUP / "original.lua"), checked(BACKUP / "original.toml")
    require(sha256(raw).hexdigest() == ORIGINAL, "Unrecognized original greeter.")
    require(old_lua in (raw, checked(BACKUP / "installed.lua")), "Keeping updated greeter.lua.")
    require(old_conf in (saved, checked(BACKUP / "installed.toml")), "Keeping updated greetd configuration.")
    identity(saved)
    write(LUA, raw)
    write(CONF, saved)
    print("Restored the original login screen and automatic login preference.")


if __name__ == "__main__":
    require(os.geteuid() == 0, "Run the login installation through sudo.")
    os.umask(0o022)
    directory(BACKUP, 0o700)
    if len(sys.argv) == 3 and sys.argv[1] == "apply":
        install(Path(sys.argv[2]))
    elif sys.argv[1:] == ["restore"]:
        restore()
    else:
        sys.exit("Usage: login_install.py apply STAGE | restore")
