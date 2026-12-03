#!/usr/bin/env python3
import importlib.util
from pathlib import Path
from unittest import TestCase,main,mock
spec=importlib.util.spec_from_file_location("diag",Path(__file__).with_name("diagnosticar_tunel_020.py"))
diag=importlib.util.module_from_spec(spec)
spec.loader.exec_module(diag)

class Tests(TestCase):
    def test_secrets_never_returned_in_counters(self):
        details={"token":"sk-private","secret_url":"https://internal","poll_attempts":5,
                 "errors":{"count":2,"message":"sensitive"},"last_ip":"192.168.0.1",
                 "bearer":"abc","active":True}
        values=dict(diag.safe_counters(details))
        self.assertEqual(values["poll_attempts"],5)
        self.assertEqual(values["errors.count"],2)
        self.assertEqual(values["active"],True)
        self.assertNotIn("token",values)
        self.assertNotIn("secret_url",values)
        self.assertNotIn("errors.message",values)

    def test_only_loopback_addresses(self):
        with mock.patch.object(diag.urllib.request,"build_opener") as opener:
            opener.return_value.open.side_effect=ConnectionRefusedError()
            status,_=diag.get_local(18081,"/readyz")
        self.assertEqual(status,0)
        endpoint=opener.return_value.open.call_args[0][0].full_url
        self.assertEqual(endpoint,"http://127.0.0.1:18081/readyz")

if __name__=="__main__":main()
