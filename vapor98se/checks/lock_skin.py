"""Validate the skin against this host's Omarchy installation without activating it."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import lock_skin as skin


def check():
    with tempfile.TemporaryDirectory() as tmp:
        plugin = Path(tmp) / skin.ID
        skin.stage(plugin)
        for name in ("Service.qml", "FingerprintModel.js", "poster.sh"):
            assert (plugin / name).read_bytes() == (skin.STOCK / name).read_bytes()
        original = (skin.STOCK / "LockView.qml").read_text()
        themed = (plugin / "LockView.qml").read_text()
        assert original[original.index("        onTextChanged:"):original.index("      Text {")] in themed
        assert themed.count("TextInput {") == 1 and "echoMode: TextInput.Password" in themed
        assert "passwordMaskDelay: 0" in themed and "passwordInput.accepted()" in themed
        assert "inputField.border" not in themed
        images = set()
        for name in ("normal", "cancel", "ok", "close"):
            face = cairo.ImageSurface.create_from_png(str(plugin / f"memphis-{name}.png"))
            assert (face.get_width(), face.get_height()) == (284, 102)
            images.add(bytes(face.get_data()))
            saver = cairo.ImageSurface.create_from_png(str(plugin / f"saver-{name}.png"))
            images.add(bytes(saver.get_data()))
        assert len(images) == 8 and "saverRequest.protectedSaver" in themed
        try:
            skin.styled_view(original + "// layout changed")
        except ValueError:
            pass
        else:
            raise AssertionError("Unknown lock view was accepted")
        with patch.object(skin, "status", return_value={"locked": True}), patch.object(skin, "run") as call:
            try:
                skin.require_unlocked()
            except RuntimeError:
                pass
            else:
                raise AssertionError("Must not change an active lock")
            call.assert_not_called()
        print("PASS staged screen saver, QML, panel states, native service and input handlers, lock guard")


if __name__ == "__main__":
    check()
