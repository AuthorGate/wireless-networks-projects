"""
demo.py - a 15-second live demonstration for the discussion.

    python demo.py

Part 1 shows ONE second of the anchor self-test: every anchor is located from the
other 15, its real error is printed, and the 90% circle size is computed from them.
Part 2 runs the "walls appear" scenario once and prints how often each method's
circle really contained the target, before and after the walls appear.
Part 3 runs the "anchor breaks" scenario and shows when the detector caught it.
A plot window opens at the end (close it to finish).
"""
import numpy as np
import matplotlib.pyplot as plt
from sim import grid_anchors, RadioWorld
from method import simulate, self_test, cq

np.set_printoptions(precision=1, suppress=True)

# ---------------- Part 1: one second of the anchor self-test ----------------
print('\n=== Part 1: one second of the anchor self-test (16 anchors) ===')
A = grid_anchors()
world = RadioWorld(A, rng=np.random.default_rng(0))
for label in ['normal room', 'after walls appear']:
    if label == 'after walls appear':
        world.walls = [((25, 0), (25, 50)), ((0, 25), (50, 25))]
    M = world.anchor_rssi()                      # what every anchor hears from every other anchor
    errors, _ = self_test(M, A, np.arange(16))   # locate each anchor from the other 15
    print(f'\n{label}: real error of each anchor (m):')
    print('  ', errors)
    print(f'   90% circle radius from these 16 errors: {cq(errors, 0.9):.1f} m '
          f'(with only 16 values the 90% rule picks the largest; the real method pools '
          f'the last 15 seconds = 240 errors)')

# ---------------- Part 2: walls appear halfway ----------------
print('\n=== Part 2: "walls appear" scenario, one run (promised 90%) ===')
r = simulate('S2', seed=0, keep_series=True)
h = r['T'] // 2
names = {'KF': 'Kalman ellipse', 'SURVEY': 'One-time survey', 'ORACLE': 'Oracle (knows truth)', 'N': 'OURS (no truth)'}
print(f'{"method":24s} {"before walls":>13s} {"after walls":>12s}')
for m, name in names.items():
    ins = r['inside'][m]
    print(f'{name:24s} {100*ins[:h].mean():12.1f}% {100*ins[h:].mean():11.1f}%')
print(f'average real error: {r["err_z"][:h].mean():.1f} m before, {r["err_z"][h:].mean():.1f} m after')

# ---------------- Part 3: an anchor breaks ----------------
print('\n=== Part 3: "anchor breaks" scenario (anchor 5 breaks at the halfway point) ===')
f = simulate('S4', seed=0, keep_series=True)
F = f['flags']; h4 = f['T'] // 2
hit = np.where(F[:, 5])[0]
print(f'anchor 5 broke at second {h4}; detector flagged it at second {hit[0]} '
      f'({hit[0] - h4} s later); other anchors flagged: {int(np.delete(F, 5, axis=1).any())}')

# ---------------- Plot ----------------
t = np.arange(r['T'])
plt.figure(figsize=(10, 4))
plt.plot(t, r['err_z'], color='gray', lw=0.7, label='real error')
plt.plot(t, r['rad']['SURVEY'], color='tab:orange', lw=2, label='one-time survey circle')
plt.plot(t, r['rad']['N'], color='tab:blue', lw=2, label='our circle')
plt.axvline(h, color='black', ls=':'); plt.text(h + 5, 2, 'walls appear')
plt.xlabel('time (s)'); plt.ylabel('metres'); plt.ylim(0, 40); plt.legend(loc='upper left')
plt.title('Our circle grows the moment the walls appear')
plt.tight_layout(); plt.show()
