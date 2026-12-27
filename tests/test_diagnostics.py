import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from mv import core, diagnostics as d

class DiagnosticsTest(unittest.TestCase):
    def test_cpu_percent(self):
        self.assertIsNone(d.cpu_percent(None,(100,90)))
        self.assertEqual(d.cpu_percent((100,90),(200,140)),50)
        self.assertEqual(d.cpu_percent((100,90),(100,90)),None)
    def test_temperature_ignores_bad_sensors(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            good=root/"hwmon"/"hwmon0"; good.mkdir(parents=True)
            (good/"name").write_text("coretemp")
            (good/"temp1_input").write_text("52300")
            (good/"temp2_input").write_text("bad")
            (root/"hwmon"/"hwmon1").mkdir() # no name
            self.assertEqual(d.temperatures(root/"hwmon",root/"thermal"),[("coretemp temp1",52.3)])
    def test_thermal_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            zone=root/"thermal_zone0"; zone.mkdir()
            (zone/"type").write_text("x86_pkg_temp")
            (zone/"temp").write_text("70500")
            self.assertEqual(d.temperatures(root/"missing",root),[("x86_pkg_temp",70.5)])
    def test_bluetooth_classification(self):
        self.assertFalse(d.parse_bt_info("Icon: input-mouse\nConnected: yes")["audio"])
        self.assertTrue(d.parse_bt_info("Icon: audio-card\nConnected: yes")["connected"])
        self.assertTrue(d.parse_bt_info("UUID: Audio Sink (0000110b-0000-1000-8000-00805f9b34fb)")["audio"])
        self.assertFalse(d.parse_bt_info("UUID: AV Remote Control (0000110e-0000-1000-8000-00805f9b34fb)")["audio"])
    def test_onedrive_metadata(self):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)
            self.assertFalse(d.onedrive_local({},base)["known"])
            (base/"refresh_token").write_text("DO NOT EXPOSE")
            (base/"config").write_text('user_email = "dirk@example.org"\nsecret = "foo"\n')
            result=d.onedrive_local({},base)
            self.assertTrue(result["known"])
            self.assertIn("dirk@example.org",result["account"])
            self.assertNotIn("DO NOT EXPOSE",str(result))
            self.assertNotIn("foo",str(result))
    def test_one_custom_path_unknown(self):
        self.assertFalse(d.onedrive_local({"ExecStart":"onedrive --confdir /test"})["known"])
    def test_restore_label(self):
        op={"kind":"gsettings","key":"idle-delay","label":"idle-delay","old":"uint32 900","target":"uint32 0"}
        self.assertEqual(d.op_text(op),"Leerlaufzeit: 15 min → Nie")
        self.assertEqual(d.op_text(op,True),"Leerlaufzeit: Nie → 15 min")
    def test_volume_parse(self):
        output="Volume: front-left: 32768 / 50% / -18.00 dB, front-right: 65536 / 100% / 0.00 dB"
        with patch.object(core,"audio_devices",return_value=["dev"]),patch.object(core,"run",return_value=SimpleNamespace(stdout=output)):
            self.assertEqual(core.audio_volume("sink","dev"),[32768,65536])
    def test_apt(self):
        with patch.object(core,"run",side_effect=[
            SimpleNamespace(stdout="Inst pkg [1] (2 Ubuntu:security)\nInst other [1] (2 Ubuntu:updates)\n",stderr="",returncode=0),
            SimpleNamespace(stdout="Remv old [1]\n",stderr="",returncode=0)]):
            summary=d.apt_summary()
        self.assertEqual((summary["updates"],summary["security"],summary["removable"]),(2,1,1))

class VolumeJournalTest(unittest.TestCase):
    def test_volume_restores_first_baseline(self):
        with tempfile.TemporaryDirectory() as t:
            j=core.Journal(Path(t)/"active.json")
            core.atomic(j.path, {"version":1,"profile":"Hybrid","status":"active","ops":[],"skipped":[]})
            levels=[20000,21000]
            def get(op):
                return levels.copy()
            def set_value(op,value):
                levels[:]=value
            with patch.object(core,"get",side_effect=get),patch.object(core,"set_value",side_effect=set_value):
                j.change_volume("sink","a",50)
                j.change_volume("sink","a",75)
                self.assertEqual(j.state()["ops"][0]["old"],[20000,21000])
                self.assertEqual(len(j.state()["ops"]),1)
                self.assertEqual(j.restore()["status"],"restored")
                self.assertEqual(levels,[20000,21000])
    def test_missing_profile_device_keeps_baseline(self):
        with patch.object(core,"one_status",return_value={"unit":core.UNIT,"scope":"user"}),patch.object(core,"get",side_effect=lambda o:"active" if o["kind"]=="onedrive" else "present"),patch.object(core,"audio_devices",return_value=["present"]):
            ops,skipped=core.plan({"sink":"absent"})
        self.assertTrue(skipped)
        sink=next(op for op in ops if op.get("device")=="sink")
        self.assertEqual(sink["old"],"present")
        self.assertEqual(sink["target"],"present")

if __name__=="__main__":
    unittest.main()
