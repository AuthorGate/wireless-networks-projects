"""extra_figs.py - figures and LaTeX tables for the extended paper (from extra_results.pkl,
theory_check.pkl and real_results.pkl)."""
import pickle, numpy as np
from scipy import stats
import scipy.io as sio
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False})
COL = {'KF': '#2ca02c', 'AKF': '#8c564b', 'SURVEY': '#ff7f0e', 'MODEL': '#2ca02c', 'FROZEN': '#ff7f0e',
       'U': '#9ecae1', 'N': '#1f63b8', 'G': '#7f7f7f', 'ORACLE': 'k'}


def ci(x):
    x = np.asarray(x, float)
    return x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def part(sc):
    return 2 if sc == 'S1' else 1


def sim_tables(d):
    R = d['R']
    def cell(kind, val, sc, m='N'):
        rows = [v for k, v in R.items() if k[0] == kind and k[1] == val and k[2] == sc]
        mu, h = ci([100 * r[m]['cov'][part(sc)] for r in rows]); r = np.mean([r[m]['rad'][part(sc)] for r in rows])
        return f'{mu:.1f}\\,/\\,{r:.1f}'
    # main table with the adaptive KF row
    lines = ['\\begin{tabular}{lcccc}\\toprule',
             'Method & S1 & S2 & S3 & S4 \\\\ \\midrule']
    for m, name in [('KF', 'Kalman ellipse (B1)'), ('AKF', 'Adaptive Kalman, IAE (B5)')]:
        cells = []
        for sc in ['S1', 'S2', 'S3', 'S4']:
            mu, h = ci([100 * R[('main', None, sc, s)][m]['cov'][part(sc)] for s in range(50)])
            r = np.mean([R[('main', None, sc, s)][m]['rad'][part(sc)] for s in range(50)])
            cells.append(f'{mu:.1f}$\\pm${h:.1f}\\,/\\,{r:.1f}')
        lines.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
    lines.append('\\bottomrule\\end{tabular}')
    open('tab_akf.tex', 'w').write('\n'.join(lines) + '\n')

    rows = ['\\begin{tabular}{llcc}\\toprule', 'Setting & Value & S1 (stationary) & S2 (walls appear) \\\\ \\midrule']
    base = {sc: cell('main', None, sc) for sc in ['S1', 'S2']}
    for kind, label, vals, default in [('W', 'Window $W$ (steps)', [5, 10, 30, 60], 15),
                                       ('c', 'Stabilizer $c$ (m)', [0.25, 0.5, 2.0, 4.0], 1.0),
                                       ('beacon', 'Beacon period $m$ (s)', [2, 5, 10], 1)]:
        allv = sorted(vals + [default])
        for i, v in enumerate(allv):
            cs = [base[sc] if v == default else cell(kind, v, sc) for sc in ['S1', 'S2']]
            vs = (f'{v:g}' + (' (default)' if v == default else ''))
            rows.append(f'{label if i == 0 else ""} & {vs} & ' + ' & '.join(cs) + ' \\\\')
        rows.append('\\midrule')
    for v in [0.05, 0.2]:
        cs = [cell('alpha', v, sc) for sc in ['S1', 'S2']]
        rows.append(f'{"Level $\\alpha$ (target)" if v == 0.05 else ""} & {v:g} ({100 * (1 - v):.0f}\\%) & ' + ' & '.join(cs) + ' \\\\')
    rows.append('\\bottomrule\\end{tabular}')
    open('tab_sensitivity.tex', 'w').write('\n'.join(rows) + '\n')

    # undetected small faults
    f = ['\\begin{tabular}{lccc}\\toprule', 'Fault size & 3\\,dB & 6\\,dB & 9\\,dB \\\\ \\midrule']
    f.append('Coverage after fault (\\%) & ' + ' & '.join(cell('fault', v, 'S4').split('\\,/')[0] for v in [3.0, 6.0, 9.0]) + ' \\\\')
    dd = []
    for v in [3.0, 6.0, 9.0]:
        rr = [r for k, r in R.items() if k[0] == 'fault' and k[1] == v]
        det = [r['detect_delay'] for r in rr if r['detect_delay'] is not None]
        dd.append(f'{len(det)}/{len(rr)}' + (f' ({np.median(det):.0f}\\,s)' if det else ''))
    f.append('Detected (median delay) & ' + ' & '.join(dd) + ' \\\\ \\bottomrule\\end{tabular}')
    open('tab_faultsize.tex', 'w').write('\n'.join(f) + '\n')


