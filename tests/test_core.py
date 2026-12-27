import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from mv import core

class JournalTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.journal=core.Journal(Path(self.temp.name)/"active.json")
        self.values={"OneDrive":"active","sink":"original"}
        self.ops=[{"kind":"onedrive","label":"OneDrive","old":"active","target":"inactive","status":"pending"},
                  {"kind":"audio","label":"sink","device":"sink","old":"original","target":"original","status":"pending"}]
    def get(self,op):
        return self.values[op["label"]]
    def set(self,op,value):
        self.values[op["label"]]=value
    def test_roundtrip_manual_change(self):
        with patch.object(core,"plan",return_value=(self.ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set):
            self.assertEqual(self.journal.activate("Hybrid",{})["status"],"active")
            self.assertEqual(self.values["OneDrive"],"inactive")
            self.values["sink"]="bluetooth"
            self.assertEqual(self.journal.restore()["status"],"restored")
            self.assertEqual(self.values,{"OneDrive":"active","sink":"original"})
            self.assertIsNone(self.journal.state())
    def test_crash_recovery(self):
        data={"profile":"Hybrid","status":"applying","ops":self.ops}
        data["ops"][0]["status"]="applying"
        core.atomic(self.journal.path,data)
        self.values["OneDrive"]="inactive"
        with patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set):
            self.journal.restore()
        self.assertEqual(self.values["OneDrive"],"active")
    def test_retry(self):
        with patch.object(core,"plan",return_value=(self.ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set):
            self.journal.activate("Hybrid",{})
        self.values["sink"]="bluetooth"
        with patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=RuntimeError("fehlgeschlagen")):
            self.assertEqual(self.journal.restore()["status"],"restore_failed")
        self.assertIsNotNone(self.journal.state())
        with patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set):
            self.assertEqual(self.journal.restore()["status"],"restored")
    def test_no_overwrite(self):
        with patch.object(core,"plan",return_value=(self.ops,[])),patch.object(core,"set_value",side_effect=self.set):
            self.journal.activate("Hybrid",{})
            with self.assertRaises(RuntimeError):
                self.journal.activate("Präsenz",{})
    def test_write_ahead(self):
        def set_value(op,value):
            saved=self.journal.state()
            self.assertEqual(saved["ops"][0]["status"],"applying")
            self.set(op,value)
        with patch.object(core,"plan",return_value=(self.ops,[])),patch.object(core,"set_value",side_effect=set_value):
            self.journal.activate("Hybrid",{})
    def test_optional_one_audio_capture(self):
        with patch.object(core,"one_status",return_value={"unit":core.UNIT,"scope":"user"}),patch.object(core,"get",side_effect=lambda o:"active" if o["kind"]=="onedrive" else "device"),patch.object(core,"audio_devices",return_value=["device"]):
            ops,skipped=core.plan(dict.fromkeys(core.GROUPS,False))
            self.assertEqual(len(ops),3)
            self.assertEqual(skipped,[])
            self.assertTrue(all(o["old"]==o["target"] for o in ops))
if __name__=="__main__":
    unittest.main()
