#!/usr/bin/env python3
"""Offline regression: checksums and safe preconditions for isolated tunnel test."""
import importlib.util
from pathlib import Path
from unittest import TestCase,main,mock
source=Path(__file__).with_name("testar_tunel_oauth_v020.py")
spec=importlib.util.spec_from_file_location("a22_tunnel_test",source)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class Tests(TestCase):
    def test_sha256sum_standard(self):
        value="a"*64
        lines=value+"  tunnel-client-v0.0.20-linux-arm64.zip\n"
        self.assertEqual(mod.checksum_of(lines,mod.FILENAME),value)
    def test_sha256sum_bsd(self):
        value="b"*64
        lines="SHA256 (tunnel-client-v0.0.20-linux-arm64.zip) = "+value
        self.assertEqual(mod.checksum_of(lines,mod.FILENAME),value)
    def test_sha256sum_absent_must_fail(self):
        with self.assertRaises(ValueError):
            mod.checksum_of("0"*64+"  some-other.zip",mod.FILENAME)
    def test_only_isolated_path(self):
        self.assertNotEqual(mod.BINARY,mod.ROOT/"tunnel-client")
        self.assertEqual(mod.TEST_PORT,18081)
    def test_no_key_output_or_silent_override(self):
        import inspect
        source=inspect.getsource(mod.main)
        self.assertIn("KEYFILE.read_text",source)
        self.assertIn("MCP_OAUTH_DISCOVERY",source)
        self.assertIn('"disabled"',source)
        self.assertIn("if port_open(TEST_PORT)",source)
if __name__=="__main__":main()
