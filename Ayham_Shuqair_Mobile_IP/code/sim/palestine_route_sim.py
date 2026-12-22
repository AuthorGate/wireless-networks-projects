"""
Monte-Carlo simulation of session continuity for a Palestinian commuter.

Python port + extension of the handover experiment (Experiment 4, IIT-KGP
virtual lab) in Amey-Thakur/MOBILE-COMMUNICATION-AND-COMPUTING... :
  * same ideas: path loss + log-normal shadowing, SNR/RSS threshold,
    hysteresis, counting handoffs and call drops;
  * extended to a road trip with TWO operators (Palestinian and Israeli),
    zones where Palestinian towers are not allowed (Area C / near
    settlements), a checkpoint queue, and IP-layer effects
    (new IP on every network change -> session break) vs Mobile IP.

ILLUSTRATIVE SCENARIO — tower positions and zones are invented to resemble
an Area-C-heavy intercity road (e.g. Ramallah -> Jericho, ~40 km). They are
NOT a map of real towers.

    python sim/palestine_route_sim.py      -> results/*.csv, results/*.png
"""

import json
import os
import sys

import numpy as np

OUT = os.path.join(os.path.dirname(__file__), "..", "results")

# ------------------------------------------------------------------ scenario
ROUTE_KM = 40.0
SPEED_KMH = 60.0
CHECKPOINT_KM, CHECKPOINT_WAIT_S = 15.0, 300        # queue at a checkpoint
RESTRICTED = [(7.0, 13.5), (17.0, 26.0), (30.0, 35.0)]   # no Palestinian towers

FC_MHZ, H_BS, H_MS = 900.0, 30.0, 1.5             # Hata parameters
P_TX_DBM = 43.0
SIGMA_DB, DCORR_M = 6.0, 100.0                    # log-normal shadowing
RSS_MIN = -102.0
TERRAIN_DB = -5.0      # hilly terrain: between Hata urban and suburban

# Palestinian (PS) towers: every ~2.5 km, but none inside restricted zones
PS_TOWERS = [(x, 0.4 + 0.6 * ((i * 7) % 3)) for i, x in enumerate(np.arange(0.5, 40.5, 2.5))
             if not any(a - 1.0 <= x <= b + 1.0 for a, b in RESTRICTED)]
# Israeli (IL) towers: sited at settlements / main junctions along the road
IL_TOWERS = [(4.0, 2.5), (10.0, 1.0), (16.0, 1.2), (21.5, 0.8), (28.0, 1.5),
             (33.0, 0.9), (39.0, 2.5)]

# ------------------------------------------------- IP-layer / app parameters
L2_SWITCH_S = 0.5        # attach to the other network
MIP_REG_S = 0.07         # registration RTT to home agent (measured in demo)
APP_RECONNECT_S = 3.1    # keep-alive detection 2 s + new session 1.1 s (demo)
PDP_LOSS_S = 5.0         # outage longer than this -> PDP context lost -> new IP
APP_TIMEOUT_S = 15.0     # even with MIP, a call dies after 15 s of silence
PINGPONG_WINDOW_S = 10.0

STRATEGIES = {
    "A Palestinian SIM only": dict(dual=False, hyst=None, mip=False),
    "B Palestinian SIM + Mobile IP": dict(dual=False, hyst=None, mip=True),
    "C Dual-SIM, strongest signal": dict(dual=True, hyst=0.0, mip=False, policy="strongest"),
    "D Dual-SIM, PS-preferred + hysteresis": dict(dual=True, hyst=6.0, mip=False),
    "E Proposed: D + Mobile IP": dict(dual=True, hyst=6.0, mip=True),
}


def hata_pl(d_km):
    """Okumura-Hata (urban form, Rappaport ch.4). The urban form is used on
    purpose as a stand-in for the hilly West Bank terrain (no suburban credit)."""
    d = np.maximum(d_km, 0.05)
    a_hm = (1.1 * np.log10(FC_MHZ) - 0.7) * H_MS - (1.56 * np.log10(FC_MHZ) - 0.8)
    pl = (69.55 + 26.16 * np.log10(FC_MHZ) - 13.82 * np.log10(H_BS) - a_hm
          + (44.9 - 6.55 * np.log10(H_BS)) * np.log10(d))
    return pl + TERRAIN_DB


