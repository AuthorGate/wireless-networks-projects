"""hospital_figs.py - figures of the ray-traced ward for the paper (neutral) and the slides (palette).
    python hospital_figs.py hospital_rss.npz"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
sys.path.insert(0, '.')
import hospital_sionna as hs            # geometry (same file that ran in Colab)

INK, WINE, APR, RUST, MUTE, BG, BURG = '#3A1520', '#9E2A3F', '#F2A65A', '#C8553D', '#8A6670', '#FBF4EC', '#5E1B2D'
SIG = LinearSegmentedColormap.from_list('sig', ['#2a0d16', BURG, WINE, RUST, APR, '#FFE9C7'])

def floorplan(ax, palette):
    col = ({'concrete': INK, 'brick': MUTE, 'wood': APR, 'metal': WINE} if palette else
           {'concrete': 'k', 'brick': '#8c5a3c', 'wood': '#d9a441', 'metal': '#1f63b8'})
    lab = {'concrete': 'outer wall (concrete)', 'brick': 'room wall (brick)', 'wood': 'door (closed in C)', 'metal': 'fire door (closed in C)'}
    for m, quads in hs.build('C').items():
        for q in quads:
            if q[0][2] == q[2][2]:
                continue
            ax.plot([q[0][0], q[1][0]], [q[0][1], q[1][1]], color=col[m], lw=3.2 if m in ('metal', 'wood') else 1.8, solid_capstyle='butt')
    ax.scatter(hs.ANCHORS[:, 0], hs.ANCHORS[:, 1], marker='^', s=60, color=RUST if palette else '#c2410c', zorder=3, label='anchor (ceiling, 2.5 m)')
    for m, c in col.items():
        ax.plot([], [], color=c, lw=3, label=lab[m])
    ax.text(25, 25, 'corridor', ha='center', va='center', fontsize=9, color=MUTE if palette else 'gray')
    ax.text(9.4, 16.5, 'patient\nroom', ha='center', va='center', fontsize=7, color=MUTE if palette else 'gray')
    ax.set_xlim(-1, 51); ax.set_ylim(-1, 51); ax.set_aspect('equal'); ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)')

def grid_map(z, scene, anchor):
    g = z['grid']; n = len(np.unique(g[:, 0]))
    m = np.array(z['rss_' + scene][anchor, 16:], float).reshape(n, n)
    m[~np.isfinite(m)] = -130
    return m

def main(path):
    z = np.load(path)
    step = float(z['grid_step']); A = 5
    # ---------- paper figure: floor plan + two maps in one row
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.6), gridspec_kw={'width_ratios': [1, 1, 1]})
    floorplan(axs[0], False); axs[0].legend(fontsize=6, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
    axs[0].set_title('(a) ward layout', fontsize=10)
    for ax, sc, t in [(axs[1], 'B', '(b) doors open'), (axs[2], 'C', '(c) doors + fire doors closed')]:
        im = ax.imshow(np.clip(grid_map(z, sc, A), -100, -35), origin='lower', extent=[0, 50, 0, 50], cmap='viridis', vmin=-100, vmax=-35)
        ax.scatter(*hs.ANCHORS[A], marker='^', s=50, color='red'); ax.set_title(t, fontsize=10); ax.set_xlabel('x (m)')
    fig.colorbar(im, ax=axs[1:], label='RSS of anchor 6 (dBm)', shrink=0.85)
    fig.savefig('fig_hospital.png', dpi=250, bbox_inches='tight'); plt.close(fig)
    # ---------- slide figures (palette)
    plt.rcParams.update({'axes.edgecolor': INK, 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'text.color': INK,
                         'axes.facecolor': BG, 'figure.facecolor': BG, 'font.size': 11})
    fig, ax = plt.subplots(figsize=(5.6, 8.0))
    floorplan(ax, True); ax.legend(fontsize=9, loc='upper center', bbox_to_anchor=(0.5, -0.09), ncol=1, frameon=False)
    ax.set_title('The ward (50 m × 50 m)', fontsize=13, fontweight='bold')
    fig.savefig('slide_floorplan.png', dpi=200, bbox_inches='tight'); plt.close(fig)
    fig, axs = plt.subplots(2, 1, figsize=(5.8, 8.4), constrained_layout=True)
    for ax, sc, t in [(axs[0], 'B', 'Doors open'), (axs[1], 'C', 'Doors + fire doors closed')]:
        im = ax.imshow(np.clip(grid_map(z, sc, A), -100, -35), origin='lower', extent=[0, 50, 0, 50], cmap=SIG, vmin=-100, vmax=-35)
        ax.scatter(*hs.ANCHORS[A], marker='^', s=70, color='white', edgecolor=INK); ax.set_title(t, fontsize=13, fontweight='bold')
        ax.set_xticks([0, 25, 50]); ax.set_yticks([0, 25, 50])
    fig.colorbar(im, ax=axs, label='signal of one anchor (dBm)', shrink=0.8)
    fig.savefig('slide_signal_maps.png', dpi=200); plt.close(fig)
    print('figures written')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'hospital_rss.npz')
