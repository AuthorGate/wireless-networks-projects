# Mobile IP for Palestinian Commuters — session continuity across fragmented networks

Course project: **Mobile IP & Mobility Management**.
Built from the two repositories under GitHub topic [`mobile-ip`](https://github.com/topics/mobile-ip):

| Source repository | What we took | What we changed |
|---|---|---|
| [Nuulz/android-ip-rotator-adb](https://github.com/Nuulz/android-ip-rotator-adb) (MIT) | ADB control of the phone, public-IP lookup through USB tethering, radio-log capture (`core/`, `menu.py`) | Turned the *IP rotator* into a **mobility monitor** (`core/mobility_monitor.py`, menu option 7) that records operator / RAT / Wi-Fi / IP changes and coverage gaps, and triggers Mobile IP re-registration. |
| [Amey-Thakur/MOBILE-COMMUNICATION-AND-COMPUTING-AND-MOBILE-APPLICATION-DEVELOPMENT-LAB](https://github.com/Amey-Thakur/MOBILE-COMMUNICATION-AND-COMPUTING-AND-MOBILE-APPLICATION-DEVELOPMENT-LAB) | Experiment 4 (handover mechanism): path loss + shadowing, threshold, hysteresis, counting handoffs and call drops | Ported to Python and extended to a two-operator West Bank road with restricted zones and a checkpoint, plus IP-layer effects (`sim/palestine_route_sim.py`). |

New code: `mip/` — a working, simplified **Mobile IPv4** (RFC 5944) Home Agent and Mobile Node with
co-located care-of addresses, HMAC-authenticated registration, replay protection, reverse tunnelling (RFC 3024)
and a **UDP tunnel so it works behind CGNAT** (idea of RFC 3519).

## Layout
```
mip/protocol.py        message formats, HMAC auth, UDP encapsulation
mip/home_agent.py      Home Agent: binding cache, tunnel, reverse tunnel
mip/mobile_node.py     Mobile Node: registration on every new care-of address
core/mobility_monitor.py  (modified rotator) logs handovers on a real phone, replay mode
demo_handover.py       live emulation: voice stream with vs without Mobile IP
sim/palestine_route_sim.py  Monte-Carlo route simulation (5 strategies, hysteresis sweep)
sim/make_figures.py    figures for report/slides
tests/test_mip.py      unit tests
results/               outputs (json, csv, png)
```

## Run
```
pip install -r requirements.txt numpy matplotlib
python tests/test_mip.py
python demo_handover.py                 # ~70 s, writes results/demo_results.json
python sim/palestine_route_sim.py 400   # ~10 s, writes results/sim_summary.json
python sim/make_figures.py
python -m core.mobility_monitor --replay results/sample_trace.csv
# on a real Android phone (USB debugging on):
python -m core.mobility_monitor --adb adb --out results/trace.csv
# home agent on a server in Palestine:
python -m mip.home_agent --bind 0.0.0.0 --home 10.70.0.2 --home-port 5000 --key <secret>
```

## Honesty notes
* The route scenario (tower positions, restricted zones) is **illustrative**, not a map of real towers.
* Timing constants marked `ASSUMED_*` (radio attach 0.5 s, app reconnect 3.1 s, one-way delay 35 ms) are assumptions, listed in `results/*.json`.
* `results/sample_trace.csv` is a hand-written example trace, not a measurement.
* The live phone mode of the monitor was not tested on a device in this project.
