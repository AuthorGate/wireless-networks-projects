"""
Live emulation on one machine: a voice/video-like stream (50 packets/s)
from a correspondent (e.g. a university Zoom/Teams server) to a Palestinian
student travelling on the road, with and without Mobile IP.

Different loopback addresses stand for different access networks:
    127.0.1.1  Palestinian operator (3G)      e.g. Jawwal / Ooredoo
    127.0.2.1  Israeli operator (settlement tower coverage)
    127.0.3.1  Wi-Fi hotspot (cafe / checkpoint queue)

Real UDP sockets, real registration messages, real HMAC authentication.
Delays that the loopback cannot produce are injected and printed (ASSUMED_*).

    python -I demo_handover.py            -> results/demo_results.json
"""

import asyncio
import json
import os
import statistics
import time

from mip import protocol as P
from mip.home_agent import HomeAgent
from mip.mobile_node import MobileNode

KEY = b"zawiya-salfit-demo-key"
HOME_ADDR = "10.70.0.2"
HA_TUNNEL = ("127.0.0.1", 4344)
HA_HOME_PORT = 5000

PPS = 50                       # 20 ms voice frames
ASSUMED_WAN_ONE_WAY = 0.035    # MN <-> HA / CN one-way delay (s)
ASSUMED_L2_ATTACH = 0.5        # radio attach + new IP from new network (s)
ASSUMED_APP_DETECT = 2.0       # app keep-alive timeout before it notices (s)
ASSUMED_APP_SETUP = 1.0        # new TCP+TLS+login for the call (s), excl. RTT

# Journey: (time_s, event, network_ip, gap_s)
JOURNEY = [
    (0.0,  "start on Palestinian 3G", "127.0.1.1", 0.0),
    (6.0,  "settlement zone: switch to Israeli network", "127.0.2.1", 0.0),
    (12.0, "back to Palestinian 3G", "127.0.1.1", 0.0),
    (18.0, "coverage hole near checkpoint, then Palestinian 3G", "127.0.1.1", 3.0),
    (26.0, "Wi-Fi hotspot at checkpoint queue", "127.0.3.1", 0.0),
]
DURATION = 34.0


class Receiver:
    def __init__(self):
        self.arrivals = []                       # (t, seq)

    def got(self, data):
        seq, _ = P.app_unpack(data)
        self.arrivals.append((time.perf_counter(), seq))


def outages(arrivals, t0, min_gap=0.1):
    out = []
    for (ta, _), (tb, _) in zip(arrivals, arrivals[1:]):
        if tb - ta > min_gap:
            out.append({"at_s": round(ta - t0, 2), "length_s": round(tb - ta, 3)})
    return out


# ----------------------------------------------------------------- MOBILE IP
async def run_mobile_ip():
    log = lambda m: print("   " + m)
    ha = HomeAgent(KEY, "127.0.0.1", HA_TUNNEL[1], {HOME_ADDR: HA_HOME_PORT},
                   wan_delay=ASSUMED_WAN_ONE_WAY, log=log)
    await ha.start()
    mn = MobileNode(KEY, HOME_ADDR, HA_TUNNEL, log=log)
    rx = Receiver()
    mn.on_app_data = rx.got

    loop = asyncio.get_running_loop()

    class CN(asyncio.DatagramProtocol):
        pass
    cn_tr, _ = await loop.create_datagram_endpoint(CN, local_addr=("127.0.0.1", 0))

    reg_times = []
    t0 = time.perf_counter()
    await mn.on_new_care_of(JOURNEY[0][2])

    async def sender():
        seq = 0
        while time.perf_counter() - t0 < DURATION:
            # the correspondent only ever knows the HOME address (HA home port)
            cn_tr.sendto(P.app_packet(seq), ("127.0.0.1", HA_HOME_PORT))
            seq += 1
            await asyncio.sleep(1 / PPS)
        return seq

    async def mover():
        for t, label, ip, gap in JOURNEY[1:]:
            await asyncio.sleep(max(0, t - (time.perf_counter() - t0)))
            log(f"t={t:5.1f}s  {label}")
            mn.detach()
            await asyncio.sleep(gap + ASSUMED_L2_ATTACH)
            reg_times.append(await mn.on_new_care_of(ip))

    sent, _ = await asyncio.gather(sender(), mover())
    await asyncio.sleep(0.3)
    cn_tr.close(); mn.detach(); ha.close()
    return {"sent": sent, "received": len(rx.arrivals),
            "session_kept": True, "outages": outages(rx.arrivals, t0),
            "registration_ms": [round(x * 1000, 1) for x in reg_times],
            "ha_stats": ha.stats, "ip_seen_by_cn": HOME_ADDR}


