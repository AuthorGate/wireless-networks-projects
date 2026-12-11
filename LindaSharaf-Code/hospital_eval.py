"""
hospital_eval.py - runs the method on the Sionna RT ray-traced hospital ward (hospital_rss.npz,
produced by hospital_sionna.ipynb in Google Colab).

    python hospital_eval.py hospital_rss.npz        -> hospital_results.md, hospital_tables.tex,
                                                     fig_hospital_rolling.png, hospital_results.pkl
The received power between every anchor pair and from every anchor to every 1 m grid point
(tag height 1.2 m) comes from ray tracing (line of sight, reflections, transmission through
walls, ITU-R P.2040 materials). On top of this deterministic large-scale power we add the
same 4 dB random fluctuation per reading as in the main experiments (people, small-scale
fading), and readings weaker than the receiver sensitivity (-100 dBm) are clipped.
The localizer still uses the nominal log-distance model: it knows nothing about the walls.

Scenarios (same 660-step path, 50 seeds each):
  H1  ward in use, doors open (scene B) for the whole run
  H2  doors and corridor fire doors close at t = T/2 (scene B -> scene C)
  H3  ward in use (B); anchor 5's receiver fails (+12 dB) at t = T/2
"""
import sys, pickle, numpy as np
import method
from method import simulate, METHODS
from sim import P0_NOM

SENS = -100.0          # receiver sensitivity (dBm)
SIGMA = 4.0            # random fluctuation per reading (dB)

class RayTracedWorld:
    """Same interface as sim.RadioWorld, but the large-scale power comes from Sionna RT."""
    data = None        # filled in by load()

    def __init__(self, anchors, rng=None, **kw):
        self.anchors, self.rng = anchors, rng if rng is not None else np.random.default_rng()
        self.scene, self.faulty, self.walls, self.n = 'B', {}, [], None
        assert np.allclose(anchors, self.data['anchors']), 'anchor layout differs from the ray-traced one'

    @classmethod
    def load(cls, path):
        z = np.load(path, allow_pickle=True)
        K = len(z['anchors'])
        g = z['grid']; xs = np.unique(g[:, 0]); ys = np.unique(g[:, 1])
        d = {'anchors': z['anchors'], 'xs': xs, 'ys': ys, 'K': K}
        for s in [x for x in 'ABC' if 'rss_' + x in z]:
            r = np.array(z['rss_' + s], float)
            r[~np.isfinite(r)] = SENS - 20
            aa = r[:, :K].T                                   # [rx anchor j, tx anchor k]
            aa = 0.5 * (aa + aa.T)                            # reciprocity: average both directions
            np.fill_diagonal(aa, np.nan)
            d['aa_' + s] = aa
            d['grid_' + s] = r[:, K:].reshape(K, len(ys), len(xs))   # [anchor, iy, ix]
        d['info'] = str(z['info']) if 'info' in z else ''
        cls.data = d
        return d

    def _mean_target(self, x):
        D = self.data; G = D['grid_' + self.scene]; xs, ys = D['xs'], D['ys']
        fx = np.clip(np.interp(x[0], xs, np.arange(len(xs))), 0, len(xs) - 1.000001)
        fy = np.clip(np.interp(x[1], ys, np.arange(len(ys))), 0, len(ys) - 1.000001)
        i, j = int(fx), int(fy); a, b = fx - i, fy - j
        return ((1 - a) * (1 - b) * G[:, j, i] + a * (1 - b) * G[:, j, i + 1]
                + (1 - a) * b * G[:, j + 1, i] + a * b * G[:, j + 1, i + 1])

    def _finish(self, p, rx_idx):
        p = p + self.rng.normal(0, SIGMA, p.shape)
        for k, bias in self.faulty.items():
            p[rx_idx == k] += bias
        return np.maximum(p, SENS)

    def target_rssi(self, x):
        K = self.data['K']
        return self._finish(self._mean_target(np.asarray(x, float)), np.arange(K))

    def anchor_rssi(self):
        K = self.data['K']
        M = self.data['aa_' + self.scene].copy()
        J = np.repeat(np.arange(K)[:, None], K, 1)
        M = self._finish(np.nan_to_num(M, nan=0.0), J)
        np.fill_diagonal(M, np.nan)
        return M

def events(world, scenario, t, T):
    if scenario == 'H2' and t == T // 2:
        world.scene = 'C'
    if scenario == 'H3' and t == T // 2:
        world.faulty = {5: 12.0}

SCEN = {'H1': 'Ward in use (doors open)', 'H2': 'Doors and fire doors close', 'H3': 'Anchor 5 fails'}
NAMES = {'KF': 'Kalman ellipse', 'AKF': 'Adaptive Kalman (IAE)', 'SURVEY': 'One-time survey', 'INTERM': 'Oracle, 10% truth',
         'ORACLE': 'Oracle (true feedback)', 'N': 'Ours', 'U': 'Ours-U (plain)', 'G': 'Ours-G (geometry)'}

