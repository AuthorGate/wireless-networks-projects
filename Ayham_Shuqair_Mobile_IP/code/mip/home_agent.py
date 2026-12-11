"""
Home Agent (HA) — keeps the mobile node's permanent home address reachable.

Two UDP endpoints:
  * tunnel endpoint  (MN-facing): registration requests + tunnelled packets
  * home endpoint    (CN-facing): one per registered home address; this is the
                      address the rest of the Internet uses to reach the MN.

Binding cache:  home_address -> (care_of_addr, expiry_time)

Run standalone on a server in Palestine (e.g. a university or ISP host):
    python -m mip.home_agent --bind 0.0.0.0 --tunnel-port 4344 --home-port 5000
"""

import argparse
import asyncio
import time

from . import protocol as P


class _Endpoint(asyncio.DatagramProtocol):
    def __init__(self, on_packet):
        self.on_packet = on_packet
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.on_packet(data, addr)


class HomeAgent:
    def __init__(self, key: bytes, bind_ip="127.0.0.1", tunnel_port=4344,
                 home_ports=None, max_lifetime=1800, wan_delay=0.0, log=print):
        self.key = key
        self.bind_ip = bind_ip
        self.tunnel_port = tunnel_port
        self.home_ports = home_ports or {}      # home_address -> port
        self.max_lifetime = max_lifetime
        self.wan_delay = wan_delay              # emulated one-way delay HA<->MN
        self.log = log
        self.bindings = {}                      # home_address -> [coa(tuple), expiry]
        self.last_id = {}                       # replay protection
        self.cn_peer = {}                       # home_address -> last CN address
        self.home_eps = {}
        self.tunnel = None
        self.stats = {"registrations": 0, "tunnelled_to_mn": 0,
                      "tunnelled_from_mn": 0, "dropped_no_binding": 0}

    async def start(self):
        loop = asyncio.get_running_loop()
        tr, _ = await loop.create_datagram_endpoint(
            lambda: _Endpoint(self._on_tunnel), local_addr=(self.bind_ip, self.tunnel_port))
        self.tunnel = tr
        for home, port in self.home_ports.items():
            tr, _ = await loop.create_datagram_endpoint(
                lambda h=home: _Endpoint(lambda d, a, h=h: self._on_home(h, d, a)),
                local_addr=(self.bind_ip, port))
            self.home_eps[home] = tr
        self.log(f"[HA] tunnel {self.bind_ip}:{self.tunnel_port}, homes {self.home_ports}")

    def close(self):
        for tr in [self.tunnel, *self.home_eps.values()]:
            if tr:
                tr.close()

    # ---------------------------------------------------------------- helpers
    def _later(self, fn, *args):
        if self.wan_delay > 0:
            asyncio.get_running_loop().call_later(self.wan_delay, fn, *args)
        else:
            fn(*args)

    def _binding(self, home):
        b = self.bindings.get(home)
        if not b or b[1] < time.monotonic():
            return None
        return b[0]

    # ------------------------------------------------------- MN-facing traffic
    def _on_tunnel(self, data, addr):
        self._later(self._handle_tunnel, data, addr)

    def _handle_tunnel(self, data, addr):
        mtype, payload = P.parse(data)
        if mtype == P.T_REG_REQUEST:
            self._handle_registration(payload, addr)
        elif mtype == P.T_TUNNEL_DATA:
            home, inner = payload
            # reverse tunnel: only accept from the registered care-of address
            if self._binding(home) != addr:
                self.stats["dropped_no_binding"] += 1
                return
            cn = self.cn_peer.get(home)
            if cn and home in self.home_eps:
                self.home_eps[home].sendto(inner, cn)   # CN sees the home address
                self.stats["tunnelled_from_mn"] += 1

    def _handle_registration(self, req, addr):
        home = req.get("home_address")
        ident = req.get("id", 0)
        if not P.verify(self.key, req):
            code = P.CODE_BAD_AUTH
        elif ident <= self.last_id.get(home, -1):
            code = P.CODE_BAD_ID
        else:
            code = P.CODE_ACCEPTED
        lifetime = min(int(req.get("lifetime", 0)), self.max_lifetime)
        if code == P.CODE_ACCEPTED:
            self.last_id[home] = ident
            if lifetime == 0:                         # deregistration (back home)
                self.bindings.pop(home, None)
            else:
                # NAT-aware: bind to the *observed* source, not the claimed CoA
                self.bindings[home] = [addr, time.monotonic() + lifetime]
            self.stats["registrations"] += 1
            self.log(f"[HA] binding {home} -> {addr[0]}:{addr[1]} (lifetime {lifetime}s)")
        reply = P.build_reg_reply(self.key, code, home, lifetime, ident)
        self._later(self.tunnel.sendto, reply, addr)

    # ------------------------------------------------------- CN-facing traffic
    def _on_home(self, home, data, addr):
        self.cn_peer[home] = addr
        coa = self._binding(home)
        if coa is None:
            self.stats["dropped_no_binding"] += 1
            return
        self.stats["tunnelled_to_mn"] += 1
        self._later(self.tunnel.sendto, P.encapsulate(home, data), coa)


def main():
    ap = argparse.ArgumentParser(description="Mobile IP Home Agent (UDP tunnel)")
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--tunnel-port", type=int, default=4344)
    ap.add_argument("--home", default="10.70.0.2", help="home address served")
    ap.add_argument("--home-port", type=int, default=5000)
    ap.add_argument("--key", default="change-me")
    args = ap.parse_args()

    async def run():
        ha = HomeAgent(args.key.encode(), args.bind, args.tunnel_port,
                       {args.home: args.home_port})
        await ha.start()
        await asyncio.Event().wait()

    asyncio.run(run())


if __name__ == "__main__":
    main()
