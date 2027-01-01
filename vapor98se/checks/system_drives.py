"""All connections are fakes. Never mount or disconnect a real drive."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import system_drives as drives


def mount(uri):
    item = Mock()
    item.get_root.return_value.get_uri.return_value = uri
    item.can_unmount.return_value = True
    return item


class Shares(unittest.TestCase):
    def test_gio_callbacks(self):
        # Fake the async results and verify that only our retained GMount can
        # receive a non-forced unmount, even after a repeated request.
        import bar_system
        repo = SimpleNamespace(Gio=Mock(),Gtk=Mock(),GLib=Mock(Error=RuntimeError))
        self.enterContext(patch.dict(sys.modules,{"gi":SimpleNamespace(repository=repo),
                                                  "gi.repository":repo}))
        repo.Gio.Cancellable.new.return_value.is_cancelled.return_value = False
        repo.GLib.get_user_runtime_dir.return_value = "/run/user/1000"
        explorer = self.enterContext(patch.object(bar_system,"explorer"))
        dialog = object.__new__(drives.Drives)
        dialog.shares = drives.Shares(Mock())
        dialog.win,dialog.paper,dialog.field = Mock(),Mock(),Mock()
        dialog.action,dialog.open,dialog.busy = "map",True,None
        uri = "smb://storage/test"
        dialog.field.get_text.return_value = uri
        dialog.begin()
        target = repo.Gio.File.new_for_uri.return_value
        target.mount_enclosing_volume.assert_called_once()
        dialog.mapped(target,Mock())
        current = mount(uri)
        gvfs = "/run/user/1000/gvfs/smb-share:server=storage,share=test"
        current.get_root.return_value.get_path.return_value = gvfs
        target.find_enclosing_mount_finish.return_value = current
        dialog.found(target,Mock())
        explorer.assert_called_once_with(str(Path(gvfs)))
        self.assertEqual(dialog.shares.owned,{uri:current})
        dialog.begin()
        target.mount_enclosing_volume.assert_called_once()
        dialog.action,dialog.selected = "disconnect",uri
        dialog.choose("ok")
        current.unmount_with_operation.assert_called_once_with(
            repo.Gio.MountUnmountFlags.NONE,None,dialog.busy,dialog.disconnected)
        dialog.disconnected(current,Mock())
        self.assertFalse(dialog.shares.owned)

    def test_path(self):
        self.assertEqual(drives.share_uri(r"\\NAS\Music & More"), "smb://nas/Music%20%26%20More")
        self.assertEqual(drives.share_uri("smb://Nas/My%20Files/"), "smb://nas/My%20Files")
        self.assertEqual(drives.share_uri(r"\\nas\100%"), "smb://nas/100%25")
        for invalid in ("", "file:///etc", "/dev/sda", "sftp://host/users", "smb://host",
                        "smb://host/%2e%2e", "smb://host/docs/folder", r"\\nas\..\etc",
                        "smb://guest@host/docs", "smb://guest:secret@host/docs",
                        "smb://nas/%00", "smb://nas/share%2Fetc", "smb://nas/share?abc",
                        r"\\nas\..\test",r"\\..\share","smb://host:445/foo"):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                drives.share_uri(invalid)

    def test_only_owned(self):
        shares = drives.Shares(Mock())
        uri = "smb://storage/test"
        good = mount(uri)
        other = mount(uri)
        with self.assertRaises(ValueError):
            shares.selected(uri)
        with self.assertRaises(ValueError):
            shares.remember(uri,mount("file:///mnt/usb"))
        shares.remember(uri,good)
        with self.assertRaises(ValueError):
            shares.remember(uri,other)
        shares.forget(other,uri)
        self.assertIs(shares.selected(uri),good)
        good.can_unmount.return_value = False
        with self.assertRaises(ValueError):
            shares.selected(uri)
        shares.forget(good,uri)
        shares.forget(good,uri)
        shares.app.hold.assert_called_once()
        shares.app.release.assert_called_once()
        self.assertFalse(shares.owned)

    def test_explorer_paths(self):
        root = Mock()
        runtime = "/run/user/1000"
        root.get_path.return_value = runtime+"/gvfs/smb-share:server=test,share=docs"
        self.assertEqual(drives.local_path(root,runtime),str(Path(root.get_path.return_value)))
        for path in (None, "/dev/sda", "/etc", runtime+"/gvfs/..",runtime+"/gvfs/../bad",
                     runtime+"/gvfs-share/something",runtime+"/gvfs"):
            root.get_path.return_value = path
            self.assertIsNone(drives.local_path(root,runtime))

    def test_never_disconnect_without_selection(self):
        dialog = object.__new__(drives.Drives)
        dialog.action,dialog.selected,dialog.busy = "disconnect",None,None
        dialog.shares = drives.Shares(Mock())
        uri = "smb://storage/test"
        dialog.shares.remember(uri,mount(uri))
        dialog.begin = Mock()
        dialog.choose("ok")
        dialog.begin.assert_not_called()
        dialog.choose(uri)
        dialog.choose("ok")
        dialog.begin.assert_called_once()
        dialog.shares.owned.clear()
        self.assertFalse(dialog.enabled())


if __name__=="__main__":
    unittest.main()
