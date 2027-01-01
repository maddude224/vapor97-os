"""Offline Windows Update fixtures. No system command, account or package operation."""
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import update_model as model


class Update(unittest.TestCase):
    def setUp(self):
        self.popen = self.enterContext(patch.object(model.subprocess,"Popen"))
        self.kill = self.enterContext(patch.object(model.os,"killpg",create=True))
        self.enterContext(patch.object(model.signal,"SIGKILL",9,create=True))
        self.enterContext(patch.object(model,"ROOT",model.PACKAGED))
        self.enterContext(patch.object(model,"PACMAN_LOG"))
        self.enterContext(patch.object(model,"REBOOT"))
        tmp = self.enterContext(patch.object(model.tempfile,"TemporaryDirectory"))
        tmp.return_value.__enter__.return_value = "/tmp/fixture"
        model.PACMAN_LOG.open.return_value = io.BytesIO()
        model.REBOOT.is_file.return_value = False

    def responses(self,*steps):
        items = []
        for step in steps:
            if isinstance(step, OSError):
                items.append(step)
                continue
            with_process = Mock()
            proc = Mock(pid=444)
            with_process.__enter__ = Mock(return_value=proc)
            with_process.__exit__ = Mock(return_value=False)
            if step == "timeout":
                proc.communicate.side_effect = model.subprocess.TimeoutExpired("checkupdates",60)
            else:
                code,value,*error = step
                proc.returncode = code
                proc.communicate.return_value = (value,error[0] if error else "")
            items.append(with_process)
        self.popen.side_effect = items

    def test_commands(self):
        self.assertEqual(model.command(), ["/usr/share/omarchy/bin/omarchy","update"])
        self.assertEqual(model.CHANNELS, ("stable","rc","edge","dev"))
        for channel in model.CHANNELS:
            self.assertEqual(model.command(channel), [model.CLI,"channel","set",channel])
        for bad in ("", "Stable","rc ", "edge\n", "dev; exit", "--force", 0, ["stable"]):
            with self.assertRaises(ValueError):
                model.command(bad)
        self.popen.assert_not_called()

    def test_history(self):
        model.PACMAN_LOG.open.return_value = io.BytesIO(b"""
[2026-01-03 10:10] [ALPM] installed linux (6.9.7-1)
[2026-01-06T19:40:30+0000] [ALPM] upgraded omarchy (4.6.1-1 -> 4.6.3-1)
[2026-01-06T19:42:30+0000] [ALPM] removed foo (4.0-1)
[2026-01-06T19:43:30+0000] [ALPM-SCRIPTLET] installed fake (1.0)
[2026-01-07T09:20:04+0700] [ALPM] downgraded pkg-name (1:3.0-1 -> 1:2.9-1)
""")
        model.REBOOT.is_file.return_value = True
        self.responses((0,"4.6.3\n"),(0,"RC\n"))
        data = model.status()
        self.assertEqual((data.version,data.channel,data.reboot),("4.6.3","rc",True))
        self.assertEqual(data.history,[("2026-01-07","pkg-name","1:2.9-1"),
                                       ("2026-01-06","omarchy","4.6.3-1"),
                                       ("2026-01-03","linux","6.9.7-1")])
        self.assertEqual([call.args[0] for call in self.popen.call_args_list],
                         [(model.CLI+"-version",),(model.CLI+"-channel-current",)])

    def test_history_limit(self):
        lines = [f"[2026-12-24T20:22:12+0000] [ALPM] installed pkg-{i} (1-1)\n"
                 for i in range(180)]
        model.PACMAN_LOG.open.return_value = io.BytesIO("".join(lines).encode())
        self.responses((0,"4.0"),(0,"stable"))
        rows = model.status().history
        self.assertEqual((len(rows),rows[0][1],rows[-1][1]),(150,"pkg-179","pkg-30"))

    def test_missing_state(self):
        model.PACMAN_LOG.open.side_effect = PermissionError
        self.responses(FileNotFoundError(),(0,"rc\nedge"))
        self.assertEqual(model.status(),model.Status("unknown","unknown",[],False))

    def test_check_releases(self):
        with patch.dict(os.environ,{"CHECKUPDATES_DB":"/var/lib/pacman"}):
            self.responses((0,"stable"),(0,"pkg 1.0 -> 1.1\n\x1b[32momarchy 4.6.1 -> 4.6.3\x1b[m\n"
                                          "pkg 1.0 -> 1.1\nnoise\nfoo 1:3.0-1 -> 1:3.1-2\n"))
            self.assertEqual(model.check(),["omarchy 4.6.1 -> 4.6.3","pkg 1.0 -> 1.1",
                                            "foo 1:3.0-1 -> 1:3.1-2"])
        channel,packages = self.popen.call_args_list
        self.assertEqual(channel.args[0], (model.CLI+"-channel-current",))
        self.assertEqual(packages.args[0], ("/usr/bin/checkupdates","--nocolor"))
        self.assertEqual(packages.kwargs["env"]["CHECKUPDATES_DB"],str(Path("/tmp/fixture/db")))
        self.assertTrue(packages.kwargs["start_new_session"])
        self.assertFalse(packages.kwargs.get("shell"))

    def test_dev_checkout(self):
        message = "omarchy-dev-checkout 3 new commits on origin/dev"
        with patch.object(model,"ROOT","/home/test/src/omarchy"):
            self.responses((0,"dev"),(0,message),(0,"foo 1 -> 2"))
            self.assertEqual(model.check(),[message,"foo 1 -> 2"])
        dev = self.popen.call_args_list[1]
        self.assertEqual(dev.args[0],(model.CLI+"-update-available",))
        self.assertEqual(dev.kwargs["env"]["OMARCHY_PATH"],"/home/test/src/omarchy")

    def test_up_to_date(self):
        self.responses((0,"edge"),(2,""))
        self.assertEqual(model.check(),[])
        self.responses((0,"dev"),(1,"Omarchy is up to date"),(2,""))
        self.assertEqual(model.check(),[])
        self.responses((0,"dev"),(0,"omarchy 4.5.0 -> 4.6.0"),(2,""))
        self.assertEqual(model.check(),["omarchy 4.5.0 -> 4.6.0"])

    def test_inconclusive_checks_raise(self):
        for responses in ([(0,"test")],[(0,"dev"),(2,"failed")],[(0,"dev"),(1,"")],
                          [(0,"dev"),(1,"Omarchy is not up to date"),(2,"")],
                          [(0,"dev"),(0,"pkg 1 -> 2","fatal: dev fetch failed")],
                          [(0,"stable"),(1,"")],[(0,"stable"),(0,"error text")],
                          [(0,"stable"),FileNotFoundError()]):
            with self.subTest(responses=responses),self.assertRaises(RuntimeError):
                self.responses(*responses)
                model.check()

    def test_timeout(self):
        self.responses((0,"rc"),"timeout")
        with self.assertRaisesRegex(RuntimeError,"timed out"):
            model.check()
        self.kill.assert_called_once_with(444,9)


if __name__ == "__main__":
    unittest.main()
