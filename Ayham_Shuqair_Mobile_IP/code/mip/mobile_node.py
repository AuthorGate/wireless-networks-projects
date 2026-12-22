"""
Mobile Node (MN) — the phone/laptop of the Palestinian user.

The MN always talks to the world as its *home address*. Whenever the radio
moves to a new network (Jawwal -> Israeli operator -> Wi-Fi at a checkpoint
queue ...) it gets a new local IP (the care-of address, CoA). The MN then:
  1. opens a socket on the new CoA,
  2. sends an authenticated Registration Request to the Home Agent,
  3. keeps tunnelling traffic; the HA re-points the binding,
so TCP/UDP sessions that the correspondent sees never change address.

`on_new_care_of()` is the hook the mobility monitor (core/mobility_monitor.py)
calls when it detects an IP / network change on the real phone.
"""

import asyncio
import time

from . import protocol as P


class _Sock(asyncio.DatagramProtocol):
    def __init__(self, mn):
        self.mn = mn

    def datagram_received(self, data, addr):
        self.mn._on_datagram(data, addr)


class MobileNode:
    def __init__(self, key: bytes, home_address: str, ha_addr: tuple,
                 lifetime=300, reg_retry=0.25, log=print):
        self.key = key
        self.home_address = home_address
        self.ha_addr = ha_addr
        self.lifetime = lifetime
        self.reg_retry = reg_retry
        self.log = log
        self.transport = None
        self.coa = None
        self.registered = asyncio.Event()
        self.pending_id = None
        self.on_app_data = lambda payload: None
        self.history = []          # (t_start, t_registered, coa)

    # --------------------------------------------------------------- mobility
    async def on_new_care_of(self, local_ip: str, local_port: int = 0):
        """Called after layer-2 attach to a new network."""
        if self.transport:
            self.transport.close()            # old network is gone
        self.registered.clear()
        loop = asyncio.get_running_loop()
        self.transport, _ = await loop.create_datagram_endpoint(
            lambda: _Sock(self), local_addr=(local_ip, local_port))
        self.coa = self.transport.get_extra_info("sockname")
        t0 = time.perf_counter()
        while not self.registered.is_set():   # retransmit until accepted
            self.pending_id = time.time_ns()
            self.transport.sendto(P.build_reg_request(
                self.key, self.home_address, f"{self.ha_addr[0]}",
                f"{self.coa[0]}:{self.coa[1]}", self.lifetime, self.pending_id),
                self.ha_addr)
            try:
                await asyncio.wait_for(self.registered.wait(), self.reg_retry)
            except asyncio.TimeoutError:
                pass
        t1 = time.perf_counter()
        self.history.append((t0, t1, self.coa))
        self.log(f"[MN] registered CoA {self.coa[0]}:{self.coa[1]} in {(t1-t0)*1000:.1f} ms")
        return t1 - t0

    def detach(self):
        """Radio lost (coverage gap): nothing can be sent or received."""
        if self.transport:
            self.transport.close()
            self.transport = None
        self.registered.clear()

    # ---------------------------------------------------------------- traffic
    def send(self, inner: bytes):
        if self.transport and self.registered.is_set():
            self.transport.sendto(P.encapsulate(self.home_address, inner), self.ha_addr)

    def _on_datagram(self, data, addr):
        mtype, payload = P.parse(data)
        if mtype == P.T_REG_REPLY:
            if (P.verify(self.key, payload) and payload.get("id") == self.pending_id
                    and payload.get("code") == P.CODE_ACCEPTED):
                self.registered.set()
        elif mtype == P.T_TUNNEL_DATA:
            home, inner = payload
            if home == self.home_address:
                self.on_app_data(inner)
