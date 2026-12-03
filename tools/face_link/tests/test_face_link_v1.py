import json
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from face_link_v1 import (
    ContractError, FrameTracker, compatible, discover_hello, parse_face, parse_hello,
)

HELLO = {
    "product": "botizin", "device_type": "s3", "device_id": "s3-001",
    "firmware": "0.0.50", "protocol": {"name": "face-link", "major": 1, "minor": 0},
    "capabilities": ["face-state-v1", "text-preview-v1"], "boot_id": "b1",
}
FACE = {
    "schema": 1, "origin": "XIAOZHI_REAL",
    "protocol": {"major": 1, "minor": 0}, "boot_id": "b1",
    "seq": 1, "session_active": True, "state": "listening", "ttl_ms": 4000,
    "text": {"kind": "status", "value": "OUVINDO"},
}


def enc(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.hello = parse_hello(enc(HELLO))

    def test_versions_remain_compatible(self):
        for fw in ("0.0.50", "0.0.51", "0.0.62"):
            doc = dict(HELLO, firmware=fw, added_future_field={"hello": "world"})
            self.assertTrue(compatible(parse_hello(enc(doc))))

    def test_reject_unknown_major(self):
        doc = dict(HELLO, protocol={"name": "face-link", "major": 2, "minor": 0})
        with self.assertRaisesRegex(ContractError, "incompatible_protocol_major"):
            parse_hello(enc(doc))

    def test_reject_wrong_identity(self):
        with self.assertRaisesRegex(ContractError, "unexpected_device_id"):
            parse_hello(enc(HELLO), expected_device_id="s3-other")

    def test_backward_compatible_optional_field(self):
        face = dict(FACE, future_extra="safe")
        self.assertEqual(parse_face(enc(face), self.hello).state, "listening")

    def test_face_rejects_stale_boot(self):
        with self.assertRaisesRegex(ContractError, "stale_boot_id"):
            parse_face(enc(dict(FACE, boot_id="b0")), self.hello)

    def test_face_text_limits_and_privacy(self):
        with self.assertRaisesRegex(ContractError, "unsafe_text"):
            parse_face(enc(dict(FACE, text={"kind": "user", "value": "👁️" * 30})), self.hello)
        with self.assertRaisesRegex(ContractError, "private_text_without_session"):
            parse_face(enc(dict(FACE, session_active=False, text={"kind": "user", "value": "oi"})), self.hello)

    def test_replay_guard_with_wrap(self):
        first = parse_face(enc(FACE), self.hello)
        tracker = FrameTracker().advance(first)
        with self.assertRaisesRegex(ContractError, "duplicate_or_stale_sequence"):
            tracker.advance(first)
        tracker = tracker.advance(parse_face(enc(dict(FACE, seq=2)), self.hello))
        with self.assertRaisesRegex(ContractError, "duplicate_or_stale_sequence"):
            tracker.advance(first)
        wrapped = FrameTracker("b1", 0xFFFFFFFF).advance(first)
        self.assertEqual(wrapped.last_seq, 1)

    def test_reject_boolean_seq(self):
        with self.assertRaises(ContractError):
            parse_face(enc(dict(FACE, seq=True)), self.hello)

    def test_reject_oversized_payload(self):
        with self.assertRaisesRegex(ContractError, "invalid_payload_size"):
            parse_hello(enc(HELLO) + b" " * 1025)

    def test_dynamic_mdns_resolution(self):
        def resolver(host, port, family, socktype):
            return [(2, 1, 6, "", ("192.168.0.20", 80))]
        def reader(url, limit):
            self.assertEqual(url, "http://192.168.0.20/botizin/v1/hello")
            return enc(HELLO)
        ip, hello = discover_hello(resolver=resolver, reader=reader,
                                   expected_device_id="s3-001")
        self.assertEqual(ip, "192.168.0.20")
        self.assertEqual(hello.firmware, "0.0.50")

    def test_ambiguous_mdns_rejected(self):
        def resolver(host, port, family, socktype):
            return [(2, 1, 6, "", ("192.168.0.20", 80)),
                    (2, 1, 6, "", ("192.168.0.21", 80))]
        with self.assertRaisesRegex(ContractError, "ambiguous_s3_identity"):
            discover_hello(resolver=resolver, reader=lambda *args: enc(HELLO))

    def test_wrong_network_rejected(self):
        def resolver(host, port, family, socktype):
            return [(2, 1, 6, "", ("8.8.8.8", 80))]
        with self.assertRaisesRegex(ContractError, "no_compatible_s3_found"):
            discover_hello(resolver=resolver, reader=lambda *args: enc(HELLO))


if __name__ == "__main__":
    unittest.main()