def trajectory():
    t_drive = ROUTE_KM / SPEED_KMH * 3600
    xs = []
    x, v = 0.0, SPEED_KMH / 3600
    waited = 0
    while x < ROUTE_KM:
        xs.append(x)
        if abs(x - CHECKPOINT_KM) < v / 2 + 1e-9 and waited < CHECKPOINT_WAIT_S:
            waited += 1
            continue
        x += v
    return np.array(xs)


def rss_matrix(xs, towers, rng):
    if not towers:
        return np.full((len(xs), 1), -200.0)
    tx = np.array(towers)
    d = np.sqrt((xs[:, None] - tx[None, :, 0]) ** 2 + tx[None, :, 1] ** 2)
    mean = P_TX_DBM - hata_pl(d)
    # spatially-correlated shadowing (Gudmundson AR(1) over distance)
    step_m = np.abs(np.diff(xs, prepend=xs[0])) * 1000
    rho = np.exp(-step_m / DCORR_M)
    sh = np.zeros_like(mean)
    sh[0] = rng.normal(0, SIGMA_DB, tx.shape[0])
    for k in range(1, len(xs)):
        sh[k] = rho[k] * sh[k - 1] + np.sqrt(1 - rho[k] ** 2) * rng.normal(0, SIGMA_DB, tx.shape[0])
    return mean + sh


def best(rss):
    return rss.max(axis=1)


def run_strategy(ps, il, cfg):
    """Return per-trip metrics. ps/il are best-server RSS per second (dBm)."""
    n = len(ps)
    net = "PS"                 # current network
    ttt = 0                    # time-to-trigger counter
    outage_run = 0.0
    blocked_until = -1.0       # app unusable until this time
    m = dict(session_breaks=0, interruption_s=0.0, network_switches=0,
             ip_changes=0, pingpong=0, time_on_ps_s=0, coverage_gap_s=0)
    last_switch_t = -1e9
    usable = np.zeros(n)          # fraction of each second the call works

    def lose_session(t):
        nonlocal blocked_until
        m["session_breaks"] += 1
        blocked_until = max(blocked_until, t + APP_RECONNECT_S)

    for t in range(n):
        # ---- network selection
        if cfg["dual"]:
            target = net
            if cfg.get("policy") == "strongest":         # strongest, no margin
                target = "PS" if ps[t] >= il[t] else "IL"
                ttt_need = 3
            else:                                        # prefer Palestinian
                if net == "PS" and ps[t] < RSS_MIN + 2 and il[t] > ps[t]:
                    target = "IL"
                elif net == "IL" and ps[t] > RSS_MIN + 2 + cfg["hyst"]:
                    target = "PS"
                ttt_need = 2
            ttt = ttt + 1 if target != net else 0
            if ttt >= ttt_need:
                net, ttt = target, 0
                m["network_switches"] += 1
                if t - last_switch_t < PINGPONG_WINDOW_S:
                    m["pingpong"] += 1
                last_switch_t = t
                m["ip_changes"] += 1
                if cfg["mip"]:
                    blocked_until = max(blocked_until, t + L2_SWITCH_S + MIP_REG_S)
                else:
                    blocked_until = max(blocked_until, t + L2_SWITCH_S)
                    lose_session(t + L2_SWITCH_S)
        rss = ps[t] if net == "PS" else il[t]
        in_service = rss >= RSS_MIN
        if net == "PS":
            m["time_on_ps_s"] += 1

        # ---- coverage gaps
        if not in_service:
            outage_run += 1
            m["coverage_gap_s"] += 1
        else:
            if outage_run > 0:
                new_ip = outage_run > PDP_LOSS_S
                if new_ip:
                    m["ip_changes"] += 1
                if cfg["mip"]:
                    if outage_run > APP_TIMEOUT_S:
                        lose_session(t)
                    elif new_ip:                     # re-register new CoA
                        blocked_until = max(blocked_until, t + MIP_REG_S)
                elif new_ip or outage_run > APP_TIMEOUT_S:
                    lose_session(t)
            outage_run = 0
        usable[t] = 0.0 if not in_service else float(np.clip(t + 1 - blocked_until, 0, 1))
    m["interruption_s"] = float(n - usable.sum())
    m["time_on_ps_pct"] = 100.0 * m.pop("time_on_ps_s") / n
    m["usable_pct"] = 100.0 * usable.mean()
    return m, usable


