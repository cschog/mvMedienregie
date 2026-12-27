import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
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

    def test_companion_only_configured_location(self):
        self.assertEqual(core.companion_button_location("2/0/0"),(2,0,0))
        for value in ("","0/0/0","http://example.org","1/0/0/press","1/../0"):
            with self.assertRaises(ValueError): core.companion_button_location(value)
        with patch.object(core.urllib.request,"build_opener") as build:
            response=MagicMock()
            response.__enter__.return_value.status=200
            build.return_value.open.return_value=response
            self.assertIn("nicht automatisch verifiziert",core.companion_press(8000,"2/0/0"))
            request=build.return_value.open.call_args.args[0]
            self.assertEqual(request.get_method(),"POST")
            self.assertEqual(request.full_url,"http://127.0.0.1:8000/api/location/2/0/0/press")
            self.assertIsNone(core.NoRedirect().redirect_request(None,None,None,None,None))
            with self.assertRaises(ValueError):
                core.companion_press(8000,"")

if __name__=="__main__":
    unittest.main()
