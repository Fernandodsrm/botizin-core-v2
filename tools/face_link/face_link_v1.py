#!/usr/bin/env python3
"""BOTIZIN Face-Link v1: reader/preflight ONLY. No POST, OTA, GPIO or secrets.

This reference is shared by host tests and future A22 diagnostics. Firmware
S3/WROOM must implement the same contract independently, after code review.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import socket
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener, Request

PRODUCT = "botizin"
PROTOCOL = "face-link"
MAJOR = 1
MAX_HELLO = 1024
MAX_FACE = 384
STATES = frozenset({"idle", "connecting", "listening", "speaking", "disconnected", "error"})
KINDS = frozenset({"none", "status", "user", "assistant"})
DEFAULT_HOST = "botizin-s3.local"


class ContractError(ValueError):
    """Reject unexpected, ambiguous or incompatible devices."""


def _object(raw: bytes, limit: int) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not raw or len(raw) > limit:
        raise ContractError("invalid_payload_size")
    try:
        document = json.loads(raw.decode("utf-8", "strict"))
    except (UnicodeError, ValueError) as exc:
        raise ContractError("invalid_json") from exc
    if not isinstance(document, dict):
        raise ContractError("expected_object")
    return document


def _int(value: Any, *, minimum: int = 0, maximum: int = 2**32 - 1) -> bool:
    return type(value) is int and minimum <= value <= maximum


def _protocol(value: Any) -> int:
    if not isinstance(value, Mapping) or not _int(value.get("major"), minimum=1, maximum=255):
        raise ContractError("missing_protocol")
    if not _int(value.get("minor"), maximum=255):
        raise ContractError("missing_protocol_minor")
    if value.get("major") != MAJOR:
        raise ContractError("incompatible_protocol_major")
    return value["minor"]


@dataclass(frozen=True)
class Hello:
    device_id: str
    firmware: str
    protocol_minor: int
    capabilities: frozenset[str]
    boot_id: str


def parse_hello(raw: bytes, expected_device_id: str | None = None) -> Hello:
    doc = _object(raw, MAX_HELLO)
    if doc.get("product") != PRODUCT or doc.get("device_type") != "s3":
        raise ContractError("wrong_device")
    if not isinstance(doc.get("protocol"), dict) or doc["protocol"].get("name") != PROTOCOL:
        raise ContractError("wrong_protocol")
    minor = _protocol(doc["protocol"])
    ident = doc.get("device_id")
    firmware = doc.get("firmware")
    boot_id = doc.get("boot_id")
    capabilities = doc.get("capabilities")
    if not isinstance(ident, str) or not 1 <= len(ident) <= 64 or not ident.isascii():
        raise ContractError("invalid_device_id")
    if expected_device_id is not None and ident != expected_device_id:
        raise ContractError("unexpected_device_id")
    if not isinstance(firmware, str) or not 1 <= len(firmware) <= 32:
        raise ContractError("invalid_firmware")
    if not isinstance(boot_id, str) or not 1 <= len(boot_id) <= 64:
        raise ContractError("invalid_boot_id")
    if not isinstance(capabilities, list) or any(not isinstance(x, str) or len(x) > 48 for x in capabilities):
        raise ContractError("invalid_capabilities")
    required = {"face-state-v1"}
    if not required.issubset(capabilities):
        raise ContractError("missing_face_capability")
    return Hello(ident, firmware, minor, frozenset(capabilities), boot_id)


@dataclass(frozen=True)
class Face:
    boot_id: str
    seq: int
    state: str
    session_active: bool
    ttl_ms: int
    text_kind: str
    text_value: str


def parse_face(raw: bytes, hello: Hello) -> Face:
    doc = _object(raw, MAX_FACE)
    if doc.get("schema") != 1 or doc.get("origin") != "XIAOZHI_REAL":
        raise ContractError("wrong_face_origin")
    _protocol(doc.get("protocol"))
    if doc.get("boot_id") != hello.boot_id:
        raise ContractError("stale_boot_id")
    if doc.get("state") not in STATES:
        raise ContractError("unknown_face_state")
    if type(doc.get("session_active")) is not bool:
        raise ContractError("invalid_session_flag")
    if not _int(doc.get("seq")):
        raise ContractError("invalid_seq")
    if not _int(doc.get("ttl_ms"), minimum=500, maximum=4000):
        raise ContractError("invalid_ttl")
    text = doc.get("text", {"kind": "none", "value": ""})
    if not isinstance(text, dict) or text.get("kind") not in KINDS or not isinstance(text.get("value"), str):
        raise ContractError("invalid_text")
    if len(text["value"].encode("utf-8")) > 48 or any(ord(c) < 32 for c in text["value"]):
        raise ContractError("unsafe_text")
    if text["kind"] == "none" and text["value"]:
        raise ContractError("unexpected_text")
    if not doc["session_active"] and text["kind"] in {"user", "assistant"}:
        raise ContractError("private_text_without_session")
    return Face(hello.boot_id, doc["seq"], doc["state"],
                doc["session_active"], doc["ttl_ms"], text["kind"], text["value"])


@dataclass(frozen=True)
class FrameTracker:
    """Pure replay filter. Caller discards state after TTL or device restart."""

    boot_id: str = ""
    last_seq: int | None = None

    def advance(self, face: Face) -> "FrameTracker":
        if self.boot_id and self.boot_id != face.boot_id:
            return FrameTracker(face.boot_id, face.seq)
        if self.last_seq is not None:
            # RFC-1982-style uint32 forward comparison, with wraparound.
            delta = (face.seq - self.last_seq) & 0xFFFFFFFF
            if delta == 0 or delta >= 0x80000000:
                raise ContractError("duplicate_or_stale_sequence")
        return FrameTracker(face.boot_id, face.seq)


def _read_json(url: str, limit: int, *, timeout: float = 1.5) -> bytes:
    # No redirects: prevent discovery URL from moving outside the LAN.
    class NoRedirect(HTTPRedirectHandler):
        def http_error_302(self, req, fp, code, msg, headers):
            raise ContractError("redirect_forbidden")
        http_error_301 = http_error_302
        http_error_303 = http_error_302
        http_error_307 = http_error_302
        http_error_308 = http_error_302

    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(url, method="GET", headers={"Accept": "application/json"}), timeout=timeout) as reply:
        if reply.status != 200:
            raise ContractError("http_not_ok")
        data = reply.read(limit + 1)
    if len(data) > limit:
        raise ContractError("payload_too_large")
    return data


def discover_hello(host: str = DEFAULT_HOST, *, expected_device_id: str | None = None,
                   resolver=socket.getaddrinfo, reader=_read_json) -> tuple[str, Hello]:
    """Resolve .local host, compare ALL responding IPv4 LAN candidates.

    This is a diagnostics helper, NOT an authenticated control channel. Never
    use this identity proof alone to authorize OTA or other changes.
    """
    if not isinstance(host, str) or not host.endswith(".local") or len(host) > 128:
        raise ContractError("hostname_must_be_local")
    try:
        addresses = resolver(host, 80, socket.AF_INET, socket.SOCK_STREAM)
    except (OSError, socket.gaierror) as exc:
        raise ContractError("mdns_unavailable") from exc
    from ipaddress import ip_address
    candidates = sorted({entry[4][0] for entry in addresses if entry[0] == socket.AF_INET})
    candidates = [ip for ip in candidates if ip_address(ip).is_private and
                  not ip_address(ip).is_loopback and not ip_address(ip).is_link_local]
    matches: list[tuple[str, Hello]] = []
    for ip in candidates[:8]:
        try:
            hello = parse_hello(reader(f"http://{ip}/botizin/v1/hello", MAX_HELLO),
                                expected_device_id=expected_device_id)
            matches.append((ip, hello))
        except (ContractError, OSError, URLError, HTTPError, TimeoutError):
            continue
    if not matches:
        raise ContractError("no_compatible_s3_found")
    if len(matches) != 1:
        raise ContractError("ambiguous_s3_identity")
    return matches[0]


def compatible(hello: Hello, *, required: str = "face-state-v1") -> bool:
    return required in hello.capabilities
