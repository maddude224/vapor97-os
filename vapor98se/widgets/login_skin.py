"""Build the Memphis view from the installed Omarchy greeter as the desktop user."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys

import login_face

HERE = Path(__file__).resolve().parent
UI = Path("/usr/share/omarchy/default/splash/ui")
SUPPORTED = {
    "Splash.qml": "f11d37eea0fecc36b53fc2ab4027c4f8af7bc993da154e7efc78256dafe21647",
    "greeter.qml": "7efbf6ad3e183836bee11bfff9a4af5e27350fe0e1422688039e5683ae18092d",
    "Password.qml": "3669d1322c51b0d6fc5a1dd08d08c2c0ad75deb9465c60241fc198d3b40a6662",
}


def view(original):
    layout = (HERE / "memphis-login.qml.in").read_text()
    prefix = original[:original.index("  Logo {")].replace("color: colors.background", 'color: "#008080"')
    switcher = original[original.index("  // The layout the password"):original.index('  Rectangle {\n    visible: window.shell.phase === "progress"')]
    keys = original[original.index("  // Keys arrive"):]
    # Keep the native compose, masking model, repeat handling and keyboard layout
    # switch. Tab moves between fields here, never displaying a password.
    keys = keys.replace("  TextInput {", "  TextInput {\n    id: passwordKeys")
    keys = keys.replace("window.reveal(!window.password.revealed)", "nameBox.forceActiveFocus()")
    keys = keys.replace("window.reveal(true, true)", "window.reveal(false)")
    keys = keys.replace("window.shell.dismiss()", "window.resetLogin()")
    keys = keys.replace("window.shell.submit()", "window.acceptLogin()")
    keys = keys.replace("      const action =", """      if (event.key === Qt.Key_F1) {
        panel.helpOpen = !panel.helpOpen
        return
      }
      if (event.key === Qt.Key_U && (event.modifiers & Qt.AltModifier)) {
        nameBox.forceActiveFocus()
        nameBox.selectAll()
        return
      }
      const action =""")
    return prefix + layout + "\n" + switcher + keys


def build(out):
    for name, digest in SUPPORTED.items():
        if sha256((UI / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Unsupported Omarchy greeter version ({name}). Keeping current login.")
    out.mkdir(mode=0o700)
    # Only the account name becomes editable. PAM callbacks, session command,
    # error handling and the system password model come from Omarchy.
    source = (UI / "greeter.qml").read_text()
    themed = source.replace("readonly property string user:", "property string user:", 1)
    (out / "greeter.qml").write_text(themed)
    (out / "Splash.qml").write_text(view((UI / "Splash.qml").read_text()))
    for name in ("Keyboard.qml", "Layouts.qml", "Password.qml", "SplashColors.qml"):
        shutil.copyfile(UI / name, out / name)
    shutil.copyfile(HERE / "taskbar-regular.ttf", out / "taskbar-regular.ttf")
    login_face.render(out)
    for qml in out.glob("*.qml"):
        subprocess.run(["/usr/lib/qt6/bin/qmlformat", qml], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: login_skin.py NEW_STAGE_FOLDER")
    build(Path(sys.argv[1]))
