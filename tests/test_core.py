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
    def system_activation_ops(self):
        self.ops[0]["service"]={"scope":"system","unit":"onedrive@chris.service"}
        self.ops[1]["target"]="new"
        return list(reversed(self.ops))

    def test_system_admin_denied_aborts_without_desktop_changes(self):
        ops=self.system_activation_ops()
        with patch.object(core,"plan",return_value=(ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=RuntimeError("Access denied")) as apply:
            result=self.journal.activate("Hybrid",{})
        self.assertEqual(result["status"],"activation_aborted")
        self.assertIn("Access denied",result["activation_error"])
        self.assertEqual(self.values,{"OneDrive":"active","sink":"original"})
        self.assertIsNone(self.journal.state())
        apply.assert_called_once_with(self.ops[0],"inactive")
        self.assertEqual(self.ops[1]["status"],"pending")

    def test_system_stop_failure_after_mutation_rolls_back(self):
        ops=self.system_activation_ops()
        def apply(op,value):
            self.set(op,value)
            if value=="inactive":
                raise RuntimeError("Überprüfung fehlgeschlagen")
        with patch.object(core,"plan",return_value=(ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=apply) as action:
            result=self.journal.activate("Hybrid",{})
        self.assertEqual(result["status"],"activation_aborted")
        self.assertEqual(self.values,{"OneDrive":"active","sink":"original"})
        self.assertIsNone(self.journal.state())
        self.assertEqual([args[0][1] for args in action.call_args_list],["inactive","active"])

    def test_system_rollback_failure_remains_retryable(self):
        ops=self.system_activation_ops()
        def apply(op,value):
            if value=="inactive":
                self.set(op,value)
            raise RuntimeError("Access denied")
        with patch.object(core,"plan",return_value=(ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=apply):
            result=self.journal.activate("Hybrid",{})
        self.assertEqual(result["status"],"restore_failed")
        self.assertIn("Access denied",self.journal.state()["activation_error"])
        self.assertEqual(self.values["OneDrive"],"inactive")
        with patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set):
            self.assertEqual(self.journal.restore()["status"],"restored")
        self.assertEqual(self.values["OneDrive"],"active")
        self.assertIsNone(self.journal.state())

    def test_system_stop_success_then_activates_desktop(self):
        ops=self.system_activation_ops()
        with patch.object(core,"plan",return_value=(ops,[])),patch.object(core,"get",side_effect=self.get),patch.object(core,"set_value",side_effect=self.set) as action:
            self.assertEqual(self.journal.activate("Hybrid",{})["status"],"active")
            self.assertEqual(self.values,{"OneDrive":"inactive","sink":"new"})
            self.assertEqual([args[0][0]["label"] for args in action.call_args_list],["OneDrive","sink"])
            self.assertEqual(self.journal.restore()["status"],"restored")
        self.assertEqual(self.values,{"OneDrive":"active","sink":"original"})

    def test_optional_one_audio_capture(self):
        with patch.object(core,"one_status",return_value={"unit":core.UNIT,"scope":"user"}),patch.object(core,"get",side_effect=lambda o:"active" if o["kind"]=="onedrive" else "device"),patch.object(core,"audio_devices",return_value=["device"]):
            ops,skipped=core.plan(dict.fromkeys(core.GROUPS,False))
            self.assertEqual(len(ops),3)
            self.assertEqual(skipped,[])
            self.assertTrue(all(o["old"]==o["target"] for o in ops))
if __name__=="__main__":
    unittest.main()
