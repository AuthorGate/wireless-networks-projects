"""
real_data.py - validation of the method on three public MEASURED data sets (extended paper, Section VII).

  R1  Utah 44-node office network  (Patwari et al. 2003; CRAWDAD utah/cir on IEEE DataPort)
      channel impulse responses between all 44 x 43 node pairs in a 14 x 13 m office, ~5 per link.
      -> spatial test: random subsets of nodes act as anchors, the rest as targets.
  R2  Utah basement RTI network (github.com/npatwari/rti, "basement")
      10 nodes, 8 channels, RSS between all pairs every ~0.63 s while a person walks a known path.
      -> temporal test: one node at a time is the hidden target, the other 9 are anchors.
      -> reciprocity detector: natural asymmetry, false alarms, injected receiver faults.
  R3  Michigan Mica2 network (CRAWDAD umich/rss on IEEE DataPort)
      14 nodes, RSS of all 182 directed links every 0.5 s for 30 min while students walk in and out.
      -> reciprocity assumption: do the two directions of a link change together?

    python real_data.py <utahcir dir> <rti dir> <umich rssdata dir>
Writes real_results.pkl and real_results.md.
"""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import scipy.io as sio
from method import cq, Detector

ALPHA = 0.1
CHI2_90 = 4.605


# ------------------------------------------------------------------ localizer with fitted parameters
def localize_np(rssi, anchors, P0, n, sigma, lo, hi, iters=25):
    """Same weighted Gauss-Newton localizer as sim.localize_batch, but with the radio model (P0, n, sigma)
    fitted to the deployment and positions bounded to the deployment box [lo, hi].
    rssi (B, m), anchors (B, m, 2). Returns positions (B, 2), fit clue (B,), geometric clue (B,)."""
    d_est = 10 ** ((P0 - rssi) / (10 * n))
    w = 1.0 / d_est
    x = (w[..., None] * anchors).sum(1) / w.sum(1, keepdims=True)
    for _ in range(iters):
        diff = x[:, None, :] - anchors
        dist = np.maximum(np.linalg.norm(diff, axis=2), 1e-3)
        J = diff / dist[..., None]
        JtW = J * w[..., None]
        H = np.einsum('bmi,bmj->bij', JtW, J) + 1e-6 * np.eye(2)
        g = np.einsum('bmi,bm->bi', JtW, dist - d_est)
        x = np.clip(x - np.linalg.solve(H, g[..., None])[..., 0], lo, hi)
    diff = x[:, None, :] - anchors
    dist = np.maximum(np.linalg.norm(diff, axis=2), 0.3)
    fit = np.sqrt((w * (dist - d_est) ** 2).sum(1) / w.sum(1))
    u = diff / dist[..., None]
    sd = dist * np.log(10) * sigma / (10 * n)
    F = np.einsum('bmi,bmj->bij', u / sd[..., None] ** 2, u) + 1e-9 * np.eye(2)
    C = np.linalg.inv(F)
    geo = np.sqrt(np.trace(C, axis1=1, axis2=2))
    crb90 = np.sqrt(CHI2_90 * np.linalg.eigvalsh(C)[:, -1])          # model-based 90% circle
    return x, fit, geo, crb90


def fit_model(P, D):
    """Least-squares fit of P = P0 - 10 n log10(d) over finite links; returns P0, n, sigma."""
    m = np.isfinite(P) & (D > 0)
    X = np.c_[np.ones(m.sum()), -10 * np.log10(D[m])]
    (P0, n), *_ = np.linalg.lstsq(X, P[m], rcond=None)
    return P0, n, np.std(P[m] - X @ [P0, n])


def ks_onesided(anchor_scores, target_scores):
    """delta = sup_t [F_anchor(t) - F_target(t)]^+  (Proposition 1: coverage >= 1 - alpha - delta)."""
    t = np.sort(np.r_[anchor_scores, target_scores])
    Fa = np.searchsorted(np.sort(anchor_scores), t, 'right') / len(anchor_scores)
    Ft = np.searchsorted(np.sort(target_scores), t, 'right') / len(target_scores)
    return max(0.0, (Fa - Ft).max()), np.abs(Fa - Ft).max()


