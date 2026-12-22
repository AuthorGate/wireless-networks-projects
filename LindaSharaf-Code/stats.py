"""
stats.py - 95% confidence intervals and paired significance tests from the saved runs.
    python stats.py      -> stats.md, stats_table.tex
Each setup has 50 runs with seeds 0-49; the methods share the same seed (same noise, same path),
so comparisons are PAIRED: Wilcoxon signed-rank test on the per-run coverage.
"""
import pickle, numpy as np
from scipy import stats

R = {'tra3': pickle.load(open('results.pkl', 'rb')), 'tra2': pickle.load(open('results_path2.pkl', 'rb'))}
SCEN = {'S1': 'Normal room', 'S2': 'Walls appear', 'S3': 'Signals worsen', 'S4': 'Anchor breaks'}
NAMES = {'KF': 'Kalman ellipse', 'SURVEY': 'One-time survey', 'INTERM': 'Oracle, 10% truth', 'ORACLE': 'Oracle', 'N': 'Ours'}

def runs(path, sc, pr=4):
    D = R[path]
    keys = sorted(k for k in D if k[0] == sc and (len(k) < 3 or k[1] == pr))
    return [D[k] for k in keys]

def cov(rs, m, sc):
    part = 2 if sc == 'S1' else 1
    return 100 * np.array([r[m]['cov'][part] for r in rs])

def ci95(x):
    m, s = x.mean(), x.std(ddof=1)
    h = stats.t.ppf(0.975, len(x) - 1) * s / np.sqrt(len(x))
    return m, h

md, tex = ['# 95% confidence intervals (coverage %, promised 90%)\n'], []
for path in ['tra3', 'tra2']:
    md.append(f'\n## Path {path}\n')
    md.append('| Method | ' + ' | '.join(SCEN.values()) + ' |')
    md.append('|---|' + '---|' * 4)
    for m in NAMES:
        cells = []
        for sc in SCEN:
            rs = runs(path, sc)
            if not rs or m not in rs[0]:
                cells.append('-'); continue
            mu, h = ci95(cov(rs, m, sc))
            cells.append(f'{mu:.1f} ± {h:.1f}')
        md.append(f'| {NAMES[m]} | ' + ' | '.join(cells) + ' |')
    md.append('\nPaired Wilcoxon signed-rank tests, ours vs each baseline (two-sided):\n')
    for sc in ['S2', 'S3']:
        rs = runs(path, sc)
        o = cov(rs, 'N', sc)
        for m in ['KF', 'SURVEY', 'INTERM']:
            if m not in rs[0]:
                continue
            b = cov(rs, m, sc)
            p = stats.wilcoxon(o, b).pvalue
            md.append(f'- {SCEN[sc]}: ours {o.mean():.1f}% vs {NAMES[m]} {b.mean():.1f}%, '
                      f'ours higher in {int((o > b).sum())}/{len(o)} runs, p = {p:.1e}')
open('stats.md', 'w').write('\n'.join(md) + '\n')

# compact LaTeX table for the paper: main path, mean ± CI half-width
tex.append('\\begin{tabular}{lcccc}\\toprule')
tex.append('Method & ' + ' & '.join(SCEN.values()) + ' \\\\ \\midrule')
for m in NAMES:
    cells = []
    for sc in SCEN:
        rs = runs('tra3', sc)
        mu, h = ci95(cov(rs, m, sc))
        cells.append(f'{mu:.1f}\\,$\\pm$\\,{h:.1f}')
    name = '\\textbf{Ours}' if m == 'N' else NAMES[m]
    tex.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
tex.append('\\bottomrule\\end{tabular}')
open('stats_table.tex', 'w').write('\n'.join(tex) + '\n')
print(open('stats.md').read())