# ------------------------------------------------------- BASELINE (no MIP)
async def run_baseline():
    """Correspondent sends straight to whatever IP the phone currently has.
    When the IP changes the old session is dead; the app must notice
    (keep-alive timeout) and set up a brand-new session."""
    log = lambda m: print("   " + m)
    loop = asyncio.get_running_loop()
    rx = Receiver()
    state = {"dst": None, "sock": None, "sessions": 0}

    class MNsock(asyncio.DatagramProtocol):
        def datagram_received(self, data, addr):
            rx.got(data)

    class CNsock(asyncio.DatagramProtocol):
        pass
    cn_tr, _ = await loop.create_datagram_endpoint(CNsock, local_addr=("127.0.0.1", 0))

    async def attach(ip):
        tr, _ = await loop.create_datagram_endpoint(MNsock, local_addr=(ip, 0))
        state["sock"] = tr
        return tr.get_extra_info("sockname")

    async def new_session(addr):
        # handshake: 3 one-way trips (SYN/SYN-ACK/ACK) + TLS/login time
        await asyncio.sleep(3 * ASSUMED_WAN_ONE_WAY + ASSUMED_APP_SETUP)
        state["dst"] = addr
        state["sessions"] += 1

    t0 = time.perf_counter()
    await new_session(await attach(JOURNEY[0][2]))
    t0 = time.perf_counter()

    async def sender():
        seq = 0
        while time.perf_counter() - t0 < DURATION:
            if state["dst"]:
                d = state["dst"]
                loop.call_later(ASSUMED_WAN_ONE_WAY, cn_tr.sendto, P.app_packet(seq), d)
            seq += 1
            await asyncio.sleep(1 / PPS)
        return seq

    async def mover():
        for t, label, ip, gap in JOURNEY[1:]:
            await asyncio.sleep(max(0, t - (time.perf_counter() - t0)))
            log(f"t={t:5.1f}s  {label}  -> new IP, session broken")
            state["sock"].close()
            await asyncio.sleep(gap + ASSUMED_L2_ATTACH)
            addr = await attach(ip)
            await asyncio.sleep(ASSUMED_APP_DETECT)     # app notices silence
            await new_session(addr)

    sent, _ = await asyncio.gather(sender(), mover())
    await asyncio.sleep(0.3)
    cn_tr.close(); state["sock"].close()
    return {"sent": sent, "received": len(rx.arrivals),
            "session_kept": False, "sessions_created": state["sessions"],
            "outages": outages(rx.arrivals, t0)}


def summary(r):
    o = [x["length_s"] for x in r["outages"]]
    return {"delivery_ratio": round(r["received"] / r["sent"], 4),
            "outage_count": len(o),
            "total_outage_s": round(sum(o), 2),
            "median_outage_s": round(statistics.median(o), 3) if o else 0}


async def main():
    print("== Mobile IP (home agent + UDP tunnel) ==")
    mip = await run_mobile_ip()
    print("== Baseline: no mobility support ==")
    base = await run_baseline()
    res = {"assumptions": {k: v for k, v in globals().items() if k.startswith("ASSUMED_")},
           "journey": JOURNEY, "pps": PPS,
           "mobile_ip": {**mip, "summary": summary(mip)},
           "baseline": {**base, "summary": summary(base)}}
    os.makedirs("results", exist_ok=True)
    with open("results/demo_results.json", "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps({"mobile_ip": res["mobile_ip"]["summary"],
                      "baseline": res["baseline"]["summary"],
                      "registration_ms": mip["registration_ms"]}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