# ------------------------------------------------------------------ R1: 44-node office
def r1_office(folder, draws=300, seed=0):
    S = sio.loadmat(f'{folder}/savedSig.mat')
    pos = sio.loadmat(f'{folder}/deviceLocs.mat')['deviceLocs'].astype(float)
    N = len(pos)
    meas = [[None] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            if i != j:
                h = S['savedSig'][i, j]
                if np.size(h):
                    meas[i][j] = 10 * np.log10((np.abs(h) ** 2).sum(1))   # wideband power gain (dB) per measurement
    D = np.linalg.norm(pos[:, None] - pos[None], axis=2)
    lo, hi = pos.min(0) - 1.0, pos.max(0) + 1.0
    rng = np.random.default_rng(seed)
    out = {}
    for K in [12, 16, 20]:
        rows = []
        for _ in range(draws):
            A = np.sort(rng.choice(N, K, replace=False)); Tg = np.setdiff1d(np.arange(N), A)
            # one snapshot: a random one of the ~5 measurements on every link
            snap = np.full((N, N), np.nan)
            for i in range(N):
                for j in range(N):
                    if meas[i][j] is not None and len(meas[i][j]):
                        snap[i, j] = rng.choice(meas[i][j])
            mean = np.array([[np.mean(meas[i][j]) if meas[i][j] is not None and len(meas[i][j]) else np.nan
                              for j in range(N)] for i in range(N)])
            P0, n, sig = fit_model(mean[np.ix_(A, A)], D[np.ix_(A, A)])       # anchors calibrate the model
            # anchor self-test (leave one anchor out); snap[tx, rx]
            others = np.array([[a for a in A if a != k] for k in A])
            r = snap[A[:, None], others]
            r = np.where(np.isfinite(r), r, np.nanmean(r))
            xa, fa, ga, _ = localize_np(r, pos[others], P0, n, sig, lo, hi)
            sa = np.linalg.norm(xa - pos[A], axis=1)
            # targets
            rt = snap[Tg[:, None], A[None, :]]
            rt = np.where(np.isfinite(rt), rt, np.nanmean(rt))
            xt, ft, gt, crb = localize_np(rt, np.broadcast_to(pos[A], (len(Tg), K, 2)), P0, n, sig, lo, hi)
            et = np.linalg.norm(xt - pos[Tg], axis=1)
            rad = {'U': np.full(len(Tg), cq(sa, 1 - ALPHA)),
                   'N': cq(sa / (fa + 1.0), 1 - ALPHA) * (ft + 1.0),
                   'G': cq(sa / ga, 1 - ALPHA) * gt,
                   'MODEL': crb}
            # ideal survey: every OTHER target measured with ground truth (leave-one-target-out)
            rad['SURVEY'] = np.array([cq(np.delete(et, i), 1 - ALPHA) for i in range(len(Tg))])
            row = {m: ((et <= v).mean(), v.mean()) for m, v in rad.items()}
            row['ks_U'] = ks_onesided(sa, et); row['ks_N'] = ks_onesided(sa / (fa + 1), et / (ft + 1))
            row['ks_G'] = ks_onesided(sa / ga, et / gt)
            row['err'] = et.mean(); row['model'] = (P0, n, sig)
            from scipy.spatial import Delaunay
            inhull = Delaunay(pos[A]).find_simplex(pos[Tg]) >= 0
            row['hull'] = {m: (inhull, et <= v) for m, v in rad.items()}
            rows.append(row)
        out[K] = rows
    return out


# ------------------------------------------------------------------ R2: basement, person walking
def load_basement(folder, k):
    Dm = np.loadtxt(f'{folder}/basement/basement_listenx_out_{k}.txt')
    t = Dm[:, -1] / 1000.0
    R = Dm[:, :720].reshape(-1, 8, 10, 9)                    # [time, channel, tx, rx-index skipping tx]
    RSS = np.full((len(t), 8, 10, 10), np.nan)               # [time, channel, tx, rx]
    for tx in range(10):
        rxs = [r for r in range(10) if r != tx]
        RSS[:, :, tx, rxs] = R[:, :, tx, :]
    RSS[RSS == 127] = np.nan
    for idx in np.ndindex(RSS.shape[1:]):                     # hold last valid value, then link mean
        x = RSS[(slice(None),) + idx]
        if np.isfinite(x).any():
            ok = np.isfinite(x); last = np.where(ok, np.arange(len(x)), 0)
            np.maximum.accumulate(last, out=last); y = x[last]
            y[~np.isfinite(y)] = np.nanmean(x); RSS[(slice(None),) + idx] = y
    return t, RSS


def r2_basement(folder, W=15, files=(1, 2), channels=range(8), targets=range(10)):
    pos = np.loadtxt(f'{folder}/basement/sensor_coords_basement_m.txt')
    D = np.linalg.norm(pos[:, None] - pos[None], axis=2)
    lo, hi = pos.min(0) - 0.5, pos.max(0) + 0.5
    walk_start, walk_end = 56.0, 56.0 + 40 * 8.0             # path timing from the data set's calc_prmse.py
    out = []
    for k in files:
        t, RSS = load_basement(folder, k)
        empty = t < walk_start - 4
        walking = (t >= walk_start) & (t <= walk_end)
        for ch in channels:
            for tgt in targets:
                A = np.array([a for a in range(10) if a != tgt]); K = len(A)
                base = np.nanmean(RSS[empty, ch], axis=0)        # [tx, rx]
                P0, n, sig = fit_model(base[np.ix_(A, A)], D[np.ix_(A, A)])
                others = np.array([[a for a in A if a != j] for j in A])
                T = len(t)
                sa = np.zeros((T, K)); fa = np.zeros((T, K)); ga = np.zeros((T, K)); xa_all = np.zeros((T, K, 2))
                e = np.zeros(T); ft = np.zeros(T); gt = np.zeros(T); crb = np.zeros(T); z = np.zeros((T, 2))
                for i in range(T):
                    r = RSS[i, ch][A[:, None], others]
                    xa, fa[i], ga[i], _ = localize_np(r, pos[others], P0, n, sig, lo, hi)
                    sa[i] = np.linalg.norm(xa - pos[A], axis=1); xa_all[i] = xa - pos[A]
                    rt = RSS[i, ch][tgt, A][None]
                    xz, f1, g1, c1 = localize_np(rt, pos[A][None], P0, n, sig, lo, hi)
                    z[i] = xz[0]; ft[i], gt[i], crb[i] = f1[0], g1[0], c1[0]
                    e[i] = np.linalg.norm(xz[0] - pos[tgt])
                rad = {m: np.zeros(T) for m in ['U', 'N', 'G', 'FROZEN', 'MODEL', 'ORACLE']}
                frozen = cq(sa[empty].ravel(), 1 - ALPHA)           # one-time calibration in the empty room
                lvl, hist = ALPHA, []
                for i in range(T):
                    S = sa[max(0, i - W + 1):i + 1].ravel(); F = fa[max(0, i - W + 1):i + 1].ravel()
                    G = ga[max(0, i - W + 1):i + 1].ravel()
                    rad['U'][i] = cq(S, 1 - ALPHA)
                    rad['N'][i] = cq(S / (F + 1), 1 - ALPHA) * (ft[i] + 1)
                    rad['G'][i] = cq(S / G, 1 - ALPHA) * gt[i]
                    rad['FROZEN'][i] = frozen
                    rad['MODEL'][i] = crb[i]
                    L = float(np.clip(1 - lvl, 0.5, 0.999))
                    rad['ORACLE'][i] = cq(np.array(hist[-100:]), L) if len(hist) >= 10 else frozen
                    lvl += 0.02 * (ALPHA - float(e[i] > rad['ORACLE'][i])); hist.append(e[i])
                inside = {m: e <= v for m, v in rad.items()}
                out.append({'file': k, 'ch': ch, 'target': tgt, 'err': e.mean(),
                            'cov': {m: (v.mean(), v[empty].mean(), v[walking].mean()) for m, v in inside.items()},
                            'rad': {m: v.mean() for m, v in rad.items()},
                            'ks_N': ks_onesided((sa / (fa + 1)).ravel(), e / (ft + 1)),
                            'ks_U': ks_onesided(sa.ravel(), e)})
    return out


def r2_detector(folder, thr=6.0, persist=5, faults=(3.0, 6.0, 9.0, 12.0)):
    """Reciprocity detector on measured links (all 10 nodes are anchors)."""
    pos = np.loadtxt(f'{folder}/basement/sensor_coords_basement_m.txt')
    asym, fa_runs, det = [], [], {f: [] for f in faults}
    for k in [1, 2]:
        t, RSS = load_basement(folder, k)
        T = len(t)
        for ch in range(8):
            M_all = np.transpose(RSS[:, ch], (0, 2, 1))      # M[j, k] = what j hears from k = RSS[tx=k, rx=j]
            for i in range(T):
                Mi = M_all[i]; d = Mi - Mi.T
                asym.extend(np.nanmedian(np.where(np.eye(10, dtype=bool), np.nan, d), axis=1))
            dt = Detector(pos, persist=persist, thr_db=thr)
            flagged = False
            for i in range(T):
                flagged |= dt.update(M_all[i].copy(), np.where(~dt.flagged)[0]).any()
            fa_runs.append(flagged)
            for f in faults:
                for bad in range(10):
                    dt = Detector(pos, persist=persist, thr_db=thr); h = T // 2; hit = None; wrong = False
                    for i in range(T):
                        M = M_all[i].copy()
                        if i >= h:
                            M[bad, :] += f                      # receiver of node `bad` reads f dB too high
                        fl = dt.update(M, np.where(~dt.flagged)[0])
                        if i >= h and fl[bad] and hit is None:
                            hit = i - h
                        wrong |= np.delete(fl, bad).any()
                    det[f].append((hit, wrong))
    return {'asym': np.array(asym), 'false_alarm_runs': fa_runs, 'detect': det}


# ------------------------------------------------------------------ R3: Michigan reciprocity
def r3_reciprocity(folder):
    Y = sio.loadmat(f'{folder}/Y.mat')['Y']
    N = 14
    def row(tx, rx): return tx * 13 + (rx if rx < tx else rx - 1)
    C = np.corrcoef(Y)
    rec = [C[row(j, k), row(k, j)] for j in range(N) for k in range(N) if j < k]
    same_tx = [C[row(j, k), row(j, l)] for j in range(N) for k in range(N) for l in range(N)
               if len({j, k, l}) == 3 and k < l]
    same_rx = [C[row(k, j), row(l, j)] for j in range(N) for k in range(N) for l in range(N)
               if len({j, k, l}) == 3 and k < l]
    return {'reciprocal': np.array(rec), 'same_tx': np.array(same_tx), 'same_rx': np.array(same_rx),
            'T': Y.shape[1]}


if __name__ == '__main__':
    cir, rti, um = sys.argv[1:4]
    res = {'R3': r3_reciprocity(um)}
    print('R3 done', flush=True)
    res['R1'] = r1_office(cir)
    print('R1 done', flush=True)
    res['R2det'] = r2_detector(rti)
    print('R2 detector done', flush=True)
    res['R2'] = r2_basement(rti)
    print('R2 done', flush=True)
    pickle.dump(res, open('real_results.pkl', 'wb'))
