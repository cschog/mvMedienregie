import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mv import core, diagnostics as diag

class NewFeaturesTest(unittest.TestCase):
    def test_quota_parse(self):
        for raw,expected in [("1s",100),("250ms",25),("2s 500ms",250),("infinity",None),("4s",400),("1000000us",100)]:
            self.assertEqual(core.parse_cpu_quota(raw),expected)
        with self.assertRaises(ValueError):
            core.parse_cpu_quota("unbekannt")

    def test_quota_runtime_and_verification(self):
        service={"scope":"user","unit":"onedrive.service"}
        with patch.object(core,"one_status",return_value={"CPUQuotaPerSecUSec":"1s"}),patch.object(core,"run") as run:
            self.assertEqual(core.one_set_quota(service,100),100)
            run.assert_called_once_with("systemctl","--user","set-property","--runtime","onedrive.service","CPUQuota=100%",timeout=120)
            with self.assertRaises(RuntimeError):
                core.one_set_quota(service,25)
        with patch.object(core,"one_status",return_value={"CPUQuotaPerSecUSec":"infinity"}),patch.object(core,"run") as run:
            self.assertIsNone(core.one_set_quota(service,None,True))
            run.assert_called_once_with("systemctl","--user","set-property","onedrive.service","CPUQuota=",timeout=120)

    def test_current_process_cpu(self):
        self.assertEqual(diag.process_cpu_percent((1,2,100,10),(1,2,300,12),100),100)
        self.assertIsNone(diag.process_cpu_percent((1,2,100,10),(1,3,300,12),100))

    def test_blueooth_identity(self):
        a="bluez_output.A0_E9_DB_09_53_E1.1"
        b="bluez_output.78_66_F3_6F_88_06.1"
        self.assertEqual(core.resolve_audio_device("sink",a,[b,a[:-1]+"2"]),a[:-1]+"2")
        with self.assertRaises(RuntimeError):
            core.resolve_audio_device("sink",a,[b])
        with self.assertRaises(RuntimeError):
            core.resolve_audio_device("sink",a,[a[:-1]+"2",a[:-1]+"3"])

    def test_mute_restores_first_baseline(self):
        with tempfile.TemporaryDirectory() as t:
            journal=core.Journal(Path(t)/"active.json")
            core.atomic(journal.path,{"profile":"test","status":"active","ops":[],"skipped":[]})
            old=[True]
            def setter(op,value): old[0]=value
            with patch.object(core,"get",side_effect=lambda op:old[0]),patch.object(core,"set_value",side_effect=setter):
                journal.change_mute("sink","bluez_output.A0_E9_DB_09_53_E1.1",False)
                journal.change_mute("sink","bluez_output.A0_E9_DB_09_53_E1.2",True)
                journal.change_mute("sink","bluez_output.A0_E9_DB_09_53_E1.2",False)
                self.assertEqual(len(journal.state()["ops"]),1)
                self.assertEqual(journal.restore()["status"],"restored")
                self.assertTrue(old[0])

    def test_retired_companion_deletion_profile_option(self):
        with tempfile.TemporaryDirectory() as t, patch.object(core,"ROOT",Path(t)):
            path=Path(t)/"profiles.json"
            original={"Hybrid":{"sink":"unchanged","companion_media_button":"2/0/1",
                                "companion_port":8001,"future_setting":True},
                      "Techniktest":{"onedrive":False}}
            core.atomic(path,original)
            loaded=core.profiles()
            expected={"Hybrid":{"sink":"unchanged","companion_port":8001,"future_setting":True},
                      "Techniktest":{"onedrive":False}}
            self.assertEqual(loaded,expected)
            self.assertEqual(core.read(path,None),original) # read-only startup
            core.save_profiles(original)
            self.assertEqual(core.read(path,None),expected)

    def test_no_programmatic_companion_button_press(self):
        self.assertNotIn("companion_media_button",core.DEFAULTS)
        self.assertFalse(hasattr(core,"companion_press"))
        self.assertFalse(hasattr(core,"companion_button_location"))

if __name__=="__main__":
    unittest.main()
