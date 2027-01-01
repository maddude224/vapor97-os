"""English Windows 98 SE Programs tree and available Memphis counterparts."""
import shutil


# Only real local applications can enable an optional shortcut. Never guess a
# command from the historic label, or invoke a similarly named maintenance tool.
DESKTOP_IDS = {
    "calculator": ("omacalc", "org.gnome.Calculator", "org.kde.kcalc", "galculator"),
    "imaging": ("omaview", "org.gnome.Loupe", "org.kde.gwenview", "org.xfce.ristretto"),
    "paint": ("com.github.PintaProject.Pinta", "org.kde.kolourpaint", "org.gnome.Drawing"),
    "wordpad": ("libreoffice-writer", "abiword", "omawrite"),
    "address": ("org.gnome.Contacts", "org.kde.kaddressbook"),
    "charmap": ("gucharmap", "org.kde.kcharselect", "org.gnome.Characters"),
    "recorder": ("org.gnome.SoundRecorder", "org.kde.krecorder"),
    "wmp": ("mpv", "vlc", "org.gnome.Showtime", "io.github.celluloid_player.Celluloid"),
    "minesweeper": ("org.gnome.Mines", "org.kde.kmines"),
    "solitaire": ("sol", "org.kde.kpat"),
    "sysmon": ("org.gnome.SystemMonitor", "org.kde.plasma-systemmonitor", "btop"),
}


def resolve():
    """Take a fresh snapshot on Start so installing/removing an app takes effect."""
    from gi.repository import Gio

    actions = {}
    if shutil.which("omarchy-launch-browser"):
        actions["ie"] = "web"
    if shutil.which("gtk-launch"):
        installed = {app.get_id(): app for app in Gio.AppInfo.get_all() if app.should_show()}
        mail = Gio.AppInfo.get_default_for_uri_scheme("mailto")
        if mail and mail.get_id():
            actions["outlook"] = "app:" + mail.get_id()
        elif shutil.which("omarchy-webapp-handler-hey"):
            actions["outlook"] = "mail"
        for key, candidates in DESKTOP_IDS.items():
            for stem in candidates:
                app = installed.get(stem + ".desktop")
                if app and app.get_executable() and shutil.which(app.get_executable()):
                    actions[key] = "app:" + app.get_id()
                    break
    return actions


def build(available=None):
    """Use the same menu rows for enabled shortcuts and inert, grey labels."""
    actions = {"notepad": "notes", "terminal": "terminal", "explorer": "home",
               "cd": "music", "volume": "volume-panel", "sysinfo": "system-properties"}
    if available:
        actions.update(available)

    def entry(key, label):
        return ("program:" + key, label, actions.get(key))

    def folder(label, *children):
        return ("program:folder", label, list(children))

    return [
        folder("Accessories",
            folder("Accessibility",
                entry("accesswiz", "Accessibility Wizard"),
                entry("magnifier", "Magnifier")),
            folder("Communications",
                entry("dialup", "Dial-Up Networking"),
                entry("cable", "Direct Cable Connection"),
                entry("hyperterm", "HyperTerminal"),
                entry("dialer", "Phone Dialer")),
            folder("Entertainment",
                entry("cd", "CD Player"),
                entry("dvd", "DVD Player"),
                entry("recorder", "Sound Recorder"),
                entry("volume", "Volume Control"),
                entry("wmp", "Windows Media Player")),
            folder("Games",
                entry("freecell", "FreeCell"),
                entry("hearts", "Hearts"),
                entry("minesweeper", "Minesweeper"),
                entry("solitaire", "Solitaire")),
            folder("Internet Tools",
                entry("internetwiz", "Internet Connection Wizard"),
                entry("chat", "Microsoft Chat"),
                entry("frontpage", "Microsoft FrontPage Express"),
                entry("netmeeting", "NetMeeting"),
                entry("webserver", "Personal Web Server"),
                entry("webwiz", "Web Publishing Wizard")),
            folder("System Tools",
                entry("backup", "Backup"),
                entry("charmap", "Character Map"),
                entry("clipboard", "Clipboard Viewer"),
                entry("compression", "Compression Agent"),
                entry("cleanup", "Disk Cleanup"),
                entry("defrag", "Disk Defragmenter"),
                entry("fat32", "Drive Converter (FAT32)"),
                entry("drivespace", "DriveSpace"),
                entry("maintenance", "Maintenance Wizard"),
                entry("netwatch", "Net Watcher"),
                entry("resources", "Resource Meter"),
                entry("scandisk", "ScanDisk"),
                entry("tasks", "Scheduled Tasks"),
                entry("sysinfo", "System Information"),
                entry("sysmon", "System Monitor"),
                entry("welcome", "Welcome to Windows")),
            entry("address", "Address Book"),
            entry("calculator", "Calculator"),
            entry("imaging", "Imaging"),
            entry("notepad", "Notepad"),
            entry("paint", "Paint"),
            entry("sync", "Synchronize"),
            entry("wordpad", "WordPad")),
        folder("Online Services",
            entry("aol", "America Online"),
            entry("att", "AT&T WorldNet Service"),
            entry("compuserve", "CompuServe"),
            entry("prodigy", "Prodigy Internet")),
        ("program:startup", "StartUp", [("", "(Empty)", None)]),
        entry("ie", "Internet Explorer"),
        entry("terminal", "MS-DOS Prompt"),
        entry("outlook", "Outlook Express"),
        entry("explorer", "Windows Explorer"),
    ]
