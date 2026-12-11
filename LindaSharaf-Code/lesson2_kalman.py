"""
Lesson 2 - The Kalman filter, its hidden uncertainty P, and the bug in the repo.
Run from inside the wsn_localization_tracking folder:   python lesson2_kalman.py

It does three things:
  1. Re-creates the repo's SVM guesses for trajectory 3 (same random seed as main.py).
  2. Runs the repo's Kalman filter AND a textbook-correct Kalman filter on the same guesses.
  3. Asks the honest question: when the correct filter says "I'm 90% sure the target is
     inside this circle", how often is the target really inside?
"""
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import matplotlib.pyplot as plt
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from Lib.rssi_gen import get_rssi
from Lib.Kalman import Kalman as repo_kalman

# ---------- 1. same pipeline as main.py ----------
np.random.seed(76)
X = np.load('WSN/rssi.npy'); Y = np.load('WSN/pos.npy')
scale = StandardScaler().fit(X)
svr_x = Pipeline([('s', scale), ('m', SVR(C=3000, gamma=0.003).fit(scale.transform(X), Y[:, 0]))])
svr_y = Pipeline([('s', scale), ('m', SVR(C=3000, gamma=0.003).fit(scale.transform(X), Y[:, 1]))])
tra1 = np.load('trajectory/tra1.npy'); tra2 = np.load('trajectory/tra2.npy'); tra3 = np.load('trajectory/tra3.npy')
get_rssi(tra1); get_rssi(tra2)               # consumed in main.py too; keeps the random numbers identical
X3 = get_rssi(tra3)
ref_points = np.random.normal(100, 30, (100, 2))   # main.py's 100 "known" points used to estimate R
ref_pred = np.column_stack([svr_x.predict(get_rssi(ref_points)), svr_y.predict(get_rssi(ref_points))])
R = np.diag(np.var(np.abs(ref_points - ref_pred), axis=0) / 3.)

guesses = np.column_stack([svr_x.predict(X3), svr_y.predict(X3)])   # the jumpy SVM dots

# ---------- 2a. the repo's filter ----------
repo_track = repo_kalman(np.matrix(guesses), np.matrix(R), 0.2, tra3[0], [0, 0])

# ---------- 2b. a textbook Kalman filter that also RETURNS its uncertainty P ----------
# Fair settings: constant-velocity motion (like the repo's Kalman2), and the noise level R
# measured honestly on the same 100 known points (full covariance, no "/3" shrinking).
R_honest = np.cov((ref_points - ref_pred).T)

def correct_kalman(z, R, q, x0, dt=1.0):
    A = np.array([[1, dt, 0, 0], [0, 1, 0, 0], [0, 0, 1, dt], [0, 0, 0, 1]])  # state: x, vx, y, vy
    H = np.array([[1, 0, 0, 0], [0, 0, 1, 0]])                              # we only measure x and y
    G = np.array([[dt**2 / 2, 0], [dt, 0], [0, dt**2 / 2], [0, dt]])
    Q = q * G @ G.T                                                         # how much the target may change speed
    x = np.array([x0[0], 0, x0[1], 0.]); P = 10 * np.eye(4)
    xs, Ps = [], []
    for zt in z:
        x = A @ x;  P = A @ P @ A.T + Q                       # PREDICT: where should it be now?
        S = H @ P @ H.T + R                                   # how uncertain is the new guess? ADD R (the repo multiplies)
        K = P @ H.T @ np.linalg.inv(S)                        # GAIN: how much to trust the new guess
        x = x + K @ (zt - H @ x);  P = (np.eye(4) - K @ H) @ P   # UPDATE: blend prediction and guess
        xs.append(H @ x); Ps.append(H @ P @ H.T)              # keep position AND its uncertainty
    return np.array(xs), np.array(Ps)

good_track, Ps = correct_kalman(guesses, R_honest, 0.05, tra3[0])

# ---------- 3. is the 90% circle honest? ----------
err = np.linalg.norm(good_track - tra3, axis=1)
chi2_90 = 4.605                                   # 90% point of a 2-D Gaussian
d = good_track - tra3
mahal = np.einsum('ti,tij,tj->t', d, np.linalg.inv(Ps), d)
coverage = np.mean(mahal <= chi2_90)
radius = np.sqrt(chi2_90 * np.linalg.eigvalsh(Ps)[:, -1])   # radius of the claimed 90% region

print(f"Mean error  - SVM guesses only : {np.mean(np.linalg.norm(guesses - tra3, axis=1)):.2f} m")
print(f"Mean error  - repo Kalman      : {np.mean(np.linalg.norm(np.asarray(repo_track) - tra3, axis=1)):.2f} m")
print(f"Mean error  - correct Kalman   : {np.mean(err):.2f} m")
print(f"Correct Kalman promises 90% coverage. Real coverage: {100*coverage:.1f}%")

fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.2))
a.plot(guesses[:, 0], guesses[:, 1], '.', ms=2.5, c='orange', label='SVM guesses (jumpy dots)')
a.plot(tra3[:, 0], tra3[:, 1], 'b-', lw=1.6, label='Real path')
a.plot(np.asarray(repo_track)[:, 0], np.asarray(repo_track)[:, 1], 'r--', lw=1.2, label='Repo Kalman')
a.plot(good_track[:, 0], good_track[:, 1], 'g-', lw=1.2, label='Correct Kalman')
a.set_title('Tracking: the Kalman filter smooths the jumpy guesses'); a.set_aspect('equal')
a.legend(fontsize=8, loc='lower left', framealpha=1)

t = np.arange(len(err))
b.plot(t, err, c='black', lw=1, label='Real error (m)')
b.plot(t, radius, c='green', lw=2, label='Filter\'s claimed 90% radius (m)')
b.fill_between(t, 0, err, where=err > radius, color='red', alpha=0.25, label='Target OUTSIDE the circle')
b.set_title(f'Promised 90%  vs  real {100*coverage:.0f}% of the time inside')
b.set_xlabel('time step'); b.set_ylabel('meters'); b.legend(fontsize=8, framealpha=1)
plt.tight_layout(); plt.show()
