"""Display Manager model fixtures. Never query or modify the compositor."""
from copy import deepcopy
import json
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"widgets"))
import monitor_model as m


def hd(name, x=0, y=0, **kw):
    return dict(name=name, mode="1920x1080@60.001", x=x, y=y,
                modes=["1920x1080@60.00Hz", "1920x1080@59.94Hz", "1920x1080@60",
                       "5120x1440@144Hz", "5120x1440@59.97Hz", "1366x768@60Hz"], **kw)


class Layout(unittest.TestCase):
    def test_normalize(self):
        raw = [hd("DP-1", focused=True, model="Odyssey", serial="001"),
               dict(name="Virtual-1", x=1920, width=5120,height=1440,
                    refreshRate=120.0, mirrorOf="none", availableModes=[])]
        a,b = m.normalize(raw)
        self.assertEqual(a["mode"], "1920x1080@60")
        self.assertEqual(m.resolutions(a),["1920x1080","5120x1440","1366x768"])
        self.assertEqual(m.rates(a), [60.,59.94])
        self.assertEqual(m.rates(b), [120.])
        self.assertEqual(m.size(b),(5120,1440))
        self.assertEqual(m.topology([a,b]),"Odyssey|001::Virtual-1")
        self.assertEqual(m.topology([b,a]),m.topology([a,b]))
        self.assertEqual(m.topology([hd("A",make="Same"),hd("B",make="Same")]), "Same::Same")
        self.assertEqual(m.normalize([a,b]),[a,b])
        a["modes"].clear()
        self.assertEqual(len(raw[0]["modes"]),6)
        self.assertNotIn("width",raw[0])

    def test_serialization(self):
        rows = m.normalize([hd("HDMI-A-1", disabled=True), hd("DP-1", mirror="eDP-1"),
                            hd("eDP-1",0,-80), hd("Virtual-1",-1920)])
        payload = m.config(rows)
        self.assertEqual([r["name"] for r in payload], ["Virtual-1","eDP-1","DP-1","HDMI-A-1"])
        self.assertEqual([(r["x"],r["y"]) for r in payload[:3]], [(0,80),(1920,0),(1920,0)])
        self.assertEqual(payload[-1],dict(name="HDMI-A-1",disabled=True))
        rows[1]["focused"] = True
        rows[1]["x"] = -100
        rows[0]["mode"] = "0x0@0"
        rows.reverse()
        self.assertEqual(m.config(rows),payload)
        self.assertEqual(m.config(m.normalize(json.loads(json.dumps(payload)))),payload)
        m.validate(payload)

    def test_mode_changes(self):
        rows = m.normalize([hd("DP-1",scale=1.25)])
        row = rows[0]
        self.assertEqual(m.scales(row),[1.,1.2,1.25,4/3,1.5,1.6,2.,2.5,3.,4.])
        m.set_mode(rows,"DP-1","5120x1440")
        self.assertEqual(row["mode"], "5120x1440@59.97")
        self.assertEqual((row["width"], row["height"]), (5120,1440))
        self.assertEqual(m.rates(row), [144.,59.97])
        for t in range(8):
            m.set_mode(rows,"DP-1",rate=144,scale=1.25,transform=t)
            self.assertEqual(m.size(row), (1152,4096) if t%2 else (4096,1152))
        m.set_mode(rows,"DP-1","1366x768")
        self.assertEqual(row["scale"],1.)
        self.assertEqual(m.resolution(row),"1366x768")
        row = m.normalize([hd("DP-2",scale=1.333333)])[0]
        self.assertEqual(m.size(row),(1440,810))

    def test_chain(self):
        rows = m.normalize([hd("A",-1920),hd("B"),hd("C",1920),hd("D",3840)])
        for kw, expected in ((dict(resolution="5120x1440"),5120),
                             (dict(transform=1),1440),(dict(scale=2),720)):
            m.set_mode(rows,"B",**kw)
            self.assertEqual([r["x"] for r in rows], [-1920,0,expected,expected+1920])
            self.assertTrue(all(r["y"]==0 for r in rows))
            m.validate(rows)

    def test_stack(self):
        rows = m.normalize([hd("A",0,-1080),hd("B"),hd("C",0,1080),hd("D",1920,0)])
        m.set_mode(rows,"B","5120x1440")
        self.assertEqual([r["y"] for r in rows],[-1080,0,1440,0])
        self.assertEqual(rows[3]["x"],5120)
        m.set_mode(rows,"C",transform=1)
        self.assertEqual(m.size(rows[2]),(1080,1920))
        self.assertEqual(rows[2]["y"],1440)

    def test_drag(self):
        rows = m.normalize([hd("A"),hd("B",1920)])
        for x,y,pos in ((1928,6,(1920,0)), (-1911,-8,(-1920,0)),
                        (2,-1087,(0,-1080)),(0,1040,(0,1080)),(1947,23,(1947,23)),
                        (1750,30,(1920,30))):
            m.move(rows,"B",x,y,10)
            self.assertEqual((rows[1]["x"],rows[1]["y"]),pos)
            m.validate(rows)

    def test_mirrors(self):
        rows = m.normalize([hd("A"),hd("B",1920),hd("C",3840)])
        m.set_output(rows,"B","A")
        m.set_mode(rows,"B",scale=2)
        m.move(rows,"A",-1500,210,0)
        self.assertEqual((rows[1]["x"],rows[1]["y"]),(-1500,210))
        for name,mode in (("A","off"),("A","B"),("C","B"),("A","A"),("B","B")):
            before = deepcopy(rows)
            with self.assertRaises(ValueError):
                m.set_output(rows,name,mode)
            self.assertEqual(rows,before)
        with self.assertRaises(ValueError):
            m.move(rows,"B",0,0)
        m.set_output(rows,"B","extend")
        m.set_output(rows,"A","off")
        m.set_output(rows,"C","off")
        with self.assertRaises(ValueError):
            m.set_output(rows,"B","off")
        with self.assertRaises(ValueError):
            m.set_output(rows,"B","A")
        self.assertFalse(rows[1]["disabled"])
        m.validate(rows)

    def test_inactive_outputs(self):
        rows = m.normalize([hd("A"),dict(name="B",disabled=True,mode="0x0@0",scale=0,
                                         x=None, y=None, modes=["bad","3840x2160@120.00Hz"]),
                            dict(name="C",disabled=True)])
        self.assertEqual(m.size(rows[2]),(0,0))
        self.assertFalse(m.rates(rows[2]))
        self.assertFalse(m.scales(rows[2]))
        m.set_output(rows,"B","extend")
        self.assertEqual((rows[1]["x"], rows[1]["mode"]),(1920,"3840x2160@120"))
        with self.assertRaises(ValueError):
            m.set_output(rows,"C","extend")

    def test_detach_bridge(self):
        for mode in ("off","A"):
            rows = m.normalize([hd("A"),hd("B",1920),hd("C",3840),hd("D",5760),
                                hd("E",10500)])
            m.set_output(rows,"B",mode)
            self.assertEqual([r["x"] for r in rows if r["name"]!="B"],[0,1920,3840,10500])
            m.validate(rows)
        rows = m.normalize([hd("A"),hd("B",0,1080),hd("C",0,2160)])
        m.set_output(rows,"B","off")
        self.assertEqual(rows[2]["y"],1080)

    def test_bad_edits_are_atomic(self):
        rows = m.normalize([hd("DP-1")])
        for changes in (dict(transform=8),dict(transform=True),dict(scale=1.75),
                        dict(rate=1000),dict(resolution="640x360"),dict(scale=float("nan")),
                        dict(rate=float("inf")),dict(resolution="5120x1440",scale=.9)):
            before = deepcopy(rows)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                m.set_mode(rows,"DP-1",**changes)
            self.assertEqual(rows,before)
        with self.assertRaises(ValueError):
            m.move(rows,"DP-1",0,float("nan"),8)
        with self.assertRaises(ValueError):
            m.set_output(rows,"Unknown","extend")

    def test_invalid_payloads(self):
        good = m.normalize([hd("A"),hd("B",1920)])
        for changes in (dict(name="A"), dict(name='x")'),dict(mode="0x0@0"),
                        dict(mode="1920x1080@120"),dict(mode="1920x1080@60,disabled"),
                        dict(scale=0),dict(scale=float("nan")),dict(x=1.5),dict(y=True),
                        dict(transform=9),dict(mirror="C"), dict(x=1919)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                m.validate([good[0], dict(good[1], **changes)])
        with self.assertRaises(ValueError):
            m.validate([])
        with self.assertRaises(ValueError):
            m.validate([dict(good[0],mirror="B"),dict(good[1],mirror="A")])

    def test_repeated_rearrangement(self):
        rng = random.Random(97)
        rows = m.normalize([hd(str(i),i%3*1920,i//3*1080) for i in range(6)])
        for _ in range(120):
            target = rng.choice(rows)
            if rng.randrange(2):
                m.move(rows,target["name"],rng.randrange(-4096,4096),rng.randrange(-1440,1440),40)
            else:
                m.set_mode(rows,target["name"],resolution=rng.choice(m.resolutions(target)),
                           transform=rng.randrange(8))
            m.validate(rows)
            m.validate(m.config(rows))


if __name__ == "__main__":
    unittest.main()
