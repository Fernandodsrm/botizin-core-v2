#!/usr/bin/env python3
"""Offline regression for remote A22 recovery. Never touches real services."""
import importlib.util
from pathlib import Path
from unittest import TestCase, main, mock
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("recovery",HERE/"recuperar_remoto_a22.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class Tests(TestCase):
    def test_confirm_primary_owner_using_proc_socket_inode(self):
        args=["./tunnel-client","run","--profile","botizin-a22"]
        with mock.patch.object(mod,"port_owner_pids",return_value={17}), \
             mock.patch.object(mod,"snapshot",
                               return_value=[(17,args,"/root/botizin-tunnel")]), \
             mock.patch.object(mod.Path,"read_bytes",
                               return_value=b"HEALTH_LISTEN_ADDR=127.0.0.1:18080\0"):
            self.assertEqual(mod.primary_owner_verified(),17)

    def test_never_guess_owner_when_ambiguous_or_not_a_tunnel(self):
        with mock.patch.object(mod,"port_owner_pids",return_value={17,18}):
            self.assertIsNone(mod.primary_owner_verified())
        with mock.patch.object(mod,"port_owner_pids",return_value={17}), \
             mock.patch.object(mod,"snapshot",
                               return_value=[(17,["python3","servidor.py"],"/root")]):
            self.assertIsNone(mod.primary_owner_verified())

    def test_reject_wrong_tunnel_port_even_if_process_is_verified(self):
        args=["./tunnel-client","run","--profile","botizin-a22"]
        with mock.patch.object(mod,"port_owner_pids",return_value={17}), \
             mock.patch.object(mod,"snapshot",
                               return_value=[(17,args,"/root/botizin-tunnel")]), \
             mock.patch.object(mod.Path,"read_bytes",
                               return_value=b"HEALTH_LISTEN_ADDR=127.0.0.1:18081\0"):
            self.assertIsNone(mod.primary_owner_verified())

    def test_legacy_shells_strict(self):
        self.assertEqual(mod.command_kind(1,["/bin/bash","-lc",
            "while true; do cd /root/botizin-tunnel; ./tunnel-client run --profile botizin-a22; sleep 15; done"],"/"),"legacy_tunnel_loop")
        self.assertEqual(mod.command_kind(2,["/bin/bash","-lc",
            "while true; do cd /root/botizin-mcp; .venv/bin/python servidor.py; sleep 10; done"],"/"),"legacy_mcp_loop")
        self.assertIsNone(mod.command_kind(3,["/bin/bash","-lc","echo hello; exit"],"/"))

    def test_primary_fallback_distinction(self):
        with mock.patch.object(mod.Path,"read_bytes",return_value=b"HEALTH_LISTEN_ADDR=127.0.0.1:18081\0"):
            self.assertEqual(mod.command_kind(4,["/root/botizin-tunnel/tunnel-client","run",
                "--profile","botizin-a22"],"/root/botizin-tunnel"),"fallback")
        with mock.patch.object(mod.Path,"read_bytes",return_value=b"HEALTH_LISTEN_ADDR=127.0.0.1:18080\0"):
            self.assertEqual(mod.command_kind(5,["./tunnel-client","run",
                "--profile","botizin-a22"],"/root/botizin-tunnel"),"primary")
        with mock.patch.object(mod.Path,"read_bytes",return_value=b"HEALTH_LISTEN_ADDR=127.0.0.1:18080\0"):
            self.assertIsNone(mod.command_kind(6,["./tunnel-client","run",
                "--profile","botizin-a22"],"/tmp"))

    def test_protect_any_other_profile(self):
        with mock.patch.object(mod.Path,"read_bytes",return_value=b"OTHER=1\0"):
            self.assertIsNone(mod.command_kind(8,["./tunnel-client","run",
                "--profile","other"],"/root/botizin-tunnel"))

    def test_no_trust_in_incomplete_process(self):
        self.assertIsNone(mod.command_kind(9,["tunnel-client","run","--profile","botizin-a22"],"/root/botizin-tunnel"))
        self.assertIsNone(mod.command_kind(10,[], "/root/botizin-tunnel"))

if __name__=="__main__": main()