def main(path, seeds=50):
    from scipy import stats
    RayTracedWorld.load(path)
    method.RadioWorld = RayTracedWorld           # swap the radio world, keep everything else identical
    method.scenario_events = events
    orig = method.summarize
    method.summarize = lambda res, scenario, **kw: orig(res, 'S4' if scenario == 'H3' else scenario, **kw)
    R, series = {}, {}
    for sc in SCEN:
        for s in range(seeds):
            R[(sc, s)] = simulate(sc, seed=s)
        series[sc] = [simulate(sc, seed=s, keep_series=True) for s in range(min(seeds, 20))]
        print('done', sc, flush=True)
    pickle.dump(R, open('hospital_results.pkl', 'wb'))

    def cov(sc, m, part):
        return 100 * np.array([R[(sc, s)][m]['cov'][part] for s in range(seeds)])
    def rad(sc, m, part):
        return np.array([R[(sc, s)][m]['rad'][part] for s in range(seeds)])
    def ci(x):
        return x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    PART = {'H1': 2, 'H2': 1, 'H3': 1}
    md = ['# Ray-traced hospital ward (Sionna RT) - coverage % (mean ± 95% CI) / mean radius m, promised 90%',
          'H1 = whole run; H2, H3 = after the change.\n',
          '| Method | ' + ' | '.join(SCEN.values()) + ' |', '|---|---|---|---|']
    tex = ['\\begin{tabular}{lccc}\\toprule', 'Method & ' + ' & '.join(SCEN.values()) + ' \\\\ \\midrule']
    for m in ['KF', 'AKF', 'SURVEY', 'INTERM', 'ORACLE', 'N', 'U', 'G']:
        cells, tcells = [], []
        for sc in SCEN:
            mu, h = ci(cov(sc, m, PART[sc])); r = rad(sc, m, PART[sc]).mean()
            cells.append(f'{mu:.1f} ± {h:.1f} / {r:.1f}'); tcells.append(f'{mu:.1f}\\,/\\,{r:.1f}')
        md.append(f'| {NAMES[m]} | ' + ' | '.join(cells) + ' |')
        tex.append(f'{NAMES[m]} & ' + ' & '.join(tcells) + ' \\\\')
    tex.append('\\bottomrule\\end{tabular}')
    e1 = np.array([R[('H1', s)]['mean_err_z'] for s in range(seeds)]).mean(0)
    e2 = np.array([R[('H2', s)]['mean_err_z'] for s in range(seeds)]).mean(0)
    md.append(f'\nMean snapshot error: H1 {e1[0]:.1f} m / {e1[1]:.1f} m (halves); H2 {e2[0]:.1f} m before, {e2[1]:.1f} m after.')
    for sc in ['H1', 'H2']:
        o = cov(sc, 'N', PART[sc])
        for m in ['KF', 'AKF', 'SURVEY']:
            b = cov(sc, m, PART[sc])
            p = stats.wilcoxon(o, b).pvalue if np.any(o != b) else 1.0
            md.append(f'- {SCEN[sc]}: ours {o.mean():.1f}% vs {NAMES[m]} {b.mean():.1f}% (paired Wilcoxon p = {p:.1e})')
    fa = sum(R[(sc, s)]['false_alarm'] for sc in SCEN for s in range(seeds))
    det = [R[('H3', s)]['detect_delay'] for s in range(seeds)]
    wrong = sum(R[('H3', s)]['wrong_anchor_flagged'] for s in range(seeds))
    md.append(f'- Detector: anchor 5 detected in {sum(d is not None for d in det)}/{seeds} runs, '
              f'median delay {np.median([d for d in det if d is not None]) if any(d is not None for d in det) else "-"} s; '
              f'runs with a false alarm: {fa}/{3 * seeds}; runs where a healthy anchor was flagged in H3: {wrong}/{seeds}')
    open('hospital_results.md', 'w').write('\n'.join(md) + '\n')
    open('hospital_tables.tex', 'w').write('\n'.join(tex) + '\n')
    print('\n'.join(md))

    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    col = {'KF': '#2ca02c', 'SURVEY': '#ff7f0e', 'ORACLE': 'k', 'N': '#1f63b8'}
    for ax, sc in zip(axs, ['H1', 'H2']):
        for m, c in col.items():
            roll = np.mean([np.convolve(r['inside'][m].astype(float), np.ones(30) / 30, mode='valid') for r in series[sc]], 0)
            ax.plot(100 * roll, color=c, ls='--' if m == 'ORACLE' else '-', lw=1.6 if m == 'N' else 1.2,
                    label={'KF': 'Kalman ellipse', 'SURVEY': 'One-time survey', 'ORACLE': 'Oracle (knows truth)', 'N': 'Ours'}[m])
        ax.axhline(90, color='gray', ls=':', lw=1)
        if sc == 'H2':
            ax.axvline(series[sc][0]['T'] // 2 - 15, color='gray', ls=':', lw=1)
            ax.text(series[sc][0]['T'] // 2 - 10, 5, 'doors close', fontsize=8, color='gray')
        ax.set_title(SCEN[sc]); ax.set_xlabel('time (s)'); ax.set_ylim(0, 102)
    axs[0].set_ylabel('rolling coverage (%)'); axs[1].legend(loc='lower left', fontsize=8)
    fig.tight_layout(); fig.savefig('fig_hospital_rolling.png', dpi=200)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'hospital_rss.npz')
