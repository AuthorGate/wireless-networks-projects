"""
Mobility monitor — the modification of android-ip-rotator-adb.

The original tool *forced* IP changes (airplane-mode toggles) and checked
whether the public IP changed. We turn it around: we *watch* a phone that is
moving through the West Bank and record every mobility event that breaks
sessions:
    * serving operator changes   (Jawwal / Ooredoo  <->  Israeli operator)
    * radio technology changes   (UMTS/HSPA <-> GSM/EDGE <-> LTE)
    * Wi-Fi <-> cellular switches
    * loss of service (coverage hole) and its duration
    * local and public IP changes   (= every one of these kills TCP sessions)

Each event is written to a CSV trace and, if a Mobile IP mobile node is
attached, triggers re-registration with the Home Agent (care-of address
update) so the session survives.

Usage
    live phone over USB (needs adb, USB debugging on):
        python -m core.mobility_monitor --adb adb --interval 1 --out results/trace.csv
    replay a recorded trace (no phone needed):
        python -m core.mobility_monitor --replay results/sample_trace.csv
"""

import argparse
import csv
import os
import time

from core.rotator import adb, get_public_ip, phone_wifi_on

FIELDS = ["t", "operator", "rat", "wifi", "local_ip", "public_ip", "in_service"]


def read_phone_state(adb_path, with_public_ip=False, ip_timeout=3):
    """One snapshot of the phone's mobility state (no root needed)."""
    operator = adb(adb_path, "shell getprop gsm.operator.alpha").split(",")[0].strip()
    rat = adb(adb_path, "shell getprop gsm.network.type").split(",")[0].strip()
    wifi = phone_wifi_on(adb_path)
    # first global IPv4 on a cellular (rmnet/ccmni) or wlan interface
    local_ip = ""
    for line in adb(adb_path, "shell ip -4 -o addr").splitlines():
        parts = line.split()
        if len(parts) >= 4 and not parts[1].startswith("lo"):
            if parts[1].startswith(("rmnet", "ccmni", "wlan", "seth", "v4-")):
                local_ip = parts[3].split("/")[0]
                break
    in_service = bool(local_ip) and rat.upper() not in ("", "UNKNOWN")
    public_ip = get_public_ip(ip_timeout) if with_public_ip else ""
    return {"t": round(time.time(), 2), "operator": operator, "rat": rat,
            "wifi": int(wifi), "local_ip": local_ip,
            "public_ip": public_ip or "", "in_service": int(in_service)}


def classify(prev, cur):
    """Return list of mobility events between two snapshots."""
    ev = []
    if prev is None:
        return ev
    if prev["in_service"] and not cur["in_service"]:
        ev.append("SERVICE_LOST")
    if not prev["in_service"] and cur["in_service"]:
        ev.append("SERVICE_RESTORED")
    if cur["in_service"] and prev["operator"] != cur["operator"]:
        ev.append("OPERATOR_CHANGE")
    if cur["in_service"] and prev["in_service"] and prev["rat"] != cur["rat"]:
        ev.append("RAT_CHANGE")
    if prev["wifi"] != cur["wifi"]:
        ev.append("WIFI_SWITCH")
    last_ip = prev.get("_last_ip") or prev["local_ip"]
    if cur["local_ip"] and last_ip and last_ip != cur["local_ip"]:
        ev.append("IP_CHANGE")          # <- this is what breaks sessions
    if cur["public_ip"] and prev["public_ip"] and prev["public_ip"] != cur["public_ip"]:
        ev.append("PUBLIC_IP_CHANGE")
    return ev


class MobilityMonitor:
    def __init__(self, on_new_care_of=None, log=print):
        self.prev = None
        self.lost_at = None
        self.events = []
        self.on_new_care_of = on_new_care_of    # e.g. MobileNode re-registration
        self.log = log

    def feed(self, snap):
        evs = classify(self.prev, snap)
        for e in evs:
            rec = {"t": snap["t"], "event": e, "operator": snap["operator"],
                   "rat": snap["rat"], "ip": snap["local_ip"]}
            if e == "SERVICE_LOST":
                self.lost_at = snap["t"]
            if e == "SERVICE_RESTORED" and self.lost_at is not None:
                rec["gap_s"] = round(snap["t"] - self.lost_at, 2)
                self.lost_at = None
            self.events.append(rec)
            self.log(f"[MON] {e:17s} op={snap['operator']!r} rat={snap['rat']} ip={snap['local_ip']}"
                     + (f" gap={rec['gap_s']}s" if "gap_s" in rec else ""))
        if "IP_CHANGE" in evs:
            if self.on_new_care_of:
                self.on_new_care_of(snap["local_ip"])
        snap["_last_ip"] = snap["local_ip"] or (self.prev or {}).get("_last_ip", "")
        self.prev = snap
        return evs

    def summary(self):
        s = {}
        for e in self.events:
            s[e["event"]] = s.get(e["event"], 0) + 1
        gaps = [e["gap_s"] for e in self.events if "gap_s" in e]
        s["total_gap_s"] = round(sum(gaps), 2)
        return s


def replay(path, mon):
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["t"] = float(row["t"])
            row["wifi"] = int(row["wifi"])
            row["in_service"] = int(row["in_service"])
            mon.feed(row)


def live(adb_path, interval, out, public_every):
    mon = MobilityMonitor()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        i = 0
        try:
            while True:
                snap = read_phone_state(adb_path, with_public_ip=(public_every and i % public_every == 0))
                w.writerow(snap); f.flush()
                mon.feed(snap)
                i += 1
                time.sleep(interval)
        except KeyboardInterrupt:
            pass
    print(mon.summary())


def main():
    ap = argparse.ArgumentParser(description="Mobility monitor (Mobile IP trigger)")
    ap.add_argument("--adb", default="adb")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--public-every", type=int, default=10,
                    help="query public IP every N samples (0 = never)")
    ap.add_argument("--out", default="results/trace.csv")
    ap.add_argument("--replay", help="replay a CSV trace instead of a live phone")
    a = ap.parse_args()
    if a.replay:
        mon = MobilityMonitor()
        replay(a.replay, mon)
        print(mon.summary())
    else:
        live(a.adb, a.interval, a.out, a.public_every)


if __name__ == "__main__":
    main()
