"""theory_check.py - checks the analysis of Section VI on the stored time series (extra_results.pkl):
  * delta+ (Prop. 1) between anchor and target score distributions, plain / normalized / geometric
  * coverage conditional on how hard the target's case is (terciles of its fit clue)   (Prop. 2)
"""
import pickle, numpy as np
from real_data import ks_onesided

def segments(sc, T):
    h = T // 2
    return {'S1': [(0, T)], 'S2': [(0, h), (h + 30, T)], 'S3': [(h, T)]}[sc]

if __name__ == '__main__':
    d = pickle.load(open('extra_results.pkl', 'rb'))
    out = {'ks': {}, 'cond': {}}
    for sc, runs in d['series'].items():
        for (a, b) in segments(sc, runs[0]['T']):
            A = {v: [] for v in 'UNG'}; Tg = {v: [] for v in 'UNG'}
            cov = {m: [] for m in ['U', 'N', 'G', 'SURVEY', 'KF']}; clue = []
            for r in runs:
                s = np.array(r['anc_s'][a:b]); ph = np.array(r['anc_phi'][a:b])
                e = r['err_z'][a:b]; tp = r['tgt_phi'][a:b]
                A['U'].append(s.ravel()); Tg['U'].append(e)
                A['N'].append((s / (ph[..., 0] + 1)).ravel()); Tg['N'].append(e / (tp[:, 0] + 1))
                A['G'].append((s / ph[..., 2]).ravel()); Tg['G'].append(e / tp[:, 2])
                for m in cov:
                    cov[m].append(r['inside'][m][a:b])
                clue.append(tp[:, 0])
            key = (sc, a)
            out['ks'][key] = {v: ks_onesided(np.concatenate(A[v]), np.concatenate(Tg[v])) for v in 'UNG'}
            out['ks'][key]['cov'] = {m: np.concatenate(c).mean() for m, c in cov.items()}
            cl = np.concatenate(clue); q = np.quantile(cl, [1 / 3, 2 / 3]); bins = np.digitize(cl, q)
            out['cond'][key] = {m: [np.concatenate(c)[bins == i].mean() for i in range(3)] for m, c in cov.items()}
    pickle.dump(out, open('theory_check.pkl', 'wb'))
    for k in out['ks']:
        ks = out['ks'][k]
        print(k, 'delta+ U %.3f N %.3f G %.3f' % (ks['U'][0], ks['N'][0], ks['G'][0]),
              '| cov', {m: round(100 * v, 1) for m, v in ks['cov'].items()})
        print('   conditional (easy, mid, hard):', {m: [round(100 * x, 1) for x in v] for m, v in out['cond'][k].items()})
