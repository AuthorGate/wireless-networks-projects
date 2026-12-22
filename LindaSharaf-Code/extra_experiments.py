"""
extra_experiments.py - additional experiments for the extended (journal) version of the paper.

  A. sensitivity of the method to its settings: window W, level alpha, stabilizer c,
     beacon period (anchors test themselves every m seconds), size of an anchor fault
  B. main scenarios re-run with the extra baseline (adaptive Kalman filter, AKF)
  C. time series kept for the theory check (distance between anchor and target score distributions)
     and for coverage conditional on how hard the case is
  D. broken-anchor detector: detection and false alarms over thresholds, persistence and fault sizes
  E. many tags at once sharing the same anchor self-test

    python extra_experiments.py          # all parts (about 30 minutes on 2 cores)
    python extra_experiments.py 3        # quick check with 3 seeds
Results go to extra_results.pkl; extra_tables.py turns them into tables and figures.
"""
import sys, pickle, time
import numpy as np
from multiprocessing import Pool, cpu_count
import method
from method import simulate, Detector, self_test, cq, SIDE
from sim import grid_anchors, RadioWorld, localize_batch


def job(args):
    key, kw = args
    return key, simulate(**kw)


# ---------------------------------------------------------------- D. detector
def detector_run(args):
    thr, persist, fault_db, scenario, seed = args
    rng = np.random.default_rng(10_000 + seed)
    A = grid_anchors(SIDE, 4)
    world = RadioWorld(A, rng=rng)
    det = Detector(A, persist=persist, thr_db=thr)
    T = 660
    flags = np.zeros((T, len(A)), bool)
    for t in range(T):
        method.scenario_events(world, scenario, t, T)
        if scenario == 'S4' and t == T // 2:
            world.faulty = {5: fault_db}
        M = world.anchor_rssi()
        flags[t] = det.update(M, np.where(~det.flagged)[0])
    h = T // 2
    out = {'false_alarm': bool(flags[:h].any()) or (scenario != 'S4' and bool(flags.any()))}
    if scenario == 'S4':
        hit = np.where(flags[h:, 5])[0]
        out['delay'] = int(hit[0]) if len(hit) else None
        out['wrong'] = bool(np.delete(flags, 5, axis=1).any())
    return (thr, persist, fault_db, scenario, seed), out


# ---------------------------------------------------------------- E. many tags
def waypoint_paths(rng, n_tags, T, speed=1.0, side=SIDE):
    """Random-waypoint walks at `speed` m/s (people walking around the floor)."""
    P = np.zeros((n_tags, T, 2))
    for i in range(n_tags):
        x = rng.uniform(1, side - 1, 2); goal = rng.uniform(1, side - 1, 2)
        for t in range(T):
            v = goal - x; d = np.linalg.norm(v)
            if d < speed:
                x = goal; goal = rng.uniform(1, side - 1, 2)
            else:
                x = x + speed * v / d
            P[i, t] = x
    return P


def multitag_run(args):
    scenario, seed, n_tags = args
    rng = np.random.default_rng(20_000 + seed)
    A = grid_anchors(SIDE, 4)
    T = 660
    paths = waypoint_paths(rng, n_tags, T)
    world = RadioWorld(A, rng=rng)
    det = Detector(A)
    W, alpha, c = 15, 0.1, 1.0
    pool_s, pool_phi = [], []
    inside = {'U': np.zeros((T, n_tags), bool), 'N': np.zeros((T, n_tags), bool)}
    for t in range(T):
        method.scenario_events(world, scenario, t, T)
        M = world.anchor_rssi()
        flags = det.update(M, np.where(~det.flagged)[0])
        active = np.where(~flags)[0]
        s_t, phi_t = self_test(M, A, active)
        pool_s.append(s_t); pool_phi.append(phi_t)
        S = np.concatenate(pool_s[-W:]); PHI = np.vstack(pool_phi[-W:])
        qU, qN = cq(S, 1 - alpha), cq(S / (PHI[:, 0] + c), 1 - alpha)
        rssi = np.array([world.target_rssi(p)[active] for p in paths[:, t]])
        z, phi = localize_batch(rssi, np.broadcast_to(A[active], (n_tags,) + A[active].shape))
        e = np.linalg.norm(z - paths[:, t], axis=1)
        inside['U'][t] = e <= qU
        inside['N'][t] = e <= qN * (phi[:, 0] + c)
    h = T // 2
    return (scenario, seed), {m: {'per_tag_before': v[:h].mean(0), 'per_tag_after': v[h:].mean(0)}
                              for m, v in inside.items()}


if __name__ == '__main__':
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    main_seeds = 50 if len(sys.argv) == 1 else seeds
    t0 = time.time()
    jobs = []
    for W in [5, 10, 30, 60]:
        for sc in ['S1', 'S2']:
            jobs += [(('W', W, sc, s), dict(scenario=sc, seed=s, W=W)) for s in range(seeds)]
    for a in [0.05, 0.2]:
        for sc in ['S1', 'S2']:
            jobs += [(('alpha', a, sc, s), dict(scenario=sc, seed=s, alpha=a)) for s in range(seeds)]
    for c in [0.25, 0.5, 2.0, 4.0]:
        for sc in ['S1', 'S2']:
            jobs += [(('c', c, sc, s), dict(scenario=sc, seed=s, c=c)) for s in range(seeds)]
    for m in [2, 5, 10]:
        for sc in ['S1', 'S2', 'S3']:
            jobs += [(('beacon', m, sc, s), dict(scenario=sc, seed=s, beacon_every=m)) for s in range(seeds)]
    for f in [3.0, 6.0, 9.0]:
        jobs += [(('fault', f, 'S4', s), dict(scenario='S4', seed=s, fault_db=f)) for s in range(seeds)]
    for sc in ['S1', 'S2', 'S3', 'S4']:
        jobs += [(('main', None, sc, s), dict(scenario=sc, seed=s)) for s in range(main_seeds)]
    with Pool(cpu_count()) as p:
        R = dict(p.map(job, jobs, chunksize=2))
        print(f'A/B: {len(R)} runs in {time.time() - t0:.0f}s', flush=True)

        n_series = min(seeds, 10)
        series = {sc: [simulate(sc, seed=s, keep_series=True) for s in range(n_series)]
                  for sc in ['S1', 'S2', 'S3']}
        print(f'C: series done in {time.time() - t0:.0f}s', flush=True)

        djobs = [(thr, pe, f, sc, s) for thr in [3.0, 4.0, 6.0, 8.0] for pe in [1, 3, 5, 10]
                 for f, sc in [(None, 'S1'), (None, 'S2'), (None, 'S3'), (3.0, 'S4'), (6.0, 'S4'),
                               (9.0, 'S4'), (12.0, 'S4')] for s in range(seeds)]
        D = dict(p.map(detector_run, djobs, chunksize=8))
        print(f'D: {len(D)} detector runs in {time.time() - t0:.0f}s', flush=True)

        E = dict(p.map(multitag_run, [(sc, s, 20) for sc in ['S1', 'S2', 'S3', 'S4'] for s in range(min(seeds, 10))]))
        print(f'E: multi-tag done in {time.time() - t0:.0f}s', flush=True)

    pickle.dump({'R': R, 'series': series, 'D': D, 'E': E}, open('extra_results.pkl', 'wb'))
    print(f'saved extra_results.pkl in {time.time() - t0:.0f}s')
