"""Render report/slide figures from results/*.json|npz (static PNG)."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

R = os.path.join(os.path.dirname(__file__), "..", "results")
BLUE, ORANGE, GREY, LIGHT = "#257de0", "#f47230", "#9a9a9a", "#ececec"
INK, INK2 = "#191919", "#666666"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#cccccc",
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlecolor": INK,
    "axes.titlelocation": "left", "figure.dpi": 150})

summ = json.load(open(os.path.join(R, "sim_summary.json")))
meta, agg, sweep = summ["meta"], summ["aggregate"], summ["hysteresis_sweep"]

# 1 ---------------------------------------------------------- signal profile
tr = np.load(os.path.join(R, "example_trace.npz"))
xs, ps, il = tr["xs"], tr["ps"], tr["il"]
t = np.arange(len(xs)) / 60
fig, ax = plt.subplots(figsize=(11, 4.2))
for a, b in meta["restricted_km"]:
    idx = np.where((xs >= a) & (xs <= b))[0]
    ax.axvspan(t[idx[0]], t[idx[-1]], color=LIGHT, lw=0)
ax.text(t[np.where(xs >= 18)[0][0]] + 0.3, -126, "grey = zones without Palestinian towers", color=INK2, fontsize=9)
cp = np.where(np.isclose(xs, meta["checkpoint"][0], atol=0.01))[0]
if len(cp):
    ax.text(t[cp[len(cp)//2]], -64.5, "stopped at checkpoint (5 min)", color=INK2,
                fontsize=9, ha="center")
ax.plot(t, ps, color=BLUE, lw=1.6)
ax.plot(t, il, color=ORANGE, lw=1.6)
ax.axhline(meta["params"]["rss_min"], color=INK, lw=1, ls=(0, (4, 3)))
ax.text(t[-1], meta["params"]["rss_min"] - 4.5, "service threshold −102 dBm", ha="right", fontsize=9, color=INK)
ax.text(0.4, -127, "Palestinian network (3G)", color=BLUE, fontsize=10, fontweight="bold")
ax.text(0.4, -121, "Israeli network", color=ORANGE, fontsize=10, fontweight="bold")
ax.set_ylim(-130, -55); ax.set_xlim(0, t[-1])
ax.set_xlabel("trip time (minutes)"); ax.set_ylabel("best-server signal (dBm)")
ax.set_title("One simulated trip: signal from each network along a 40 km West Bank road")
fig.tight_layout(); fig.savefig(os.path.join(R, "fig_signal.png")); plt.close(fig)

# 2 ---------------------------------------------------------- strategy bars
names = list(agg.keys())
labels = [n.replace(" ", "  ", 1) for n in names]
cols = [BLUE if n.startswith("E") else GREY for n in names]
fig, axs = plt.subplots(1, 2, figsize=(11, 4.0), sharey=True)
for ax, key, title, fmt in [
        (axs[0], "session_breaks", "Calls / sessions dropped per trip", "{:.0f}"),
        (axs[1], "interruption_s", "Seconds of interruption per trip", "{:.0f} s")]:
    vals = [agg[n][key]["mean"] for n in names]
    y = np.arange(len(names))[::-1]
    ax.barh(y, vals, color=cols, height=0.62)
    for yi, v in zip(y, vals):
        ax.text(v + max(vals) * 0.015, yi, fmt.format(v), va="center", fontsize=10, color=INK)
    ax.set_title(title, fontsize=12); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(vals) * 1.18)
axs[0].set_yticks(np.arange(len(names))[::-1]); axs[0].set_yticklabels(labels, color=INK)
fig.suptitle(f"Mean of {meta['runs']} simulated trips (45 min each, incl. checkpoint wait)",
             x=0.01, ha="left", fontsize=10, color=INK2, y=0.035)
fig.tight_layout(rect=(0, 0.07, 1, 1)); fig.savefig(os.path.join(R, "fig_strategies.png")); plt.close(fig)

# 3 ---------------------------------------------------------- hysteresis
h = sorted({s["hyst_db"] for s in sweep})
get = lambda mip, k: [next(s[k] for s in sweep if s["hyst_db"] == x and s["mobile_ip"] == mip) for x in h]
fig, axs = plt.subplots(1, 3, figsize=(12, 3.8))
axs[0].plot(h, get(False, "switches"), color=BLUE, lw=2, marker="o", ms=6)
axs[0].set_title("Network switches per trip", fontsize=12)
axs[1].plot(h, get(False, "time_on_ps_pct"), color=BLUE, lw=2, marker="o", ms=6)
axs[1].set_title("% of trip on Palestinian network", fontsize=12)
axs[2].plot(h, get(False, "interruption_s"), color=GREY, lw=2, marker="o", ms=6)
axs[2].plot(h, get(True, "interruption_s"), color=BLUE, lw=2, marker="o", ms=6)
axs[2].text(h[1], get(False, "interruption_s")[1] + 12, "without Mobile IP", color=INK2, fontsize=9)
axs[2].text(h[1], get(True, "interruption_s")[1] + 12, "with Mobile IP", color=BLUE, fontsize=9, fontweight="bold")
axs[2].set_title("Seconds of interruption per trip", fontsize=12)
for ax in axs:
    ax.set_xlabel("hysteresis margin (dB)"); ax.set_xticks(h)
    ax.set_ylim(bottom=0)
fig.tight_layout(); fig.savefig(os.path.join(R, "fig_hysteresis.png")); plt.close(fig)

# 4 ---------------------------------------------------------- live demo
d = json.load(open(os.path.join(R, "demo_results.json")))
fig, axs = plt.subplots(2, 1, figsize=(11, 4.4), sharex=True)
for ax, key, title, c in [(axs[0], "baseline", "Without Mobile IP — every new IP kills the call", GREY),
                          (axs[1], "mobile_ip", "With Mobile IP — same call keeps going", BLUE)]:
    dur = 34
    good = np.ones(int(dur * 10))
    for o in d[key]["outages"]:
        a, b = int(o["at_s"] * 10), int((o["at_s"] + o["length_s"]) * 10)
        good[a:b] = 0
    tt = np.arange(len(good)) / 10
    ax.fill_between(tt, 0, good, step="post", color=c, lw=0)
    for ev in d["journey"][1:]:
        ax.axvline(ev[0], color=INK, lw=0.8, ls=(0, (3, 3)))
    ax.set_yticks([]); ax.set_ylim(0, 1.25); ax.grid(False)
    s = d[key]["summary"]
    ax.set_title(title + f"   ({s['delivery_ratio']*100:.0f}% of packets delivered, {s['total_outage_s']:.1f} s silent)", fontsize=11)
for ev, lab in zip(d["journey"][1:], ["to Israeli net", "to Palestinian", "3 s coverage hole", "to Wi-Fi"]):
    axs[0].text(ev[0] + 0.2, 1.13, lab, fontsize=8, color=INK2)
axs[1].set_xlabel("seconds (live emulation, 50 voice packets/s)")
fig.tight_layout(); fig.savefig(os.path.join(R, "fig_demo.png")); plt.close(fig)
print("figures written")
