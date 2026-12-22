"""
Simplified Mobile IPv4 messages (after RFC 5944) carried over UDP.

Why UDP and not IP-in-IP?  Palestinian mobile operators place subscribers
behind carrier-grade NAT (CGNAT). Plain IP-in-IP (protocol 4) cannot cross a
NAT, so we follow the idea of RFC 3519 ("Mobile IP Traversal of NAT Devices")
and tunnel everything inside UDP. We also use co-located care-of addresses
(no Foreign Agent), because no Palestinian or Israeli operator runs Foreign
Agents for us, and reverse tunnelling (RFC 3024) so traffic from the mobile
node always leaves through the Home Agent.

Wire format (all messages):  4-byte magic "MIP4" | 1-byte type | payload
"""

import hashlib
import hmac
import json
import struct
import time

MAGIC = b"MIP4"

T_REG_REQUEST = 1      # RFC 5944 type 1
T_REG_REPLY = 3        # RFC 5944 type 3
T_TUNNEL_DATA = 100    # encapsulated user packet (our UDP tunnel)

# Reply codes (subset of RFC 5944 section 3.4)
CODE_ACCEPTED = 0
CODE_BAD_AUTH = 131         # mobile node failed authentication
CODE_BAD_ID = 133           # identification mismatch (replay)
CODE_TOO_LONG = 69          # requested lifetime too long

# Overhead added to every user packet by the tunnel:
# outer IPv4 (20) + outer UDP (8) + our header (4 magic + 1 type + 4 home addr) = 37
TUNNEL_OVERHEAD_BYTES = 20 + 8 + 4 + 1 + 4


def _sign(key: bytes, body: dict) -> str:
    raw = json.dumps(body, sort_keys=True).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def build_reg_request(key, home_address, home_agent, care_of, lifetime, ident=None):
    body = {
        "home_address": home_address,
        "home_agent": home_agent,
        "care_of": care_of,              # co-located CoA as "ip:port"
        "lifetime": int(lifetime),
        "id": ident if ident is not None else time.time_ns(),
        "flags": {"T": True, "D": True},  # reverse tunnel, decapsulation by MN
    }
    body["auth"] = _sign(key, {k: v for k, v in body.items()})
    return MAGIC + bytes([T_REG_REQUEST]) + json.dumps(body).encode()


def build_reg_reply(key, code, home_address, lifetime, ident):
    body = {"code": code, "home_address": home_address,
            "lifetime": int(lifetime), "id": ident}
    body["auth"] = _sign(key, {k: v for k, v in body.items()})
    return MAGIC + bytes([T_REG_REPLY]) + json.dumps(body).encode()


def verify(key, body: dict) -> bool:
    given = body.get("auth", "")
    expected = _sign(key, {k: v for k, v in body.items() if k != "auth"})
    return hmac.compare_digest(given, expected)


def encapsulate(home_address: str, inner: bytes) -> bytes:
    ha = bytes(int(x) for x in home_address.split("."))
    return MAGIC + bytes([T_TUNNEL_DATA]) + ha + inner


def parse(datagram: bytes):
    """Return (type, payload) or (None, None) if not ours."""
    if len(datagram) < 5 or datagram[:4] != MAGIC:
        return None, None
    mtype = datagram[4]
    if mtype == T_TUNNEL_DATA:
        home = ".".join(str(b) for b in datagram[5:9])
        return mtype, (home, datagram[9:])
    return mtype, json.loads(datagram[5:].decode())


# ---- tiny application payload used by the demo: seq number + send timestamp
APP_FMT = "!Id"


def app_packet(seq: int, size: int = 160) -> bytes:
    head = struct.pack(APP_FMT, seq, time.perf_counter())
    return head + b"\x00" * max(0, size - len(head))


def app_unpack(data: bytes):
    return struct.unpack(APP_FMT, data[:struct.calcsize(APP_FMT)])