def main(runs=400, seed=7):
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(seed)
    xs = trajectory()
    rows = []
    example = None
    for r in range(runs):
        ps = best(rss_matrix(xs, PS_TOWERS, rng))
        il = best(rss_matrix(xs, IL_TOWERS, rng))
        for name, cfg in STRATEGIES.items():
            m, usable = run_strategy(ps, il, cfg)
            rows.append({"run": r, "strategy": name, **m})
        if r == 0:
            example = (ps, il)

    # ---- aggregate
    keys = ["session_breaks", "interruption_s", "network_switches", "ip_changes",
            "pingpong", "coverage_gap_s", "time_on_ps_pct", "usable_pct"]
    agg = {}
    for name in STRATEGIES:
        sub = [x for x in rows if x["strategy"] == name]
        agg[name] = {k: {"mean": round(float(np.mean([s[k] for s in sub])), 2),
                         "p90": round(float(np.percentile([s[k] for s in sub], 90)), 2)}
                     for k in keys}

    # ---- hysteresis sweep (dual-SIM, no MIP vs MIP)
    sweep = []
    rng2 = np.random.default_rng(seed + 1)
    traces = [(best(rss_matrix(xs, PS_TOWERS, rng2)), best(rss_matrix(xs, IL_TOWERS, rng2)))
              for _ in range(100)]
    for h in [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]:
        for mip in (False, True):
            ms = [run_strategy(p, i, dict(dual=True, hyst=h, mip=mip))[0] for p, i in traces]
            sweep.append({"hyst_db": h, "mobile_ip": mip,
                          "switches": float(np.mean([x["network_switches"] for x in ms])),
                          "pingpong": float(np.mean([x["pingpong"] for x in ms])),
                          "breaks": float(np.mean([x["session_breaks"] for x in ms])),
                          "interruption_s": float(np.mean([x["interruption_s"] for x in ms])),
                          "time_on_ps_pct": float(np.mean([x["time_on_ps_pct"] for x in ms]))})

    meta = {"runs": runs, "trip_seconds": int(len(xs)), "route_km": ROUTE_KM,
            "ps_towers": len(PS_TOWERS), "il_towers": len(IL_TOWERS),
            "restricted_km": RESTRICTED, "checkpoint": [CHECKPOINT_KM, CHECKPOINT_WAIT_S],
            "params": {"fc_mhz": FC_MHZ, "h_bs": H_BS, "h_ms": H_MS, "ptx_dbm": P_TX_DBM,
                       "sigma_db": SIGMA_DB, "dcorr_m": DCORR_M, "rss_min": RSS_MIN,
                       "l2_switch_s": L2_SWITCH_S, "mip_reg_s": MIP_REG_S,
                       "app_reconnect_s": APP_RECONNECT_S, "pdp_loss_s": PDP_LOSS_S,
                       "app_timeout_s": APP_TIMEOUT_S}}
    with open(os.path.join(OUT, "sim_summary.json"), "w") as f:
        json.dump({"meta": meta, "aggregate": agg, "hysteresis_sweep": sweep}, f, indent=2)
    with open(os.path.join(OUT, "sim_runs.csv"), "w") as f:
        f.write(",".join(rows[0].keys()) + "\n")
        for x in rows:
            f.write(",".join(str(v) for v in x.values()) + "\n")
    np.savez(os.path.join(OUT, "example_trace.npz"), xs=xs, ps=example[0], il=example[1])
    print(json.dumps(agg, indent=1))
    return xs, example, agg, sweep


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 400)
