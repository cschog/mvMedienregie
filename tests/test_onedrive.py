from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call
from types import SimpleNamespace
from mv import core

USER={"scope":"user","unit":"onedrive.service"}
SYSTEM={"scope":"system","unit":"onedrive@chris.service"}
def unit(service,load="loaded",active="inactive",enabled="disabled",**extra):
    return {**service,"LoadState":load,"ActiveState":active,"UnitFileState":enabled,**extra}

class OneDriveTest(unittest.TestCase):
    def setUp(self):
        p=patch.object(core,"current_username",return_value="chris")
        p.start()
        self.addCleanup(p.stop)
    def test_frodo_masked_user_fallback(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER,"masked",enabled="masked"),unit(SYSTEM,User="chris")]):
            got=core.one_status()
        self.assertEqual(core.one_service(got),SYSTEM)
        self.assertEqual(got["OtherUnitFileState"],"masked")
    def test_kjnrw_user(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER),unit(SYSTEM,"not-found")]):
            self.assertEqual(core.one_service(core.one_status()),USER)
    def test_enabled_system_preferred(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER),unit(SYSTEM,enabled="enabled")]):
            self.assertEqual(core.one_service(core.one_status()),SYSTEM)
    def test_active_system_preferred(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER),unit(SYSTEM,active="active")]):
            self.assertEqual(core.one_service(core.one_status()),SYSTEM)
    def test_two_running_rejected(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER,active="active"),unit(SYSTEM,active="active")]):
            with self.assertRaises(RuntimeError):
                core.one_status()
    def test_active_masked_refused(self):
        with patch.object(core,"one_probe",side_effect=[unit(USER,"masked","active","masked"),unit(SYSTEM)]):
            with self.assertRaises(RuntimeError):
                core.one_status()
    def test_other_users_system_service_rejected(self):
        with self.assertRaises(RuntimeError):
            core.one_args({"scope":"system","unit":"onedrive@someone.service"})
    def test_wrong_service_user_rejected(self):
        out="LoadState=loaded\nActiveState=inactive\nUnitFileState=disabled\nUser=root\n"
        with patch.object(core,"run",return_value=SimpleNamespace(stdout=out,stderr="",returncode=0)):
            self.assertFalse(core.one_usable(core.one_probe(SYSTEM)))
    def test_system_action_exact_target(self):
        with patch.object(core,"one_status",return_value=unit(SYSTEM)),patch.object(core,"run") as run:
            core.one_action("stop",SYSTEM)
            run.assert_called_once_with("systemctl","--system","stop","onedrive@chris.service",timeout=120)
    def test_system_start_conflict_rejected(self):
        with patch.object(core,"one_status",return_value=unit(SYSTEM)),patch.object(core,"one_probe",return_value=unit(USER,active="active")),patch.object(core,"run") as run:
            with self.assertRaises(RuntimeError):
                core.one_action("start",SYSTEM)
            run.assert_not_called()
    def test_system_start_no_conflict(self):
        with patch.object(core,"one_status",return_value=unit(SYSTEM)),patch.object(core,"one_probe",return_value=unit(USER,"masked",enabled="masked")),patch.object(core,"run") as run:
            core.one_action("start",SYSTEM)
            run.assert_called_once_with("systemctl","--system","start","onedrive@chris.service",timeout=120)
    def test_existing_journal_stays_user(self):
        op={"kind":"onedrive"}
        with patch.object(core,"one_status",return_value=unit(USER)) as status:
            self.assertEqual(core.get(op),"inactive")
            status.assert_called_once_with(USER)
    def test_plan_pins_system_service(self):
        with patch.object(core,"one_status",return_value=unit(SYSTEM,active="active")),patch.object(core,"audio_devices",return_value=["dev"]),patch.object(core,"get",side_effect=lambda op:"active" if op["kind"]=="onedrive" else "dev"):
            ops,skipped=core.plan({"onedrive":True})
        self.assertFalse(skipped)
        op=next(x for x in ops if x["kind"]=="onedrive")
        self.assertEqual(op["service"],SYSTEM)
        self.assertEqual(op["target"],"inactive")
    def test_restoration_exact_service_even_if_detection_changes(self):
        with tempfile.TemporaryDirectory() as t:
            journal=core.Journal(Path(t)/"active.json")
            core.atomic(journal.path,{"profile":"Hybrid","status":"active","ops":[
                {"kind":"onedrive","label":"OneDrive","service":SYSTEM,"old":"active","target":"inactive","status":"applied"}
            ],"skipped":[]})
            with patch.object(core,"one_status",side_effect=[unit(SYSTEM),unit(SYSTEM,active="active")]) as status,patch.object(core,"one_action") as action:
                self.assertEqual(journal.restore()["status"],"restored")
                action.assert_called_once_with("start",SYSTEM)
                self.assertEqual(status.call_args_list,[call(SYSTEM),call(SYSTEM)])

if __name__=="__main__":
    unittest.main()
