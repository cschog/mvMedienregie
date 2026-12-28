"""Network diagnostics must never change machine network configuration."""
import unittest
from unittest.mock import patch
from mv import network_info


class NetworkInfoTests(unittest.TestCase):
    def test_wlan_and_companion_url(self):
        def fake_json(*args):
            if "address" in args:
                return [{"ifname": "wlp3s0", "addr_info": [
                    {"local": "192.168.10.42"}, {"local": "fe80::a"}]}]
            return [{"dev": "wlp3s0", "gateway": "192.168.10.1"}]

        def fake_run(*args):
            if "GENERAL.TYPE" in args:
                return "wifi"
            if "GENERAL.CONNECTION" in args:
                return "Kanujugend"
            if "802-11-wireless.ssid" in args:
                return "Saal-WLAN"
            return ""

        with patch.object(network_info, "_json", side_effect=fake_json), \
             patch.object(network_info, "_run", side_effect=fake_run), \
             patch.object(network_info, "_tcp", return_value=True):
            result = network_info.inspect(8000)
        self.assertEqual(result["connections"][0]["ssid"], "Saal-WLAN")
        self.assertEqual(result["connections"][0]["url"], "http://192.168.10.42:8000/tablet")
        self.assertEqual(result["connections"][0]["gateway"], "192.168.10.1")
        self.assertTrue(result["remote"])

    def test_no_network_and_local_only(self):
        with patch.object(network_info, "_json", return_value=[]), \
             patch.object(network_info, "_tcp", return_value=True):
            result = network_info.inspect(8000)
        self.assertEqual(result["connections"], [])
        self.assertTrue(result["local"])
        self.assertFalse(result["remote"])

    def test_reject_bad_port(self):
        for port in (0, 65536, "8000", -1):
            with self.assertRaises(ValueError):
                network_info.inspect(port)


if __name__ == "__main__":
    unittest.main()