def detector_table(d):
    D = d['D']
    rows = ['\\begin{tabular}{cccccc}\\toprule',
            '$\\theta$ (dB) & $L$ (steps) & False alarms & \\multicolumn{3}{c}{Detected / median delay (s)} \\\\',
            '& & S1--S3 & 6\\,dB fault & 9\\,dB fault & 12\\,dB fault \\\\ \\midrule']
    for thr in [4.0, 6.0, 8.0]:
        for pe in [3, 5, 10]:
            fa = np.mean([v['false_alarm'] for k, v in D.items() if k[0] == thr and k[1] == pe and k[3] != 'S4'])
            cells = []
            for f in [6.0, 9.0, 12.0]:
                vv = [v for k, v in D.items() if k[0] == thr and k[1] == pe and k[2] == f]
                dl = [v['delay'] for v in vv if v['delay'] is not None]
                cells.append(f'{100 * len(dl) / len(vv):.0f}\\%' + (f' / {np.median(dl):.0f}' if dl else ''))
            b = '\\textbf' if (thr, pe) == (6.0, 5) else ''
            rows.append(f'{b}{{{thr:g}}} & {b}{{{pe}}} & {100 * fa:.0f}\\% & ' + ' & '.join(cells) + ' \\\\')
    rows.append('\\bottomrule\\end{tabular}')
    open('tab_detector.tex', 'w').write('\n'.join(rows) + '\n')


def multitag_table(d):
    E = d['E']
    rows = ['\\begin{tabular}{lcccc}\\toprule', 'Score & S1 & S2 & S3 & S4 \\\\ \\midrule']
    for m, name in [('N', 'Normalized (ours)'), ('U', 'Plain (Ours-U)')]:
        cells = []
        for sc in ['S1', 'S2', 'S3', 'S4']:
            if sc == 'S1':
                x = np.concatenate([(v[m]['per_tag_before'] + v[m]['per_tag_after']) / 2 for k, v in E.items() if k[0] == sc])
            else:
                x = np.concatenate([v[m]['per_tag_after'] for k, v in E.items() if k[0] == sc])
            cells.append(f'{100 * x.mean():.1f} ({100 * np.percentile(x, 5):.1f})')
        rows.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
    rows.append('\\bottomrule\\end{tabular}')
    open('tab_multitag.tex', 'w').write('\n'.join(rows) + '\n')


def conditional_fig(t):
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.5), sharey=True)
    for ax, key, title in [(axs[0], ('S1', 0), 'S1: stationary'), (axs[1], ('S2', 360), 'S2: after walls appear')]:
        c = t['cond'][key]
        ms = [('KF', 'Kalman ellipse'), ('SURVEY', 'One-time survey'), ('U', 'Ours-U'), ('G', 'Ours-G'), ('N', 'Ours')]
        w = 0.16
        for i, (m, lab) in enumerate(ms):
            ax.bar(np.arange(3) + (i - 2) * w, 100 * np.array(c[m]), w, color=COL[m], label=lab)
        ax.axhline(90, color='gray', ls=':', lw=1)
        ax.set_xticks(range(3)); ax.set_xticklabels(['easy third', 'middle third', 'hard third'])
        ax.set_title(title, fontsize=9); ax.set_ylim(0, 102)
    axs[0].set_ylabel('coverage (%)')
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=5, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig('fig_conditional.png', dpi=220)


def real_figs(r, cir_folder):
    # Fig: office map + coverage vs number of anchors
    pos = sio.loadmat(f'{cir_folder}/deviceLocs.mat')['deviceLocs']
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.3), gridspec_kw={'width_ratios': [1, 1.35]})
    ax = axs[0]
    rng = np.random.default_rng(3); A = rng.choice(44, 16, replace=False)
    ax.scatter(pos[:, 0], pos[:, 1], s=14, c='#9a9a9a', label='target (unknown)')
    ax.scatter(pos[A, 0], pos[A, 1], s=30, marker='^', c='#1f63b8', label='anchor (one draw)')
    ax.set_aspect('equal'); ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)')
    ax.set_title('(a) 44-node office, 14 m $\\times$ 13 m', fontsize=9)
    ax = axs[1]
    Ks = [12, 16, 20]; ms = [('MODEL', 'Model-based 90% circle'), ('SURVEY', 'Ideal survey'), ('U', 'Ours-U'), ('N', 'Ours')]
    w = 0.2
    for i, (m, lab) in enumerate(ms):
        mu = [ci([100 * x[m][0] for x in r['R1'][K]]) for K in Ks]
        ax.bar(np.arange(3) + (i - 1.5) * w, [a for a, _ in mu], w, yerr=[h for _, h in mu], color=COL[m], label=lab,
               capsize=2, error_kw={'lw': 0.8})
    ax.axhline(90, color='gray', ls=':', lw=1)
    ax.set_xticks(range(3)); ax.set_xticklabels([f'{K} anchors' for K in Ks]); ax.set_ylim(0, 102)
    ax.set_ylabel('coverage of targets (%)'); ax.set_title('(b) coverage, 300 random anchor sets', fontsize=9)
    ax.legend(fontsize=6.5, loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=2, frameon=False)
    axs[0].legend(fontsize=6.5, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=1, frameon=False)
    fig.tight_layout(); fig.savefig('fig_real_office.png', dpi=220)

    # Fig: reciprocity evidence
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.5))
    R3 = r['R3']; ax = axs[0]
    bins = np.linspace(-0.4, 1, 29)
    ax.hist(R3['same_tx'], bins, density=True, color='#c7c7c7', label='links sharing a transmitter')
    ax.hist(R3['reciprocal'], bins, density=True, color='#1f63b8', alpha=0.85, label='two directions of one link')
    ax.set_xlabel('correlation of RSS over 26 min'); ax.set_ylabel('density')
    ax.set_title('(a) Mica2 network, people walking', fontsize=9); ax.legend(fontsize=6.5, loc='upper left')
    ax = axs[1]
    a = np.abs(r['R2det']['asym']); a = a[np.isfinite(a)]
    ax.hist(a, np.arange(0, 11.5, 0.5), density=True, color='#9ecae1')
    ax.axvline(6, color='#a03030', ls='--', lw=1); ax.text(6.2, ax.get_ylim()[1] * 0.8, 'threshold 6 dB', color='#a03030', fontsize=7)
    ax.set_xlabel('|median asymmetry| per node and sweep (dB)'); ax.set_ylabel('density')
    ax.set_title('(b) basement network, healthy nodes', fontsize=9)
    fig.tight_layout(); fig.savefig('fig_real_reciprocity.png', dpi=220)


