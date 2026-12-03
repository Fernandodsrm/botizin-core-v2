#!/usr/bin/env python3
"""Read-only Face-Link status check. Never sends credentials or mutation requests."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from face_link_v1 import (
    ContractError, MAX_FACE, _read_json, compatible, discover_hello, parse_face,
)


def probe(host: str, expected_id: str | None = None, *, discovery=discover_hello,
          reader=_read_json) -> dict:
    ip, hello = discovery(host, expected_device_id=expected_id)
    result = {
        "ok": False,
        "protocol": "face-link-v1",
        "s3_ip": ip,
        "s3_id": hello.device_id,
        "s3_firmware": hello.firmware,
        "face_capable": compatible(hello),
    }
    if not result["face_capable"]:
        result["error"] = "missing_face_capability"
        return result
    try:
        face = parse_face(reader(f"http://{ip}/botizin/v1/face-state", MAX_FACE), hello)
    except (ContractError, OSError) as exc:
        result["error"] = str(exc) if isinstance(exc, ContractError) else "face_http_unavailable"
        return result
    # Privacy: NEVER print transcribed text, even if returned by the firmware.
    result.update(ok=True, state=face.state, session_active=face.session_active,
                  text_kind=face.text_kind, sequence=face.seq, ttl_ms=face.ttl_ms)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Face-Link v1: consulta S3 sem alterar hardware")
    parser.add_argument("--host", default="botizin-s3.local")
    parser.add_argument("--expected-id", default=None)
    options = parser.parse_args()
    try:
        result = probe(options.host, options.expected_id)
    except (ContractError, OSError) as exc:
        result = {"ok": False, "protocol": "face-link-v1",
                  "error": str(exc) if isinstance(exc, ContractError) else "network_unavailable"}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
