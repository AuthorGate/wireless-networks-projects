"""slide_charts.py - presentation versions of the result charts (burgundy/apricot palette)."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from method import simulate
INK, WINE, APR, RUST, MUTE, BG = '#3A1520', '#9E2A3F', '#F2A65A', '#C8553D', '#8A6670', '#FBF4EC'
STYLE = {'axes.edgecolor': INK, 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'text.color': INK,
         'axes.facecolor': BG, 'figure.facecolor': BG, 'font.size': 12, 'axes.spines.top': False, 'axes.spines.right': False}
LINES = [('KF', 'Kalman ellipse', RUST, '-', 1.6), ('SURVEY', 'One-time survey', APR, '-', 2.2),
         ('ORACLE', 'Oracle (knows the truth)', MUTE, '--', 1.6), ('N', 'Ours (no truth)', WINE, '-', 3.0)]

def rolling_panel(ax, series, title, change=None, label='change'):
    for m, name, c, ls, lw in LINES:
        roll = np.mean([np.convolve(r['inside'][m].astype(float), np.ones(30) / 30, mode='valid') for r in series], 0)
        ax.plot(np.arange(len(roll)) + 30, 100 * roll, color=c, ls=ls, lw=lw, label=name)
    ax.axhline(90, color=INK, ls=':', lw=1); ax.text(5, 92, 'promised 90%', fontsize=9, color=INK)
    if change is not None:
        ax.axvline(change, color=INK, ls=':', lw=1); ax.text(change + 6, 8, label, fontsize=10, color=INK)
    ax.set_title(title, fontsize=13, fontweight='bold', color=INK); ax.set_xlabel('time (s)'); ax.set_ylim(0, 103)

if __name__ == '__main__':
    plt.rcParams.update(STYLE)
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
    for ax, sc, title, lab in [(axs[0], 'S2', 'Walls appear', 'walls appear'), (axs[1], 'S3', 'Signals slowly worsen', None)]:
        ser = [simulate(sc, seed=s, keep_series=True) for s in range(20)]
        rolling_panel(ax, ser, title, ser[0]['T'] // 2 if lab else None, lab or '')
    axs[0].set_ylabel('inside the circle (%, last 30 s)')
    axs[1].legend(loc='lower left', fontsize=10, framealpha=0.95)
    fig.tight_layout(); fig.savefig('slide_rolling.png', dpi=200)
    print('saved slide_rolling.png')