def real_tables(r):
    rows = ['\\begin{tabular}{lccc}\\toprule', 'Method & 12 anchors & 16 anchors & 20 anchors \\\\ \\midrule']
    for m, name in [('MODEL', 'Model-based 90\\% circle'), ('SURVEY', 'Ideal survey$^\\dagger$'), ('G', 'Ours-G (geometry)'),
                    ('U', 'Ours-U (plain)'), ('N', 'Ours (normalized)')]:
        cells = []
        for K in [12, 16, 20]:
            mu, h = ci([100 * x[m][0] for x in r['R1'][K]]); rad = np.mean([x[m][1] for x in r['R1'][K]])
            cells.append(f'{mu:.1f}$\\pm${h:.1f}\\,/\\,{rad:.1f}')
        rows.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
    rows.append('\\midrule')
    for m, name in [('N', 'Ours, targets inside hull'), ('N', 'Ours, targets outside hull'),
                    ('U', 'Ours-U, targets outside hull'), ('SURVEY', 'Survey, targets outside hull')]:
        cells = []
        for K in [12, 16, 20]:
            ins = np.concatenate([x['hull'][m][0] for x in r['R1'][K]]); cov = np.concatenate([x['hull'][m][1] for x in r['R1'][K]])
            sel = ins if 'inside' in name else ~ins
            cells.append(f'{100 * cov[sel].mean():.1f}')
        rows.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
    err = [np.mean([x['err'] for x in r['R1'][K]]) for K in [12, 16, 20]]
    rows.append('\\midrule Mean target error (m) & ' + ' & '.join(f'{e:.2f}' for e in err) + ' \\\\')
    rows.append('\\bottomrule\\end{tabular}')
    open('tab_real_office.tex', 'w').write('\n'.join(rows) + '\n')

    o = r['R2']
    rows = ['\\begin{tabular}{lccc}\\toprule', 'Method & Empty room & Person walking & Radius (m) \\\\ \\midrule']
    for m, name in [('MODEL', 'Model-based 90\\% circle'), ('FROZEN', 'One-time calibration (empty room)'),
                    ('ORACLE', 'Oracle (true feedback)'), ('U', 'Ours-U (plain)'), ('N', 'Ours (normalized)')]:
        e = ci([100 * x['cov'][m][1] for x in o]); w = ci([100 * x['cov'][m][2] for x in o])
        rows.append(f'{name} & {e[0]:.1f}$\\pm${e[1]:.1f} & {w[0]:.1f}$\\pm${w[1]:.1f} & {np.mean([x["rad"][m] for x in o]):.2f} \\\\')
    rows.append('\\bottomrule\\end{tabular}')
    open('tab_real_basement.tex', 'w').write('\n'.join(rows) + '\n')


if __name__ == '__main__':
    import sys
    d = pickle.load(open('extra_results.pkl', 'rb'))
    sim_tables(d); detector_table(d); multitag_table(d)
    conditional_fig(pickle.load(open('theory_check.pkl', 'rb')))
    r = pickle.load(open('real_results.pkl', 'rb'))
    real_figs(r, sys.argv[1]); real_tables(r)
    print('ok')
