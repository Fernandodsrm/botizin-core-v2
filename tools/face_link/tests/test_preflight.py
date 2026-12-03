import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from face_link_v1 import Hello
from preflight import probe


class PreflightTests(unittest.TestCase):
    def test_safe_redacted_probe(self):
        hello = Hello("s3-001", "0.0.51", 0,
                      frozenset({"face-state-v1", "text-preview-v1"}), "boot-1")
        def discovery(host, expected_device_id=None):
            self.assertEqual(host, "botizin-s3.local")
            return "192.168.0.20", hello
        def reader(url, limit):
            self.assertEqual(url, "http://192.168.0.20/botizin/v1/face-state")
            return json.dumps({"schema": 1, "origin": "XIAOZHI_REAL",
                               "protocol": {"major": 1, "minor": 0}, "boot_id": "boot-1",
                               "seq": 44, "state": "speaking", "session_active": True,
                               "ttl_ms": 4000, "text": {"kind": "assistant", "value": "Fala privada"}}).encode()
        result = probe("botizin-s3.local", discovery=discovery, reader=reader)
        self.assertTrue(result["ok"])
        self.assertEqual(result["state"], "speaking")
        self.assertNotIn("Fala privada", str(result))

    def test_no_false_positive_when_endpoint_missing(self):
        hello = Hello("s3-001", "0.0.50", 0, frozenset({"face-state-v1"}), "boot-1")
        def discovery(host, expected_device_id=None):
            return "192.168.0.20", hello
        result = probe("botizin-s3.local", discovery=discovery,
                       reader=lambda url, limit: b"404")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "expected_object")


if __name__ == "__main__":
    unittest.main()
